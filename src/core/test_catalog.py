"""Extensible catalog of licensed or project-owned biomechanical protocols."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class BiomechanicalTest:
    code: str
    name: str
    zone: str
    required_view: str
    landmarks: tuple[str, ...]
    plane: str
    formula: str
    unit: str
    asymmetry_tolerance: float
    comparable_side: bool
    mediapipe_viable: bool
    capture_requirements: str
    description: str
    minimum_active_angle: float = 0.0


CATALOG = (
    BiomechanicalTest(
        code="VALGO_VARO_RODILLA",
        name="Valgo/Varo Dinámico de Rodilla",
        zone="Miembro Inferior",
        required_view="Frente",
        landmarks=("left_hip", "left_knee", "left_ankle", "right_hip", "right_knee", "right_ankle"),
        plane="Frontal",
        formula="joint_angle_3d",
        unit="grados",
        asymmetry_tolerance=4.0,
        comparable_side=True,
        mediapipe_viable=True,
        capture_requirements="Paciente de pie a 2 metros de la cámara, alineado en plano frontal.",
        description="Mide la desviación medial o lateral de la rodilla.",
    ),
    BiomechanicalTest(
        code="ELEVACION_ESCAPULAR",
        name="Elevación / Depresión Escapular",
        zone="Miembro Superior",
        required_view="Dorso",
        landmarks=("left_shoulder", "right_shoulder", "left_hip", "right_hip"),
        plane="Frontal",
        formula="asymmetry_vertical_delta",
        unit="grados",
        asymmetry_tolerance=3.5,
        comparable_side=True,
        mediapipe_viable=True,
        capture_requirements="Vista posterior del tronco con ropa ajustada.",
        description="Compara la inclinación del eje de hombros con la pelvis.",
    ),
    BiomechanicalTest(
        code="FLEXION_CADERA_SAGITAL",
        name="Rango de Flexión de Cadera",
        zone="Cadera",
        required_view="Lateral",
        landmarks=("shoulder", "hip", "knee"),
        plane="Sagital",
        formula="joint_angle_2d_or_3d",
        unit="grados",
        asymmetry_tolerance=5.0,
        comparable_side=True,
        mediapipe_viable=True,
        capture_requirements="Perfil perpendicular a la cámara a 2,5 metros.",
        description="Ángulo entre el tronco y el fémur durante la flexión activa.",
    ),
    BiomechanicalTest(
        code="ROM_HOMBRO_ABDUCCION",
        name="ROM Bilateral de Hombro - Abducción",
        zone="Miembro Superior",
        required_view="Frente",
        landmarks=("left_hip", "left_shoulder", "left_elbow", "left_wrist", "right_hip", "right_shoulder", "right_elbow", "right_wrist"),
        plane="Frontal",
        formula="joint_angle_3d_bilateral_active",
        unit="grados",
        asymmetry_tolerance=4.0,
        comparable_side=True,
        mediapipe_viable=True,
        capture_requirements="Paciente de pie a 2,5 metros, cuerpo completo visible; elevar ambos brazos lateralmente.",
        description="Compara la abducción activa del hombro izquierdo y derecho.",
        minimum_active_angle=30.0,
    ),
    BiomechanicalTest(
        code="ROM_HOMBRO_FLEXION",
        name="ROM Bilateral de Hombro - Flexión",
        zone="Miembro Superior",
        required_view="Lateral",
        landmarks=("left_hip", "left_shoulder", "left_elbow", "left_wrist", "right_hip", "right_shoulder", "right_elbow", "right_wrist"),
        plane="Sagital",
        formula="joint_angle_3d_bilateral_active",
        unit="grados",
        asymmetry_tolerance=4.0,
        comparable_side=True,
        mediapipe_viable=True,
        capture_requirements="Paciente de perfil a 2,5 metros, hombro, codo y muñeca visibles; flexionar el brazo al frente.",
        description="Compara la flexión activa del hombro izquierdo y derecho.",
        minimum_active_angle=30.0,
    ),
    BiomechanicalTest(
        code="CABEZA_ANTEPROYECCION",
        name="Anteproyección de Cabeza",
        zone="Cabeza y Cuello", required_view="Lateral", landmarks=("nose", "left_ear", "left_shoulder"),
        plane="Sagital", formula="plumb_line_offset", unit="centímetros", asymmetry_tolerance=0.0,
        comparable_side=False, mediapipe_viable=True,
        capture_requirements="Perfil completo a 2,5 metros; cabeza, hombro y tronco visibles.",
        description="Desplazamiento anterior de la cabeza respecto al hombro.",
    ),
    BiomechanicalTest(
        code="INCLINACION_CERVICAL",
        name="Inclinación Cervical",
        zone="Cabeza y Cuello", required_view="Frente", landmarks=("left_ear", "right_ear", "left_shoulder", "right_shoulder"),
        plane="Frontal", formula="bilateral_axis_angle", unit="grados", asymmetry_tolerance=4.0,
        comparable_side=True, mediapipe_viable=True,
        capture_requirements="Vista anterior con ambos hombros y orejas visibles.",
        description="Inclinación lateral de la cabeza respecto al eje de hombros.",
    ),
    BiomechanicalTest(
        code="CODO_ANGULO_CARGA",
        name="Ángulo de Carga de Codo",
        zone="Miembro Superior", required_view="Frente", landmarks=("left_shoulder", "left_elbow", "left_wrist", "right_shoulder", "right_elbow", "right_wrist"),
        plane="Frontal", formula="joint_angle_3d_bilateral", unit="grados", asymmetry_tolerance=5.0,
        comparable_side=True, mediapipe_viable=True,
        capture_requirements="Brazos extendidos y manos visibles, vista anterior.",
        description="Compara el ángulo del codo entre ambos lados.",
    ),
    BiomechanicalTest(
        code="CIFOSIS_TORACICA_SCREENING",
        name="Cifosis Torácica - Screening",
        zone="Tronco y Columna", required_view="Lateral", landmarks=("left_ear", "left_shoulder", "left_hip"),
        plane="Sagital", formula="trunk_axis_angle", unit="grados", asymmetry_tolerance=0.0,
        comparable_side=False, mediapipe_viable=True,
        capture_requirements="Perfil completo; requiere landmarks visibles de cabeza, hombro y pelvis.",
        description="Estimación visual del eje torácico; no sustituye inclinómetro.",
    ),
    BiomechanicalTest(
        code="BASCULACION_PELVICA",
        name="Basculación Pélvica",
        zone="Tronco y Columna", required_view="Frente", landmarks=("left_hip", "right_hip"),
        plane="Frontal", formula="asymmetry_vertical_delta", unit="grados", asymmetry_tolerance=3.5,
        comparable_side=True, mediapipe_viable=True,
        capture_requirements="Vista anterior con pelvis completa y ropa ajustada.",
        description="Compara la altura relativa de ambas caderas.",
    ),
    BiomechanicalTest(
        code="PRONACION_SUPINACION_PIE",
        name="Pronación / Supinación del Pie",
        zone="Tobillo y Pie", required_view="Dorso", landmarks=("left_ankle", "left_heel", "right_ankle", "right_heel"),
        plane="Frontal", formula="foot_axis_angle", unit="grados", asymmetry_tolerance=5.0,
        comparable_side=True, mediapipe_viable=False,
        capture_requirements="Vista posterior; requiere palpación de maléolos y calcáneo.",
        description="Debe confirmarse con referencias óseas e instrumento clínico.",
    ),
)


class TestCatalogManager:
    def __init__(self, tests: tuple[BiomechanicalTest, ...] = CATALOG):
        self._tests = {test.code: test for test in tests}

    def all(self) -> tuple[BiomechanicalTest, ...]:
        return tuple(self._tests.values())

    def get(self, code: str) -> BiomechanicalTest:
        try:
            return self._tests[code]
        except KeyError as error:
            raise KeyError(f"Prueba no registrada: {code}") from error

    def by_zone(self, zone: str) -> tuple[BiomechanicalTest, ...]:
        return tuple(test for test in self._tests.values() if test.zone == zone)

    def by_name(self, name: str) -> BiomechanicalTest:
        for test in self._tests.values():
            if test.name == name:
                return test
        raise KeyError(f"Prueba no registrada: {name}")

    def as_dict(self, code: str) -> dict[str, Any]:
        test = self.get(code)
        return {
            "code": test.code,
            "nombre": test.name,
            "zona": test.zone,
            "vista_requerida": test.required_view,
            "landmarks": list(test.landmarks),
            "plano": test.plane,
            "formula": test.formula,
            "unidad": test.unit,
            "umbral_tolerancia_asimetria": test.asymmetry_tolerance,
            "lado_comparable": test.comparable_side,
            "viable_mediapipe": test.mediapipe_viable,
            "requisitos_captura": test.capture_requirements,
            "descripcion": test.description,
        }
