"""Crédito: FIDCs e fundos pelos dados abertos da CVM, Merton, z-spread, modelo de PD e sua validação.

- :mod:`qbr.credito.fidc`: o painel de FIDCs por fundo e mês, com inadimplência, provisão, subordinação e
  rentabilidade por cota, as correções de rótulo do informe e a cascata de perdas entre as cotas.
- :mod:`qbr.credito.fundos`: o preço que os fundos dão a cada debênture e as debêntures de cada fundo, pela CDA.
- :mod:`qbr.credito.merton`: valor e volatilidade dos ativos, distância até o default e PD.
- :mod:`qbr.credito.spread`: o z-spread de um título contra uma curva.
- :mod:`qbr.credito.dts`: duration vezes spread, o teste da hipótese do DTS e o VaR de spread de uma carteira.
- :mod:`qbr.credito.painel_spreads`: o painel de spreads por papel e mês, lido de um CSV seu ou sintético.
- :mod:`qbr.credito.logit`: a logística com penalidade L2 dos modelos de PD, com recalibração do nível.
- :mod:`qbr.credito.validacao`: AUC, KS, curva ROC e intervalo por bootstrap que sorteia fundos inteiros.

Os dados vêm de :mod:`qbr.dados` (CVM e Banco Central). Preço e taxa de debênture da ANBIMA ou da B3 não
são baixados, porque os termos de uso das duas proíbem coleta automatizada. As contas de spread leem o
arquivo que você tem, com :func:`ler_spreads`.
"""
from __future__ import annotations

from .fidc import (
    SEGMENTOS,
    TROCAS_DE_ROTULO,
    cascata_cotas,
    corrigir_setor_publico,
    corrigir_tipos,
    painel_fidc,
    resumo_fidc,
    tipo_da_classe,
    universo_fidc,
)
from .dts import dts, elasticidade_vol, var_spread, vol_por_faixa
from .fundos import debentures_por_fundo, precos_cda
from .logit import Logit, ajustar_logit
from .merton import merton, merton_ingenuo
from .painel_spreads import SINONIMOS, evento_a_frente, ler_spreads, spreads_sinteticos
from .spread import zspread
from .validacao import auc, bootstrap, curva_roc, ks

__all__ = [
    "painel_fidc", "universo_fidc", "resumo_fidc", "cascata_cotas", "tipo_da_classe", "corrigir_tipos",
    "corrigir_setor_publico", "TROCAS_DE_ROTULO", "SEGMENTOS",
    "precos_cda", "debentures_por_fundo",
    "merton", "merton_ingenuo", "zspread",
    "dts", "vol_por_faixa", "elasticidade_vol", "var_spread",
    "ler_spreads", "spreads_sinteticos", "evento_a_frente", "SINONIMOS",
    "Logit", "ajustar_logit",
    "auc", "ks", "curva_roc", "bootstrap",
]
