import time
from datetime import datetime
from fractions import Fraction
from pathlib import Path

import av
import mss
import numpy as np


class ScreenCaptureService:
    """Captura de tela: listagem de monitores, print, benchmark e gravação."""

    def __init__(self, output_dir: str | Path = "data"):
        self.output_dir = Path(output_dir)

    def check_monitors(self) -> None:
        with mss.MSS() as sct:
            # O índice 0 é a área combinada de todos os monitores
            for i, mon in enumerate(sct.monitors[1:], start=1):
                print(f"Monitor {i} -> {mon}")

    def capture_screen_print(self, screen: int, scale: float = 1) -> Path:
        with mss.MSS() as sct:
            shot = sct.grab(sct.monitors[screen])

        frame = self._to_video_frame(shot, *self._scaled_size(shot, scale))
        path = self._new_path(f"monitor_{screen}", "jpg")
        frame.save(str(path))
        return path

    def check_capture_performance(self, screen: int, scale: float = 1) -> None:
        with mss.MSS() as sct:
            mon = sct.monitors[screen]
            t0, n = time.perf_counter(), 60
            for _ in range(n):
                shot = sct.grab(mon)
                self._to_video_frame(shot, *self._scaled_size(shot, scale))
            ms = (time.perf_counter() - t0) / n * 1000
        print(f"{ms:.1f} ms por quadro -> teto de {1000 / ms:.0f} FPS só na captura")

    def record_video(
        self,
        screen: int,
        duration: float | None = None,
        fps: int = 30,
        scale: float = 1,
    ) -> Path:
        """Grava o monitor em MP4 (H.264), sem áudio.

        Com duration=None, grava até Ctrl+C. Se a máquina não alcançar o fps
        pedido, o vídeo fica com menos quadros, mas mantém a duração real.
        """
        path = self._new_path(f"video_{screen}", "mp4")
        time_base = Fraction(1, 90_000)

        with mss.MSS() as sct:
            monitor = sct.monitors[screen]
            shot = sct.grab(monitor)
            width, height = self._scaled_size(shot, scale)

            with av.open(str(path), mode="w") as container:
                stream = container.add_stream("libx264", rate=fps)
                stream.width = width
                stream.height = height
                stream.pix_fmt = "yuv420p"
                stream.codec_context.time_base = time_base
                stream.options = {"preset": "ultrafast", "crf": "23"}

                start = time.perf_counter()
                next_frame_at = start
                last_pts = -1

                try:
                    while True:
                        now = time.perf_counter()
                        if duration is not None and now - start >= duration:
                            break

                        shot = sct.grab(monitor)
                        frame = self._to_video_frame(shot, width, height)

                        # O timestamp segue o relógio, não a contagem de quadros
                        last_pts = max(int((now - start) / time_base), last_pts + 1)
                        frame.pts = last_pts
                        frame.time_base = time_base
                        container.mux(stream.encode(frame))

                        next_frame_at += 1 / fps
                        delay = next_frame_at - time.perf_counter()
                        if delay > 0:
                            time.sleep(delay)
                        else:
                            # Atrasou: não tenta compensar com uma rajada
                            next_frame_at = time.perf_counter()
                except KeyboardInterrupt:
                    print("Gravação interrompida, finalizando o arquivo...")

                # Esvazia os quadros que ainda estão no encoder
                container.mux(stream.encode())

        return path

    def _new_path(self, prefix: str, extension: str) -> Path:
        self.output_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        return self.output_dir / f"{prefix}_{stamp}.{extension}"

    @staticmethod
    def _scaled_size(shot, scale: float) -> tuple[int, int]:
        # yuv420p exige largura e altura pares
        return int(shot.width * scale) // 2 * 2, int(shot.height * scale) // 2 * 2

    @staticmethod
    def _to_video_frame(shot, width: int, height: int) -> av.VideoFrame:
        bgra = np.frombuffer(shot.bgra, dtype=np.uint8).reshape(
            shot.height, shot.width, 4
        )
        return av.VideoFrame.from_ndarray(bgra, format="bgra").reformat(
            width=width, height=height, format="yuv420p"
        )
