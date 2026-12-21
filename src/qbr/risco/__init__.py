"""Risco de mercado: VaR e ES, o backtest deles e o desempenho de uma série.

- :mod:`qbr.risco.var`: VaR e ES histórico, ponderado pela idade, pelo EWMA e pela simulação histórica
  filtrada, para hoje (:func:`var_es`) ou dia a dia (:func:`previsao_var`), com a calibração conformal.
- :mod:`qbr.risco.backtest`: os testes de Kupiec e de Christoffersen, o semáforo de Basileia e um resumo
  que compara previsões.
- :mod:`qbr.risco.desempenho`: drawdown, as maiores quedas, o Sharpe com erro-padrão e o ajuste de Lo para
  cotas suavizadas, e um resumo por série.

Retornos em fração, de um período (o dia, o mês). VaR e ES saem positivos, como perda.
"""
from __future__ import annotations

from .backtest import ZONAS, backtest, christoffersen, kupiec, semaforo
from .desempenho import drawdown, maiores_quedas, resumo_desempenho, sharpe
from .var import LAM_PADRAO, METODOS, previsao_var, var_es

__all__ = [
    "var_es", "previsao_var", "METODOS", "LAM_PADRAO",
    "kupiec", "christoffersen", "semaforo", "backtest", "ZONAS",
    "drawdown", "maiores_quedas", "sharpe", "resumo_desempenho",
]
