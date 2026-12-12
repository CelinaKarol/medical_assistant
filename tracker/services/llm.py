"""Calls Gemma through the Gemini API (google-genai SDK)."""

# --- Example -------------------------------------------------------------------
# client = genai.Client(api_key=settings.GEMINI_API_KEY)
# try:
#     response = client.models.generate_content(
#         model=settings.LLM_MODEL,                          # gemma-4-26b-a4b-it
#         contents="Dormí 5 horas",                          # user prompt
#         config=types.GenerateContentConfig(
#             system_instruction="Reply with JSON only.",    # system prompt
#             temperature=0.1,                               # low: consistent answers
#             response_mime_type="application/json",         # only JSON, no prose
#             response_schema=SchemaExample,                 # with these fields and types
#         ),
#     )
#     text = response.text
# except Exception as error:                                 # no network, 429, 503, timeout...
#     print(error)
# -------------------------------------------------------------------------------
from google import genai
from google.genai import types

from config import settings


class GemmaError(Exception):
    """Gemma no respondió o no respondió lo esperado."""


def ask_gemma(system_prompt: str, user_prompt: str, schema) -> str:
    if not settings.GEMINI_API_KEY:
        raise GemmaError("Falta GEMINI_API_KEY en el archivo .env.")
    client = genai.Client(
        api_key=settings.GEMINI_API_KEY,
        http_options=types.HttpOptions(
            timeout=60_000, retry_options=types.HttpRetryOptions(attempts=3)
        ),
    )
    config = types.GenerateContentConfig(
        system_instruction=system_prompt,
        temperature=0.1,
        thinking_config=types.ThinkingConfig(thinking_level="MINIMAL"),
        response_mime_type="application/json",
        response_schema=schema,
    )
    try:
        response = client.models.generate_content(
            model=settings.LLM_MODEL, contents=user_prompt, config=config
        )
    except Exception as error:
        raise GemmaError(f"Gemma no respondió: {error}") from error
    if not response.text:
        raise GemmaError("Gemma devolvió una respuesta vacía.")
    return response.text