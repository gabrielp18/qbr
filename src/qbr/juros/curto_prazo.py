"""Modelos de juro de curto prazo com volta à média: Vasicek (1977) e Cox, Ingersoll e Ross (1985).

Os dois descrevem o juro por ``dr = kappa (theta - r) dt + choque``. No Vasicek o choque é
``sigma dW`` e no CIR é ``sigma sqrt(r) dW``. O juro aqui é a taxa contínua ao ano na base 252: o CDI
de um dia ``d`` (em fração) entra como ``252 ln(1 + d)``, e a taxa efetiva ao ano volta por
``exp(r) - 1``. Os preços são de um título sem cupom que paga ``face`` no prazo, como a LTN.

As estimativas são de máxima verossimilhança com a densidade de transição exata: normal no Vasicek
(o que equivale à regressão de ``r[t+1]`` em ``r[t]``) e qui-quadrado não central no CIR.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import numpy as np


@dataclass(frozen=True)
class ModeloDeJuro:
    """Parâmetros estimados de um modelo de juro de curto prazo (``"Vasicek"`` ou ``"CIR"``).

    ``kappa`` é a velocidade da volta (por ano), ``theta`` a média de longo prazo (taxa contínua ao
    ano), ``sigma`` a volatilidade e ``dt`` o intervalo entre observações usado na estimativa (1/12
    para dado mensal).
    """

    modelo: str
    kappa: float
    theta: float
    sigma: float
    dt: float
    log_verossimilhanca: float = math.nan

    @property
    def meia_vida(self) -> float:
        """Anos para fechar metade da distância até a média: ``ln 2 / kappa``."""
        return math.log(2) / self.kappa

    @property
    def feller(self) -> float:
        """``2 kappa theta / sigma²`` no CIR: acima de 1, o juro não chega a zero."""
        return 2 * self.kappa * self.theta / self.sigma**2

    def esperanca(self, r0, prazo):
        """Juro esperado daqui a ``prazo`` anos, partindo de ``r0``: ``theta + (r0 - theta) e^(-kappa prazo)``."""
        h = np.asarray(prazo, dtype=float)
        e = self.theta + (r0 - self.theta) * np.exp(-self.kappa * h)
        return float(e) if np.ndim(e) == 0 else e

    def desvio(self, r0, prazo):
        """Desvio-padrão do juro daqui a ``prazo`` anos, partindo de ``r0``."""
        k, th, s = self.kappa, self.theta, self.sigma
        h = np.asarray(prazo, dtype=float)
        e = np.exp(-k * h)
        if self.modelo == "Vasicek":
            v = s**2 * (1 - e**2) / (2 * k)
        else:
            v = r0 * s**2 / k * (e - e**2) + th * s**2 / (2 * k) * (1 - e) ** 2
        d = np.sqrt(v)
        return float(d) if np.ndim(d) == 0 else d

    def pu(self, r0, prazo, face: float = 1000.0):
        """Preço de um título sem cupom que paga ``face`` em ``prazo`` anos, pela fórmula fechada do modelo."""
        k, th, s = self.kappa, self.theta, self.sigma
        tau = np.asarray(prazo, dtype=float)
        if self.modelo == "Vasicek":
            B = (1 - np.exp(-k * tau)) / k
            lnA = (th - s**2 / (2 * k**2)) * (B - tau) - s**2 * B**2 / (4 * k)
            p = face * np.exp(lnA - B * r0)
        else:
            h = math.sqrt(k**2 + 2 * s**2)
            den = 2 * h + (k + h) * np.expm1(h * tau)
            A = (2 * h * np.exp((k + h) * tau / 2) / den) ** (2 * k * th / s**2)
            p = face * A * np.exp(-2 * np.expm1(h * tau) / den * r0)
        return float(p) if np.ndim(p) == 0 else p

    def taxa(self, r0, prazo):
        """Taxa efetiva ao ano (base 252) que o modelo dá a um título sem cupom de ``prazo`` anos."""
        tau = np.asarray(prazo, dtype=float)
        t = (1.0 / self.pu(r0, tau, face=1.0)) ** (1 / tau) - 1
        return float(t) if np.ndim(t) == 0 else t

    def com_theta(self, theta: float) -> ModeloDeJuro:
        """O mesmo modelo com outra média de longo prazo."""
        return replace(self, theta=float(theta))

    def theta_implicito(self, r0, prazos, precos, face: float = 1000.0) -> float:
        """A média de longo prazo que melhor refaz os preços (por erro relativo de preço), mantendo ``kappa`` e ``sigma``.

        É a média que o mercado cobra (neutra ao risco), que se compara com a ``theta`` da história.
        """
        from scipy.optimize import least_squares

        tau, p = np.asarray(prazos, dtype=float), np.asarray(precos, dtype=float)
        r = least_squares(lambda x: self.com_theta(x[0]).pu(r0, tau, face) / p - 1, [self.theta])
        return float(r.x[0])


def vasicek(r, dt: float = 1 / 12) -> ModeloDeJuro:
    """Vasicek por máxima verossimilhança exata numa série de juro contínuo ao ano, observada a cada ``dt`` anos.

    No CDI mensal de 2003 a 2026, dá ``kappa = 0,235``, média de 9,56% ao ano e meia-vida de 2,95 anos.
    """
    x = np.asarray(r, dtype=float)
    x, y = x[:-1], x[1:]
    b, a = np.polyfit(x, y, 1)
    if not 0 < b < 1:
        raise ValueError(f"a série não volta à média (coeficiente {b:.4f}): o Vasicek não se aplica")
    e = y - (a + b * x)
    k = -math.log(b) / dt
    s2 = e.var()
    ll = float(np.sum(-0.5 * np.log(2 * math.pi * s2) - e**2 / (2 * s2)))
    return ModeloDeJuro("Vasicek", kappa=k, theta=a / (1 - b), sigma=math.sqrt(2 * k * s2 / (1 - b**2)), dt=dt,
                        log_verossimilhanca=ll)


def _cir_nll(p, r, dt):
    from scipy import stats

    k, th, sig = np.exp(p)
    c = 2 * k / (sig**2 * (1 - np.exp(-k * dt)))
    nu, lam = 4 * k * th / sig**2, 2 * c * r[:-1] * np.exp(-k * dt)
    return -(stats.ncx2.logpdf(2 * c * r[1:], nu, lam) + np.log(2 * c)).sum()


def cir(r, dt: float = 1 / 12) -> ModeloDeJuro:
    """CIR por máxima verossimilhança exata (qui-quadrado não central), partindo do Vasicek.

    No CDI mensal de 2003 a 2026, dá ``kappa = 0,140``, média de 8,28% ao ano e meia-vida de 4,94 anos.
    """
    from scipy.optimize import minimize

    x = np.asarray(r, dtype=float)
    if (x <= 0).any():
        raise ValueError("o CIR pede juro positivo em toda a série")
    v = vasicek(x, dt)
    ini = np.log([v.kappa, v.theta, v.sigma / math.sqrt(v.theta)])
    res = minimize(_cir_nll, ini, args=(x, dt), method="Nelder-Mead",
                   options=dict(maxiter=4000, xatol=1e-9, fatol=1e-9))
    k, th, sig = np.exp(res.x)
    return ModeloDeJuro("CIR", kappa=float(k), theta=float(th), sigma=float(sig), dt=dt, log_verossimilhanca=float(-res.fun))


def juro_continuo(taxa_diaria):
    """Taxa contínua ao ano, base 252, de uma taxa de um dia útil em fração: ``252 ln(1 + d)``."""
    return 252 * np.log1p(taxa_diaria)


__all__ = ["ModeloDeJuro", "vasicek", "cir", "juro_continuo"]
