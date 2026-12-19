"""Banco Central do Brasil: séries do SGS, expectativas do Focus e cotações PTAX.

As três fontes são abertas. As respostas brutas ficam no cache em disco (ver ``qbr.dados``)
e valem por ``validade_horas`` (12 h por padrão).
"""
from __future__ import annotations

import datetime as dt
import hashlib
import time
from urllib.parse import quote

import pandas as pd

from .. import _cache
from .._rede import ErroDeDados, obter_json
from ..calendario import _uma

SGS_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{}/dados"
OLINDA_FOCUS = "https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata"
OLINDA_PTAX = "https://olinda.bcb.gov.br/olinda/servico/PTAX/versao/v1/odata"

VALIDADE_HORAS = 12.0
INICIO_SGS = dt.date(1980, 1, 1)
INICIO_PTAX = dt.date(1994, 7, 1)  # Plano Real

#: Apelidos das séries do SGS mais usadas. ``sgs("cdi")`` é o mesmo que ``sgs(12)``.
SERIES: dict[str, int] = {
    "cdi": 12,  # CDI, % ao dia útil
    "cdi_ao_ano": 4389,  # CDI anualizado na base 252, % ao ano
    "cdi_no_mes": 4391,  # CDI acumulado no mês, % (o mês corrente vem parcial)
    "selic": 11,  # Selic efetiva, % ao dia útil
    "selic_ao_ano": 1178,  # Selic efetiva anualizada na base 252, % ao ano
    "selic_no_mes": 4390,  # Selic acumulada no mês, % (o mês corrente vem parcial)
    "selic_meta": 432,  # meta da Selic definida pelo Copom, % ao ano
    "ipca": 433,  # IPCA, % no mês
    "ipca_12m": 13522,  # IPCA acumulado em 12 meses, %
    "igpm": 189,  # IGP-M, % no mês
    "ptax_venda": 1,  # dólar PTAX, venda, R$
    "ptax_compra": 10813,  # dólar PTAX, compra, R$
}


def _data(x) -> dt.date:
    return _uma(x).date()


def _codigo(serie: int | str) -> int:
    if isinstance(serie, str) and not serie.isdigit():
        try:
            return SERIES[serie]
        except KeyError:
            raise ValueError(f"série '{serie}' sem apelido. Use o código do SGS ou um de {sorted(SERIES)}") from None
    return int(serie)


def _decadas(ini: dt.date, fim: dt.date) -> range:
    return range(ini.year // 10 * 10, fim.year // 10 * 10 + 1, 10)


def _por_decada(chave: str, ini: dt.date, fim: dt.date, baixar, cache: bool, validade_horas: float | None) -> list:
    """Junta as linhas de cada década de ``ini`` a ``fim``, do cache ou baixando a década inteira.

    Cada década guarda a hora em que foi baixada e vence sozinha. Baixar por década deixa todo pedido
    com no máximo 10 anos, o limite do SGS para séries diárias (acima disso ele responde 406).
    """
    guardado = (_cache.ler(chave, None) or {}) if cache else {}
    agora, hoje = time.time(), dt.date.today()
    linhas, mudou = [], False
    for d0 in _decadas(ini, fim):
        reg = guardado.get(str(d0))
        if reg is not None and (validade_horas is None or agora - reg["t"] < validade_horas * 3600):
            linhas += reg["linhas"]
            continue
        a, b = dt.date(d0, 1, 1), min(dt.date(d0 + 9, 12, 31), hoje)
        novas = baixar(a, b)
        guardado[str(d0)] = {"t": agora, "linhas": novas}
        linhas += novas
        mudou = True
    if cache and mudou:
        _cache.gravar(chave, guardado)
    return linhas


# ----------------------------------------------------------------------------- SGS


def sgs(
    serie: int | str,
    inicio=None,
    fim=None,
    *,
    cache: bool = True,
    validade_horas: float | None = VALIDADE_HORAS,
) -> pd.Series:
    """Série do SGS, com os valores como o Banco Central publica (CDI em % ao dia, IPCA em % no mês).

    ``serie`` é o código (``12``) ou um apelido de :data:`SERIES` (``"cdi"``). Sem ``inicio``, vem
    desde 1980, e para séries mais antigas é preciso passar ``inicio``. ``fim`` passa a ser hoje se
    for omitido ou estiver no futuro.

    O que a função já resolve:

    - O SGS recusa pedido de mais de 10 anos em série diária (HTTP 406), então o pedido sai em décadas.
    - Janela sem dado volta 404, e aqui o resultado é uma série vazia.
    - A meta da Selic (432) vem preenchida até a próxima reunião do Copom quando se pede o fim da
      série, e aqui nada passa de ``fim``.
    - Datas repetidas ficam com o último valor publicado.
    """
    codigo = _codigo(serie)
    hoje = dt.date.today()
    ini = INICIO_SGS if inicio is None else _data(inicio)
    fim_ = hoje if fim is None else min(_data(fim), hoje)
    nome = serie if isinstance(serie, str) and not serie.isdigit() else f"sgs_{codigo}"
    vazia = pd.Series(dtype=float, index=pd.DatetimeIndex([], name="data"), name=nome)
    if ini > fim_:
        return vazia

    def baixar(a: dt.date, b: dt.date) -> list:
        js = obter_json(
            SGS_URL.format(codigo),
            {"formato": "json", "dataInicial": a.strftime("%d/%m/%Y"), "dataFinal": b.strftime("%d/%m/%Y")},
            vazio_em_404=True,
        )
        if js is None:
            return []
        if not isinstance(js, list):
            raise ErroDeDados(f"SGS {codigo}: resposta inesperada {str(js)[:160]}")
        return js

    linhas = _por_decada(f"sgs_{codigo}", ini, fim_, baixar, cache, validade_horas)
    if not linhas:
        return vazia
    d = pd.DataFrame(linhas)
    idx = pd.DatetimeIndex(pd.to_datetime(d["data"], format="%d/%m/%Y"), name="data")
    s = pd.Series(pd.to_numeric(d["valor"], errors="coerce").to_numpy(), index=idx, name=nome)
    s = s[~s.index.duplicated(keep="last")].sort_index().dropna()
    return s.loc[pd.Timestamp(ini) : pd.Timestamp(fim_)]


# ----------------------------------------------------------------------------- Focus

_FOCUS = {
    # frequência: (recurso no Olinda, colunas que identificam uma linha, para ordenar as páginas)
    "anual": ("ExpectativasMercadoAnuais", "Data,DataReferencia,IndicadorDetalhe,baseCalculo"),
    "mensal": ("ExpectativaMercadoMensais", "Data,DataReferencia,baseCalculo"),  # singular na API
    "trimestral": ("ExpectativasMercadoTrimestrais", "Data,DataReferencia,baseCalculo"),
    "12meses": ("ExpectativasMercadoInflacao12Meses", "Data,Suavizada,baseCalculo"),
    "24meses": ("ExpectativasMercadoInflacao24Meses", "Data,Suavizada,baseCalculo"),
    "selic": ("ExpectativasMercadoSelic", "Data,Reuniao,baseCalculo"),
}

_COLUNAS_FOCUS = {
    "Indicador": "indicador",
    "IndicadorDetalhe": "detalhe",
    "Data": "data",
    "DataReferencia": "referencia",
    "Reuniao": "reuniao",
    "Suavizada": "suavizada",
    "Media": "media",
    "Mediana": "mediana",
    "DesvioPadrao": "desvio_padrao",
    "Minimo": "minimo",
    "Maximo": "maximo",
    "numeroRespondentes": "respondentes",
    "baseCalculo": "base_calculo",
}


def _olinda_tudo(base: str, filtro: str, ordem: str, passo: int = 20000) -> list[dict]:
    saida, pulo = [], 0
    while True:
        url = (
            f"{base}?$format=json&$top={passo}&$skip={pulo}"
            f"&$orderby={quote(ordem)}&$filter={quote(filtro)}"
        )
        js = obter_json(url, timeout=240)
        lote = js.get("value") if isinstance(js, dict) else None
        if lote is None:
            raise ErroDeDados(f"Olinda: resposta inesperada {str(js)[:160]}")
        saida += lote
        if len(lote) < passo:
            return saida
        pulo += passo


def focus(
    indicador: str | None = None,
    frequencia: str = "anual",
    *,
    referencia=None,
    desde=None,
    base_calculo: int | None = 0,
    suavizada: bool | None = True,
    cache: bool = True,
    validade_horas: float | None = VALIDADE_HORAS,
) -> pd.DataFrame:
    """Expectativas do boletim Focus, uma linha por data de coleta e referência.

    - ``indicador``: como o Banco Central escreve (``"IPCA"``, ``"PIB Total"``, ``"Selic"``,
      ``"Câmbio"``, ``"IGP-M"``...). Na frequência ``"selic"`` pode ficar vazio.
    - ``frequencia``: ``"anual"``, ``"mensal"``, ``"trimestral"``, ``"12meses"``, ``"24meses"`` ou
      ``"selic"`` (reunião a reunião do Copom).
    - ``referencia``: filtra o período projetado: ``2027`` no anual, ``"12/2026"`` no mensal,
      ``"4/2026"`` no trimestral, ``"R1/2027"`` na Selic por reunião.
    - ``desde``: só coletas a partir dessa data.
    - ``base_calculo``: 0 usa as projeções dos últimos 30 dias (o número do boletim), 1 usa só as
      dos últimos 5 dias úteis e ``None`` traz as duas.
    - ``suavizada``: nas inflações de 12 e 24 meses, a série suavizada (``True``) ou não.

    Colunas: ``indicador``, ``data``, ``referencia`` (ou ``reuniao``), ``media``, ``mediana``,
    ``desvio_padrao``, ``minimo``, ``maximo``, ``respondentes``, ``base_calculo``.
    """
    try:
        recurso, ordem = _FOCUS[frequencia]
    except KeyError:
        raise ValueError(f"frequência '{frequencia}' não existe. Use uma de {list(_FOCUS)}") from None
    if indicador is None:
        if frequencia != "selic":
            raise ValueError("diga o indicador, por exemplo focus('IPCA')")
        indicador = "Selic"
    filtros = [f"Indicador eq '{indicador.replace(chr(39), chr(39) * 2)}'"]
    if base_calculo is not None:
        filtros.append(f"baseCalculo eq {int(base_calculo)}")
    if frequencia in ("12meses", "24meses") and suavizada is not None:
        filtros.append(f"Suavizada eq '{'S' if suavizada else 'N'}'")
    if referencia is not None:
        filtros.append(f"{'Reuniao' if frequencia == 'selic' else 'DataReferencia'} eq '{referencia}'")
    if desde is not None:
        filtros.append(f"Data ge '{_data(desde).isoformat()}'")
    filtro = " and ".join(filtros)

    chave = "focus_" + hashlib.sha1(f"{recurso}|{filtro}".encode()).hexdigest()[:16]
    linhas = _cache.ler(chave, validade_horas) if cache else None
    if linhas is None:
        linhas = _olinda_tudo(f"{OLINDA_FOCUS}/{recurso}", filtro, ordem)
        if cache:
            _cache.gravar(chave, linhas)

    d = pd.DataFrame(linhas).rename(columns=_COLUNAS_FOCUS)
    if d.empty:
        return pd.DataFrame(columns=["indicador", "data", "mediana"])
    d = d.drop_duplicates()
    d["data"] = pd.to_datetime(d["data"])
    chaves = [c for c in ("data", "referencia", "reuniao", "detalhe", "suavizada", "base_calculo") if c in d]
    return d.sort_values(chaves, kind="stable").reset_index(drop=True)


# ----------------------------------------------------------------------------- PTAX


def ptax(
    moeda: str = "USD",
    inicio=None,
    fim=None,
    *,
    boletim: str | None = "Fechamento",
    cache: bool = True,
    validade_horas: float | None = VALIDADE_HORAS,
) -> pd.DataFrame:
    """Cotação PTAX de ``moeda`` contra o real (``"USD"``, ``"EUR"``, e a lista em :func:`moedas_ptax`).

    Com ``boletim="Fechamento"`` (padrão) vem uma linha por dia, com índice ``data`` e colunas
    ``compra`` e ``venda``. Com ``boletim=None`` vêm todos os boletins do dia (abertura,
    intermediários e fechamento), com a hora de cada um.

    Sem ``inicio``, vem desde o Plano Real (01/07/1994). Antes disso a cotação está na moeda da
    época, sem conversão.

    A PTAX de fechamento é a média de quatro consultas do Banco Central entre 10h e 13h. Por ser
    média, tem autocorrelação que a cotação de mercado não tem, e sai antes do fechamento da bolsa:
    um sinal que cruze PTAX com preço de ação precisa de um dia de defasagem.
    """
    moeda = moeda.upper()
    hoje = dt.date.today()
    ini = INICIO_PTAX if inicio is None else _data(inicio)
    fim_ = hoje if fim is None else min(_data(fim), hoje)

    def baixar(a: dt.date, b: dt.date) -> list:
        url = (
            f"{OLINDA_PTAX}/CotacaoMoedaPeriodo(moeda=@moeda,dataInicial=@dataInicial,"
            f"dataFinalCotacao=@dataFinalCotacao)?@moeda='{moeda}'&@dataInicial='{a:%m-%d-%Y}'"
            f"&@dataFinalCotacao='{b:%m-%d-%Y}'&$format=json"
            "&$select=cotacaoCompra,cotacaoVenda,dataHoraCotacao,tipoBoletim"
        )
        js = obter_json(url, timeout=240)
        lote = js.get("value") if isinstance(js, dict) else None
        if lote is None:
            raise ErroDeDados(f"PTAX {moeda}: resposta inesperada {str(js)[:160]}")
        return lote

    linhas = [] if ini > fim_ else _por_decada(f"ptax_{moeda}", ini, fim_, baixar, cache, validade_horas)
    d = pd.DataFrame(linhas, columns=["cotacaoCompra", "cotacaoVenda", "dataHoraCotacao", "tipoBoletim"])
    d = d.rename(columns={"cotacaoCompra": "compra", "cotacaoVenda": "venda", "dataHoraCotacao": "data_hora",
                          "tipoBoletim": "boletim"})
    d["data_hora"] = pd.to_datetime(d["data_hora"])
    d["data"] = d["data_hora"].dt.normalize()
    d = d[(d["data"] >= pd.Timestamp(ini)) & (d["data"] <= pd.Timestamp(fim_))]
    d = d.drop_duplicates().sort_values("data_hora", kind="stable")
    if boletim is None:
        return d[["data", "data_hora", "boletim", "compra", "venda"]].reset_index(drop=True)
    d = d[d["boletim"] == boletim].drop_duplicates("data", keep="last")
    return d.set_index(pd.DatetimeIndex(d["data"], name="data"))[["compra", "venda"]].astype(float)


def moedas_ptax(*, cache: bool = True) -> pd.DataFrame:
    """Moedas com PTAX, com ``simbolo``, ``nome`` e ``tipo`` (A é cotada em unidades por dólar, B em dólares por unidade)."""
    chave = "ptax_moedas"
    linhas = _cache.ler(chave, 24 * 30) if cache else None
    if linhas is None:
        js = obter_json(f"{OLINDA_PTAX}/Moedas?$format=json")
        linhas = js.get("value") if isinstance(js, dict) else None
        if linhas is None:
            raise ErroDeDados("PTAX: lista de moedas veio vazia")
        if cache:
            _cache.gravar(chave, linhas)
    d = pd.DataFrame(linhas).rename(columns={"simbolo": "simbolo", "nomeFormatado": "nome", "tipoMoeda": "tipo"})
    return d[["simbolo", "nome", "tipo"]].sort_values("simbolo").reset_index(drop=True)
