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
const loadingStatus = document.getElementById("loading-status");
const results = document.getElementById("results");
const summaryText = document.getElementById("summary-text");
const downloadBtn = document.getElementById("download-btn");

const micRecordBtn = document.getElementById("mic-record-btn");
const micStopBtn = document.getElementById("mic-stop-btn");
const micStatus = document.getElementById("mic-status");
const transcribeBtn = document.getElementById("transcribe-btn");
const transcriptText = document.getElementById("transcript-text");
const speechSummaryText = document.getElementById("speech-summary-text");
const speechFocusInput = document.getElementById("speech-focus-input");
const speechErrorMessage = document.getElementById("speech-error-message");
const transcriptSection = document.getElementById("transcript-section");
const speechSummarySection = document.getElementById("speech-summary-section");
const transcriptToggleWrap = document.getElementById("transcript-toggle-wrap");

let selectedFiles = [];

let mediaRecorder = null;
let audioChunks = [];
let recordedBlob = null;

function showError(message) {
  errorMessage.textContent = message;
  errorMessage.hidden = false;
}

function clearError() {
  errorMessage.hidden = true;
  errorMessage.textContent = "";
}

function showSpeechError(message) {
  speechErrorMessage.textContent = message;
  speechErrorMessage.hidden = false;
}

function clearSpeechError() {
  speechErrorMessage.hidden = true;
  speechErrorMessage.textContent = "";
}

function formatSize(bytes) {
  if (bytes < 1024) return bytes + " B";
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
  return (bytes / (1024 * 1024)).toFixed(1) + " MB";
}

function updateFileList() {
  clearError();

  if (selectedFiles.length === 0) {
    fileMeta.hidden = true;
    dropTitle.textContent = "Drag & drop PDFs here";
    dropHint.textContent = "or click to browse (max 25 MB each)";
    return;
  }

  const names = selectedFiles.map(f => f.name).join("\n");
  const totalSize = selectedFiles.reduce((sum, f) => sum + f.size, 0);
  dropTitle.textContent = selectedFiles.length === 1 ? selectedFiles[0].name : selectedFiles.map(f => f.name).join("\n");
  dropHint.textContent = "Click to choose different files";
  fileMeta.textContent = `${formatSize(totalSize)} · ${selectedFiles.length} file(s) ready`;
  fileMeta.hidden = false;
}

function validateFiles(files) {
  for (const file of files) {
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      showError("Only .pdf files are supported.");
      return false;
    }
    if (file.size === 0) {
      showError("One of the selected files is empty.");
      return false;
    }
    if (file.size > MAX_SIZE) {
      showError("One or more files are too large (max 25 MB each).");
      return false;
    }
  }
  return true;
}

dropZone.addEventListener("click", () => pdfInput.click());
dropZone.addEventListener("keydown", (event) => {
  if (event.key === "Enter" || event.key === " ") {
    event.preventDefault();
    pdfInput.click();
  }
});

pdfInput.addEventListener("change", () => {
  const files = Array.from(pdfInput.files);
  if (validateFiles(files)) {
    selectedFiles = files;
    updateFileList();
  }
  pdfInput.value = "";
});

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
  const files = Array.from(event.dataTransfer.files);
  if (validateFiles(files)) {
    selectedFiles = files;
    updateFileList();
  }
});

function updateMicState(recording) {
  micRecordBtn.disabled = recording;
  micStopBtn.disabled = !recording;
  transcribeBtn.disabled = !recordedBlob || recording;
  if (recording) {
    micStatus.textContent = "Recording…";
    micStatus.classList.add("recording");
  } else {
    micStatus.textContent = recordedBlob
      ? `${formatSize(recordedBlob.size)} recorded`
      : "No audio recorded";
    micStatus.classList.remove("recording");
  }
}

micRecordBtn.addEventListener("click", async () => {
  clearSpeechError();
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    showSpeechError("Your browser does not support microphone recording.");
    return;
  }
  if (!window.MediaRecorder) {
    showSpeechError("Your browser does not support audio recording.");
    return;
  }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    audioChunks = [];
    mediaRecorder = new MediaRecorder(stream);
    mediaRecorder.ondataavailable = (event) => {
      if (event.data.size > 0) {
        audioChunks.push(event.data);
      }
    };
    mediaRecorder.onstop = () => {
      stream.getTracks().forEach((track) => track.stop());
      recordedBlob = new Blob(audioChunks, { type: "audio/webm" });
      updateMicState(false);
    };
    mediaRecorder.onerror = () => {
      showSpeechError("Recording failed.");
      stream.getTracks().forEach((track) => track.stop());
      updateMicState(false);
    };
    mediaRecorder.start();
    updateMicState(true);
  } catch (error) {
    showSpeechError("Could not access the microphone. Please allow microphone access.");
  }
});

micStopBtn.addEventListener("click", () => {
  if (mediaRecorder && mediaRecorder.state !== "inactive") {
    mediaRecorder.stop();
  }
});

transcribeBtn.addEventListener("click", async () => {
  clearSpeechError();

  if (!recordedBlob) {
    showSpeechError("Please record audio first.");
    return;
  }

  const focus = speechFocusInput.value.trim();
  if (!focus) {
    showSpeechError("Please enter a summary focus.");
    return;
  }

  transcriptText.value = "";
  speechSummaryText.value = "";
  setLoading(true, "Transcribing speech… this may take a moment.");
  transcribeBtn.disabled = true;

  try {
    const data = new FormData();
    data.append("audio", recordedBlob, "speech.webm");
    data.append("focus", focus);

    const response = await fetch("/transcribe-speech", {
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
      throw new Error(payload.error || "Failed to transcribe speech.");
    }

    transcriptText.value = payload.transcript || "";
    speechSummaryText.value = payload.summary || "";
    transcriptToggleWrap.hidden = false;
    transcriptSection.hidden = false;
    speechSummarySection.hidden = false;
    transcriptToggleWrap.setAttribute("aria-expanded", "true");
  } catch (error) {
    showSpeechError(error.message || "Failed to transcribe speech.");
  } finally {
    setLoading(false);
    transcribeBtn.disabled = false;
  }
});

transcriptToggleWrap.addEventListener("click", () => {
  const expanded = transcriptToggleWrap.getAttribute("aria-expanded") === "true";
  transcriptToggleWrap.setAttribute("aria-expanded", String(!expanded));
  transcriptSection.hidden = expanded;
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearError();

  if (selectedFiles.length === 0) {
    showError("Please upload at least one PDF file.");
    return;
  }

  const focus = focusInput.value.trim();
  if (!focus) {
    showError("Please enter a summary focus.");
    return;
  }

  const data = new FormData();
  selectedFiles.forEach(file => data.append("pdf", file));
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

    summaryText.value = payload.summary || "";
    results.hidden = false;
    results.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (error) {
    showError(error.message || "Failed to process the document.");
  } finally {
    setLoading(false);
  }
});

let loadingTimer = null;

function setLoading(isLoading, statusText) {
  loading.hidden = !isLoading;
  generateBtn.disabled = isLoading;
  transcribeBtn.disabled = isLoading;
  if (isLoading) {
    loadingStatus.textContent = statusText || "Processing your document… this may take a moment.";
  }
}

downloadBtn.addEventListener("click", async () => {
  const summary = summaryText.value;
  const speechSummary = speechSummaryText.value;
  if (!summary.trim() && !speechSummary.trim()) {
    showError("There is nothing to download yet.");
    return;
  }

  clearError();
  const originalLabel = downloadBtn.textContent;
  downloadBtn.disabled = true;
  downloadBtn.textContent = "Preparing…";

  try {
    const response = await fetch("/download", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ summary, speech_summary: speechSummary }),
    });

    if (!response.ok) {
      let message = "Failed to generate the document.";
      try {
        const payload = await response.json();
        message = payload.error || message;
      } catch (parseError) {
        // ignore parse errors, keep default message
      }
      throw new Error(message);
    }

    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "DocSupportTool.docx";
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  } catch (error) {
    showError(error.message || "Failed to download the document.");
  } finally {
    downloadBtn.disabled = false;
    downloadBtn.textContent = originalLabel;
  }
});