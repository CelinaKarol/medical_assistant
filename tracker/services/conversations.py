"""
Runs a conversation turn. Gemma only reads the message; Python decides what to
save and writes the reply.

Gemma is called before the transaction (it takes seconds). If it fails, nothing
is saved and the user can send the same text again.
"""
from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from tracker.models import Message, Record, Concept, Conversation
from tracker.services.extraction import extract
from tracker.services.llm import GemmaError
from tracker.services.schemas import INTENSITY_MAX, MAX_QUESTIONS, ExtractedRecord, ExtractionResult
from tracker.text import normalize_name


# --- Example -------------------------------------------------------------------
# def copy_example(original: ModelExample, text: str) -> ModelExample:
# parent, created = OtherModel.objects.get_or_create(name="copies")  # find it or create it
# same_day = list(ModelExample.objects.filter(parent=parent, day=original.day))
# if len(same_day) > 1:
# raise ValueError("There is already a copy for that day.")    # the view picks the status code
# with transaction.atomic():                                         # all or nothing
# new = ModelExample.objects.create(name=f"{original.name} copy", notes=text, parent=parent)
# original.amount += 1
# original.save()
# return new
# -------------------------------------------------------------------------------
TITLE_LENGTH = 120
UNIT_KINDS = (Concept.Kind.HABIT, Concept.Kind.MEASURE)

REPLY_LOGGED = "Anotado."
REPLY_NOTHING_FOUND = "No encontré datos para registrar en ese mensaje."
REPLY_QUERY = "Todavía no respondo consultas sobre tus datos; puedes verlos en Resumen."
REPLY_OTHER = "Aquí registro hábitos, síntomas, estados, factores del entorno y mediciones; no doy consejos médicos."
REPLY_ADVICE = "No puedo darte un diagnóstico ni recomendaciones: para eso consulta con un médico."

def apply_record(message: Message, item: ExtractedRecord) -> str | None:
    name = normalize_name(item.concept)
    day = message.date + timedelta(days=item.day_offset or 0)

    same_day = list(Record.objects.filter(
        message__conversation=message.conversation, 
        concept__name=name, 
        date=day
    ))

    if item.start_time is not None:
        same_time = [r for r in same_day if r.start_time == item.start_time]
        to_complete = [r for r in same_day
                       if r.start_time is None and (r.value is None or item.value is None)]
        same_day = same_time or to_complete

    if (item.value is None and item.start_time is None
            and item.change == "set" and same_day):
        return None                                   # no trae nada nuevo
    if len(same_day) > 1 and item.change != "add":
        return f"¿A cuál registro de {name} te refieres? Dime la hora."
    record = same_day[0] if len(same_day) == 1 else None

    if item.change == "delete":
        if record is not None:
            record.delete()
        return None
    concept, created = Concept.objects.get_or_create(
        name=name, defaults={"kind": item.kind}
    )

    if record is None:
        record = Record(concept=concept, date=day)

    if item.value is not None:
        value = Decimal(str(item.value))
        if concept.kind not in UNIT_KINDS:
            value = min(value, INTENSITY_MAX)
        if item.change == "add" and record.value is not None:
            record.value += value
        else:
            record.value = value
        unit = (item.unit or "").strip()
        if concept.kind in UNIT_KINDS and unit and not concept.unit:
            concept.unit = unit
            concept.save()
    if item.start_time is not None:
        record.start_time = item.start_time
        record.end_time = item.end_time or item.start_time
    record.message = message
    record.save()
    return None

def build_reply(result: ExtractionResult, questions: list[str]) -> str:
    if result.intent == "query":
        return REPLY_QUERY
    if result.intent == "other":
        return REPLY_OTHER
    if result.records or questions:
        parts = [REPLY_LOGGED]
    else:
        parts = [REPLY_NOTHING_FOUND]
    parts += questions[:MAX_QUESTIONS]
    if result.asks_advice:
        parts.append(REPLY_ADVICE)
    return " ".join(parts)

def asked_concepts(conversation: Conversation) -> set[str]:
    """Lo que el asistente ya preguntó: pregunta una vez y no insiste."""
    asked = set()
    for reply in conversation.messages.filter(role=Message.Role.ASSISTANT):
        for question in (reply.llm_response or {}).get("questions", []):
            if question.get("concept"):
                asked.add(normalize_name(question["concept"]))
    return asked

def send_message(conversation: Conversation, text: str) -> Conversation:
    today = timezone.localdate()
    result = extract(conversation, text, today)          # puede lanzar GemmaError
    asked = asked_concepts(conversation)
    vague = {normalize_name(q.concept) for q in result.questions
             if q.reason == "ambiguous" and q.concept}

    with transaction.atomic():
        message = conversation.messages.create(role="user", text=text, date=today)
        questions = []
        if result.intent == "log":
            for item in result.records:
                if normalize_name(item.concept) in vague:
                    continue                             # lo vago solo se pregunta
                question = apply_record(message, item)
                if question:
                    questions.append(question)
            for question in result.questions:
                if not question.concept or normalize_name(question.concept) not in asked:
                    questions.append(question.text)
                    conversation.messages.create(       # sigue dentro de transaction.atomic()
            role="assistant", text=build_reply(result, questions), date=today,
            llm_response=result.model_dump(mode="json"),
        )
    return conversation

def start_conversation(text: str) -> Conversation:
    """Crea la conversación con su primer mensaje. Si Gemma falla, la borra."""
    conversation = Conversation.objects.create(title=text[:TITLE_LENGTH])
    try:
        return send_message(conversation, text)
    except GemmaError:
        conversation.delete()
        raise