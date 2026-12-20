"""Gráficos de juros: CDI por período, % do CDI contra CDI+, curva de Svensson e modelos de taxa curta."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from matplotlib.patches import Rectangle

from ._estilo import (
    LINHA,
    _acabamento,
    _com_datas,
    _desenho,
    _eixo_datas,
    _eixo_numerico,
    _linhas,
    _ponto,
    _referencia,
    _rotulo,
    formatar,
    numero,
)

FONTE_CDI = "Fonte: Banco Central (CDI, série 12 do SGS). Cálculo: qbr."
FONTE_SELIC = "Fonte: Banco Central (negócios no Selic, Focus) e IBGE (IPCA). Cálculo: qbr."


# ----------------------------------------------------------------------------- CDI


def _nome_periodo(p: pd.Period) -> str:
    codigo = p.freqstr[0]
    if codigo in ("Y", "A"):
        return str(p.year)
    if codigo == "Q":
        return f"{p.quarter}T{p.year % 100:02d}"
    return f"{('jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez')[p.month - 1]}/{p.year % 100:02d}"


def cdi_por_periodo(tabela: pd.DataFrame, *, coluna: str = "rentabilidade", rotulos: bool | None = None, titulo=None,
                    subtitulo=None, fonte=FONTE_CDI, ax=None, tema=None):
    """Colunas com a rentabilidade do CDI em cada período, a tabela de :func:`qbr.juros.cdi_por_periodo`.

    ``coluna="ao_ano"`` mostra cada período levado a 252 dias úteis, o que deixa meses e anos na mesma
    escala. O período incompleto (cortado pelo início ou pelo fim) aparece num tom mais claro. Até 16
    colunas, cada uma leva o valor no topo.
    """
    s = tabela[coluna].astype(float)
    parcial = tabela["parcial"].astype(bool) if "parcial" in tabela else pd.Series(False, index=tabela.index)
    n = len(s)
    if n == 0:
        raise ValueError("a tabela está vazia")
    x = np.arange(n)
    with _desenho(tema, ax) as (t, ax, dono):
        cores = [t.apoio if p else t.cor(0) for p in parcial]
        ax.bar(x, s.to_numpy(), width=0.62, color=cores, linewidth=0, zorder=2)
        ax.axhline(0, color=t.eixo, lw=0.8, zorder=2.5)
        if rotulos is None:
            rotulos = n <= 16
        if rotulos:
            casas = 2 if s.abs().max() < 0.05 else 1
            for xi, v in zip(x, s):
                _rotulo(ax, t, xi, v, formatar(v, "fracao", casas), dx=0, dy=3 if v >= 0 else -3, ha="center",
                        va="bottom" if v >= 0 else "top")
        passo = max(1, math.ceil(n / 16))
        ax.set_xticks(x[::passo], [_nome_periodo(p) for p in tabela.index[::passo]])
        ax.tick_params(axis="x", length=0)
        _eixo_numerico(ax.yaxis, "fracao")
        ax.margins(x=0.02, y=0.12)
        if parcial.any():
            ax.add_patch(Rectangle((0, 0), 0, 0, color=t.cor(0), label="período completo"))
            ax.add_patch(Rectangle((0, 0), 0, 0, color=t.apoio, label="período incompleto"))
        freq = tabela.index.freqstr[0] if isinstance(tabela.index, pd.PeriodIndex) else "Y"
        nome = {"Y": "ano", "A": "ano", "Q": "trimestre", "M": "mês"}.get(freq, "período")
        padrao = f"CDI de cada {nome}" + (", levado a 252 dias úteis" if coluna == "ao_ano" else "")
        _acabamento(ax, t, dono, titulo=titulo or padrao, subtitulo=subtitulo, fonte=fonte, legenda=bool(parcial.any()))
    return ax


def equivalencia_cdi(tabela: pd.DataFrame | None = None, *, marcar: float | None = None, titulo=None, subtitulo=None,
                     fonte=None, ax=None, tema=None):
    """O spread de CDI + que rende o mesmo que cada % do CDI, conforme o nível do CDI.

    ``tabela`` é a de :func:`qbr.juros.tabela_equivalencia` (a padrão, se não vier). ``marcar`` traça
    uma linha num nível de CDI e rotula o spread de cada percentual nele.
    """
    from ..juros.cdi import tabela_equivalencia

    tabela = tabela_equivalencia() if tabela is None else tabela
    nomes = [f"{numero(p * 100, 0 if abs(p * 100 - round(p * 100)) < 1e-9 else 1)}% do CDI" for p in tabela.columns]
    with _desenho(tema, ax) as (t, ax, dono):
        _linhas(ax, t, tabela.set_axis(nomes, axis=1), unidade="fracao", rotulo_final=False, datas=False)
        _eixo_numerico(ax.xaxis, "fracao")
        ax.set_xlabel("CDI ao ano")
        ax.set_ylabel("spread equivalente, ao ano")
        if marcar is not None:
            from ..juros.cdi import spread_equivalente

            _referencia(ax, t, marcar, horizontal=False)
            for i, p in enumerate(tabela.columns):
                v = float(spread_equivalente(p, marcar))
                _ponto(ax, t, marcar, v, t.cor(i))
                _rotulo(ax, t, marcar, v, f"CDI + {formatar(v, 'fracao')}")
        _acabamento(ax, t, dono, titulo=titulo or "Quanto vale cada % do CDI em CDI + spread",
                    subtitulo=subtitulo or "spread que dá o mesmo rendimento em um ano de CDI constante",
                    fonte=fonte, legenda=True)
    return ax


# ----------------------------------------------------------------------------- curva


def curva(curva, *, residuos: pd.DataFrame | None = None, prazo_minimo: float | None = None,
          prazo_maximo: float | None = None, a_termo: bool = True, titulo=None, subtitulo=None, fonte=None, ax=None,
          tema=None):
    """A taxa zero de uma :class:`qbr.juros.Svensson`, a taxa a termo e, se vierem, os títulos do dia.

    ``residuos`` é a tabela de :func:`qbr.juros.residuos_ntnb`: cada título aparece pela taxa
    negociada, na altura da sua duration, e o de maior resíduo leva o número em pontos-base.

    A curva começa em ``prazo_minimo``: 1 ano com ``residuos`` (a curva das NTN-B não usa título mais
    curto que isso) e 0,25 sem eles. Antes do primeiro título, a forma de Svensson só extrapola.
    """
    tmin = prazo_minimo if prazo_minimo is not None else (1.0 if residuos is not None else 0.25)
    tmax = prazo_maximo or (max(30.0, float(residuos["duration"].max())) if residuos is not None else 30.0)
    prazos = np.linspace(tmin, tmax, 240)
    with _desenho(tema, ax) as (t, ax, dono):
        ax.plot(prazos, curva.taxa(prazos), color=t.cor(0), lw=LINHA, label="taxa zero")
        if a_termo:
            ax.plot(prazos, curva.taxa_a_termo(prazos, prazos + 0.01), color=t.cor(1), lw=LINHA,
                    label="taxa a termo instantânea")
        if residuos is not None and len(residuos):
            ax.plot(residuos["duration"], residuos["taxa"], "o", ms=6.5, color=t.cor(2), mec=t.fundo, mew=1.5,
                    zorder=4, label="títulos negociados, pela duration")
            r = residuos.loc[residuos["residuo"].abs().idxmax()]
            _rotulo(ax, t, r["duration"], r["taxa"], f"{r['vencimento']:%m/%Y}: {numero(r['residuo'], 1)} pb",
                    dx=0, dy=9 if r["residuo"] >= 0 else -9, ha="center", va="bottom" if r["residuo"] >= 0 else "top")
        _eixo_numerico(ax.yaxis, "fracao")
        _eixo_numerico(ax.xaxis, None)
        ax.set_xlabel("prazo em anos de 252 dias úteis")
        ax.set_xlim(0, tmax * 1.02)
        if titulo is None:
            data = residuos.attrs.get("data") if residuos is not None else None
            titulo = f"Curva de juro real das NTN-B em {data:%d/%m/%Y}" if data is not None else "Curva de juros"
        if subtitulo is None and curva.titulos:
            subtitulo = f"Svensson ajustada a {curva.titulos} títulos, erro quadrático médio de {numero(curva.erro, 1)} pb"
        if fonte is None and residuos is not None:
            fonte = FONTE_SELIC
        _acabamento(ax, t, dono, titulo=titulo, subtitulo=subtitulo, fonte=fonte, legenda=True)
    return ax


def componentes_curva(curva, *, prazo_minimo: float = 0.5, prazo_maximo: float = 30.0, titulo=None, subtitulo=None,
                      fonte=None, ax=None, tema=None):
    """A taxa zero e as parcelas que a somam: nível, inclinação e curvaturas (:meth:`qbr.juros.Svensson.componentes`)."""
    prazos = np.linspace(prazo_minimo, prazo_maximo, 240)
    comp = curva.componentes(prazos)
    nomes = {"taxa": "taxa zero", "nivel": "nível (b0)", "inclinacao": "inclinação (b1)",
             "curvatura": "curvatura (b2)", "curvatura2": "segunda curvatura (b3)"}
    colunas = ["taxa", "nivel", "inclinacao", "curvatura"]
    if (comp["curvatura2"].abs() > 1e-12).any():
        colunas.append("curvatura2")
    with _desenho(tema, ax) as (t, ax, dono):
        ax.axhline(0, color=t.eixo, lw=0.8)
        _linhas(ax, t, comp[colunas].rename(columns=nomes), unidade="fracao", rotulo_final=False, datas=False)
        _eixo_numerico(ax.xaxis, None)
        ax.set_xlabel("prazo em anos de 252 dias úteis")
        ax.set_xlim(0, prazo_maximo * 1.02)
        _acabamento(ax, t, dono, titulo=titulo or "As parcelas da curva de Svensson",
                    subtitulo=subtitulo or "a taxa zero de cada prazo é a soma das parcelas", fonte=fonte, legenda=True,
                    colunas=3)
    return ax


def historico_curva(curvas: pd.DataFrame, prazos=(2, 5, 10, 20), *, titulo=None, subtitulo=None, fonte=FONTE_SELIC,
                    ax=None, tema=None):
    """A taxa zero de alguns prazos ao longo dos pregões, a partir da tabela de :func:`qbr.juros.curvas_ntnb`."""
    from ..juros.curva import taxas_zero

    if curvas.empty:
        raise ValueError("a tabela de curvas está vazia")
    tz = taxas_zero(curvas, prazos)
    tz.columns = [formatar(p, "anos", 0 if float(p).is_integer() else 1) for p in prazos]
    with _desenho(tema, ax) as (t, ax, dono):
        _linhas(ax, t, tz, unidade="fracao", rotulo_final=False)
        a, b = curvas.index.min(), curvas.index.max()
        _acabamento(ax, t, dono, titulo=titulo or "Taxa zero da curva em cada prazo",
                    subtitulo=subtitulo or f"{len(curvas)} pregões, de {a:%d/%m/%Y} a {b:%d/%m/%Y}", fonte=fonte,
                    legenda=True)
    return ax


# ----------------------------------------------------------------------------- modelos de taxa curta


def leque(modelo, r0: float, *, anos: float = 5.0, historico: pd.Series | None = None, niveis=(0.5, 0.9),
          simulacao: pd.DataFrame | None = None, titulo=None, subtitulo=None, fonte=None, ax=None, tema=None):
    """O juro esperado por um :class:`qbr.juros.ModeloDeJuro` e as faixas de probabilidade em volta dele.

    As faixas saem de :meth:`qbr.juros.ModeloDeJuro.distribuicao`: com ``niveis=(0.5, 0.9)``, a faixa
    escura junta metade das trajetórias e a clara, 90%. ``r0`` é a taxa contínua ao ano de partida, e
    o gráfico mostra a taxa efetiva, ``exp(r) - 1``. ``historico`` (taxa contínua com datas no índice)
    desenha o passado antes do leque, e ``simulacao`` (de :meth:`~qbr.juros.ModeloDeJuro.simular`)
    acrescenta algumas trajetórias sorteadas.
    """
    niveis = sorted(niveis, reverse=True)
    probs = sorted({round((1 - n) / 2, 6) for n in niveis} | {round((1 + n) / 2, 6) for n in niveis})
    prazos = np.linspace(anos / 60, anos, 60)
    dist = modelo.distribuicao(r0, prazos, probs)
    h = np.r_[0.0, prazos]
    if historico is not None:
        hist = _com_datas(pd.Series(historico).dropna())
        inicio = hist.index[-1]

        def eixo_x(anos_):
            return inicio + pd.to_timedelta(np.asarray(anos_) * 365.25, unit="D")
    else:
        def eixo_x(anos_):
            return np.asarray(anos_)
    x = eixo_x(h)
    with _desenho(tema, ax) as (t, ax, dono):
        for i, n in enumerate(niveis):
            baixo = np.expm1(np.r_[r0, dist[round((1 - n) / 2, 6)].to_numpy()])
            alto = np.expm1(np.r_[r0, dist[round((1 + n) / 2, 6)].to_numpy()])
            ax.fill_between(x, baixo, alto, color=t.cor(0), alpha=0.13 + 0.14 * i, lw=0,
                            label=f"{numero(n * 100, 0)}% de probabilidade")
        if simulacao is not None:
            xs = eixo_x(simulacao.index.to_numpy())
            for j, c in enumerate(simulacao.columns[:8]):
                ax.plot(xs, np.expm1(simulacao[c].to_numpy()), color=t.tinta_secundaria, lw=0.6, alpha=0.7,
                        label="trajetórias sorteadas" if j == 0 else None)
        ax.plot(x, np.expm1(modelo.esperanca(r0, h)), color=t.cor(0), lw=LINHA, label="juro esperado")
        if historico is not None:
            ax.plot(hist.index, np.expm1(hist.to_numpy()), color=t.tinta, lw=1.3, label="histórico")
            _eixo_datas(ax)
        else:
            _eixo_numerico(ax.xaxis, None)
            ax.set_xlabel("anos à frente")
        media = math.expm1(modelo.theta)
        _referencia(ax, t, media, f"média de longo prazo: {formatar(media, 'fracao', 1)}")
        _eixo_numerico(ax.yaxis, "fracao")
        if subtitulo is None:
            subtitulo = (f"velocidade de volta de {numero(modelo.kappa, 3)} ao ano (meia-vida de "
                         f"{numero(modelo.meia_vida, 2)} anos), partindo de {formatar(math.expm1(r0), 'fracao')}")
        _acabamento(ax, t, dono, titulo=titulo or f"{modelo.modelo}: juro esperado e faixas de probabilidade",
                    subtitulo=subtitulo, fonte=fonte, legenda=True)
    return ax


def estrutura_modelo(modelos, r0: float, *, prazos=None, mercado: pd.Series | None = None, titulo=None,
                     subtitulo=None, fonte=None, ax=None, tema=None):
    """A taxa que cada modelo dá a um título sem cupom de cada prazo, contra as taxas do mercado.

    ``modelos`` é um :class:`qbr.juros.ModeloDeJuro`, uma lista deles ou um dicionário ``{nome: modelo}``.
    ``mercado`` é uma série com o prazo em anos no índice e a taxa efetiva ao ano, em fração, nos valores.
    """
    from ..juros.curto_prazo import ModeloDeJuro

    if isinstance(modelos, ModeloDeJuro):
        modelos = {modelos.modelo: modelos}
    elif not isinstance(modelos, dict):
        modelos = {m.modelo: m for m in modelos}
    tmax = max(10.0, float(mercado.index.max())) if mercado is not None and len(mercado) else 10.0
    prazos = np.linspace(0.05, tmax, 200) if prazos is None else np.asarray(prazos, dtype=float)
    with _desenho(tema, ax) as (t, ax, dono):
        for i, (nome, m) in enumerate(modelos.items()):
            ax.plot(prazos, m.taxa(r0, prazos), color=t.cor(i), lw=LINHA, label=nome)
        if mercado is not None:
            ax.plot(mercado.index, mercado.to_numpy(dtype=float), "o", ms=6.5, color=t.cor(len(modelos)), mec=t.fundo,
                    mew=1.5, zorder=4, label=str(mercado.name or "mercado"))
        _eixo_numerico(ax.yaxis, "fracao")
        _eixo_numerico(ax.xaxis, None)
        ax.set_xlabel("prazo em anos de 252 dias úteis")
        _acabamento(ax, t, dono, titulo=titulo or "Taxa de cada prazo pelos modelos",
                    subtitulo=subtitulo or (f"título sem cupom, com o juro de partida em "
                                            f"{formatar(math.expm1(r0), 'fracao')} ao ano"),
                    fonte=fonte, legenda=True)
    return ax


__all__ = ["cdi_por_periodo", "equivalencia_cdi", "curva", "componentes_curva", "historico_curva", "leque",
           "estrutura_modelo"]
