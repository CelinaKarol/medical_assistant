# --- Example -------------------------------------------------------------------
# @extend_schema_view(list=extend_schema(parameters=[QueryExample]))     # documents ?day= in /api/docs/
# class ViewSetExample(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
#     queryset = ModelExample.objects.all()                               # rows to show
#     serializer_class = SerializerExample                                # how they become JSON
#
#     def get_queryset(self):                                             # filter: ?day=2026-11-10
#         query = QueryExample(data=self.request.query_params)
#         query.is_valid(raise_exception=True)                            # 400 if invalid
#         return ModelExample.objects.filter(day=query.validated_data["day"])
#
#     @extend_schema(request=InputExample, responses={201: SerializerExample})
#     @action(detail=True, methods=["post"])                              # POST /examples/{id}/copy/
#     def copy(self, request, pk=None):
#         data = InputExample(data=request.data)
#         data.is_valid(raise_exception=True)
#         try:
#             new = copy_example(self.get_object(), data.validated_data["text"])  # the logic is a service
#         except ValueError as error:
#             return Response({"detail": str(error)}, status=status.HTTP_409_CONFLICT)
#         return Response(SerializerExample(new).data, status=status.HTTP_201_CREATED)
#
#
# class APIViewExample(APIView):                                          # GET /stats/
#     def get(self, request):
#         start = timezone.localdate() - timedelta(days=29)
#         daily = (
#             ModelExample.objects.filter(day__gte=start)                 # date range
#             .values("parent__name", "day")                              # group by parent and day
#             .annotate(total=Sum("price"))                               # one row per group
#         )
#         per_parent = defaultdict(list)                                  # then group in Python
#         for row in daily:
#             per_parent[row["parent__name"]].append(row["total"])
#         rows = [{"parent": name, "days": len(totals)} for name, totals in per_parent.items()]
#         return Response(RowExample(rows, many=True).data)
# -------------------------------------------------------------------------------
from collections import defaultdict
from datetime import timedelta

from django.db.models import Max, Sum
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Concept, Conversation, Record
from .serializers import (
    ConceptSerializer,
    ConversationSerializer,
    MessageInputSerializer,
    RecordQuerySerializer,
    RecordSerializer,
    SummaryQuerySerializer,
    SummaryRowSerializer,
)
from .services.conversations import send_message, start_conversation
from .services.llm import GemmaError

class ConversationViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Conversation.objects.all()
    serializer_class = ConversationSerializer

    @extend_schema(request=MessageInputSerializer, responses={201: ConversationSerializer})
    @action(detail=True, methods=["post"])

    def messages(self, request, pk=None):
        """Envía un mensaje: agrega datos, responde una pregunta o corrige algo."""
        data = MessageInputSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        try:
            conversation = send_message(self.get_object(), data.validated_data["text"])
        except GemmaError as error:
            return Response({"detail": str(error)}, status=status.HTTP_502_BAD_GATEWAY)
        return Response(
            ConversationSerializer(conversation).data, status=status.HTTP_201_CREATED
        )
    @extend_schema(request=MessageInputSerializer, responses={201: ConversationSerializer})
    def create(self, request):
        data = MessageInputSerializer(data = request.data)
        data.is_valid(raise_exception=True)
        try:
            conversation = start_conversation(data.validated_data["text"])
        except GemmaError as error:
            return Response({"detail": str(error)}, status = status.HTTP_502_BAD_GATEWAY)
        return Response(
            ConversationSerializer(conversation).data, status=status.HTTP_201_CREATED
        )

class ConceptViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Concept.objects.all()
    serializer_class = ConceptSerializer

class RecordViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = RecordSerializer

    def get_queryset(self):
        query = RecordQuerySerializer(data=self.request.query_params)
        query.is_valid(raise_exception=True)
        end = query.validated_data.get("date") or timezone.localdate()
        start = end - timedelta(days = query.validated_data["days"] - 1)
        return (
            Record.objects.filter(date__gte=start, date__lte = end)
            .select_related("concept")
            .order_by("date", "start_time")
        )
def summary_row(key: tuple, values: list) -> dict:
    """Los datos de un concepto: días con registros, promedio y máximo."""
    name, kind, unit = key
    known = [value for value in values if value is not None]
    average = None
    highest = None
    if known:
        average = sum(known) / len(known)
        highest = max(known)
    return {
        "concept": name, "kind": kind, "unit": unit,
        "days": len(values), "average": average, "highest": highest,
    }


def most_frequent_first(row: dict) -> tuple:
    """Para ordenar: más días primero y, si empatan, por nombre."""
    return -row["days"], row["concept"]

class SummaryView(APIView):
    @extend_schema(parameters=[SummaryQuerySerializer], responses=SummaryRowSerializer(many=True))

    def get(self, request):
        query = SummaryQuerySerializer(data = request.query_params)
        query.is_valid(raise_exception=True)
        days = query.validated_data["days"]
        start = timezone.localdate() - timedelta(days=days - 1)
        daily = (
            Record.objects.filter(date__gte = start)
            .values("concept__name", "concept__kind", "concept__unit", "date")
            .annotate(total = Sum("value"), top = Max("value"))
        )
        per_concept = defaultdict(list)
        for day in daily:
            if day["concept__kind"] == Concept.Kind.HABIT:
                value = day["total"]
            else:
                value = day["top"]
            key = (day["concept__name"], 
                   day["concept__kind"], 
                   day["concept__unit"])
            per_concept[key].append(value)

        rows = [summary_row(key, values) for key, values in per_concept.items()]
        rows.sort(key = most_frequent_first)
        return Response(SummaryRowSerializer(rows, many=True).data)