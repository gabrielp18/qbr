"""O painel de spreads de crédito por papel e mês: lido de um CSV seu ou sintético, para testar as contas.

O preço e a taxa de debênture, CRI e CRA vêm da ANBIMA e da B3, que proíbem coleta automatizada. Por isso a
qbr não baixa esse dado: :func:`ler_spreads` lê o arquivo que você tem, e :func:`spreads_sinteticos` gera um
painel no mesmo formato, para ver as funções rodando antes.

O formato do painel, uma linha por papel e mês:

- ``data``: o fim do mês.
- ``codigo``: o código do papel.
- ``emissor`` e ``setor``: opcionais, usados para preencher meses sem dado do papel.
- ``spread``: o spread de crédito em fração ao ano (0,0150 é 1,50%).
- ``duration``: em anos.
- ``evento``: opcional, 1 no mês em que o emissor deu default.
"""
from __future__ import annotations

import unicodedata
import warnings

import numpy as np
import pandas as pd

#: Os nomes de coluna que :func:`ler_spreads` reconhece sozinho, sem acento e em minúsculas.
SINONIMOS = {
    "data": ("data", "date", "data_referencia", "data_ref", "mes", "dt"),
    "codigo": ("codigo", "ticker", "papel", "ativo", "isin", "code"),
    "emissor": ("emissor", "issuer", "empresa", "cnpj_emissor"),
    "setor": ("setor", "sector", "segmento"),
    "spread": ("spread", "spread_credito", "spread_de_credito", "z_spread", "zspread"),
    "duration": ("duration", "duracao", "prazo_medio", "dur"),
    "evento": ("evento", "default", "evento_de_credito"),
}

OBRIGATORIAS = ("data", "codigo", "spread", "duration")


def _chave(nome) -> str:
    s = unicodedata.normalize("NFKD", str(nome)).encode("ascii", "ignore").decode()
    return s.strip().lower().replace(" ", "_").replace("-", "_").replace(".", "")


def _numero(coluna: pd.Series) -> pd.Series:
    """Lê ``1.234,56``, ``1,23`` e ``1.23`` como número."""
    if pd.api.types.is_numeric_dtype(coluna):
        return coluna.astype(float)
    texto = coluna.astype(str).str.strip().str.replace("%", "", regex=False).str.replace(" ", "", regex=False)
    virgula = texto.str.contains(",", regex=False)
    texto = texto.where(~virgula, texto.str.replace(".", "", regex=False).str.replace(",", ".", regex=False))
    return pd.to_numeric(texto.replace({"": np.nan, "nan": np.nan, "-": np.nan}), errors="coerce")


def ler_spreads(caminho, *, unidade: str = "%", duration_em: str = "anos", colunas: dict | None = None,
                sep: str | None = None, formato_data: str | None = None) -> pd.DataFrame:
    """Lê um CSV de spreads (debêntures, CRI, CRA) para o formato do painel deste módulo.

    ``caminho`` é o arquivo, ou o texto do CSV num ``io.StringIO``. O separador (vírgula, ponto e vírgula ou
    tabulação) é descoberto sozinho quando ``sep`` não vem, e os números aceitam vírgula decimal.

    - ``unidade``: como o spread está escrito, ``"%"`` (1,50 é 1,50% ao ano), ``"fracao"`` (0,015) ou
      ``"pb"`` (150).
    - ``duration_em``: ``"anos"``, ``"dias_uteis"`` (divide por 252) ou ``"dias"`` (divide por 365).
    - ``colunas``: o nome de cada coluna no seu arquivo, se não for um dos :data:`SINONIMOS`. Por exemplo,
      ``{"Taxa Spread": "spread", "Dur": "duration"}``.

    Exige ``data``, ``codigo``, ``spread`` e ``duration``. Sem ``emissor``, cada papel é o próprio emissor. A
    data pode vir como ``2025-03-10`` ou ``10/03/2025`` (ou no ``formato_data`` dado) e vai para o fim do mês.
    Um papel com mais de uma linha no mês fica com a de data mais recente.
    """
    if unidade not in ("%", "fracao", "pb"):
        raise ValueError('unidade precisa ser "%", "fracao" ou "pb"')
    if duration_em not in ("anos", "dias_uteis", "dias"):
        raise ValueError('duration_em precisa ser "anos", "dias_uteis" ou "dias"')
    kw = {} if hasattr(caminho, "read") else {"encoding": "utf-8-sig"}
    bruto = pd.read_csv(caminho, sep=sep, engine="python", dtype=str, **kw)
    renomear = {}
    pedidas = {_chave(k): v for k, v in (colunas or {}).items()}
    for c in bruto.columns:
        k = _chave(c)
        if k in pedidas:
            renomear[c] = pedidas[k]
            continue
        for padrao, nomes in SINONIMOS.items():
            if k in nomes and padrao not in renomear.values():
                renomear[c] = padrao
                break
    d = bruto.rename(columns=renomear)
    faltam = [c for c in OBRIGATORIAS if c not in d.columns]
    if faltam:
        raise ValueError(f"o arquivo não tem {faltam}: diga o nome delas em colunas={{...}}. Colunas lidas: "
                         f"{list(bruto.columns)}")
    out = pd.DataFrame({"data": _datas(d["data"], formato_data), "codigo": d["codigo"].astype(str).str.strip()})
    dia = out["data"]
    out["data"] = dia + pd.offsets.MonthEnd(0)
    out["emissor"] = d["emissor"].astype(str).str.strip() if "emissor" in d.columns else out["codigo"]
    if "setor" in d.columns:
        out["setor"] = d["setor"].astype(str).str.strip()
    s = _numero(d["spread"])
    out["spread"] = s / {"%": 100, "fracao": 1, "pb": 10_000}[unidade]
    dur = _numero(d["duration"])
    out["duration"] = dur / {"anos": 1, "dias_uteis": 252, "dias": 365}[duration_em]
    if "evento" in d.columns:
        out["evento"] = _numero(d["evento"]).fillna(0).astype(int)
    if unidade == "%" and out["spread"].abs().median() < 0.0005:
        warnings.warn("os spreads saíram abaixo de 0,05% ao ano: o arquivo não estaria em fração? "
                      'Use unidade="fracao".', stacklevel=2)
    out = out.assign(_dia=dia).dropna(subset=["data", "spread", "duration"])
    out = out.sort_values(["codigo", "_dia"], kind="mergesort").drop_duplicates(["codigo", "data"], keep="last")
    return out.drop(columns="_dia").sort_values(["codigo", "data"]).reset_index(drop=True)


def _datas(coluna: pd.Series, formato: str | None) -> pd.Series:
    """Datas de ``2025-03-10`` (ISO) ou de ``10/03/2025`` (dia primeiro), quando o formato não vem."""
    texto = coluna.astype(str).str.strip()
    if formato is not None:
        return pd.to_datetime(texto, format=formato)
    if texto.str.match(r"^\d{4}-\d{2}-\d{2}").all():
        return pd.to_datetime(texto.str[:10], format="%Y-%m-%d")
    return pd.to_datetime(texto, dayfirst=True)


def evento_a_frente(painel: pd.DataFrame, meses: int = 12) -> pd.Series:
    """1 nas linhas cujo emissor tem um evento nos ``meses`` seguintes (sem contar o próprio mês), 0 nas outras.

    É o alvo de um modelo de PD: com o spread de hoje, prever o default no próximo ano. As linhas dos últimos
    ``meses`` do painel ficam vazias, porque o futuro delas ainda não aconteceu, e também as do próprio mês do
    evento e as posteriores a ele.
    """
    if "evento" not in painel.columns:
        raise ValueError("o painel não tem a coluna evento")
    emissor = painel["emissor"] if "emissor" in painel.columns else painel["codigo"]
    mes = painel["data"].dt.year * 12 + painel["data"].dt.month
    com_evento = painel["evento"] == 1
    primeiro = mes[com_evento].groupby(emissor[com_evento]).min()
    distancia = emissor.map(primeiro) - mes
    alvo = pd.Series(0.0, index=painel.index)
    alvo[mes > mes.max() - meses] = np.nan
    alvo[distancia <= 0] = np.nan
    alvo[(distancia >= 1) & (distancia <= meses)] = 1.0
    return alvo.rename(f"evento_{meses}m")


def spreads_sinteticos(emissores: int = 120, meses: int = 84, *, elasticidade: float = 1.0,
                       inicio: str = "2019-01-31", semente: int | None = None) -> pd.DataFrame:
    """Um painel sintético de spreads, no formato de :func:`ler_spreads`, para testar as contas de crédito.

    **É dado inventado.** Serve para ver as funções rodando e para saber se elas recuperam o que foi posto
    na simulação, nunca como retrato do mercado. Cada emissor tem um nível de spread de longo prazo
    (mediana de 2% ao ano), um setor entre seis e de um a três papéis, cada um com um prêmio de contrato
    próprio. Os papéis vencem e são trocados por papéis novos do mesmo emissor. Todo mês o spread de cada
    papel anda assim::

        s(t) = s(t−1) + s(t−1) ** β × 0,02 ** (1 − β) × u(t)

    com ``β = elasticidade`` e ``u`` a soma de uma volta ao nível de longo prazo do papel, um fator de mercado
    com caudas grossas, um do setor, um do emissor e um pequeno do próprio papel. Com ``β = 1`` (padrão), a
    variação é proporcional ao spread, que é a hipótese do DTS (Ben Dor e outros, 2007). Com ``β = 0``, ela
    tem o mesmo tamanho em todos.

    O emissor dá default com a metade da PD neutra ao risco de um ano que o spread embute com recuperação de
    40%, ``(1 − (1 + s) ** −1) / 0,6``, porque a PD observada fica abaixo da neutra. A conta usa a média
    geométrica dos spreads dos papéis do emissor. No mês do default o spread salta e o evento vale 1, e depois disso os papéis dele saem do painel.

    ``attrs`` marca ``sintetico=True`` e guarda os parâmetros.
    """
    rng = np.random.default_rng(semente)
    setores = ("energia", "saneamento", "transporte", "varejo", "financeiro", "telecom")
    datas = pd.date_range(pd.Timestamp(inicio) + pd.offsets.MonthEnd(0), periods=int(meses), freq="ME")
    s_ref, kappa = 0.02, 0.08
    sig_m, sig_set, sig_e, sig_p = 0.05, 0.035, 0.07, 0.02
    setor_de = rng.integers(0, len(setores), emissores)
    nivel_setor = rng.normal(0, 0.25, len(setores))
    mu = np.log(s_ref) + nivel_setor[setor_de] + rng.normal(0, 0.5, emissores)
    desvio_inicial = rng.normal(0, 0.2, emissores)
    vivo = np.ones(emissores, dtype=bool)

    def novo_papel(i, serie, duration, desvio):
        contrato = rng.normal(0, 0.10)
        return {"serie": serie, "duration": duration, "media": mu[i] + contrato,
                "spread": float(np.exp(mu[i] + contrato + desvio))}

    papeis = [[novo_papel(i, k, rng.uniform(1.5, 6.0), desvio_inicial[i]) for k in range(rng.integers(1, 4))]
              for i in range(emissores)]
    linhas = []
    for data in datas:
        f = rng.standard_t(4) / np.sqrt(2.0)
        g = rng.normal(0, 1, len(setores))
        e = rng.normal(0, 1, emissores)
        for i in np.flatnonzero(vivo):
            choque = sig_m * f + sig_set * g[setor_de[i]] + sig_e * e[i]
            for p in papeis[i]:
                u = kappa * (p["media"] - np.log(p["spread"])) + choque + sig_p * rng.normal()
                p["spread"] = max(p["spread"] + p["spread"] ** elasticidade * s_ref ** (1 - elasticidade) * u, 0.0005)
        s_emissor = np.array([np.exp(np.mean([np.log(p["spread"]) for p in ps])) for ps in papeis])
        pd_neutra = np.clip((1 - 1 / (1 + s_emissor)) / 0.6, 0.0, 1.0)
        pd_mes = 1 - (1 - 0.5 * pd_neutra) ** (1 / 12)
        quebra = vivo & (rng.uniform(size=emissores) < pd_mes)
        for i in np.flatnonzero(vivo):
            for k, p in enumerate(papeis[i]):
                if p["duration"] < 0.25:
                    desvio = np.log(s_emissor[i]) - mu[i]
                    papeis[i][k] = p = novo_papel(i, p["serie"] + 3, rng.uniform(3.0, 6.0), desvio)
                spread_p = max(3 * p["spread"], 0.10) if quebra[i] else p["spread"]
                linhas.append((data, f"E{i + 1:03d}-{chr(65 + p['serie'] % 26)}{p['serie'] // 26 or ''}",
                               f"E{i + 1:03d}", setores[setor_de[i]], spread_p, p["duration"], int(quebra[i])))
                p["duration"] -= 1 / 12
        vivo &= ~quebra
    out = pd.DataFrame(linhas, columns=["data", "codigo", "emissor", "setor", "spread", "duration", "evento"])
    out.attrs.update(sintetico=True, parametros={"emissores": emissores, "meses": meses, "elasticidade": elasticidade,
                                                 "semente": semente, "spread_mediano": s_ref,
                                                 "pd_observada_sobre_neutra": 0.5, "recuperacao": 0.4})
    return out


__all__ = ["ler_spreads", "spreads_sinteticos", "evento_a_frente", "SINONIMOS"]
