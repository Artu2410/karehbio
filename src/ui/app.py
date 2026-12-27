"""Flet dashboard connected to live pose inference and SQLite capture."""

from __future__ import annotations

import asyncio
import base64
import hmac
import os
import secrets
from pathlib import Path
from datetime import date, datetime

import flet as ft

from src.core.metrics_3d import calculate_improvement
from src.core.asymmetry_detector import evaluar_asimetria_segmento
from src.core.test_catalog import TestCatalogManager
from src.core.visualizer_3d import Biomechanics3DVisualizer
from src.database.db_manager import DatabaseManager, validar_dni
from src.ui.camera_stream import CameraStream

TEST_CATALOG = TestCatalogManager()
ZONES = {
    zone: [test.name for test in TEST_CATALOG.by_zone(zone)]
    for zone in {test.zone for test in TEST_CATALOG.all()}
}


def _dropdown_options(values: list[str]) -> list[ft.DropdownOption]:
    return [ft.DropdownOption(key=value, text=value) for value in values]


def _local_media_bytes(media_path: str | None) -> bytes:
    """Read a local image for Flet without requiring an HTTP server."""
    if not media_path:
        return b""
    path = Path(media_path)
    if not path.is_absolute():
        path = Path(os.getenv("KAREHBIO_DATA_DIR", ".")) / path
    path = path.resolve()
    try:
        return path.read_bytes() if path.is_file() else b""
    except OSError:
        return b""


def _measurement_for_segment(segment: str, metrics: dict) -> tuple[str, float, str]:
    protocol = TEST_CATALOG.by_name(segment)
    if "Rodilla" in segment:
        asymmetry = evaluar_asimetria_segmento(metrics["landmarks_3d"], segment)
        return "bilateral_difference", float(asymmetry["diferencia"]), "diferencia bilateral"
    if "Escápula" in segment:
        asymmetry = evaluar_asimetria_segmento(metrics["landmarks_3d"], segment)
        return "bilateral_difference", float(asymmetry["diferencia"]), "diferencia bilateral de hombros"
    if "Hombro" in segment:
        asymmetry = evaluar_asimetria_segmento(
            metrics["landmarks_3d"], segment,
            minimum_active_angle=protocol.minimum_active_angle,
        )
        return "bilateral_difference", float(asymmetry["diferencia"]), "diferencia bilateral de ROM"
    if "Cervical" in segment or "Cabeza" in segment:
        asymmetry = evaluar_asimetria_segmento(metrics["landmarks_3d"], segment)
        return "cervical_inclination", float(asymmetry["diferencia"]), "inclinación cervical"
    return "knee_angle_3d", float(metrics["knee_angle_3d"]), "ángulo articular 3D"


def _asymmetry_for_segment(segment: str, metrics: dict) -> dict:
    protocol = TEST_CATALOG.by_name(segment)
    if any(keyword in segment for keyword in ("Rodilla", "Escápula", "Hombro", "Cervical", "Cabeza")):
        return evaluar_asimetria_segmento(
            metrics.get("landmarks_3d", {}), segment,
            minimum_active_angle=protocol.minimum_active_angle,
        )
    return metrics.get("asymmetry", {})


def _framing_message(test, metrics: dict) -> str | None:
    visibility = metrics.get("visibility", {})
    missing = [
        name for name in test.landmarks
        if visibility.get(name, 0.0) < 0.5
    ]
    if missing:
        return "Reencuadra: deben verse " + ", ".join(missing) + "."
    return None


def _calculate_age(birth_date: str) -> int:
    parsed = datetime.strptime(birth_date.strip(), "%Y-%m-%d").date()
    today = date.today()
    age = today.year - parsed.year - ((today.month, today.day) < (parsed.month, parsed.day))
    if age < 0 or age > 130:
        raise ValueError("La fecha de nacimiento no es válida")
    return age


def main(page: ft.Page, camera_url: str | None = None):
    page.title = "KarehBio | Evaluación biomecánica"
    page.padding = 20
    page.theme = ft.Theme(color_scheme_seed=ft.Colors.TEAL)
    database = DatabaseManager()
    stream = CameraStream(camera_url or os.getenv("KAREHBIO_CAMERA_URL", 0))

    dni = ft.TextField(label="DNI", width=170)
    first_name = ft.TextField(label="Nombre", expand=True)
    last_name = ft.TextField(label="Apellido", expand=True)
    insurance = ft.TextField(label="Obra social", expand=True)
    birth_date = ft.TextField(label="Fecha de nacimiento", hint_text="AAAA-MM-DD", width=170)
    age = ft.TextField(label="Edad calculada", width=110, read_only=True)
    sex = ft.Dropdown(label="Sexo", width=120, options=_dropdown_options(["F", "M", "X"]))
    zone = ft.Dropdown(label="Zona corporal", options=_dropdown_options(list(ZONES)), expand=True)
    segment = ft.Dropdown(label="Segmento", options=[], expand=True)
    view = ft.Dropdown(
        label="Vista del paciente",
        width=150,
        value="Frente",
        options=_dropdown_options(["Frente", "Dorso", "Lateral"]),
    )
    status = ft.Text("Cámara iniciando...", color=ft.Colors.GREY_700)
    measurement = ft.Text("Sin medición disponible", size=18, weight=ft.FontWeight.BOLD)
    improvement = ft.Text("")
    protocol_info = ft.Text("Selecciona una prueba para ver sus requisitos.", size=12)
    history = ft.Column(spacing=2)
    camera_image = ft.Image(src=b"", fit=ft.BoxFit.CONTAIN, expand=True)
    capture_button = ft.ElevatedButton("Capturar medición", icon=ft.Icons.CAMERA_ALT)
    freeze_button = ft.ElevatedButton("Congelar fotograma", icon=ft.Icons.PAUSE)
    record_button = ft.ElevatedButton("Grabar clip", icon=ft.Icons.VIDEOCAM)

    def show_message(message: str, color=ft.Colors.GREY_700):
        status.value, status.color = message, color

    def load_history(patient_dni: str):
        history.controls.clear()
        evaluations = database.obtener_evaluaciones_paciente(patient_dni)
        if not evaluations:
            history.controls.append(ft.Text("Sin evaluaciones registradas."))
        for evaluation in evaluations:
            values = evaluation["mediciones"]
            value = values.get("value", "n/d")
            correction = values.get("improvement_percent")
            suffix = f" | Mejora: {correction}%" if correction is not None else ""
            side = values.get("lado_alterado", "Sin análisis bilateral")
            image_bytes = _local_media_bytes(evaluation.get("image_path"))
            thumbnail = (
                ft.Image(src=image_bytes, width=96, height=64, fit=ft.BoxFit.CONTAIN)
                if image_bytes else ft.Icon(ft.Icons.IMAGE_NOT_SUPPORTED)
            )
            video_status = "Video guardado" if evaluation.get("video_path") else "Sin video"
            history.controls.append(ft.ListTile(
                leading=thumbnail,
                title=ft.Text(evaluation["segmento"]),
                subtitle=ft.Text(
                    f"{evaluation['fecha']} | {value} {values.get('unit', '')} | "
                    f"Lado: {side} | {video_status}{suffix}"
                ),
                dense=True,
            ))

    def search_patient(_):
        patient = database.buscar_paciente_por_dni(dni.value or "")
        if not patient:
            show_message("Paciente no encontrado. Puedes registrarlo.", ft.Colors.ORANGE_800)
            page.update()
            return
        first_name.value = patient["nombre"]
        last_name.value = patient["apellido"]
        insurance.value = patient.get("obra_social") or ""
        age.value = str(patient["edad"] or "")
        birth_date.value = patient.get("fecha_nacimiento") or ""
        sex.value = patient.get("sexo") or None
        load_history(dni.value)
        show_message("Paciente registrado cargado", ft.Colors.GREEN_700)
        page.update()

    def update_segments(event):
        selected_zone = event.control.value
        segment.options = _dropdown_options(ZONES.get(selected_zone, []))
        segment.value = None
        stream.set_evaluation_type(None)
        segment.label = (
            "Segmento: elige una prueba"
            if selected_zone
            else "Segmento"
        )
        page.update()

    def update_protocol(event):
        test = TEST_CATALOG.by_name(event.control.value)
        stream.set_evaluation_type(test.name, test.minimum_active_angle)
        view.value = test.required_view
        protocol_info.value = (
            f"Vista: {test.required_view} | Plano: {test.plane} | "
            f"Tolerancia: {test.asymmetry_tolerance}°\n{test.capture_requirements}"
        )
        page.update()

    def toggle_freeze(_):
        frozen = stream.toggle_freeze()
        freeze_button.text = "Reanudar cámara" if frozen else "Congelar fotograma"
        freeze_button.icon = ft.Icons.PLAY_ARROW if frozen else ft.Icons.PAUSE
        show_message("Fotograma congelado" if frozen else "Cámara reanudada", ft.Colors.BLUE_700)
        page.update()

    def toggle_recording(_):
        if record_button.text == "Grabar clip":
            stream.start_recording()
            record_button.text = "Detener clip"
            record_button.icon = ft.Icons.STOP
            show_message("Grabando clip de movimiento...", ft.Colors.RED_700)
        else:
            clip_path = stream.stop_recording()
            record_button.text = "Grabar clip"
            record_button.icon = ft.Icons.VIDEOCAM
            show_message(f"Clip guardado en {clip_path}", ft.Colors.GREEN_700)
        page.update()

    def update_age(_):
        try:
            age.value = str(_calculate_age(birth_date.value or ""))
            age.error_text = None
        except ValueError:
            age.value = ""
            age.error_text = "Usa AAAA-MM-DD"
        page.update()

    def update_evaluation_type(event):
        stream.set_evaluation_type(event.control.value)

    def save_patient(_):
        try:
            database.guardar_o_actualizar_paciente({
                "dni": dni.value,
                "nombre": first_name.value,
                "apellido": last_name.value,
                "obra_social": insurance.value,
                "edad": _calculate_age(birth_date.value or ""),
                "fecha_nacimiento": (birth_date.value or "").strip(),
                "sexo": sex.value,
            })
            show_message("Paciente guardado correctamente", ft.Colors.GREEN_700)
        except (TypeError, ValueError) as error:
            show_message(str(error), ft.Colors.RED_700)
        page.update()

    def capture_measurement(_):
        image_base64, metrics, _ = stream.snapshot()
        if not dni.value:
            show_message("Completa el DNI antes de capturar", ft.Colors.RED_700)
        elif not zone.value:
            show_message("Selecciona una zona corporal antes de capturar", ft.Colors.RED_700)
        elif not segment.value:
            show_message("Selecciona un segmento específico antes de capturar", ft.Colors.RED_700)
        elif not TEST_CATALOG.by_name(segment.value).mediapipe_viable:
            show_message(
                "Esta prueba requiere ingreso manual con goniómetro o instrumento validado.",
                ft.Colors.ORANGE_800,
            )
        elif not metrics or "landmarks_3d" not in metrics:
            show_message("Aún no hay una pose 3D válida detectada", ft.Colors.ORANGE_800)
        else:
            try:
                protocol = TEST_CATALOG.by_name(segment.value)
                framing_error = _framing_message(protocol, metrics)
                if framing_error:
                    show_message(framing_error, ft.Colors.ORANGE_800)
                    page.update()
                    return
                asymmetry = _asymmetry_for_segment(segment.value, metrics)
                if protocol.minimum_active_angle and not asymmetry.get("movimiento_activo", True):
                    show_message(asymmetry["mensaje_pantalla"], ft.Colors.ORANGE_800)
                    page.update()
                    return
                metric_name, value, label = _measurement_for_segment(segment.value, metrics)
                previous = database.obtener_evaluaciones_paciente(dni.value, segment.value)
                previous_value = previous[-1]["mediciones"].get("value") if previous else None
                correction = (
                    calculate_improvement(float(previous_value), value)
                    if previous_value is not None else None
                )
                measurements = {
                    "status": "capturada",
                    "metric": metric_name,
                    "value": round(value, 4),
                    "unit": "normalizado" if "displacement" in metric_name else "grados",
                    "label": label,
                    "improvement_percent": correction,
                }
                measurements.update({
                    "angulo_izq": asymmetry.get("angulo_izq"),
                    "angulo_der": asymmetry.get("angulo_der"),
                    "diferencia": asymmetry.get("diferencia"),
                    "es_asimetrico": asymmetry.get("es_asimetrico"),
                    "lado_alterado": asymmetry.get("lado_alterado"),
                    "diagnostico_lateral": asymmetry.get("mensaje_pantalla"),
                    "vista": view.value,
                    "protocol_code": protocol.code,
                    "protocol_formula": protocol.formula,
                })
                model_3d = Biomechanics3DVisualizer.build_model(
                    metrics["landmarks_3d"], protocol.code
                )
                measurements["model_3d"] = model_3d.to_dict()
                data_root = Path(os.getenv("KAREHBIO_DATA_DIR", "data"))
                evaluation_dir = data_root / "patients" / validar_dni(dni.value) / "evaluations"
                evaluation_dir.mkdir(parents=True, exist_ok=True)
                image_path = evaluation_dir / f"{datetime.now():%Y%m%d_%H%M%S}.jpg"
                image_path.write_bytes(base64.b64decode(image_base64))
                video_path = stream.current_clip_path()
                database.guardar_evaluacion(
                    dni.value, zone.value, segment.value, measurements,
                    metrics["landmarks_3d"], str(image_path),
                    str(video_path) if video_path else None,
                )
                load_history(dni.value)
                measurement.value = f"{label}: {value:.4f}"
                improvement.value = (
                    f"Mejora respecto a la sesión anterior: {correction:+.1f}%"
                    if correction is not None else "Primera medición del segmento"
                )
                show_message("Medición capturada y guardada en SQLite", ft.Colors.GREEN_700)
            except (KeyError, TypeError, ValueError) as error:
                show_message(f"No se pudo calcular la medición: {error}", ft.Colors.RED_700)
        page.update()

    async def refresh_camera():
        while True:
            image, metrics, camera_error = stream.snapshot()
            if image:
                camera_image.src = base64.b64decode(image)
            if camera_error:
                show_message(camera_error, ft.Colors.RED_700)
            elif metrics:
                if not segment.value:
                    measurement.value = "Selecciona un segmento para ver su medición"
                elif any(keyword in segment.value for keyword in ("Rodilla", "Escápula", "Hombro", "Cervical", "Cabeza")):
                    asymmetry = _asymmetry_for_segment(segment.value, metrics)
                    measurement.value = (
                        f"Izq: {asymmetry.get('angulo_izq', 0):.1f}° | "
                        f"Der: {asymmetry.get('angulo_der', 0):.1f}° | "
                        f"{asymmetry.get('lado_alterado', 'Simétrico')}"
                    )
                    show_message(asymmetry.get("mensaje_pantalla", ""),
                                 ft.Colors.RED_700 if asymmetry.get("es_asimetrico") else ft.Colors.GREEN_700)
                elif segment.value == "Escápula Rotación Arriba/Abajo":
                    measurement.value = "Escápula: selecciona Elevación/Depresión para comparar lados"
                else:
                    measurement.value = (
                        f"Rodilla 3D: {metrics['knee_angle_3d']:.1f}° | "
                        f"Valgo: {metrics['valgus_displacement_3d']:.4f}"
                    )
            page.update()
            await asyncio.sleep(0.08)

    zone.on_select = update_segments
    segment.on_select = update_protocol
    birth_date.on_change = update_age
    capture_button.on_click = capture_measurement
    freeze_button.on_click = toggle_freeze
    record_button.on_click = toggle_recording
    page.on_close = lambda _: stream.stop()
    stream.start()
    page.run_task(refresh_camera)

    page.add(ft.Column([
        ft.Text("KAREHBIO", size=28, weight=ft.FontWeight.BOLD),
        ft.Text("Evaluación biomecánica cuantitativa", size=18),
        ft.Divider(),
        ft.Text("Ficha del paciente", size=20, weight=ft.FontWeight.BOLD),
        ft.Row([dni, ft.ElevatedButton("Buscar", icon=ft.Icons.SEARCH, on_click=search_patient), status]),
        ft.Row([first_name, last_name]),
        ft.Row([insurance, birth_date, age, sex, ft.ElevatedButton("Guardar paciente", on_click=save_patient)]),
        ft.Text("Evaluación en vivo", size=20, weight=ft.FontWeight.BOLD),
        ft.Container(camera_image, height=360, bgcolor=ft.Colors.BLACK, expand=True),
        ft.Column([
            zone, segment, view, protocol_info, measurement, improvement,
            ft.Row([freeze_button, record_button], wrap=True), capture_button
        ], expand=True),
        ft.Text("Historial del paciente", size=20, weight=ft.FontWeight.BOLD),
        history,
    ], scroll=ft.ScrollMode.AUTO, expand=True))


def ask_access_code(page: ft.Page, access_code: str, on_success):
    """Pide el código antes de mostrar datos o encender la cámara."""
    page.title = "KarehBio | Acceso"
    field = ft.TextField(
        label="Código de acceso", password=True, autofocus=True, width=280
    )
    message = ft.Text("El código aparece en la ventana donde se inició KarehBio.")
    button = ft.ElevatedButton("Entrar")

    async def submit(_):
        if button.disabled:
            return
        button.disabled = True
        page.update()
        typed = (field.value or "").strip().encode("utf-8")
        if hmac.compare_digest(typed, access_code.encode("utf-8")):
            page.controls.clear()
            on_success(page)
            page.update()
            return
        await asyncio.sleep(2)  # frena los intentos repetidos
        field.value = ""
        message.value, message.color = "Código incorrecto", ft.Colors.RED_700
        button.disabled = False
        page.update()

    field.on_submit = submit
    button.on_click = submit
    page.add(ft.Column([ft.Text("KAREHBIO", size=28), message, field, button]))


def run_app(web: bool = False, camera_url: str | None = None):
    if web:
        # Cualquiera en la red puede abrir la página: sin el código no ve pacientes ni la cámara.
        access_code = os.getenv("KAREHBIO_ACCESS_CODE", "").strip()
        if access_code and len(access_code) < 8:
            raise SystemExit("KAREHBIO_ACCESS_CODE debe tener al menos 8 caracteres")
        if not access_code:
            access_code = secrets.token_hex(5)
            print(f"\nCódigo de acceso de esta sesión: {access_code}\n", flush=True)
        ft.run(
            lambda page: ask_access_code(
                page, access_code, lambda ready: main(ready, camera_url)
            ),
            host="0.0.0.0",
            port=8550,
            view=ft.AppView.WEB_BROWSER,
        )
    else:
        ft.run(lambda page: main(page, camera_url))
