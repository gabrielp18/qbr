"""Curva de juros por Svensson: a forma, o ajuste aos preços de um pregão e a curva real das NTN-B do Selic.

A taxa zero ``z(t)`` é anual, composta e na base 252, e o fator de desconto é ``(1 + z) ** -t``, com
``t`` em anos de 252 dias úteis, a mesma convenção do preço dos títulos públicos. A forma é a de
Svensson (1994) escrita com as escalas de tempo ``tau1`` e ``tau2`` em anos:

    z(t) = b0 + b1 a1 + b2 (a1 - e^(-t/tau1)) + b3 (a2 - e^(-t/tau2)),   a = (1 - e^(-t/tau)) / (t/tau)

``b0`` é o nível de longo prazo, ``b0 + b1`` a taxa do prazo zero, e ``b2`` e ``b3`` as duas corcovas.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from .. import calendario
from ..calendario import _uma

TAUS1 = (0.3, 0.7, 1.5)
TAUS2 = (2.5, 5.0, 10.0)


def _cargas(t, tau1: float, tau2: float) -> np.ndarray:
    t = np.maximum(np.asarray(t, dtype=float), 1e-6)
    x1 = t / tau1
    a1 = (1 - np.exp(-x1)) / x1
    colunas = [np.ones_like(t), a1, a1 - np.exp(-x1)]
    if math.isfinite(tau2):
        x2 = t / tau2
        a2 = (1 - np.exp(-x2)) / x2
        colunas.append(a2 - np.exp(-x2))
    else:
        colunas.append(np.zeros_like(t))
    return np.stack(colunas, -1)


def svensson(prazo, b0: float, b1: float, b2: float, b3: float, tau1: float, tau2: float):
    """Taxa zero de Svensson nos prazos dados (anos de 252), em fração ao ano."""
    z = _cargas(prazo, tau1, tau2) @ np.array([b0, b1, b2, b3 if math.isfinite(tau2) else 0.0])
    return float(z) if np.ndim(prazo) == 0 else z


@dataclass(frozen=True)
class Svensson:
    """Uma curva de Svensson. ``tau2`` infinito (``math.inf``) é a forma de Nelson e Siegel, sem a segunda corcova.

    ``titulos`` e ``erro`` vêm preenchidos quando a curva sai de :func:`ajustar_svensson`: quantos
    títulos entraram e o erro quadrático médio ponderado, em pontos-base de taxa.
    """

    b0: float
    b1: float
    b2: float
    b3: float
    tau1: float
    tau2: float
    titulos: int = 0
    erro: float = math.nan

    def taxa(self, prazo):
        """Taxa zero em fração ao ano nos prazos dados, em anos de 252 dias úteis."""
        return svensson(prazo, self.b0, self.b1, self.b2, self.b3, self.tau1, self.tau2)

    def desconto(self, prazo):
        """Fator de desconto ``(1 + z) ** -prazo``."""
        t = np.asarray(prazo, dtype=float)
        d = (1 + self.taxa(t)) ** (-t)
        return float(d) if np.ndim(prazo) == 0 else d

    def taxa_a_termo(self, de, ate):
        """Taxa anual implícita entre os prazos ``de`` e ``ate`` (anos de 252)."""
        de, ate = np.asarray(de, dtype=float), np.asarray(ate, dtype=float)
        f = (self.desconto(de) / self.desconto(ate)) ** (1 / (ate - de)) - 1
        return float(f) if np.ndim(f) == 0 else f

    def preco(self, prazos, fluxos):
        """Valor presente de fluxos (linhas = títulos, colunas = pagamentos, completados com zero)."""
        T, C = np.atleast_2d(np.asarray(prazos, dtype=float)), np.atleast_2d(np.asarray(fluxos, dtype=float))
        return (C * (1 + self.taxa(T)) ** (-T)).sum(-1)

    def parametros(self) -> dict:
        return asdict(self)

    def componentes(self, prazo) -> pd.DataFrame:
        """A taxa zero separada nas parcelas da forma de Svensson, em fração ao ano, uma linha por prazo.

        Colunas: ``nivel`` (``b0``, igual em todo prazo), ``inclinacao`` (o termo de ``b1``, que pesa no
        curto e some no longo), ``curvatura`` e ``curvatura2`` (as corcovas de ``b2`` e ``b3``) e ``taxa``,
        a soma das quatro. O gráfico é :func:`qbr.graficos.componentes_curva`.
        """
        t = np.atleast_1d(np.asarray(prazo, dtype=float))
        b = np.array([self.b0, self.b1, self.b2, self.b3 if math.isfinite(self.tau2) else 0.0])
        partes = _cargas(t, self.tau1, self.tau2) * b
        tabela = pd.DataFrame(partes, index=pd.Index(t, name="prazo"),
                              columns=["nivel", "inclinacao", "curvatura", "curvatura2"])
        tabela["taxa"] = tabela.sum(axis=1)
        return tabela

    def grafico(self, **kw):
        """Desenha a curva com :func:`qbr.graficos.curva` (pede o matplotlib) e devolve o ``Axes``."""
        from ..graficos import curva

        return curva(self, **kw)


def _matrizes(prazos, fluxos) -> tuple[np.ndarray, np.ndarray]:
    """Aceita matrizes ou listas de vetores de tamanhos diferentes, e completa com zero."""
    if isinstance(prazos, np.ndarray) and prazos.ndim == 2:
        return prazos.astype(float), np.asarray(fluxos, dtype=float)
    linhas_t = [np.atleast_1d(np.asarray(x, dtype=float)) for x in prazos]
    linhas_c = [np.atleast_1d(np.asarray(x, dtype=float)) for x in fluxos]
    n = max(len(x) for x in linhas_t)
    T, C = np.zeros((len(linhas_t), n)), np.zeros((len(linhas_t), n))
    for i, (t, c) in enumerate(zip(linhas_t, linhas_c)):
        T[i, : len(t)], C[i, : len(c)] = t, c
    return T, C


def _taxas_internas(T, C, P, chute: float = 0.06) -> np.ndarray:
    y = np.full(len(P), chute)
    for _ in range(60):
        f = (1 + y)[:, None] ** (-T)
        passo = ((C * f).sum(1) - P) / (-(C * T * f).sum(1) / (1 + y))
        y = y - passo
        if np.nanmax(np.abs(passo), initial=0) < 1e-13:
            break
    return y


def ajustar_svensson(
    prazos,
    fluxos,
    precos,
    *,
    pesos=None,
    taus1=TAUS1,
    taus2=TAUS2,
    minimo_svensson: int = 7,
) -> Svensson | None:
    """Curva de Svensson que melhor refaz os preços de um pregão.

    - ``prazos`` e ``fluxos``: os pagamentos de cada título, em anos de 252 e em fração da base (uma
      linha por título, como em :func:`qbr.titulos.fluxos`), em matrizes completadas com zero ou em
      listas de vetores.
    - ``precos``: o preço de cada título na mesma base dos fluxos (a cotação dividida por 100).
    - ``pesos``: peso de cada título, como o número de negócios do dia.

    O erro de preço de cada título é dividido pela duration, o que o transforma em erro de taxa, e
    as betas saem por Gauss-Newton para cada par de ``tau1`` e ``tau2`` da grade. Fica o par de menor
    erro entre as curvas razoáveis (taxa entre -5% e 80% ao ano do prazo de 0,1 ano ao mais longo).
    Com menos de ``minimo_svensson`` títulos, a curva é de Nelson e Siegel, sem a segunda corcova.
    Devolve ``None`` se nenhuma curva da grade for razoável.
    """
    T, C = _matrizes(prazos, fluxos)
    P = np.asarray(precos, dtype=float)
    w = np.ones(len(P)) if pesos is None else np.asarray(pesos, dtype=float)
    y = _taxas_internas(T, C, P)
    f = (1 + y)[:, None] ** (-T)
    dur = (C * T * f).sum(1) / P / (1 + y)
    s = np.sqrt(w) / (P * np.maximum(dur, 0.05))
    k = 4 if len(P) >= minimo_svensson else 3
    grade = [(t1, t2) for t1 in taus1 for t2 in taus2] if k == 4 else [(t1, math.inf) for t1 in taus1]
    melhor = None
    for t1, t2 in grade:
        L = _cargas(T, t1, t2)[..., :k]
        b = np.zeros(k)
        b[0] = 0.10
        for _ in range(15):
            z = L @ b
            if np.any(z <= -0.5) or not np.all(np.isfinite(z)):
                b = None
                break
            fz = (1 + z) ** (-T)
            J = ((C * (-T) * fz / (1 + z))[..., None] * L).sum(1)
            passo = np.linalg.lstsq(J * s[:, None], (P - (C * fz).sum(1)) * s, rcond=None)[0]
            b = b + passo
            if np.abs(passo).max() < 1e-10:
                break
        if b is None:
            continue
        z = L @ b
        erro = float((((P - (C * (1 + z) ** (-T)).sum(1)) * s) ** 2).sum())
        trecho = _cargas(np.linspace(0.1, max(T.max(), 1.0), 30), t1, t2)[..., :k] @ b
        if not np.isfinite(erro) or trecho.min() < -0.05 or trecho.max() > 0.8:
            continue
        if melhor is None or erro < melhor[0]:
            melhor = (erro, t1, t2, np.r_[b, np.zeros(4 - k)])
    if melhor is None:
        return None
    erro, t1, t2, b = melhor
    rmse_bps = math.sqrt(erro / w.sum()) * 1e4
    return Svensson(*map(float, b), tau1=float(t1), tau2=float(t2), titulos=len(P), erro=rmse_bps)


def taxas_zero(curvas: pd.DataFrame, prazos) -> pd.DataFrame:
    """Taxa zero de cada curva (uma linha de :func:`curvas_ntnb`) em cada prazo, em fração ao ano."""
    prazos = np.atleast_1d(np.asarray(prazos, dtype=float))
    linhas = [svensson(prazos, r.b0, r.b1, r.b2, r.b3, r.tau1, r.tau2) for r in curvas.itertuples()]
    return pd.DataFrame(linhas, index=curvas.index, columns=prazos)


# ----------------------------------------------------------------------------- curva real das NTN-B no Selic


def _fatores_vna(liquidacoes: pd.DatetimeIndex, ipca: pd.Series | None) -> pd.Series:
    """``(1 + IPCA) ** (dc / dct)`` de cada data, com a mesma regra de :func:`qbr.titulos.vna_ntnb`."""
    from ..dados import focus, sgs
    from ..titulos import DIA_DO_IPCA, _dia15

    datas = sorted({d.date() for d in liquidacoes})
    if ipca is None:
        ipca = sgs(433, pd.Timestamp(datas[0]) - pd.DateOffset(months=2), datas[-1])
    realizado = pd.Series(ipca).dropna()
    realizado.index = pd.DatetimeIndex(realizado.index).to_period("M")
    fo = None
    out = {}
    for d in datas:
        ini, prox = _dia15(d)
        mes = pd.Period(ini, "M")
        prox_mes = mes + 1
        divulgado = d >= pd.Timestamp(prox_mes.year, prox_mes.month, DIA_DO_IPCA).date()
        if divulgado and mes in realizado.index:
            p = float(realizado[mes])
        else:
            if fo is None:
                fo = focus("IPCA", "mensal", desde=pd.Timestamp(datas[0]) - pd.DateOffset(months=2))
                fo = fo.assign(mes=pd.to_datetime(fo["referencia"], format="%m/%Y").dt.to_period("M"))
            x = fo[(fo["mes"] == mes) & (fo["data"] < pd.Timestamp(d))]
            if x.empty:
                raise ValueError(f"sem IPCA nem projeção do Focus para {mes}")
            p = float(x["mediana"].iloc[-1])
        out[pd.Timestamp(d)] = (1 + p / 100) ** ((d - ini).days / (prox - ini).days)
    return pd.Series(out)


def _ntnb_do_selic(inicio, fim, negocios, ipca, prazo_minimo: float, calendario_vigente: bool):
    """Os negócios de NTN-B que entram na curva, com prazos, fluxos, cotação, taxa e peso de cada linha."""
    from ..dados import negociacoes_selic
    from ..titulos import NTNB, _grade_de_fluxos, _taxas_vetor

    ini = calendario.dia_util_ou_seguinte(_uma(inicio))
    fim_ = ini if fim is None else _uma(fim)
    liq0, liq1 = calendario.somar_dias_uteis(ini, 1), calendario.somar_dias_uteis(calendario.dia_util_ou_anterior(fim_), 1)
    if negocios is None:
        negocios = negociacoes_selic(liq0, liq1)
    b = negocios[(negocios["codigo"] == "760199") & (negocios["pu_medio"] > 0)
                 & (negocios["vencimento"] > negocios["liquidacao"])
                 & negocios["liquidacao"].between(liq0, liq1)].reset_index(drop=True)
    if b.empty:
        return None
    fator = _fatores_vna(pd.DatetimeIndex(b["liquidacao"]), ipca)
    cot = (b["pu_medio"] / (b["vna"] * b["liquidacao"].map(fator))).to_numpy()
    T, C = _grade_de_fluxos(NTNB, b["liquidacao"], b["vencimento"], vigente=calendario_vigente)
    y = _taxas_vetor(T, C, cot)
    usar = (y > -0.05) & (y < 0.60) & ((b["vencimento"] - b["liquidacao"]).dt.days / 365.25 >= prazo_minimo).to_numpy()
    b, T, C, cot, y = b[usar].reset_index(drop=True), T[usar], C[usar], cot[usar], y[usar]
    pesos = np.minimum(b["operacoes"].fillna(1).to_numpy(), 20).astype(float)
    return b, T, C, cot, y, pesos


def curvas_ntnb(
    inicio,
    fim=None,
    *,
    negocios: pd.DataFrame | None = None,
    ipca: pd.Series | None = None,
    prazo_minimo: float = 1.0,
    minimo_titulos: int = 5,
    calendario_vigente: bool = True,
) -> pd.DataFrame:
    """Curva de juro real de cada pregão, ajustada por Svensson aos negócios de NTN-B no Selic.

    É a curva pública que troca a da ANBIMA. Para cada pregão de ``inicio`` a ``fim``:

    1. pega as NTN-B com cupom (código 760199) negociadas entre grupos e liquidadas no dia útil
       seguinte (:func:`qbr.dados.negociacoes_selic`);
    2. leva o VNA do arquivo, que é o do último dia 15, à data da liquidação pela inflação do mês,
       com a regra de :func:`qbr.titulos.vna_ntnb`, e tira a cotação e a taxa de cada vencimento;
    3. deixa de fora os vencimentos com menos de ``prazo_minimo`` ano e os dias com menos de
       ``minimo_titulos`` vencimentos;
    4. ajusta :func:`ajustar_svensson` com peso igual ao número de negócios, limitado a 20.

    Devolve uma linha por pregão, com ``b0`` a ``b3``, ``tau1``, ``tau2``, ``titulos``, ``erro``
    (pontos-base) e ``liquidacao``. :func:`taxas_zero` passa a tabela para taxas por prazo.

    Os dias úteis contam com o calendário em vigor na data de cada negócio (até 22/12/2023, sem o 20
    de novembro). ``calendario_vigente=False`` conta tudo com o calendário de hoje, como fiz no artigo
    da taxa parâmetro da PREVIC.

    Conferido contra a PREVIC: a média de cinco anos dessas curvas, de abril a abril, refaz a taxa
    parâmetro de 2026 no ponto de 12 anos em 6,10%, o número publicado, com erro quadrático médio de
    0,9 ponto-base de 2 a 30 anos. Com o calendário de hoje, sai 6,11%, o número do artigo.
    """
    colunas = ["b0", "b1", "b2", "b3", "tau1", "tau2", "titulos", "erro", "liquidacao"]
    pronto = _ntnb_do_selic(inicio, fim, negocios, ipca, prazo_minimo, calendario_vigente)
    if pronto is None:
        return pd.DataFrame(columns=colunas, index=pd.DatetimeIndex([], name="data"))
    b, T, C, cot, _, pesos = pronto
    linhas, datas = [], []
    for liq, idx in b.groupby("liquidacao").indices.items():
        if len(idx) < minimo_titulos:
            continue
        c = ajustar_svensson(T[idx], C[idx], cot[idx], pesos=pesos[idx])
        if c is None:
            continue
        linhas.append([c.b0, c.b1, c.b2, c.b3, c.tau1, c.tau2, c.titulos, c.erro, liq])
        datas.append(calendario.somar_dias_uteis(liq, -1))
    return pd.DataFrame(linhas, columns=colunas, index=pd.DatetimeIndex(datas, name="data"))


def curva_ntnb(data, **kw) -> Svensson:
    """A curva de juro real de um pregão (ver :func:`curvas_ntnb`), como :class:`Svensson`."""
    c = curvas_ntnb(data, data, **kw)
    if c.empty:
        raise ValueError(f"sem negócios suficientes de NTN-B para ajustar a curva de {_uma(data):%d/%m/%Y}")
    r = c.iloc[0]
    return Svensson(*(float(r[k]) for k in ("b0", "b1", "b2", "b3", "tau1", "tau2")), titulos=int(r.titulos),
                    erro=float(r.erro))


def residuos_ntnb(
    data,
    *,
    negocios: pd.DataFrame | None = None,
    ipca: pd.Series | None = None,
    prazo_minimo: float = 1.0,
    minimo_titulos: int = 5,
    calendario_vigente: bool = True,
) -> pd.DataFrame:
    """As NTN-B negociadas num pregão, com a taxa de cada uma e a taxa que a curva do dia daria a ela.

    A curva é a mesma de :func:`curva_ntnb` com os mesmos argumentos. Para cada vencimento, a taxa da
    curva é a taxa interna do preço que a curva dá aos fluxos do título, então ``residuo`` compara duas
    taxas do mesmo título. Resíduo positivo quer dizer título negociado acima da curva, ou seja, mais
    barato que os vizinhos.

    Colunas: ``vencimento``, ``prazo`` (anos de 252 até o vencimento), ``duration`` (Macaulay, em
    anos), ``taxa`` (a do PU médio), ``taxa_curva``, ``residuo`` (pontos-base), ``operacoes`` e
    ``quantidade``. ``attrs["data"]`` guarda o pregão, e ``attrs["curva"]``, a :class:`Svensson`. O
    gráfico é :func:`qbr.graficos.curva` com ``residuos=``.
    """
    pronto = _ntnb_do_selic(data, data, negocios, ipca, prazo_minimo, calendario_vigente)
    dia = calendario.dia_util_ou_seguinte(_uma(data))
    if pronto is None or len(pronto[0]) < minimo_titulos:
        raise ValueError(f"sem negócios suficientes de NTN-B para ajustar a curva de {dia:%d/%m/%Y}")
    b, T, C, cot, y, pesos = pronto
    c = ajustar_svensson(T, C, cot, pesos=pesos)
    if c is None:
        raise ValueError(f"nenhuma curva razoável para os negócios de {dia:%d/%m/%Y}")
    y_curva = _taxas_internas(T, C, c.preco(T, C))
    f = (1 + y)[:, None] ** (-T)
    tabela = pd.DataFrame({
        "vencimento": b["vencimento"],
        "prazo": T.max(1),
        "duration": (C * T * f).sum(1) / (C * f).sum(1),
        "taxa": y,
        "taxa_curva": y_curva,
        "residuo": (y - y_curva) * 1e4,
        "operacoes": b["operacoes"],
        "quantidade": b["quantidade"],
    }).sort_values("vencimento").reset_index(drop=True)
    tabela.attrs.update(data=dia, curva=c)
    return tabela


__all__ = ["Svensson", "svensson", "ajustar_svensson", "taxas_zero", "curvas_ntnb", "curva_ntnb", "residuos_ntnb",
           "TAUS1", "TAUS2"]
