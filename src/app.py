import logging
import uuid

from flask import Flask, jsonify, render_template, request, send_file
from io import BytesIO

import ai_service
import config
import doc_service
from logging_config import setup_logging

setup_logging()
logger = logging.getLogger(__name__)

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = config.MAX_SIZE


@app.get("/")
def index():
    return render_template("index.html", testing=config.TESTING, default_pdf_focus=config.DEFAULT_PDF_FOCUS, default_speech_focus=config.DEFAULT_SPEECH_FOCUS)


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


@app.post("/process-pdf")
def process_pdf():
    cid = uuid.uuid4().hex[:8]
    pdfs = request.files.getlist("pdf")
    focus = (request.form.get("focus") or "").strip()

    if not pdfs or not any(p.filename for p in pdfs):
        return jsonify({"error": "Please upload at least one PDF file."}), 400

    loaded: list[tuple[str, bytes]] = []
    for pdf in pdfs:
        if not pdf.filename:
            continue
        if not pdf.filename.lower().endswith(".pdf"):
            logger.warning("Upload validation failure cid=%s reason=bad_type", cid)
            return jsonify({"error": f"Only .pdf files are supported. Invalid file: {pdf.filename}"}), 400
        data = pdf.read()
        if not data:
            logger.warning("Upload validation failure cid=%s reason=empty", cid)
            return jsonify({"error": f"The uploaded file is empty: {pdf.filename}"}), 400
        logger.info(
            "Document upload received cid=%s filename=%s size_bytes=%d content_type=%s",
            cid,
            pdf.filename,
            len(data),
            pdf.mimetype,
        )
        loaded.append((pdf.filename, data))

    if not focus:
        return jsonify({"error": "Please enter a summary focus."}), 400

    try:
        result = ai_service.summarize_pdfs(loaded, focus, correlation_id=cid)
    except ai_service.AIInputError as exc:
        return jsonify({"error": str(exc)}), 400
    except ai_service.AIConfigurationError as exc:
        logger.error("AI service misconfigured cid=%s error_type=%s", cid, type(exc).__name__)
        return jsonify({"error": str(exc)}), 500
    except ai_service.AITimeoutError as exc:
        return jsonify({"error": str(exc)}), 504
    except ai_service.AIServiceError as exc:
        logger.error(
            "AI service failure cid=%s error_type=%s", cid, type(exc).__name__, exc_info=True
        )
        return jsonify({"error": str(exc)}), 502

    return jsonify(
        {
            "summary": result.summary,
            "filename": "DocSupportTool.docx",
        }
    )


@app.post("/process-speech")
def process_speech():
    cid = uuid.uuid4().hex[:8]
    audio_file = request.files.get("audio")
    focus = (request.form.get("focus") or "").strip()

    if not audio_file or not audio_file.filename:
        return jsonify({"error": "Please upload an audio file."}), 400

    if not focus:
        return jsonify({"error": "Please enter a summary focus."}), 400

    audio_data = audio_file.read()
    if not audio_data:
        logger.warning("Speech upload validation failure cid=%s reason=empty", cid)
        return jsonify({"error": "The uploaded audio file is empty."}), 400

    logger.info(
        "Speech upload received cid=%s filename=%s size_bytes=%d content_type=%s",
        cid,
        audio_file.filename,
        len(audio_data),
        audio_file.mimetype,
    )

    try:
        result = ai_service.transcribe_and_summarize_speech(audio_data, focus, mime_type=audio_file.mimetype or "audio/webm", correlation_id=cid)
    except ai_service.AIInputError as exc:
        return jsonify({"error": str(exc)}), 400
    except ai_service.AIConfigurationError as exc:
        logger.error("AI service misconfigured cid=%s error_type=%s", cid, type(exc).__name__)
        return jsonify({"error": str(exc)}), 500
    except ai_service.AITimeoutError as exc:
        return jsonify({"error": str(exc)}), 504
    except ai_service.AIServiceError as exc:
        logger.error(
            "AI service failure cid=%s error_type=%s", cid, type(exc).__name__, exc_info=True
        )
        return jsonify({"error": str(exc)}), 502

    return jsonify(
        {
            "transcript": result.transcript,
            "summary": result.summary,
        }
    )


@app.post("/download")
def download():
    cid = uuid.uuid4().hex[:8]
    payload = request.get_json(silent=True) or request.form
    summary = (payload.get("summary") or "").strip()
    speech_summary = (payload.get("speech_summary") or "").strip()

    if not summary and not speech_summary:
        return jsonify({"error": "There is no content to download."}), 400

    data = doc_service.build_docx(
        summary, speech_summary=speech_summary, correlation_id=cid
    )
    logger.info("Document download served cid=%s size_bytes=%d", cid, len(data))
    return send_file(
        BytesIO(data),
        mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        as_attachment=True,
        download_name="DocSupportTool.docx",
    )


@app.errorhandler(413)
def payload_too_large(_error):
    return jsonify({"error": "The file is too large (max 25 MB)."}), 413


if __name__ == "__main__":
    logger.info("Server start host=%s port=%s", config.HOST, config.PORT)
    app.run(host=config.HOST, port=config.PORT, debug=config.TESTING)