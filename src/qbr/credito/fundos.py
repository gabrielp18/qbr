"""Carteira dos fundos pela CDA da CVM: o preço que os fundos dão a cada ativo e as debêntures de cada fundo."""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..dados import cvm


def precos_cda(carteira: pd.DataFrame, *, minimo_fundos: int = 1) -> pd.DataFrame:
    """O preço que os fundos dão a cada ativo no fim do mês, tirado da CDA.

    Recebe um bloco de :func:`qbr.dados.carteira_fundos` (o 4, das debêntures e ações, é o mais comum) e
    divide o valor de mercado de cada posição pela quantidade. Fica uma linha por ``CD_ATIVO``, com
    ``preco`` (a mediana entre os fundos), ``minimo`` e ``maximo``, ``dispersao`` (máximo menos mínimo,
    sobre a mediana), ``fundos`` (quantos fundos têm o ativo), ``valor`` (o valor de mercado somado) e
    ``tipo`` (``TP_ATIVO``, como "Debênture simples").

    Fundos diferentes podem marcar o mesmo papel a preços diferentes. A mediana resiste a um fundo que marca
    fora, e a ``dispersao`` mostra quando não há consenso. ``minimo_fundos`` descarta os ativos com menos
    fundos que isso.
    """
    d = carteira[(carteira["QT_POS_FINAL"] > 0) & (carteira["VL_MERC_POS_FINAL"] > 0)]
    d = d[d["CD_ATIVO"].notna()].assign(pu=lambda x: x["VL_MERC_POS_FINAL"] / x["QT_POS_FINAL"])
    g = d.groupby("CD_ATIVO")
    out = pd.DataFrame({
        "preco": g["pu"].median(),
        "minimo": g["pu"].min(),
        "maximo": g["pu"].max(),
        "fundos": g["cnpj"].nunique(),
        "valor": g["VL_MERC_POS_FINAL"].sum(),
        "tipo": g["TP_ATIVO"].agg(lambda s: s.mode().iat[0] if s.notna().any() else np.nan)
        if "TP_ATIVO" in d.columns else np.nan,
    })
    out["dispersao"] = (out["maximo"] - out["minimo"]) / out["preco"]
    out = out[out["fundos"] >= minimo_fundos]
    cols = ["preco", "minimo", "maximo", "dispersao", "fundos", "valor", "tipo"]
    return out[cols].sort_values("valor", ascending=False)


def debentures_por_fundo(mes, *, cache: bool = True) -> pd.DataFrame:
    """As debêntures na carteira de cada fundo no fim do mês, pela CDA, com o PL do fundo.

    Uma linha por fundo (``cnpj``) que tem debênture, com ``nome``, ``debentures`` (o valor de mercado
    somado), ``papeis`` (quantos códigos diferentes), ``pl`` e ``fracao`` (debêntures sobre o PL). As
    posições que o fundo pôs em sigilo ficam fora do arquivo do mês e, portanto, fora da conta.
    """
    b4 = cvm.carteira_fundos(mes, bloco=4, cache=cache)
    deb = b4[b4["TP_APLIC"].fillna("").str.contains("Deb")]
    g = deb.groupby("cnpj").agg(debentures=("VL_MERC_POS_FINAL", "sum"), papeis=("CD_ATIVO", "nunique"))
    pl = cvm.carteira_fundos(mes, bloco="PL", cache=cache).drop_duplicates("cnpj", keep="last").set_index("cnpj")
    g["nome"] = pl["nome"].reindex(g.index)
    g["pl"] = pl["VL_PATRIM_LIQ"].reindex(g.index)
    g["fracao"] = g["debentures"] / g["pl"].where(g["pl"] > 0)
    return g.reset_index()[["cnpj", "nome", "debentures", "papeis", "pl", "fracao"]].sort_values(
        "debentures", ascending=False, ignore_index=True)


__all__ = ["precos_cda", "debentures_por_fundo"]
