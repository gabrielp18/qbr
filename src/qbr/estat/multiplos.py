"""Testes múltiplos: quando se testam centenas de fundos ou de sinais, alguns passam por sorte."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .regressao import ols

#: Os ajustes de :func:`ajustar_pvalores`.
#:
#: - ``"bonferroni"`` e ``"holm"``: controlam a chance de haver um falso positivo que seja (Holm, 1979).
#: - ``"bh"``: controla a fração esperada de falsos entre os aprovados, a FDR (Benjamini e Hochberg, 1995).
#: - ``"by"``: a FDR sob qualquer dependência entre os testes (Benjamini e Yekutieli, 2001).
AJUSTES = ("bonferroni", "holm", "bh", "by")


def _p(p) -> tuple[np.ndarray, pd.Index | None]:
    indice = p.index if isinstance(p, pd.Series) else None
    a = np.asarray(p, dtype=float)
    ok = np.isfinite(a)
    if ((a[ok] < 0) | (a[ok] > 1)).any():
        raise ValueError("p-valor fora de [0, 1]")
    return a, indice


def _volta(valores: np.ndarray, indice, nome: str):
    return pd.Series(valores, index=indice, name=nome) if indice is not None else valores


def ajustar_pvalores(p, metodo: str = "bh"):
    """Os p-valores ajustados para muitos testes de uma vez.

    Um teste aprovado no nível ``q`` depois do ajuste tem o p-valor ajustado até ``q``. ``metodo`` é um de
    :data:`AJUSTES`. Valores ausentes ficam ausentes e não contam no número de testes. Devolve uma ``Series``
    no mesmo índice quando recebe uma, e um array nos outros casos.

    Exemplo: ``ajustar_pvalores([0.01, 0.02, 0.03, 0.5])`` dá 0,04, 0,04, 0,04 e 0,5 pelo de Benjamini e
    Hochberg.
    """
    if metodo not in AJUSTES:
        raise ValueError(f"metodo precisa ser um de {AJUSTES}")
    a, indice = _p(p)
    ok = np.isfinite(a)
    x = a[ok]
    m = len(x)
    out = np.full(a.shape, np.nan)
    if m:
        o = np.argsort(x, kind="mergesort")
        s = x[o]
        r = np.arange(1, m + 1)
        if metodo == "bonferroni":
            adj = np.minimum(s * m, 1)
        elif metodo == "holm":
            adj = np.minimum(np.maximum.accumulate(s * (m - r + 1)), 1)
        else:
            c = np.sum(1 / r) if metodo == "by" else 1.0
            adj = np.minimum(np.minimum.accumulate((s * m * c / r)[::-1])[::-1], 1)
        v = np.empty(m)
        v[o] = adj
        out[ok] = v
    return _volta(out, indice, "p_ajustado")


def pi0(p, *, lambdas=None, reamostras: int = 1000, semente: int | None = 1) -> float:
    """A fração dos testes em que a hipótese nula é verdadeira, pelo método de Storey (2002).

    Acima de um corte ``λ``, quase só há p-valores de nulas, que se espalham por igual entre 0 e 1. A conta
    é ``#{p > λ} / (m (1 − λ))``, e o ``λ`` é o da grade (0,30 a 0,70 por padrão) com o menor erro
    quadrático médio no bootstrap. Num estudo de fundos, ``1 − pi0`` estima a fração de fundos com alfa
    diferente de zero.
    """
    a, _ = _p(p)
    x = a[np.isfinite(a)]
    if len(x) < 10:
        raise ValueError("são precisos pelo menos 10 p-valores")
    grade = np.round(np.arange(0.30, 0.701, 0.05), 2) if lambdas is None else np.asarray(lambdas, dtype=float)
    pis = np.array([(x > g).mean() / (1 - g) for g in grade])
    ref = pis.min()
    rng = np.random.default_rng(semente)
    amostras = x[rng.integers(0, len(x), (int(reamostras), len(x)))]
    eqm = np.array([(((amostras > g).mean(axis=1) / (1 - g) - ref) ** 2).mean() for g in grade])
    return float(min(pis[int(np.argmin(eqm))], 1.0))


_estimar_pi0 = pi0  # qvalores tem um argumento com o mesmo nome


def qvalores(p, *, pi0: float | None = None):
    """Os q-valores de Storey (2003): a menor FDR com que cada teste seria aprovado.

    É o ajuste de Benjamini e Hochberg multiplicado pela fração de nulas, que sem ``pi0`` sai de
    :func:`pi0`. Com ``pi0=1`` é igual a ``ajustar_pvalores(p, "bh")``.
    """
    p0 = _estimar_pi0(p) if pi0 is None else float(pi0)
    if not 0 < p0 <= 1:
        raise ValueError("pi0 precisa ficar em (0, 1]")
    bh = ajustar_pvalores(p, "bh")
    a, indice = _p(p)
    return _volta(np.minimum(np.asarray(bh, dtype=float) * p0, 1), indice, "q_valor")


def alfas(retornos: pd.DataFrame, fatores=None, *, minimo: int = 24, erro: str = "hac",
          defasagens: int | None = None) -> pd.DataFrame:
    """O alfa de cada coluna de ``retornos`` (um fundo por coluna), com t, p-valor e q-valor.

    ``retornos`` precisa estar em excesso ao CDI (ou ao que for a referência). Sem ``fatores``, o alfa é o
    retorno médio em excesso. Com ``fatores`` (uma tabela no mesmo índice), é a constante da regressão nos
    fatores. Cada fundo usa só os períodos em que tem dado, e sai se tiver menos de ``minimo``.

    O erro-padrão é o de :func:`qbr.estat.ols`, com HAC por padrão. Os q-valores usam a fração de nulas de
    :func:`pi0`, guardada em ``attrs["pi0"]``. Devolve ``n``, ``alfa``, ``erro_padrao``, ``t``,
    ``p_valor`` e ``q_valor``, um fundo por linha, na ordem do t.
    """
    linhas = {}
    for nome, y in retornos.items():
        y = y.dropna()
        if len(y) < minimo:
            continue
        X = None if fatores is None else fatores.reindex(y.index)
        r = ols(y, X, erro=erro, defasagens=defasagens)
        c = r.tabela.loc["constante"]
        linhas[nome] = {"n": r.n, "alfa": c["coef"], "erro_padrao": c["erro_padrao"], "t": c["t"],
                        "p_valor": c["p_valor"]}
    if not linhas:
        raise ValueError(f"nenhuma coluna com pelo menos {minimo} períodos")
    t = pd.DataFrame.from_dict(linhas, orient="index")
    p0 = pi0(t["p_valor"]) if len(t) >= 10 else 1.0
    t["q_valor"] = qvalores(t["p_valor"], pi0=p0)
    t = t.sort_values("t", ascending=False)
    t.attrs["pi0"] = p0
    return t


__all__ = ["ajustar_pvalores", "pi0", "qvalores", "alfas", "AJUSTES"]
