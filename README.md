# fsss — Friends Should Share their Screen

Aplicativo de transmissão de tela em Python. O nome `fsss` é a sigla de **Friends Should Share
their Screen**.

A captura de tela usa [mss](https://github.com/BoboTiG/python-mss), a conversão e a codificação
de vídeo usam [PyAV](https://github.com/PyAV-Org/PyAV) e a transmissão em tempo real usará
[aiortc](https://github.com/aiortc/aiortc) (WebRTC).

> **Status:** em desenvolvimento. A captura, a gravação local e o compartilhamento de tela via
> WebRTC (assistido no navegador) já funcionam.

## Funcionalidades

- [x] Listar os monitores disponíveis
- [x] Salvar um print de um monitor (JPG)
- [x] Medir o desempenho da captura (ms por quadro e FPS máximo)
- [x] Gravar um monitor em MP4 (H.264, sem áudio), com fps e escala configuráveis
- [x] Transmitir a tela via WebRTC (aiortc), com sinalização HTTP (aiohttp)
- [x] Receptor no navegador (página servida pelo próprio app)
- [x] Interface de linha de comando básica (`--monitor`, `--fps`, `--scale`, `--host`, `--port`)

## Requisitos

- Python 3.12 ou mais recente
- [uv](https://docs.astral.sh/uv/)
- Windows, macOS ou Linux com sessão X11

No Linux, o mss captura a tela via X11. Em sessão **Wayland**, a captura pode sair preta ou falhar;
use uma sessão X11 se isso acontecer.

## Instalação

```bash
uv sync
```

Esse comando cria o ambiente virtual em `.venv/` e instala as dependências travadas no `uv.lock`.

## Uso

```bash
uv run fsss
# ou
uv run python -m fsss
```

O `main()` compartilha a tela: abre um servidor HTTP (porta 8080 por padrão) e quem quiser assistir
acessa `http://<ip-da-máquina>:8080` no navegador. Ctrl+C encerra.

```bash
uv run fsss --monitor 1 --fps 30 --scale 0.5 --port 8080
```

Atenção: por padrão o servidor escuta em `0.0.0.0` e não tem autenticação; qualquer pessoa que
alcance a porta vê a tela. Use `--host 127.0.0.1` para restringir à própria máquina. A sinalização
não usa ICE incremental e a página usa um STUN público; fora da rede local pode ser preciso
liberar a porta UDP/redirecionar portas (não há TURN).

Também é possível usar o serviço diretamente:

```python
from fsss.services import ScreenCaptureService

capture = ScreenCaptureService(output_dir="data")

capture.check_monitors()                        # lista os monitores
capture.capture_screen_print(1)                 # print do monitor 1
capture.check_capture_performance(1, scale=0.5) # benchmark com metade da resolução
capture.record_video(1, duration=None, fps=30)  # grava até Ctrl+C
```

Os monitores são numerados a partir de 1. O índice 0 do mss é a área combinada de todos os monitores.

## Depuração no VS Code

O repositório já traz a configuração **"uv: fsss"** em `.vscode/launch.json`. Ela roda `uv sync`
antes de iniciar e escolhe o Python do `.venv` conforme o sistema operacional
(`.venv/Scripts/python.exe` no Windows, `.venv/bin/python` no Linux e no macOS).

É preciso ter a extensão **Python Debugger** (`ms-python.debugpy`) instalada. Depois é só abrir a aba
*Run and Debug* e escolher **uv: fsss**, ou pressionar F5.

## Estrutura

```
src/fsss/
  __init__.py            # main()
  __main__.py            # permite `python -m fsss`
  services/
    screen_capture.py    # ScreenCaptureService: captura, print, benchmark e gravação
data/                    # prints e vídeos gerados
```
