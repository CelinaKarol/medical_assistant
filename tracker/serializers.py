# --- Example -------------------------------------------------------------------
# class SerializerExample(serializers.ModelSerializer):
#     parent_name = serializers.CharField(source="parent.name", read_only=True)  # from a relation
#     children = ChildSerializer(many=True, read_only=True)                      # nested
#
#     class Meta:
#         model = ModelExample
#         fields = ["id", "name", "kind", "parent", "parent_name", "children"]   # what goes in the JSON
#
#
# class InputExample(serializers.Serializer):                                    # input that is not a model
#     text = serializers.CharField(max_length=2000)
#     day = serializers.DateField(required=False)                                # optional
#     days = serializers.IntegerField(default=7, min_value=1, max_value=31)      # with limits
#
#
# class RowExample(serializers.Serializer):                                      # for plain dicts
#     parent = serializers.CharField()
#     days = serializers.IntegerField()
#     total = serializers.FloatField(allow_null=True)                            # null allowed
# -------------------------------------------------------------------------------

from rest_framework import serializers

from tracker.models import Concept, Record, Message, Conversation


class ConceptSerializer(serializers.ModelSerializer):
    class Meta:
        model = Concept
        fields = ["id", "name", "kind", "unit"]

class RecordSerializer(serializers.ModelSerializer):
    concept_name = serializers.CharField(source="concept.name", read_only=True)
    kind = serializers.CharField(source="concept.kind", read_only=True)
    unit = serializers.CharField(source="concept.unit", read_only=True)

    class Meta:
        model = Record
        fields = [
            "id", "concept_name", "kind", "unit",
            "date", "start_time", "end_time", "value",
        ]

class MessageSerializer(serializers.ModelSerializer):
    records = RecordSerializer(many=True, read_only=True)

    class Meta:
        model = Message
        fields = ["id", "role", "text", "date", "records"]


class ConversationSerializer(serializers.ModelSerializer):
    messages = MessageSerializer(many=True, read_only=True)

    class Meta:
        model = Conversation
        fields = ["id", "title", "created_at", "messages"]


class MessageInputSerializer(serializers.Serializer):
    text = serializers.CharField(max_length=2000)

class RecordQuerySerializer(serializers.Serializer):
    date = serializers.DateField(required=False)
    days = serializers.IntegerField(
        required=False,
        default=7,
        min_value=1,
        max_value=365
    )

class SummaryQuerySerializer(serializers.Serializer):
    days = serializers.IntegerField(
        required=False,
        default=30,
        min_value=1,
        max_value=365
    )

class SummaryRowSerializer(serializers.Serializer):
    concept = serializers.CharField()
    kind = serializers.CharField()
    unit = serializers.CharField(allow_blank=True, allow_null=True)
    days = serializers.IntegerField()
    average = serializers.FloatField(allow_null=True)
    highest = serializers.FloatField(allow_null=True)