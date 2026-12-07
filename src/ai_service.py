"""Gemini integration for DocSupportTool.

The service runs in two steps:

1. Transcribe every page of the uploaded PDF(s) into plain text (typed +
   handwritten), preserving the original language.
2. Generate a targeted summary **from that transcription** (not from the PDF
   directly), written in Hungarian and focused on the user's requested focus.

Both calls are wrapped with a timeout and limited retries (exponential
backoff). Typed exceptions are raised so ``app.py`` can convert them into
user-facing errors.

Secrets (the API key) and the model name are read from ``config.py``; they are
never hard-coded here and never logged.
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from google import genai
from google.genai import types

import config

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Tunables
# ---------------------------------------------------------------------------
_MAX_ATTEMPTS = 5
_BASE_BACKOFF_SECONDS = 2.0
_BACKOFF_MULTIPLIER = 3.0
_REQUEST_TIMEOUT_SECONDS = 120
_PDF_MIME_TYPE = "application/pdf"
_SUMMARY_LANGUAGE = "magyar (Hungarian)"

_TRANSCRIPTION_INSTRUCTION = (
    "You are an OCR and transcription assistant. Read every page of the "
    "attached PDF and transcribe ALL text exactly as it appears, including "
    "typed text and handwritten notes. Preserve the original reading order, "
    "page breaks, and as much of the document structure as possible: keep "
    "headings, lists, and table contents (do not collapse or lose information "
    "from tables; render tables row by row). Keep the original language of "
    "the document (do not translate). Output only the transcription, with no "
    "commentary, headings, or summary."
)

_SUMMARY_INSTRUCTION = (
    "You are given a transcription of a document. Compress ONLY that "
    "transcription into dense, factual plain text focused on the user's "
    "requested focus below. Keep all concrete information: names, numbers, "
    "dates, measurements, technical terms, actions, decisions, conditions, "
    "requirements, and direct quotes where useful. Strip all introductory, "
    "concluding, explanatory, and meta phrases such as \"The document...\", "
    "\"This document...\", \"The text...\", \"A dokumentum...\", \"A leírás...\", "
    "\"A szöveg...\", \"Ez a dokumentum...\", \"Ez a leírás...\", \"Ez a szöveg...\", "
    "\"the shown works mean that\", \"it follows that\", \"according to the "
    "document\", \"based on the text\", \"the author states\", \"it is "
    "mentioned\". Do not summarize, interpret, infer, or add commentary. "
    "Output only the compressed facts in Hungarian (" + _SUMMARY_LANGUAGE + "), "
    "as a single flowing paragraph with no Markdown, no bullets, no headings, "
    "no sentences framing the source, and no opening or closing phrases. The "
    "result is pasted into a single table cell as the compressed content."
)


# ---------------------------------------------------------------------------
# Typed exceptions
# ---------------------------------------------------------------------------
class AIServiceError(Exception):
    """Base class for all AI service failures."""


class AIConfigurationError(AIServiceError):
    """Raised when the service is misconfigured (e.g. missing API key)."""


class AITimeoutError(AIServiceError):
    """Raised when the Gemini request exceeds the allowed time."""


class AIAPIError(AIServiceError):
    """Raised when the Gemini API returns an error after all retries."""


# ---------------------------------------------------------------------------
# Result container
# ---------------------------------------------------------------------------
@dataclass
class AIResult:
    extracted_text: str
    summary: str


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def extract_and_summarize(
    pdfs: list[tuple[str, bytes]],
    focus: str,
    *,
    correlation_id: str | None = None,
) -> AIResult:
    """Transcribe ``pdfs`` and generate a Hungarian summary from the result.

    ``pdfs`` is a list of ``(filename, raw_bytes)`` tuples. ``focus`` is the
    user's summary focus prompt. ``correlation_id`` is an optional short id used
    only for correlating log lines for a single request.

    Returns an :class:`AIResult`. Raises a subclass of :class:`AIServiceError`
    on failure.
    """
    _validate_inputs(pdfs, focus)

    api_key = getattr(config, "GEMINI_API_KEY", None)
    if not api_key:
        raise AIConfigurationError(
            "Gemini API key is missing. Set GEMINI_API_KEY in your .env file."
        )

    model = getattr(config, "GEMINI_MODEL", "gemini-2.5-flash")
    cid = correlation_id or "-"
    focus_text = focus.strip()

    client = _create_client(api_key)

    # Step 1: transcribe the PDF(s).
    extracted_text = _call_model(
        client,
        model,
        _build_transcription_contents(pdfs),
        cid=cid,
        stage="transcription",
    )

    # Step 2: summarize the transcription (Hungarian, focused).
    summary = _call_model(
        client,
        model,
        _build_summary_contents(focus_text, extracted_text),
        cid=cid,
        stage="summary",
    )

    return AIResult(extracted_text=extracted_text, summary=summary)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _validate_inputs(pdfs: list[tuple[str, bytes]], focus: str) -> None:
    if not pdfs:
        raise AIConfigurationError("No PDF data supplied to the AI service.")
    if not focus or not focus.strip():
        raise AIConfigurationError("Summary focus must be a non-empty string.")


def _create_client(api_key: str) -> genai.Client:
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=_REQUEST_TIMEOUT_SECONDS * 1000),
    )


def _build_transcription_contents(pdfs: list[tuple[str, bytes]]) -> list[types.Content]:
    pdf_parts: list[types.Part] = [
        types.Part.from_bytes(data=data, mime_type=_PDF_MIME_TYPE)
        for _, data in pdfs
    ]
    return [
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(text=_TRANSCRIPTION_INSTRUCTION),
                *pdf_parts,
            ],
        )
    ]


def _build_summary_contents(focus_text: str, extracted_text: str) -> list[types.Content]:
    return [
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(text=_SUMMARY_INSTRUCTION),
                types.Part.from_text(text=f"Summary focus: {focus_text}"),
                types.Part.from_text(text="Transcription:"),
                types.Part.from_text(text=extracted_text),
            ],
        )
    ]


def _generate_text(
    client: genai.Client, model: str, contents: list[types.Content]
) -> str:
    response = client.models.generate_content(model=model, contents=contents)
    return (response.text or "").strip()


def _call_model(
    client: genai.Client,
    model: str,
    contents: list[types.Content],
    *,
    cid: str,
    stage: str,
) -> str:
    """Run a single generate_content call with retries and timeout handling."""
    last_error: Exception | None = None
    for attempt in range(1, _MAX_ATTEMPTS + 1):
        started = time.monotonic()
        try:
            text = _generate_text(client, model, contents)
            if not text:
                raise AIAPIError("Gemini returned an empty response.")

            latency_ms = int((time.monotonic() - started) * 1000)
            logger.info(
                "Gemini API call success cid=%s stage=%s model=%s attempt=%d "
                "latency_ms=%d response_chars=%d",
                cid,
                stage,
                model,
                attempt,
                latency_ms,
                len(text),
            )
            return text

        except Exception as exc:  # noqa: BLE001 - convert to typed error below
            last_error = exc
            _log_failure(exc, cid, stage, model, attempt)
            if attempt >= _MAX_ATTEMPTS:
                break
            _sleep_backoff(attempt)

    _log_exhausted(cid, stage, model, last_error)
    _raise_for_error(last_error)


def _log_failure(
    exc: BaseException, cid: str, stage: str, model: str, attempt: int
) -> None:
    is_timeout = _is_timeout(exc)
    logger.warning(
        "Gemini API %s cid=%s stage=%s model=%s attempt=%d "
        "error_type=%s message=%s",
        "timeout" if is_timeout else "failure",
        cid,
        stage,
        model,
        attempt,
        type(exc).__name__,
        str(exc)[:200],
        exc_info=True,
    )


def _log_exhausted(
    cid: str, stage: str, model: str, last_error: BaseException | None
) -> None:
    logger.error(
        "Gemini API call failed cid=%s stage=%s model=%s attempts=%d error_type=%s",
        cid,
        stage,
        model,
        _MAX_ATTEMPTS,
        type(last_error).__name__ if last_error else "Unknown",
    )


def _raise_for_error(last_error: BaseException | None) -> None:
    if _is_timeout(last_error):
        raise AITimeoutError(
            "The AI service took too long to respond. Please try again."
        ) from last_error
    raise AIAPIError(
        "The AI service could not process the document. Please try again."
    ) from last_error


def _is_timeout(exc: BaseException | None) -> bool:
    """Best-effort detection of a timeout error from the SDK/transport."""
    if exc is None:
        return False
    if isinstance(exc, (AITimeoutError, TimeoutError)):
        return True
    # httpx (used by google-genai) raises httpx.TimeoutException.
    try:
        import httpx  # type: ignore

        if isinstance(exc, httpx.TimeoutException):
            return True
    except Exception:  # noqa: BLE001 - httpx may be unavailable
        pass
    return "timeout" in type(exc).__name__.lower()


def _sleep_backoff(attempt: int) -> None:
    delay = _BASE_BACKOFF_SECONDS * (_BACKOFF_MULTIPLIER ** (attempt - 1))
    time.sleep(delay)