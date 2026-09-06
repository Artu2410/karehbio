"""Vector and angle calculations for 3D landmark data."""

from __future__ import annotations

from typing import Sequence

import numpy as np

Point3D = Sequence[float]


def _vector(start: Point3D, end: Point3D) -> np.ndarray:
    return np.asarray(end, dtype=float) - np.asarray(start, dtype=float)


def angle_between_vectors(first: Point3D, second: Point3D) -> float:
    """Return the smaller angle between two 3D vectors in degrees."""
    first_array = np.asarray(first, dtype=float)
    second_array = np.asarray(second, dtype=float)
    denominator = np.linalg.norm(first_array) * np.linalg.norm(second_array)
    if denominator == 0:
        return float("nan")
    cosine = np.clip(np.dot(first_array, second_array) / denominator, -1.0, 1.0)
    return round(float(np.degrees(np.arccos(cosine))), 1)


def joint_angle_3d(a: Point3D, b: Point3D, c: Point3D) -> float:
    """Return the angle ABC using full 3D coordinates."""
    return angle_between_vectors(_vector(b, a), _vector(b, c))


def shoulder_elevation(left_shoulder: Point3D, right_shoulder: Point3D) -> float:
    """Return the signed vertical asymmetry between shoulders."""
    return round(float(left_shoulder[1] - right_shoulder[1]), 4)


def dynamic_valgus_3d(hip: Point3D, knee: Point3D, ankle: Point3D) -> dict[str, float | bool]:
    """Estimate knee alignment using normalized 3D landmarks.

    The displacement is relative to the hip-ankle midpoint. It is a
    normalized camera-space indicator, not a calibrated clinical distance.
    """
    midpoint = (np.asarray(hip, dtype=float) + np.asarray(ankle, dtype=float)) / 2.0
    displacement = float(np.linalg.norm(np.asarray(knee, dtype=float) - midpoint))
    return {
        "knee_angle_3d": joint_angle_3d(hip, knee, ankle),
        "valgus_displacement_3d": round(displacement, 4),
        "is_valgus": displacement > 0.03,
    }


def calculate_improvement(
    initial_value: float, current_value: float, ideal_value: float = 0.0
) -> float:
    """Return correction toward an ideal value; negative means deterioration."""
    initial_error = abs(initial_value - ideal_value)
    if initial_error == 0:
        return 100.0
    current_error = abs(current_value - ideal_value)
    return round((initial_error - current_error) / initial_error * 100.0, 1)
