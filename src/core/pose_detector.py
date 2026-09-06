"""MediaPipe Pose adapter for the real-time MVP."""

from __future__ import annotations

import cv2
from importlib import import_module

try:
    mp_drawing = import_module("mediapipe.python.solutions.drawing_utils")
    mp_pose = import_module("mediapipe.python.solutions.pose")
except (ImportError, AttributeError) as error:
    raise ImportError(
        "KarehBio requiere MediaPipe 0.10.14 y Python 3.10-3.13. "
        "La API MediaPipe 1.x usa Tasks y no es compatible con este detector."
    ) from error

from src.core.metrics import BiomechanicsMetrics
from src.core.metrics_3d import dynamic_valgus_3d, shoulder_elevation
from src.core.asymmetry_detector import evaluar_asimetria_segmento


class PoseDetector:
    def __init__(self, min_detection_confidence: float = 0.7, min_tracking_confidence: float = 0.7):
        self.mp_pose = mp_pose
        self.mp_drawing = mp_drawing
        self.pose = self.mp_pose.Pose(
            static_image_mode=False,
            model_complexity=1,
            min_detection_confidence=min_detection_confidence,
            min_tracking_confidence=min_tracking_confidence,
        )

    def process_frame(self, frame):
        height, width, _ = frame.shape
        image_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        results = self.pose.process(image_rgb)
        metrics_data = {}

        if not results.pose_landmarks:
            return frame, metrics_data

        landmarks = results.pose_landmarks.landmark
        landmark = self.mp_pose.PoseLandmark

        def point(name):
            item = landmarks[getattr(landmark, name).value]
            return item.x, item.y

        world_landmarks = (
            results.pose_world_landmarks.landmark
            if results.pose_world_landmarks
            else landmarks
        )
        landmarks_3d = {
            item.name.lower(): (float(value.x), float(value.y), float(value.z))
            for item, value in zip(landmark, world_landmarks)
        }
        landmarks_2d = {
            item.name.lower(): (int(value.x * width), int(value.y * height))
            for item, value in zip(landmark, landmarks)
        }
        visibility = {
            item.name.lower(): float(value.visibility)
            for item, value in zip(landmark, landmarks)
        }

        left_hip = point("LEFT_HIP")
        left_knee = point("LEFT_KNEE")
        left_ankle = point("LEFT_ANKLE")
        left_shoulder = point("LEFT_SHOULDER")
        left_elbow = point("LEFT_ELBOW")
        right_shoulder = point("RIGHT_SHOULDER")
        right_elbow = point("RIGHT_ELBOW")
        left_hip_3d = landmarks_3d["left_hip"]
        left_knee_3d = landmarks_3d["left_knee"]
        left_ankle_3d = landmarks_3d["left_ankle"]
        left_shoulder_3d = landmarks_3d["left_shoulder"]
        right_shoulder_3d = landmarks_3d["right_shoulder"]
        valgus_3d = dynamic_valgus_3d(left_hip_3d, left_knee_3d, left_ankle_3d)
        asymmetry = evaluar_asimetria_segmento(landmarks_3d, "Rodilla Varo/Valgo")

        left_shoulder_angle = BiomechanicsMetrics.calculate_angle(left_hip, left_shoulder, left_elbow)
        right_shoulder_angle = BiomechanicsMetrics.calculate_angle(
            point("RIGHT_HIP"), right_shoulder, right_elbow
        )
        metrics_data = {
            "rom_knee": BiomechanicsMetrics.calculate_angle(left_hip, left_knee, left_ankle),
            "rom_knee_right": BiomechanicsMetrics.calculate_angle(
                point("RIGHT_HIP"), point("RIGHT_KNEE"), point("RIGHT_ANKLE")
            ),
            "rom_shoulder": round(abs(180.0 - left_shoulder_angle), 1),
            "rom_shoulder_right": round(abs(180.0 - right_shoulder_angle), 1),
            "valgus": BiomechanicsMetrics.calculate_dynamic_valgus(
                left_hip, left_knee, left_ankle
            ),
            "knee_angle_3d": valgus_3d["knee_angle_3d"],
            "valgus_displacement_3d": valgus_3d["valgus_displacement_3d"],
            "shoulder_elevation_3d": shoulder_elevation(left_shoulder_3d, right_shoulder_3d),
            "landmarks_3d": landmarks_3d,
            "landmarks_2d": landmarks_2d,
            "visibility": visibility,
            "asymmetry": asymmetry,
            "knee_px": (int(left_knee[0] * width), int(left_knee[1] * height)),
            "shoulder_px": (int(left_shoulder[0] * width), int(left_shoulder[1] * height)),
        }

        self.mp_drawing.draw_landmarks(
            frame, results.pose_landmarks, self.mp_pose.POSE_CONNECTIONS
        )
        return frame, metrics_data

    def close(self):
        self.pose.close()
