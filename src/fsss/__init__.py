import argparse

from fsss.services import ShareScreenService


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="fsss", description="Compartilha a tela via WebRTC (aiortc)."
    )
    parser.add_argument("--monitor", type=int, default=1, help="índice do monitor")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--scale", type=float, default=1, help="escala da imagem")
    parser.add_argument("--host", default="0.0.0.0", help="endereço do servidor")
    parser.add_argument("--port", type=int, default=8080)
    args = parser.parse_args()

    ShareScreenService(
        screen=args.monitor,
        fps=args.fps,
        scale=args.scale,
        host=args.host,
        port=args.port,
    ).run()
