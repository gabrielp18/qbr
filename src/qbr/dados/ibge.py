"""IBGE: número-índice do IPCA, pela API aberta do SIDRA."""
from __future__ import annotations

import pandas as pd

from .. import _cache
from .._rede import ErroDeDados, obter_json

SIDRA_URL = "https://apisidra.ibge.gov.br/values/t/1737/n1/all/v/2266/p/all"
VALIDADE_HORAS = 12.0


def ipca_indice(*, cache: bool = True, validade_horas: float | None = VALIDADE_HORAS) -> pd.Series:
    """Número-índice do IPCA (dezembro de 1993 = 100), um valor por mês, desde dezembro de 1979.

    O índice vem da tabela 1737 do SIDRA e cada valor fica no primeiro dia do mês, como no SGS. É ele
    que corrige o VNA da NTN-B: a variação mensal que o IBGE divulga com duas casas (série 433 do SGS)
    não refaz o VNA oficial, e a razão entre os números-índice refaz.
    """
    chave = "ibge_ipca_indice"
    linhas = _cache.ler(chave, validade_horas) if cache else None
    if linhas is None:
        js = obter_json(SIDRA_URL, timeout=120)
        if not isinstance(js, list) or len(js) < 2:
            raise ErroDeDados(f"SIDRA: resposta inesperada {str(js)[:160]}")
        linhas = [[r["D3C"], r["V"]] for r in js[1:]]
        if cache:
            _cache.gravar(chave, linhas)
    meses = pd.DatetimeIndex(pd.to_datetime([m for m, _ in linhas], format="%Y%m"), name="data")
    valores = pd.to_numeric(pd.Series([v for _, v in linhas]), errors="coerce").to_numpy()
    s = pd.Series(valores, index=meses, name="ipca_indice").dropna().sort_index()
    return s[~s.index.duplicated(keep="last")]


__all__ = ["ipca_indice"]
