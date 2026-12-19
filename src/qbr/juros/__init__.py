"""Juros brasileiros. Na versão 0.1, o CDI: :mod:`qbr.juros.cdi`."""
from __future__ import annotations

from .cdi import (
    anualizar,
    cdi_acumulado,
    cdi_ao_ano,
    cdi_diario,
    fator,
    indice_cdi,
    percentual_do_cdi,
    percentual_equivalente,
    sensibilidade_do_spread,
    spread_aproximado,
    spread_equivalente,
    taxa_anual,
    taxa_diaria,
)

__all__ = [
    "taxa_diaria", "taxa_anual", "anualizar", "spread_equivalente", "spread_aproximado",
    "percentual_equivalente", "sensibilidade_do_spread", "cdi_diario", "cdi_ao_ano", "fator",
    "cdi_acumulado", "indice_cdi", "percentual_do_cdi",
]
