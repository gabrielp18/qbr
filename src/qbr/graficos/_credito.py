"""Gráficos de crédito: curva ROC de um modelo, cascata de perdas entre as cotas e dispersão de indicadores."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ._estilo import LINHA, TRACO, _acabamento, _desenho, _eixo_numerico, _rotulo, formatar, numero

FONTE_CVM = "Fonte: CVM, Informe Mensal dos FIDCs. Cálculo: qbr."


def roc(escores, evento, *, titulo=None, subtitulo=None, fonte=None, ax=None, tema=None):
    """A curva ROC de um ou mais escores, com a AUC de cada um.

    ``escores`` é um escore (array ou ``Series``, maior quer dizer mais risco) ou um ``dict`` (ou
    ``DataFrame``) com um escore por nome, todos contra o mesmo ``evento`` (0 ou 1). Usa
    :func:`qbr.credito.curva_roc` e :func:`qbr.credito.auc`. A diagonal tracejada é o escore sem informação.
    """
    from ..credito import auc, curva_roc

    if isinstance(escores, pd.DataFrame):
        escores = {str(c): escores[c] for c in escores.columns}
    elif not isinstance(escores, dict):
        nome = escores.name if isinstance(escores, pd.Series) and escores.name is not None else "modelo"
        escores = {str(nome): escores}
    if len(escores) > 8:
        raise ValueError("no máximo 8 escores num gráfico")
    with _desenho(tema, ax) as (t, ax, dono):
        ax.plot([0, 1], [0, 1], color=t.tinta_secundaria, lw=1.1, ls=TRACO, zorder=1.5)
        aucs = {}
        for i, (nome, s) in enumerate(escores.items()):
            c = curva_roc(s, evento)
            aucs[nome] = auc(s, evento)
            # retas entre os pontos: um grupo de empates sai como uma diagonal, e a área sob a curva é a AUC
            ax.plot(c["falsos"], c["verdadeiros"], color=t.cor(i), lw=LINHA,
                    label=f"{nome} (AUC {numero(aucs[nome], 3)})")
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1.01)
        _eixo_numerico(ax.xaxis, "fracao")
        _eixo_numerico(ax.yaxis, "fracao")
        ax.set_xlabel("fração dos sem evento acima do corte")
        ax.set_ylabel("fração dos eventos acima do corte")
        ax.grid(axis="x", color=t.grade, linewidth=0.6)
        if subtitulo is None:
            y = np.asarray(evento, dtype=float)
            y = y[np.isfinite(y)]
            subtitulo = f"{numero(y.sum(), 0)} eventos em {numero(len(y), 0)} observações"
            if len(escores) == 1:
                subtitulo += f", AUC de {numero(next(iter(aucs.values())), 3)}"
        _acabamento(ax, t, dono, titulo=titulo or "Curva ROC", subtitulo=subtitulo, fonte=fonte,
                    legenda=len(escores) > 1)
    return ax


def cascata(*, subordinada: float, senior: float, mezanino: float = 0.0, titulo=None, subtitulo=None, fonte=None,
            ax=None, tema=None):
    """Quanto cada cota perde à medida que a perda da carteira cresce, de zero ao PL inteiro.

    Recebe o PL de cada cota de um fundo (ou de um grupo de fundos somados) e usa
    :func:`qbr.credito.cascata_cotas`. O eixo x é a perda da carteira em fração do PL e o eixo y, a perda
    de cada cota em fração do valor dela. A linha tracejada marca a perda a partir da qual a sênior perde.
    """
    from ..credito import cascata_cotas

    total = subordinada + mezanino + senior
    if total <= 0:
        raise ValueError("o PL das cotas precisa ser positivo")
    x = np.linspace(0, 1, 401)
    c = cascata_cotas(x * total, subordinada=subordinada, mezanino=mezanino, senior=senior)
    cotas = [("subordinada", subordinada), ("mezanino", mezanino), ("sênior", senior)]
    colunas = {"subordinada": "fracao_subordinada", "mezanino": "fracao_mezanino", "sênior": "fracao_senior"}
    with _desenho(tema, ax) as (t, ax, dono):
        i = 0
        for nome, valor in cotas:
            if valor > 0:
                ax.plot(x, c[colunas[nome]], color=t.cor(i), lw=LINHA, label=nome)
            i += 1
        protecao = (subordinada + mezanino) / total
        if 0 < protecao < 1:
            ax.axvline(protecao, color=t.tinta_secundaria, lw=1.1, ls=TRACO, zorder=1.5)
            _rotulo(ax, t, protecao, 0.5, f"a sênior perde a partir de {formatar(protecao, 'fracao', 1)}", dx=6)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1.03)
        _eixo_numerico(ax.xaxis, "fracao")
        _eixo_numerico(ax.yaxis, "fracao")
        ax.set_xlabel("perda da carteira, em fração do PL")
        ax.set_ylabel("perda da cota, em fração dela")
        ax.grid(axis="x", color=t.grade, linewidth=0.6)
        if subtitulo is None:
            partes = [f"{formatar(v / total, 'fracao', 1)} {nome}" for nome, v in cotas if v > 0]
            texto = ", ".join(partes[:-1]) + " e " + partes[-1] if len(partes) > 1 else partes[0]
            subtitulo = "PL com " + texto
        _acabamento(ax, t, dono, titulo=titulo or "Cascata de perdas entre as cotas", subtitulo=subtitulo,
                    fonte=fonte, legenda=True)
    return ax


def dispersao(dados: pd.DataFrame, x: str, y: str, *, grupo: str | None = None, unidade_x: str | None = None,
              unidade_y: str | None = None, corte: float | None = 0.99, titulo=None, subtitulo=None, fonte=None,
              ax=None, tema=None):
    """Um ponto por linha de ``dados``, com a coluna ``x`` contra a coluna ``y`` (dois indicadores de cada
    fundo do painel, por exemplo).

    ``grupo`` pinta os pontos pela coluna dada, com até oito grupos (os maiores, e o resto entra em "outros").
    ``unidade_x`` e ``unidade_y`` dizem como ler os números (``"fracao"``, ``"%"``, ``"R$"``...).
    ``corte`` limita os eixos ao percentil dado, para que poucos pontos extremos não espremam o resto. O
    subtítulo diz quantos ficaram fora.
    """
    d = dados[[c for c in dict.fromkeys([x, y, grupo]) if c is not None]].dropna(subset=[x, y])
    if d.empty:
        raise ValueError("sem linhas com x e y")
    with _desenho(tema, ax) as (t, ax, dono):
        if grupo is None:
            ax.scatter(d[x], d[y], s=14, color=t.cor(0), alpha=0.55, linewidths=0, zorder=2)
        else:
            ordem = d[grupo].value_counts().index.tolist()
            if len(ordem) > 8:
                d = d.assign(**{grupo: d[grupo].where(d[grupo].isin(ordem[:7]), "outros")})
                ordem = ordem[:7] + ["outros"]
            for i, g in enumerate(ordem):
                parte = d[d[grupo] == g]
                ax.scatter(parte[x], parte[y], s=14, color=t.cor(i), alpha=0.6, linewidths=0, zorder=2, label=str(g))
        fora = 0
        if corte is not None:
            lx, ly = d[x].quantile([1 - corte, corte]), d[y].quantile([1 - corte, corte])
            folga_x, folga_y = 0.03 * (lx.iloc[1] - lx.iloc[0] or 1), 0.03 * (ly.iloc[1] - ly.iloc[0] or 1)
            ax.set_xlim(lx.iloc[0] - folga_x, lx.iloc[1] + folga_x)
            ax.set_ylim(ly.iloc[0] - folga_y, ly.iloc[1] + folga_y)
            fora = int((~d[x].between(*lx) | ~d[y].between(*ly)).sum())
        _eixo_numerico(ax.xaxis, unidade_x)
        _eixo_numerico(ax.yaxis, unidade_y)
        ax.set_xlabel(x)
        ax.set_ylabel(y)
        ax.grid(axis="x", color=t.grade, linewidth=0.6)
        if subtitulo is None:
            subtitulo = f"{numero(len(d), 0)} pontos"
            if fora:
                subtitulo += f", {numero(fora, 0)} fora dos eixos"
        _acabamento(ax, t, dono, titulo=titulo or f"{y} contra {x}", subtitulo=subtitulo, fonte=fonte,
                    legenda=grupo is not None)
    return ax


__all__ = ["roc", "cascata", "dispersao"]
