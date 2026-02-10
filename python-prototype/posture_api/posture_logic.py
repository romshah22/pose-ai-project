from __future__ import annotations

import threading
import urllib.request
from pathlib import Path
from typing import Any, Dict, Literal, Optional

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks.python.vision.pose_landmarker import PoseLandmark


Stage = Optional[Literal["up", "down"]]

_MODEL_URL = "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/1/pose_landmarker_full.task"
_MODEL_DIR = Path(__file__).resolve().parent / "models"
_MODEL_PATH = _MODEL_DIR / "pose_landmarker_full.task"

_landmarker_lock = threading.Lock()
_landmarker: Optional["mp.tasks.vision.PoseLandmarker"] = None


def _ensure_model_file() -> None:
    """
    Make sure the PoseLandmarker `.task` model exists on disk.

    Newer MediaPipe Python distributions ship only the `tasks` API (no
    `mp.solutions.*`). PoseLandmarker requires an external model asset.
    """
    if _MODEL_PATH.exists():
        return

    _MODEL_DIR.mkdir(parents=True, exist_ok=True)
    tmp = _MODEL_PATH.with_suffix(_MODEL_PATH.suffix + ".tmp")
    urllib.request.urlretrieve(_MODEL_URL, tmp)  # nosec - fixed, trusted URL
    tmp.replace(_MODEL_PATH)


def _get_landmarker() -> "mp.tasks.vision.PoseLandmarker":
    global _landmarker
    if _landmarker is not None:
        return _landmarker

    with _landmarker_lock:
        if _landmarker is not None:
            return _landmarker

        _ensure_model_file()

        options = mp.tasks.vision.PoseLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(_MODEL_PATH)),
            running_mode=mp.tasks.vision.RunningMode.IMAGE,
            num_poses=1,
            min_pose_detection_confidence=0.5,
            min_pose_presence_confidence=0.5,
            min_tracking_confidence=0.5,
            output_segmentation_masks=False,
        )
        _landmarker = mp.tasks.vision.PoseLandmarker.create_from_options(options)
        return _landmarker


def calculate_angle(a, b, c) -> float:
    """Calculate the angle (in degrees) between three points a-b-c."""
    a = np.array(a)
    b = np.array(b)
    c = np.array(c)

    radians = np.arctan2(c[1] - b[1], c[0] - b[0]) - np.arctan2(
        a[1] - b[1], a[0] - b[0]
    )
    angle = np.abs(radians * 180.0 / np.pi)
    if angle > 180:
        angle = 360 - angle
    return float(angle)


def analyze_frame(image_bytes: bytes, counter: int = 0, stage: Stage = None) -> Dict[str, Any]:
    """
    Analyze a single image frame and update squat counter and stage.

    Stateless aside from the provided counter/stage values.
    """
    # Decode image bytes into OpenCV BGR image
    nparr = np.frombuffer(image_bytes, np.uint8)
    frame_bgr = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    if frame_bgr is None:
        raise ValueError("Could not decode image")

    # Convert to RGB for MediaPipe Tasks
    frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)

    landmarker = _get_landmarker()
    result = landmarker.detect(mp_image)

    angle: Optional[float] = None

    if result.pose_landmarks:
        lm = result.pose_landmarks[0]  # single pose

        hip = [lm[PoseLandmark.LEFT_HIP.value].x, lm[PoseLandmark.LEFT_HIP.value].y]
        knee = [lm[PoseLandmark.LEFT_KNEE.value].x, lm[PoseLandmark.LEFT_KNEE.value].y]
        ankle = [lm[PoseLandmark.LEFT_ANKLE.value].x, lm[PoseLandmark.LEFT_ANKLE.value].y]

        angle = calculate_angle(hip, knee, ankle)

        # Replicate original squat counting logic
        if angle > 160:
            stage = "up"
        if angle < 90 and stage == "up":
            stage = "down"
            counter += 1

    return {"angle": angle, "counter": counter, "stage": stage}

