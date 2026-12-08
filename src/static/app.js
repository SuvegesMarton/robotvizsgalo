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
const audioInput = document.getElementById("audio-input");
const audioBrowseBtn = document.getElementById("audio-browse-btn");
const audioFileName = document.getElementById("audio-file-name");
const transcribeBtn = document.getElementById("transcribe-btn");
const transcriptText = document.getElementById("transcript-text");
const speechSummaryText = document.getElementById("speech-summary-text");
const speechFocusInput = document.getElementById("speech-focus-input");
const speechErrorMessage = document.getElementById("speech-error-message");
const transcriptSection = document.getElementById("transcript-section");
const speechSummarySection = document.getElementById("speech-summary-section");
const transcriptLabel = transcriptSection?.querySelector(".field-label");

let selectedFiles = [];

let mediaRecorder = null;
let audioChunks = [];
let recordedBlob = null;
let uploadedAudioBlob = null;

function hasAudioUpload() {
  return !!(audioInput && audioBrowseBtn);
}

function showError(target, message) {
  target.textContent = message;
  target.hidden = false;
}

function clearError(target) {
  target.hidden = true;
  target.textContent = "";
}

function formatSize(bytes) {
  if (bytes < 1024) return bytes + " B";
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
  return (bytes / (1024 * 1024)).toFixed(1) + " MB";
}

function updateFileList() {
  clearError(errorMessage);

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
      showError(errorMessage, "Only .pdf files are supported.");
      return false;
    }
    if (file.size === 0) {
      showError(errorMessage, "One of the selected files is empty.");
      return false;
    }
    if (file.size > MAX_SIZE) {
      showError(errorMessage, "One or more files are too large (max 25 MB each).");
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
  const hasAudio = recordedBlob || uploadedAudioBlob;
  transcribeBtn.disabled = !hasAudio || recording;
  if (recording) {
    micStatus.textContent = "Recording…";
    micStatus.classList.add("recording");
  } else {
    const blob = recordedBlob || uploadedAudioBlob;
    micStatus.textContent = blob
      ? `${formatSize(blob.size)} ready`
      : "No audio recorded";
    micStatus.classList.remove("recording");
  }
}

if (hasAudioUpload()) {
  audioBrowseBtn.addEventListener("click", () => audioInput.click());

  audioInput.addEventListener("change", () => {
    clearError(speechErrorMessage);
    const file = audioInput.files[0];
    if (!file) return;

    if (!file.type.startsWith("audio/")) {
      showError(speechErrorMessage, "Please select an audio file.");
      audioInput.value = "";
      return;
    }

    if (file.size > MAX_SIZE) {
      showError(speechErrorMessage, "Audio file too large (max 25 MB).");
      audioInput.value = "";
      return;
    }

    uploadedAudioBlob = file;
    recordedBlob = null; // Clear recorded audio when file is uploaded
    audioFileName.textContent = `${file.name} (${formatSize(file.size)})`;
    audioFileName.hidden = false;
    updateMicState(false);
    audioInput.value = "";
  });
}

micRecordBtn.addEventListener("click", async () => {
  clearError(speechErrorMessage);
  if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
    showError(speechErrorMessage, "Your browser does not support microphone recording.");
    return;
  }
  if (!window.MediaRecorder) {
    showError(speechErrorMessage, "Your browser does not support audio recording.");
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
      showError(speechErrorMessage, "Recording failed.");
      stream.getTracks().forEach((track) => track.stop());
      updateMicState(false);
    };
    mediaRecorder.start();
    updateMicState(true);
  } catch (error) {
    showError(speechErrorMessage, "Could not access the microphone. Please allow microphone access.");
  }
});

micStopBtn.addEventListener("click", () => {
  if (mediaRecorder && mediaRecorder.state !== "inactive") {
    mediaRecorder.stop();
  }
});

transcribeBtn.addEventListener("click", async () => {
  clearError(speechErrorMessage);

  const audioBlob = recordedBlob || uploadedAudioBlob;
  if (!audioBlob) {
    showError(speechErrorMessage, "Please record audio or upload an audio file first.");
    return;
  }

  const focus = speechFocusInput.value.trim();
  if (!focus) {
    showError(speechErrorMessage, "Please enter a summary focus.");
    return;
  }

  transcriptText.value = "";
  speechSummaryText.value = "";
  setLoading(true, "Transcribing speech… this may take a moment.");
  transcribeBtn.disabled = true;

  try {
    const data = new FormData();
    data.append("audio", audioBlob, recordedBlob ? "speech.webm" : "uploaded.webm");
    data.append("focus", focus);

    const response = await fetch("/process-speech", {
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
    speechSummarySection.hidden = false;
  } catch (error) {
    showError(speechErrorMessage, error.message || "Failed to transcribe speech.");
  } finally {
    setLoading(false);
    transcribeBtn.disabled = false;
  }
});

transcriptLabel?.addEventListener("click", () => {
  const expanded = transcriptLabel.getAttribute("aria-expanded") === "true";
  transcriptLabel.setAttribute("aria-expanded", String(!expanded));
  transcriptText.hidden = expanded;
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  clearError(errorMessage);

  if (selectedFiles.length === 0) {
    showError(errorMessage, "Please upload at least one PDF file.");
    return;
  }

  const focus = focusInput.value.trim();
  if (!focus) {
    showError(errorMessage, "Please enter a summary focus.");
    return;
  }

  const data = new FormData();
  selectedFiles.forEach(file => data.append("pdf", file));
  data.append("focus", focus);

  setLoading(true);
  results.hidden = true;

  try {
    const response = await fetch("/process-pdf", {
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
    showError(errorMessage, error.message || "Failed to process the document.");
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
    showError(errorMessage, "There is nothing to download yet.");
    return;
  }

  clearError(errorMessage);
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
    showError(errorMessage, error.message || "Failed to download the document.");
  } finally {
    downloadBtn.disabled = false;
    downloadBtn.textContent = originalLabel;
  }
});