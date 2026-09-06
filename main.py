"""Run the camera MVP or the Flet clinical dashboard."""

import argparse
import cv2

from src.core.asymmetry_detector import dibujar_indicador_asimetria


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ui", action="store_true", help="open the Flet dashboard")
    parser.add_argument("--web", action="store_true", help="serve the dashboard on the LAN")
    parser.add_argument(
        "--camera-url",
        help="URL IP de DroidCam/IP Webcam; por defecto usa la cámara local",
    )
    args = parser.parse_args()
    if args.ui or args.web:
        from src.ui.app import run_app
        run_app(web=args.web, camera_url=args.camera_url)
        return

    from src.core.pose_detector import PoseDetector

    camera = cv2.VideoCapture(0)
    camera.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    camera.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)

    if not camera.isOpened():
        raise RuntimeError("No se pudo abrir la camara")

    detector = PoseDetector()
    print("KarehBio MVP iniciado. Presiona 'q' para salir.")

    try:
        while True:
            success, frame = camera.read()
            if not success:
                break

            processed_frame, metrics = detector.process_frame(frame)
            if metrics:
                processed_frame = dibujar_indicador_asimetria(
                    processed_frame, metrics["asymmetry"]
                )
                cv2.putText(
                    processed_frame,
                    f"ROM Rodilla: {metrics['rom_knee']} deg",
                    metrics["knee_px"],
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (0, 255, 0),
                    2,
                )
                cv2.putText(
                    processed_frame,
                    f"ROM Hombro: {metrics['rom_shoulder']} deg",
                    metrics["shoulder_px"],
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.7,
                    (255, 165, 0),
                    2,
                )
                if metrics["valgus"]["is_valgus"]:
                    cv2.putText(
                        processed_frame,
                        "ALERTA: Valgo dinamico detectado",
                        (50, 50),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.8,
                        (0, 0, 255),
                        2,
                    )

            cv2.imshow("KarehBio - Medicion biomecanica", processed_frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    finally:
        detector.close()
        camera.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
