"""Crédito: as contas contra resposta conhecida, sem rede, e, com ``--rede``, os informes da CVM contra os
números publicados no site."""
import io
import zipfile

import numpy as np
import pandas as pd
import pytest

from qbr import credito, dados
from qbr.dados import cvm

rede = pytest.mark.rede


# ----------------------------------------------------------------------------- validação


def _amostra(n=400, semente=0):
    rng = np.random.default_rng(semente)
    s = np.round(rng.normal(size=n), 1)  # arredondado para haver empates
    y = (rng.random(n) < 1 / (1 + np.exp(-s))).astype(int)
    return s, y


def test_auc_igual_a_comparar_todos_os_pares():
    s, y = _amostra()
    pos, neg = s[y == 1], s[y == 0]
    pares = (pos[:, None] > neg[None, :]).mean() + 0.5 * (pos[:, None] == neg[None, :]).mean()
    assert credito.auc(s, y) == pytest.approx(pares, abs=1e-12)
    assert credito.auc([0.1, 0.4, 0.35, 0.8], [0, 0, 1, 1]) == 0.75
    assert credito.auc([1, 2, 3, 4], [0, 0, 1, 1]) == 1.0
    assert credito.auc([1, 1, 1, 1], [0, 1, 0, 1]) == 0.5


def test_auc_ignora_ausente_e_recusa_um_grupo_so():
    assert credito.auc([0.1, np.nan, 0.8], [0, 1, 1]) == 1.0
    with pytest.raises(ValueError):
        credito.auc([0.1, 0.2], [1, 1])
    with pytest.raises(ValueError):
        credito.auc([0.1, 0.2], [0, 2])


def test_ks_igual_a_maior_distancia_entre_acumuladas():
    s, y = _amostra()
    pos, neg = s[y == 1], s[y == 0]
    bruto = max(abs((pos <= c).mean() - (neg <= c).mean()) for c in np.unique(s))
    assert credito.ks(s, y) == pytest.approx(bruto, abs=1e-12)
    assert credito.ks([1, 2, 3, 4], [0, 0, 1, 1]) == 1.0


def test_curva_roc_vai_de_zero_a_um_e_a_area_e_a_auc():
    s, y = _amostra()
    c = credito.curva_roc(s, y)
    assert c.iloc[0][["falsos", "verdadeiros"]].tolist() == [0.0, 0.0]
    assert c.iloc[-1][["falsos", "verdadeiros"]].tolist() == [1.0, 1.0]
    area = float(((c["falsos"].diff().fillna(0)) * (c["verdadeiros"] + c["verdadeiros"].shift().fillna(0)) / 2).sum())
    assert area == pytest.approx(credito.auc(s, y), abs=1e-12)


def test_bootstrap_por_grupo_tem_intervalo_mais_largo_quando_o_grupo_se_repete():
    s, y = _amostra(200, 1)
    repetido_s, repetido_y = np.repeat(s, 5), np.repeat(y, 5)  # o mesmo fundo em cinco meses
    grupos = np.repeat(np.arange(200), 5)
    linha = credito.bootstrap(repetido_s, repetido_y, reamostras=300, semente=2)
    fundo = credito.bootstrap(repetido_s, repetido_y, grupos=grupos, reamostras=300, semente=2)
    assert linha["estimativa"] == fundo["estimativa"] == pytest.approx(credito.auc(s, y))
    assert fundo["erro_padrao"] > 1.8 * linha["erro_padrao"]
    assert fundo["inferior"] < fundo["estimativa"] < fundo["superior"]
    ks = credito.bootstrap(s, y, medida=credito.ks, reamostras=50, semente=3)
    assert ks["estimativa"] == credito.ks(s, y) and ks["reamostras"] == 50


# ----------------------------------------------------------------------------- logística


def _dados_logit(n=3000, semente=3):
    rng = np.random.default_rng(semente)
    X = pd.DataFrame(rng.normal(size=(n, 3)), columns=["a", "b", "c"])
    y = (rng.random(n) < 1 / (1 + np.exp(-(-2 + 0.8 * X.a - 0.5 * X.b)))).astype(int)
    return X, y


def _gradiente(m, X, y):
    Z = np.column_stack([np.ones(len(X)), ((X - m.media) / m.desvio).to_numpy()])
    b = m.coeficientes.to_numpy().copy()
    b[0] = 0.0
    return Z.T @ (y - m.prever(X).to_numpy()) - m.penalidade * b


@pytest.mark.parametrize("penalidade", [0.0, 50.0])
def test_logit_zera_o_gradiente_da_verossimilhanca_penalizada(penalidade):
    X, y = _dados_logit()
    m = credito.ajustar_logit(X, y, penalidade=penalidade, corte=None)
    assert np.abs(_gradiente(m, X, y)).max() < 1e-8
    assert list(m.coeficientes.index) == ["intercepto", "a", "b", "c"]


def test_logit_sem_penalidade_acha_os_coeficientes_do_gerador():
    X, y = _dados_logit(20000, 5)
    m = credito.ajustar_logit(X, y, penalidade=0.0, corte=None)
    b = m.coeficientes / pd.Series([1.0, *m.desvio.to_numpy()], index=m.coeficientes.index)  # volta à escala de X
    assert b["a"] == pytest.approx(0.8, abs=0.06) and b["b"] == pytest.approx(-0.5, abs=0.06)
    assert abs(b["c"]) < 0.06


def test_penalidade_encolhe_os_coeficientes():
    X, y = _dados_logit()
    soltos = credito.ajustar_logit(X, y, penalidade=0.0).coeficientes.iloc[1:].abs()
    presos = credito.ajustar_logit(X, y, penalidade=500.0).coeficientes.iloc[1:].abs()
    assert (presos < soltos).all()


def test_recalibrar_muda_o_nivel_e_mantem_a_ordem():
    X, y = _dados_logit()
    m = credito.ajustar_logit(X, y)
    r = m.recalibrar(X, taxa=0.2)
    assert r.prever(X).mean() == pytest.approx(0.2, abs=1e-10)
    assert credito.auc(r.prever(X), y) == pytest.approx(credito.auc(m.prever(X), y))
    assert (r.coeficientes.iloc[1:] == m.coeficientes.iloc[1:]).all()
    assert m.recalibrar(X, y).prever(X).mean() == pytest.approx(y.mean(), abs=1e-10)
    with pytest.raises(ValueError):
        m.recalibrar(X)


def test_logit_pede_as_colunas_do_treino_e_recusa_evento_invalido():
    X, y = _dados_logit(500)
    m = credito.ajustar_logit(X, y)
    with pytest.raises(ValueError, match="faltam"):
        m.prever(X[["a", "b"]])
    with pytest.raises(ValueError):
        credito.ajustar_logit(X, np.zeros(len(X)))
    linha_ausente = X.copy()
    linha_ausente.iloc[0, 0] = np.nan
    assert np.isnan(m.prever(linha_ausente).iloc[0])


# ----------------------------------------------------------------------------- Merton e z-spread


def test_merton_no_exemplo_de_hull():
    """Hull, Options, Futures and Other Derivatives: E = 3, σE = 80%, D = 10, r = 5%, T = 1."""
    m = credito.merton(3.0, 0.80, 10.0, 0.05, 1.0).iloc[0]
    assert m["convergiu"]
    assert m["valor_ativos"] == pytest.approx(12.40, abs=0.005)
    assert m["vol_ativos"] == pytest.approx(0.2123, abs=0.00005)
    assert m["pd"] == pytest.approx(0.127, abs=0.0005)


def test_merton_vetorial_mantem_o_indice_e_marca_o_que_nao_converge():
    E = pd.Series([3.0, 30.0, -1.0], index=["x", "y", "z"])
    m = credito.merton(E, 0.8, 10.0, 0.05)
    assert list(m.index) == ["x", "y", "z"]
    assert m.loc["y", "pd"] < m.loc["x", "pd"]
    assert not m.loc["z", "convergiu"] and np.isnan(m.loc["z", "pd"])


def test_merton_ingenuo_segue_a_formula():
    E, sE, D, mu = 3.0, 0.8, 10.0, 0.05
    sV = E / 13 * sE + D / 13 * (0.05 + 0.25 * sE)
    dd = (np.log(13 / 10) + (mu - sV ** 2 / 2)) / sV
    m = credito.merton_ingenuo(E, sE, D, mu).iloc[0]
    assert m["vol_ativos"] == pytest.approx(sV) and m["distancia"] == pytest.approx(dd)


def test_zspread_com_curva_plana():
    prazos, fluxos = [0.5, 1.0, 1.5, 2.0], [0.05, 0.05, 0.05, 1.05]
    preco = sum(f * 1.13 ** -t for t, f in zip(prazos, fluxos))
    assert credito.zspread(prazos, fluxos, preco, 0.10) == pytest.approx(1.13 / 1.10 - 1, abs=1e-12)
    assert credito.zspread(prazos, fluxos, preco, lambda t: np.full_like(t, 0.13)) == pytest.approx(0, abs=1e-12)


def test_zspread_contra_a_propria_curva_e_zero():
    from qbr.juros import Svensson

    curva = Svensson(0.069, 0.129, -0.152, 0.022, 0.3, 2.5)
    prazos, fluxos = np.array([1.0, 2.0, 3.0]), np.array([0.1, 0.1, 1.1])
    preco = float(curva.preco(prazos, fluxos)[0])
    assert credito.zspread(prazos, fluxos, preco, curva) == pytest.approx(0, abs=1e-12)
    assert credito.zspread(prazos, fluxos, preco * 0.98, curva) > 0


# ----------------------------------------------------------------------------- FIDC


def test_tipo_da_classe():
    rotulos = {
        "Sênior 1ª Série": "senior", "SUBCLASSE SENIOR SUBCLASSE 1": "senior", "Subordinada Júnior": "subordinada",
        "Mezanino A": "mezanino", "Classe Subordinada Mezanino": "mezanino", "Cota Sub": "subordinada",
        "Única": "outra", "Série 3": "senior",
    }
    assert {r: credito.tipo_da_classe(r) for r in rotulos} == rotulos


def _x2(meses):
    linhas = []
    for mes, classes in meses.items():
        for rotulo, qt, vl in classes:
            linhas.append({"cnpj": "1", "data": pd.Timestamp(mes), "TAB_X_CLASSE_SERIE": rotulo,
                           "TAB_X_QT_COTA": qt, "TAB_X_VL_COTA": vl})
    return pd.DataFrame(linhas)


def test_corrigir_tipos_herda_o_tipo_quando_o_rotulo_muda():
    x2 = _x2({
        "2026-09-30": [("Sênior", 1000, 1.0), ("Subordinada", 50, 4.0)],
        "2026-10-31": [("Subclasse Sênior 1", 1000, 1.01), ("Subclasse Sênior 2", 50, 4.1)],
        "2026-11-30": [("Subclasse Sênior 1", 990, 1.02), ("Subclasse Sênior 2", 50, 4.2)],
    })
    c = credito.corrigir_tipos(x2)
    assert c["tipo_classe_rotulo"].tolist() == ["senior", "subordinada"] + ["senior"] * 4
    assert c["tipo_classe"].tolist() == ["senior", "subordinada"] * 3
    assert c.attrs["corrigidas"] == 2


def test_corrigir_tipos_respeita_resgate_de_verdade():
    x2 = _x2({
        "2026-09-30": [("Sênior", 1000, 1.0), ("Subordinada", 50, 4.0)],
        "2026-10-31": [("Sênior", 1000, 1.0)],  # a subordinada foi resgatada
    })
    c = credito.corrigir_tipos(x2)
    assert c["tipo_classe"].tolist() == ["senior", "subordinada", "senior"] and c.attrs["corrigidas"] == 0


def test_corrigir_setor_publico():
    ii = pd.DataFrame({
        "cnpj": ["1"] * 3 + ["2"] * 2,
        "data": pd.to_datetime(["2026-08-31", "2026-09-30", "2026-10-31", "2026-09-30", "2026-10-31"]),
        "TAB_II_F8_VL_OUTRO": [10.0, 12.0, 0.0, 0.0, 0.0],
        "TAB_II_I4_VL_OUTRO": [0.0, 0.0, 13.0, 5.0, 6.0],
        "TAB_II_I_VL_SETOR_PUBLICO": [0.0, 0.0, 13.0, 5.0, 6.0],
    })
    c = credito.corrigir_setor_publico(ii)
    assert c["setor_publico_corrigido"].tolist() == [False, False, True, False, False]
    assert c.loc[2, ["TAB_II_F8_VL_OUTRO", "TAB_II_I4_VL_OUTRO", "TAB_II_I_VL_SETOR_PUBLICO"]].tolist() == [13, 0, 0]
    assert c.loc[4, "TAB_II_I4_VL_OUTRO"] == 6.0  # o fundo 2 sempre foi de setor público


def test_cascata_cotas():
    c = credito.cascata_cotas([0, 5, 15, 30, 200], subordinada=10, mezanino=10, senior=80)
    assert c["perda_subordinada"].tolist() == [0, 5, 10, 10, 10]
    assert c["perda_mezanino"].tolist() == [0, 0, 5, 10, 10]
    assert c["perda_senior"].tolist() == [0, 0, 0, 10, 80]
    assert c["fracao_senior"].tolist() == [0, 0, 0, 0.125, 1]
    perda = pd.Series([3.0, 25.0], index=["a", "b"])
    s = credito.cascata_cotas(perda, subordinada=pd.Series([5.0, 5.0], index=["a", "b"]), senior=95.0)
    assert list(s.index) == ["a", "b"] and np.isnan(s.loc["a", "fracao_mezanino"])
    assert s.loc["b", "perda_senior"] == 20


def test_painel_le_o_mes_anterior_e_o_de_antes_de_cada_troca(monkeypatch):
    from qbr.credito import fidc

    meses, ini, fim = fidc._meses_lidos("2026-11-30", None)
    assert [str(m) for m in meses] == ["2025-11", "2025-12", "2026-09", "2026-10", "2026-11"]
    meses, _, _ = fidc._meses_lidos("2025-03-31", "2025-04-30")
    assert [str(m) for m in meses] == ["2025-02", "2025-03", "2025-04"]


def test_universo_fidc():
    p = pd.DataFrame({
        "nome": ["FIDC A", "FIP B", "FUNDO DE INVESTIMENTO EM PARTICIPAÇÕES C", "FIDC D", "FIDC E"],
        "pl": [10e6, 10e6, 10e6, 4e6, 10e6], "ativo": [10e6] * 5,
        "direitos_creditorios": [5e6, 5e6, 5e6, 5e6, 1e6],
    })
    assert credito.universo_fidc(p)["nome"].tolist() == ["FIDC A"]


def test_precos_cda_usa_a_mediana_entre_os_fundos():
    b4 = pd.DataFrame({
        "cnpj": ["1", "2", "3", "1"], "CD_ATIVO": ["ABCD11"] * 3 + ["WXYZ12"], "TP_ATIVO": ["Debênture simples"] * 4,
        "QT_POS_FINAL": [10, 20, 5, 0], "VL_MERC_POS_FINAL": [10000, 20600, 5100, 10],
    })
    p = credito.precos_cda(b4)
    assert list(p.index) == ["ABCD11"]  # posição sem quantidade não entra
    assert p.loc["ABCD11", "preco"] == 1020 and p.loc["ABCD11", "fundos"] == 3
    assert p.loc["ABCD11", "dispersao"] == pytest.approx((1030 - 1000) / 1020)
    assert credito.precos_cda(b4, minimo_fundos=4).empty


# ----------------------------------------------------------------------------- leitura dos arquivos da CVM


def _zip(arquivos: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for nome, texto in arquivos.items():
            z.writestr(nome, texto.encode("latin1"))
    return buf.getvalue()


def test_informe_fidc_le_o_mes_e_conserta_ponto_e_virgula_no_nome(monkeypatch):
    csv = ("TP_FUNDO_CLASSE;CNPJ_FUNDO_CLASSE;DENOM_SOCIAL;DT_COMPTC;TAB_IV_A_VL_PL;TAB_IV_B_VL_PL_MEDIO\n"
           "Classe;12.345.678/0001-90;FIDC ÚNICO;2026-10-31;1000.5;900\n"
           "Classe;98.765.432/0001-10;FIDC A; B E C;2026-10-31;2000;1800\n")
    bruto = _zip({"inf_mensal_fidc_tab_IV_202610.csv": csv})
    pedidos = []

    class Resposta:
        content = bruto

    def obter(url, **kw):
        pedidos.append(url)
        return Resposta() if url.endswith("_202610.zip") else None

    monkeypatch.setattr(cvm, "obter", obter)
    monkeypatch.setattr(cvm, "INTERVALO", 0.0)
    d = dados.informe_fidc("2026-10-01", tabela="IV", cache=False)
    assert d["cnpj"].tolist() == ["12345678000190", "98765432000110"]
    assert d["nome"].tolist() == ["FIDC ÚNICO", "FIDC A, B E C"]
    assert d["TAB_IV_A_VL_PL"].tolist() == [1000.5, 2000.0]
    assert d["data"].iloc[0] == pd.Timestamp("2026-10-31")
    assert pedidos[0].endswith("FIDC/DOC/INF_MENSAL/DADOS/inf_mensal_fidc_202610.zip")
    with pytest.raises(ValueError, match="tabela"):
        dados.informe_fidc("2026-10-01", tabela="XI")


def test_mes_antigo_vem_do_arquivo_do_ano(monkeypatch):
    csv = "TP_FUNDO_CLASSE;CNPJ_FUNDO_CLASSE;DENOM_SOCIAL;DT_COMPTC;TAB_IV_A_VL_PL;TAB_IV_B_VL_PL_MEDIO\n" \
          "FIDC;1;X;2019-06-30;10;10\n"
    bruto = _zip({"inf_mensal_fidc_tab_IV_201906.csv": csv, "inf_mensal_fidc_tab_IV_201907.csv": csv})
    pedidos = []

    class Resposta:
        content = bruto

    def obter(url, **kw):
        pedidos.append(url)
        return Resposta() if "/HIST/" in url else None

    monkeypatch.setattr(cvm, "obter", obter)
    monkeypatch.setattr(cvm, "INTERVALO", 0.0)
    d = dados.informe_fidc("2019-06-01", tabela="IV", cache=False)
    assert len(d) == 1 and pedidos[-1].endswith("HIST/inf_mensal_fidc_2019.zip")
    assert dados.informe_fidc("2019-08-01", tabela="IV", cache=False).empty


def test_arquivo_que_nao_e_zip_da_erro(monkeypatch):
    class Resposta:
        content = b"<html>manutencao</html>"

    monkeypatch.setattr(cvm, "obter", lambda url, **kw: Resposta())
    monkeypatch.setattr(cvm, "INTERVALO", 0.0)
    with pytest.raises(dados.ErroDeDados, match="não é um ZIP"):
        dados.carteira_fundos("2026-10-31", cache=False)


def test_ifdata_so_aceita_trimestre():
    with pytest.raises(ValueError, match="trimestral"):
        dados.ifdata("2026-08-31")
    with pytest.raises(ValueError, match="relatorio"):
        dados.ifdata("2026-06-30", relatorio=99)


# ----------------------------------------------------------------------------- com internet


@rede
def test_universo_de_fidcs_de_out_2026_do_site():
    """gabrielppires.com/modelos/pd-fidc: 2.885 FIDCs com R$ 809 bi de PL em out/2026.

    O arquivo de out/2026 foi republicado pela CVM em 14/11/2026, e uma nova republicação pode mexer
    nas últimas casas.
    """
    p = credito.painel_fidc("2026-10-31")
    u = credito.universo_fidc(p)
    assert len(u) == pytest.approx(2885, abs=5)
    assert u["pl"].sum() / 1e9 == pytest.approx(809, abs=2)


@rede
def test_credito_judicial_de_out_2026_do_artigo():
    """Artigo "Perda na cota sênior de FIDC": 256 FIDCs com R$ 25,72 bi de crédito judicial em out/2026."""
    p = credito.painel_fidc("2026-10-31")
    j = p[p["judicial"] > 0]
    assert len(j) == pytest.approx(256, abs=2)
    assert j["judicial"].sum() / 1e9 == pytest.approx(25.72, abs=0.1)


@rede
def test_fundos_de_debenture_de_dez_2025_do_artigo():
    """Artigo sobre Basileia e a cauda dos fundos de crédito: 947 fundos com pelo menos R$ 50 mi e 20% do PL
    em debêntures em dez/2025, com R$ 599,9 bi de debêntures e R$ 1.261 bi de PL."""
    d = credito.debentures_por_fundo("2025-12-31")
    f = d[(d["debentures"] >= 50e6) & (d["fracao"] >= 0.2)]
    assert len(f) == 947
    assert f["debentures"].sum() / 1e9 == pytest.approx(599.9, abs=0.05)
    assert f["pl"].sum() / 1e9 == pytest.approx(1261, abs=0.5)


@rede
def test_ifdata_resumo_dos_conglomerados():
    d = dados.ifdata("2026-06-30", 1)
    assert d["nome"].notna().all() and d["codigo"].nunique() > 1000
    tabela = d.pivot_table(index="nome", columns="coluna", values="saldo")
    maiores = tabela["Ativo Total"].nlargest(5).index.str.upper()
    for banco in ("ITAÚ", "BANCO DO BRASIL", "CAIXA", "BRADESCO", "SANTANDER"):
        assert any(banco in n for n in maiores)
    assert tabela["Índice de Basileia"].median() > 0.1


@rede
def test_informe_diario_e_cadastro():
    cad = dados.cadastro_fundos()
    assert (cad["Tipo_Classe"] == "Classes de Cotas de Fundos FIDC").sum() > 3000
    d = dados.informe_diario("2026-11-01", cnpj=cad["CNPJ_Classe"].iloc[0])
    assert set(d["cnpj"]) <= {cad["CNPJ_Classe"].iloc[0]}
