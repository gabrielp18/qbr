"""Títulos públicos federais: fluxos, preço (PU), taxa, VNA e duration, pela metodologia do Tesouro Nacional.

Títulos aceitos, pelo código do Tesouro ou pelo nome no Tesouro Direto:

============================  =========================================  ===========================
Código                        Tesouro Direto                             Base do preço
============================  =========================================  ===========================
``"LTN"``                     Tesouro Prefixado                          R$ 1.000 no vencimento
``"NTN-F"``                   Tesouro Prefixado com Juros Semestrais     R$ 1.000 e cupom de 10% a.a.
``"NTN-B"``                   Tesouro IPCA+ com Juros Semestrais         VNA e cupom de 6% a.a.
``"NTN-B Principal"``         Tesouro IPCA+                              VNA no vencimento
``"LFT"``                     Tesouro Selic                              VNA da Selic no vencimento
``"Renda+"``                  Tesouro Renda+ Aposentadoria Extra         VNA em 240 parcelas mensais
``"Educa+"``                  Tesouro Educa+                             VNA em 60 parcelas mensais
============================  =========================================  ===========================

As contas seguem os arredondamentos da metodologia do Tesouro, porque é deles que sai o centavo:
a taxa entra truncada na 6ª casa, o expoente ``du/252`` na 14ª, o valor presente de cada fluxo é
arredondado (na 9ª casa na NTN-F, na 10ª nos demais), a cotação é truncada na 4ª casa e o PU na 6ª.
Por isso a taxa deve entrar como foi publicada (``0.1444`` para 14,44%), e não como resultado de
outra conta.

Os dias úteis contam com o calendário em vigor na data do preço (ver :func:`qbr.calendario.dias_uteis`).
Conferido contra o PU do Tesouro Direto: LTN, NTN-F e as NTN-B com VNA batem ao centavo.

Taxas entram e saem em fração (``0.0729`` é 7,29% ao ano), e o IPCA e a Selic, como o Banco
Central publica (% no mês e % ao dia).
"""
from __future__ import annotations

import datetime as dt
import math
from decimal import ROUND_DOWN, ROUND_HALF_UP, Decimal, localcontext

import numpy as np
import pandas as pd

from . import calendario
from .calendario import BASE, _uma

LTN, NTNF, NTNB, NTNB_PRINCIPAL, LFT, RENDA, EDUCA = (
    "LTN", "NTN-F", "NTN-B", "NTN-B Principal", "LFT", "Renda+", "Educa+",
)
TITULOS = (LTN, NTNF, NTNB, NTNB_PRINCIPAL, LFT, RENDA, EDUCA)

#: Nome de cada título no arquivo de preços e taxas do Tesouro Direto.
NOMES_TESOURO_DIRETO = {
    "Tesouro Prefixado": LTN,
    "Tesouro Prefixado com Juros Semestrais": NTNF,
    "Tesouro IPCA+ com Juros Semestrais": NTNB,
    "Tesouro IPCA+": NTNB_PRINCIPAL,
    "Tesouro Selic": LFT,
    "Tesouro Renda+ Aposentadoria Extra": RENDA,
    "Tesouro Educa+": EDUCA,
}

_APELIDOS = {
    "ltn": LTN, "ntnf": NTNF, "ntnb": NTNB, "ntnbprincipal": NTNB_PRINCIPAL, "ntnbp": NTNB_PRINCIPAL,
    "lft": LFT, "renda+": RENDA, "rendamais": RENDA, "tesourorenda+": RENDA, "educa+": EDUCA, "educamais": EDUCA,
    **{n.lower().replace(" ", ""): c for n, c in NOMES_TESOURO_DIRETO.items()},
}

CUPOM_NTNF = Decimal("48.80885")  # por R$ 1.000 a cada semestre: 1.000 x (1,10^0,5 - 1), na 5ª casa
CUPOM_NTNB = Decimal("2.956301")  # % do VNA a cada semestre: 100 x (1,06^0,5 - 1), na 6ª casa
PARCELAS = {RENDA: 240, EDUCA: 60}

INICIO_VNA_NTNB = dt.date(2000, 7, 15)  # VNA de R$ 1.000
INICIO_VNA_LFT = dt.date(2000, 7, 1)  # VNA de R$ 1.000

_PRECISAO = 40  # dígitos das contas em Decimal: a metodologia trunca até a 16ª casa


def titulo(nome: str) -> str:
    """O código do título (``"NTN-B"``) a partir do código ou do nome no Tesouro Direto, sem diferença de maiúsculas."""
    chave = str(nome).lower().replace(" ", "").replace("-", "").replace("_", "")
    try:
        return _APELIDOS[chave]
    except KeyError:
        raise ValueError(f"título '{nome}' desconhecido. Use um de {list(TITULOS)} ou o nome do Tesouro Direto") from None


def _tr(x: Decimal, casas: int) -> Decimal:
    return x.quantize(Decimal(1).scaleb(-casas), rounding=ROUND_DOWN)


def _ar(x: Decimal, casas: int) -> Decimal:
    return x.quantize(Decimal(1).scaleb(-casas), rounding=ROUND_HALF_UP)


def _dec(x) -> Decimal:
    """Número em Decimal, arredondado na 12ª casa: 13,67 / 100 chega como 0,13669999... e precisa voltar a 0,1367."""
    return x if isinstance(x, Decimal) else Decimal(repr(round(float(x), 12)))


def _data(x) -> dt.date:
    return _uma(x).date()


def _somar_meses(d: dt.date, n: int) -> dt.date:
    m = d.month - 1 + n
    return dt.date(d.year + m // 12, m % 12 + 1, d.day)


# ----------------------------------------------------------------------------- fluxos


def _pagamentos(cod: str, data: dt.date, venc: dt.date) -> list[tuple[dt.date, Decimal]]:
    """Datas e valores a receber depois de ``data``, em fração da base (1 = principal)."""
    if venc <= data:
        return []
    if cod in (LTN, NTNB_PRINCIPAL, LFT):
        return [(venc, Decimal(1))]
    if cod in (NTNF, NTNB):
        cupom = CUPOM_NTNF / 1000 if cod == NTNF else CUPOM_NTNB / 100
        datas, k = [], 0
        while (d := _somar_meses(venc, -6 * k)) > data:
            datas.append(d)
            k += 1
        return [(d, cupom + (1 if d == venc else 0)) for d in sorted(datas)]
    n = PARCELAS[cod]
    parcela = Decimal(1) / n
    datas = [_somar_meses(venc, -k) for k in range(n)]
    return [(d, parcela) for d in sorted(datas) if d > data]


def fluxos(titulo_: str, data, vencimento) -> pd.DataFrame:
    """Pagamentos que faltam de um título, vistos de ``data``.

    Colunas: ``pagamento`` (a data do pagamento, que num feriado cai no dia útil seguinte sem mudar a
    contagem), ``dias_uteis`` de ``data`` até ele, ``prazo`` em anos de 252 e ``valor`` em fração da
    base: R$ 1.000 na LTN e na NTN-F, o VNA nos demais. Um cupom da NTN-B vale ``0.02956301``.

    A NTN-F paga cupom em 1º de janeiro e 1º de julho, a NTN-B a cada seis meses no dia 15 do mês do
    vencimento, e o Renda+ e o Educa+ pagam parcelas mensais no dia 15 que terminam no vencimento.
    """
    cod = titulo(titulo_)
    d0, venc = _data(data), _data(vencimento)
    pag = _pagamentos(cod, d0, venc)
    datas = [p[0] for p in pag]
    du = np.asarray(calendario.dias_uteis(d0, datas, vigente_em=d0) if datas else [], dtype=int)
    return pd.DataFrame({
        "pagamento": pd.DatetimeIndex(datas),
        "dias_uteis": du,
        "prazo": du / BASE,
        "valor": [float(p[1]) for p in pag],
    })


# ----------------------------------------------------------------------------- preço


def _fator(y: Decimal, du: int) -> Decimal:
    return (1 + y) ** _tr(Decimal(int(du)) / BASE, 14)


def _cotacao(cod: str, y: Decimal, data: dt.date, venc: dt.date) -> Decimal:
    """Cotação em % da base, com os arredondamentos do Tesouro."""
    pag = _pagamentos(cod, data, venc)
    if not pag:
        raise ValueError(f"o título vence em {venc:%d/%m/%Y} e não tem pagamento depois de {data:%d/%m/%Y}")
    du = calendario.dias_uteis(data, [p[0] for p in pag], vigente_em=data)
    if cod == LTN:
        return _tr(Decimal(1000) / _fator(y, du[0]), 6) / 10
    if cod == NTNF:
        soma = sum(_ar(v * 1000 / _fator(y, n), 9) for (_, v), n in zip(pag, du))
        return _tr(soma, 6) / 10
    return _tr(sum(_ar(v * 100 / _fator(y, n), 10) for (_, v), n in zip(pag, du)), 4)


def _usa_vna(cod: str) -> bool:
    return cod not in (LTN, NTNF)


def cotacao(titulo_: str, taxa, data, vencimento) -> float:
    """Cotação em % da base: o PU dividido por 10 na LTN e na NTN-F, e o PU dividido pelo VNA, vezes 100, nos demais.

    Nas NTN-B, no Renda+, no Educa+ e na LFT, a cotação vem truncada na 4ª casa, e o PU é o VNA vezes ela.
    """
    cod = titulo(titulo_)
    with localcontext() as c:
        c.prec = _PRECISAO
        return float(_cotacao(cod, _tr(_dec(taxa), 6), _data(data), _data(vencimento)))


def pu(titulo_: str, taxa, data, vencimento, *, vna=None) -> float:
    """Preço unitário de um título a ``taxa`` em ``data``, como o Tesouro calcula, truncado na 6ª casa.

    ``taxa`` é a taxa anual em fração, como publicada (``0.1444``). Na NTN-B, na NTN-B Principal, no
    Renda+ e no Educa+, sem ``vna`` o VNA sai de :func:`vna_ntnb`, e na LFT, de :func:`vna_lft`. No
    Tesouro Direto o PU aparece em centavos, cortado na 2ª casa.

    Exemplo: a LTN de janeiro de 2032 a 14,44% em 14/12/2026 vale R$ 508,099181, e o Tesouro Direto
    publicou R$ 508,09.
    """
    cod = titulo(titulo_)
    d0, venc = _data(data), _data(vencimento)
    with localcontext() as c:
        c.prec = _PRECISAO
        cot = _cotacao(cod, _tr(_dec(taxa), 6), d0, venc)
        if not _usa_vna(cod):
            return float(cot * 10)
        if vna is None:
            vna = vna_lft(d0) if cod == LFT else vna_ntnb(d0)
        return float(_tr(_dec(vna) * cot / 100, 6))


def _preco_continuo(t: np.ndarray, v: np.ndarray, y):
    return np.sum(v * (1 + y) ** (-t))


def taxa(titulo_: str, preco, data, vencimento, *, vna=None) -> float:
    """Taxa anual, em fração, que faz o título valer ``preco`` em ``data`` (o inverso de :func:`pu`).

    Resolve a conta sem os arredondamentos, então a taxa de um PU do Tesouro Direto sai com poucas
    casas de diferença da publicada. Nos títulos com VNA, sem ``vna`` ele sai de :func:`vna_ntnb` ou
    :func:`vna_lft`.
    """
    cod = titulo(titulo_)
    f = fluxos(cod, data, vencimento)
    if f.empty:
        raise ValueError("o título já venceu")
    base = 1000.0
    if _usa_vna(cod):
        base = float(vna if vna is not None else (vna_lft(data) if cod == LFT else vna_ntnb(data)))
    alvo = float(preco) / base
    t, v = f["prazo"].to_numpy(), f["valor"].to_numpy()
    if len(t) == 1:
        return float((v[0] / alvo) ** (1 / t[0]) - 1)
    y = 0.1
    for _ in range(100):
        p = _preco_continuo(t, v, y)
        dp = -np.sum(t * v * (1 + y) ** (-t - 1))
        passo = (p - alvo) / dp
        y -= passo
        if abs(passo) < 1e-14:
            return float(y)
    raise ArithmeticError("a taxa não convergiu")


def duration(titulo_: str, taxa_, data, vencimento) -> float:
    """Duration de Macaulay em anos de 252 dias úteis: o prazo médio dos fluxos, pesados pelo valor presente."""
    f = fluxos(titulo_, data, vencimento)
    t, v = f["prazo"].to_numpy(), f["valor"].to_numpy()
    w = v * (1 + float(taxa_)) ** (-t)
    return float(np.sum(w * t) / np.sum(w))


def duration_modificada(titulo_: str, taxa_, data, vencimento) -> float:
    """Duration modificada, ``duration / (1 + taxa)``: a variação percentual do preço por unidade de taxa."""
    return duration(titulo_, taxa_, data, vencimento) / (1 + float(taxa_))


def dv01(titulo_: str, taxa_, data, vencimento, *, vna=None) -> float:
    """Quanto o PU cai, em reais, se a taxa subir um ponto-base (0,01 ponto percentual)."""
    cod = titulo(titulo_)
    f = fluxos(cod, data, vencimento)
    base = 1000.0
    if _usa_vna(cod):
        base = float(vna if vna is not None else (vna_lft(data) if cod == LFT else vna_ntnb(data)))
    t, v = f["prazo"].to_numpy(), f["valor"].to_numpy()
    y = float(taxa_)
    return float(base * np.sum(t * v * (1 + y) ** (-t - 1)) * 1e-4)


def convexidade(titulo_: str, taxa_, data, vencimento) -> float:
    """Convexidade em anos ao quadrado: ``sum(t (t + 1) VP) / (VP total x (1 + taxa)²)``, com ``t`` em anos de 252.

    Junto com a duration modificada ``D``, dá a variação do preço para um choque ``dy`` na taxa:
    ``-D dy + C dy² / 2``. O segundo termo é sempre positivo, então o preço sobe mais quando a taxa
    cai do que desce quando ela sobe na mesma medida.
    """
    f = fluxos(titulo_, data, vencimento)
    t, v = f["prazo"].to_numpy(), f["valor"].to_numpy()
    y = float(taxa_)
    w = v * (1 + y) ** (-t)
    return float(np.sum(w * t * (t + 1)) / (np.sum(w) * (1 + y) ** 2))


def sensibilidade(titulo_: str, taxa_, data, vencimento, *, choques=None, vna=None) -> pd.DataFrame:
    """PU do título para choques na taxa, comparado com a aproximação pela duration e pela convexidade.

    ``choques`` são pontos-base somados a ``taxa_`` (de -300 a +300, de 25 em 25, se não vierem). Cada
    PU sai de :func:`pu`, com os arredondamentos do Tesouro. Colunas: ``choque_pb``, ``taxa``, ``pu``,
    ``variacao`` (a do PU, em fração), ``variacao_duration`` (``-D dy``) e ``variacao_convexidade``
    (``-D dy + C dy² / 2``). ``attrs`` guarda o título, as datas, a duration modificada e a
    convexidade. O gráfico é :func:`qbr.graficos.preco_taxa`.
    """
    cod = titulo(titulo_)
    choques = np.arange(-300, 301, 25) if choques is None else np.asarray(choques)
    if _usa_vna(cod) and vna is None:
        vna = vna_lft(data) if cod == LFT else vna_ntnb(data)
    y = float(taxa_)
    p0 = pu(cod, y, data, vencimento, vna=vna)
    dm, cx = duration_modificada(cod, y, data, vencimento), convexidade(cod, y, data, vencimento)
    linhas = []
    for c in choques:
        dy = float(c) / 1e4
        p = pu(cod, round(y + dy, 10), data, vencimento, vna=vna)
        linhas.append((float(c), round(y + dy, 10), p, p / p0 - 1, -dm * dy, -dm * dy + cx * dy**2 / 2))
    tabela = pd.DataFrame(linhas, columns=["choque_pb", "taxa", "pu", "variacao", "variacao_duration",
                                           "variacao_convexidade"])
    tabela.attrs.update(titulo=cod, data=_uma(data), vencimento=_uma(vencimento), taxa=y, pu=p0,
                        duration_modificada=dm, convexidade=cx)
    return tabela


# ----------------------------------------------------------------------------- VNA


def _dia15(data: dt.date) -> tuple[dt.date, dt.date]:
    """O último dia 15 até ``data`` e o dia 15 seguinte."""
    ini = dt.date(data.year, data.month, 15)
    if data.day < 15:
        ini = _somar_meses(ini, -1)
    return ini, _somar_meses(ini, 1)


def _por_mes(serie: pd.Series) -> pd.Series:
    s = pd.Series(serie).dropna()
    s.index = pd.DatetimeIndex(s.index).to_period("M")
    return s[~s.index.duplicated(keep="last")].sort_index()


def _projecao_focus(mes: pd.Period, data: dt.date) -> float:
    """Mediana do Focus para o IPCA do mês, na última coleta antes de ``data``."""
    from .dados import focus

    f = focus("IPCA", "mensal", referencia=f"{mes.month:02d}/{mes.year}")
    f = f[f["data"] < pd.Timestamp(data)]
    if f.empty:
        raise ValueError(f"o IPCA de {mes} não saiu e o Focus não tem projeção para ele antes de "
                         f"{data:%d/%m/%Y}: passe projecao=")
    return float(f["mediana"].iloc[-1])


#: Dia do mês seguinte a partir do qual o VNA usa o IPCA divulgado. O IBGE divulga entre os dias 8 e 12.
DIA_DO_IPCA = 10


def _ipca_do_mes(mes: pd.Period, data: dt.date, projecao, ipca: pd.Series | None) -> float:
    """IPCA do mês em % com duas casas: a projeção passada, o divulgado ou a mediana do Focus."""
    if projecao is not None:
        return float(projecao)
    divulgado = data >= dt.date((mes + 1).year, (mes + 1).month, DIA_DO_IPCA)
    if divulgado:
        if ipca is None:
            from .dados import sgs

            ipca = sgs(433, mes.start_time, mes.end_time)
        s = _por_mes(ipca)
        if mes in s.index:
            return float(s[mes])
    return _projecao_focus(mes, data)


def vna_ntnb(data, *, projecao: float | None = None, indice: pd.Series | None = None,
             ipca: pd.Series | None = None) -> float:
    """VNA da NTN-B (e da NTN-B Principal, do Renda+ e do Educa+) em ``data``, truncado na 6ª casa.

    O VNA começa em R$ 1.000 em 15/07/2000. Em cada dia 15 ele é R$ 1.000 vezes a razão entre o
    número-índice do IPCA do mês anterior e o de junho de 2000, truncado na 6ª casa. A conta pela
    variação mensal de duas casas, encadeada mês a mês, não chega ao VNA oficial e sai alguns
    centavos acima.

    Entre um dia 15 e o seguinte, o preço já carrega a inflação do mês que corre, e o VNA do dia é
    ``VNA_15 x (1 + IPCA / 100) ** (dc / dct)``, com ``dc`` os dias corridos desde o dia 15 e ``dct``
    os dias corridos entre os dois dias 15. O IPCA aqui é a variação em % com duas casas:

    - ``projecao``, se for passada (é o que fazer para usar a projeção da ANBIMA, que o mercado usa e
      que não entra aqui porque os termos da ANBIMA proíbem coleta automatizada);
    - a partir do dia 10 do mês seguinte, o IPCA divulgado (série 433 do SGS);
    - antes disso, a mediana do Focus mais recente para o mês.

    Conferido contra o Tesouro Direto, de set/2021 a dez/2026: nos dias 13 a 15 o VNA bate na 6ª casa
    em todos os dias. Antes da divulgação, a mediana do Focus erra em média de R$ 0,47 a R$ 1,22 no
    VNA contra o que os preços embutem, e o IPCA realizado erraria de R$ 1,07 a R$ 1,74.

    ``indice`` aceita o número-índice já baixado (:func:`qbr.dados.ipca_indice`), e ``ipca``, a série
    433 do SGS.
    """
    d0 = _data(data)
    if d0 < INICIO_VNA_NTNB:
        raise ValueError("o VNA da NTN-B começa em 15/07/2000")
    ini, prox = _dia15(d0)
    if indice is None:
        from .dados import ipca_indice

        indice = ipca_indice()
    idx = _por_mes(indice)
    base, ate = pd.Period("2000-06", "M"), pd.Period(ini, "M") - 1
    if ate not in idx.index:
        raise ValueError(f"falta o número-índice do IPCA de {ate}")
    with localcontext() as c:
        c.prec = _PRECISAO
        v15 = _tr(1000 * Decimal(repr(float(idx[ate]))) / Decimal(repr(float(idx[base]))), 6)
        if d0 == ini:
            return float(v15)
        p = _ipca_do_mes(pd.Period(ini, "M"), d0, projecao, ipca)
        expoente = Decimal((d0 - ini).days) / Decimal((prox - ini).days)
        return float(_tr(v15 * (1 + _dec(p) / 100) ** expoente, 6))


def vnas_ntnb(inicio=None, fim=None, *, indice: pd.Series | None = None) -> pd.Series:
    """VNA da NTN-B em cada dia 15 de ``inicio`` a ``fim``, pela mesma regra de :func:`vna_ntnb`.

    Sem ``inicio``, começa em 15/07/2000, e sem ``fim``, vai até o último dia 15 que o número-índice
    do IPCA já publicado permite calcular. ``indice`` aceita o número-índice já baixado
    (:func:`qbr.dados.ipca_indice`).
    """
    if indice is None:
        from .dados import ipca_indice

        indice = ipca_indice()
    idx = _por_mes(indice)
    base = Decimal(repr(float(idx[pd.Period("2000-06", "M")])))
    ini = max(_data(inicio), INICIO_VNA_NTNB) if inicio is not None else INICIO_VNA_NTNB
    ultimo = (idx.index.max() + 1).to_timestamp().date().replace(day=15)
    fim_ = min(_data(fim), ultimo) if fim is not None else ultimo
    datas, valores = [], []
    with localcontext() as c:
        c.prec = _PRECISAO
        for mes in pd.period_range(pd.Period(ini, "M"), pd.Period(fim_, "M"), freq="M"):
            d = dt.date(mes.year, mes.month, 15)
            if not ini <= d <= fim_ or (mes - 1) not in idx.index:
                continue
            datas.append(d)
            valores.append(float(_tr(1000 * Decimal(repr(float(idx[mes - 1]))) / base, 6)))
    return pd.Series(valores, index=pd.DatetimeIndex(datas, name="data"), name="vna")


def vna_lft(data, *, selic: pd.Series | None = None) -> float:
    """VNA da LFT em ``data``: R$ 1.000 em 01/07/2000 corrigido pela Selic de cada dia útil antes de ``data``.

    O fator acumulado é truncado na 16ª casa a cada dia, e o VNA, na 6ª. ``selic`` aceita a série 11
    do SGS já baixada (% ao dia). Se faltar a Selic de algum dia útil, a função para com erro.
    """
    d0 = _data(data)
    if d0 <= INICIO_VNA_LFT:
        return 1000.0
    if selic is None:
        from .dados import sgs

        selic = sgs(11, INICIO_VNA_LFT, d0 - dt.timedelta(days=1))
    dias = calendario.datas_uteis(INICIO_VNA_LFT, d0 - dt.timedelta(days=1))
    s = pd.Series(selic).dropna()
    s = s[~s.index.duplicated(keep="last")].reindex(dias)
    if s.isna().any():
        falta = s.index[s.isna()]
        raise ValueError(f"falta a Selic de {len(falta)} dia(s) útil(eis), a começar por {falta[0]:%d/%m/%Y}")
    with localcontext() as c:
        c.prec = _PRECISAO
        f = Decimal(1)
        for x in s.to_numpy():
            f = _tr(f * (1 + _dec(round(float(x), 6)) / 100), 16)
        return float(_tr(1000 * f, 6))


# ----------------------------------------------------------------------------- várias linhas de uma vez


def _grade_de_fluxos(cod: str, datas, vencimentos, *, vigente: bool = True) -> tuple[np.ndarray, np.ndarray]:
    """Prazos (anos de 252) e pagamentos (fração da base) de muitos títulos do mesmo tipo, linha a linha.

    Devolve duas matrizes ``linhas x fluxos``, completadas com zero, para contas vetorizadas.
    """
    ds = [_data(x) for x in datas]
    vs = [_data(x) for x in vencimentos]
    pags = [_pagamentos(cod, d, v) for d, v in zip(ds, vs)]
    n = max((len(p) for p in pags), default=0)
    T, C = np.zeros((len(pags), n)), np.zeros((len(pags), n))
    for i, (d, p) in enumerate(zip(ds, pags)):
        if not p:
            continue
        du = calendario.dias_uteis(d, [x[0] for x in p], vigente_em=d if vigente else None)
        T[i, : len(p)] = np.asarray(du) / BASE
        C[i, : len(p)] = [float(x[1]) for x in p]
    return T, C


def _taxas_vetor(T: np.ndarray, C: np.ndarray, precos: np.ndarray, chute: float = 0.06) -> np.ndarray:
    """Newton em todas as linhas de uma vez: ``sum(C / (1 + y) ** T) = preco``."""
    y = np.full(len(precos), chute)
    for _ in range(60):
        f = (1 + y)[:, None] ** (-T)
        p = (C * f).sum(1)
        d = -(C * T * f).sum(1) / (1 + y)
        passo = (p - precos) / d
        y = y - passo
        if np.nanmax(np.abs(passo), initial=0) < 1e-13:
            break
    return y


__all__ = [
    "TITULOS", "NOMES_TESOURO_DIRETO", "LTN", "NTNF", "NTNB", "NTNB_PRINCIPAL", "LFT", "RENDA", "EDUCA",
    "CUPOM_NTNF", "CUPOM_NTNB", "titulo", "fluxos", "cotacao", "pu", "taxa", "duration", "duration_modificada",
    "dv01", "convexidade", "sensibilidade", "vna_ntnb", "vnas_ntnb", "vna_lft", "DIA_DO_IPCA",
]
