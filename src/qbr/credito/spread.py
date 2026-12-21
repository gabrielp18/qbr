"""Spread sobre a curva: o z-spread de um título contra uma curva de juros."""
from __future__ import annotations

import numpy as np
from scipy.optimize import brentq


def _taxa_da_curva(curva, prazos: np.ndarray) -> np.ndarray:
    if hasattr(curva, "taxa"):
        return np.asarray(curva.taxa(prazos), dtype=float)
    if callable(curva):
        return np.asarray(curva(prazos), dtype=float)
    return np.full_like(prazos, float(curva))


def zspread(prazos, fluxos, preco, curva) -> float:
    """O spread ``s``, constante em todos os prazos, que somado à curva leva o valor presente dos fluxos ao preço.

    Na convenção dos títulos brasileiros, o spread compõe com a taxa da curva::

        preço = Σ F(t) / ((1 + z(t)) (1 + s)) ** t

    - ``prazos``: o prazo de cada pagamento em anos de 252 dias úteis, e ``fluxos``, o valor de cada um, na
      mesma base do ``preco`` (como em :func:`qbr.titulos.fluxos`, que dá o fluxo por 1 de face).
    - ``curva``: uma :class:`qbr.juros.Svensson`, qualquer objeto com o método ``taxa(prazo)``, uma função
      do prazo ou um número (curva plana), sempre com taxa zero anual composta, em fração.

    Com a curva plana em ``r`` e o título a ``y``, o z-spread é ``(1 + y) / (1 + r) - 1``. Devolve o spread
    em fração ao ano, positivo quando o título paga mais que a curva.
    """
    t = np.asarray(prazos, dtype=float)
    f = np.asarray(fluxos, dtype=float)
    ok = t > 0
    t, f = t[ok], f[ok]
    if not len(t):
        raise ValueError("nenhum fluxo com prazo positivo")
    desconto = (1 + _taxa_da_curva(curva, t)) ** (-t)
    alvo = float(preco)

    def erro(s):
        return float((f * desconto * (1 + s) ** (-t)).sum()) - alvo

    return float(brentq(erro, -0.5, 5.0, xtol=1e-14))


__all__ = ["zspread"]
