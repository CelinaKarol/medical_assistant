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

