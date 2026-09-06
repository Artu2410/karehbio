"""Data model for real-vs-reference biomechanical 3D visualization."""

from __future__ import annotations

from dataclasses import dataclass
from math import sqrt
from typing import Mapping, Sequence

Point3D = Sequence[float]


def _copy_pose(landmarks: Mapping[str, Point3D]) -> dict[str, tuple[float, float, float]]:
    return {name: (float(point[0]), float(point[1]), float(point[2])) for name, point in landmarks.items()}


def _midpoint(first: Point3D, second: Point3D) -> tuple[float, float, float]:
    return tuple((float(a) + float(b)) / 2.0 for a, b in zip(first, second))


def _distance(first: Point3D, second: Point3D) -> float:
    return sqrt(sum((float(a) - float(b)) ** 2 for a, b in zip(first, second)))


@dataclass(frozen=True)
class BiomechanicalModel3D:
    """Serializable 3D landmarks for a future WebGL renderer."""

    real_pose: dict[str, tuple[float, float, float]]
    ideal_pose: dict[str, tuple[float, float, float]]
    discrepancies: dict[str, float]

    @classmethod
    def from_landmarks(cls, landmarks: Mapping[str, Point3D], protocol: str = ""):
        real = _copy_pose(landmarks)
        ideal = cls._generate_ideal_reference(real, protocol)
        discrepancies = {
            name: round(_distance(point, ideal[name]), 4)
            for name, point in real.items() if name in ideal
        }
        return cls(real, ideal, discrepancies)

    @staticmethod
    def _generate_ideal_reference(real, protocol):
        ideal = _copy_pose(real)
        if {"left_shoulder", "right_shoulder"}.issubset(ideal):
            y = (ideal["left_shoulder"][1] + ideal["right_shoulder"][1]) / 2.0
            for side in ("left", "right"):
                point = ideal[f"{side}_shoulder"]
                ideal[f"{side}_shoulder"] = (point[0], y, point[2])
        if {"left_hip", "right_hip"}.issubset(ideal):
            y = (ideal["left_hip"][1] + ideal["right_hip"][1]) / 2.0
            for side in ("left", "right"):
                point = ideal[f"{side}_hip"]
                ideal[f"{side}_hip"] = (point[0], y, point[2])
        for side in ("left", "right"):
            hip, knee, ankle = f"{side}_hip", f"{side}_knee", f"{side}_ankle"
            if {hip, knee, ankle}.issubset(ideal):
                ideal[knee] = _midpoint(ideal[hip], ideal[ankle])
        return ideal

    def to_dict(self) -> dict:
        discrepancies_xyz_cm = {
            name: [
                round((self.real_pose[name][axis] - self.ideal_pose[name][axis]) * 100.0, 2)
                for axis in range(3)
            ]
            for name in self.discrepancies
        }
        return {
            "real_pose": self.real_pose,
            "ideal_pose": self.ideal_pose,
            "discrepancies_m": self.discrepancies,
            "discrepancies_cm": {name: round(value * 100.0, 2) for name, value in self.discrepancies.items()},
            "discrepancies_xyz_cm": discrepancies_xyz_cm,
        }


class Biomechanics3DVisualizer:
    """Compatibility facade for existing callers."""

    @staticmethod
    def generar_modelo_ideal(landmarks_reales, zona):
        return BiomechanicalModel3D.from_landmarks(landmarks_reales, zona).ideal_pose

    @staticmethod
    def build_model(landmarks_reales, protocol=""):
        return BiomechanicalModel3D.from_landmarks(landmarks_reales, protocol)

    @staticmethod
    def calcular_porcentaje_mejora(evaluacion_inicial, evaluacion_actual, valor_referencia_ideal=0.0):
        from src.core.metrics_3d import calculate_improvement
        return calculate_improvement(evaluacion_inicial, evaluacion_actual, valor_referencia_ideal)
