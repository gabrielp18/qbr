"""Backtest do VaR: quantas violações, se vêm em grupo e o semáforo de Basileia."""
from __future__ import annotations

import math

import numpy as np
import pandas as pd
from scipy.stats import chi2

from .var import _alfa

#: As zonas do semáforo de Basileia (1996) para o VaR de 99% em 250 dias: verde até 4 violações, amarelo
#: de 5 a 9 e vermelho a partir de 10.
ZONAS = {"verde": (0, 4), "amarelo": (5, 9), "vermelho": (10, None)}


def _violacoes(violacoes) -> np.ndarray:
    h = np.asarray(violacoes)
    if h.dtype != bool:
        h = h.astype(float)
        h = h[np.isfinite(h)]
        if not np.isin(h, (0, 1)).all():
            raise ValueError("violacoes precisa ser 0 ou 1 (ou True e False)")
    if len(h) < 2:
        raise ValueError("são precisos pelo menos dois dias")
    return h.astype(bool)


def _log(p: float, k: int) -> float:
    return k * math.log(p) if k > 0 else 0.0


def kupiec(violacoes, nivel: float = 0.99) -> dict:
    """O teste de cobertura de Kupiec (1995): o número de violações é o que o nível do VaR promete?

    ``violacoes`` é a sequência de dias com e sem violação (a coluna ``violacao`` de
    :func:`qbr.risco.previsao_var`). A estatística é a razão de verossimilhança entre a taxa observada e
    ``1 − nivel``, com distribuição qui-quadrado de 1 grau de liberdade.

    Devolve ``dias``, ``violacoes``, ``esperadas``, ``taxa``, ``estatistica`` e ``p_valor``. Um p-valor
    baixo rejeita o VaR, por violações demais ou de menos.
    """
    h = _violacoes(violacoes)
    a = _alfa(nivel)
    n, x = len(h), int(h.sum())
    p = x / n
    lr = -2 * ((_log(1 - a, n - x) + _log(a, x)) - (_log(1 - p, n - x) + _log(p, x)))
    lr = max(lr, 0.0)
    return {"dias": n, "violacoes": x, "esperadas": a * n, "taxa": p, "estatistica": lr,
            "p_valor": float(chi2.sf(lr, 1))}


def christoffersen(violacoes, nivel: float = 0.99) -> dict:
    """O teste de independência de Christoffersen (1998): uma violação torna a do dia seguinte mais provável?

    Compara a chance de violação no dia seguinte a uma violação (``apos_violacao``) com a chance no dia
    seguinte a um dia normal (``apos_normal``). Um VaR que demora a reagir à volatilidade gera violações em
    sequência, e o teste pega isso mesmo quando o número total está certo.

    Devolve as duas chances, ``estatistica`` e ``p_valor`` da independência (qui-quadrado com 1 grau) e
    ``p_conjunto``, o teste que junta a independência com o número de violações de :func:`kupiec`
    (qui-quadrado com 2 graus).
    """
    h = _violacoes(violacoes).astype(int)
    a, b = h[:-1], h[1:]
    n00, n01 = int(((a == 0) & (b == 0)).sum()), int(((a == 0) & (b == 1)).sum())
    n10, n11 = int(((a == 1) & (b == 0)).sum()), int(((a == 1) & (b == 1)).sum())
    p01 = n01 / max(n00 + n01, 1)
    p11 = n11 / max(n10 + n11, 1)
    p = (n01 + n11) / max(n00 + n01 + n10 + n11, 1)
    l0 = _log(1 - p, n00 + n10) + _log(p, n01 + n11)
    l1 = _log(1 - p01, n00) + _log(p01, n01) + _log(1 - p11, n10) + _log(p11, n11)
    lr = max(-2 * (l0 - l1), 0.0)
    uc = kupiec(h, nivel)["estatistica"]
    return {"apos_normal": p01, "apos_violacao": p11, "seguidas": n11, "estatistica": lr,
            "p_valor": float(chi2.sf(lr, 1)), "p_conjunto": float(chi2.sf(uc + lr, 2))}


def semaforo(violacoes, janela: int = 250) -> pd.DataFrame:
    """O semáforo de Basileia: as violações nos últimos ``janela`` dias e a zona de cada dia.

    Vale para o VaR de 99% com janela de 250 dias, que é como o Comitê de Basileia (1996) definiu as zonas
    de :data:`ZONAS`. Os primeiros ``janela − 1`` dias ficam sem zona. Recebe a coluna ``violacao`` de
    :func:`qbr.risco.previsao_var` e devolve as colunas ``violacoes`` e ``zona``, no mesmo índice.
    """
    s = violacoes if isinstance(violacoes, pd.Series) else pd.Series(np.asarray(violacoes))
    contagem = s.astype(float).rolling(int(janela)).sum()
    zona = pd.Series(pd.NA, index=s.index, dtype=object)
    zona[contagem.notna()] = "verde"
    zona[contagem >= 5] = "amarelo"
    zona[contagem >= 10] = "vermelho"
    return pd.DataFrame({"violacoes": contagem, "zona": zona})


def backtest(previsoes, nivel: float | None = None) -> pd.DataFrame:
    """Um resumo do backtest de uma ou mais previsões de VaR, uma linha por previsão.

    ``previsoes`` é uma tabela de :func:`qbr.risco.previsao_var` ou um ``dict`` com várias, uma por nome.
    O ``nivel`` vem de ``attrs`` quando não é dado. As colunas:

    - ``dias``, ``violacoes``, ``esperadas`` e ``taxa``.
    - ``p_kupiec``, ``p_independencia`` e ``p_conjunto``, de :func:`kupiec` e :func:`christoffersen`.
    - ``perda_sobre_es``: a perda média nos dias de violação dividida pelo ES previsto para eles. Perto de 1,
      o ES acertou o tamanho da perda na cauda. Acima de 1, a perda foi maior que o previsto.
    - ``dias_no_vermelho``: a fração dos dias na zona vermelha de :func:`semaforo` (só no VaR de 99%).
    """
    if isinstance(previsoes, pd.DataFrame):
        previsoes = {previsoes.attrs.get("metodo", "previsão"): previsoes}
    linhas = {}
    for nome, p in previsoes.items():
        nv = p.attrs.get("nivel") if nivel is None else nivel
        if nv is None:
            raise ValueError(f"{nome}: diga o nivel, que não está em attrs")
        h = p["violacao"].astype(bool)
        k = kupiec(h, nv)
        c = christoffersen(h, nv)
        perda = (-p.loc[h, "retorno"] / p.loc[h, "es"]).mean() if h.any() else np.nan
        vermelho = np.nan
        if abs(nv - 0.99) < 1e-9 and len(h) >= 250:
            vermelho = float((semaforo(h)["zona"] == "vermelho").sum() / (len(h) - 249))
        linhas[nome] = {"dias": k["dias"], "violacoes": k["violacoes"], "esperadas": k["esperadas"],
                        "taxa": k["taxa"], "p_kupiec": k["p_valor"], "p_independencia": c["p_valor"],
                        "p_conjunto": c["p_conjunto"], "perda_sobre_es": float(perda),
                        "dias_no_vermelho": vermelho}
    return pd.DataFrame.from_dict(linhas, orient="index")


__all__ = ["kupiec", "christoffersen", "semaforo", "backtest", "ZONAS"]
