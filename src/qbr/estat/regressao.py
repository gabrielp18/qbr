"""Mínimos quadrados com erro-padrão clássico, robusto (White) ou robusto também à autocorrelação (Newey-West)."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.stats import t as dist_t

#: Os erros-padrão de :func:`ols`.
#:
#: - ``"classico"``: supõe resíduos com a mesma variância e sem autocorrelação.
#: - ``"white"``: robusto à variância que muda de uma observação para outra (White, 1980, com o ajuste HC1).
#: - ``"hac"``: robusto também à autocorrelação (Newey e West, 1987, com pesos de Bartlett e o mesmo ajuste).
ERROS = ("classico", "white", "hac")


def defasagens_automaticas(n: int) -> int:
    """O número de defasagens da regra de Newey e West (1994): ``floor(4 (n / 100) ** (2/9))``.

    Dá 4 com 100 observações, 6 com 1.000 e 3 com 36 meses.
    """
    return int(math.floor(4 * (max(int(n), 1) / 100) ** (2 / 9)))


def _longo_prazo(U: np.ndarray, defasagens: int) -> np.ndarray:
    """A variância de longo prazo de ``U`` (n × k, já com média zero) por Newey e West, com pesos de Bartlett."""
    n = U.shape[0]
    S = U.T @ U / n
    for lag in range(1, min(int(defasagens), n - 1) + 1):
        G = U[lag:].T @ U[:-lag] / n
        S += (1 - lag / (defasagens + 1)) * (G + G.T)
    return S


@dataclass
class Regressao:
    """O resultado de :func:`ols`.

    ``tabela`` tem uma linha por variável, com ``coef``, ``erro_padrao``, ``t``, ``p_valor`` e o intervalo
    (``inferior`` e ``superior``) no nível pedido. ``residuos`` fica no índice das observações usadas.
    """

    tabela: pd.DataFrame
    r2: float
    r2_ajustado: float
    n: int
    erro: str
    defasagens: int
    residuos: pd.Series = field(repr=False)
    variaveis: list = field(repr=False, default_factory=list)
    constante: bool = field(repr=False, default=True)
    ajustados: pd.Series | None = field(repr=False, default=None)

    def prever(self, X=None) -> pd.Series:
        """O valor previsto para novas linhas de ``X``, com as mesmas variáveis da regressão, sem a constante.

        Sem ``X``, devolve os valores ajustados da própria amostra.
        """
        if X is None:
            return self.ajustados
        b = self.tabela["coef"]
        nomes = [v for v in self.variaveis if v != "constante"]
        X = _como_tabela(X, None)
        if list(X.columns) != nomes:
            if X.shape[1] != len(nomes):
                raise ValueError(f"a regressão tem {len(nomes)} variáveis: {nomes}")
            X = X.set_axis(nomes, axis=1)
        y = X[nomes].to_numpy(dtype=float) @ b[nomes].to_numpy()
        if self.constante:
            y = y + b["constante"]
        return pd.Series(y, index=X.index, name="previsto")


def _como_tabela(X, indice) -> pd.DataFrame:
    if X is None:
        return pd.DataFrame(index=indice)
    if isinstance(X, dict):
        return pd.DataFrame(X, index=indice)
    if isinstance(X, pd.Series):
        return X.to_frame(X.name if X.name is not None else "x")
    if isinstance(X, pd.DataFrame):
        return X
    a = np.asarray(X, dtype=float)
    if a.ndim == 1:
        a = a[:, None]
    nomes = ["x"] if a.shape[1] == 1 else [f"x{i + 1}" for i in range(a.shape[1])]
    return pd.DataFrame(a, columns=nomes, index=indice)


def ols(y, X=None, *, constante: bool = True, erro: str = "hac", defasagens: int | None = None,
        nivel: float = 0.95) -> Regressao:
    """Regressão de ``y`` em ``X`` por mínimos quadrados.

    ``y`` é uma série e ``X``, uma tabela (ou série, ou array) com as variáveis explicativas, sem a
    constante, que entra sozinha com ``constante=True``. Sem ``X``, a regressão é só na constante e testa se a
    média de ``y`` é zero, que é o teste do alfa de um fundo contra o CDI. ``X`` é alinhado ao índice de ``y``
    e as linhas com valor ausente saem.

    ``erro`` é um de :data:`ERROS`. Com ``"hac"`` (padrão), ``defasagens`` é o número de defasagens dos
    pesos de Bartlett, e sem ele vale :func:`defasagens_automaticas`. Retorno de fundo de crédito, de cota
    suavizada, e a PTAX, que é média de quatro consultas, têm autocorrelação que o erro clássico ignora, e o
    t sai grande demais.

    Os p-valores e o intervalo usam a t de Student com ``n − k`` graus de liberdade.
    """
    if erro not in ERROS:
        raise ValueError(f"erro precisa ser um de {ERROS}")
    if isinstance(y, pd.Series):
        ys = y
    else:
        a = np.asarray(y, dtype=float)
        mesmo = isinstance(X, (pd.Series, pd.DataFrame)) and len(X) == len(a)
        ys = pd.Series(a, index=X.index if mesmo else None)
    Xd = _como_tabela(X, ys.index)
    if Xd.index.has_duplicates:
        raise ValueError("o índice de X tem valores repetidos")
    dados = pd.concat([ys.rename("__y"), Xd.reindex(ys.index)], axis=1).dropna()
    if constante:
        dados.insert(1, "constante", 1.0)
    nomes = [c for c in dados.columns if c != "__y"]
    if not nomes:
        raise ValueError("sem variável explicativa: passe X ou use constante=True")
    Y = dados["__y"].to_numpy(dtype=float)
    M = dados[nomes].to_numpy(dtype=float)
    n, k = M.shape
    if n <= k + 1:
        raise ValueError(f"são {n} observações para {k} coeficientes")
    XtX_inv = np.linalg.pinv(M.T @ M)
    b = XtX_inv @ M.T @ Y
    e = Y - M @ b
    gl = n - k
    if erro == "classico":
        V = XtX_inv * float(e @ e) / gl
        lags = 0
    else:
        lags = 0 if erro == "white" else (defasagens_automaticas(n) if defasagens is None else int(defasagens))
        U = M * e[:, None]
        meio = _longo_prazo(U, lags) * n
        V = XtX_inv @ meio @ XtX_inv * n / gl
    se = np.sqrt(np.clip(np.diag(V), 0, None))
    with np.errstate(divide="ignore", invalid="ignore"):
        tt = b / se
    p = 2 * dist_t.sf(np.abs(tt), gl)
    c = dist_t.ppf(0.5 + nivel / 2, gl)
    tabela = pd.DataFrame({"coef": b, "erro_padrao": se, "t": tt, "p_valor": p, "inferior": b - c * se,
                           "superior": b + c * se}, index=nomes)
    centro = Y - Y.mean() if constante else Y
    sqt = float(centro @ centro)
    r2 = 1 - float(e @ e) / sqt if sqt > 0 else np.nan
    r2a = 1 - (1 - r2) * (n - (1 if constante else 0)) / gl if np.isfinite(r2) else np.nan
    return Regressao(tabela=tabela, r2=float(r2), r2_ajustado=float(r2a), n=n, erro=erro, defasagens=lags,
                     residuos=pd.Series(e, index=dados.index, name="residuo"), variaveis=nomes,
                     constante=constante, ajustados=pd.Series(M @ b, index=dados.index, name="previsto"))


__all__ = ["ols", "Regressao", "defasagens_automaticas", "ERROS"]
