"""Banco Central: negócios com títulos públicos federais registrados no Selic, mês a mês (dado aberto)."""
from __future__ import annotations

import datetime as dt
import io
import zipfile

import pandas as pd

from .. import _cache
from .._rede import ErroDeDados, obter
from ..calendario import _uma

SELIC_URL = "https://www4.bcb.gov.br/pom/demab/negociacoes/download/Neg{}{}.ZIP"
VALIDADE_HORAS = 12.0

_COLUNAS = {
    "DATA MOV": "liquidacao",
    "SIGLA": "titulo",
    "CODIGO": "codigo",
    "CODIGO ISIN": "isin",
    "EMISSAO": "emissao",
    "VENCIMENTO": "vencimento",
    "NUM DE OPER": "operacoes",
    "QUANT NEGOCIADA": "quantidade",
    "VALOR NEGOCIADO": "valor",
    "PU MIN": "pu_minimo",
    "PU MED": "pu_medio",
    "PU MAX": "pu_maximo",
    "PU LASTRO": "pu_lastro",
    "VALOR PAR": "vna",
    "TAXA MIN": "taxa_minima",
    "TAXA MED": "taxa_media",
    "TAXA MAX": "taxa_maxima",
    "NUM OPER COM CORRETAGEM": "operacoes_com_corretagem",
    "QUANT NEG COM CORRETAGEM": "quantidade_com_corretagem",
}


def _mes(aaaamm: str, tipo: str, cache: bool, validade_horas: float | None) -> pd.DataFrame | None:
    chave = f"selic_neg{tipo}_{aaaamm}"
    fim_do_mes = pd.Period(f"{aaaamm[:4]}-{aaaamm[4:]}", "M").end_time.date()
    # o arquivo de um mês que fechou há mais de 10 dias não muda mais e fica no cache para sempre
    validade = None if dt.date.today() > fim_do_mes + dt.timedelta(days=10) else validade_horas
    bruto = _cache.ler_bytes(chave, ".zip", validade) if cache else None
    if bruto is None:
        r = obter(SELIC_URL.format(tipo, aaaamm), vazio_em_404=True)
        if r is None:
            return None
        bruto = r.content
        if not bruto.startswith(b"PK"):
            raise ErroDeDados(f"Selic {tipo} {aaaamm}: o arquivo não é ZIP ({bruto[:80]!r})")
        if cache:
            _cache.gravar_bytes(chave, ".zip", bruto)
    z = zipfile.ZipFile(io.BytesIO(bruto))
    return pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), sep=";", decimal=",", encoding="latin1",
                       dtype={"CODIGO": str, "CODIGO ISIN": str})


def negociacoes_selic(
    inicio,
    fim=None,
    *,
    titulo: str | None = None,
    extragrupo: bool = True,
    cache: bool = True,
    validade_horas: float | None = VALIDADE_HORAS,
) -> pd.DataFrame:
    """Negócios definitivos com títulos públicos no Selic, por dia de liquidação e título.

    O Banco Central publica um arquivo por mês com a quantidade, o PU mínimo, médio e máximo, a taxa
    e o VNA (``VALOR PAR``) de cada título negociado no dia. ``extragrupo=True`` (padrão) traz só os
    negócios entre instituições de grupos diferentes (arquivo ``NegE``), e ``False``, todos (``NegT``).

    Colunas: ``liquidacao``, ``titulo`` (``"LTN"``, ``"NTN-B"``...), ``codigo``, ``isin``, ``emissao``,
    ``vencimento``, ``operacoes``, ``quantidade``, ``valor``, ``pu_minimo``, ``pu_medio``, ``pu_maximo``,
    ``pu_lastro``, ``vna``, ``taxa_minima``, ``taxa_media``, ``taxa_maxima`` (% ao ano, como no arquivo),
    ``operacoes_com_corretagem`` e ``quantidade_com_corretagem``.

    Cuidados que o arquivo pede:

    - ``liquidacao`` é a data da liquidação, e a maior parte dos negócios liquida no dia útil
      seguinte ao pregão, então os negócios de um pregão aparecem no dia útil seguinte.
    - Na NTN-B, o código 760199 é o título com cupom, o 760198 é o principal e o 760197 são os cupons
      separados (PU perto de R$ 40). Na NTN-F, 950199 é o título, 950198 o principal e 950197 os cupons.
    - O VNA da NTN-B no arquivo é o do último dia 15, sem a inflação do mês que corre. O da LFT é o do
      próprio dia.
    """
    ini = _uma(inicio).normalize()
    fim_ = pd.Timestamp(dt.date.today()) if fim is None else _uma(fim).normalize()
    tipo = "E" if extragrupo else "T"
    partes = []
    for m in pd.period_range(ini.to_period("M"), fim_.to_period("M"), freq="M"):
        d = _mes(m.strftime("%Y%m"), tipo, cache, validade_horas)
        if d is not None:
            partes.append(d)
    if not partes:
        return pd.DataFrame(columns=list(_COLUNAS.values()))
    d = pd.concat(partes, ignore_index=True).rename(columns=_COLUNAS)
    d["titulo"] = d["titulo"].str.strip()
    d["codigo"] = d["codigo"].str.strip()
    for c in ("liquidacao", "emissao", "vencimento"):
        d[c] = pd.to_datetime(d[c], format="%d/%m/%Y")
    d = d[(d["liquidacao"] >= ini) & (d["liquidacao"] <= fim_)]
    if titulo is not None:
        d = d[d["titulo"] == titulo]
    return d.sort_values(["liquidacao", "titulo", "codigo", "vencimento"], kind="stable").reset_index(drop=True)


__all__ = ["negociacoes_selic"]
