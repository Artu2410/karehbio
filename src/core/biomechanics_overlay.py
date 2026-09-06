"""Rich 2D biomechanical overlay projected over the camera frame."""

from __future__ import annotations

import cv2
import numpy as np


def _point(points: dict, name: str) -> tuple[int, int] | None:
    value = points.get(name)
    return (int(value[0]), int(value[1])) if value else None


def _draw_badge(frame, point, text: str, color) -> None:
    if point is None:
        return
    x, y = point
    cv2.rectangle(frame, (x + 8, y - 24), (x + 150, y + 2), (18, 24, 24), -1)
    cv2.putText(frame, text, (x + 12, y - 7), cv2.FONT_HERSHEY_SIMPLEX, 0.42, color, 1, cv2.LINE_AA)


def _draw_angle_arc(frame, first, vertex, last, color, label: str) -> None:
    if not first or not vertex or not last:
        return
    first_array = np.asarray(first, dtype=float) - vertex
    last_array = np.asarray(last, dtype=float) - vertex
    first_angle = np.degrees(np.arctan2(first_array[1], first_array[0]))
    last_angle = np.degrees(np.arctan2(last_array[1], last_array[0]))
    radius = max(20, min(42, int(min(np.linalg.norm(first_array), np.linalg.norm(last_array)) * 0.25)))
    cv2.ellipse(frame, vertex, (radius, radius), 0, first_angle, last_angle, color, 2, cv2.LINE_AA)
    cv2.putText(frame, label, (vertex[0] + radius + 4, vertex[1] - radius),
                cv2.FONT_HERSHEY_SIMPLEX, 0.45, color, 1, cv2.LINE_AA)


def draw_biomechanics_overlay(
    frame, landmarks_2d: dict, metrics: dict, asymmetry: dict, evaluation_type: str = ""
):
    """Draw posture axes, center plumb line, angle arcs and side badges."""
    height, width = frame.shape[:2]
    center_x = width // 2
    status_color = (0, 0, 255) if asymmetry.get("es_asimetrico") else (0, 210, 0)

    cv2.line(frame, (center_x, 0), (center_x, height), (180, 180, 180), 1, cv2.LINE_AA)
    for left_name, right_name, label in (
        ("left_shoulder", "right_shoulder", "Eje escapular"),
        ("left_hip", "right_hip", "Eje pélvico"),
    ):
        left = _point(landmarks_2d, left_name)
        right = _point(landmarks_2d, right_name)
        if left and right:
            cv2.line(frame, left, right, status_color, 2, cv2.LINE_AA)
            cv2.putText(frame, label, (left[0], left[1] - 8), cv2.FONT_HERSHEY_SIMPLEX,
                        0.4, status_color, 1, cv2.LINE_AA)

    left_shoulder = _point(landmarks_2d, "left_shoulder")
    right_shoulder = _point(landmarks_2d, "right_shoulder")
    left_elbow = _point(landmarks_2d, "left_elbow")
    right_elbow = _point(landmarks_2d, "right_elbow")
    left_hip = _point(landmarks_2d, "left_hip")
    right_hip = _point(landmarks_2d, "right_hip")
    left_knee = _point(landmarks_2d, "left_knee")
    right_knee = _point(landmarks_2d, "right_knee")
    left_ankle = _point(landmarks_2d, "left_ankle")
    right_ankle = _point(landmarks_2d, "right_ankle")

    if "Cervical" in evaluation_type or "Cabeza" in evaluation_type:
        left_ear = _point(landmarks_2d, "left_ear")
        right_ear = _point(landmarks_2d, "right_ear")
        if left_ear and right_ear:
            cv2.line(frame, left_ear, right_ear, status_color, 2, cv2.LINE_AA)
            _draw_badge(frame, right_ear, f"CERVICAL {asymmetry.get('diferencia', 0):.1f}°", status_color)
    elif "Rodilla" in evaluation_type or "Varo/Valgo" in evaluation_type:
        _draw_angle_arc(frame, left_hip, left_knee, left_ankle, status_color,
                        f"{metrics.get('rom_knee', 0):.1f}°")
        _draw_angle_arc(frame, right_hip, right_knee, right_ankle, status_color,
                        f"{metrics.get('rom_knee_right', 0):.1f}°")
    elif "Hombro" in evaluation_type:
        _draw_angle_arc(frame, left_hip, left_shoulder, left_elbow, status_color,
                        f"{metrics.get('rom_shoulder', 0):.1f}°")
        _draw_angle_arc(frame, right_hip, right_shoulder, right_elbow, status_color,
                        f"{metrics.get('rom_shoulder_right', 0):.1f}°")
        _draw_badge(frame, left_shoulder, f"IZQ {metrics.get('rom_shoulder', 0):.1f}°", status_color)
        _draw_badge(frame, right_shoulder, f"DER {metrics.get('rom_shoulder_right', 0):.1f}°", status_color)
    return frame
