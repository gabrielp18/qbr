"""Pedidos HTTP com novas tentativas, usados por todos os módulos de dados."""
from __future__ import annotations

import time

import requests

from . import __version__

UA = {"User-Agent": f"qbr/{__version__} (biblioteca python, dados publicos)"}


class ErroDeDados(RuntimeError):
    """A fonte respondeu com erro depois de todas as tentativas."""


def obter(
    url: str,
    params: dict | None = None,
    *,
    tentativas: int = 4,
    espera: float = 3.0,
    timeout: float = 120,
    vazio_em_404: bool = False,
) -> requests.Response | None:
    """GET com novas tentativas em erro de rede, 429 e 5xx.

    Com ``vazio_em_404=True``, um 404 devolve ``None`` em vez de erro: o SGS responde 404
    ("Value(s) not found") quando a janela pedida não tem nenhum dado.
    """
    ultimo = None
    for i in range(tentativas):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=timeout)
        except requests.RequestException as e:
            ultimo = str(e)[:200]
        else:
            if r.status_code == 200:
                return r
            if r.status_code == 404 and vazio_em_404:
                return None
            ultimo = f"HTTP {r.status_code}: {r.text[:160]}"
            if r.status_code not in (429, 500, 502, 503, 504):
                break
        if i < tentativas - 1:
            time.sleep(espera * (i + 1))
    raise ErroDeDados(f"{url} -> {ultimo}")


def obter_json(url: str, params: dict | None = None, *, tentativas: int = 4, espera: float = 3.0, **kw):
    """Como :func:`obter`, mas devolve o JSON já lido (``None`` se for 404 com ``vazio_em_404``).

    O SGS às vezes responde 200 com uma página HTML de erro no lugar do JSON, quando está
    sobrecarregado, e esse caso também ganha novas tentativas.
    """
    for i in range(tentativas):
        r = obter(url, params, tentativas=tentativas, espera=espera, **kw)
        if r is None:
            return None
        try:
            return r.json()
        except ValueError as e:
            erro, inicio = e, r.text[:160]
        if i < tentativas - 1:
            time.sleep(espera * (i + 1))
    raise ErroDeDados(f"{url} -> resposta não é JSON: {inicio}") from erro
