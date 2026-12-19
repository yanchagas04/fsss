# AGENTS.md

Guia para agentes de código que trabalham neste repositório.

## Visão geral

`fsss` (sigla de **Friends Should Share their Screen**) é um aplicativo de transmissão de tela em Python. A captura é feita com **mss**,
a conversão e codificação de quadros com **PyAV** (`av`), e a transmissão em tempo real
será feita com **aiortc** (WebRTC).

- Python 3.12 (ver `.python-version`), gerenciado com **uv** (`uv.lock` versionado).
- Layout `src/`: o pacote é `src/fsss`, com build backend `uv_build`.
- Ponto de entrada: `fsss = "fsss:main"` (`pyproject.toml`); também roda com `python -m fsss`.
- Código, comentários, docstrings e mensagens ao usuário são escritos em **português**.

Versões travadas no `uv.lock`: aiortc 1.17.2, av 19.1.0, mss 10.2.0, numpy 2.5.5.

## Estado atual (dez/2026)

**Feito: captura local** (`src/fsss/services/screen_capture.py`, classe `ScreenCaptureService`)
- `check_monitors()`: lista os monitores (`sct.monitors[1:]`; o índice 0 é a área combinada).
- `capture_screen_print(screen, scale)`: salva um JPG do monitor em `data/`.
- `check_capture_performance(screen, scale)`: mede ms por quadro (captura + conversão) em 60 quadros.
- `record_video(screen, duration, fps, scale)`: grava MP4 H.264 (`libx264`, `ultrafast`, `crf 23`,
  `yuv420p`), sem áudio. O PTS segue o relógio (`time_base = 1/90000`), não a contagem de quadros:
  se a máquina não alcança o fps, o vídeo tem menos quadros mas mantém a duração real.
  Com `duration=None`, grava até Ctrl+C.
- `main()` (`src/fsss/__init__.py`) é hoje um roteiro de teste: lista monitores, mede desempenho
  e grava 10 s do monitor 1.

**Feito: transmissão** (`src/fsss/services/share_screen.py`)
- `ScreenShareTrack`: `MediaStreamTrack` de vídeo; thread produtora com o próprio `mss.MSS`,
  PTS pelo relógio (90 kHz), publica o quadro mais recente no event loop.
- `ShareScreenService`: servidor aiohttp (`GET /` serve `src/fsss/web/index.html`;
  `POST /offer` faz a sinalização SDP). Espectadores dividem a captura via `MediaRelay`.
  `start_sharing()`/`stop_sharing()` são `async`; `run()` bloqueia até Ctrl+C.
- Receptor: página HTML no navegador (`RTCPeerConnection` recvonly, espera o ICE completo).
- `main()` é uma CLI argparse (`--monitor`, `--fps`, `--scale`, `--host`, `--port`).

**Ainda não feito:**
1. Autenticação/senha no servidor (hoje escuta em `0.0.0.0` sem controle de acesso) e TURN.
2. Testes: ainda não existe nenhum, nem pytest nas dependências. A transmissão foi verificada com
   um script descartável (cliente aiortc + captura sintética), sem capturar a tela real.
3. Captura em Wayland (PipeWire/portal) — não verificada com a tela real.

O `README.md` descreve instalação, uso e depuração; atualize-o junto com mudanças de uso.
`transmissao.zip` é um backup antigo, de antes da refatoração para
`services/` (funções soltas em `src/utils/mss.py`). Não é usado; não edite nem dependa dele.

## Estrutura

```
src/fsss/
  __init__.py            # main(): CLI que inicia o compartilhamento
  __main__.py            # permite `python -m fsss`
  services/
    __init__.py          # reexporta ScreenCaptureService e ShareScreenService
    screen_capture.py    # captura, print, benchmark e gravação (mss + av)
    share_screen.py      # transmissão WebRTC (aiortc + aiohttp)
  web/index.html         # página receptora servida pelo app
data/                    # saída de prints e vídeos (gerada; não versionar conteúdo)
.vscode/                 # tasks.json (uv sync) e launch.json (debugpy, módulo fsss)
```

Novos serviços entram em `src/fsss/services/` e são reexportados em `services/__init__.py`.

## Comandos

```bash
uv sync              # cria .venv e instala dependências
uv run fsss          # inicia o compartilhamento (captura a tela de verdade; Ctrl+C para)
uv run python -m fsss
uv add <pacote>      # adicionar dependência (atualiza pyproject.toml e uv.lock)
```

Não existe linter, formatter nem suíte de testes configurados. O código segue o estilo do Black/Ruff
(linhas de até 88 colunas, aspas duplas, type hints com `X | None`).

Atenção: `uv run fsss` captura a tela de verdade e abre uma porta na rede. Não rode isso só para "verificar
se funciona" sem o usuário pedir; para checar imports use `uv run python -c "import fsss"`.

## Pontos de atenção técnicos

- **API do mss 10**: use `mss.MSS()` como context manager (não o antigo `mss.mss()`). `shot.bgra`
  são bytes BGRA; a conversão é `np.frombuffer(...).reshape(h, w, 4)` →
  `av.VideoFrame.from_ndarray(..., format="bgra")` → `.reformat(..., format="yuv420p")`.
- **Dimensões pares**: `yuv420p` exige largura e altura pares. Use sempre `_scaled_size()`, que já
  arredonda para par. Passar `shot.width * scale` direto (como no código antigo) quebra com escalas
  fracionárias.
- **Instância do mss por thread**: um objeto `mss.MSS` não deve ser compartilhado entre threads.
  Crie e use a instância na mesma thread em que `grab()` é chamado.
- **mss é síncrono e bloqueante.** No aiortc, `recv()` é `async`: não chame `sct.grab()` e a
  conversão direto no event loop. Use `asyncio.to_thread`/executor (com a instância do mss
  vivendo naquela thread) ou uma thread produtora com fila.
- **Timestamps no aiortc**: `VideoStreamTrack.next_timestamp()` já fornece `pts`/`time_base`
  (clock de 90 kHz, o mesmo `1/90000` usado em `record_video`) e faz o ritmo do fps padrão.
  Para fps próprio, implemente o ritmo em `MediaStreamTrack` (`kind = "video"`) seguindo a mesma
  lógica de `record_video`: PTS pelo relógio, sem rajadas para compensar atraso.
- **Codificação na transmissão**: o aiortc codifica sozinho (VP8 ou H.264, conforme a negociação).
  O track deve entregar `av.VideoFrame` cru (`yuv420p`), não pacotes já codificados.
- **Wayland**: o mss captura via X11 no Linux. Em sessão Wayland (como a máquina atual,
  CachyOS) a captura pode sair preta ou falhar; é preciso sessão X11, XWayland com permissão ou
  outro backend (PipeWire/portal). O vídeo em `data/` foi gravado em outra máquina.
- **launch.json** usa `.venv/bin/python` por padrão e sobrescreve com
  `.venv/Scripts/python.exe` no bloco `"windows"`. Mantenha essa divisão ao mexer na configuração.
  O projeto é desenvolvido em Windows e Linux: mantenha o código multiplataforma (use `pathlib`,
  sem caminhos fixos).

## Convenções

- Saídas geradas vão para `data/` com nome `<prefixo>_<AAAAMMDD_HHMMSS_ffffff>.<ext>`
  (`_new_path()`); reaproveite esse helper.
- Métodos de diagnóstico usam `print`; ainda não há `logging`. Se for adicionar, troque de forma
  consistente.
- Prefira mudanças pequenas e incrementais; o projeto está no começo e a arquitetura da
  transmissão (sinalização, receptor) ainda é decisão do autor. Pergunte antes de escolher
  framework web ou protocolo de sinalização.
