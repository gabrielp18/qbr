"""qbr: dados públicos e contas do mercado brasileiro, do jeito que a mesa calcula.

Módulos da versão 0.1:

- ``qbr.dados``: séries do SGS, Focus e PTAX do Banco Central, com cache em disco.
- ``qbr.calendario``: feriados nacionais, dias úteis e base 252.
- ``qbr.juros``: CDI diário e acumulado, % do CDI contra CDI+.

Exemplo::

    import qbr
    qbr.juros.cdi_acumulado("2025-01-02", "2025-12-31")
    qbr.calendario.dias_uteis("2026-12-14", "2032-01-01")
"""
from __future__ import annotations

__version__ = "0.1.0"

from . import calendario, dados, juros  # noqa: E402

__all__ = ["calendario", "dados", "juros", "__version__"]
