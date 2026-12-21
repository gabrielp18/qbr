"""FIDC: um painel por fundo e mês montado do Informe Mensal da CVM e a cascata de perdas entre as cotas."""
from __future__ import annotations

import re
import unicodedata

import numpy as np
import pandas as pd

from .._rede import ErroDeDados
from ..calendario import _uma
from ..dados import cvm

#: Meses em que o arquivo da CVM trocou o rótulo das classes de muitos fundos de uma vez. Em dez/2025 uns
#: 515 fundos de cota única passaram a chamar a classe de "Subclasse Sênior", e em out/2026 (arquivo
#: republicado em 14/11/2026) uns 400 fundos passaram a chamar todas as classes assim. O painel sempre lê
#: o mês anterior a cada troca, para que o tipo certo de cada classe passe adiante.
TROCAS_DE_ROTULO = ("2025-12", "2026-10")

#: Segmentos de carteira do painel, com as colunas da tabela II do informe que somam cada um. O fundo fica
#: no segmento que tem pelo menos metade da carteira, ou em ``"multissetorial"`` se nenhum chega a isso.
SEGMENTOS = {
    "industrial": ["TAB_II_A_VL_INDUST"],
    "imobiliario": ["TAB_II_B_VL_IMOBIL", "TAB_II_F6_VL_IMOBIL_EMPRESA", "TAB_II_F7_VL_IMOBIL_RESID"],
    "comercial": ["TAB_II_C1_VL_COMERC", "TAB_II_C3_VL_ARREND"],
    "varejo": ["TAB_II_C2_VL_VAREJO"],
    "servicos": ["TAB_II_D1_VL_SERV", "TAB_II_D3_VL_SERV_EDUC", "TAB_II_D4_VL_ENTRET"],
    "servico_publico": ["TAB_II_D2_VL_SERV_PUBLICO"],
    "agro": ["TAB_II_E_VL_AGRONEG"],
    "credito_pessoal": ["TAB_II_F1_VL_CRED_PESSOA"],
    "consignado": ["TAB_II_F2_VL_CRED_PESSOA_CONSIG"],
    "corporativo": ["TAB_II_F3_VL_CRED_CORP", "TAB_II_F4_VL_MIDMARKET"],
    "veiculos": ["TAB_II_F5_VL_VEICULO"],
    "cartao": ["TAB_II_G_VL_CREDITO"],
    "factoring": ["TAB_II_H_VL_FACTOR"],
    "setor_publico": ["TAB_II_I_VL_SETOR_PUBLICO"],
    "judicial": ["TAB_II_J_VL_JUDICIAL"],
    "outros": ["TAB_II_F8_VL_OUTRO", "TAB_II_K_VL_MARCA"],
}

_FAIXAS = [30, 60, 90, 120, 150, 180, 360, 720, 1080, "MAIOR_1080"]


def _sem_acento(texto) -> str:
    return unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode().lower()


def tipo_da_classe(rotulo) -> str:
    """O tipo de uma classe ou série de cotas pelo rótulo livre do informe: ``"senior"``, ``"mezanino"``,
    ``"subordinada"`` ou ``"outra"``.

    Entende o formato antigo ("Sênior 1ª série", "Subordinada Júnior") e o da Resolução 175 ("Subclasse
    Sênior Subclasse 2"). Sozinho, o rótulo erra nos meses de :data:`TROCAS_DE_ROTULO`, e por isso o painel
    usa :func:`corrigir_tipos`.
    """
    n = _sem_acento(rotulo)
    if "mezan" in n:
        return "mezanino"
    if n.startswith("subclasse senior"):
        return "senior"
    if re.search(r"subord|\bsub\b|junior|\bjr\b", n):
        return "subordinada"
    if re.search(r"senior|serie|\bsr", n):
        return "senior"
    return "outra"


def corrigir_tipos(x2: pd.DataFrame) -> pd.DataFrame:
    """O tipo de cada classe da tabela X_2, corrigido quando o rótulo muda e as cotas não.

    Recebe a tabela X_2 de :func:`qbr.dados.informe_fidc` em vários meses e devolve a mesma tabela com
    ``tipo_classe_rotulo`` (o tipo lido do rótulo), ``tipo_classe`` (o corrigido) e ``pl_classe`` (cotas vezes
    valor da cota). A coluna ``tipo`` da CVM, que diz se a linha é de fundo ou de classe, fica como está.

    A regra: quando, pelo rótulo, a parte júnior (subordinada mais mezanino) ou a sênior de um fundo vai a
    zero e no último mês informado ela era positiva, cada classe herda o tipo da classe daquele mês com a
    quantidade de cotas mais próxima, em log. Se a classe foi mesmo resgatada, as que ficaram casam com as
    do mesmo tipo e nada muda. O tipo corrigido passa adiante para o mês seguinte. ``attrs["corrigidas"]``
    diz quantas classes mudaram de tipo.
    """
    x2 = x2.sort_values(["data", "cnpj"], kind="stable").reset_index(drop=True)
    tipo = x2["TAB_X_CLASSE_SERIE"].map(tipo_da_classe).to_numpy(dtype=object)
    rotulo = tipo.copy()
    q = pd.to_numeric(x2["TAB_X_QT_COTA"], errors="coerce").fillna(0).to_numpy(float)
    pl = (pd.to_numeric(x2["TAB_X_QT_COTA"], errors="coerce") * pd.to_numeric(x2["TAB_X_VL_COTA"], errors="coerce"))
    pl_pos = pl.fillna(0).clip(lower=0).to_numpy(float)
    cnpj = x2["cnpj"].to_numpy()

    def partes(pos):
        d = pd.DataFrame({"cnpj": cnpj[pos],
                          "jun": np.where(np.isin(tipo[pos], ["subordinada", "mezanino"]), pl_pos[pos], 0.0),
                          "sen": np.where(tipo[pos] == "senior", pl_pos[pos], 0.0)})
        return d.groupby("cnpj")[["jun", "sen"]].sum()

    ultimo: dict = {}
    anterior = pd.DataFrame(columns=["jun", "sen"], dtype=float)
    corrigidas = 0
    for _, pos in sorted(x2.groupby(x2["data"].dt.to_period("M")).indices.items()):
        agora = partes(pos)
        antes = anterior.reindex(agora.index)
        sumiu = ((agora["jun"] <= 0) & (antes["jun"] > 0)) | ((agora["sen"] <= 0) & (antes["sen"] > 0))
        if sumiu.any():
            alvo = set(agora.index[sumiu.to_numpy()])
            for i in pos:
                f = cnpj[i]
                if f in alvo and q[i] > 0 and f in ultimo and len(ultimo[f][0]):
                    qa, ta = ultimo[f]
                    t = ta[int(np.argmin(np.abs(np.log(qa) - np.log(q[i]))))]
                    if t != tipo[i]:
                        tipo[i] = t
                        corrigidas += 1
            agora = partes(pos)
        for f, ii in pd.Series(pos).groupby(cnpj[pos]).groups.items():
            ii = pos[np.asarray(ii)]
            ii = ii[q[ii] > 0]
            ultimo[f] = (q[ii], tipo[ii])
        anterior = pd.concat([anterior[~anterior.index.isin(agora.index)], agora])
    x2 = x2.copy()
    x2["tipo_classe_rotulo"] = rotulo
    x2["tipo_classe"] = tipo
    x2["pl_classe"] = pl
    x2.attrs["corrigidas"] = corrigidas
    return x2


def corrigir_setor_publico(ii: pd.DataFrame) -> pd.DataFrame:
    """Devolve a "financeiro > outros" o valor que o informe passou a pôr em "setor público > outros".

    No informe de out/2026 uns 250 fundos que declaravam a carteira em "financeiro > outros"
    (``TAB_II_F8_VL_OUTRO``) passaram a declará-la em "setor público > outros" (``TAB_II_I4_VL_OUTRO``), com o
    mesmo valor e sem mudar de nome. Lido assim, o fundo passa a ser de setor público. A regra: no mês em
    que I4 aparece e F8 zera, se a última vez que o fundo informou fora desse padrão tinha F8 positivo e I4
    zero, o I4 volta para F8 e sai do total de setor público. A correção segue enquanto o padrão durar, e a
    coluna ``setor_publico_corrigido`` marca as linhas mexidas.

    Recebe a tabela II de :func:`qbr.dados.informe_fidc` em vários meses, com uma linha por fundo e mês.
    """
    ii = ii.sort_values(["cnpj", "data"], kind="stable").reset_index(drop=True).copy()
    zero = pd.Series(0.0, index=ii.index)
    f8 = ii.get("TAB_II_F8_VL_OUTRO", zero).fillna(0)
    i4 = ii.get("TAB_II_I4_VL_OUTRO", zero).fillna(0)
    padrao = (i4 > 0) & (f8 <= 0)
    origem = ((f8 > 0) & (i4 <= 0)).astype(float).where(~padrao)
    herda = origem.groupby(ii["cnpj"]).ffill().fillna(0).astype(bool)
    move = padrao & herda
    if move.any():
        ii.loc[move, "TAB_II_F8_VL_OUTRO"] = i4[move]
        publico = ii.loc[move, "TAB_II_I_VL_SETOR_PUBLICO"].fillna(0)
        ii.loc[move, "TAB_II_I_VL_SETOR_PUBLICO"] = (publico - i4[move]).clip(lower=0)
        ii.loc[move, "TAB_II_I4_VL_OUTRO"] = 0.0
    ii["setor_publico_corrigido"] = move.to_numpy()
    return ii


def _soma(d: pd.DataFrame, *colunas) -> pd.Series:
    total = pd.Series(0.0, index=d.index)
    for c in colunas:
        if c in d.columns:
            total = total + d[c].fillna(0)
    return total


def _um_por_mes(d: pd.DataFrame) -> pd.DataFrame:
    """Retificação e duplicata: fica a última linha de cada fundo e mês."""
    d = d.assign(mes=d["data"].dt.to_period("M"))
    return d.drop_duplicates(["cnpj", "mes"], keep="last").set_index(["cnpj", "mes"])


def _meses_lidos(inicio, fim) -> tuple[list[pd.Period], pd.Period, pd.Period]:
    ini = _uma(inicio).to_period("M")
    fim_ = ini if fim is None else _uma(fim).to_period("M")
    meses = set(pd.period_range(ini - 1, fim_, freq="M"))
    for troca in TROCAS_DE_ROTULO:
        t = pd.Period(troca, "M")
        if t <= fim_ and t - 1 < ini - 1:
            meses.update({t - 1, t})
    return sorted(meses), ini, fim_


def painel_fidc(inicio, fim=None, *, cache: bool = True) -> pd.DataFrame:
    """Um painel com uma linha por FIDC (ou classe) e mês, com os indicadores de crédito já calculados.

    Lê as tabelas I, II, IV, V, VI, X_2 e X_3 do Informe Mensal da CVM (:func:`qbr.dados.informe_fidc`),
    corrige os rótulos das classes (:func:`corrigir_tipos`) e o segmento (:func:`corrigir_setor_publico`) e
    junta tudo. Para que as correções funcionem, lê também o mês anterior a ``inicio`` e o mês anterior a cada
    troca de rótulo de :data:`TROCAS_DE_ROTULO`, mas devolve só os meses pedidos.

    Valores em reais e razões em fração (0,25 é 25%). As colunas:

    - ``nome``, ``administrador``, ``condominio``.
    - ``ativo``, ``carteira``, ``direitos_creditorios`` (com e sem aquisição substancial de risco), ``pdd``
      (provisão para perdas, em valor positivo), ``judicial`` (créditos de ação judicial) e ``pl``.
    - ``a_vencer``, ``vencido`` e ``vencido_90`` (atraso acima de 90 dias), do quadro de prazos.
    - ``segmento``: o de pelo menos metade da carteira, ``"multissetorial"`` se nenhum chega a isso.
    - ``maior_cedente``: a fatia do maior cedente nos direitos creditórios.
    - ``pl_senior``, ``pl_mezanino``, ``pl_subordinada`` e ``subordinacao`` (subordinada mais mezanino, sobre
      a soma das classes).
    - ``rent_senior`` e ``rent_subordinada``: a rentabilidade do mês, média ponderada pelo PL das séries. Uma
      rentabilidade abaixo de -100% é erro de preenchimento e fica de fora.
    - ``inadimplencia`` e ``inadimplencia_90`` (vencido sobre os direitos creditórios), ``cobertura`` (provisão
      sobre o vencido acima de 90 dias).
    - ``texas``: o vencido acima de 90 dias sobre o que absorve a perda antes da cota sênior (subordinada,
      mezanino e provisão). Só existe em fundo com cota sênior.
    - ``subordinacao_liquida``: a subordinação que sobra depois de cobrir o vencido acima de 90 dias que não
      tem provisão, em fração do PL.
    """
    meses, ini, fim_ = _meses_lidos(inicio, fim)

    def tabela(nome):
        partes = [cvm.informe_fidc(m.to_timestamp(), tabela=nome, cache=cache) for m in meses]
        partes = [p for p in partes if len(p)]
        if not partes:
            return pd.DataFrame(columns=["cnpj", "data"])
        return pd.concat(partes, ignore_index=True)

    t1 = tabela("I")
    if t1.empty:
        raise ErroDeDados(f"CVM: sem informe de FIDC entre {ini} e {fim_}")
    i = _um_por_mes(t1)
    p = pd.DataFrame(index=i.index)
    p["nome"] = i["nome"]
    p["administrador"] = i.get("ADMIN")
    p["condominio"] = i.get("CONDOM", pd.Series(index=i.index, dtype=object)).str.upper().str.strip()
    p["ativo"] = i["TAB_I_VL_ATIVO"]
    p["carteira"] = i["TAB_I2_VL_CARTEIRA"]
    risco, sem = i["TAB_I2A_VL_DIRCRED_RISCO"].fillna(0), _soma(i, "TAB_I2B_VL_DIRCRED_SEM_RISCO")
    p["direitos_creditorios"] = risco + sem
    p["pdd"] = _soma(i, "TAB_I2A11_VL_REDUCAO_RECUP", "TAB_I2B11_VL_REDUCAO_RECUP").abs()
    cedente = []
    for bloco in ("A", "B"):
        c = f"TAB_I2{bloco}12_PR_CEDENTE_1"
        cedente.append(i[c].clip(0, 100).fillna(0) / 100 if c in i.columns else pd.Series(0.0, index=i.index))
    peso_a = (risco / p["direitos_creditorios"].replace(0, np.nan)).fillna(1)
    p["maior_cedente"] = peso_a * cedente[0] + (1 - peso_a) * cedente[1]

    p["pl"] = _um_por_mes(tabela("IV"))["TAB_IV_A_VL_PL"].reindex(p.index)

    v, vi = _um_por_mes(tabela("V")).reindex(p.index), _um_por_mes(tabela("VI")).reindex(p.index)
    a_vencer = [f"TAB_{q}_A{k}_VL_PRAZO_VENC_{d}" for q in ("V", "VI") for k, d in enumerate(_FAIXAS, 1)]
    p["a_vencer"] = _soma(v, *a_vencer) + _soma(vi, *a_vencer)
    atraso = {d: _soma(v, f"TAB_V_B{k}_VL_INAD_{d}") + _soma(vi, f"TAB_VI_B{k}_VL_INAD_{d}")
              for k, d in enumerate(_FAIXAS, 1)}
    p["vencido"] = sum(atraso.values())
    p["vencido_90"] = sum(atraso[d] for d in _FAIXAS[3:])

    ii = corrigir_setor_publico(tabela("II"))
    ii = _um_por_mes(ii).reindex(p.index)
    seg = pd.DataFrame({g: _soma(ii, *cols) for g, cols in SEGMENTOS.items()}, index=p.index).clip(lower=0)
    total = seg.sum(axis=1).replace(0, np.nan)
    fatia = seg.div(total, axis=0)
    p["segmento"] = np.where(fatia.max(axis=1) >= 0.5, fatia.fillna(0).idxmax(axis=1), "multissetorial")
    p.loc[total.isna(), "segmento"] = "sem_carteira"
    p["judicial"] = np.maximum(_soma(i, "TAB_I2A8_VL_CRED_ACAO_JUDIC", "TAB_I2B8_VL_CRED_ACAO_JUDIC"),
                               _soma(ii, "TAB_II_J_VL_JUDICIAL"))

    x2 = corrigir_tipos(tabela("X_2"))
    x2["mes"] = x2["data"].dt.to_period("M")
    pl_tipo = x2.pivot_table(index=["cnpj", "mes"], columns="tipo_classe", values="pl_classe", aggfunc="sum").reindex(p.index)
    for t in ("senior", "mezanino", "subordinada", "outra"):
        p[f"pl_{t}"] = pl_tipo[t] if t in pl_tipo.columns else np.nan
    classes = p[["pl_senior", "pl_mezanino", "pl_subordinada", "pl_outra"]].fillna(0).sum(axis=1).replace(0, np.nan)
    p["subordinacao"] = (p["pl_subordinada"].fillna(0) + p["pl_mezanino"].fillna(0)) / classes

    x3 = tabela("X_3")
    if len(x3):
        x3 = x3.assign(mes=x3["data"].dt.to_period("M"))
        peso = x2.drop_duplicates(["cnpj", "mes", "TAB_X_CLASSE_SERIE"])[["cnpj", "mes", "TAB_X_CLASSE_SERIE", "pl_classe", "tipo_classe"]]
        x3 = x3.merge(peso, how="left", on=["cnpj", "mes", "TAB_X_CLASSE_SERIE"])
        x3["tipo_classe"] = x3["tipo_classe"].fillna(x3["TAB_X_CLASSE_SERIE"].map(tipo_da_classe))
        x3["w"] = x3["pl_classe"].fillna(0).clip(lower=0) + 1e-9
        # rentabilidade abaixo de -100% no mês é erro de preenchimento: a cota não perde mais que o valor dela
        x3 = x3[x3["TAB_X_VL_RENTAB_MES"].notna() & (x3["TAB_X_VL_RENTAB_MES"] >= -100)]
        x3["rw"] = x3["TAB_X_VL_RENTAB_MES"] / 100 * x3["w"]
        g = x3.groupby(["cnpj", "mes", "tipo_classe"])[["rw", "w"]].sum()
        rent = (g["rw"] / g["w"]).unstack("tipo_classe").reindex(p.index)
    else:
        rent = pd.DataFrame(index=p.index)
    for t in ("senior", "subordinada"):
        p[f"rent_{t}"] = rent[t] if t in rent.columns else np.nan

    dc = p["direitos_creditorios"].where(p["direitos_creditorios"] > 0)
    p["inadimplencia"] = p["vencido"] / dc
    p["inadimplencia_90"] = p["vencido_90"] / dc
    p["cobertura"] = p["pdd"] / p["vencido_90"].where(p["vencido_90"] > 0)
    junior = p["pl_subordinada"].fillna(0) + p["pl_mezanino"].fillna(0)
    p["texas"] = (p["vencido_90"] / (junior + p["pdd"]).replace(0, np.nan)).where(p["pl_senior"].fillna(0) > 0)
    p["subordinacao_liquida"] = (junior - (p["vencido_90"] - p["pdd"]).clip(lower=0)) / p["pl"].where(p["pl"] > 0)

    p = p.reset_index()
    p = p[(p["mes"] >= ini) & (p["mes"] <= fim_)]
    p.insert(1, "data", p.pop("mes").dt.to_timestamp(how="end").dt.normalize())
    return p.sort_values(["data", "cnpj"], kind="stable").reset_index(drop=True)


def universo_fidc(painel: pd.DataFrame, *, pl_minimo: float = 5e6, fatia_minima: float = 0.2) -> pd.DataFrame:
    """Os FIDCs que de fato carregam crédito: PL acima de ``pl_minimo``, direitos creditórios acima de
    ``fatia_minima`` do ativo e nome sem "FIP" nem "Investimento em Participações" (fundo de participações que
    entrega o informe de FIDC por erro de enquadramento). É o recorte dos modelos de FIDC do site."""
    dc = painel["direitos_creditorios"]
    ok = (painel["pl"] > pl_minimo) & (dc > 0) & (dc / painel["ativo"].replace(0, np.nan) > fatia_minima)
    nome = painel["nome"].fillna("").map(_sem_acento)
    ok &= ~nome.str.contains(r"investimento em participacoes|\bfip\b", regex=True)
    return painel[ok].reset_index(drop=True)


def resumo_fidc(painel: pd.DataFrame, *, por: str = "segmento") -> pd.DataFrame:
    """Um resumo do painel por grupo (``segmento`` por padrão) em cada data: número de fundos, PL somado e,
    em fração, a inadimplência acima de 90 dias da carteira somada, a subordinação mediana e a fatia do PL
    em fundos com cota sênior."""
    d = painel.assign(_dc=painel["direitos_creditorios"].where(painel["direitos_creditorios"] > 0),
                      _sen=painel["pl"].where(painel["pl_senior"].fillna(0) > 0, 0.0))
    g = d.groupby(["data", por])
    out = pd.DataFrame({
        "fundos": g["cnpj"].nunique(),
        "pl": g["pl"].sum(),
        "inadimplencia_90": g["vencido_90"].sum() / g["_dc"].sum(),
        "subordinacao_mediana": g["subordinacao"].median(),
        "pl_com_senior": g["_sen"].sum() / g["pl"].sum(),
    })
    return out.sort_values(["data", "pl"], ascending=[True, False])


def cascata_cotas(perda, *, subordinada, senior, mezanino=0.0) -> pd.DataFrame:
    """Quanto de uma perda da carteira cai em cada cota: primeiro a subordinada, depois a mezanino e, só
    quando as duas acabam, a sênior.

    ``perda``, ``subordinada``, ``mezanino`` e ``senior`` são valores em reais (números, arrays ou Series do
    mesmo tamanho, como as colunas de :func:`painel_fidc`). Devolve, para cada linha, a perda de cada cota
    em reais (``perda_subordinada``, ``perda_mezanino``, ``perda_senior``) e em fração do valor da cota
    (``fracao_subordinada``, ...). Uma perda maior que o PL inteiro zera as três cotas.
    """
    l, sub, mez, sen = np.broadcast_arrays(*(np.clip(np.asarray(x, dtype=float), 0, None)
                                            for x in (perda, subordinada, mezanino, senior)))
    p_sub = np.minimum(l, sub)
    p_mez = np.minimum(l - p_sub, mez)
    p_sen = np.minimum(l - p_sub - p_mez, sen)
    with np.errstate(invalid="ignore", divide="ignore"):
        out = pd.DataFrame({
            "perda_subordinada": p_sub, "perda_mezanino": p_mez, "perda_senior": p_sen,
            "fracao_subordinada": np.where(sub > 0, p_sub / sub, np.nan),
            "fracao_mezanino": np.where(mez > 0, p_mez / mez, np.nan),
            "fracao_senior": np.where(sen > 0, p_sen / sen, np.nan),
        })
    if isinstance(perda, pd.Series):
        out.index = perda.index
    return out


__all__ = ["painel_fidc", "universo_fidc", "resumo_fidc", "cascata_cotas", "tipo_da_classe", "corrigir_tipos",
           "corrigir_setor_publico", "TROCAS_DE_ROTULO", "SEGMENTOS"]
