"""Preço, taxa, fluxos e VNA dos títulos públicos, conferidos contra o Tesouro Direto e o Selic.

A amostra em ``dados/PrecoTaxaTesouroDireto_amostra.csv`` são as linhas de 01/06/2023, 26/12/2023 e
14/12/2026 do arquivo de preços e taxas do Tesouro Direto (Tesouro Transparente), como publicado.
"""
import math
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import qbr
from qbr import calendario as cal
from qbr import titulos as T

AMOSTRA = Path(__file__).parent / "dados" / "PrecoTaxaTesouroDireto_amostra.csv"


@pytest.fixture(scope="module")
def td():
    """A amostra lida pela própria :func:`qbr.dados.tesouro_direto`, sem rede."""
    class Resposta:
        content = AMOSTRA.read_bytes()

    mp = pytest.MonkeyPatch()
    mp.setattr("qbr.dados.tesouro.obter", lambda *a, **k: Resposta())
    d = qbr.dados.tesouro_direto(cache=False)
    mp.undo()
    return d


def centavos(x):
    return math.floor(x * 100 + 1e-9) / 100


def liquidacao(data, lado):
    """Compra liquida no dia útil seguinte e venda no mesmo dia (desde 13/09/2021)."""
    return cal.somar_dias_uteis(data, 1) if lado == "compra" else data


def test_leitura_do_tesouro_direto(td):
    assert set(td["titulo"]) == {"LTN", "NTN-F", "NTN-B", "NTN-B Principal", "Renda+", "Educa+", "LFT"}
    assert td["data"].dt.strftime("%Y-%m-%d").unique().tolist() == ["2023-06-01", "2023-12-26", "2026-12-14"]
    ltn32 = td[(td["titulo"] == "LTN") & (td["vencimento"] == "2032-01-01") & (td["data"] == "2026-12-14")].iloc[0]
    assert (ltn32["taxa_venda"], ltn32["pu_venda"], ltn32["pu_base"]) == (14.44, 508.09, 508.09)


@pytest.mark.parametrize("lado", ["compra", "venda"])
def test_prefixados_batem_ao_centavo(td, lado):
    """LTN e NTN-F: o PU calculado pela taxa publicada é o PU publicado, nos três dias e nas duas pontas."""
    p = td[td["titulo"].isin(["LTN", "NTN-F"])]
    assert len(p) == 29
    for r in p.itertuples():
        calc = T.pu(r.titulo, getattr(r, f"taxa_{lado}") / 100, liquidacao(r.data, lado), r.vencimento)
        assert centavos(calc) == getattr(r, f"pu_{lado}"), (r.titulo, r.data, r.vencimento)


def vna_implicito(td, data, lado):
    """Intervalo de VNA que refaz o PU de todas as NTN-B Principal do dia."""
    lo, hi = 0.0, math.inf
    liq = liquidacao(data, lado)
    for r in td[(td["data"] == data) & (td["titulo"] == "NTN-B Principal")].itertuples():
        c = T.cotacao("NTN-B Principal", getattr(r, f"taxa_{lado}") / 100, liq, r.vencimento)
        pu_ = getattr(r, f"pu_{lado}")
        lo, hi = max(lo, pu_ * 100 / c), min(hi, (pu_ + 0.01) * 100 / c)
    return lo, hi


@pytest.mark.parametrize("lado", ["compra", "venda"])
def test_titulos_de_inflacao_com_o_vna_do_dia(td, lado):
    """NTN-B, Renda+ e Educa+: com o VNA que as NTN-B Principal embutem, o PU fica a no máximo 1 centavo."""
    n = 0
    for data in td["data"].unique():
        lo, hi = vna_implicito(td, data, lado)
        assert lo < hi
        vna = (lo + hi) / 2
        for r in td[(td["data"] == data) & td["titulo"].isin(["NTN-B", "Renda+", "Educa+"])].itertuples():
            calc = T.pu(r.titulo, getattr(r, f"taxa_{lado}") / 100, liquidacao(data, lado), r.vencimento, vna=vna)
            assert abs(centavos(calc) - getattr(r, f"pu_{lado}")) <= 0.0101, (r.titulo, data, r.vencimento)
            n += 1
    assert n == 86  # 27 NTN-B, 24 Renda+ e 35 Educa+ em cada ponta


# Número-índice do IPCA (IBGE, tabela 1737) e VNA oficial da NTN-B no Selic (coluna VALOR PAR)
INDICE = {"2000-06": 1614.62, "2026-07": 7657.73, "2026-08": 7633.23, "2026-09": 7695.82, "2026-10": 7706.59,
          "2026-11": 7734.33}
VNA_SELIC = {"2026-08-15": 4742.744422, "2026-09-15": 4727.570573, "2026-10-15": 4766.335112,
             "2026-11-15": 4773.005413, "2026-12-15": 4790.185926}


def indice():
    return pd.Series(INDICE.values(), index=pd.to_datetime(list(INDICE)))


@pytest.mark.parametrize("dia", VNA_SELIC)
def test_vna_do_dia_15_e_o_oficial_do_selic(dia):
    assert T.vna_ntnb(dia, indice=indice()) == VNA_SELIC[dia]


def test_vna_entre_dois_dias_15_bate_com_o_tesouro_direto(td):
    """Em 14/12/2026 o IPCA de novembro (0,36%) já tinha saído, e o VNA projetado é o dos preços do dia."""
    ipca_nov = pd.Series([0.36], index=pd.to_datetime(["2026-11-01"]))
    lo, hi = vna_implicito(td, pd.Timestamp("2026-12-14"), "venda")
    vna = T.vna_ntnb("2026-12-14", indice=indice(), ipca=ipca_nov)
    assert vna == 4789.614476
    assert lo <= vna <= hi
    lo, hi = vna_implicito(td, pd.Timestamp("2026-12-14"), "compra")  # liquida em 15/12, no dia 15
    assert lo <= T.vna_ntnb("2026-12-15", indice=indice()) <= hi
    # 09/10/2026: o Tesouro Direto já usava o IPCA de setembro, divulgado naquela manhã
    assert T.vna_ntnb("2026-10-09", indice=indice(), projecao=0.82) == 4758.558088


def test_calendario_antes_da_lei_do_20_de_novembro(td):
    """Em 01/06/2023 o mercado contava o 20/11 como dia útil: com o calendário de hoje, a LTN 2029 erraria R$ 0,94."""
    r = td[(td["titulo"] == "LTN") & (td["data"] == "2023-06-01") & (td["vencimento"] == "2029-01-01")].iloc[0]
    assert T.fluxos("LTN", "2023-06-01", "2029-01-01")["dias_uteis"].iloc[0] == 1403
    assert cal.dias_uteis("2023-06-01", "2029-01-01") == 1399
    assert centavos(T.pu("LTN", r.taxa_venda / 100, "2023-06-01", "2029-01-01")) == r.pu_venda == 544.96


def test_fluxos():
    f = T.fluxos("NTN-F", "2026-12-14", "2031-01-01")
    assert f["pagamento"].dt.strftime("%m-%d").unique().tolist() == ["01-01", "07-01"]
    assert len(f) == 9 and f["valor"].iloc[0] == pytest.approx(0.04880885) and f["valor"].iloc[-1] == pytest.approx(1.04880885)
    b = T.fluxos("NTN-B", "2026-12-14", "2035-05-15")
    assert b["pagamento"].iloc[0] == pd.Timestamp("2027-05-15") and len(b) == 17
    assert b["valor"].iloc[0] == pytest.approx(0.02956301)
    r = T.fluxos("Renda+", "2026-12-14", "2084-12-15")
    assert len(r) == 240 and r["pagamento"].iloc[0] == pd.Timestamp("2065-01-15")
    assert r["valor"].sum() == pytest.approx(1.0)
    assert len(T.fluxos("Educa+", "2026-12-14", "2040-12-15")) == 60
    assert T.fluxos("LTN", "2032-01-01", "2032-01-01").empty
    # cupom no próprio dia já foi pago
    assert T.fluxos("NTN-B", "2027-05-15", "2035-05-15")["pagamento"].iloc[0] == pd.Timestamp("2027-11-15")


def test_nomes_dos_titulos():
    assert T.titulo("ntnb") == T.titulo("NTN-B") == T.titulo("Tesouro IPCA+ com Juros Semestrais") == "NTN-B"
    assert T.titulo("Tesouro IPCA+") == T.titulo("ntn-b principal") == "NTN-B Principal"
    assert T.titulo("tesouro selic") == "LFT"
    with pytest.raises(ValueError):
        T.titulo("CDB")


def test_taxa_e_o_inverso_do_preco():
    for cod, venc in (("LTN", "2032-01-01"), ("NTN-F", "2035-01-01")):
        p = T.pu(cod, 0.1444, "2026-12-14", venc)
        assert T.taxa(cod, p, "2026-12-14", venc) == pytest.approx(0.1444, abs=2e-8)
    # na NTN-B a cotação é truncada na 4ª casa, o que mexe na 7ª casa da taxa
    p = T.pu("NTN-B", 0.0729, "2026-12-14", "2045-05-15", vna=4789.614476)
    assert T.taxa("NTN-B", p, "2026-12-14", "2045-05-15", vna=4789.614476) == pytest.approx(0.0729, abs=5e-7)
    # a taxa que o artigo do K01 tira do PU de 508,09
    assert T.taxa("LTN", 508.09, "2026-12-14", "2032-01-01") == pytest.approx(0.144404, abs=1e-6)


def test_duration():
    du = cal.dias_uteis("2026-12-14", "2032-01-01")
    assert T.duration("LTN", 0.1444, "2026-12-14", "2032-01-01") == pytest.approx(du / 252)
    assert T.duration_modificada("LTN", 0.1444, "2026-12-14", "2032-01-01") == pytest.approx(du / 252 / 1.1444)
    d = T.duration("NTN-F", 0.1444, "2026-12-14", "2035-01-01")
    assert 4 < d < cal.dias_uteis("2026-12-14", "2035-01-01") / 252
    p = T.pu("LTN", 0.1444, "2026-12-14", "2032-01-01")
    queda = p - T.pu("LTN", 0.1445, "2026-12-14", "2032-01-01")
    assert T.dv01("LTN", 0.1444, "2026-12-14", "2032-01-01") == pytest.approx(queda, rel=2e-3)


def test_arredondar_em_vez_de_truncar_muda_o_centavo():
    """A taxa 13,67 vira 0,13669999... no float, e o PU tem de sair igual ao da taxa exata."""
    assert T.pu("LTN", 13.67 / 100, "2026-12-14", "2027-01-01") == T.pu("LTN", 0.1367, "2026-12-14", "2027-01-01")


@pytest.mark.rede
def test_vna_lft_e_o_oficial_do_selic():
    """VALOR PAR da LFT nos negócios do Selic: o VNA do próprio dia, pela Selic diária desde 01/07/2000."""
    assert T.vna_lft("2026-12-01") == 20407.237239
    neg = qbr.dados.negociacoes_selic("2026-06-01", "2026-06-30", titulo="LFT")
    for liq, v in neg.groupby("liquidacao")["vna"].first().items():
        assert T.vna_lft(liq) == v


@pytest.mark.rede
def test_vna_ntnb_com_o_indice_do_ibge_e_o_do_selic():
    neg = qbr.dados.negociacoes_selic("2025-01-01", "2026-12-15", titulo="NTN-B")
    oficial = neg[neg["codigo"] == "760199"].groupby("liquidacao")["vna"].first()
    idx = qbr.dados.ipca_indice()
    for liq, v in oficial.iloc[::10].items():
        ini, _ = T._dia15(liq.date())
        assert T.vna_ntnb(ini, indice=idx) == v


@pytest.mark.rede
def test_variacao_de_duas_casas_encadeada_erra_o_vna():
    """Pela série 433 do SGS, encadeada mês a mês, o VNA de 15/12/2026 sai uns R$ 0,07 acima do oficial."""
    from decimal import ROUND_DOWN, Decimal

    ipca = qbr.dados.sgs(433, "2000-07-01", "2026-11-30")
    v = Decimal(1000)
    for x in ipca:
        v = (v * (1 + Decimal(repr(x)) / 100)).quantize(Decimal("0.000001"), rounding=ROUND_DOWN)
    assert 0.03 < float(v) - 4790.185926 < 0.12


def test_convexidade_da_ltn_e_a_formula_fechada():
    t, y = cal.dias_uteis("2026-12-14", "2032-01-01") / 252, 0.1444
    assert T.convexidade("LTN", y, "2026-12-14", "2032-01-01") == pytest.approx(t * (t + 1) / (1 + y) ** 2)


def test_convexidade_e_a_segunda_derivada_do_preco():
    f = T.fluxos("NTN-F", "2026-12-14", "2035-01-01")
    t, v = f["prazo"].to_numpy(), f["valor"].to_numpy()

    def preco(y):
        return np.sum(v * (1 + y) ** -t)

    y, h = 0.138, 1e-4
    segunda = (preco(y + h) - 2 * preco(y) + preco(y - h)) / h**2 / preco(y)
    assert T.convexidade("NTN-F", y, "2026-12-14", "2035-01-01") == pytest.approx(segunda, rel=1e-5)


def test_sensibilidade():
    s = T.sensibilidade("LTN", 0.1444, "2026-12-14", "2032-01-01")
    assert len(s) == 25 and s["choque_pb"].iloc[0] == -300 and s["choque_pb"].iloc[-1] == 300
    zero = s[s["choque_pb"] == 0].iloc[0]
    assert zero["pu"] == 508.099181 and zero["variacao"] == 0 and s.attrs["pu"] == 508.099181
    # a convexidade fecha quase toda a distância entre a reta da duration e o preço
    for _, r in s[s["choque_pb"].abs() == 300].iterrows():
        assert abs(r["variacao_convexidade"] - r["variacao"]) < abs(r["variacao_duration"] - r["variacao"]) / 5
    assert s["variacao"].iloc[0] > -s["variacao"].iloc[-1]  # o preço sobe mais do que cai
    b = T.sensibilidade("NTN-B", 0.0729, "2026-12-15", "2050-08-15", choques=[0], vna=4790.185926)
    assert b["pu"].iloc[0] == T.pu("NTN-B", 0.0729, "2026-12-15", "2050-08-15", vna=4790.185926)


def test_vnas_ntnb_sao_os_do_selic():
    v = T.vnas_ntnb("2026-08-01", indice=indice())
    assert {d.strftime("%Y-%m-%d"): x for d, x in v.items()} == VNA_SELIC
    meio = T.vnas_ntnb("2026-09-01", "2026-10-20", indice=indice())
    assert meio.index.strftime("%d/%m").tolist() == ["15/09", "15/10"]
