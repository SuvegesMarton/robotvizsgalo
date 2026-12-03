const MAX_SIZE = 25 * 1024 * 1024;

const form = document.getElementById("generate-form");
const dropZone = document.getElementById("drop-zone");
const pdfInput = document.getElementById("pdf-input");
const dropTitle = document.getElementById("drop-zone-title");
const dropHint = document.getElementById("drop-zone-hint");
const fileMeta = document.getElementById("file-meta");
const focusInput = document.getElementById("focus-input");
const generateBtn = document.getElementById("generate-btn");
const errorMessage = document.getElementById("error-message");
const loading = document.getElementById("loading");
const results = document.getElementById("results");
const extractedText = document.getElementById("extracted-text");
const summaryText = document.getElementById("summary-text");
const downloadBtn = document.getElementById("download-btn");

let selectedFile = null;

function showError(message) {
  errorMessage.textContent = message;
  errorMessage.hidden = false;
}

function clearError() {
  errorMessage.hidden = true;
  errorMessage.textContent = "";
}

function formatSize(bytes) {
  if (bytes < 1024) return bytes + " B";
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
  return (bytes / (1024 * 1024)).toFixed(1) + " MB";
}

function setFile(file) {
  clearError();

  if (!file) {
    selectedFile = null;
    fileMeta.hidden = true;
    dropTitle.textContent = "Drag & drop a PDF here";
    dropHint.textContent = "or click to browse (max 25 MB)";
    return;
  }

  if (!file.name.toLowerCase().endsWith(".pdf")) {
    showError("Only .pdf files are supported.");
    return;
  }
  if (file.size === 0) {
    showError("The selected file is empty.");
    return;
  }
  if (file.size > MAX_SIZE) {
    showError("The file is too large (max 25 MB).");
    return;
  }

  selectedFile = file;
  dropTitle.textContent = file.name;
  dropHint.textContent = "Click to choose a different file";
  fileMeta.textContent = formatSize(file.size) + " \u00b7 ready";
  fileMeta.hidden = false;
}

dropZone.addEventListener("click", () => pdfInput.click());
dropZone.addEventListener("keydown", (event) => {
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault();
    pdfInput.click();
  }
});

pdfInput.addEventListener("change", () => setFile(pdfInput.files[0]));

["dragenter", "dragover"].forEach((type) =>
  dropZone.addEventListener(type, (event) => {
    event.preventDefault();
    dropZone.classList.add("is-dragover");
  })
);

["dragleave", "drop"].forEach((type) =>
  dropZone.addEventListener(type, (event) => {
    event.preventDefault();
    dropZone.classList.remove("is-dragover");
  })
);

dropZone.addEventListener("drop", (event) => {
  const file = event.dataTransfer.files[0];
  setFile(file);
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearError();

  if (!selectedFile) {
    showError("Please upload a PDF file.");
    return;
  }

  const focus = focusInput.value.trim();
  if (!focus) {
    showError("Please enter a summary focus.");
    return;
  }

  const data = new FormData();
  data.append("pdf", selectedFile);
  data.append("focus", focus);

  setLoading(true);
  results.hidden = true;

  try {
    const response = await fetch("/generate", {
      method: "POST",
      body: data,
    });

    let payload;
    try {
      payload = await response.json();
    } catch (parseError) {
      throw new Error("Unexpected response from the server.");
    }

    if (!response.ok) {
      throw new Error(payload.error || "Something went wrong. Please try again.");
    }

    extractedText.value = payload.extracted_text || "";
    summaryText.value = payload.summary || "";
    results.hidden = false;
    results.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    showError(error.message || "Failed to process the document.");
  } finally {
    setLoading(false);
  }
});

function setLoading(isLoading) {
  loading.hidden = !isLoading;
  generateBtn.disabled = isLoading;
}

downloadBtn.addEventListener("click", () => {
  const title = "Extracted Text";
  const escapeHtml = (text) =>
    text
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");

  const html =
    "<!DOCTYPE html><html><head><meta charset='UTF-8'></head><body>" +
    "<h1>" + title + "</h1>" +
    "<pre>" + escapeHtml(extractedText.value) + "</pre>" +
    "<h1>Summary</h1>" +
    "<pre>" + escapeHtml(summaryText.value) + "</pre>" +
    "</body></html>";

  const blob = new Blob([html], { type: "application/msword" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "DocSupportTool.doc";
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
});