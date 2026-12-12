"""
What Gemma must answer. The same models shape Gemma's JSON (they are sent as
its response schema) and validate it before anything is saved. They do not
create database tables.
"""

import json
from pathlib import Path

# --- Example -------------------------------------------------------------------
# class SchemaExample(BaseModel):
#     name: str = Field(min_length=1, max_length=100)        # required text with limits
#     kind: Literal["first", "second"]                       # only these values
#     amount: float | None = Field(default=None, ge=0)       # optional, not negative
#     tags: list[str] = []                                   # a list, empty by default
#
#     @field_validator("name", mode="before")                # runs before validating
#     @classmethod
#     def clean_name(cls, value):
#         return value.strip() if value else value
#
#
# example = SchemaExample.model_validate_json('{"name": "cafe", "kind": "first"}')  # ValidationError if wrong
# -------------------------------------------------------------------------------

PARAMS_FILE = Path(__file__).resolve().parent.parent / "prompts" / "extraction.json"
PROMPT_PARAMS = json.loads(PARAMS_FILE.read_text(encoding="utf-8"))
MAX_QUESTIONS = PROMPT_PARAMS["max_questions"]
INTENSITY_MAX = PROMPT_PARAMS["intensity_max"]
MAX_DAYS_BACK = PROMPT_PARAMS["max_days_back"]

class ExtractedQuestion(BaseModel):
    concept: str | None = None
    reason: Literal["missing_quantity", "missing_intensity", "ambiguous"]
    text: str

class ExtractedRecord(BaseModel):
    concept: str = Field(min_length=1, max_length=100)
    kind: Literal["habit", "symptom", "state", "exposure", "measure"]
    change: Literal["set", "add", "delete"] = "set"
    value: float | None = Field(default=None, ge=0)
    unit: str | None = None
    day_offset: int | None = Field(default=None, ge=-MAX_DAYS_BACK, le=0)
    start_time: time | None = None
    end_time: time | None = None

    @field_validator("start_time", "end_time", mode="before")
    @classmethod
    def only_hours_and_minutes(cls, value):
        """Gemma puede enviar "", "08:00:00" u "08:00Z": nos quedamos con HH:MM."""
        return str(value)[:5] if value else None

class ExtractionResult(BaseModel):
    intent: Literal["log", "query", "other"]
    records: list[ExtractedRecord] = []
    questions: list[ExtractedQuestion] = []
    asks_advice: bool = False
from datetime import time
import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field, field_validator