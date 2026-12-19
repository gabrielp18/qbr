"""qbr: dados públicos e contas do mercado brasileiro, do jeito que a mesa calcula.

Módulos:

- ``qbr.dados``: séries do SGS, Focus e PTAX, negócios com títulos públicos no Selic, preços do
  Tesouro Direto e número-índice do IPCA, com cache em disco.
- ``qbr.calendario``: feriados nacionais, dias úteis e base 252.
- ``qbr.juros``: CDI diário e acumulado, % do CDI contra CDI+, curva de Svensson e modelos de
  Vasicek e CIR.
- ``qbr.titulos``: preço, taxa, fluxos, VNA e duration dos títulos públicos federais.

Exemplo::

    import qbr
    qbr.juros.cdi_acumulado("2025-01-02", "2025-12-31")
    qbr.titulos.pu("LTN", 0.1444, "2026-12-14", "2032-01-01")
"""
from __future__ import annotations

__version__ = "0.2.0"

from . import calendario, dados, juros, titulos  # noqa: E402

__all__ = ["calendario", "dados", "juros", "titulos", "__version__"]
