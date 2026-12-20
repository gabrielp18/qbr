"""Gráficos dos dados públicos: séries no tempo e expectativas do Focus."""
from __future__ import annotations

import pandas as pd

from ._estilo import _acabamento, _desenho, _linhas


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


__all__ = ["serie", "focus"]
