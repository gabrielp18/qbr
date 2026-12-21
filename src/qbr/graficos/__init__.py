"""Gráficos das análises da qbr, num estilo só, em tema claro ou escuro.

Pede o matplotlib, que não vem com a instalação básica: ``pip install "qbr[graficos]"``.

Cada função desenha uma análise de um módulo da biblioteca, devolve o ``Axes`` do matplotlib e
aceita os mesmos argumentos de acabamento: ``titulo``, ``subtitulo``, ``fonte`` (a nota no pé da
figura), ``ax`` (para desenhar num eixo que já existe) e ``tema``. Os números saem em português
(``13,65%``, ``R$ 1.000,00``) e as datas também.

============================  ===================================================================
Módulo                        Gráficos
============================  ===================================================================
``qbr.dados``                 :func:`serie`, :func:`focus`, :func:`barras`
``qbr.calendario``            :func:`calendario`
``qbr.juros`` (CDI)           :func:`cdi_por_periodo`, :func:`equivalencia_cdi`
``qbr.juros`` (curva)         :func:`curva`, :func:`componentes_curva`, :func:`historico_curva`
``qbr.juros`` (taxa curta)    :func:`leque`, :func:`estrutura_modelo`
``qbr.titulos``               :func:`fluxos`, :func:`preco_taxa`
``qbr.credito``               :func:`roc`, :func:`cascata`, :func:`dispersao`, :func:`dts`
``qbr.risco``                 :func:`backtest_var`, :func:`drawdown`
``qbr.estat``                 :func:`pvalores`, :func:`coeficientes`
============================  ===================================================================

:func:`usar_tema` troca o tema de tudo o que vier depois (``"claro"`` ou ``"escuro"``), :func:`tema`
troca só dentro de um ``with``, e :func:`salvar` grava a figura em PNG, SVG ou PDF.

Exemplo::

    import qbr
    from qbr import graficos

    c = qbr.juros.residuos_ntnb("2026-12-03")
    ax = graficos.curva(c.attrs["curva"], residuos=c)
    graficos.salvar(ax, "curva.png")
"""
from __future__ import annotations

try:
    import matplotlib  # noqa: F401
except ImportError as erro:  # pragma: no cover
    raise ImportError('os gráficos da qbr usam o matplotlib, que não está instalado: pip install "qbr[graficos]"') \
        from erro

from ._calendario import calendario
from ._credito import cascata, dispersao, dts, roc
from ._dados import barras, focus, serie
from ._estilo import CLARO, ESCURO, TEMAS, Tema, formatar, numero, salvar, tema, usar_tema
from ._juros import cdi_por_periodo, componentes_curva, curva, equivalencia_cdi, estrutura_modelo, historico_curva, leque
from ._risco import backtest_var, coeficientes, drawdown, pvalores
from ._titulos import fluxos, preco_taxa

__all__ = [
    "serie", "focus", "calendario", "cdi_por_periodo", "equivalencia_cdi", "curva", "componentes_curva",
    "historico_curva", "leque", "estrutura_modelo", "fluxos", "preco_taxa", "barras", "roc", "cascata", "dispersao",
    "dts", "backtest_var", "drawdown", "pvalores", "coeficientes",
    "usar_tema", "tema", "salvar", "Tema", "TEMAS", "CLARO", "ESCURO", "formatar", "numero",
]
