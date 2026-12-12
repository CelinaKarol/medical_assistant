"""
Reusable helpers for the prompts: they fill the templates of tracker/prompts/
with the parameters of extraction.json.
"""

import re
from pathlib import Path

from pydantic import ValidationError, json

from tracker.models import Record, Concept
from tracker.services.schemas import PROMPT_PARAMS, ExtractionResult
from tracker.services.llm import GemmaError, ask_gemma


PROMPT_PARAMS = json.loads(PARAMS_FILE.read_text(encoding="utf-8"))
PROMPTS_DIR = Path(file).resolve().parent.parent / "prompts"

def format_record(record: Record) -> str:
    moment = ""
    if record.start_time is not None:
        moment = f" {record.start_time:%H:%M}-{record.end_time:%H:%M}"
    if record.value is None:
        value = "no value"
    else:
        value = f"{float(record.value):g} {record.concept.unit}".strip()
    return f"- {record.date}{moment} {record.concept.name}: {value}"

def as_text(value) -> str:
    """Lists become "a, b" and dictionaries "a 1, b 2"; anything else, plain text."""
    if isinstance(value, list):
        return ", ".join(value)
    if isinstance(value, dict):
        return ", ".join(f"{key} {item}" for key, item in value.items())
    return str(value)

def build_user_prompt(conversation, text, today) -> str:
    concepts = [
        f"- {c.name} ({c.kind}, unit: {c.unit or '-'})"
        for c in Concept.objects.all()
    ]
    records = [
        format_record(r)
        for r in Record.objects.filter(message__conversation=conversation)
        .select_related("concept")
    ]
    limit = PROMPT_PARAMS["history_limit"]
    last_messages = list(conversation.messages.order_by("-id")[:limit])
    last_messages.reverse()
    history = [f"- {m.role}: {m.text}" for m in last_messages]

    return fill_template("extraction_user.md", {
        "today": today, "weekday": f"{today:%A}",
        "concepts": as_lines(concepts), "records": as_lines(records),
        "history": as_lines(history), "text": text,
    })

def as_lines(lines: list[str]) -> str:
    return "\n".join(lines or ["- (none)"])

def fill_template(name: str, params: dict) -> str:
    """Replaces every {{name}} of a template in prompts/. A missing parameter is a KeyError."""
    template = (PROMPTS_DIR / name).read_text(encoding="utf-8").strip()

    def value_of(match):
        return as_text(params[match.group(1)])

    return re.sub(r"{{(\w+)}}", value_of, template)

def extract(conversation, text, today) -> ExtractionResult:
    system_prompt = fill_template("extraction.md", PROMPT_PARAMS)
    user_prompt = build_user_prompt(conversation, text, today)
    raw = ask_gemma(system_prompt, user_prompt, ExtractionResult)
    raw = raw.strip().removeprefix("'''json").removesuffix("'''")
    try:
        return ExtractionResult.modelvalidate_json(raw)

    except ValidationError as error:
        raise GemmaError("Gemma no devolvió datos validos: {error}") from error