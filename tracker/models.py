# --- Example -------------------------------------------------------------------
# class ModelExample(models.Model):
#     class Kind(models.TextChoices):                        # choices: value, label
#         FIRST = "first", "First"
#         SECOND = "second", "Second"
#
#     name = models.CharField(max_length=100, unique=True)   # short text, unique
#     notes = models.TextField(blank=True)                   # long text, optional
#     kind = models.CharField(max_length=10, choices=Kind.choices)
#     amount = models.IntegerField(default=0)                # whole number
#     price = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
#     active = models.BooleanField(default=True)             # true / false
#     day = models.DateField(default=timezone.localdate)     # date
#     hour = models.TimeField(null=True, blank=True)         # time, optional
#     created_at = models.DateTimeField(auto_now_add=True)   # set when created
#     extra = models.JSONField(null=True, blank=True)        # JSON
#     parent = models.ForeignKey(OtherModel, on_delete=models.CASCADE, related_name="examples")
#
#     class Meta:
#         ordering = ["-day", "name"]                        # default order
#         indexes = [models.Index(fields=["day"])]
#
#     def __str__(self) -> str:                              # how it shows in /admin/
#         return self.name
# -------------------------------------------------------------------------------

from django.contrib import admin
from django.db import models
from django.utils import timezone

from tracker.text import normalize_name


class Concept(models.Model): # Tabla
    """Algo que se registra en el tiempo: hábito, síntoma, estado, entorno o medición."""

    class Kind(models.TextChoices):
        HABIT = "habit", "Habit"
        SYMPTOM = "symptom", "Symptom"
        STATE = "state", "State"
        EXPOSURE = "exposure", "Exposure"
        MEASURE = "measure", "Measure"

    name = models.CharField(max_length=100, unique=True) # Columna
    kind = models.CharField(max_length=10, choices=Kind.choices)
    unit = models.CharField(max_length=30, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        self.name = normalize_name(self.name)   # "Café " -> "cafe"
        super().save(*args, **kwargs)

class Conversation(models.Model):
    title = models.CharField(max_length=120, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class Message(models.Model):
    class Role(models.TextChoices):
        USER = "user", "User"
        ASSISTANT = "assistant", "Assistant"

    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages"
    )
    role = models.CharField(max_length=10, choices=Role.choices)
    text = models.TextField()
    date = models.DateField(default=timezone.localdate)
    llm_response = models.JSONField(null=True, blank=True)

    class Meta:
        ordering = ["id"]

class Record(models.Model):
    message = models.ForeignKey(
        Message, on_delete=models.CASCADE, related_name="records"
    )
    concept = models.ForeignKey(
        Concept, on_delete=models.PROTECT, related_name="records"
    )
    date = models.DateField()
    start_time = models.TimeField(null=True, blank=True)
    end_time = models.TimeField(null=True, blank=True)
    value = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True
    )

    class Meta:
        ordering = ["-date", "concept__name", "start_time"]
        indexes = [models.Index(fields=["date", "concept"])]

#admin.site.register([Concept, Conversation, Message, Record]) 