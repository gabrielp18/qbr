"""CDI na base 252: taxa do dia, fator acumulado e a conversão entre % do CDI e CDI + spread.

Toda taxa entra e sai em fração: 13,65% ao ano é ``0.1365``, 110% do CDI é ``1.10`` e CDI + 1,29%
é ``spread=0.0129``. As funções de conversão aceitam números ou arrays do numpy.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .. import calendario
from ..calendario import BASE, _uma
from ..dados import sgs

# ----------------------------------------------------------------------------- conversões


def taxa_diaria(taxa_anual):
    """Taxa de um dia útil para uma taxa anual na base 252: ``(1 + c) ** (1/252) - 1``."""
    return (1 + taxa_anual) ** (1 / BASE) - 1


def taxa_anual(taxa_diaria):
    """Taxa anual na base 252 para uma taxa de um dia útil: ``(1 + d) ** 252 - 1``."""
    return (1 + taxa_diaria) ** BASE - 1


def anualizar(rentabilidade, dias_uteis):
    """Rentabilidade de ``dias_uteis`` dias úteis levada a ano de 252: ``(1 + r) ** (252/du) - 1``."""
    return (1 + rentabilidade) ** (BASE / dias_uteis) - 1


def spread_equivalente(percentual, cdi):
    """Spread ``s`` tal que CDI + ``s`` rende o mesmo que ``percentual`` do CDI num ano de CDI constante.

    ``s = [1 + p((1 + c)^(1/252) - 1)]^252 / (1 + c) - 1``. Com o CDI a 13,65%, 110% do CDI
    equivale a CDI + 1,29%.
    """
    return (1 + percentual * taxa_diaria(cdi)) ** BASE / (1 + cdi) - 1


def spread_aproximado(percentual, cdi):
    """Regra de bolso para :func:`spread_equivalente`: ``(p - 1) ln(1 + c)``. Erra por poucos centésimos."""
    return (percentual - 1) * np.log1p(cdi)


def percentual_equivalente(spread, cdi):
    """Percentual ``p`` do CDI que rende o mesmo que CDI + ``spread`` com o CDI constante em ``cdi``.

    ``p = [((1 + c)(1 + s))^(1/252) - 1] / [(1 + c)^(1/252) - 1]``. Para manter CDI + 1,29% com o
    CDI a 8%, é preciso pedir 116,6% do CDI.
    """
    return (((1 + cdi) * (1 + spread)) ** (1 / BASE) - 1) / taxa_diaria(cdi)


def sensibilidade_do_spread(percentual, cdi):
    """Derivada de :func:`spread_equivalente` em relação ao CDI: quanto spread se perde por ponto de corte.

    A 110% e com o CDI a 13,65%, dá 0,089: cada ponto a menos no CDI tira 0,089 ponto do spread.
    A aproximação é ``(p - 1) / (1 + c)``.
    """
    t = taxa_diaria(cdi)
    return (1 + percentual * t) ** (BASE - 1) * (percentual * (1 + cdi) ** (1 / BASE) - (1 + percentual * t)) / (
        1 + cdi
    ) ** 2


# ----------------------------------------------------------------------------- séries do Banco Central


def cdi_diario(inicio=None, fim=None, **kw) -> pd.Series:
    """CDI de cada dia útil, em fração ao dia (série 12 do SGS dividida por 100).

    Aceita os mesmos argumentos de :func:`qbr.dados.sgs` (``cache``, ``validade_horas``).
    """
    return (sgs(12, inicio, fim, **kw) / 100).rename("cdi")


def cdi_ao_ano(inicio=None, fim=None, **kw) -> pd.Series:
    """CDI anualizado na base 252, em fração ao ano (série 4389 do SGS dividida por 100)."""
    return (sgs(4389, inicio, fim, **kw) / 100).rename("cdi_ao_ano")


def fator(taxas_diarias, percentual: float = 1.0, spread: float = 0.0) -> float:
    """Fator acumulado de uma sequência de taxas diárias: ``prod(1 + p d) * (1 + s) ** (n/252)``.

    Um papel a 110% do CDI rende ``1 + 1,10 d`` por dia, e um papel a CDI + 1,29% rende ``(1 + d)``
    vezes ``1,0129 ** (1/252)``.
    """
    d = np.asarray(taxas_diarias, dtype=float)
    if np.isnan(d).any():
        raise ValueError("há taxa vazia (NaN) na sequência")
    return float(np.prod(1 + percentual * d) * (1 + spread) ** (d.size / BASE))


def _taxas_no_periodo(inicio, fim, cdi: pd.Series | None) -> pd.Series:
    """CDI dos dias úteis de ``inicio`` (inclusive) a ``fim`` (exclusive), conferindo o calendário."""
    ini, fim_ = _uma(inicio).normalize(), _uma(fim).normalize()
    vazio = pd.Series(dtype=float, index=pd.DatetimeIndex([], name="data"), name="cdi")
    if fim_ <= ini:
        return vazio
    ultimo = fim_ - pd.Timedelta(days=1)
    esperado = calendario.datas_uteis(ini, ultimo)
    if not len(esperado):
        return vazio
    if cdi is None:
        cdi = cdi_diario(esperado[0], esperado[-1])
    trecho = cdi.loc[esperado[0] : esperado[-1]]
    sobra = trecho.index.difference(esperado)
    if len(sobra):
        raise ValueError(f"há CDI em dia que o calendário não tem como útil: {[d.date().isoformat() for d in sobra[:5]]}")
    taxas = trecho.reindex(esperado)
    falta = taxas.index[taxas.isna()]
    if len(falta):
        lista = [d.date().isoformat() for d in falta[:5]]
        raise ValueError(f"falta o CDI de {len(falta)} dia(s) útil(eis), a começar por {lista}. "
                         "Se forem os últimos dias, o Banco Central ainda não publicou")
    return taxas.rename("cdi")


def cdi_acumulado(inicio, fim, percentual: float = 1.0, spread: float = 0.0, *, cdi: pd.Series | None = None) -> float:
    """Rentabilidade de uma aplicação em CDI de ``inicio`` até ``fim``, em fração.

    Usa o CDI dos dias úteis de ``inicio`` (inclusive) a ``fim`` (exclusive), a convenção do fator
    DI: o CDI de um dia rende de um dia útil para o seguinte. Com ``percentual`` e ``spread``, dá o
    rendimento de um papel a ``percentual`` do CDI ou a CDI + ``spread``.

    Se faltar o CDI de algum dia útil do período, a função para com erro em vez de pular o dia.
    ``cdi`` aceita uma série já baixada (fração ao dia, como :func:`cdi_diario`).
    """
    return fator(_taxas_no_periodo(inicio, fim, cdi).to_numpy(), percentual, spread) - 1


def indice_cdi(
    inicio,
    fim,
    percentual: float = 1.0,
    spread: float = 0.0,
    *,
    base: float = 1.0,
    cdi: pd.Series | None = None,
) -> pd.Series:
    """Valor, em cada dia útil de ``inicio`` a ``fim`` (inclusive), de ``base`` aplicado em ``inicio``.

    O primeiro valor é ``base``, e o de cada dia seguinte acumula o CDI dos dias úteis anteriores.
    """
    datas = calendario.datas_uteis(inicio, fim)
    if not len(datas):
        return pd.Series(dtype=float, index=pd.DatetimeIndex([], name="data"), name="indice")
    taxas = _taxas_no_periodo(datas[0], datas[-1], cdi).to_numpy()
    diarios = (1 + percentual * taxas) * (1 + spread) ** (1 / BASE)
    valores = base * np.concatenate([[1.0], np.cumprod(diarios)])
    return pd.Series(valores, index=pd.DatetimeIndex(datas, name="data"), name="indice")


def percentual_do_cdi(rentabilidade: float, inicio, fim, *, cdi: pd.Series | None = None) -> float:
    """Quanto ``rentabilidade`` foi do CDI no mesmo período, pela razão que fundos e bancos divulgam.

    É ``rentabilidade / cdi_acumulado(inicio, fim)``: 1,20% contra 1,00% do CDI dá ``1.20`` (120%).
    """
    return rentabilidade / cdi_acumulado(inicio, fim, cdi=cdi)


__all__ = [
    "taxa_diaria", "taxa_anual", "anualizar", "spread_equivalente", "spread_aproximado",
    "percentual_equivalente", "sensibilidade_do_spread", "cdi_diario", "cdi_ao_ano", "fator",
    "cdi_acumulado", "indice_cdi", "percentual_do_cdi",
]
