"""Dados públicos, baixados da fonte na máquina de quem usa e guardados num cache em disco.

- Banco Central: :func:`sgs`, :func:`focus`, :func:`ptax`, :func:`moedas_ptax` e os negócios com
  títulos públicos no Selic, :func:`negociacoes_selic`.
- Tesouro Nacional: preços e taxas do Tesouro Direto, :func:`tesouro_direto`.
- IBGE: número-índice do IPCA, :func:`ipca_indice`.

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
from .ibge import ipca_indice
from .selic import negociacoes_selic
from .tesouro import tesouro_direto

__all__ = [
    "sgs", "focus", "ptax", "moedas_ptax", "SERIES", "negociacoes_selic", "tesouro_direto", "ipca_indice",
    "pasta_cache", "definir_cache", "limpar_cache", "ErroDeDados",
]
