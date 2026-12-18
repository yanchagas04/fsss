# fsss — Friends Should Share their Screen

Aplicativo de transmissão de tela em Python. O nome `fsss` é a sigla de **Friends Should Share
their Screen**.

A captura de tela usa [mss](https://github.com/BoboTiG/python-mss), a conversão e a codificação
de vídeo usam [PyAV](https://github.com/PyAV-Org/PyAV) e a transmissão em tempo real usará
[aiortc](https://github.com/aiortc/aiortc) (WebRTC).

> **Status:** em desenvolvimento. A captura e a gravação local já funcionam; a transmissão via
> WebRTC ainda não foi implementada.

## Funcionalidades

- [x] Listar os monitores disponíveis
- [x] Salvar um print de um monitor (JPG)
- [x] Medir o desempenho da captura (ms por quadro e FPS máximo)
- [x] Gravar um monitor em MP4 (H.264, sem áudio), com fps e escala configuráveis
- [ ] Transmitir a tela via WebRTC (aiortc)
- [ ] Receptor (navegador ou cliente)
- [ ] Interface de linha de comando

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

Por enquanto, o `main()` é um roteiro de teste: ele lista os monitores, mede o desempenho da captura
do monitor 1 e grava 10 segundos desse monitor. Os arquivos gerados ficam em `data/`.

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
