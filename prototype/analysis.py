"""The report's speech and visual pipeline on a recording, without the website."""
import asyncio
import math
import os
import sys
import urllib.request
from typing import Any, Dict, Optional

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.services.nlp_service import lexical_analysis, semantic_similarity  # noqa: E402
from src.services.speech_provider import get_speech_provider  # noqa: E402
from src.services.speech_service import calculate_speech_metrics  # noqa: E402

MODEL_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "models")
MODELS = {
    "face_landmarker.task": "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task",
    "pose_landmarker_lite.task": "https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_lite/float16/1/pose_landmarker_lite.task",
}


def analyze_speech(path: str, question: str = "") -> Dict[str, Any]:
    result = asyncio.run(get_speech_provider().transcribe_audio(path))
    transcript = result["transcript"]
    return {
        "transcript": transcript,
        "metrics": calculate_speech_metrics(transcript, [result["words"]], result["duration_seconds"]),
        "lexical": lexical_analysis(question, transcript),
        "similarity": semantic_similarity(question, transcript),
    }


def _model(name: str) -> str:
    path = os.path.join(MODEL_DIR, name)
    if not os.path.exists(path):
        os.makedirs(MODEL_DIR, exist_ok=True)
        urllib.request.urlretrieve(MODELS[name], path + ".part")
        os.replace(path + ".part", path)
    return path


def analyze_video(path: str, every_seconds: float = 0.5) -> Optional[Dict[str, Any]]:
    """Camera-based indicators from sampled frames: OpenCV reads them, MediaPipe finds face and shoulders."""
    import cv2
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision

    capture = cv2.VideoCapture(path)
    fps = capture.get(cv2.CAP_PROP_FPS) or 30.0
    step = max(1, int(fps * every_seconds))
    face_options = vision.FaceLandmarkerOptions(base_options=BaseOptions(model_asset_path=_model("face_landmarker.task")))
    pose_options = vision.PoseLandmarkerOptions(base_options=BaseOptions(model_asset_path=_model("pose_landmarker_lite.task")))

    sampled = faces = facing = bodies = level = 0
    with vision.FaceLandmarker.create_from_options(face_options) as face, \
            vision.PoseLandmarker.create_from_options(pose_options) as pose:
        index = 0
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            index += 1
            if (index - 1) % step:
                continue
            sampled += 1
            image = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))

            found = face.detect(image).face_landmarks
            if found:
                faces += 1
                points = found[0]
                # Head turned away when the nose tip sits far from the middle of the two cheeks
                left, right, nose = points[234], points[454], points[1]
                width = right.x - left.x
                if width and abs((nose.x - left.x) / width - 0.5) < 0.12:
                    facing += 1

            poses = pose.detect(image).pose_landmarks
            if poses:
                a, b = poses[0][11], poses[0][12]  # shoulders
                if a.visibility > 0.5 and b.visibility > 0.5:
                    bodies += 1
                    slope = math.degrees(math.atan2(abs(a.y - b.y) * frame.shape[0], abs(a.x - b.x) * frame.shape[1]))
                    level += slope < 7
    capture.release()

    if not sampled:
        return None
    percent = lambda part, whole: round(100 * part / whole) if whole else None
    return {
        "frames_sampled": sampled,
        "face_visible_percent": percent(faces, sampled),
        "facing_camera_percent": percent(facing, faces),
        "shoulders_level_percent": percent(level, bodies),
    }
