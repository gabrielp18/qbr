"""Feriados nacionais e dias úteis, na base 252 em que o mercado conta prazo de DI e de título público.

Os feriados saem de regra, não de arquivo: datas fixas da lei, as móveis a partir da Páscoa
(Carnaval, Sexta-feira Santa e Corpus Christi) e o 20 de novembro a partir de 2024 (Lei 14.759/2023).
É o calendário dos dias úteis do mercado financeiro, o mesmo em que o CDI é apurado. Não é o
calendário de pregões da B3, que tem fechamentos próprios.

Vale de 2000 a 2099. Conferido em dez/2026: de 2000 a 2026, os dias com CDI na série 12 do SGS
são exatamente os dias úteis daqui, e de 2000 a 2099 os feriados batem com o calendário ANBIMA.
Antes de 2000 o mercado fechou em dias sem regra (quinta-feira santa, 24 e 31 de dezembro, dias
de eleição, planos econômicos), então as funções recusam datas fora dessa faixa.

Datas podem ser ``"2026-12-14"``, ``"14/12/2026"``, ``datetime.date``, ``pandas.Timestamp`` ou
``numpy.datetime64``, soltas ou em listas, arrays, ``Series`` e ``DatetimeIndex``. Com data solta a
resposta é um número ou um ``Timestamp``, e com lista é um array ou um ``DatetimeIndex``.
"""
from __future__ import annotations

import datetime as dt

import numpy as np
import pandas as pd

ANO_MIN, ANO_MAX = 2000, 2099
BASE = 252

_FIXOS = [(1, 1), (4, 21), (5, 1), (9, 7), (10, 12), (11, 2), (11, 15), (12, 25)]


def pascoa(ano: int) -> dt.date:
    """Domingo de Páscoa (algoritmo de Meeus para o calendário gregoriano)."""
    a, b, c = ano % 19, ano // 100, ano % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l_ = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l_) // 451
    mes = (h + l_ - 7 * m + 114) // 31
    dia = (h + l_ - 7 * m + 114) % 31 + 1
    return dt.date(ano, mes, dia)


#: Publicação da Lei 14.759/2023 no Diário Oficial, que fez do 20 de novembro feriado nacional a partir de 2024.
#: O mercado trocou de calendário no pregão seguinte, em 26/12/2023.
LEI_20_DE_NOVEMBRO = dt.date(2023, 12, 22)


def feriados(ano_inicial: int, ano_final: int | None = None, *, vigente_em=None) -> list[dt.date]:
    """Feriados nacionais de ``ano_inicial`` a ``ano_final`` (inclusive), em ordem.

    Inclui os que caem em fim de semana. O Carnaval conta segunda e terça, e a quarta de cinzas é dia útil.

    ``vigente_em`` devolve o calendário que o mercado usava naquela data: até 22/12/2023, dia em que
    a Lei 14.759 saiu, o 20 de novembro de 2024 em diante ainda era dia útil.
    """
    ano_final = ano_inicial if ano_final is None else ano_final
    com_20_11 = vigente_em is None or _uma(vigente_em).date() > LEI_20_DE_NOVEMBRO
    dias: set[dt.date] = set()
    for ano in range(ano_inicial, ano_final + 1):
        dias.update(dt.date(ano, m, d) for m, d in _FIXOS)
        if ano >= 2024 and com_20_11:
            dias.add(dt.date(ano, 11, 20))  # Dia Nacional de Zumbi e da Consciência Negra
        p = pascoa(ano)
        dias.update(p + dt.timedelta(days=x) for x in (-48, -47, -2, 60))
    return sorted(dias)


_FERIADOS = np.array(feriados(ANO_MIN, ANO_MAX), dtype="datetime64[D]")
_CAL = np.busdaycalendar(weekmask="1111100", holidays=_FERIADOS)
_CAL_ANTES_DA_LEI = np.busdaycalendar(
    weekmask="1111100",
    holidays=np.array([d for d in _FERIADOS.astype(dt.date) if not (d.month == 11 and d.day == 20)], dtype="datetime64[D]"),
)


# ----------------------------------------------------------------------------- conversão de datas


def _uma(x) -> pd.Timestamp:
    if isinstance(x, str):
        x = x.strip()
        return pd.to_datetime(x, format="%d/%m/%Y") if "/" in x else pd.Timestamp(x)
    return pd.Timestamp(x)


def _eh_escalar(x) -> bool:
    return isinstance(x, (str, dt.date, np.datetime64))  # Timestamp e datetime são date


def _conferir_faixa(arr: np.ndarray) -> None:
    if np.isnat(arr).any():
        raise ValueError("data vazia (NaT)")
    if arr.size:
        anos = arr.astype("datetime64[Y]").astype(int) + 1970
        if anos.min() < ANO_MIN or anos.max() > ANO_MAX:
            raise ValueError(f"data fora do calendário ({ANO_MIN} a {ANO_MAX})")


def _dias(x) -> tuple[np.ndarray, bool]:
    if _eh_escalar(x):
        arr = np.array([_uma(x).to_datetime64()]).astype("datetime64[D]")
        esc = True
    else:
        bruto = np.asarray(x)
        if np.issubdtype(bruto.dtype, np.datetime64):
            arr = bruto.astype("datetime64[D]")
        else:
            arr = np.array([_uma(v).to_datetime64() for v in bruto.ravel()]).astype("datetime64[D]")
        esc = False
    _conferir_faixa(arr)
    return arr, esc


def _saida_datas(arr: np.ndarray, esc: bool):
    return pd.Timestamp(arr[0]) if esc else pd.DatetimeIndex(arr.astype("datetime64[ns]"))


def _saida_numeros(arr: np.ndarray, esc: bool):
    return arr.reshape(-1)[0].item() if esc else arr


# ----------------------------------------------------------------------------- funções públicas


def eh_dia_util(data):
    """``True`` se a data é dia útil (segunda a sexta e não feriado nacional)."""
    d, esc = _dias(data)
    return _saida_numeros(np.is_busday(d, busdaycal=_CAL), esc)


def _calendario_de(vigente_em) -> np.busdaycalendar:
    if vigente_em is None or _uma(vigente_em).date() > LEI_20_DE_NOVEMBRO:
        return _CAL
    return _CAL_ANTES_DA_LEI


def dias_uteis(inicio, fim, *, vigente_em=None):
    """Dias úteis de ``inicio`` (inclusive) a ``fim`` (exclusive).

    É a contagem do mercado para o prazo de um título: de 14/12/2026 ao vencimento da LTN em
    01/01/2027 são 13 dias úteis. Se ``fim`` vem antes de ``inicio``, o número é o mesmo com sinal
    trocado: ``dias_uteis(b, a) == -dias_uteis(a, b)``.

    ``vigente_em`` conta com o calendário que o mercado usava naquela data. Para refazer o preço de
    um título em 2023, passe a data do preço: até 22/12/2023, o 20 de novembro de 2024 em diante
    ainda contava como dia útil, e a LTN de janeiro de 2026 tinha dois dias úteis a mais. O Tesouro
    Direto trocou de calendário em 26/12/2023.
    """
    a, ea = _dias(inicio)
    b, eb = _dias(fim)
    cal = _calendario_de(vigente_em)
    # o numpy conta o intervalo invertido como (fim, inicio], e aqui a contagem é simétrica
    n = np.busday_count(np.minimum(a, b), np.maximum(a, b), busdaycal=cal) * np.where(b < a, -1, 1)
    return _saida_numeros(n, ea and eb)


def prazo_em_anos(inicio, fim):
    """Prazo em anos de 252 dias úteis: ``dias_uteis(inicio, fim) / 252``."""
    return dias_uteis(inicio, fim) / BASE


def datas_uteis(inicio, fim) -> pd.DatetimeIndex:
    """Todos os dias úteis de ``inicio`` a ``fim``, os dois inclusive (como ``pandas.date_range``)."""
    a, _ = _dias(inicio)
    b, _ = _dias(fim)
    todos = np.arange(a[0], b[0] + np.timedelta64(1, "D"), dtype="datetime64[D]")
    return pd.DatetimeIndex(todos[np.is_busday(todos, busdaycal=_CAL)].astype("datetime64[ns]"))


def somar_dias_uteis(data, n):
    """O ``n``-ésimo dia útil depois de ``data`` (antes, se ``n`` for negativo).

    Conta só os dias úteis estritamente depois (ou antes) da data, então de um sábado ``n=1`` dá a
    segunda e ``n=-1`` dá a sexta. Com ``n=0``, devolve a própria data se for dia útil, senão o
    dia útil seguinte.
    """
    d, esc = _dias(data)
    k = np.asarray(n)
    if not np.issubdtype(k.dtype, np.integer):
        raise TypeError("n precisa ser inteiro")
    depois = np.busday_offset(d, k, roll="backward", busdaycal=_CAL)
    antes = np.busday_offset(d, k, roll="forward", busdaycal=_CAL)
    res = np.where(k > 0, depois, antes)
    _conferir_faixa(res)
    return _saida_datas(res.reshape(-1), esc and k.ndim == 0)


def dia_util_ou_seguinte(data):
    """A própria data se for dia útil, senão o primeiro dia útil depois dela."""
    d, esc = _dias(data)
    return _saida_datas(np.busday_offset(d, 0, roll="forward", busdaycal=_CAL), esc)


def dia_util_ou_anterior(data):
    """A própria data se for dia útil, senão o último dia útil antes dela."""
    d, esc = _dias(data)
    return _saida_datas(np.busday_offset(d, 0, roll="backward", busdaycal=_CAL), esc)


# ----------------------------------------------------------------------------- análises


def dias_uteis_por_mes(ano_inicial: int, ano_final: int | None = None, *, vigente_em=None) -> pd.DataFrame:
    """Dias úteis de cada mês, com uma linha por ano, uma coluna por mês (1 a 12) e o total do ano em ``"ano"``.

    2026 tem 249 dias úteis, e 2024 teve 253 no calendário de hoje e 254 no que valia até 22/12/2023
    (``vigente_em="2023-12-22"``). O gráfico é :func:`qbr.graficos.calendario`.
    """
    fim = ano_inicial if ano_final is None else ano_final
    if not (ANO_MIN <= ano_inicial <= fim <= ANO_MAX):
        raise ValueError(f"o calendário vale de {ANO_MIN} a {ANO_MAX}")
    cal = _calendario_de(vigente_em)
    linhas = []
    for ano in range(ano_inicial, fim + 1):
        inicios = np.array([f"{ano}-{m:02d}-01" for m in range(1, 13)], dtype="datetime64[D]")
        fins = np.r_[inicios[1:], np.datetime64(f"{ano + 1}-01-01")]
        linhas.append(np.busday_count(inicios, fins, busdaycal=cal))
    tabela = pd.DataFrame(linhas, index=pd.Index(range(ano_inicial, fim + 1), name="ano"), columns=range(1, 13))
    tabela["ano"] = tabela.sum(axis=1)
    return tabela


__all__ = [
    "ANO_MIN", "ANO_MAX", "BASE", "LEI_20_DE_NOVEMBRO", "pascoa", "feriados", "eh_dia_util", "dias_uteis", "prazo_em_anos",
    "datas_uteis", "somar_dias_uteis", "dia_util_ou_seguinte", "dia_util_ou_anterior", "dias_uteis_por_mes",
]
