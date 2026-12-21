"""VaR e ES de uma série de retornos: o número de hoje e a previsão dia a dia para o backtest."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy.stats import norm

#: Os métodos de :func:`var_es` e :func:`previsao_var`.
#:
#: - ``"historico"``: o quantil dos retornos da janela, todos com o mesmo peso. O VaR é o ``k``-ésimo pior
#:   retorno, com ``k = ceil((1 − nivel) n)``, e o ES é a média dos ``k`` piores.
#: - ``"ponderado"``: o quantil com peso que cai com a idade do retorno, ``lam ** idade``
#:   (Boudoukh, Richardson e Whitelaw, 1998). Com ``lam=0,99`` a meia-vida é de 69 dias.
#: - ``"ewma"``: a volatilidade do RiskMetrics, ``σ²(t) = lam σ²(t−1) + (1 − lam) r²(t−1)``, com a normal.
#: - ``"fhs"``: a simulação histórica filtrada (Barone-Adesi, Giannopoulos e Vosper, 1999), que tira o
#:   quantil dos retornos divididos pela volatilidade do EWMA de cada dia e multiplica pela de hoje.
METODOS = ("historico", "ponderado", "ewma", "fhs")

#: O ``lam`` de cada método quando ele não vem na chamada.
LAM_PADRAO = {"ponderado": 0.99, "ewma": 0.94, "fhs": 0.94}


def _alfa(nivel) -> float:
    nivel = float(nivel)
    if not 0.5 < nivel < 1:
        raise ValueError("nivel é a confiança do VaR, entre 0,5 e 1 (0,99 para o VaR de 99%)")
    return 1.0 - nivel


def _serie(retornos) -> pd.Series:
    if isinstance(retornos, pd.DataFrame):
        if retornos.shape[1] != 1:
            raise ValueError("passe uma série de retornos, com uma coluna só")
        retornos = retornos.iloc[:, 0]
    s = retornos if isinstance(retornos, pd.Series) else pd.Series(np.asarray(retornos, dtype=float))
    s = s.astype(float).dropna()
    if len(s) < 20:
        raise ValueError("são precisos pelo menos 20 retornos")
    return s


def _metodo(metodo: str, lam) -> float | None:
    if metodo not in METODOS:
        raise ValueError(f"metodo precisa ser um de {METODOS}")
    if metodo == "historico":
        return None
    lam = LAM_PADRAO[metodo] if lam is None else float(lam)
    if not 0 < lam < 1:
        raise ValueError("lam precisa ficar entre 0 e 1")
    return lam


# ----------------------------------------------------------------------------- quantis


def _historico(x: np.ndarray, a: float) -> tuple[float, float]:
    """VaR pelo ``k``-ésimo pior retorno, com ``k = ceil(a n)``, e ES pela média dos ``k`` piores.

    Com 250 dias e 99%, ``k`` é 3: o VaR é o terceiro pior dia e o ES, a média dos três piores. O VaR é o
    mesmo do ponderado com pesos iguais. O ES conta o ``k``-ésimo dia inteiro, e por isso nunca fica abaixo
    do VaR."""
    k = min(max(int(math.ceil(a * len(x) - 1e-9)), 1), len(x))
    pior = np.partition(x, k - 1)[:k]
    return -float(pior.max()), -float(pior.mean())


def _ponderado(x: np.ndarray, w: np.ndarray, a: float) -> tuple[float, float]:
    """O quantil em que o peso acumulado dos menores retornos chega a ``a``, e a média ponderada até ele."""
    o = np.argsort(x, kind="mergesort")
    x, w = x[o], w[o] / w.sum()
    c = np.cumsum(w)
    j = int(np.searchsorted(c, a - 1e-12, side="left"))
    j = min(j, len(x) - 1)
    antes = c[j - 1] if j > 0 else 0.0
    cauda = float((w[:j] * x[:j]).sum() + (a - antes) * x[j])
    return -float(x[j]), -cauda / a


def _normal(sigma: float, a: float) -> tuple[float, float]:
    z = norm.ppf(a)
    return -sigma * z, sigma * norm.pdf(z) / a


def _variancias_ewma(r: np.ndarray, lam: float, inicio: float) -> np.ndarray:
    """``v[t]`` é a variância prevista para ``r[t]`` com o que se sabia até ``t − 1``. ``v`` tem ``len(r) + 1``
    elementos, e o último é a previsão para o período seguinte ao último retorno."""
    v = np.empty(len(r) + 1)
    v[0] = inicio
    for t in range(len(r)):
        v[t + 1] = lam * v[t] + (1 - lam) * r[t] * r[t]
    return v


def _var_es_janela(x, a, metodo, lam, sigmas=None, sigma_hoje=None) -> tuple[float, float]:
    if metodo == "historico":
        return _historico(x, a)
    if metodo == "ponderado":
        w = lam ** np.arange(len(x) - 1, -1, -1, dtype=float)
        return _ponderado(x, w, a)
    if metodo == "ewma":
        return _normal(sigma_hoje, a)
    z = x / sigmas
    var, es = _historico(z, a)
    return sigma_hoje * var, sigma_hoje * es


def var_es(retornos, nivel: float = 0.99, *, metodo: str = "historico", lam: float | None = None) -> pd.Series:
    """O VaR e o ES do próximo período, com todos os ``retornos`` dados.

    ``retornos`` é uma série de retornos de um período (o dia, o mês), em fração. ``nivel`` é a confiança:
    0,99 dá o VaR de 99%, a perda que só deve ser passada em 1% dos períodos. O ES é a perda média nesses 1%.
    Os dois saem positivos, em fração do valor da posição. ``metodo`` é um de :data:`METODOS`.

    Para o VaR de cada dia de um histórico, com a janela andando, use :func:`previsao_var`.

    Exemplo: com retornos de −3%, −2%, −1% e 97 retornos de 0%, o VaR histórico de 97% é 1% e o ES, 2%.
    """
    s = _serie(retornos)
    a = _alfa(nivel)
    lam = _metodo(metodo, lam)
    x = s.to_numpy()
    sigmas = sigma_hoje = None
    if metodo in ("ewma", "fhs"):
        v = _variancias_ewma(x, lam, float(np.var(x[: min(250, len(x))])))
        sigmas, sigma_hoje = np.sqrt(v[:-1]), math.sqrt(v[-1])
    var, es = _var_es_janela(x, a, metodo, lam, sigmas, sigma_hoje)
    return pd.Series({"var": var, "es": es}, name=f"{metodo}, {nivel:.1%}".replace(".", ","))


def previsao_var(
    retornos,
    nivel: float = 0.99,
    *,
    metodo: str = "historico",
    janela: int = 250,
    lam: float | None = None,
    conformal: bool = False,
    passo: float = 0.005,
) -> pd.DataFrame:
    """O VaR e o ES de cada dia, previstos só com os retornos dos ``janela`` dias anteriores.

    É a conta do backtest: no dia ``t``, a previsão usa os retornos de ``t − janela`` a ``t − 1`` e é comparada
    com o retorno de ``t``. Os primeiros ``janela`` dias servem só de histórico e não têm previsão. No EWMA e
    na simulação filtrada, a volatilidade de cada dia também só usa o passado.

    Com ``conformal=True``, o nível do quantil se ajusta a cada dia pela inferência conformal adaptativa (Gibbs
    e Candès, 2021): a cauda usada sobe ``passo × (1 − nivel)`` depois de cada dia sem violação e cai
    ``passo × nivel`` depois de cada violação. Um modelo que erra a cauda por um tempo é corrigido pelas
    próprias violações, e a taxa de violação de longo prazo fica perto da pedida.

    Devolve uma linha por dia com ``retorno``, ``var``, ``es`` (positivos), ``violacao`` (o retorno ficou
    abaixo de −VaR) e ``nivel_usado`` (o nível do quantil daquele dia, igual a ``nivel`` sem o conformal).
    ``attrs`` guarda ``nivel``, ``metodo``, ``janela`` e ``conformal``, que :func:`qbr.risco.backtest` lê.
    """
    s = _serie(retornos)
    a = _alfa(nivel)
    lam = _metodo(metodo, lam)
    janela = int(janela)
    if janela < 20:
        raise ValueError("a janela precisa ter pelo menos 20 retornos")
    if len(s) <= janela:
        raise ValueError(f"são precisos mais de {janela} retornos para uma janela de {janela}")
    x = s.to_numpy()
    sig = None
    if metodo in ("ewma", "fhs"):
        sig = np.sqrt(_variancias_ewma(x, lam, float(np.var(x[:janela]))))
    n = len(x) - janela
    var, es, usado = np.empty(n), np.empty(n), np.empty(n)
    at = a
    for i, t in enumerate(range(janela, len(x))):
        nivel_t = min(max(at, 1e-4), 0.5) if conformal else a
        jan = x[t - janela:t]
        var[i], es[i] = _var_es_janela(jan, nivel_t, metodo, lam,
                                       None if sig is None else sig[t - janela:t],
                                       None if sig is None else float(sig[t]))
        usado[i] = 1 - nivel_t
        if conformal:
            at += passo * (a - (1.0 if x[t] < -var[i] else 0.0))
    out = pd.DataFrame({"retorno": x[janela:], "var": var, "es": es}, index=s.index[janela:])
    out["violacao"] = out["retorno"] < -out["var"]
    out["nivel_usado"] = usado
    out.attrs.update(nivel=float(nivel), metodo=metodo, janela=janela, conformal=bool(conformal))
    return out


__all__ = ["var_es", "previsao_var", "METODOS", "LAM_PADRAO"]
