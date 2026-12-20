"""Vasicek e CIR, conferidos contra o artigo "O CDI fecha metade da distância até a média em três anos" (18/12/2026)."""
import math

import numpy as np
import pandas as pd
import pytest

from qbr import calendario as cal
from qbr import juros


def aa(r):
    return round(float(np.expm1(r)) * 100, 2)


def simular_vasicek(kappa, theta, sigma, r0, n, dt, semente):
    g = np.random.default_rng(semente)
    m, sd = math.exp(-kappa * dt), sigma * math.sqrt((1 - math.exp(-2 * kappa * dt)) / (2 * kappa))
    r = np.empty(n)
    r[0] = r0
    for i in range(1, n):
        r[i] = theta + (r[i - 1] - theta) * m + sd * g.standard_normal()
    return r


def test_vasicek_recupera_os_parametros_de_uma_serie_longa():
    r = simular_vasicek(0.3, 0.10, 0.015, 0.13, 20_000, 1 / 12, 7)
    v = juros.vasicek(r)
    assert v.kappa == pytest.approx(0.3, rel=0.1)
    assert v.theta == pytest.approx(0.10, abs=0.003)
    assert v.sigma == pytest.approx(0.015, rel=0.03)


def test_sem_volatilidade_o_preco_e_o_desconto_pelo_caminho_esperado():
    r0, tau = 0.13, 5.0
    B = (1 - math.exp(-0.25 * tau)) / 0.25
    sem_risco = 1000 * math.exp(-(0.10 * tau + (r0 - 0.10) * B))
    # no CIR o expoente é 2 kappa theta / sigma², e um sigma pequeno demais estoura a precisão do float
    for modelo, sigma, tol in (("Vasicek", 1e-6, 1e-9), ("CIR", 1e-3, 1e-5)):
        m = juros.ModeloDeJuro(modelo, kappa=0.25, theta=0.10, sigma=sigma, dt=1 / 12)
        assert m.pu(r0, tau) == pytest.approx(sem_risco, rel=tol)


def test_theta_implicito_refaz_a_media_que_gerou_os_precos():
    m = juros.ModeloDeJuro("Vasicek", kappa=0.235, theta=0.12, sigma=0.0147, dt=1 / 12)
    tau = np.array([0.05, 1.05, 2.03, 4.02, 5.02])
    assert m.theta_implicito(0.128, tau, m.com_theta(0.145).pu(0.128, tau)) == pytest.approx(0.145, abs=1e-7)


def test_esperanca_e_desvio():
    m = juros.ModeloDeJuro("Vasicek", kappa=0.235, theta=0.0913, sigma=0.0147, dt=1 / 12)
    assert m.esperanca(0.128, 0.0) == pytest.approx(0.128)
    assert m.esperanca(0.128, 200.0) == pytest.approx(0.0913)
    assert m.desvio(0.128, 200.0) == pytest.approx(0.0147 / math.sqrt(2 * 0.235))
    assert m.meia_vida == pytest.approx(math.log(2) / 0.235)
    assert m.taxa(0.128, 1.0) == pytest.approx(m.pu(0.128, 1.0, face=1) ** -1 - 1)


@pytest.mark.rede
def test_numeros_do_artigo():
    cdi = juros.cdi_diario("2003-01-01", "2026-12-14")
    r = juros.juro_continuo(cdi)
    mensal = r.resample("ME").last().dropna().to_numpy()
    r0 = float(r.iloc[-1])
    assert len(cdi) == 6015 and len(mensal) == 288 and aa(r0) == 13.65

    v = juros.vasicek(mensal)
    assert (round(v.kappa, 3), aa(v.theta), round(v.sigma * 100, 2), round(v.meia_vida, 2)) == (0.235, 9.56, 1.47, 2.95)
    assert round(v.log_verossimilhanca, 1) == 1162.5
    assert [aa(v.esperanca(r0, h)) for h in (1, 2, 3, 5)] == [12.78, 12.10, 11.56, 10.81]

    c = juros.cir(mensal)
    assert (round(c.kappa, 3), aa(c.theta), round(c.sigma, 4), round(c.meia_vida, 2)) == (0.140, 8.28, 0.0486, 4.94)
    assert round(c.log_verossimilhanca, 1) == 1150.9 and round(c.feller, 2) == 9.47

    # as cinco LTN do Tesouro Direto em 14/12/2026 (PU base)
    venc = ["2027-01-01", "2028-01-01", "2029-01-01", "2031-01-01", "2032-01-01"]
    tau = np.array([cal.dias_uteis("2026-12-14", x) for x in venc]) / 252
    pu = np.array([993.41, 873.42, 766.95, 584.13, 508.09])
    assert np.round(v.pu(r0, tau), 2).tolist() == [993.43, 878.40, 783.10, 630.60, 568.80]
    assert aa(v.theta_implicito(r0, tau, pu)) == 15.66
    assert aa(c.theta_implicito(r0, tau, pu)) == 16.77


VASICEK = juros.ModeloDeJuro("Vasicek", 0.235, 0.0912, 0.0141, 1 / 12)
CIR = juros.ModeloDeJuro("CIR", 0.14, 0.0797, 0.0486, 1 / 12)


def test_distribuicao_exata():
    d = VASICEK.distribuicao(0.128, [1, 5])
    assert d[0.5].to_numpy() == pytest.approx(d["esperanca"].to_numpy())
    assert (d[0.95] - d[0.5]).to_numpy() == pytest.approx(1.6448536 * d["desvio"].to_numpy(), rel=1e-6)
    c = CIR.distribuicao(0.128, [0.5, 5, 30])
    assert (c[0.05] > 0).all()  # o CIR não fica negativo
    assert (c[0.05] < c[0.5]).all() and (c[0.5] < c[0.95]).all()
    from scipy import stats

    e, k, graus = CIR._transicao(5.0)
    assert stats.ncx2.mean(graus, 2 * k * 0.128 * e) / (2 * k) == pytest.approx(CIR.esperanca(0.128, 5.0))
    with pytest.raises(ValueError):
        VASICEK.distribuicao(0.1, [0, 1])


@pytest.mark.parametrize("modelo", [VASICEK, CIR], ids=["Vasicek", "CIR"])
def test_simulacao_exata_bate_com_a_distribuicao(modelo):
    sim = modelo.simular(0.128, 5, caminhos=20000, semente=7)
    assert sim.shape == (61, 20000) and (sim.iloc[0] == 0.128).all()
    fim = sim.iloc[-1]
    erro_padrao = modelo.desvio(0.128, 5) / math.sqrt(20000)
    assert fim.mean() == pytest.approx(modelo.esperanca(0.128, 5), abs=4 * erro_padrao)
    assert fim.std() == pytest.approx(modelo.desvio(0.128, 5), rel=0.03)
    pd.testing.assert_frame_equal(modelo.simular(0.1, 1, caminhos=5, semente=3), modelo.simular(0.1, 1, caminhos=5, semente=3))


def test_cir_simulado_nao_fica_negativo():
    assert (CIR.simular(0.02, 10, caminhos=2000, semente=1).to_numpy() >= 0).all()
