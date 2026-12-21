"""Regressão logística com penalidade L2, a de todo modelo de PD por indicador: ajuste, previsão e recalibração."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


def _sigmoide(eta: np.ndarray) -> np.ndarray:
    return 1 / (1 + np.exp(-np.clip(eta, -30, 30)))


def _como_tabela(X) -> pd.DataFrame:
    if isinstance(X, pd.DataFrame):
        return X.astype(float)
    if isinstance(X, pd.Series):
        return X.astype(float).to_frame()
    a = np.asarray(X, dtype=float)
    return pd.DataFrame(a.reshape(len(a), -1), columns=[f"x{i}" for i in range(a.reshape(len(a), -1).shape[1])])


@dataclass(frozen=True, eq=False)
class Logit:
    """Uma logística ajustada por :func:`ajustar_logit`.

    ``coeficientes`` tem o intercepto e um coeficiente por variável, na escala padronizada (efeito de um
    desvio-padrão da variável sobre a log-chance). ``media`` e ``desvio`` são os do treino, usados para
    padronizar os dados de quem chama :meth:`prever`. ``corte`` limita o valor padronizado, em desvios.
    """

    coeficientes: pd.Series
    media: pd.Series
    desvio: pd.Series
    penalidade: float
    corte: float | None = 6.0

    def _z(self, X) -> np.ndarray:
        X = _como_tabela(X)
        faltam = [c for c in self.media.index if c not in X.columns]
        if faltam:
            raise ValueError("faltam as colunas " + ", ".join(map(str, faltam)))
        z = ((X[self.media.index] - self.media) / self.desvio).to_numpy(float)
        return z if self.corte is None else np.clip(z, -self.corte, self.corte)

    def prever(self, X) -> pd.Series:
        """A probabilidade do evento em cada linha de ``X``, com as colunas do treino. Linha com valor
        ausente dá ``NaN``."""
        b = self.coeficientes.to_numpy(float)
        p = _sigmoide(b[0] + self._z(X) @ b[1:])
        indice = X.index if isinstance(X, (pd.DataFrame, pd.Series)) else None
        return pd.Series(p, index=indice, name="pd")

    def recalibrar(self, X, evento=None, *, taxa: float | None = None) -> Logit:
        """A mesma logística com o intercepto deslocado para que a PD média em ``X`` seja a taxa de evento.

        A inclinação fica como está, e a ordem entre as linhas não muda: só o nível. A taxa vem de
        ``evento`` (0 ou 1 em cada linha de ``X``, que dá a taxa realizada) ou de ``taxa``. É o ajuste que
        se faz quando a taxa de evento do ano em que o modelo é usado difere da do treino.
        """
        if (evento is None) == (taxa is None):
            raise ValueError("passe evento ou taxa, um dos dois")
        b = self.coeficientes.to_numpy(float)
        z = self._z(X)
        ok = np.isfinite(z).all(axis=1)
        eta = b[0] + z[ok] @ b[1:]
        alvo = float(np.mean(np.asarray(evento, dtype=float)[ok])) if evento is not None else float(taxa)
        a = 0.0
        for _ in range(100):  # Newton no deslocamento: soma das PDs = soma dos eventos
            p = _sigmoide(eta + a)
            passo = (alvo - p.mean()) / max((p * (1 - p)).mean(), 1e-12)
            a += passo
            if abs(passo) < 1e-12:
                break
        novo = self.coeficientes.copy()
        novo.iloc[0] += a
        return Logit(novo, self.media, self.desvio, self.penalidade, self.corte)


def ajustar_logit(X, evento, *, penalidade: float = 1.0, pesos=None, corte: float | None = 6.0,
                  iteracoes: int = 100) -> Logit:
    """Ajusta ``P(evento) = 1 / (1 + e^-(b0 + b·z))``, com as variáveis ``z`` padronizadas e penalidade L2.

    - ``X``: as variáveis explicativas (``DataFrame``, uma coluna por variável) e ``evento``, 0 ou 1.
      Linhas com valor ausente ficam de fora do ajuste.
    - ``penalidade`` (λ): soma ``λ/2 Σ b²`` à log-verossimilhança negativa, sem penalizar o intercepto. Com
      as variáveis padronizadas, a penalidade trata todas igual e puxa para zero as que pouco ajudam. Como
      a log-verossimilhança é a soma sobre as linhas, o mesmo λ pesa menos numa amostra maior.
    - ``pesos``: peso de cada linha. ``corte``: o valor padronizado fica entre ``-corte`` e ``corte``
      desvios, o que segura indicadores de cauda longa (``None`` não corta).

    O ajuste é por Newton com passo amortecido (o passo cai pela metade até a verossimilhança penalizada
    subir), que não diverge com evento raro. Devolve um :class:`Logit`.
    """
    X = _como_tabela(X)
    y = np.asarray(evento, dtype=float)
    w = np.ones(len(y)) if pesos is None else np.asarray(pesos, dtype=float)
    ok = X.notna().all(axis=1).to_numpy() & np.isfinite(y) & np.isfinite(w)
    X, y, w = X[ok], y[ok], w[ok]
    if not len(y):
        raise ValueError("nenhuma linha com todas as variáveis preenchidas")
    if not np.isin(y, (0, 1)).all():
        raise ValueError("evento precisa ser 0 ou 1")
    if y.min() == y.max():
        raise ValueError("é preciso ter linhas com e sem evento")
    media, desvio = X.mean(), X.std().replace(0, 1).fillna(1)
    z = ((X - media) / desvio).to_numpy(float)
    if corte is not None:
        z = np.clip(z, -corte, corte)
    n, k = z.shape
    Z = np.column_stack([np.ones(n), z])
    R = penalidade * np.eye(k + 1)
    R[0, 0] = 0.0
    taxa = np.average(y, weights=w)
    b = np.zeros(k + 1)
    b[0] = np.log(taxa / (1 - taxa))

    def objetivo(bb):
        eta = Z @ bb
        return float((w * (y * eta - np.logaddexp(0, eta))).sum() - 0.5 * bb @ R @ bb)

    f = objetivo(b)
    for _ in range(iteracoes):
        mu = _sigmoide(Z @ b)
        W = w * np.clip(mu * (1 - mu), 1e-9, None)
        passo = np.linalg.solve((Z * W[:, None]).T @ Z + R, Z.T @ (w * (y - mu)) - R @ b)
        t = 1.0
        while t > 1e-6:
            fn = objetivo(b + t * passo)
            if fn >= f - 1e-12:
                break
            t /= 2
        b, anterior, f = b + t * passo, f, fn
        if abs(f - anterior) < 1e-10 * max(1.0, abs(f)):
            break
    nomes = ["intercepto"] + [str(c) for c in X.columns]
    return Logit(pd.Series(b, index=nomes, name="coeficiente"), media, desvio, float(penalidade), corte)


__all__ = ["Logit", "ajustar_logit"]
