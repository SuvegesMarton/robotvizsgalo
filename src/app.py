import os

from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

HOST = "127.0.0.1"
PORT = int(os.environ.get("DOCSUPPORTTOOL_PORT", "5000"))
MAX_SIZE = 25 * 1024 * 1024

app.config["MAX_CONTENT_LENGTH"] = MAX_SIZE


@app.get("/")
def index():
    return render_template("index.html")


@app.get("/health")
def health():
    return jsonify({"status": "ok"})


@app.post("/generate")
def generate():
    pdf = request.files.get("pdf")
    focus = (request.form.get("focus") or "").strip()

    if pdf is None or not pdf.filename:
        return jsonify({"error": "Please upload a PDF file."}), 400
    if not pdf.filename.lower().endswith(".pdf"):
        return jsonify({"error": "Only .pdf files are supported."}), 400
    if not pdf.read():
        return jsonify({"error": "The uploaded file is empty."}), 400
    if not focus:
        return jsonify({"error": "Please enter a summary focus."}), 400

    # Placeholder reply. Gemini extraction and .docx generation are not wired
    # up yet; this simply echoes a dummy payload so the UI flow can be tested.
    return jsonify(
        {
            "extracted_text": (
                "Placeholder extracted text.\n\n"
                "This is where the typed and handwritten text from your PDF "
                "will appear once the AI service is connected."
            ),
            "summary": (
                "Placeholder summary.\n\n"
                "This is where the targeted summary for your focus \""
                + focus
                + "\" will appear once the AI service is connected."
            ),
            "filename": "DocSupportTool.docx",
        }
    )


@app.errorhandler(413)
def payload_too_large(_error):
    return jsonify({"error": "The file is too large (max 25 MB)."}), 413


if __name__ == "__main__":
    app.run(host=HOST, port=PORT, debug=False)