"""Banco Central: IF.data, os relatórios trimestrais de cada instituição financeira (dado aberto, API Olinda)."""
from __future__ import annotations

import datetime as dt

import pandas as pd

from .. import _cache
from .._rede import ErroDeDados, obter_json
from ..calendario import _uma

IFDATA_URL = "https://olinda.bcb.gov.br/olinda/servico/IFDATA/versao/v1/odata"
VALIDADE_HORAS = 24.0

#: Relatórios do IF.data, pelo número que a API usa.
RELATORIOS_IFDATA = {
    1: "Resumo",
    2: "Ativo",
    3: "Passivo",
    4: "Demonstração de Resultado",
    5: "Informações de Capital",
    6: "Segmentação",
    7: "Carteira de crédito ativa por indexador",
    9: "Carteira de crédito ativa por região geográfica",
    10: "Carteira de crédito ativa: quantidade de clientes e de operações",
    11: "Carteira de crédito ativa de pessoa física por modalidade e prazo",
    12: "Carteira de crédito ativa de pessoa jurídica por atividade econômica (CNAE)",
    13: "Carteira de crédito ativa de pessoa jurídica por modalidade e prazo",
    14: "Carteira de crédito ativa de pessoa jurídica por porte do tomador",
    16: "Carteira de crédito ativa por carteira de instrumentos financeiros",
}

#: Tipos de instituição do IF.data.
TIPOS_IFDATA = {
    1: "conglomerados prudenciais e instituições independentes",
    2: "conglomerados financeiros e instituições independentes",
    3: "instituições individuais",
}


def _ano_mes(data_base) -> str:
    d = _uma(data_base)
    if d.month not in (3, 6, 9, 12):
        raise ValueError("o IF.data é trimestral: use uma data-base de março, junho, setembro ou dezembro")
    return d.strftime("%Y%m")


def _validade(anomes: str, validade_horas: float | None) -> float | None:
    fim = pd.Period(f"{anomes[:4]}-{anomes[4:]}", "M").end_time.date()
    return None if dt.date.today() > fim + dt.timedelta(days=400) else validade_horas


def _consulta(funcao: str, parametros: dict, chave: str, validade: float | None, cache: bool) -> list:
    js = _cache.ler(chave, validade) if cache else None
    if js is None:
        assinatura = ",".join(f"{k}=@{k}" for k in parametros)
        valores = {f"@{k}": v for k, v in parametros.items()}
        r = obter_json(f"{IFDATA_URL}/{funcao}({assinatura})", {**valores, "$format": "json"}, timeout=300)
        if not isinstance(r, dict) or "value" not in r:
            raise ErroDeDados(f"IF.data: resposta inesperada {str(r)[:160]}")
        js = r["value"]
        if js and cache:
            _cache.gravar(chave, js)
    return js


def ifdata_cadastro(
    data_base,
    *,
    cache: bool = True,
    validade_horas: float | None = VALIDADE_HORAS,
) -> pd.DataFrame:
    """As instituições que entregaram o IF.data na data-base, com nome, segmento, tipo de controle e conglomerado.

    Colunas principais: ``codigo`` (o ``CodInst`` do IF.data), ``nome``, ``segmento`` (``SegmentoTb``, como
    ``"Banco Múltiplo"``), ``segmento_prudencial`` (``Sr``, de S1 a S5), ``conglomerado_prudencial``,
    ``conglomerado_financeiro``, ``cnpj_lider``, ``uf``, ``municipio`` e ``situacao``.
    """
    anomes = _ano_mes(data_base)
    js = _consulta("IfDataCadastro", {"AnoMes": int(anomes)}, f"ifdata_cadastro_{anomes}",
                   _validade(anomes, validade_horas), cache)
    d = pd.DataFrame(js)
    if d.empty:
        raise ErroDeDados(f"IF.data: a data-base {anomes[4:]}/{anomes[:4]} ainda não foi publicada")
    return d.rename(columns={
        "CodInst": "codigo", "NomeInstituicao": "nome", "SegmentoTb": "segmento", "Sr": "segmento_prudencial",
        "CodConglomeradoPrudencial": "conglomerado_prudencial", "CodConglomeradoFinanceiro": "conglomerado_financeiro",
        "CnpjInstituicaoLider": "cnpj_lider", "Uf": "uf", "Municipio": "municipio", "Situacao": "situacao",
        "Data": "data_base", "Tcb": "tcb", "Td": "td", "Tc": "tc", "Atividade": "atividade",
        "DataInicioAtividade": "inicio_atividade",
    })


def _nomes(cad: pd.DataFrame) -> pd.Series:
    """Nome de cada código: o da instituição e, para um conglomerado (``C00...``), o da instituição líder."""
    nomes = cad.set_index("codigo")["nome"]
    lider = cad[cad["codigo"] == cad["cnpj_lider"]]
    conglomerados = pd.concat([lider.set_index("conglomerado_prudencial")["nome"],
                               lider.set_index("conglomerado_financeiro")["nome"]])
    todos = pd.concat([nomes, conglomerados[conglomerados.index.notna()]])
    return todos[~todos.index.duplicated()]


def ifdata(
    data_base,
    relatorio: int = 1,
    *,
    tipo: int = 1,
    cache: bool = True,
    validade_horas: float | None = VALIDADE_HORAS,
) -> pd.DataFrame:
    """Um relatório do IF.data numa data-base, com uma linha por instituição e coluna do relatório.

    ``relatorio`` é o número do relatório (ver :data:`RELATORIOS_IFDATA`): 1 é o resumo, com ativo total,
    carteira de crédito, captações, patrimônio líquido, lucro líquido e índice de Basileia. ``tipo`` diz o
    nível (ver :data:`TIPOS_IFDATA`): 1, o padrão, traz os conglomerados prudenciais e as instituições
    independentes, que é como o Banco Central compara os bancos. Os relatórios de carteira de crédito só
    saem nesse nível.

    Colunas: ``codigo``, ``nome``, ``data_base``, ``relatorio``, ``grupo``, ``conta``, ``coluna`` e ``saldo``
    (em reais, exceto os índices, que vêm em fração). Para uma tabela com uma
    linha por instituição: ``d.pivot_table(index="nome", columns="coluna", values="saldo")``.
    """
    if relatorio not in RELATORIOS_IFDATA:
        raise ValueError(f"relatorio {relatorio}: use um de {sorted(RELATORIOS_IFDATA)}")
    if tipo not in TIPOS_IFDATA:
        raise ValueError(f"tipo {tipo}: use 1, 2 ou 3")
    anomes = _ano_mes(data_base)
    validade = _validade(anomes, validade_horas)
    js = _consulta("IfDataValores", {"AnoMes": int(anomes), "TipoInstituicao": tipo, "Relatorio": f"'{relatorio}'"},
                   f"ifdata_{anomes}_{tipo}_{relatorio}", validade, cache)
    if not js:
        raise ErroDeDados(f"IF.data: sem dado do relatório {relatorio}, tipo {tipo}, em {anomes[4:]}/{anomes[:4]}")
    d = pd.DataFrame(js).rename(columns={"CodInst": "codigo", "Grupo": "grupo", "Conta": "conta",
                                         "NomeColuna": "coluna", "Saldo": "saldo"})
    d["coluna"] = d["coluna"].str.replace(r"\s+", " ", regex=True).str.strip()
    d["nome"] = d["codigo"].map(_nomes(ifdata_cadastro(data_base, cache=cache, validade_horas=validade_horas)))
    d["data_base"] = pd.Period(f"{anomes[:4]}-{anomes[4:]}", "M").end_time.normalize()
    d["relatorio"] = relatorio
    return d[["codigo", "nome", "data_base", "relatorio", "grupo", "conta", "coluna", "saldo"]]


__all__ = ["ifdata", "ifdata_cadastro", "RELATORIOS_IFDATA", "TIPOS_IFDATA"]
