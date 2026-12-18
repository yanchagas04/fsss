from fsss.services import ScreenCaptureService


def main() -> None:
    capture = ScreenCaptureService()
    capture.check_monitors()
    capture.check_capture_performance(1)

    path = capture.record_video(1, duration=10)
    print(f"Vídeo salvo em {path}")
