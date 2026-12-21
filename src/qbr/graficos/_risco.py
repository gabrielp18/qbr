"""Gráficos de risco e estatística: backtest do VaR, drawdown, p-valores de muitos testes e coeficientes."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ._estilo import (LINHA, TRACO, _acabamento, _com_datas, _desenho, _eixo_datas, _eixo_numerico, _ponto,
                      _referencia, _rotulo, formatar, numero)

MESES = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")


def _data(d) -> str:
    d = pd.Timestamp(d)
    return f"{d.day:02d}/{MESES[d.month - 1]}/{d:%y}"


def backtest_var(previsao: pd.DataFrame, *, unidade: str = "fracao", titulo=None, subtitulo=None, fonte=None,
                 ax=None, tema=None):
    """O retorno de cada dia contra o VaR previsto para ele, com as violações marcadas.

    Recebe a tabela de :func:`qbr.risco.previsao_var`. Os pontos cinza são os retornos, a linha é o VaR com
    o sinal trocado (a perda que o modelo aceitava) e os pontos laranja, os dias em que a perda passou dele.
    O subtítulo traz a contagem e o p-valor do teste de Kupiec.
    """
    from ..risco import kupiec

    nivel = previsao.attrs.get("nivel")
    p = _com_datas(previsao)
    datas = isinstance(p.index, pd.DatetimeIndex)
    viol = p["violacao"].astype(bool)
    with _desenho(tema, ax) as (t, ax, dono):
        ax.scatter(p.index, p["retorno"], s=4, color=t.tinta_secundaria, alpha=0.35, linewidths=0, zorder=2,
                   label="retorno")
        casas = 0 if nivel and abs(nivel * 100 - round(nivel * 100)) < 1e-9 else 1
        nome_var = f"−VaR de {formatar(nivel, 'fracao', casas)}" if nivel else "−VaR"
        ax.plot(p.index, -p["var"], color=t.cor(0), lw=1.2, zorder=3, label=nome_var)
        ax.scatter(p.index[viol], p.loc[viol, "retorno"], s=22, color=t.cor(1), edgecolors=t.fundo, linewidths=0.9,
                   zorder=4, label="violação")
        if datas:
            _eixo_datas(ax)
        _eixo_numerico(ax.yaxis, unidade)
        ax.margins(x=0.01)
        if subtitulo is None:
            k = kupiec(viol, nivel) if nivel else None
            subtitulo = f"{numero(int(viol.sum()), 0)} violações em {numero(len(p), 0)} dias"
            if k:
                subtitulo += f", contra {numero(k['esperadas'], 1)} esperadas (Kupiec p = {numero(k['p_valor'], 3)})"
        metodo = previsao.attrs.get("metodo")
        if titulo is None:
            titulo = "Backtest do VaR" + (f": {metodo}" + (" com calibração conformal"
                                                            if previsao.attrs.get("conformal") else "")
                                          if metodo else "")
        _acabamento(ax, t, dono, titulo=titulo, subtitulo=subtitulo, fonte=fonte, legenda=True)
    return ax


def drawdown(serie, *, retornos: bool = False, titulo=None, subtitulo=None, fonte=None, ax=None, tema=None):
    """A distância até o pico anterior ao longo do tempo, com a maior queda marcada.

    Recebe um preço, uma cota ou um índice, ou uma série de retornos com ``retornos=True``, e usa
    :func:`qbr.risco.drawdown`.
    """
    from ..risco import drawdown as calcular

    d = _com_datas(calcular(serie, retornos=retornos))
    dd = d["drawdown"]
    with _desenho(tema, ax) as (t, ax, dono):
        ax.fill_between(dd.index, dd.to_numpy(), 0, color=t.cor(0), alpha=0.22, linewidth=0, zorder=2)
        ax.plot(dd.index, dd.to_numpy(), color=t.cor(0), lw=1.2, zorder=3)
        fundo = dd.idxmin()
        _ponto(ax, t, fundo, dd[fundo], t.cor(0))
        texto = formatar(float(dd[fundo]), "fracao", 1)
        if isinstance(dd.index, pd.DatetimeIndex):
            texto += f" em {_data(fundo)}"
            _eixo_datas(ax)
        _rotulo(ax, t, fundo, dd[fundo], texto, dx=0, dy=-12, ha="center", va="top")
        _eixo_numerico(ax.yaxis, "fracao")
        ax.set_ylim(min(float(dd.min()) * 1.18, -0.01), 0.005)
        ax.margins(x=0.01)
        if subtitulo is None and isinstance(dd.index, pd.DatetimeIndex):
            pico = d.loc[:fundo, "valor"].idxmax()
            subtitulo = f"maior queda de {formatar(-float(dd[fundo]), 'fracao', 1)}, de {_data(pico)} a {_data(fundo)}"
        _acabamento(ax, t, dono, titulo=titulo or "Drawdown", subtitulo=subtitulo, fonte=fonte)
    return ax


def pvalores(p, *, pi0: float | None = None, faixas: int = 20, nivel_q: float = 0.10, titulo=None, subtitulo=None,
             fonte=None, ax=None, tema=None):
    """O histograma dos p-valores de muitos testes, com a altura que as hipóteses nulas sozinhas dariam.

    Se todos os testes fossem nulos, os p-valores se espalhariam por igual e as barras ficariam todas na
    linha tracejada. O excesso perto de zero são os testes com efeito, e a linha usa a fração de nulas de
    :func:`qbr.estat.pi0` (ou a ``pi0`` dada). O subtítulo diz quantos testes têm q-valor até ``nivel_q``.
    """
    from ..estat import pi0 as estimar, qvalores

    x = np.asarray(p, dtype=float)
    x = x[np.isfinite(x)]
    p0 = estimar(x) if pi0 is None else float(pi0)
    bordas = np.linspace(0, 1, int(faixas) + 1)
    cont, _ = np.histogram(x, bordas)
    with _desenho(tema, ax) as (t, ax, dono):
        largura = 1 / faixas
        ax.bar(bordas[:-1], cont, width=largura, align="edge", color=t.cor(0), edgecolor=t.fundo, linewidth=1.5,
               zorder=2)
        altura = p0 * len(x) / faixas
        ax.axhline(altura, color=t.tinta, lw=1.2, ls=TRACO, zorder=3)
        _rotulo(ax, t, 0.995, altura, f"só nulas, com π₀ = {numero(p0, 2)}", dx=0, dy=6, ha="right", va="bottom")
        ax.set_xlim(0, 1)
        _eixo_numerico(ax.xaxis, None)
        _eixo_numerico(ax.yaxis, None)
        ax.set_xlabel("p-valor")
        ax.set_ylabel("testes")
        if subtitulo is None:
            q = qvalores(x, pi0=p0)
            subtitulo = (f"{numero(len(x), 0)} testes, {numero(int((q <= nivel_q).sum()), 0)} com q-valor até "
                         f"{formatar(nivel_q, 'fracao', 0)}")
        _acabamento(ax, t, dono, titulo=titulo or "Distribuição dos p-valores", subtitulo=subtitulo, fonte=fonte)
    return ax


def coeficientes(regressoes, *, variaveis=None, titulo=None, subtitulo=None, fonte=None, ax=None, tema=None):
    """Cada coeficiente com o intervalo de confiança, de uma ou mais regressões de :func:`qbr.estat.ols`.

    ``regressoes`` é uma regressão ou um ``dict`` com várias por nome, para comparar o mesmo modelo com erros
    diferentes (clássico contra Newey-West) ou modelos diferentes. ``variaveis`` escolhe quais coeficientes
    entram, e sem ela entram todos menos a constante (ou só ela, se for a única).
    """
    if not isinstance(regressoes, dict):
        regressoes = {regressoes.erro: regressoes}
    if len(regressoes) > 8:
        raise ValueError("no máximo 8 regressões num gráfico")
    if variaveis is None:
        todas = list(dict.fromkeys(v for r in regressoes.values() for v in r.tabela.index))
        variaveis = [v for v in todas if v != "constante"] or todas
    k = len(regressoes)
    with _desenho(tema, ax, tamanho=(8.0, 1.6 + 0.55 * len(variaveis) * max(k, 2) / 2)) as (t, ax, dono):
        _referencia(ax, t, 0.0, horizontal=False)
        for i, (nome, r) in enumerate(regressoes.items()):
            desloc = (i - (k - 1) / 2) * 0.22
            for j, v in enumerate(variaveis):
                if v not in r.tabela.index:
                    continue
                linha = r.tabela.loc[v]
                y = j + desloc
                ax.plot([linha["inferior"], linha["superior"]], [y, y], color=t.cor(i), lw=LINHA,
                        solid_capstyle="round", zorder=3, label=nome if j == 0 else None)
                _ponto(ax, t, linha["coef"], y, t.cor(i))
        ax.set_yticks(range(len(variaveis)))
        ax.set_yticklabels(variaveis)
        ax.set_ylim(len(variaveis) - 0.5, -0.5)
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x", color=t.grade, linewidth=0.6)
        _eixo_numerico(ax.xaxis, None)
        if subtitulo is None:
            r0 = next(iter(regressoes.values()))
            subtitulo = f"coeficiente e intervalo de confiança, {numero(r0.n, 0)} observações"
        _acabamento(ax, t, dono, titulo=titulo or "Coeficientes", subtitulo=subtitulo, fonte=fonte,
                    legenda=k > 1)
    return ax


__all__ = ["backtest_var", "drawdown", "pvalores", "coeficientes"]
