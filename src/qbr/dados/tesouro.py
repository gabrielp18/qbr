"""Tesouro Nacional: preços e taxas dos títulos do Tesouro Direto, do Tesouro Transparente (dado aberto)."""
from __future__ import annotations

import io

import pandas as pd

from .. import _cache
from .._rede import ErroDeDados, obter
from ..calendario import _uma

TESOURO_DIRETO_URL = (
    "https://www.tesourotransparente.gov.br/ckan/dataset/df56aa42-484a-4a59-8184-7676580c81e3/resource/"
    "796d2059-14e9-44e3-80c9-2d9e30b405c1/download/PrecoTaxaTesouroDireto.csv"
)
VALIDADE_HORAS = 12.0

_COLUNAS = {
    "Tipo Titulo": "nome",
    "Data Vencimento": "vencimento",
    "Data Base": "data",
    "Taxa Compra Manha": "taxa_compra",
    "Taxa Venda Manha": "taxa_venda",
    "PU Compra Manha": "pu_compra",
    "PU Venda Manha": "pu_venda",
    "PU Base Manha": "pu_base",
}


def tesouro_direto(
    inicio=None,
    fim=None,
    *,
    titulo: str | None = None,
    cache: bool = True,
    validade_horas: float | None = VALIDADE_HORAS,
) -> pd.DataFrame:
    """Taxas e preços dos títulos do Tesouro Direto, uma linha por dia e vencimento, desde 31/12/2004.

    Colunas: ``data``, ``titulo`` (o código, como ``"NTN-B"``), ``nome`` (como no Tesouro Direto),
    ``vencimento``, ``taxa_compra`` e ``taxa_venda`` (% ao ano, como publicadas), ``pu_compra``,
    ``pu_venda`` e ``pu_base`` (R$). São os preços da manhã. ``titulo`` filtra um título, pelo código
    ou pelo nome. O arquivo inteiro tem uns 15 MB e fica no cache.

    Para refazer esses preços com :func:`qbr.titulos.pu`, a data certa é a da liquidação:

    - a compra liquida no dia útil seguinte (D+1);
    - a venda liquida no mesmo dia desde 13/09/2021, e antes disso liquidava no dia seguinte;
    - o Tesouro Direto não liquida em 31/12, então a compra feita no dia 30 liquida no começo de
      janeiro, já sem o cupom da NTN-F de 1º de janeiro;
    - até 22/12/2023 o prazo conta com o 20 de novembro como dia útil, e a compra de 22/12/2023, que
      liquidou em 26/12, ainda usou o calendário antigo.

    Com essas datas, os preços de LTN e NTN-F de 2020 a 2026 batem ao centavo.
    """
    chave = "tesouro_direto"
    bruto = _cache.ler_bytes(chave, ".csv", validade_horas) if cache else None
    if bruto is None:
        bruto = obter(TESOURO_DIRETO_URL, timeout=300).content
        if not bruto.startswith(b"Tipo Titulo"):
            raise ErroDeDados(f"Tesouro Transparente: resposta inesperada {bruto[:160]!r}")
        if cache:
            _cache.gravar_bytes(chave, ".csv", bruto)
    d = pd.read_csv(io.BytesIO(bruto), sep=";", decimal=",", encoding="latin1").rename(columns=_COLUNAS)
    from ..titulos import NOMES_TESOURO_DIRETO, titulo as _codigo

    d["data"] = pd.to_datetime(d["data"], format="%d/%m/%Y")
    d["vencimento"] = pd.to_datetime(d["vencimento"], format="%d/%m/%Y")
    d["titulo"] = d["nome"].map(NOMES_TESOURO_DIRETO).fillna(d["nome"].map(lambda n: "NTN-C" if "IGPM" in n else n))
    if titulo is not None:
        try:
            cod = _codigo(titulo)
        except ValueError:
            cod = titulo
        d = d[(d["titulo"] == cod) | (d["nome"] == titulo)]
    if inicio is not None:
        d = d[d["data"] >= _uma(inicio)]
    if fim is not None:
        d = d[d["data"] <= _uma(fim)]
    colunas = ["data", "titulo", "nome", "vencimento", "taxa_compra", "taxa_venda", "pu_compra", "pu_venda", "pu_base"]
    return d[colunas].sort_values(["data", "titulo", "vencimento"], kind="stable").reset_index(drop=True)


__all__ = ["tesouro_direto"]
