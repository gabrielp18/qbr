"""Estatística: regressão, bootstrap em blocos e testes múltiplos contra resposta conhecida, sem rede."""
import numpy as np
import pandas as pd
import pytest

from qbr import estat


def _dados(n=500, semente=0):
    rng = np.random.default_rng(semente)
    x = rng.normal(size=n)
    y = 0.5 + 2.0 * x + rng.normal(size=n)
    idx = pd.bdate_range("2020-01-01", periods=n)
    return pd.Series(y, index=idx, name="y"), pd.Series(x, index=idx, name="x")


# ----------------------------------------------------------------------------- regressão


def test_ols_classico_igual_a_formula_fechada():
    y, x = _dados()
    r = estat.ols(y, x, erro="classico")
    X = np.column_stack([np.ones(len(x)), x])
    b = np.linalg.solve(X.T @ X, X.T @ y.to_numpy())
    e = y.to_numpy() - X @ b
    se = np.sqrt(np.diag(np.linalg.inv(X.T @ X)) * (e @ e) / (len(y) - 2))
    assert r.tabela["coef"].to_numpy() == pytest.approx(b)
    assert r.tabela["erro_padrao"].to_numpy() == pytest.approx(se)
    assert list(r.tabela.index) == ["constante", "x"] and r.n == 500 and r.defasagens == 0
    assert r.r2 == pytest.approx(1 - (e @ e) / ((y - y.mean()) ** 2).sum())


def test_white_e_newey_west_sem_defasagem_sao_iguais():
    y, x = _dados(semente=1)
    w = estat.ols(y, x, erro="white")
    h = estat.ols(y, x, erro="hac", defasagens=0)
    assert w.tabela["erro_padrao"].to_numpy() == pytest.approx(h.tabela["erro_padrao"].to_numpy())


def test_white_ve_heterocedasticidade():
    rng = np.random.default_rng(2)
    x = rng.normal(size=4000)
    y = x + rng.normal(size=4000) * np.abs(x) * 2  # o erro cresce com |x|
    c, w = estat.ols(y, x, erro="classico"), estat.ols(y, x, erro="white")
    assert w.tabela.loc["x", "erro_padrao"] > 1.4 * c.tabela.loc["x", "erro_padrao"]


def test_newey_west_ve_autocorrelacao():
    rng = np.random.default_rng(3)
    n = 3000
    x = np.convolve(rng.normal(size=n + 9), np.ones(10), "valid")
    u = np.convolve(rng.normal(size=n + 9), np.ones(10), "valid")
    c, h = estat.ols(x + u, x, erro="classico"), estat.ols(x + u, x, erro="hac", defasagens=20)
    assert h.tabela.loc["x", "erro_padrao"] > 2 * c.tabela.loc["x", "erro_padrao"]


def test_defasagens_automaticas():
    assert estat.defasagens_automaticas(100) == 4 and estat.defasagens_automaticas(4186) == 9
    y, x = _dados(1000)
    assert estat.ols(y, x).defasagens == estat.defasagens_automaticas(1000)


def test_ols_alinha_pelo_indice_e_tira_ausentes():
    y, x = _dados(200, semente=4)
    y2 = y.copy()
    y2.iloc[:10] = np.nan
    r = estat.ols(y2, x.iloc[::-1], erro="classico")
    s = estat.ols(y.iloc[10:], x.iloc[10:], erro="classico")
    assert r.n == 190 and r.tabela["coef"].to_numpy() == pytest.approx(s.tabela["coef"].to_numpy())
    with pytest.raises(ValueError):
        estat.ols(y, pd.concat([x, x]))


def test_prever_e_sem_constante():
    y, x = _dados(300, semente=5)
    r = estat.ols(y, {"x": x})
    b0, b1 = r.tabela["coef"]
    assert r.prever(pd.DataFrame({"x": [0.0, 1.0]})).to_numpy() == pytest.approx([b0, b0 + b1])
    assert r.prever().to_numpy() == pytest.approx((y - r.residuos).to_numpy())
    sem = estat.ols(y, x, constante=False)
    assert list(sem.tabela.index) == ["x"]
    with pytest.raises(ValueError):
        estat.ols(y, x, erro="robusto")


# ----------------------------------------------------------------------------- bootstrap


def test_indices_blocos_circulares_e_estacionarios():
    i = estat.indices_blocos(12, 4, semente=1)
    assert len(i) == 12 and set(np.diff(i).tolist()) <= {1, -11} | set(range(-12, 13))
    for bloco in i.reshape(3, 4):
        assert all((b - a) % 12 == 1 for a, b in zip(bloco[:-1], bloco[1:]))
    e = estat.indices_blocos(5000, 20, tipo="estacionario", semente=2)
    saltos = np.mean(np.diff(e) % 5000 != 1)
    assert saltos == pytest.approx(1 / 20, abs=0.01)
    with pytest.raises(ValueError):
        estat.indices_blocos(10, 3, tipo="movel")


def test_bootstrap_da_media_sem_autocorrelacao():
    rng = np.random.default_rng(6)
    x = rng.normal(0.1, 1.0, 2000)
    b = estat.bootstrap_blocos(x, bloco=1, reamostras=2000, semente=1)
    assert b["estimativa"] == pytest.approx(x.mean())
    assert b["erro_padrao"] == pytest.approx(x.std() / np.sqrt(2000), rel=0.08)
    assert b["inferior"] < x.mean() < b["superior"] and b["bloco"] == 1


def test_bloco_alarga_o_intervalo_de_serie_autocorrelacionada():
    rng = np.random.default_rng(7)
    x = np.convolve(rng.normal(size=3020), np.ones(20) / 20, "valid")
    um = estat.bootstrap_blocos(x, bloco=1, reamostras=500, semente=1)
    cinquenta = estat.bootstrap_blocos(x, bloco=50, reamostras=500, semente=1)
    assert cinquenta["erro_padrao"] > 2.5 * um["erro_padrao"]
    assert estat.bootstrap_blocos(x, reamostras=10, semente=1)["bloco"] == int(np.ceil(len(x) ** (1 / 3)))


# ----------------------------------------------------------------------------- testes múltiplos


def test_ajustes_contra_conta_a_mao():
    p = pd.Series([0.01, 0.02, 0.03, 0.5], index=list("abcd"))
    assert estat.ajustar_pvalores(p, "bh").to_numpy() == pytest.approx([0.04, 0.04, 0.04, 0.5])
    assert estat.ajustar_pvalores(p, "bonferroni").to_numpy() == pytest.approx([0.04, 0.08, 0.12, 1.0])
    assert estat.ajustar_pvalores(p, "holm").to_numpy() == pytest.approx([0.04, 0.06, 0.06, 0.5])
    c = 1 + 1 / 2 + 1 / 3 + 1 / 4
    assert estat.ajustar_pvalores(p, "by").to_numpy() == pytest.approx([0.04 * c, 0.04 * c, 0.04 * c, 1.0])  # limitado a 1
    assert list(estat.ajustar_pvalores(p).index) == list("abcd")
    with pytest.raises(ValueError):
        estat.ajustar_pvalores(p, "sidak")


def test_pi0_e_qvalores():
    rng = np.random.default_rng(8)
    nulos = rng.uniform(size=800)
    efeitos = rng.beta(0.1, 5, size=200)
    p = np.r_[nulos, efeitos]
    assert estat.pi0(p) == pytest.approx(0.8, abs=0.06)
    assert estat.pi0(rng.uniform(size=2000)) > 0.93
    q = estat.qvalores(p)
    bh = estat.ajustar_pvalores(p, "bh")
    assert np.all(q <= bh + 1e-12)
    assert estat.qvalores(p, pi0=1.0) == pytest.approx(bh)
    with pytest.raises(ValueError):
        estat.pi0([0.1, 0.2])


def test_alfas_acha_os_fundos_com_alfa():
    rng = np.random.default_rng(9)
    idx = pd.period_range("2020-01", periods=60, freq="M")
    alfa = np.r_[np.full(20, 0.004), np.zeros(180)]
    r = pd.DataFrame(rng.normal(alfa, 0.005, size=(60, 200)), index=idx, columns=[f"f{i:03d}" for i in range(200)])
    r.iloc[:40, -1] = np.nan  # um fundo com só 20 meses fica de fora
    t = estat.alfas(r, minimo=24)
    assert len(t) == 199 and "f199" not in t.index
    achados = set(t.index[t["q_valor"] <= 0.10])
    assert len(achados & {f"f{i:03d}" for i in range(20)}) >= 15 and len(achados - {f"f{i:03d}" for i in range(20)}) <= 4
    assert t["t"].is_monotonic_decreasing and 0.6 < t.attrs["pi0"] <= 1  # com 199 testes, π₀ ainda oscila


def test_alfas_com_fatores():
    rng = np.random.default_rng(11)
    idx = pd.period_range("2020-01", periods=120, freq="M")
    mercado = pd.Series(rng.normal(0.01, 0.04, 120), index=idx, name="mercado")
    r = pd.DataFrame({"beta_puro": 1.5 * mercado + rng.normal(0, 0.002, 120),
                      "com_alfa": 0.003 + mercado + rng.normal(0, 0.002, 120)}, index=idx)
    t = estat.alfas(r, mercado, erro="classico")
    assert t.loc["com_alfa", "alfa"] == pytest.approx(0.003, abs=0.001) and t.loc["beta_puro", "p_valor"] > 0.01
