"""Dados públicos, baixados da fonte na máquina de quem usa e guardados num cache em disco.

- Banco Central: :func:`sgs`, :func:`focus`, :func:`ptax`, :func:`moedas_ptax` e os negócios com
  títulos públicos no Selic, :func:`negociacoes_selic`.
- Banco Central, IF.data: os relatórios trimestrais de cada banco e conglomerado, :func:`ifdata` e
  :func:`ifdata_cadastro`.
- Tesouro Nacional: preços e taxas do Tesouro Direto, :func:`tesouro_direto`.
- IBGE: número-índice do IPCA, :func:`ipca_indice`.
- CVM: o Informe Mensal dos FIDCs, :func:`informe_fidc`, a carteira dos fundos (CDA),
  :func:`carteira_fundos`, o informe diário, :func:`informe_diario`, e o cadastro, :func:`cadastro_fundos`.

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
from .cvm import BLOCOS_CDA, TABELAS_FIDC, cadastro_fundos, carteira_fundos, informe_diario, informe_fidc
from .ibge import ipca_indice
from .ifdata import RELATORIOS_IFDATA, TIPOS_IFDATA, ifdata, ifdata_cadastro
from .selic import negociacoes_selic
from .tesouro import tesouro_direto

__all__ = [
    "sgs", "focus", "ptax", "moedas_ptax", "SERIES", "negociacoes_selic", "tesouro_direto", "ipca_indice",
    "ifdata", "ifdata_cadastro", "RELATORIOS_IFDATA", "TIPOS_IFDATA",
    "informe_fidc", "carteira_fundos", "informe_diario", "cadastro_fundos", "TABELAS_FIDC", "BLOCOS_CDA",
    "pasta_cache", "definir_cache", "limpar_cache", "ErroDeDados",
]
