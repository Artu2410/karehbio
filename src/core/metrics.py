"""Geometric measurements used by the first biomechanics MVP."""

from __future__ import annotations

from typing import Sequence

import numpy as np

Point = Sequence[float]


class BiomechanicsMetrics:
    """Stateless calculations over normalized 2D pose landmarks."""

    @staticmethod
    def calculate_angle(a: Point, b: Point, c: Point) -> float:
        """Return the smaller angle ABC in degrees, in the range [0, 180]."""
        first = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
        second = np.asarray(c, dtype=float) - np.asarray(b, dtype=float)
        first_norm = np.linalg.norm(first)
        second_norm = np.linalg.norm(second)

        if first_norm == 0 or second_norm == 0:
            return float("nan")

        cosine = np.clip(np.dot(first, second) / (first_norm * second_norm), -1.0, 1.0)
        return round(float(np.degrees(np.arccos(cosine))), 1)

    @staticmethod
    def calculate_dynamic_valgus(
        hip: Point, knee: Point, ankle: Point, threshold: float = 0.03
    ) -> dict[str, float | bool]:
        """Estimate frontal knee displacement from the hip-ankle midpoint.

        This is a screen-space heuristic. It requires a frontal view and must be
        validated per camera orientation before being used clinically.
        """
        knee_angle = BiomechanicsMetrics.calculate_angle(hip, knee, ankle)
        reference_x = (float(hip[0]) + float(ankle[0])) / 2.0
        displacement = round(float(knee[0]) - reference_x, 4)

        return {
            "knee_angle": knee_angle,
            "valgus_displacement": displacement,
            "is_valgus": abs(displacement) > threshold,
        }
