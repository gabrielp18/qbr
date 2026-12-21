"""Risco: VaR, backtest, drawdown e Sharpe contra resposta conhecida, sem rede."""
import math

import numpy as np
import pandas as pd
import pytest
from scipy import stats

from qbr import risco


def _retornos(n=1500, semente=0, vol=0.01):
    rng = np.random.default_rng(semente)
    return pd.Series(rng.normal(0, vol, n), index=pd.bdate_range("2015-01-01", periods=n))


# ----------------------------------------------------------------------------- VaR e ES


def test_var_historico_no_exemplo_da_docstring():
    r = [-0.03, -0.02, -0.01] + [0.0] * 97
    v = risco.var_es(r, 0.97)
    assert v["var"] == pytest.approx(0.01) and v["es"] == pytest.approx(0.02)
    v = risco.var_es(r, 0.99)
    assert v["var"] == pytest.approx(0.03) and v["es"] == pytest.approx(0.03)


def test_ewma_e_normal_com_a_variancia_ewma():
    r = _retornos(400)
    lam = 0.94
    v2 = float(np.var(r[:30]))
    for x in r:
        v2 = lam * v2 + (1 - lam) * x ** 2
    v = risco.var_es(r, 0.99, metodo="ewma")
    z = stats.norm.ppf(0.99)
    assert v["var"] == pytest.approx(z * math.sqrt(v2), rel=1e-6)
    assert v["es"] == pytest.approx(math.sqrt(v2) * stats.norm.pdf(z) / 0.01, rel=1e-6)


def test_ponderado_com_lam_perto_de_1_e_o_historico():
    r = _retornos(550, semente=3)  # 1% de 550 não é inteiro: o quantil não cai na fronteira entre dois dias
    h = risco.var_es(r, 0.99)
    p = risco.var_es(r, 0.99, metodo="ponderado", lam=1 - 1e-9)
    piores = np.sort(r.to_numpy())[:6]
    assert p["var"] == pytest.approx(h["var"], rel=1e-6) == -piores[5]
    assert h["es"] == pytest.approx(-piores.mean())  # o histórico: média dos 6 piores
    assert p["es"] == pytest.approx(-(piores[:5].sum() + 0.5 * piores[5]) / 5.5, rel=1e-6)  # 1% exato da massa
    with pytest.raises(ValueError):
        risco.var_es(r, 0.99, metodo="ponderado", lam=1.0)


def test_metodos_convergem_para_o_quantil_normal():
    r = _retornos(20000, semente=1)
    z = stats.norm.ppf(0.99) * 0.01
    for m in risco.METODOS:
        v = risco.var_es(r, 0.99, metodo=m)
        assert v["var"] == pytest.approx(z, rel=0.12), m
        assert v["es"] > v["var"]


def test_var_es_recusa_entrada_invalida():
    with pytest.raises(ValueError):
        risco.var_es(_retornos(100), 0.4)
    with pytest.raises(ValueError):
        risco.var_es(_retornos(10))
    with pytest.raises(ValueError):
        risco.var_es(_retornos(100), metodo="monte carlo")


def test_previsao_usa_so_o_passado():
    r = _retornos(400, semente=2)
    p = risco.previsao_var(r, 0.99, janela=250)
    assert len(p) == 150 and p.index[0] == r.index[250]
    assert p["var"].iloc[0] == pytest.approx(risco.var_es(r.iloc[:250], 0.99)["var"])
    assert p["var"].iloc[-1] == pytest.approx(risco.var_es(r.iloc[-251:-1], 0.99)["var"])
    assert (p["violacao"] == (p["retorno"] < -p["var"])).all()
    assert p.attrs["nivel"] == 0.99 and p.attrs["metodo"] == "historico"


def test_conformal_corrige_a_taxa_de_violacao():
    rng = np.random.default_rng(5)
    vol = np.where(np.arange(5000) % 1000 < 500, 0.005, 0.02)  # regimes de volatilidade
    r = pd.Series(rng.normal(0, vol), index=pd.bdate_range("2000-01-03", periods=5000))
    comum = risco.previsao_var(r, 0.99)
    conformal = risco.previsao_var(r, 0.99, conformal=True)
    assert abs(conformal["violacao"].mean() - 0.01) < abs(comum["violacao"].mean() - 0.01)
    assert abs(conformal["violacao"].mean() - 0.01) < 0.002
    assert conformal["nivel_usado"].nunique() > 1


# ----------------------------------------------------------------------------- backtest


def test_kupiec_contra_a_formula():
    v = np.zeros(1000, dtype=bool)
    v[:20] = True
    k = risco.kupiec(v, 0.99)
    pi = 0.02
    lr = -2 * (980 * math.log(0.99) + 20 * math.log(0.01) - 980 * math.log(1 - pi) - 20 * math.log(pi))
    assert k["estatistica"] == pytest.approx(lr) and k["p_valor"] == pytest.approx(stats.chi2.sf(lr, 1))
    assert k["violacoes"] == 20 and k["esperadas"] == pytest.approx(10.0)
    assert risco.kupiec(np.r_[np.ones(10), np.zeros(990)].astype(bool), 0.99)["p_valor"] == pytest.approx(1.0)


def test_christoffersen_ve_violacoes_em_grupo():
    espalhadas = np.zeros(1000, dtype=bool)
    espalhadas[::100] = True
    juntas = np.zeros(1000, dtype=bool)
    juntas[500:510] = True
    a, b = risco.christoffersen(espalhadas), risco.christoffersen(juntas)
    assert a["seguidas"] == 0 and b["seguidas"] == 9
    assert b["apos_violacao"] == pytest.approx(0.9) and b["p_valor"] < 1e-6 < a["p_valor"]


def test_semaforo_de_basileia():
    v = np.zeros(300, dtype=bool)
    v[[10, 20, 30, 40, 50]] = True
    z = risco.semaforo(v)
    assert z["violacoes"].iloc[-1] == 1 and z["violacoes"].max() == 5  # a janela final ainda pega o dia 50
    assert set(z["zona"].dropna()) == {"verde", "amarelo"} and z["zona"].isna().sum() == 249 and z["zona"].iloc[249] == "amarelo"
    assert risco.ZONAS["vermelho"][0] == 10


def test_backtest_junta_os_modelos():
    r = _retornos(800, semente=4)
    prev = {"historico": risco.previsao_var(r), "ewma": risco.previsao_var(r, metodo="ewma")}
    t = risco.backtest(prev)
    assert list(t.index) == ["historico", "ewma"] and (t["dias"] == 550).all()
    assert t.loc["ewma", "violacoes"] == int(prev["ewma"]["violacao"].sum())
    assert t.loc["ewma", "p_kupiec"] == pytest.approx(risco.kupiec(prev["ewma"]["violacao"])["p_valor"])


# ----------------------------------------------------------------------------- drawdown e Sharpe


def test_drawdown_e_maiores_quedas():
    valor = pd.Series([100, 110, 99, 120, 90, 96, 125, 100.0], index=pd.bdate_range("2026-01-01", periods=8))
    d = risco.drawdown(valor)
    assert d["drawdown"].min() == pytest.approx(90 / 120 - 1) and d["pico"].iloc[4] == 120
    q = risco.maiores_quedas(valor, 3)
    assert list(q["queda"]) == pytest.approx([90 / 120 - 1, 100 / 125 - 1, 99 / 110 - 1])
    assert q.loc[1, "inicio"] == valor.index[3] and q.loc[1, "recuperacao"] == valor.index[6]
    assert q.loc[1, "ate_o_fundo"] == 1 and q.loc[1, "ate_recuperar"] == 3
    assert pd.isna(q.loc[2, "recuperacao"])
    por_retorno = risco.drawdown(valor.pct_change().dropna(), retornos=True)
    assert por_retorno["drawdown"].min() == pytest.approx(90 / 120 - 1)


def test_sharpe_sem_autocorrelacao_e_o_convencional():
    r = _retornos(2520, semente=6) + 0.0004
    s = risco.sharpe(r, defasagens=0)
    conv = r.mean() / r.std() * math.sqrt(252)
    assert s["convencional"] == pytest.approx(conv, rel=1e-6) and s["sharpe"] == pytest.approx(conv, rel=1e-6)
    assert s["erro_padrao"] == pytest.approx(math.sqrt((1 + conv ** 2 / 252 / 2) / 2520 * 252), rel=0.05)
    assert s["inferior"] < s["sharpe"] < s["superior"]


def test_sharpe_de_serie_suavizada_cai_com_o_ajuste_de_lo():
    rng = np.random.default_rng(7)
    e = rng.normal(0.0005, 0.01, 3000)
    suave = pd.Series(np.convolve(e, np.ones(4) / 4, mode="valid"))
    s = risco.sharpe(suave)
    assert s["autocorrelacao"] > 0.5 and s["sharpe"] < 0.7 * s["convencional"]


def test_sharpe_desconta_o_livre_de_risco():
    r = _retornos(600, semente=8) + 0.0006
    cdi = pd.Series(0.0004, index=r.index)
    assert risco.sharpe(r, cdi, defasagens=0)["convencional"] == pytest.approx(
        risco.sharpe(r - 0.0004, defasagens=0)["convencional"])


def test_resumo_desempenho():
    r = pd.DataFrame({"a": _retornos(600, semente=9) + 0.0005, "b": _retornos(600, semente=10)})
    t = risco.resumo_desempenho(r)
    assert list(t.index) == ["a", "b"] and (t["n"] == 600).all()
    assert t.loc["a", "var_99"] == pytest.approx(risco.var_es(r["a"])["var"])
    assert t.loc["a", "maior_queda"] == pytest.approx(risco.drawdown(r["a"], retornos=True)["drawdown"].min())
