"""Gemini tool loop, then a grounded structured answer.

An LLM predicts the next text. It does not look up your database by itself.
An agent is that model plus a loop: the model asks for a tool, our code runs
the tool, and the model sees the real result.
A tool is a normal Python function with a name, arguments, and a return value.
"""

from __future__ import annotations

import json
import re
from typing import Any

from app.agent.tools import ToolExecutor
from app.config import get_settings
from app.evaluation.checks import unsupported_job_ids
from app.retrieval.index import JobIndex
from app.schemas.agent import AgentAnswer, ChatResponse, ToolTrace
from sqlalchemy.orm import Session

SYSTEM_INSTRUCTION = (
    "You are the Fitly assistant. "
    "search_jobs fetches current open jobs in India from JobsForce India and Google Jobs. "
    "Google Jobs results name the site they first appeared on, such as LinkedIn or Naukri. "
    "Use tools to read jobs and the candidate profile. "
    "Never invent a job title, company, skill, or id. "
    "If a tool returns no rows or an error, say that plainly."
)

FINAL_INSTRUCTION = (
    "Write the final answer from the retrieved records only. "
    "Do not add a job that is absent from those records. "
    "cited_job_ids must list only ids that appear in the records. "
    "If the records are empty, say that nothing was retrieved and cite no ids. "
    "JobsForce India roles are recruited for confidential clients; do not name an employer for them. "
    "Format the answer as Markdown: one short opening sentence, then one bullet per job on its own line, best fit first, "
    "written as **title** · company · location (published_on), followed by a dash and one short reason "
    "that names skills from matched_skills or missing_skills. "
    "Do not repeat the same sentence for every job. Do not add a closing summary. "
    "If none of the records fit the question well, say so instead of presenting them as good matches."
)

MAX_TOOL_ROUNDS = 4


class GeminiNotConfigured(RuntimeError):
    pass


def build_genai_client():
    settings = get_settings()
    if not settings.gemini_api_key.strip():
        raise GeminiNotConfigured(
            "GEMINI_API_KEY is not set. Add it to backend/.env and restart the API. "
            "Search and ranking work without this key."
        )
    from google import genai
    from google.genai import types

    return genai.Client(
        api_key=settings.gemini_api_key,
        # v1 rejects JSON-schema output on some fallback models; v1beta accepts it.
        http_options=types.HttpOptions(api_version="v1beta", timeout=REQUEST_TIMEOUT_MS),
    )


RETRYABLE_CODES = {429, 500, 503, 504}
REQUEST_TIMEOUT_MS = 20_000


def gemini_models() -> list[str]:
    settings = get_settings()
    names = [settings.gemini_model, *settings.gemini_fallback_models.split(",")]
    return list(dict.fromkeys(name.strip() for name in names if name.strip()))


def _retryable(exc: Exception) -> bool:
    if getattr(exc, "code", None) in RETRYABLE_CODES or isinstance(exc, TimeoutError):
        return True
    # google-genai may raise timeouts from httpx or from its own httpx2 fork,
    # so match the class name rather than one library's type.
    return any("timeout" in cls.__name__.lower() for cls in type(exc).__mro__)


def generate(client, *, contents, config=None):
    """generate_content on the main model, then each fallback model in turn.

    Only overload, rate-limit, and timeout errors move on. A bad request or a
    bad key fails at once, because another model would fail the same way.
    """
    last_error: Exception | None = None
    for model in gemini_models():
        try:
            return client.models.generate_content(model=model, contents=contents, config=config)
        except Exception as exc:
            if not _retryable(exc):
                raise
            last_error = exc
    raise last_error


def _response_text(response: Any) -> str:
    try:
        text = response.text
    except Exception:
        return ""
    return text or ""


def _json_from_text(text: str) -> dict:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?", "", cleaned, flags=re.IGNORECASE).strip()
        cleaned = re.sub(r"```$", "", cleaned).strip()
    payload = json.loads(cleaned)
    if not isinstance(payload, dict):
        raise ValueError("Structured output was not a JSON object")
    return payload


def run_agent(db: Session, index: JobIndex, message: str, client=None) -> ChatResponse:
    if client is None:
        client = build_genai_client()

    from google.genai import types

    executor = ToolExecutor(db, index)
    tool_config = types.GenerateContentConfig(
        system_instruction=SYSTEM_INSTRUCTION,
        tools=executor.callables(),
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        temperature=0,
    )
    contents: list[Any] = [
        types.Content(role="user", parts=[types.Part.from_text(text=message)])
    ]
    trace: list[ToolTrace] = []
    tool_payloads: list[dict] = []

    for _ in range(MAX_TOOL_ROUNDS):
        response = generate(client, contents=contents, config=tool_config)
        calls = list(response.function_calls or [])
        if not calls:
            break
        model_content = response.candidates[0].content if response.candidates else None
        if model_content is not None:
            contents.append(model_content)
        response_parts = []
        for call in calls:
            arguments = dict(call.args or {})
            payload = executor.run(call.name, arguments)
            error = None if payload.get("ok") else str(payload.get("error"))
            trace.append(
                ToolTrace(
                    name=call.name or "unknown",
                    arguments=arguments,
                    success=bool(payload.get("ok")),
                    error=error,
                )
            )
            tool_payloads.append(payload)
            response_parts.append(
                types.Part.from_function_response(
                    name=call.name,
                    response=_json_ready(payload),
                )
            )
        # The Gemini API accepts only "user" and "model" roles; tool results go back as "user".
        contents.append(types.Content(role="user", parts=response_parts))

    retrieved = sorted({job_id for payload in tool_payloads for job_id in payload.get("job_ids", [])})
    context = _context(trace, tool_payloads)
    final = generate(
        client,
        contents=(
            f"{FINAL_INSTRUCTION}\n\n"
            f"User question:\n{message}\n\n"
            f"Retrieved records:\n{context}"
        ),
        config=types.GenerateContentConfig(
            temperature=0,
            response_mime_type="application/json",
            response_schema=AgentAnswer,
        ),
    )
    answer, cited, structured_ok = _parse_final(final)
    warnings = [
        f"Cited or mentioned job id {job_id} was not in the retrieved records."
        for job_id in unsupported_job_ids(answer, cited, set(retrieved))
    ]
    if not structured_ok:
        warnings.append("The model's final JSON did not match the AgentAnswer schema.")
    return ChatResponse(
        answer=answer,
        cited_job_ids=cited,
        tool_trace=trace,
        grounding_warnings=warnings,
        structured_output_valid=structured_ok,
        retrieved_job_ids=retrieved,
    )


def _parse_final(response: Any) -> tuple[str, list[int], bool]:
    parsed = getattr(response, "parsed", None)
    try:
        if parsed is None:
            parsed = _json_from_text(_response_text(response))
        answer = AgentAnswer.model_validate(parsed)
    except Exception:
        fallback = _response_text(response) or "The model did not return a usable answer."
        return fallback, [], False
    return _list_on_lines(answer.answer), list(answer.cited_job_ids), True


def _list_on_lines(text: str) -> str:
    """Models sometimes put a Markdown list on one line, which renders as one paragraph."""
    return re.sub(r"[ \t]+([*-]) (?=\*\*)", r"\n\1 ", text)


def _context(trace: list[ToolTrace], payloads: list[dict]) -> str:
    if not trace:
        return "No tool was called. No records were retrieved."
    blocks = []
    for step, payload in zip(trace, payloads):
        blocks.append(
            json.dumps(
                {"tool": step.name, "arguments": step.arguments, "result": _json_ready(payload)},
                # Escapes such as \u00b7 reach the model as text, and it copies their digits into the answer.
                ensure_ascii=False,
            )
        )
    return "\n".join(blocks)


def _json_ready(payload: dict) -> dict:
    return json.loads(json.dumps(payload, default=str))
