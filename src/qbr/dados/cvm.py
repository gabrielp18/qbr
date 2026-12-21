"""CVM: informes de fundos do Portal de Dados Abertos (dados.cvm.gov.br), um arquivo por mês.

- :func:`informe_fidc`: Informe Mensal dos FIDCs, uma tabela por vez (I a X_7).
- :func:`carteira_fundos`: Composição e Diversificação das Aplicações (CDA), a carteira de cada fundo no
  fim do mês, um bloco por vez.
- :func:`informe_diario`: cota, patrimônio, captação e resgate de cada fundo, dia a dia.
- :func:`cadastro_fundos`: o cadastro de fundos e classes depois da Resolução CVM 175.

O portal guarda os meses recentes em arquivos mensais e os anos antigos num arquivo por ano, na pasta
``HIST``. As funções procuram o mês primeiro e, se ele não estiver lá, o ano. Os dados da CVM são abertos
e podem ser baixados por programa.
"""
from __future__ import annotations

import datetime as dt
import io
import re
import time
import zipfile

import pandas as pd

from .. import _cache
from .._rede import ErroDeDados, obter
from ..calendario import _uma

CVM_URL = "https://dados.cvm.gov.br/dados"
VALIDADE_HORAS = 24.0
#: Dias depois do fim do mês a partir dos quais o arquivo do mês fica no cache para sempre. A CVM aceita
#: reenvio de informe e libera as carteiras em sigilo depois de até 90 dias, e o arquivo muda até lá.
DIAS_ATE_FECHAR = 180
#: Intervalo entre dois downloads seguidos do portal, em segundos, como pede o robots.txt da CVM.
INTERVALO = 10.0
_ultimo_download = 0.0

# pasta no portal e prefixo dos arquivos de cada conjunto
_CONJUNTOS = {
    "fidc": ("FIDC/DOC/INF_MENSAL/DADOS", "inf_mensal_fidc"),
    "cda": ("FI/DOC/CDA/DADOS", "cda_fi"),
    "diario": ("FI/DOC/INF_DIARIO/DADOS", "inf_diario_fi"),
}

# colunas que se repetem em todos os informes, com nome em português
_CHAVES = {
    "TP_FUNDO_CLASSE": "tipo",
    "TP_FUNDO": "tipo",
    "CNPJ_FUNDO_CLASSE": "cnpj",
    "CNPJ_FUNDO": "cnpj",
    "DENOM_SOCIAL": "nome",
    "DT_COMPTC": "data",
    "ID_SUBCLASSE": "subclasse",
}

#: Tabelas do Informe Mensal dos FIDCs que :func:`informe_fidc` lê, pelo nome que a CVM dá a cada arquivo.
TABELAS_FIDC = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "X_1", "X_1_1", "X_2", "X_3", "X_4",
                "X_5", "X_6", "X_7")


def _validade(aaaamm: str, validade_horas: float | None) -> float | None:
    fim = pd.Period(f"{aaaamm[:4]}-{aaaamm[4:]}", "M").end_time.date()
    return None if dt.date.today() > fim + dt.timedelta(days=DIAS_ATE_FECHAR) else validade_horas


def _baixar_zip(url: str, chave: str, validade: float | None, cache: bool) -> zipfile.ZipFile | None:
    global _ultimo_download
    bruto = _cache.ler_bytes(chave, ".zip", validade) if cache else None
    if bruto is None:
        espera = _ultimo_download + INTERVALO - time.monotonic()
        if espera > 0:
            time.sleep(espera)
        try:
            r = obter(url, vazio_em_404=True, timeout=600)
        finally:
            _ultimo_download = time.monotonic()
        if r is None:
            return None
        bruto = r.content
        if not bruto.startswith(b"PK"):
            raise ErroDeDados(f"CVM: {url} não é um ZIP ({bruto[:80]!r})")
        if cache:
            _cache.gravar_bytes(chave, ".zip", bruto)
    return zipfile.ZipFile(io.BytesIO(bruto))


def _zip_do_mes(conjunto: str, aaaamm: str, cache: bool, validade_horas: float | None) -> zipfile.ZipFile | None:
    """O ZIP mensal ou, se o mês já foi para o histórico, o ZIP do ano. ``None`` se a CVM não tem o mês."""
    pasta, prefixo = _CONJUNTOS[conjunto]
    validade = _validade(aaaamm, validade_horas)
    mensal = (f"{CVM_URL}/{pasta}/{prefixo}_{aaaamm}.zip", f"cvm_{prefixo}_{aaaamm}")
    anual = (f"{CVM_URL}/{pasta}/HIST/{prefixo}_{aaaamm[:4]}.zip", f"cvm_{prefixo}_{aaaamm[:4]}")
    if cache:  # o que já estiver no cache, mensal ou anual, serve sem ir à rede
        for _, chave in (mensal, anual):
            bruto = _cache.ler_bytes(chave, ".zip", validade)
            if bruto is not None:
                z = zipfile.ZipFile(io.BytesIO(bruto))
                if any(aaaamm in n for n in z.namelist()):
                    return z
    z = _baixar_zip(*mensal, validade, cache)
    if z is None:
        z = _baixar_zip(*anual, validade, cache)
    if z is None or not any(aaaamm in n for n in z.namelist()):
        return None
    return z


def _texto(z: zipfile.ZipFile, nome: str) -> str:
    """O CSV como texto. Uma denominação social com ``;`` no meio quebra a linha em colunas a mais: as partes
    voltam a ser um campo só, com vírgula no lugar do ``;``."""
    texto = z.read(nome).decode("latin1")
    linhas = texto.split("\n")
    cab = linhas[0].rstrip("\r").split(";")
    n = len(cab) - 1
    if not any(linha.count(";") > n for linha in linhas[1:]):
        return texto
    i = cab.index("DENOM_SOCIAL") if "DENOM_SOCIAL" in cab else None
    for k, linha in enumerate(linhas[1:], start=1):
        extra = linha.count(";") - n
        if extra > 0 and i is not None:
            c = linha.split(";")
            linhas[k] = ";".join(c[:i] + [",".join(c[i:i + 1 + extra])] + c[i + 1 + extra:])
    return "\n".join(linhas)


def _ler_csv(z: zipfile.ZipFile, nome: str) -> pd.DataFrame:
    d = pd.read_csv(io.StringIO(_texto(z, nome)), sep=";", dtype=str, keep_default_na=False, na_values=[""],
                    quoting=3, on_bad_lines="skip")
    return _padronizar(d)


def _padronizar(d: pd.DataFrame) -> pd.DataFrame:
    """Nomes das chaves em português, CNPJ só com os 14 dígitos, datas e números como números."""
    d = d.rename(columns={c: n for c, n in _CHAVES.items() if c in d.columns})
    d = d.loc[:, ~d.columns.duplicated()]
    for c in d.columns:
        if c == "cnpj" or "CNPJ" in c:
            d[c] = d[c].str.replace(r"\D", "", regex=True)
        elif c == "data" or c.startswith("DT_"):
            d[c] = pd.to_datetime(d[c], errors="coerce")
        elif re.match(r"^(TAB_.*_(VL|PR|QT|NR)_|VL_|QT_|NR_|PR_)", c) or c in ("CAPTC_DIA", "RESG_DIA"):
            d[c] = pd.to_numeric(d[c], errors="coerce")
    return d


def _meses(inicio, fim) -> list[str]:
    ini = _uma(inicio)
    fim_ = ini if fim is None else _uma(fim)
    if fim_ < ini:
        raise ValueError("fim antes do início")
    return [m.strftime("%Y%m") for m in pd.period_range(ini.to_period("M"), fim_.to_period("M"), freq="M")]


def informe_fidc(
    inicio,
    fim=None,
    *,
    tabela: str = "I",
    cache: bool = True,
    validade_horas: float | None = VALIDADE_HORAS,
) -> pd.DataFrame:
    """Uma tabela do Informe Mensal dos FIDCs, com uma linha por fundo (ou classe) e mês, de 2013 em diante.

    ``inicio`` e ``fim`` dizem os meses (só ``inicio`` traz um mês). ``tabela`` é uma de
    :data:`TABELAS_FIDC`. As que mais se usam:

    - ``"I"``: ativo, carteira, direitos creditórios a vencer e vencidos, provisão e os maiores cedentes.
    - ``"II"``: a carteira por segmento (industrial, comercial, financeiro, setor público...).
    - ``"IV"``: patrimônio líquido no fim do mês e médio.
    - ``"X_2"``: quantidade e valor da cota de cada classe ou série (sênior, mezanino, subordinada).
    - ``"X_3"``: rentabilidade no mês de cada classe ou série, em %.

    As colunas que se repetem saem em português (``tipo``, ``cnpj`` só com dígitos, ``nome``, ``data``) e as
    demais com o nome da CVM, como ``TAB_I2A21_VL_TOTAL_PARCELA_INAD``, documentado no dicionário de dados do
    portal. Valores em reais e percentuais em %, como no arquivo.

    Para os indicadores já calculados por fundo e mês, use :func:`qbr.credito.painel_fidc`.
    """
    tab = str(tabela).upper()
    if tab not in TABELAS_FIDC:
        raise ValueError(f"tabela {tabela!r}: use uma de {', '.join(TABELAS_FIDC)}")
    partes = []
    for aaaamm in _meses(inicio, fim):
        z = _zip_do_mes("fidc", aaaamm, cache, validade_horas)
        nome = f"inf_mensal_fidc_tab_{tab}_{aaaamm}.csv"
        if z is not None and nome in z.namelist():
            partes.append(_ler_csv(z, nome))
    if not partes:
        return pd.DataFrame(columns=["tipo", "cnpj", "nome", "data"])
    return pd.concat(partes, ignore_index=True)


#: Blocos da CDA que :func:`carteira_fundos` lê, com o tipo de ativo de cada um.
BLOCOS_CDA = {
    1: "títulos públicos do Selic",
    2: "cotas de fundos",
    3: "swaps",
    4: "ações, debêntures e outros valores mobiliários",
    5: "depósitos a prazo e outros títulos de instituição financeira",
    6: "títulos do agronegócio e de crédito privado",
    7: "investimentos no exterior",
    8: "demais ativos",
}


def carteira_fundos(
    mes,
    *,
    bloco: int | str = 4,
    cache: bool = True,
    validade_horas: float | None = VALIDADE_HORAS,
) -> pd.DataFrame:
    """A carteira de todos os fundos no fim de um mês, pela CDA, um bloco de ativos por vez (2005 em diante).

    ``bloco`` é um número de 1 a 8 (ver :data:`BLOCOS_CDA`) ou ``"PL"``, que traz o patrimônio líquido de
    cada fundo no mês. O bloco 4 tem as debêntures (``TP_APLIC == "Debêntures"``), com a quantidade
    (``QT_POS_FINAL``), o valor de mercado (``VL_MERC_POS_FINAL``), o código (``CD_ATIVO``) e o ISIN
    (``CD_ISIN``) de cada posição. O fundo pode pedir sigilo da carteira por até 90 dias, e as posições
    em sigilo ficam fora do arquivo do mês.

    Para o preço que os fundos dão a cada debênture, use :func:`qbr.credito.precos_cda`.
    """
    aaaamm = _uma(mes).strftime("%Y%m")
    alvo = "PL" if str(bloco).upper() == "PL" else f"BLC_{int(bloco)}"
    if alvo != "PL" and int(bloco) not in BLOCOS_CDA:
        raise ValueError("bloco: use um número de 1 a 8 ou 'PL'")
    z = _zip_do_mes("cda", aaaamm, cache, validade_horas)
    if z is None:
        raise ErroDeDados(f"CVM: a CDA de {aaaamm[4:]}/{aaaamm[:4]} ainda não foi publicada")
    nomes = [n for n in z.namelist() if re.fullmatch(rf"cda_fi_{alvo}_{aaaamm}\.csv", n)]
    if not nomes:
        raise ErroDeDados(f"CVM: o arquivo da CDA de {aaaamm} não tem o bloco {bloco}")
    return _ler_csv(z, nomes[0])


def informe_diario(
    inicio,
    fim=None,
    *,
    cnpj: str | list[str] | None = None,
    cache: bool = True,
    validade_horas: float | None = VALIDADE_HORAS,
) -> pd.DataFrame:
    """Cota, patrimônio, captação, resgate e número de cotistas de cada fundo, dia a dia (2000 em diante).

    Colunas: ``tipo``, ``cnpj``, ``subclasse``, ``data``, ``VL_TOTAL`` (carteira), ``VL_QUOTA`` (cota),
    ``VL_PATRIM_LIQ``, ``CAPTC_DIA``, ``RESG_DIA`` e ``NR_COTST``. ``cnpj`` (com ou sem pontuação, um ou
    vários) filtra os fundos, o que poupa memória: o arquivo de um mês tem perto de 50 MB descompactado.

    A rentabilidade sai da cota: ``d["VL_QUOTA"].pct_change()`` por fundo, e
    :func:`qbr.juros.percentual_do_cdi` diz quanto ela foi do CDI no período.
    """
    filtro = None
    if cnpj is not None:
        filtro = {re.sub(r"\D", "", c) for c in ([cnpj] if isinstance(cnpj, str) else cnpj)}
    ini, fim_ = _uma(inicio), (_uma(fim) if fim is not None else None)
    partes = []
    for aaaamm in _meses(inicio, fim):
        z = _zip_do_mes("diario", aaaamm, cache, validade_horas)
        if z is None:
            continue
        for nome in [n for n in z.namelist() if re.fullmatch(rf"inf_diario_fi_{aaaamm}\.csv", n)]:
            d = pd.read_csv(io.BytesIO(z.read(nome)), sep=";", encoding="latin1", dtype=str, keep_default_na=False,
                            na_values=[""])
            d = d.rename(columns={c: n for c, n in _CHAVES.items() if c in d.columns})
            d["cnpj"] = d["cnpj"].str.replace(r"\D", "", regex=True)
            if filtro is not None:
                d = d[d["cnpj"].isin(filtro)]
            partes.append(_padronizar(d))
    if not partes:
        return pd.DataFrame(columns=["tipo", "cnpj", "subclasse", "data", "VL_TOTAL", "VL_QUOTA", "VL_PATRIM_LIQ",
                                     "CAPTC_DIA", "RESG_DIA", "NR_COTST"])
    d = pd.concat(partes, ignore_index=True)
    d = d[d["data"] >= ini] if fim is None else d[(d["data"] >= ini) & (d["data"] <= fim_)]
    if fim is None:  # só o início: o mês inteiro dele
        d = d[d["data"].dt.to_period("M") == ini.to_period("M")]
    return d.sort_values(["cnpj", "data"], kind="stable").reset_index(drop=True)


CADASTRO_URL = f"{CVM_URL}/FI/CAD/DADOS/registro_fundo_classe.zip"


def cadastro_fundos(
    *,
    nivel: str = "classe",
    cache: bool = True,
    validade_horas: float | None = VALIDADE_HORAS,
) -> pd.DataFrame:
    """O cadastro de fundos da CVM no formato da Resolução 175, atualizado todo dia.

    ``nivel="classe"`` (padrão) traz uma linha por classe de cotas, com tipo (``Tipo_Classe``), situação,
    classificação, público-alvo, patrimônio, auditor e custodiante. ``"fundo"`` traz uma linha por fundo,
    com administrador e gestor, e ``"subclasse"``, uma por subclasse. Os CNPJs saem só com os dígitos. A
    classe se liga ao fundo por ``ID_Registro_Fundo``.
    """
    arquivos = {"classe": "registro_classe.csv", "fundo": "registro_fundo.csv", "subclasse": "registro_subclasse.csv"}
    if nivel not in arquivos:
        raise ValueError("nivel: use 'classe', 'fundo' ou 'subclasse'")
    z = _baixar_zip(CADASTRO_URL, "cvm_registro_fundo_classe", validade_horas, cache)
    if z is None:
        raise ErroDeDados("CVM: o cadastro de fundos não está disponível")
    d = pd.read_csv(io.BytesIO(z.read(arquivos[nivel])), sep=";", encoding="latin1", dtype=str, keep_default_na=False,
                    na_values=[""])
    for c in d.columns:
        if c.startswith(("CNPJ", "CPF_CNPJ")):
            d[c] = d[c].str.replace(r"\D", "", regex=True)
        elif c.startswith("Data"):
            d[c] = pd.to_datetime(d[c], errors="coerce")
        elif c == "Patrimonio_Liquido":
            d[c] = pd.to_numeric(d[c], errors="coerce")
    return d


__all__ = ["informe_fidc", "carteira_fundos", "informe_diario", "cadastro_fundos", "TABELAS_FIDC", "BLOCOS_CDA"]
