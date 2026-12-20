"""Gráfico do calendário: os dias úteis de um ano, mês a mês."""
from __future__ import annotations

import calendar as _cal
import datetime as dt

from matplotlib.patches import FancyBboxPatch, Rectangle

from ._estilo import MESES, _acabamento, _desenho


def calendario(ano: int, *, vigente_em=None, titulo=None, subtitulo=None, fonte=None, ax=None, tema=None):
    """O ano inteiro numa grade de meses por dias, com os dias úteis, os fins de semana e os feriados.

    À direita de cada mês vai a contagem de dias úteis, a mesma de
    :func:`qbr.calendario.dias_uteis_por_mes`. ``vigente_em`` desenha o calendário que o mercado usava
    naquela data (até 22/12/2023, sem o 20 de novembro).
    """
    from .. import calendario as cal

    feriados = set(cal.feriados(ano, vigente_em=vigente_em))
    por_mes = cal.dias_uteis_por_mes(ano, vigente_em=vigente_em)
    with _desenho(tema, ax, tamanho=(9.0, 4.6)) as (t, ax, dono):
        ax.grid(False)
        ax.spines["bottom"].set_visible(False)
        cores = {"util": t.apoio, "fim": t.neutro, "feriado": t.cor(1)}
        for m in range(1, 13):
            y = 12 - m
            for d in range(1, _cal.monthrange(ano, m)[1] + 1):
                data = dt.date(ano, m, d)
                tipo = "fim" if data.weekday() >= 5 else ("feriado" if data in feriados else "util")
                ax.add_patch(FancyBboxPatch((d - 0.41, y - 0.41), 0.82, 0.82, boxstyle="round,pad=0,rounding_size=0.14",
                                            facecolor=cores[tipo], edgecolor="none"))
            ax.text(32.4, y, str(int(por_mes.loc[ano, m])), ha="left", va="center", fontsize=9, color=t.tinta)
        ax.text(32.4, 11.75, "dias\núteis", ha="left", va="bottom", fontsize=8, color=t.tinta_secundaria,
                linespacing=1.0)
        for nome, tipo in (("dia útil", "util"), ("sábado e domingo", "fim"), ("feriado em dia de semana", "feriado")):
            ax.add_patch(Rectangle((0, 0), 0, 0, facecolor=cores[tipo], edgecolor="none", label=nome))
        ax.set_xlim(0.4, 34.6)
        ax.set_ylim(-0.6, 11.6)
        ax.set_aspect("equal")
        ax.set_yticks(range(12), [MESES[11 - i] for i in range(12)])
        ax.set_xticks([1, 5, 10, 15, 20, 25, 31])
        ax.tick_params(axis="x", length=0)
        total = int(por_mes.loc[ano, "ano"])
        if subtitulo is None:
            subtitulo = "feriados nacionais do mercado financeiro, prazo na base 252"
            if vigente_em is not None:
                subtitulo += f", com as regras em vigor em {cal._uma(vigente_em):%d/%m/%Y}"
        _acabamento(ax, t, dono, titulo=titulo or f"Calendário de {ano}: {total} dias úteis", subtitulo=subtitulo,
                    fonte=fonte, legenda=True, colunas=3)
    return ax


__all__ = ["calendario"]
