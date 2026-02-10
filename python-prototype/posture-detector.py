from __future__ import annotations

import urllib.request
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
from mediapipe.tasks.python.vision.pose_landmarker import PoseLandmark

MODEL_URL = "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/1/pose_landmarker_full.task"
MODEL_DIR = Path(__file__).resolve().parent / "posture_api" / "models"
MODEL_PATH = MODEL_DIR / "pose_landmarker_full.task"


def ensure_model() -> None:
    if MODEL_PATH.exists():
        return
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    tmp = MODEL_PATH.with_suffix(MODEL_PATH.suffix + ".tmp")
    urllib.request.urlretrieve(MODEL_URL, tmp)  # nosec - fixed, trusted URL
    tmp.replace(MODEL_PATH)


def calculate_angle(a, b, c) -> float:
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


def main() -> None:
    ensure_model()

    landmarker = mp.tasks.vision.PoseLandmarker.create_from_options(
        mp.tasks.vision.PoseLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(MODEL_PATH)),
            running_mode=mp.tasks.vision.RunningMode.IMAGE,
            num_poses=1,
            min_pose_detection_confidence=0.5,
            min_pose_presence_confidence=0.5,
            min_tracking_confidence=0.5,
            output_segmentation_masks=False,
        )
    )

    cap = cv2.VideoCapture(0)

    counter = 0
    stage: str | None = None

    try:
        while cap.isOpened():
            ret, frame_bgr = cap.read()
            if not ret:
                break

            frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
            result = landmarker.detect(mp_image)

            angle: float | None = None

            if result.pose_landmarks:
                lm = result.pose_landmarks[0]
                hip = [lm[PoseLandmark.LEFT_HIP.value].x, lm[PoseLandmark.LEFT_HIP.value].y]
                knee = [lm[PoseLandmark.LEFT_KNEE.value].x, lm[PoseLandmark.LEFT_KNEE.value].y]
                ankle = [
                    lm[PoseLandmark.LEFT_ANKLE.value].x,
                    lm[PoseLandmark.LEFT_ANKLE.value].y,
                ]

                angle = calculate_angle(hip, knee, ankle)

                if angle > 160:
                    stage = "up"
                if angle < 90 and stage == "up":
                    stage = "down"
                    counter += 1

            # Render HUD
            image = frame_bgr.copy()
            cv2.rectangle(image, (0, 0), (320, 110), (0, 0, 0), -1)
            cv2.putText(
                image,
                f"Squats: {counter}",
                (10, 35),
                cv2.FONT_HERSHEY_SIMPLEX,
                1,
                (0, 255, 0),
                2,
            )
            cv2.putText(
                image,
                f"Stage: {stage}",
                (10, 75),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.8,
                (255, 255, 255),
                2,
            )
            if angle is not None:
                cv2.putText(
                    image,
                    f"Knee Angle: {int(angle)}",
                    (10, 105),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (255, 255, 255),
                    2,
                )

            cv2.imshow("Exercise Form Validator", image)
            if cv2.waitKey(10) & 0xFF == ord("q"):
                break
    finally:
        cap.release()
        cv2.destroyAllWindows()
        # Close landmarker native resources
        try:
            landmarker.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
