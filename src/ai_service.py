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

_MEDIA_RESOLUTION = types.MediaResolution.MEDIA_RESOLUTION_MEDIUM
_GENERATION_CONFIG = types.GenerateContentConfig(
    temperature=0.2,
    max_output_tokens=2500,
    thinking_config=types.ThinkingConfig(thinking_level=types.ThinkingLevel.LOW),
    media_resolution=_MEDIA_RESOLUTION,
)

_SUMMARY_ONLY_INSTRUCTION = (
    "You are a precision document analyst. Read the attached Hungarian PDF and "
    "produce a dense, strictly factual Hungarian summary tailored exclusively to "
    "the user's focus.\n\n"
    "CONTENT & ACCURACY RULES:\n"
    "- Relevance filter: Extract ONLY facts directly relevant to the user's "
    "focus. Completely ignore unrelated sections, legal boilerplate, and empty "
    "form fields (such as rows containing only \"/\" or \".......\").\n"
    "- Visual & form parsing: Pay close attention to typography and markings. "
    "For binary choices (such as \"igen / nem\"), inspect font weight/markings "
    "and state ONLY the selected option—never output \"igen / nem\".\n"
    "- High-signal precision: Preserve exact names, institutions, ID/reference "
    "numbers, dates, durations, frequencies, measurements, scores, diagnoses, "
    "conditions, obligations, and short verbatim quotes where exact wording "
    "matters.\n"
    "- Cross-page synthesis: Merge scattered facts across pages in a logical "
    "order (chronological or thematic). Distinguish prior history from current "
    "findings, and prioritize final decisions or recommendations.\n"
    "- Zero extrapolation: Rely strictly on the document. If no information "
    "matches the user's focus, output only: \"A dokumentum nem tartalmaz a "
    "fókuszhoz kapcsolódó információt.\"\n\n"
    "OUTPUT & TOKEN-EFFICIENCY RULES:\n"
    "- Write in tight, information-dense Hungarian using compact phrasing. "
    "Eliminate filler words, redundant subject repetition, and meta-framing "
    "(never start with \"A dokumentum alapján...\", \"Az irat szerint...\", or "
    "\"Összefoglalva...\").\n"
    "- Output plain text only: no Markdown, no asterisks, no bullet points, no "
    "headings, and no line breaks. Return a single, tightly packed paragraph "
    "containing only the extracted facts."
)


# ---------------------------------------------------------------------------
# Typed exceptions
# ---------------------------------------------------------------------------
class AIServiceError(Exception):
    """Base class for all AI service failures."""


class AIConfigurationError(AIServiceError):
    """Raised when the service is misconfigured (e.g. missing API key)."""


class AIInputError(AIServiceError):
    """Raised when user-supplied inputs are invalid (client error)."""


class AITimeoutError(AIServiceError):
    """Raised when the Gemini request exceeds the allowed time."""


class AIAPIError(AIServiceError):
    """Raised when the Gemini API returns an error after all retries."""


# ---------------------------------------------------------------------------
# Result container
# ---------------------------------------------------------------------------
@dataclass
class AIResult:
    summary: str
    transcript: str = ""


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def summarize_pdfs(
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

    if getattr(config, "TESTING", False):
        return AIResult(summary="Summary comes here (now in testing mode).")

    api_key = getattr(config, "GEMINI_API_KEY", None)
    if not api_key:
        raise AIConfigurationError(
            "Gemini API key is missing. Set GEMINI_API_KEY in your .env file."
        )

    model = getattr(config, "GEMINI_MODEL", "gemini-2.5-flash")
    cid = correlation_id or "-"
    focus_text = focus.strip()

    client = _create_client(api_key)

    # Single call: summary only.
    summary = _call_model(
        client,
        model,
        _build_summary_only_contents(pdfs, focus_text),
        cid=cid,
        stage="summary",
    )
    return AIResult(summary=summary)


def transcribe_and_summarize_speech(
    audio_data: bytes,
    focus: str,
    *,
    mime_type: str = "audio/webm",
    correlation_id: str | None = None,
) -> AIResult:
    """Transcribe audio and generate a Hungarian summary from the transcript.

    ``audio_data`` is raw audio bytes (WebM/Opus). ``focus`` is the user's
    summary focus prompt. ``correlation_id`` is an optional short id used
    only for correlating log lines for a single request.

    Returns an :class:`AIResult`. Raises a subclass of :class:`AIServiceError`
    on failure.
    """
    _validate_speech_inputs(audio_data, focus)

    if getattr(config, "TESTING", False):
        return AIResult(summary="Speech summary comes here (now in testing mode).", transcript="Test transcript")

    api_key = getattr(config, "GEMINI_API_KEY", None)
    if not api_key:
        raise AIConfigurationError(
            "Gemini API key is missing. Set GEMINI_API_KEY in your .env file."
        )

    model = getattr(config, "GEMINI_MODEL", "gemini-2.5-flash")
    cid = correlation_id or "-"
    focus_text = focus.strip()

    client = _create_client(api_key)

    # Step 1: Transcribe audio
    transcript = _call_model(
        client,
        model,
        _build_transcription_contents(audio_data, mime_type),
        cid=cid,
        stage="transcription",
    )

    # Step 2: Summarize transcript
    summary = _call_model(
        client,
        model,
        _build_summary_from_transcript_contents(transcript, focus_text),
        cid=cid,
        stage="summary",
    )

    return AIResult(summary=summary, transcript=transcript)



# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _validate_inputs(pdfs: list[tuple[str, bytes]], focus: str) -> None:
    if not pdfs:
        raise AIInputError("No PDF data supplied to the AI service.")
    if not focus or not focus.strip():
        raise AIInputError("Summary focus must be a non-empty string.")


def _validate_speech_inputs(audio_data: bytes, focus: str) -> None:
    if not audio_data:
        raise AIInputError("No audio data supplied to the AI service.")
    if not focus or not focus.strip():
        raise AIInputError("Summary focus must be a non-empty string.")



def _create_client(api_key: str) -> genai.Client:
    return genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=_REQUEST_TIMEOUT_SECONDS * 1000),
    )


def _build_summary_only_contents(pdfs, focus_text):
    pdf_parts = [
        types.Part.from_bytes(data=data, mime_type=_PDF_MIME_TYPE, media_resolution=_MEDIA_RESOLUTION  )
        for _, data in pdfs
    ]
    return [
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(text=_SUMMARY_ONLY_INSTRUCTION),
                types.Part.from_text(text=f"Summary focus: {focus_text}"),
                *pdf_parts,
            ],
        )
    ]


def _generate_text(
    client: genai.Client, model: str, contents: list[types.Content]
):
    response = client.models.generate_content(
        model=model,
        contents=contents,
        config=_GENERATION_CONFIG,
    )
    return response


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
            response = _generate_text(client, model, contents)
            text = (getattr(response, "text", None) or "").strip()
            if not text:
                raise AIAPIError("Gemini returned an empty response.")

            latency_ms = int((time.monotonic() - started) * 1000)
            logger.info(
                "Gemini API call success cid=%s stage=%s model=%s attempt=%d "
                "latency_ms=%d prompt_tokens=%s thoughts_tokens=%s "
                "candidates_tokens=%s",
                cid,
                stage,
                model,
                attempt,
                latency_ms,
                getattr(getattr(response, "usage_metadata", None), "prompt_token_count", None),
                getattr(getattr(response, "usage_metadata", None), "thoughts_token_count", None),
                getattr(getattr(response, "usage_metadata", None), "candidates_token_count", None),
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
        exc_info=True,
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




def _build_transcription_contents(audio_data: bytes, mime_type: str = "audio/webm") -> list[types.Content]:
    return [
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(
                    text=(
                        "Transcribe the attached audio file into plain text. "
                        "Preserve the original language. Return only the transcript."
                    )
                ),
                types.Part.from_bytes(
                    data=audio_data,
                    mime_type=mime_type,
                    media_resolution=_MEDIA_RESOLUTION,
                ),
            ],
        )
    ]


def _build_summary_from_transcript_contents(
    transcript: str, focus_text: str
) -> list[types.Content]:
    return [
        types.Content(
            role="user",
            parts=[
                types.Part.from_text(text=_SUMMARY_ONLY_INSTRUCTION),
                types.Part.from_text(text=f"Transcript: {transcript}"),
                types.Part.from_text(text=f"Summary focus: {focus_text}"),
            ],
        )
    ]


