const video = document.getElementById("video");
const canvas = document.getElementById("canvas");
const startScreenButton = document.getElementById("startScreenButton");
const startScreen = document.getElementById("startScreen");
const mainApp = document.getElementById("mainApp");
const endScreen = document.getElementById("endScreen");
const endSquatCount = document.getElementById("endSquatCount");
const endXp = document.getElementById("endXp");
const continueButton = document.getElementById("continueButton");
const restartButton = document.getElementById("restartButton");
const endWorkoutButton = document.getElementById("endWorkoutButton");
const counterEl = document.getElementById("counter");
const stageEl = document.getElementById("stage");
const angleEl = document.getElementById("angle");
const statusDot = document.getElementById("connectionStatus");
const statusText = document.getElementById("statusText");
const overlayStatus = document.getElementById("overlayStatus");
const progressBar = document.getElementById("progressBar");
const stopwatchDisplay = document.getElementById("stopwatchDisplay");
const stopwatchStat = document.getElementById("stopwatchStat");

const XP_PER_SQUAT = 10;

let streaming = false;
let stream = null;
let counter = 0;
let stage = null;
let loopHandle = null;
let stopwatchStartTime = null;
let stopwatchInterval = null;

function setStatus(mode, text) {
  statusDot.classList.remove("status-dot--idle", "status-dot--live", "status-dot--error");

  if (mode === "live") {
    statusDot.classList.add("status-dot--live");
  } else if (mode === "error") {
    statusDot.classList.add("status-dot--error");
  } else {
    statusDot.classList.add("status-dot--idle");
  }

  if (typeof text === "string") {
    statusText.textContent = text;
  }
}

function formatStopwatch(ms) {
  const totalSeconds = Math.floor(ms / 1000);
  const mins = Math.floor(totalSeconds / 60);
  const secs = totalSeconds % 60;
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

function stopwatchTick() {
  if (stopwatchStartTime == null) return;
  const elapsed = Date.now() - stopwatchStartTime;
  const str = formatStopwatch(elapsed);
  stopwatchDisplay.textContent = str;
  if (stopwatchStat) stopwatchStat.textContent = str;
}

function startStopwatch() {
  if (stopwatchStartTime != null) return;
  stopwatchStartTime = Date.now();
  stopwatchTick();
  stopwatchInterval = setInterval(stopwatchTick, 100);
}

function pauseStopwatch() {
  if (stopwatchInterval) {
    clearInterval(stopwatchInterval);
    stopwatchInterval = null;
  }
}

function resumeStopwatch() {
  if (stopwatchStartTime == null || stopwatchInterval != null) return;
  stopwatchTick();
  stopwatchInterval = setInterval(stopwatchTick, 100);
}

function stopStopwatch() {
  pauseStopwatch();
  stopwatchStartTime = null;
  stopwatchDisplay.textContent = "0:00";
  if (stopwatchStat) stopwatchStat.textContent = "0:00";
}

function resetStopwatch() {
  stopStopwatch();
}

async function startCamera() {
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: { width: { ideal: 1280 }, height: { ideal: 720 } },
      audio: false,
    });
    video.srcObject = stream;
    streaming = true;
    overlayStatus.textContent = "Camera live · Sending frames to coach";
    setStatus("live", "Streaming frames to backend…");
  } catch (error) {
    console.error("Error accessing camera", error);
    setStatus("error", "Could not access camera. Check permissions.");
    overlayStatus.textContent = "Camera error";
    throw error;
  }
}

async function stopCamera() {
  streaming = false;
  if (loopHandle) {
    clearTimeout(loopHandle);
    loopHandle = null;
  }
  if (stream) {
    stream.getTracks().forEach((t) => t.stop());
    stream = null;
  }
  overlayStatus.textContent = "Session stopped";
  setStatus("idle", "Session stopped.");
}

function showEndScreen() {
  pauseStopwatch();
  endSquatCount.innerHTML = `You did <strong>${counter}</strong> squats`;
  endXp.innerHTML = `You earned <strong>${counter * XP_PER_SQUAT}</strong> XP`;
  endScreen.classList.remove("hidden");
}

function hideEndScreen() {
  endScreen.classList.add("hidden");
}

async function sendFrame() {
  if (!streaming) return;

  if (!canvas.width || !canvas.height) {
    canvas.width = video.videoWidth || 640;
    canvas.height = video.videoHeight || 360;
  }

  const ctx = canvas.getContext("2d");
  ctx.drawImage(video, 0, 0, canvas.width, canvas.height);

  const blob = await new Promise((resolve) =>
    canvas.toBlob(resolve, "image/jpeg", 0.6)
  );
  if (!blob) {
    loopHandle = setTimeout(sendFrame, 300);
    return;
  }

  const formData = new FormData();
  formData.append("image", blob, "frame.jpg");
  formData.append("counter", String(counter));
  formData.append("stage", stage ?? "");

  try {
    const response = await fetch("/analyze", {
      method: "POST",
      body: formData,
    });

    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`);
    }

    const data = await response.json();
    counter = data.counter ?? counter;
    stage = data.stage ?? stage;

    counterEl.textContent = String(counter);
    stageEl.textContent = stage || "-";
    if (data.angle != null) {
      angleEl.textContent = `${Math.round(data.angle)}°`;
    } else {
      angleEl.textContent = "-°";
    }

    // Start stopwatch on first squat
    if (counter === 1) {
      startStopwatch();
    }

    // Progress bar (1% per squat, cap at 100%)
    const progress = Math.min(100, counter);
    progressBar.style.width = `${progress}%`;
  } catch (error) {
    console.error("Error sending frame", error);
    setStatus("error", "Lost connection to backend. Retrying…");
  } finally {
    if (streaming) {
      loopHandle = setTimeout(sendFrame, 260);
    }
  }
}

startScreenButton.addEventListener("click", async () => {
  startScreen.classList.add("hidden");
  mainApp.classList.remove("hidden");

  counter = 0;
  stage = null;
  resetStopwatch();
  counterEl.textContent = "0";
  stageEl.textContent = "-";
  angleEl.textContent = "-°";
  progressBar.style.width = "0%";
  hideEndScreen();

  setStatus("idle", "Requesting camera access…");
  overlayStatus.textContent = "Requesting camera…";

  try {
    await startCamera();
    sendFrame();
  } catch {
    startScreen.classList.remove("hidden");
    mainApp.classList.add("hidden");
  }
});

endWorkoutButton.addEventListener("click", async () => {
  await stopCamera();
  showEndScreen();
});

continueButton.addEventListener("click", async () => {
  hideEndScreen();
  resumeStopwatch();
  setStatus("idle", "Requesting camera…");
  overlayStatus.textContent = "Camera live · Sending frames to coach";
  try {
    await startCamera();
    sendFrame();
  } catch (e) {
    console.error(e);
    setStatus("error", "Could not access camera.");
  }
});

restartButton.addEventListener("click", () => {
  hideEndScreen();
  mainApp.classList.add("hidden");
  startScreen.classList.remove("hidden");
  counter = 0;
  stage = null;
  resetStopwatch();
  counterEl.textContent = "0";
  stageEl.textContent = "-";
  angleEl.textContent = "-°";
  progressBar.style.width = "0%";
});

window.addEventListener("beforeunload", () => {
  if (streaming) {
    stopCamera();
  }
});
