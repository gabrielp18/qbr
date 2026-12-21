"""Bootstrap em blocos: intervalo de confiança para uma estatística de série com autocorrelação."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd

#: Os sorteios de :func:`bootstrap_blocos`.
#:
#: - ``"circular"``: blocos de tamanho fixo, que começam em qualquer ponto e dão a volta no fim da série
#:   (Politis e Romano, 1992).
#: - ``"estacionario"``: blocos de tamanho sorteado, com média ``bloco`` (Politis e Romano, 1994).
TIPOS = ("circular", "estacionario")


def indices_blocos(n: int, bloco: int, *, tipo: str = "circular", semente=None) -> np.ndarray:
    """Os ``n`` índices de uma reamostragem em blocos de uma série de ``n`` observações.

    Cada bloco é um trecho de observações seguidas, e o fim da série emenda no começo. ``semente`` aceita
    um número ou um ``numpy.random.Generator``.
    """
    if tipo not in TIPOS:
        raise ValueError(f"tipo precisa ser um de {TIPOS}")
    rng = semente if isinstance(semente, np.random.Generator) else np.random.default_rng(semente)
    bloco = max(int(bloco), 1)
    if tipo == "circular":
        k = -(-n // bloco)
        inicios = rng.integers(0, n, k)
        return ((inicios[:, None] + np.arange(bloco)[None, :]) % n).ravel()[:n]
    idx = np.empty(n, dtype=int)
    i = 0
    while i < n:
        tamanho = int(rng.geometric(1 / bloco))
        ini = int(rng.integers(0, n))
        m = min(tamanho, n - i)
        idx[i:i + m] = (ini + np.arange(m)) % n
        i += m
    return idx


def bootstrap_blocos(dados, estatistica=None, *, bloco: int | None = None, tipo: str = "circular",
                     reamostras: int = 2000, nivel: float = 0.95, semente=None) -> dict:
    """Intervalo de confiança de uma estatística por bootstrap em blocos.

    O bootstrap comum sorteia observações soltas e trata cada dia como independente do anterior. Numa série
    com autocorrelação (cota de fundo de crédito, PTAX, inadimplência mês a mês), isso estreita o intervalo.
    Sortear blocos de observações seguidas mantém a autocorrelação dentro de cada bloco.

    ``dados`` é uma série ou uma tabela. Numa tabela, as linhas são sorteadas juntas, e ``estatistica``
    recebe a tabela reamostrada (para um coeficiente de regressão, por exemplo). ``estatistica`` é uma
    função que devolve um número, e sem ela vale a média. ``bloco`` é o tamanho do bloco, e sem ele vale
    ``ceil(n ** (1/3))``. ``bloco=1`` é o bootstrap comum.

    Devolve ``estimativa`` (na amostra inteira), ``erro_padrao``, ``inferior`` e ``superior`` (percentis
    das reamostras), ``bloco`` e ``reamostras``.
    """
    d = dados if isinstance(dados, (pd.Series, pd.DataFrame)) else pd.Series(np.asarray(dados, dtype=float))
    d = d.dropna()
    n = len(d)
    if n < 10:
        raise ValueError("são precisas pelo menos 10 observações")
    f = estatistica or (lambda x: float(np.mean(x)))
    bloco = int(math.ceil(n ** (1 / 3))) if bloco is None else int(bloco)
    rng = np.random.default_rng(semente)
    base = d.reset_index(drop=True)
    valores = np.empty(int(reamostras))
    for b in range(int(reamostras)):
        valores[b] = f(base.iloc[indices_blocos(n, bloco, tipo=tipo, semente=rng)].reset_index(drop=True))
    a = (1 - nivel) / 2
    return {"estimativa": float(f(base)), "erro_padrao": float(np.std(valores, ddof=1)),
            "inferior": float(np.quantile(valores, a)), "superior": float(np.quantile(valores, 1 - a)),
            "bloco": bloco, "reamostras": int(reamostras)}


__all__ = ["bootstrap_blocos", "indices_blocos", "TIPOS"]
