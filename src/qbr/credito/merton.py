"""Modelo de Merton: o valor e a volatilidade dos ativos que o preço da ação implica, a distância até o
default e a probabilidade de default."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import fsolve
from scipy.special import ndtr


def _vetores(*valores):
    arrays = np.broadcast_arrays(*(np.asarray(v, dtype=float) for v in valores))
    return [a.ravel() for a in arrays], arrays[0].shape


def _indice(*valores):
    for v in valores:
        if isinstance(v, pd.Series):
            return v.index
    return None


def merton(valor_acoes, vol_acoes, divida, taxa, prazo=1.0) -> pd.DataFrame:
    """Merton (1974) como a KMV usa: o valor ``V`` e a volatilidade ``σV`` dos ativos que reproduzem o valor
    e a volatilidade das ações, e daí a distância até o default e a PD.

    A ação é uma opção de compra sobre os ativos com preço de exercício igual à dívida. O par ``(V, σV)`` sai
    das duas equações de Ronn e Verma (1986)::

        E = V N(d1) - D e^(-rT) N(d2)
        σE E = N(d1) σV V

    - ``valor_acoes`` (E) e ``divida`` (D, o ponto de default, que a KMV põe na dívida de curto prazo mais
      metade da de longo) em reais.
    - ``vol_acoes`` (σE): a volatilidade anual das ações, em fração.
    - ``taxa``: a taxa livre de risco contínua ao ano. Para o CDI efetivo, use ``np.log(1 + cdi)``.
    - ``prazo``: o horizonte em anos.

    Aceita números ou vetores do mesmo tamanho. Devolve ``valor_ativos``, ``vol_ativos``, ``distancia``
    (``d2``, a distância até o default em desvios-padrão, na medida neutra ao risco), ``pd`` (``N(-d2)``) e
    ``convergiu``. Exemplo de Hull: ``merton(3, 0.8, 10, 0.05)`` dá V = 12,40, σV = 21,2% e PD = 12,7%.
    """
    (E, sE, D, r, T), forma = _vetores(valor_acoes, vol_acoes, divida, taxa, prazo)
    V, sV, ok = np.full(E.size, np.nan), np.full(E.size, np.nan), np.zeros(E.size, dtype=bool)
    for k in range(E.size):
        e, se, d, rr, t = E[k], sE[k], D[k], r[k], T[k]
        if not (e > 0 and se > 0 and d > 0 and t > 0 and np.isfinite(rr)):
            continue
        desc = d * np.exp(-rr * t)

        def equacoes(x):
            v, sv = np.exp(x)
            d1 = (np.log(v / d) + (rr + sv * sv / 2) * t) / (sv * np.sqrt(t))
            d2 = d1 - sv * np.sqrt(t)
            return [(v * ndtr(d1) - desc * ndtr(d2) - e) / e, (ndtr(d1) * sv * v - se * e) / (se * e)]

        v0 = e + desc
        x, _, flag, _ = fsolve(equacoes, [np.log(v0), np.log(se * e / v0)], full_output=True, xtol=1e-12)
        if flag == 1 and np.max(np.abs(equacoes(x))) < 1e-8:
            V[k], sV[k], ok[k] = np.exp(x[0]), np.exp(x[1]), True
    with np.errstate(invalid="ignore", divide="ignore"):
        d2 = (np.log(V / D) + (r - sV ** 2 / 2) * T) / (sV * np.sqrt(T))
    out = pd.DataFrame({"valor_ativos": V, "vol_ativos": sV, "distancia": d2, "pd": ndtr(-d2), "convergiu": ok},
                       index=_indice(valor_acoes, vol_acoes, divida))
    return out


def merton_ingenuo(valor_acoes, vol_acoes, divida, retorno, prazo=1.0) -> pd.DataFrame:
    """A versão sem equação a resolver de Bharath e Shumway (2008), que ordena o risco quase igual ao Merton.

    O valor dos ativos é a ação mais a dívida, e a volatilidade da dívida é ``0,05 + 0,25 σE``::

        σV = E/(E+D) σE + D/(E+D) (0,05 + 0,25 σE)
        DD = (ln((E+D)/D) + (μ - σV²/2) T) / (σV √T),   PD = N(-DD)

    ``retorno`` (μ) é o retorno anual esperado dos ativos, que os autores tiram do retorno da ação no ano
    anterior. Os outros argumentos são os de :func:`merton`. Devolve ``vol_ativos``, ``distancia`` e ``pd``.
    """
    (E, sE, D, mu, T), _ = _vetores(valor_acoes, vol_acoes, divida, retorno, prazo)
    with np.errstate(invalid="ignore", divide="ignore"):
        sD = 0.05 + 0.25 * sE
        sV = E / (E + D) * sE + D / (E + D) * sD
        dd = (np.log((E + D) / D) + (mu - sV ** 2 / 2) * T) / (sV * np.sqrt(T))
    return pd.DataFrame({"vol_ativos": sV, "distancia": dd, "pd": ndtr(-dd)},
                        index=_indice(valor_acoes, vol_acoes, divida))


__all__ = ["merton", "merton_ingenuo"]
