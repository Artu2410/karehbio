"""Background camera capture for the Flet dashboard."""

from __future__ import annotations

import base64
import sys
import threading
import time
from pathlib import Path

import cv2

from src.core.pose_detector import PoseDetector
from src.core.asymmetry_detector import (
    dibujar_indicador_asimetria,
    evaluar_asimetria_segmento,
)
from src.core.biomechanics_overlay import draw_biomechanics_overlay


class CameraStream:
    """Capture and infer frames without blocking Flet event handlers."""

    def __init__(self, camera_index: int | str = 0):
        if isinstance(camera_index, str) and camera_index.strip().isdigit():
            self.camera_index: int | str = int(camera_index.strip())
        else:
            self.camera_index = camera_index
        self._lock = threading.Lock()
        self._latest_image = ""
        self._latest_metrics: dict = {}
        self._error = ""
        self._running = False
        self._thread: threading.Thread | None = None
        self._evaluation_type = ""
        self._minimum_active_angle = 0.0
        self._brightness_reference: float | None = None
        self._frozen = False
        self._recording = False
        self._writer = None
        self._clip_path: Path | None = None

    def set_evaluation_type(self, evaluation_type: str | None, minimum_active_angle: float = 0.0) -> None:
        with self._lock:
            self._evaluation_type = evaluation_type or ""
            self._minimum_active_angle = minimum_active_angle

    def toggle_freeze(self) -> bool:
        with self._lock:
            self._frozen = not self._frozen
            return self._frozen

    def start_recording(self, output_path: str | Path = "data/clips/karehbio_clip.avi") -> None:
        with self._lock:
            self._recording = True
            self._clip_path = Path(output_path)

    def stop_recording(self) -> Path | None:
        with self._lock:
            self._recording = False
            if self._writer is not None:
                self._writer.release()
                self._writer = None
            return self._clip_path

    def current_clip_path(self) -> Path | None:
        with self._lock:
            return self._clip_path

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()

    def _capture_loop(self) -> None:
        if isinstance(self.camera_index, str) and self.camera_index.startswith(("http://", "https://")):
            camera = cv2.VideoCapture(self.camera_index)
        else:
            backend = cv2.CAP_DSHOW if sys.platform == "win32" else cv2.CAP_ANY
            camera = cv2.VideoCapture(self.camera_index, backend)
        camera.set(cv2.CAP_PROP_FRAME_WIDTH, 960)
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 540)
        # Argentina uses 50 Hz mains; 25 FPS and a fixed shutter reduce LED beat.
        camera.set(cv2.CAP_PROP_FPS, 25)
        camera.set(cv2.CAP_PROP_BUFFERSIZE, 1)
        if sys.platform == "win32":
            # DirectShow: 0.25 requests manual exposure. Not every webcam honors it.
            camera.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)
            camera.set(cv2.CAP_PROP_EXPOSURE, -6)
            camera.set(cv2.CAP_PROP_GAIN, 0)
        if not camera.isOpened():
            with self._lock:
                self._error = f"No se pudo abrir la cámara: {self.camera_index}"
                self._running = False
            return

        detector = PoseDetector()
        try:
            while self._running:
                success, frame = camera.read()
                if not success:
                    with self._lock:
                        self._error = "No se pudo leer un fotograma"
                    break
                frame = self._stabilize_illumination(frame)
                processed, metrics = detector.process_frame(frame)
                if metrics and self._evaluation_type:
                    asymmetry = evaluar_asimetria_segmento(
                        metrics["landmarks_3d"], self._evaluation_type,
                        minimum_active_angle=self._minimum_active_angle,
                    )
                    processed = dibujar_indicador_asimetria(processed, asymmetry)
                if metrics:
                    selected_asymmetry = (
                        evaluar_asimetria_segmento(metrics["landmarks_3d"], self._evaluation_type)
                        if self._evaluation_type else metrics.get("asymmetry", {})
                    )
                    processed = draw_biomechanics_overlay(
                        processed, metrics.get("landmarks_2d", {}), metrics, selected_asymmetry,
                        self._evaluation_type,
                    )
                with self._lock:
                    if self._recording:
                        if self._writer is None:
                            self._clip_path.parent.mkdir(parents=True, exist_ok=True)
                            self._writer = cv2.VideoWriter(
                                str(self._clip_path), cv2.VideoWriter_fourcc(*"MJPG"),
                                25.0, (processed.shape[1], processed.shape[0])
                            )
                        self._writer.write(processed)
                encoded, buffer = cv2.imencode(".jpg", processed, [cv2.IMWRITE_JPEG_QUALITY, 80])
                if encoded:
                    image = base64.b64encode(buffer).decode("ascii")
                    with self._lock:
                        if not self._frozen:
                            self._latest_image = image
                            self._latest_metrics = metrics
                time.sleep(0.01)
        finally:
            detector.close()
            camera.release()
            with self._lock:
                self._running = False

    def _stabilize_illumination(self, frame):
        """Reduce global LED PWM variation without blurring body movement."""
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        current = float(cv2.mean(gray)[0])
        if current < 1.0:
            return frame
        if self._brightness_reference is None:
            self._brightness_reference = current
        else:
            self._brightness_reference = (
                0.98 * self._brightness_reference + 0.02 * current
            )
        gain = self._brightness_reference / current
        gain = max(0.75, min(1.35, gain))
        return cv2.convertScaleAbs(frame, alpha=gain, beta=0)

    def snapshot(self) -> tuple[str, dict, str]:
        with self._lock:
            return self._latest_image, dict(self._latest_metrics), self._error

    def stop(self) -> None:
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2)
        self.stop_recording()