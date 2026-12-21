"""Gráficos dos dados públicos: séries no tempo, expectativas do Focus e barras de um valor por nome."""
from __future__ import annotations

import pandas as pd

from ._estilo import _acabamento, _desenho, _eixo_numerico, _linhas, _rotulo, formatar


def serie(dados, *, unidade: str | None = None, titulo=None, subtitulo=None, fonte=None, rotulo_final: bool = True,
          ax=None, tema=None):
    """Uma ou mais séries no tempo: ``Series`` ou ``DataFrame`` com uma coluna por série e datas no índice.

    ``unidade`` diz como ler os números: ``"%"`` para o que já vem em % (o SGS publica assim),
    ``"fracao"`` para taxas em fração (as contas da qbr devolvem assim), ``"R$"``, ``"pb"`` ou nada.
    Com uma série só, o último valor aparece rotulado no fim da linha. Com mais de uma, a legenda
    fica acima do gráfico. Cabem até oito séries.

    Exemplo: ``serie(qbr.dados.sgs("ipca_12m", "2015-01-01"), unidade="%", titulo="IPCA em 12 meses")``.
    """
    tabela = dados.to_frame() if isinstance(dados, pd.Series) else pd.DataFrame(dados)
    with _desenho(tema, ax) as (t, ax, dono):
        _linhas(ax, t, tabela, unidade=unidade, rotulo_final=rotulo_final)
        if titulo is None and tabela.shape[1] == 1:
            titulo = str(tabela.columns[0])
        _acabamento(ax, t, dono, titulo=titulo, subtitulo=subtitulo, fonte=fonte, legenda=tabela.shape[1] > 1)
    return ax


def _chave_referencia(r) -> tuple:
    """Ordena referências do Focus: ``2027``, ``"12/2026"``, ``"4/2026"`` ou ``"R1/2027"``."""
    s = str(r)
    if "/" in s:
        a, b = s.split("/")
        return int(b), int("".join(ch for ch in a if ch.isdigit()) or 0)
    return int(s) if s.isdigit() else 0, 0


def focus(expectativas: pd.DataFrame, *, referencias=None, estatistica: str = "mediana", unidade: str | None = None,
          titulo=None, subtitulo=None, fonte="Fonte: Banco Central, sistema de expectativas (Focus).", ax=None,
          tema=None):
    """Como a projeção do Focus para cada período andou ao longo das coletas.

    ``expectativas`` é o que :func:`qbr.dados.focus` devolve. Cada linha é uma referência (um ano, um
    mês ou uma reunião do Copom), e ``referencias`` escolhe quais. Sem ela, entram as quatro primeiras
    referências da coleta mais recente. ``estatistica`` pode ser ``"mediana"``, ``"media"``,
    ``"minimo"`` ou ``"maximo"``.
    """
    d = expectativas
    if d.empty:
        raise ValueError("a tabela do Focus está vazia")
    coluna = "reuniao" if "reuniao" in d.columns else "referencia"
    if referencias is None:
        ultima = d[d["data"] == d["data"].max()][coluna].unique()
        referencias = sorted(ultima, key=_chave_referencia)[:4]
    referencias = [str(r) for r in referencias]
    d = d.assign(**{coluna: d[coluna].astype(str)})
    tabela = (d[d[coluna].isin(referencias)]
              .pivot_table(index="data", columns=coluna, values=estatistica, aggfunc="last")
              .reindex(columns=sorted(referencias, key=_chave_referencia)))
    indicador = str(d["indicador"].iloc[0]) if "indicador" in d.columns else "Focus"
    if unidade is None:
        unidade = "R$" if indicador.lower().startswith("câmbio") else "%"
    with _desenho(tema, ax) as (t, ax, dono):
        _linhas(ax, t, tabela, unidade=unidade, rotulo_final=True)
        nome = {"mediana": "mediana", "media": "média", "minimo": "mínimo", "maximo": "máximo"}.get(estatistica,
                                                                                                    estatistica)
        _acabamento(ax, t, dono, titulo=titulo or f"Focus: {indicador}",
                    subtitulo=subtitulo or f"{nome} das projeções em cada coleta, por período projetado",
                    fonte=fonte, legenda=tabela.shape[1] > 1)
    return ax


def barras(valores, *, unidade: str | None = None, maximo: int = 15, casas: int = 1, ordenar: bool = True,
           titulo=None, subtitulo=None, fonte=None, ax=None, tema=None):
    """Barras horizontais, do maior para o menor valor, com o valor escrito no fim de cada barra.

    ``valores`` é uma ``Series`` com os nomes no índice (os bancos do IF.data, os segmentos de FIDC...).
    Ficam as ``maximo`` maiores. Com ``ordenar=False``, as barras seguem a ordem da ``Series``, a primeira
    em cima, e ficam as ``maximo`` primeiras. ``unidade`` diz como escrever os números (``"fracao"``,
    ``"%"``, ``"R$"``, ``"pb"``) e ``casas``, com quantas casas. Para valores em reais grandes, divida antes
    (por 1e9, em bilhões) e diga a escala no título.
    """
    s = pd.Series(valores).dropna().astype(float)
    s = (s.sort_values(ascending=False) if ordenar else s).head(maximo)
    if s.empty:
        raise ValueError("sem valores")
    nomes = [str(n) if len(str(n)) <= 42 else str(n)[:40] + "…" for n in s.index]
    with _desenho(tema, ax, tamanho=(8.0, max(2.6, 0.36 * len(s) + 1.6))) as (t, ax, dono):
        y = list(range(len(s)))[::-1]
        ax.barh(y, s.to_numpy(), height=0.66, color=t.cor(0), linewidth=0, zorder=2)
        for yi, v in zip(y, s.to_numpy()):
            _rotulo(ax, t, v, yi, formatar(v, unidade, casas), dx=4 if v >= 0 else -4, ha="left" if v >= 0 else "right")
        ax.set_yticks(y, nomes)
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x", color=t.grade, linewidth=0.6)
        _eixo_numerico(ax.xaxis, unidade)
        ax.margins(x=0.12)
        _acabamento(ax, t, dono, titulo=titulo or (str(s.name) if s.name is not None else None), subtitulo=subtitulo,
                    fonte=fonte)
    return ax


__all__ = ["serie", "focus", "barras"]
