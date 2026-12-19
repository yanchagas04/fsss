import asyncio
import threading
import time
from fractions import Fraction
from pathlib import Path

import mss
from aiohttp import web
from aiortc import (
    MediaStreamTrack,
    RTCPeerConnection,
    RTCSessionDescription,
)
from aiortc.contrib.media import MediaRelay
from aiortc.mediastreams import MediaStreamError

from fsss.services.screen_capture import ScreenCaptureService

VIEWER_PAGE = Path(__file__).resolve().parent.parent / "web" / "index.html"
VIDEO_TIME_BASE = Fraction(1, 90_000)


class ScreenShareTrack(MediaStreamTrack):
    """Track de vídeo do aiortc que entrega quadros capturados com o mss.

    O mss é bloqueante e não pode ser compartilhado entre threads, então uma
    thread produtora cria a própria instância, captura no ritmo do fps e
    publica o quadro mais recente no event loop. O PTS segue o relógio, sem
    rajadas para compensar atraso. O aiortc codifica sozinho (VP8/H.264).
    """

    kind = "video"

    def __init__(self, screen: int = 1, fps: int = 30, scale: float = 1):
        super().__init__()
        self.screen = screen
        self.fps = fps
        self.scale = scale

        self._loop = asyncio.get_running_loop()
        self._new_frame = asyncio.Event()
        self._frame = None
        self._error: Exception | None = None
        self._stop_capture = threading.Event()
        self._thread = threading.Thread(
            target=self._capture_loop, name="fsss-captura", daemon=True
        )
        self._thread.start()

    async def recv(self):
        await self._new_frame.wait()
        self._new_frame.clear()
        if self.readyState != "live":
            raise MediaStreamError
        if self._error is not None:
            raise MediaStreamError(str(self._error))
        return self._frame

    def stop(self) -> None:
        super().stop()
        self._stop_capture.set()
        # Acorda um recv() que esteja esperando, para ele encerrar
        self._loop.call_soon_threadsafe(self._new_frame.set)

    def _publish(self, frame) -> None:
        self._frame = frame
        self._new_frame.set()

    def _fail(self, error: Exception) -> None:
        self._error = error
        self._new_frame.set()

    def _capture_loop(self) -> None:
        try:
            with mss.MSS() as sct:
                monitor = sct.monitors[self.screen]
                start = time.perf_counter()
                next_frame_at = start
                last_pts = -1

                while not self._stop_capture.is_set():
                    now = time.perf_counter()
                    shot = sct.grab(monitor)
                    frame = ScreenCaptureService._to_video_frame(
                        shot, *ScreenCaptureService._scaled_size(shot, self.scale)
                    )

                    last_pts = max(int((now - start) / VIDEO_TIME_BASE), last_pts + 1)
                    frame.pts = last_pts
                    frame.time_base = VIDEO_TIME_BASE
                    self._loop.call_soon_threadsafe(self._publish, frame)

                    next_frame_at += 1 / self.fps
                    delay = next_frame_at - time.perf_counter()
                    if delay > 0:
                        self._stop_capture.wait(delay)
                    else:
                        # Atrasou: não tenta compensar com uma rajada
                        next_frame_at = time.perf_counter()
        except Exception as error:  # noqa: BLE001
            print(f"Falha na captura de tela: {error}")
            self._loop.call_soon_threadsafe(self._fail, error)


class ShareScreenService:
    """Compartilha a tela via WebRTC; quem assiste abre a página no navegador.

    Um servidor HTTP (aiohttp) serve a página do receptor (GET /) e faz a
    sinalização (POST /offer: recebe o SDP offer do navegador e devolve o
    answer). Todos os espectadores dividem a mesma captura (MediaRelay).
    """

    def __init__(
        self,
        screen: int = 1,
        fps: int = 30,
        scale: float = 1,
        host: str = "0.0.0.0",
        port: int = 8080,
    ):
        self.screen = screen
        self.fps = fps
        self.scale = scale
        self.host = host
        self.port = port

        self._runner: web.AppRunner | None = None
        self._track: ScreenShareTrack | None = None
        self._relay: MediaRelay | None = None
        self._peers: set[RTCPeerConnection] = set()

    async def start_sharing(self) -> None:
        if self.is_sharing():
            return

        with mss.MSS() as sct:
            if not 1 <= self.screen < len(sct.monitors):
                raise ValueError(
                    f"Monitor {self.screen} inexistente "
                    f"(disponíveis: 1 a {len(sct.monitors) - 1})"
                )

        self._track = ScreenShareTrack(self.screen, self.fps, self.scale)
        self._relay = MediaRelay()

        app = web.Application()
        app.router.add_get("/", self._index)
        app.router.add_post("/offer", self._offer)

        runner = web.AppRunner(app)
        await runner.setup()
        try:
            await web.TCPSite(runner, self.host, self.port).start()
        except OSError:
            await runner.cleanup()
            self._track.stop()
            self._track = self._relay = None
            raise
        self._runner = runner

    async def stop_sharing(self) -> None:
        if not self.is_sharing():
            return

        runner, self._runner = self._runner, None
        peers, self._peers = self._peers, set()
        await asyncio.gather(*(pc.close() for pc in peers))
        if self._track is not None:
            self._track.stop()
        self._track = self._relay = None
        await runner.cleanup()

    def is_sharing(self) -> bool:
        return self._runner is not None

    def run(self) -> None:
        """Compartilha até Ctrl+C (bloqueante)."""

        async def _main() -> None:
            await self.start_sharing()
            print(
                f"Compartilhando o monitor {self.screen}. "
                f"Abra http://<ip-desta-máquina>:{self.port} no navegador "
                "(Ctrl+C para parar)."
            )
            try:
                await asyncio.Event().wait()
            finally:
                await self.stop_sharing()
                print("Compartilhamento encerrado.")

        try:
            asyncio.run(_main())
        except KeyboardInterrupt:
            pass

    async def _index(self, request: web.Request) -> web.Response:
        return web.Response(
            text=VIEWER_PAGE.read_text(encoding="utf-8"), content_type="text/html"
        )

    async def _offer(self, request: web.Request) -> web.Response:
        if self._track is None or self._relay is None:
            return web.Response(status=503, text="Compartilhamento parado")

        params = await request.json()
        offer = RTCSessionDescription(sdp=params["sdp"], type=params["type"])

        pc = RTCPeerConnection()
        self._peers.add(pc)

        @pc.on("connectionstatechange")
        async def on_state_change() -> None:
            if pc.connectionState in ("failed", "closed"):
                await pc.close()
                self._peers.discard(pc)

        pc.addTrack(self._relay.subscribe(self._track))
        await pc.setRemoteDescription(offer)
        await pc.setLocalDescription(await pc.createAnswer())

        return web.json_response(
            {"sdp": pc.localDescription.sdp, "type": pc.localDescription.type}
        )
