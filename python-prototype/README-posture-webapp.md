# Posture & Squat Form Web App

This adds a small full‑stack web app on top of the existing `posture-detector.py` prototype.

- **Backend**: FastAPI + MediaPipe Pose (Python)
- **Frontend**: Single‑page HTML/CSS/JS served by the backend

## 1. Install Python dependencies

From the `python-prototype` folder:

```bash
pip install -r requirements.txt
```

> Make sure you’re in the same virtualenv / Python environment you used for the original prototype.

## 2. Run the backend + frontend

From the `python-prototype` folder:

```bash
uvicorn posture_api.main:app --reload
```

Then open your browser at:

```text
http://localhost:8000
```

You should see the **Posture & Squat Form Coach** UI.

## 3. How it works

- The browser uses your webcam (`navigator.mediaDevices.getUserMedia`) and shows a live preview.
- About 3–4 times per second it captures a frame, sends it to the `/analyze` endpoint, and includes the current `counter` and `stage`.
- The FastAPI backend calls `mediapipe` to detect the pose and computes the **left knee angle**.
- Using the same logic as `posture-detector.py`, it:
  - Sets `stage = "up"` when angle \> 160°
  - Increments the squat `counter` and switches to `stage = "down"` when angle \< 90° and previous stage was `"up"`.
- The backend returns the updated `counter`, `stage`, and latest `angle`, which the UI displays.

## 4. API reference

### `POST /analyze`

Multipart form‑data:

- **image**: JPEG/PNG frame (`file` field)
- **counter**: current squat count on the client (integer, defaults to 0)
- **stage**: current stage (`"up"` or `"down"`, optional)

Example `curl`:

```bash
curl -X POST "http://localhost:8000/analyze" \
  -F "image=@frame.jpg" \
  -F "counter=0" \
  -F "stage="
```

Example JSON response:

```json
{
  "angle": 145.3,
  "counter": 3,
  "stage": "up"
}
```

