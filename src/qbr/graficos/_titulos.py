"""Gráficos dos títulos públicos: fluxos de pagamento e a relação entre preço e taxa."""
from __future__ import annotations

import numpy as np

from ._estilo import LINHA, TRACO, _acabamento, _desenho, _eixo_datas, _eixo_numerico, _ponto, _rotulo, formatar, numero

FONTE_TESOURO = "Cálculo: qbr, pela metodologia do Tesouro Nacional."


def _do(cod: str) -> str:
    """``"da NTN-B"``, ``"do Renda+"``."""
    return ("do " if cod in ("Renda+", "Educa+") else "da ") + cod


def fluxos(titulo_: str, data, vencimento, taxa: float | None = None, *, vna=None, titulo=None, subtitulo=None,
           fonte=FONTE_TESOURO, ax=None, tema=None):
    """Os pagamentos que faltam de um título, em reais, e o valor presente de cada um se ``taxa`` vier.

    Usa :func:`qbr.titulos.fluxos`. Na LTN e na NTN-F a base é o título de R$ 1.000. Nos demais é o VNA
    de ``data`` (``vna=`` ou o calculado), então os valores ficam em reais de hoje, sem a inflação
    que ainda vai entrar.
    """
    from .. import titulos as tt

    cod = tt.titulo(titulo_)
    f = tt.fluxos(cod, data, vencimento)
    if f.empty:
        raise ValueError("o título já venceu")
    if cod in (tt.LTN, tt.NTNF):
        base = 1000.0
    else:
        base = float(vna if vna is not None else (tt.vna_lft(data) if cod == tt.LFT else tt.vna_ntnb(data)))
    nominal = f["valor"].to_numpy() * base
    x = f["pagamento"]
    passo = float(np.min(np.diff(x.to_numpy()).astype("timedelta64[D]").astype(float))) if len(x) > 1 else 180.0
    largura = min(0.6 * passo, 120.0)
    with _desenho(tema, ax) as (t, ax, dono):
        vp = None if taxa is None else nominal * (1 + float(taxa)) ** (-f["prazo"].to_numpy())
        rotulo_vp = None if taxa is None else f"valor presente a {formatar(float(taxa), 'fracao')}"
        if len(f) > 60:
            # parcelas mensais (Renda+, Educa+): área em degraus, que se lê melhor que 240 barras finas
            ax.fill_between(x, nominal, step="mid", color=t.apoio, lw=0, zorder=2, label="valor no pagamento")
            if vp is not None:
                ax.fill_between(x, vp, step="mid", color=t.cor(0), lw=0, zorder=2.2, label=rotulo_vp)
        else:
            ax.bar(x, nominal, width=largura, color=t.apoio, linewidth=0, zorder=2, label="valor no pagamento")
            if vp is not None:
                ax.bar(x, vp, width=largura * 0.55, color=t.cor(0), linewidth=0, zorder=2.2, label=rotulo_vp)
        if len(f) <= 40:
            _rotulo(ax, t, x.iloc[-1], nominal[-1], formatar(nominal[-1], "R$"), dx=0, dy=3, ha="right", va="bottom")
        _eixo_datas(ax)
        _eixo_numerico(ax.yaxis, "R$")
        ax.margins(x=0.03)
        ax.set_ylim(0, float(nominal.max()) * 1.12)
        d0, venc = tt._data(data), tt._data(vencimento)
        if subtitulo is None:
            sobre = "por título de R$ 1.000 de face" if base == 1000.0 else f"sobre o VNA de {formatar(base, 'R$')}"
            subtitulo = f"{len(f)} pagamento{'s' if len(f) > 1 else ''} a partir de {d0:%d/%m/%Y}, {sobre}"
        _acabamento(ax, t, dono, titulo=titulo or f"Fluxos {_do(cod)} de {venc:%m/%Y}", subtitulo=subtitulo,
                    fonte=fonte, legenda=taxa is not None)
    return ax


def preco_taxa(titulo_: str, taxa: float, data, vencimento, *, vna=None, choques=None, titulo=None, subtitulo=None,
               fonte=FONTE_TESOURO, ax=None, tema=None):
    """O PU do título para taxas em volta de ``taxa``, com a reta da duration encostada na curva.

    Usa :func:`qbr.titulos.sensibilidade` (choques de -400 a +400 pontos-base, se não vierem). A
    distância entre a curva e a reta é a convexidade: a reta erra mais quanto maior o choque.
    """
    from .. import titulos as tt

    choques = np.arange(-400, 401, 20) if choques is None else choques
    tab = tt.sensibilidade(titulo_, taxa, data, vencimento, choques=choques, vna=vna)
    a = tab.attrs
    with _desenho(tema, ax) as (t, ax, dono):
        ax.plot(tab["taxa"], tab["pu"], color=t.cor(0), lw=LINHA, label="PU pela metodologia do Tesouro")
        ax.plot(tab["taxa"], a["pu"] * (1 + tab["variacao_duration"]), color=t.tinta_secundaria, lw=1.1, ls=TRACO,
                label="aproximação pela duration")
        _ponto(ax, t, a["taxa"], a["pu"], t.cor(0))
        _rotulo(ax, t, a["taxa"], a["pu"], f"{formatar(a['pu'], 'R$')} a {formatar(a['taxa'], 'fracao')}", dx=8, dy=6,
                va="bottom")
        _eixo_numerico(ax.xaxis, "fracao")
        ax.set_xlabel("taxa ao ano")
        _eixo_numerico(ax.yaxis, "R$")
        if subtitulo is None:
            subtitulo = (f"duration modificada de {numero(a['duration_modificada'], 2)} e convexidade de "
                         f"{numero(a['convexidade'], 1)}, em {a['data']:%d/%m/%Y}")
        _acabamento(ax, t, dono, titulo=titulo or f"Preço e taxa {_do(a['titulo'])} de {a['vencimento']:%m/%Y}",
                    subtitulo=subtitulo, fonte=fonte, legenda=True)
    return ax


__all__ = ["fluxos", "preco_taxa"]
