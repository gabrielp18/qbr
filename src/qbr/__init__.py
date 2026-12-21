"""qbr: dados públicos e contas do mercado brasileiro, do jeito que a mesa calcula.

Módulos:

- ``qbr.dados``: séries do SGS, Focus e PTAX, negócios com títulos públicos no Selic, preços do
  Tesouro Direto, número-índice do IPCA, IF.data dos bancos e os informes de fundos e FIDCs da CVM,
  com cache em disco.
- ``qbr.calendario``: feriados nacionais, dias úteis e base 252.
- ``qbr.juros``: CDI diário e acumulado, % do CDI contra CDI+, curva de Svensson e modelos de
  Vasicek e CIR.
- ``qbr.titulos``: preço, taxa, fluxos, VNA, duration e convexidade dos títulos públicos federais.
- ``qbr.credito``: painel de FIDCs, carteira dos fundos, Merton, z-spread, logística com penalidade L2,
  validação de modelos de PD (AUC, KS e bootstrap por fundo), DTS e VaR de spread.
- ``qbr.risco``: VaR e ES, backtest de Kupiec e Christoffersen, drawdown e Sharpe com erro-padrão.
- ``qbr.estat``: regressão com erro-padrão de Newey-West, bootstrap em blocos e testes múltiplos (FDR).
- ``qbr.graficos``: um gráfico para cada análise, num estilo só (pede ``pip install "qbr[graficos]"``).

Exemplo::

    import qbr
    qbr.juros.cdi_acumulado("2025-01-02", "2025-12-31")
    qbr.titulos.pu("LTN", 0.1444, "2026-12-14", "2032-01-01")
"""
from __future__ import annotations

__version__ = "0.5.0"

from . import calendario, credito, dados, estat, juros, risco, titulos  # noqa: E402

__all__ = ["calendario", "dados", "juros", "titulos", "credito", "risco", "estat", "__version__"]


def __getattr__(nome: str):
    # qbr.graficos só carrega o matplotlib quando é usado
    if nome == "graficos":
        import importlib

        return importlib.import_module(".graficos", __name__)
    raise AttributeError(f"o módulo 'qbr' não tem '{nome}'")
