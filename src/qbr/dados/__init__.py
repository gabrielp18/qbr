"""Dados públicos, baixados da fonte na máquina de quem usa e guardados num cache em disco.

Na versão 0.1, só o Banco Central: :func:`sgs`, :func:`focus`, :func:`ptax` e :func:`moedas_ptax`.

O cache fica em ``~/.cache/qbr`` (ou na pasta da variável ``QBR_CACHE``). :func:`definir_cache`
troca a pasta durante a sessão e :func:`limpar_cache` apaga o que estiver guardado. Toda função
aceita ``cache=False``, que baixa de novo sem ler nem gravar nada.

Nenhuma função raspa site da B3 ou da ANBIMA: os termos de uso das duas proíbem coleta
automatizada.
"""
from __future__ import annotations

from .._cache import definir_pasta as definir_cache
from .._cache import limpar as limpar_cache
from .._cache import pasta as pasta_cache
from .._rede import ErroDeDados
from .bcb import SERIES, focus, moedas_ptax, ptax, sgs

__all__ = [
    "sgs", "focus", "ptax", "moedas_ptax", "SERIES",
    "pasta_cache", "definir_cache", "limpar_cache", "ErroDeDados",
]
