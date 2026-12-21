"""Quanto um escore separa quem quebra de quem não quebra: AUC, KS, curva ROC e bootstrap por grupo."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.stats import rankdata


def _limpar(escore, evento) -> tuple[np.ndarray, np.ndarray]:
    s = np.asarray(escore, dtype=float)
    y = np.asarray(evento, dtype=float)
    if s.shape != y.shape:
        raise ValueError("escore e evento precisam ter o mesmo tamanho")
    ok = np.isfinite(s) & np.isfinite(y)
    s, y = s[ok], y[ok]
    if not np.isin(y, (0, 1)).all():
        raise ValueError("evento precisa ser 0 ou 1")
    return s, y.astype(bool)


def auc(escore, evento) -> float:
    """Área sob a curva ROC: a chance de um caso com evento ter escore maior que um sem evento.

    Empates contam meio. 0,5 é um escore sem informação e 1 separa os dois grupos por inteiro.
    ``escore`` maior quer dizer mais risco, e valores ausentes saem da conta.

    Exemplo: ``auc([0.1, 0.4, 0.35, 0.8], [0, 0, 1, 1])`` dá 0,75.
    """
    s, y = _limpar(escore, evento)
    n1, n0 = int(y.sum()), int((~y).sum())
    if n1 == 0 or n0 == 0:
        raise ValueError("é preciso ter casos com e sem evento")
    postos = rankdata(s)  # posto médio nos empates
    return float((postos[y].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def ks(escore, evento) -> float:
    """Estatística de Kolmogorov-Smirnov: a maior distância entre as distribuições acumuladas do escore com e
    sem evento, de 0 (nenhuma separação) a 1."""
    s, y = _limpar(escore, evento)
    if y.all() or not y.any():
        raise ValueError("é preciso ter casos com e sem evento")
    ordem = np.argsort(s, kind="mergesort")
    s, y = s[ordem], y[ordem]
    f1 = np.cumsum(y) / y.sum()
    f0 = np.cumsum(~y) / (~y).sum()
    ultimo = np.r_[s[1:] != s[:-1], True]  # só no fim de cada grupo de empates
    return float(np.max(np.abs(f1 - f0)[ultimo]))


def curva_roc(escore, evento) -> pd.DataFrame:
    """A curva ROC: para cada limiar, a fração dos eventos acima dele (``verdadeiros``) e a dos não eventos
    (``falsos``). Começa em (0, 0) e termina em (1, 1)."""
    s, y = _limpar(escore, evento)
    ordem = np.argsort(-s, kind="mergesort")
    s, y = s[ordem], y[ordem]
    ultimo = np.r_[s[1:] != s[:-1], True]
    vp = np.cumsum(y)[ultimo] / y.sum()
    fp = np.cumsum(~y)[ultimo] / (~y).sum()
    return pd.DataFrame({"limiar": np.r_[np.inf, s[ultimo]], "falsos": np.r_[0.0, fp], "verdadeiros": np.r_[0.0, vp]})


def bootstrap(escore, evento, *, grupos=None, medida=auc, reamostras: int = 1000, nivel: float = 0.95,
              semente: int | None = None) -> dict:
    """Intervalo de confiança de :func:`auc` (ou de outra ``medida``) por bootstrap.

    Com ``grupos`` (o fundo, o emissor), a reamostragem sorteia grupos inteiros, com todas as observações
    de cada um. É o certo quando o mesmo fundo aparece em vários meses: sortear linha a linha trata meses
    do mesmo fundo como independentes e dá um intervalo estreito demais.

    Devolve ``estimativa`` (na amostra inteira), ``erro_padrao``, ``inferior`` e ``superior`` (percentis
    da distribuição das reamostras) e ``reamostras`` (quantas deram conta, porque uma reamostra sem evento
    fica de fora).
    """
    s = np.asarray(escore, dtype=float)
    y = np.asarray(evento, dtype=float)
    g = np.arange(len(s)) if grupos is None else pd.factorize(np.asarray(grupos))[0]
    rng = np.random.default_rng(semente)
    unicos = np.unique(g)
    linhas_de = {k: np.flatnonzero(g == k) for k in unicos} if grupos is not None else None
    valores = []
    for _ in range(reamostras):
        sorteio = rng.choice(unicos, size=len(unicos), replace=True)
        idx = sorteio if linhas_de is None else np.concatenate([linhas_de[k] for k in sorteio])
        try:
            valores.append(medida(s[idx], y[idx]))
        except ValueError:
            continue
    valores = np.asarray(valores)
    a = (1 - nivel) / 2
    return {
        "estimativa": medida(s, y),
        "erro_padrao": float(valores.std(ddof=1)),
        "inferior": float(np.quantile(valores, a)),
        "superior": float(np.quantile(valores, 1 - a)),
        "reamostras": int(len(valores)),
    }


__all__ = ["auc", "ks", "curva_roc", "bootstrap"]
