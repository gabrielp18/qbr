"""DTS (duration vezes spread): o risco de spread de uma carteira de crédito e o VaR dele.

A hipótese do DTS (Ben Dor, Dynkin, Hyman, Houweling, van Leeuwen e Penninga, 2007) é que o spread anda em
proporção a ele mesmo: um papel a 4% varia o dobro, em pontos-base, de um papel a 2%. Se for assim, a perda de
um papel quando os spreads abrem ``x``% é ``duration × spread × x``, e o produto ``duration × spread`` mede o
risco melhor que a duration sozinha. :func:`elasticidade_vol` testa a hipótese num painel.

Os painéis seguem o formato de :mod:`qbr.credito.painel_spreads`.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..estat.regressao import ols
from ..risco.var import var_es


def dts(duration, spread):
    """Duration vezes spread, papel a papel. Com duration em anos e spread em fração ao ano, um DTS de 0,10 perde
    10% do valor se o spread do papel subir 100% (dobrar), ou 1% se subir 10%."""
    if isinstance(duration, pd.Series) or isinstance(spread, pd.Series):
        return (duration * spread).rename("dts")
    return np.asarray(duration, dtype=float) * np.asarray(spread, dtype=float)


def _variacoes(painel: pd.DataFrame) -> pd.DataFrame:
    """A variação do spread de cada papel de um mês para o seguinte, só entre meses seguidos e sem o mês do evento."""
    d = painel.sort_values(["codigo", "data"])
    if "evento" in d.columns:
        d = d[d["evento"] != 1]
    mes = d["data"].dt.year * 12 + d["data"].dt.month
    anterior = d.groupby("codigo")["spread"].shift(1)
    seguido = mes - d.assign(_m=mes).groupby("codigo")["_m"].shift(1) == 1
    v = d.assign(spread_anterior=anterior)[seguido & anterior.gt(0)].copy()
    v["variacao"] = v["spread"] - v["spread_anterior"]
    v["relativa"] = v["variacao"] / v["spread_anterior"]
    return v


def vol_por_faixa(painel: pd.DataFrame, faixas: int = 5) -> pd.DataFrame:
    """O desvio da variação mensal do spread em cada faixa de nível do spread.

    Separa as variações pelo spread do mês anterior em ``faixas`` grupos do mesmo tamanho. Em cada faixa,
    ``spread`` é a mediana do nível, ``desvio`` o desvio-padrão da variação (em fração ao ano) e ``relativo``
    o da variação dividida pelo nível. Se o DTS vale, ``desvio`` cresce na mesma proporção do ``spread`` e
    ``relativo`` fica parecido em todas as faixas.
    """
    v = _variacoes(painel)
    if len(v) < 10 * faixas:
        raise ValueError("poucas variações para separar em faixas")
    v["faixa"] = pd.qcut(v["spread_anterior"], int(faixas), labels=range(1, int(faixas) + 1))
    g = v.groupby("faixa", observed=True)
    t = pd.DataFrame({"spread": g["spread_anterior"].median(), "desvio": g["variacao"].std(),
                      "relativo": g["relativa"].std(), "n": g.size()})
    t.index.name = "faixa"
    return t


def elasticidade_vol(painel: pd.DataFrame, faixas: int = 10) -> pd.Series:
    """O expoente ``β`` em ``desvio da variação ∝ spread ** β``, estimado entre as faixas de :func:`vol_por_faixa`.

    É a regressão do log do desvio no log do spread mediano de cada faixa. ``β`` perto de 1 apoia o DTS, e
    perto de 0 diz que o spread anda o mesmo tanto em pontos-base em qualquer nível, que é a hipótese por trás
    de medir o risco pela duration sozinha. Devolve ``beta``, ``erro_padrao``, ``inferior``, ``superior`` e
    ``r2``. O erro-padrão é o clássico, sobre ``faixas`` pontos.
    """
    t = vol_por_faixa(painel, faixas)
    r = ols(np.log(t["desvio"]), np.log(t["spread"]).rename("log_spread"), erro="classico")
    c = r.tabela.loc["log_spread"]
    return pd.Series({"beta": c["coef"], "erro_padrao": c["erro_padrao"], "inferior": c["inferior"],
                      "superior": c["superior"], "r2": r.r2}, name="elasticidade")


def _choques(v: pd.DataFrame, coluna: str, codigos, emissor_de: dict, setor_de: dict) -> pd.DataFrame:
    """A variação de cada papel da carteira em cada mês, preenchida pela do emissor, do setor e do mercado."""
    meses = sorted(v["data"].unique())
    tabela = v.pivot_table(index="data", columns="codigo", values=coluna, aggfunc="last").reindex(meses)
    por_emissor = v.groupby(["data", "emissor"])[coluna].median().unstack().reindex(meses) \
        if "emissor" in v.columns else None
    por_setor = v.groupby(["data", "setor"])[coluna].median().unstack().reindex(meses) \
        if "setor" in v.columns else None
    mercado = v.groupby("data")[coluna].median().reindex(meses)
    out = {}
    for c in codigos:
        x = tabela[c] if c in tabela.columns else pd.Series(np.nan, index=meses)
        e, s = emissor_de.get(c), setor_de.get(c)
        if por_emissor is not None and e in por_emissor.columns:
            x = x.fillna(por_emissor[e])
        if por_setor is not None and s in por_setor.columns:
            x = x.fillna(por_setor[s])
        out[c] = x.fillna(mercado)
    return pd.DataFrame(out, index=meses)


def var_spread(carteira: pd.DataFrame, painel: pd.DataFrame, nivel: float = 0.95, *,
               metodo: str = "dts") -> pd.Series:
    """O VaR e o ES de um mês do risco de spread de uma carteira, por simulação histórica.

    ``carteira`` tem uma linha por papel, com ``codigo`` e ``valor`` (em reais), e pode trazer ``duration`` e
    ``spread``. O que faltar vem do último mês de cada papel no ``painel``. Cada mês do histórico do painel é
    um cenário:

    - Com ``metodo="dts"``, o spread de cada papel sobe na mesma proporção em que subiu naquele mês, e a perda
      é ``valor × duration × spread × variação relativa``.
    - Com ``metodo="absoluto"``, o spread sobe os mesmos pontos-base, e a perda é ``valor × duration × variação``.

    Papel sem dado num mês leva a variação mediana do emissor, depois a do setor e por fim a do painel
    inteiro. Os meses de evento ficam fora do histórico, porque a perda de um default é risco de crédito, e não
    de spread.

    Devolve ``valor``, ``duration``, ``spread`` e ``dts`` (médias ponderadas pelo valor), ``cs01`` (reais
    perdidos se todos os spreads subirem 1 pb), ``var`` e ``es`` (em fração da carteira, de
    :func:`qbr.risco.var_es`), ``var_reais``, ``es_reais``, ``pior_mes`` e ``meses``. O retorno da carteira em
    cada mês do histórico fica em ``attrs["retornos"]``.
    """
    if metodo not in ("dts", "absoluto"):
        raise ValueError('metodo precisa ser "dts" ou "absoluto"')
    if not {"codigo", "valor"} <= set(carteira.columns):
        raise ValueError("a carteira precisa das colunas codigo e valor")
    ultimo = painel.sort_values("data").groupby("codigo").last()
    c = carteira.set_index("codigo").copy()
    for col in ("duration", "spread"):
        if col not in c.columns:
            c[col] = np.nan
        c[col] = c[col].fillna(ultimo[col].reindex(c.index))
    if c[["duration", "spread"]].isna().any().any():
        faltam = c.index[c[["duration", "spread"]].isna().any(axis=1)].tolist()
        raise ValueError(f"sem duration ou spread para {faltam}")
    emissor_de = ultimo["emissor"].to_dict() if "emissor" in ultimo.columns else {}
    setor_de = ultimo["setor"].to_dict() if "setor" in ultimo.columns else {}
    v = _variacoes(painel)
    coluna = "relativa" if metodo == "dts" else "variacao"
    choques = _choques(v, coluna, c.index, emissor_de, setor_de)
    sensib = c["valor"] * c["duration"] * (c["spread"] if metodo == "dts" else 1.0)
    perda_reais = -(choques * sensib).sum(axis=1)
    total = float(c["valor"].sum())
    retorno = perda_reais / total
    ve = var_es(retorno, nivel)
    w = c["valor"] / total
    out = pd.Series({
        "valor": total, "duration": float((w * c["duration"]).sum()), "spread": float((w * c["spread"]).sum()),
        "dts": float((w * c["duration"] * c["spread"]).sum()), "cs01": float((c["valor"] * c["duration"]).sum() * 1e-4),
        "var": ve["var"], "es": ve["es"], "var_reais": ve["var"] * total, "es_reais": ve["es"] * total,
        "pior_mes": float(-retorno.min()), "meses": int(len(retorno)),
    }, name=f"VaR de spread, {metodo}")
    out.attrs["retornos"] = retorno.rename("retorno")
    return out


__all__ = ["dts", "vol_por_faixa", "elasticidade_vol", "var_spread"]
