"""Word document generation for DocSupportTool.

Builds a clean ``.docx`` document **in memory** (``BytesIO``) from the
extracted text and the summary. No temporary files are written to the user's
machine. Returns the raw bytes for ``app.py`` to serve as a download.
"""

from __future__ import annotations

import logging
from io import BytesIO

from docx import Document
from docx.shared import Pt

logger = logging.getLogger(__name__)

_DEFAULT_FILENAME = "DocSupportTool.docx"


def build_docx(
    summary: str,
    *,
    speech_summary: str = "",
    filename: str = _DEFAULT_FILENAME,
    correlation_id: str | None = None,
) -> bytes:
    """Return a ``.docx`` document as bytes containing the summary. ``filename`` is used only for logging/correlation.
    """
    cid = correlation_id or "-"

    document = Document()

    if summary:
        document.add_heading("Summary", level=1)
        _add_body(document, summary)

    if speech_summary:
        document.add_heading("Speech Summary", level=1)
        _add_body(document, speech_summary)

    buffer = BytesIO()
    document.save(buffer)
    data = buffer.getvalue()

    logger.info(
        "Document generated cid=%s filename=%s size_bytes=%d",
        cid,
        filename,
        len(data),
    )
    return data


def _add_body(document: Document, text: str) -> None:
    """Add text to the document, one paragraph per line, skipping blanks."""
    if not text or not text.strip():
        document.add_paragraph("(empty)")
        return
    for line in text.splitlines():
        paragraph = document.add_paragraph(line)
        for run in paragraph.runs:
            run.font.size = Pt(11)