"""Juros brasileiros.

- :mod:`qbr.juros.cdi`: CDI diário e acumulado, % do CDI contra CDI+, CDI por ano ou mês.
- :mod:`qbr.juros.curva`: curva de Svensson, o ajuste aos preços de um pregão, a curva real das
  NTN-B negociadas no Selic e o resíduo de cada título contra ela.
- :mod:`qbr.juros.curto_prazo`: modelos de Vasicek e de CIR, com o preço de um título sem cupom, a
  distribuição do juro futuro e a simulação de trajetórias.

O preço, a taxa e o VNA de cada título público estão em :mod:`qbr.titulos`.
"""
from __future__ import annotations

from .cdi import (
    anualizar,
    cdi_acumulado,
    cdi_ao_ano,
    cdi_diario,
    cdi_por_periodo,
    fator,
    indice_cdi,
    percentual_do_cdi,
    percentual_equivalente,
    sensibilidade_do_spread,
    spread_aproximado,
    spread_equivalente,
    tabela_equivalencia,
    taxa_anual,
    taxa_diaria,
)
from .curto_prazo import ModeloDeJuro, cir, juro_continuo, vasicek
from .curva import Svensson, ajustar_svensson, curva_ntnb, curvas_ntnb, residuos_ntnb, svensson, taxas_zero

__all__ = [
    "taxa_diaria", "taxa_anual", "anualizar", "spread_equivalente", "spread_aproximado",
    "percentual_equivalente", "sensibilidade_do_spread", "cdi_diario", "cdi_ao_ano", "fator",
    "cdi_acumulado", "indice_cdi", "percentual_do_cdi", "cdi_por_periodo", "tabela_equivalencia",
    "Svensson", "svensson", "ajustar_svensson", "taxas_zero", "curvas_ntnb", "curva_ntnb", "residuos_ntnb",
    "ModeloDeJuro", "vasicek", "cir", "juro_continuo",
]
