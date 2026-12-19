"""Cache em disco das respostas brutas das fontes: um JSON por consulta, ou o arquivo como veio (ZIP, CSV).

A pasta é, nesta ordem: a definida por :func:`definir_pasta`, a variável de ambiente ``QBR_CACHE``
ou ``~/.cache/qbr``.
"""
from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path

_PASTA: Path | None = None


def pasta() -> Path:
    """Pasta do cache em uso."""
    if _PASTA is not None:
        return _PASTA
    env = os.environ.get("QBR_CACHE")
    return Path(env).expanduser() if env else Path.home() / ".cache" / "qbr"


def definir_pasta(caminho: str | os.PathLike | None) -> None:
    """Troca a pasta do cache. ``None`` volta ao padrão (``QBR_CACHE`` ou ``~/.cache/qbr``)."""
    global _PASTA
    _PASTA = None if caminho is None else Path(caminho).expanduser()


def _arquivo(chave: str) -> Path:
    return pasta() / (re.sub(r"[^\w.-]", "_", chave) + ".json")


def ler(chave: str, validade_horas: float | None):
    """Conteúdo guardado para ``chave``, ou ``None`` se não houver ou se tiver mais de ``validade_horas``."""
    p = _arquivo(chave)
    if not p.exists():
        return None
    if validade_horas is not None and time.time() - p.stat().st_mtime > validade_horas * 3600:
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def gravar(chave: str, conteudo) -> None:
    p = _arquivo(chave)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(conteudo, ensure_ascii=False), encoding="utf-8")
    tmp.replace(p)


def _arquivo_bruto(chave: str, extensao: str) -> Path:
    return pasta() / (re.sub(r"[^\w.-]", "_", chave) + extensao)


def ler_bytes(chave: str, extensao: str, validade_horas: float | None) -> bytes | None:
    """Arquivo bruto guardado para ``chave`` (um ZIP, um CSV), ou ``None`` se não houver ou se tiver vencido."""
    p = _arquivo_bruto(chave, extensao)
    if not p.exists():
        return None
    if validade_horas is not None and time.time() - p.stat().st_mtime > validade_horas * 3600:
        return None
    try:
        return p.read_bytes()
    except OSError:
        return None


def gravar_bytes(chave: str, extensao: str, conteudo: bytes) -> None:
    p = _arquivo_bruto(chave, extensao)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_bytes(conteudo)
    tmp.replace(p)


def limpar(prefixo: str = "") -> int:
    """Apaga os arquivos do cache cujo nome começa com ``prefixo`` (todos, se vazio). Devolve quantos."""
    p = pasta()
    if not p.exists():
        return 0
    n = 0
    for f in p.glob(f"{prefixo}*"):
        if f.is_file() and f.suffix.lower() in (".json", ".zip", ".csv"):
            f.unlink()
            n += 1
    return n
