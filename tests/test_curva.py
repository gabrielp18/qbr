"""Curva de Svensson e curva real das NTN-B do Selic, conferida contra a taxa parâmetro da PREVIC.

O artigo "A taxa parâmetro da PREVIC sobe para 6,61% em 2027, e 94% da média que a define já está dada"
(17/12/2026) refez a tabela de 2026 com
a média de cinco anos das curvas diárias de NTN-B no Selic e chegou a 6,11% no ponto de 12 anos, contra
6,10% publicados pela PREVIC.
"""
import io
import math
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

import qbr
from qbr import calendario as cal
from qbr import juros, titulos

AMOSTRA_SELIC = Path(__file__).parent / "dados" / "NegE_amostra.csv"
CUPOM = 0.02956301


def ntnb_sinteticas(vencimentos_anos):
    """Fluxos de NTN-B (cupom semestral e principal) em anos de 252, para curvas inventadas."""
    T, C = [], []
    for v in vencimentos_anos:
        t = np.arange(v, 0, -0.5)[::-1]
        c = np.full(len(t), CUPOM)
        c[-1] += 1
        T.append(t)
        C.append(c)
    return T, C


def test_svensson_recupera_a_curva_que_gerou_os_precos():
    verdade = juros.Svensson(0.07, -0.02, 0.015, -0.01, tau1=0.7, tau2=5.0)
    T, C = ntnb_sinteticas([1.5, 2, 3, 4, 5, 6, 7, 9, 11, 14, 19, 24, 29, 34])
    precos = [verdade.preco(t, c)[0] for t, c in zip(T, C)]
    c = juros.ajustar_svensson(T, C, precos)
    prazos = np.array([1, 2, 5, 12, 20, 30])
    assert np.abs(c.taxa(prazos) - verdade.taxa(prazos)).max() < 1e-8
    assert (c.tau1, c.tau2, c.titulos) == (0.7, 5.0, 14)
    assert c.erro < 1e-4


def test_poucos_titulos_dao_nelson_siegel():
    verdade = juros.Svensson(0.065, 0.01, 0.02, 0.0, tau1=1.5, tau2=math.inf)
    T, C = ntnb_sinteticas([2, 4, 7, 11, 20])
    c = juros.ajustar_svensson(T, C, [verdade.preco(t, x)[0] for t, x in zip(T, C)])
    assert math.isinf(c.tau2) and c.b3 == 0
    assert c.taxa(12.0) == pytest.approx(verdade.taxa(12.0), abs=1e-9)


def test_taxa_a_termo_e_desconto():
    c = juros.Svensson(0.07, -0.02, 0.015, -0.01, tau1=0.7, tau2=5.0)
    f = c.taxa_a_termo(5.0, 10.0)
    assert (1 + c.taxa(10.0)) ** 10 == pytest.approx((1 + c.taxa(5.0)) ** 5 * (1 + f) ** 5)
    assert c.desconto(np.array([0.0, 1.0]))[0] == pytest.approx(1.0)
    tab = juros.taxas_zero(pd.DataFrame([c.parametros()], index=pd.DatetimeIndex(["2026-12-03"])), [1, 12])
    assert tab.loc["2026-12-03", 12.0] == pytest.approx(c.taxa(12.0))


@pytest.fixture(scope="module")
def negocios():
    class Resposta:
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("NegE202612.CSV", AMOSTRA_SELIC.read_bytes())
        content = buf.getvalue()

    mp = pytest.MonkeyPatch()
    mp.setattr("qbr.dados.selic.obter", lambda *a, **k: Resposta())
    d = qbr.dados.negociacoes_selic("2026-12-01", "2026-12-31", cache=False)
    mp.undo()
    return d


def test_leitura_dos_negocios_do_selic(negocios):
    assert negocios["liquidacao"].dt.strftime("%d/%m").unique().tolist() == ["04/12", "14/12"]
    assert set(negocios["codigo"]) == {"760199", "760198", "210100"}
    b = negocios[(negocios["codigo"] == "760199") & (negocios["liquidacao"] == "2026-12-04")]
    assert b["vencimento"].min() == pd.Timestamp("2027-05-15") and len(b) == 14
    assert b["vna"].unique().tolist() == [4773.005413]  # VNA de 15/11/2026
    assert negocios.loc[negocios["titulo"] == "LFT", "vna"].unique().tolist() == [20500.706813]


def test_curva_de_um_pregao_sem_rede(negocios):
    """Negócios liquidados em 14/12/2026 (pregão de 11/12), com o IPCA de novembro já divulgado."""
    nov = pd.Series([0.36], index=pd.to_datetime(["2026-11-01"]))
    c = juros.curva_ntnb("2026-12-11", negocios=negocios, ipca=nov)
    assert c.titulos >= 10 and c.erro < 5
    assert 0.070 < c.taxa(12.0) < 0.076
    # a taxa de cada título pela curva fica a poucos pontos-base da taxa do negócio
    b = negocios[(negocios["codigo"] == "760199") & (negocios["liquidacao"] == "2026-12-14")]
    vna = titulos.vna_ntnb("2026-12-14", indice=pd.Series([1614.62, 7706.59], index=pd.to_datetime(["2000-06-01", "2026-10-01"])),
                           ipca=nov)
    longos = b[(b["vencimento"] - b["liquidacao"]).dt.days > 365.25]
    for r in longos.itertuples():
        y = titulos.taxa("NTN-B", r.pu_medio, r.liquidacao, r.vencimento, vna=vna)
        f = titulos.fluxos("NTN-B", r.liquidacao, r.vencimento)
        y_curva = titulos.taxa("NTN-B", vna * c.preco(f["prazo"], f["valor"])[0], r.liquidacao, r.vencimento, vna=vna)
        assert abs(y - y_curva) < 0.0010, r.vencimento


# Taxa parâmetro da PREVIC de 2026 (Orientação MPS 3/2026), % ao ano, por ponto da curva em anos
PREVIC_2026 = {2.0: 6.23, 5.0: 6.08, 10.0: 6.09, 12.0: 6.10, 15.0: 6.11, 20.0: 6.12, 30.0: 6.14}


def media_de_abril_a_abril(z, ano):
    base = cal.dia_util_ou_seguinte(f"{ano}-04-01")
    return z[(z.index > base - pd.DateOffset(years=5)) & (z.index <= base)].mean()


def projecao(z, ano, origem):
    """Tabela vista de ``origem``: os dias já observados e os que faltam com a curva de ``origem`` parada."""
    base = cal.dia_util_ou_seguinte(f"{ano}-04-01")
    obs = z[(z.index > base - pd.DateOffset(years=5)) & (z.index <= origem)]
    falta = cal.dias_uteis(origem + pd.Timedelta(days=1), base + pd.Timedelta(days=1))
    return (obs.sum() + z.loc[:origem].iloc[-1] * falta) / (len(obs) + falta)


@pytest.fixture(scope="module")
def curvas_do_artigo():
    return {vig: juros.curvas_ntnb("2021-03-31", "2026-12-03", calendario_vigente=vig) for vig in (True, False)}


@pytest.mark.rede
def test_taxa_parametro_de_2026_e_a_da_previc(curvas_do_artigo):
    z = juros.taxas_zero(curvas_do_artigo[True], list(PREVIC_2026)) * 100
    tab = media_de_abril_a_abril(z, 2026)
    assert round(tab[12.0], 2) == PREVIC_2026[12.0]
    erros = np.array([(tab[p] - PREVIC_2026[p]) * 100 for p in PREVIC_2026 if p >= 5])
    assert np.sqrt((erros**2).mean()) < 1.5  # pontos-base


@pytest.mark.rede
def test_numeros_do_artigo_com_o_calendario_de_hoje(curvas_do_artigo):
    """O artigo contou todos os dias úteis com o calendário de hoje: 6,11% em 2026, 6,61% em 2027 e 7,29% no dia."""
    z = juros.taxas_zero(curvas_do_artigo[False], [12.0]) * 100
    assert round(media_de_abril_a_abril(z, 2026)[12.0], 2) == 6.11
    assert round(projecao(z, 2027, pd.Timestamp("2026-12-03"))[12.0], 2) == 6.61
    assert round(z.loc["2026-12-03", 12.0], 2) == 7.29
    # com o calendário em vigor em cada data, a projeção de 2027 fica um centésimo abaixo
    zv = juros.taxas_zero(curvas_do_artigo[True], [12.0]) * 100
    assert round(projecao(zv, 2027, pd.Timestamp("2026-12-03"))[12.0], 2) == 6.60


def test_componentes_somam_a_taxa():
    c = juros.Svensson(0.069, 0.129, -0.152, 0.022, 0.3, 2.5)
    prazos = np.array([0.5, 1, 5, 12, 30])
    comp = c.componentes(prazos)
    assert comp["taxa"].to_numpy() == pytest.approx(c.taxa(prazos))
    assert (comp["nivel"] == 0.069).all()
    ns = juros.Svensson(0.07, 0.02, -0.01, 0.5, 1.0, math.inf)
    assert (ns.componentes([1, 10])["curvatura2"] == 0).all()


def test_residuos_de_um_pregao_sem_rede(negocios):
    nov = pd.Series([0.36], index=pd.to_datetime(["2026-11-01"]))
    r = juros.residuos_ntnb("2026-12-11", negocios=negocios, ipca=nov)
    c = juros.curva_ntnb("2026-12-11", negocios=negocios, ipca=nov)
    assert r.attrs["curva"] == c and r.attrs["data"] == pd.Timestamp("2026-12-11")
    assert len(r) == c.titulos and r["vencimento"].is_monotonic_increasing
    assert (r["residuo"].abs() < 15).all() and (r["duration"] < r["prazo"]).all()
    assert r["residuo"].to_numpy() == pytest.approx((r["taxa"] - r["taxa_curva"]).to_numpy() * 1e4)
    # a taxa de cada linha é a de qbr.titulos.taxa com o VNA do dia
    vna = titulos.vna_ntnb("2026-12-14", indice=pd.Series([1614.62, 7706.59], index=pd.to_datetime(["2000-06-01", "2026-10-01"])),
                           ipca=nov)
    ultimo = r.iloc[-1]
    b = negocios[(negocios["codigo"] == "760199") & (negocios["liquidacao"] == "2026-12-14")
                 & (negocios["vencimento"] == ultimo["vencimento"])]
    assert titulos.taxa("NTN-B", b["pu_medio"].iloc[0], "2026-12-14", ultimo["vencimento"], vna=vna) == \
        pytest.approx(ultimo["taxa"], abs=2e-6)
    with pytest.raises(ValueError):
        juros.residuos_ntnb("2026-12-11", negocios=negocios.iloc[:0], ipca=nov)
