"""Desempenho de uma série: drawdown, as maiores quedas e o índice de Sharpe com erro-padrão."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy.stats import norm

from ..estat.regressao import _longo_prazo, defasagens_automaticas
from .var import var_es


def _indice(serie, retornos: bool) -> pd.Series:
    s = serie.iloc[:, 0] if isinstance(serie, pd.DataFrame) and serie.shape[1] == 1 else serie
    if not isinstance(s, pd.Series):
        s = pd.Series(np.asarray(s, dtype=float))
    s = s.astype(float).dropna()
    if retornos:
        s = (1 + s).cumprod()
    if len(s) < 2:
        raise ValueError("são precisas pelo menos duas observações")
    if (s <= 0).any():
        raise ValueError("a série de valores precisa ser positiva (passe retornos=True para uma série de retornos)")
    return s


def drawdown(serie, *, retornos: bool = False) -> pd.DataFrame:
    """A distância de cada ponto até o maior valor anterior, em fração dele.

    ``serie`` é um preço, uma cota ou um índice. Com ``retornos=True``, ela é uma série de retornos e o
    índice parte de 1 antes do primeiro retorno. Devolve ``valor``, ``pico`` (o maior valor até ali) e
    ``drawdown`` (zero no pico e negativo abaixo dele: −0,20 é 20% abaixo do pico).
    """
    v = _indice(serie, retornos)
    pico = v.cummax()
    if retornos:
        pico = pico.clip(lower=1.0)
    return pd.DataFrame({"valor": v, "pico": pico, "drawdown": v / pico - 1})


def maiores_quedas(serie, n: int = 5, *, retornos: bool = False) -> pd.DataFrame:
    """As ``n`` maiores quedas da série, do pico ao fundo, e quanto tempo cada uma levou para se recuperar.

    Uma queda começa no último pico antes de a série cair e termina quando ela volta a ele. As colunas:
    ``inicio`` (o pico), ``fundo``, ``recuperacao`` (vazia se a série ainda não voltou ao pico), ``queda``
    (negativa), ``ate_o_fundo`` e ``ate_recuperar`` (em número de observações: dias úteis numa série
    diária).
    """
    d = drawdown(serie, retornos=retornos)
    dd = d["drawdown"].to_numpy()
    datas = d.index
    abaixo = dd < -1e-12
    quedas = []
    i = 0
    while i < len(dd):
        if not abaixo[i]:
            i += 1
            continue
        j = i
        while j < len(dd) and abaixo[j]:
            j += 1
        inicio = i - 1 if i > 0 else 0
        k = i + int(np.argmin(dd[i:j]))
        rec = j if j < len(dd) else None
        quedas.append({"inicio": datas[inicio], "fundo": datas[k],
                       "recuperacao": datas[rec] if rec is not None else pd.NaT, "queda": float(dd[k]),
                       "ate_o_fundo": k - inicio, "ate_recuperar": (rec - inicio) if rec is not None else np.nan})
        i = j
    if not quedas:
        return pd.DataFrame(columns=["inicio", "fundo", "recuperacao", "queda", "ate_o_fundo", "ate_recuperar"])
    t = pd.DataFrame(quedas).sort_values("queda").head(int(n)).reset_index(drop=True)
    t.index = t.index + 1
    return t


def _excesso(retornos, livre) -> pd.Series:
    r = retornos.iloc[:, 0] if isinstance(retornos, pd.DataFrame) else retornos
    r = r if isinstance(r, pd.Series) else pd.Series(np.asarray(r, dtype=float))
    r = r.astype(float)
    if livre is None:
        x = r
    elif isinstance(livre, pd.Series):
        x = r - livre.reindex(r.index)
    else:
        x = r - float(livre)
    return x.dropna()


def sharpe(retornos, livre=None, *, periodos: int = 252, defasagens: int | None = None,
           nivel: float = 0.95) -> pd.Series:
    """O índice de Sharpe anual, com erro-padrão e o ajuste para retornos com autocorrelação.

    ``retornos`` são de um período (o dia, o mês), e ``periodos`` diz quantos há num ano (252 dias úteis,
    12 meses). ``livre`` é o retorno sem risco do mesmo período, uma série no mesmo índice (o CDI diário de
    :func:`qbr.juros.cdi_diario`) ou um número, e sem ele o Sharpe é sobre o retorno bruto.

    O erro-padrão sai do método delta sobre a média e a variância do excesso, com a variância de longo prazo
    de Newey-West (``defasagens``, automático se não vier). Com ``defasagens=0`` é a fórmula de Mertens
    (2002), que já considera assimetria e curtose. Com retornos normais e independentes, é a de Lo (2002).

    Cota de fundo com ativo pouco negociado anda suavizada: o retorno de um mês repete parte do anterior, a
    volatilidade medida fica baixa e o Sharpe anualizado por ``raiz(periodos)`` fica alto demais. ``sharpe``
    anualiza pela fórmula de Lo (2002), ``periodos / raiz(periodos + 2 Σ (periodos − k) ρ(k))``, com as
    autocorrelações até ``defasagens``, e ``convencional`` mostra a conta por ``raiz(periodos)``.

    Devolve ``sharpe``, ``convencional``, ``erro_padrao``, ``inferior``, ``superior``, ``autocorrelacao``
    (de 1ª ordem), ``retorno_medio`` e ``volatilidade`` do excesso (por período), ``n`` e ``defasagens``.
    """
    x = _excesso(retornos, livre).to_numpy()
    n = len(x)
    if n < 10:
        raise ValueError("são precisas pelo menos 10 observações")
    mu, sd = float(x.mean()), float(x.std(ddof=1))
    if sd <= 0:
        raise ValueError("retorno sem variação")
    lags = defasagens_automaticas(n) if defasagens is None else int(defasagens)
    c = x - mu
    psi = np.column_stack([c, c * c - c.var()])
    psi = psi - psi.mean(axis=0)
    omega = _longo_prazo(psi, lags)
    grad = np.array([1 / sd, -mu / (2 * sd ** 3)])
    ep = math.sqrt(max(float(grad @ omega @ grad), 0.0) / n)
    sr = mu / sd
    rho = [float(c[k:] @ c[:-k]) / float(c @ c) for k in range(1, min(lags, n - 2) + 1)]
    q = int(periodos)
    soma = sum((q - k) * r for k, r in enumerate(rho[: q - 1], start=1))
    eta = q / math.sqrt(q + 2 * soma) if q + 2 * soma > 0 else math.sqrt(q)
    z = norm.ppf(0.5 + nivel / 2)
    anual, ep_anual = sr * eta, ep * eta
    rho1 = float(c[1:] @ c[:-1]) / float(c @ c)
    return pd.Series({"sharpe": anual, "convencional": sr * math.sqrt(q), "erro_padrao": ep_anual,
                      "inferior": anual - z * ep_anual, "superior": anual + z * ep_anual, "autocorrelacao": rho1,
                      "retorno_medio": mu, "volatilidade": sd, "n": n, "defasagens": lags})


def resumo_desempenho(retornos, livre=None, *, periodos: int = 252) -> pd.DataFrame:
    """Uma linha por série de ``retornos`` (uma tabela com uma série por coluna, ou uma série só).

    As colunas: ``retorno_anual`` (composto), ``volatilidade_anual``, ``sharpe``, ``convencional`` e
    ``erro_padrao`` (de :func:`sharpe`), ``autocorrelacao``, ``maior_queda`` (de :func:`drawdown`), ``var_99`` e
    ``es_99`` (de :func:`qbr.risco.var_es`, histórico, para um período) e ``n``.
    """
    tabela = retornos.to_frame() if isinstance(retornos, pd.Series) else retornos
    linhas = {}
    for nome, r in tabela.items():
        r = r.astype(float).dropna()
        s = sharpe(r, livre, periodos=periodos)
        ve = var_es(r, 0.99)
        linhas[nome] = {
            "retorno_anual": float(np.prod(1 + r) ** (periodos / len(r)) - 1),
            "volatilidade_anual": float(r.std(ddof=1) * math.sqrt(periodos)),
            "sharpe": s["sharpe"], "convencional": s["convencional"], "erro_padrao": s["erro_padrao"],
            "autocorrelacao": s["autocorrelacao"],
            "maior_queda": float(drawdown(r, retornos=True)["drawdown"].min()),
            "var_99": ve["var"], "es_99": ve["es"], "n": len(r),
        }
    return pd.DataFrame.from_dict(linhas, orient="index")


__all__ = ["drawdown", "maiores_quedas", "sharpe", "resumo_desempenho"]
