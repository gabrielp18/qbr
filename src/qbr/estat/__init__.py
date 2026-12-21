"""Estatística para séries do mercado: regressão com erro-padrão robusto, bootstrap em blocos e testes múltiplos.

- :mod:`qbr.estat.regressao`: mínimos quadrados com erro-padrão clássico, de White ou de Newey-West.
- :mod:`qbr.estat.bootstrap`: intervalo de confiança por bootstrap em blocos, circular ou estacionário.
- :mod:`qbr.estat.multiplos`: Bonferroni, Holm, Benjamini-Hochberg, a fração de nulas e os q-valores de
  Storey, e o alfa de muitos fundos de uma vez.

Só numpy, pandas e scipy.
"""
from __future__ import annotations

from .bootstrap import TIPOS, bootstrap_blocos, indices_blocos
from .multiplos import AJUSTES, ajustar_pvalores, alfas, pi0, qvalores
from .regressao import ERROS, Regressao, defasagens_automaticas, ols

__all__ = [
    "ols", "Regressao", "defasagens_automaticas", "ERROS",
    "bootstrap_blocos", "indices_blocos", "TIPOS",
    "ajustar_pvalores", "pi0", "qvalores", "alfas", "AJUSTES",
]
