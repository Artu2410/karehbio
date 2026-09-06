"""Bilateral asymmetry detection from MediaPipe world landmarks."""

from __future__ import annotations

import math
from typing import Any

import cv2

from src.core.metrics_3d import joint_angle_3d

TOLERANCIA_ASIMETRIA_GRADOS = 4.0


def _base_result() -> dict[str, Any]:
    return {
        "angulo_izq": 0.0,
        "angulo_der": 0.0,
        "diferencia": 0.0,
        "es_asimetrico": False,
        "lado_alterado": "Simétrico",
        "mensaje_pantalla": "Ambos lados dentro del rango simétrico.",
    }


def evaluar_asimetria_segmento(
    landmarks_3d: dict[str, tuple[float, float, float]],
    evaluacion_tipo: str,
    tolerancia_grados: float = TOLERANCIA_ASIMETRIA_GRADOS,
    minimum_active_angle: float = 0.0,
) -> dict[str, Any]:
    """Compare corresponding left/right angles and identify the altered side."""
    result = _base_result()
    if not landmarks_3d:
        result["mensaje_pantalla"] = "Esperando detección de landmarks..."
        return result

    if "Cervical" in evaluacion_tipo or "Cabeza" in evaluacion_tipo:
        required = {"left_ear", "right_ear", "left_shoulder", "right_shoulder"}
        if not required.issubset(landmarks_3d):
            result["mensaje_pantalla"] = "Faltan landmarks de orejas y hombros."
            return result
        ear_delta = (
            landmarks_3d["right_ear"][1] - landmarks_3d["left_ear"][1],
            landmarks_3d["right_ear"][0] - landmarks_3d["left_ear"][0],
        )
        shoulder_delta = (
            landmarks_3d["right_shoulder"][1] - landmarks_3d["left_shoulder"][1],
            landmarks_3d["right_shoulder"][0] - landmarks_3d["left_shoulder"][0],
        )
        ear_angle = abs(math.degrees(math.atan2(ear_delta[0], ear_delta[1])))
        shoulder_angle = abs(math.degrees(math.atan2(shoulder_delta[0], shoulder_delta[1])))
        result["angulo_izq"] = round(ear_angle, 1)
        result["angulo_der"] = round(shoulder_angle, 1)
        result["diferencia"] = round(abs(ear_angle - shoulder_angle), 1)
        result["es_asimetrico"] = result["diferencia"] > tolerancia_grados
        if result["es_asimetrico"]:
            result["lado_alterado"] = (
                "IZQUIERDO" if landmarks_3d["left_ear"][1] > landmarks_3d["right_ear"][1]
                else "DERECHO"
            )
        result["mensaje_pantalla"] = (
            f"INCLINACIÓN CERVICAL: {result['diferencia']:.1f}° "
            f"({result['lado_alterado']})"
            if result["es_asimetrico"] else "Inclinación cervical dentro de tolerancia."
        )
        return result

    if "Hombro" in evaluacion_tipo:
        required = {
            "left_hip", "left_shoulder", "left_elbow",
            "right_hip", "right_shoulder", "right_elbow",
        }
        if not required.issubset(landmarks_3d):
            result["mensaje_pantalla"] = "Faltan landmarks bilaterales de hombros."
            return result
        left_angle = joint_angle_3d(
            landmarks_3d["left_hip"], landmarks_3d["left_shoulder"], landmarks_3d["left_elbow"]
        )
        right_angle = joint_angle_3d(
            landmarks_3d["right_hip"], landmarks_3d["right_shoulder"], landmarks_3d["right_elbow"]
        )
        left_active = abs(180.0 - left_angle)
        right_active = abs(180.0 - right_angle)
        if minimum_active_angle and max(left_active, right_active) < minimum_active_angle:
            result["angulo_izq"] = round(left_active, 1)
            result["angulo_der"] = round(right_active, 1)
            result["mensaje_pantalla"] = (
                f"ESPERANDO MOVIMIENTO ACTIVO: elevar al menos {minimum_active_angle:.0f}°"
            )
            result["movimiento_activo"] = False
            return result
        _complete_rom_result(result, left_active, right_active, tolerancia_grados)
        result["movimiento_activo"] = True
        return result

    if "Escápula" in evaluacion_tipo:
        required = {"left_shoulder", "right_shoulder", "left_hip", "right_hip"}
        if not required.issubset(landmarks_3d):
            result["mensaje_pantalla"] = "Faltan landmarks bilaterales de hombros."
            return result
        left_angle = joint_angle_3d(
            landmarks_3d["left_hip"], landmarks_3d["left_shoulder"], landmarks_3d["right_shoulder"]
        )
        right_angle = joint_angle_3d(
            landmarks_3d["right_hip"], landmarks_3d["right_shoulder"], landmarks_3d["left_shoulder"]
        )
        left_elevated = landmarks_3d["left_shoulder"][1] < landmarks_3d["right_shoulder"][1]
        _complete_result(result, left_angle, right_angle, tolerancia_grados, left_elevated)
        return result

    if "Rodilla" in evaluacion_tipo or "Varo/Valgo" in evaluacion_tipo:
        required = {
            "left_hip", "left_knee", "left_ankle",
            "right_hip", "right_knee", "right_ankle",
        }
        if not required.issubset(landmarks_3d):
            result["mensaje_pantalla"] = "Faltan landmarks bilaterales de rodillas."
            return result
        left_angle = joint_angle_3d(
            landmarks_3d["left_hip"], landmarks_3d["left_knee"], landmarks_3d["left_ankle"]
        )
        right_angle = joint_angle_3d(
            landmarks_3d["right_hip"], landmarks_3d["right_knee"], landmarks_3d["right_ankle"]
        )
        left_deviation = abs(180.0 - left_angle)
        right_deviation = abs(180.0 - right_angle)
        result["angulo_izq"] = round(left_angle, 1)
        result["angulo_der"] = round(right_angle, 1)
        difference = round(abs(left_deviation - right_deviation), 1)
        result["diferencia"] = difference
        if difference > tolerancia_grados:
            result["es_asimetrico"] = True
            result["lado_alterado"] = "IZQUIERDO" if left_deviation > right_deviation else "DERECHO"
            altered = left_deviation if left_deviation > right_deviation else right_deviation
            other = right_deviation if left_deviation > right_deviation else left_deviation
            result["mensaje_pantalla"] = (
                f"ASIMETRÍA: MAYOR VARO/VALGO LADO {result['lado_alterado']} "
                f"({altered:.1f}° vs {other:.1f}°)"
            )
        else:
            result["mensaje_pantalla"] = "Rodillas simétricas dentro de tolerancia."
        return result

    return result


def _complete_result(
    result: dict[str, Any],
    left_angle: float,
    right_angle: float,
    tolerance: float,
    left_elevated: bool,
) -> None:
    result["angulo_izq"] = round(left_angle, 1)
    result["angulo_der"] = round(right_angle, 1)
    difference = round(abs(left_angle - right_angle), 1)
    result["diferencia"] = difference
    if difference > tolerance:
        result["es_asimetrico"] = True
        result["lado_alterado"] = "IZQUIERDO" if left_elevated else "DERECHO"
        result["mensaje_pantalla"] = (
            f"ASIMETRÍA: LADO {result['lado_alterado']} ELEVADO (Dif: {difference}°)"
        )
    else:
        result["mensaje_pantalla"] = "Hombros simétricos dentro de tolerancia."


def _complete_rom_result(
    result: dict[str, Any], left_angle: float, right_angle: float, tolerance: float
) -> None:
    result["angulo_izq"] = round(left_angle, 1)
    result["angulo_der"] = round(right_angle, 1)
    difference = round(abs(left_angle - right_angle), 1)
    result["diferencia"] = difference
    if difference > tolerance:
        result["es_asimetrico"] = True
        result["lado_alterado"] = "IZQUIERDO" if left_angle < right_angle else "DERECHO"
        result["mensaje_pantalla"] = (
            f"ASIMETRÍA: MENOR ROM DE HOMBRO LADO {result['lado_alterado']} "
            f"({left_angle:.1f}° vs {right_angle:.1f}°)"
        )
    else:
        result["mensaje_pantalla"] = "ROM de hombros simétrico dentro de tolerancia."


def dibujar_indicador_asimetria(frame, evaluacion: dict[str, Any]):
    """Draw the bilateral diagnosis on an OpenCV frame."""
    message = evaluacion.get("mensaje_pantalla", "")
    color = (0, 0, 255) if evaluacion.get("es_asimetrico") else (0, 180, 0)
    height, width = frame.shape[:2]
    right = min(width - 10, 760)
    cv2.rectangle(frame, (10, 10), (right, 78), (20, 20, 20), -1)
    cv2.rectangle(frame, (10, 10), (right, 78), color, 2)
    cv2.putText(frame, f"ESTADO: {message}", (20, 38), cv2.FONT_HERSHEY_SIMPLEX, 0.52,
                (255, 255, 255), 1, cv2.LINE_AA)
    cv2.putText(
        frame,
        f"Izq: {evaluacion.get('angulo_izq', 0):.1f}° | "
        f"Der: {evaluacion.get('angulo_der', 0):.1f}° | "
        f"Afectado: {evaluacion.get('lado_alterado', 'Simétrico')}",
        (20, 62), cv2.FONT_HERSHEY_SIMPLEX, 0.45, (210, 210, 210), 1, cv2.LINE_AA,
    )
    return frame
