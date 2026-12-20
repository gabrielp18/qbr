"""Contas do CDI conferidas contra o artigo "O % do CDI carrega uma aposta no nível do juro" (10/12/2026)."""
import numpy as np
import pandas as pd
import pytest

from qbr import calendario as cal
from qbr import juros


def pct(x, casas=2):
    return round(100 * float(x), casas)


# Grade publicada: spread equivalente (CDI + x%) por nível de CDI e percentual, e a regra de bolso a 110%.
GRADE = {
    0.06: (0.29, 0.58, 0.88, 1.17, 0.58),
    0.08: (0.39, 0.77, 1.16, 1.55, 0.77),
    0.10: (0.48, 0.96, 1.44, 1.92, 0.95),
    0.12: (0.57, 1.14, 1.71, 2.29, 1.13),
    0.1365: (0.64, 1.29, 1.94, 2.59, 1.28),
    0.15: (0.70, 1.41, 2.12, 2.83, 1.40),
}


@pytest.mark.parametrize("cdi", GRADE)
def test_grade_do_artigo(cdi):
    *spreads, bolso = GRADE[cdi]
    assert [pct(juros.spread_equivalente(p, cdi)) for p in (1.05, 1.10, 1.15, 1.20)] == spreads
    assert pct(juros.spread_aproximado(1.10, cdi)) == bolso


def test_conversoes_do_artigo():
    s0 = juros.spread_equivalente(1.10, 0.1365)
    assert pct(s0) == 1.29
    assert pct(juros.spread_equivalente(1.10, 0.104)) == 0.99
    assert pct(juros.percentual_equivalente(s0, 0.08), 1) == 116.6
    assert pct(juros.percentual_equivalente(s0, 0.104), 1) == 112.9
    assert round(juros.sensibilidade_do_spread(1.10, 0.1365), 3) == 0.089


def test_sensibilidade_e_a_derivada():
    p, c, h = 1.10, 0.1365, 1e-6
    numerica = (juros.spread_equivalente(p, c + h) - juros.spread_equivalente(p, c - h)) / (2 * h)
    assert juros.sensibilidade_do_spread(p, c) == pytest.approx(numerica, rel=1e-6)


def test_ida_e_volta():
    c = np.array([0.06, 0.1365, 0.15])
    assert juros.taxa_anual(juros.taxa_diaria(c)) == pytest.approx(c)
    assert juros.percentual_equivalente(juros.spread_equivalente(1.10, c), c) == pytest.approx(1.10)
    assert juros.anualizar(0.21, 504) == pytest.approx(0.1, rel=1e-12)


def test_fator_de_um_ano_de_cdi_constante():
    d = np.full(252, juros.taxa_diaria(0.10))
    assert juros.fator(d) == pytest.approx(1.10)
    assert juros.fator(d, spread=0.01) == pytest.approx(1.10 * 1.01)
    assert juros.fator(d, percentual=1.10) == pytest.approx((1 + 1.10 * d[0]) ** 252)


def _cdi_constante(ini, fim, anual=0.10):
    datas = cal.datas_uteis(ini, fim)
    return pd.Series(juros.taxa_diaria(anual), index=datas)


def test_cdi_acumulado_usa_inicio_inclusive_e_fim_exclusive():
    cdi = _cdi_constante("2026-01-01", "2026-12-31")
    n = cal.dias_uteis("2026-03-02", "2026-06-01")
    r = juros.cdi_acumulado("2026-03-02", "2026-06-01", cdi=cdi)
    assert r == pytest.approx(1.10 ** (n / 252) - 1)
    assert juros.cdi_acumulado("2026-03-02", "2026-03-02", cdi=cdi) == 0


def test_cdi_acumulado_para_se_faltar_dia():
    cdi = _cdi_constante("2026-01-01", "2026-12-31").drop(pd.Timestamp("2026-04-15"))
    with pytest.raises(ValueError, match="falta o CDI de 1 dia"):
        juros.cdi_acumulado("2026-04-01", "2026-05-01", cdi=cdi)


def test_cdi_acumulado_para_se_houver_cdi_em_feriado():
    cdi = _cdi_constante("2026-01-01", "2026-12-31")
    cdi.loc[pd.Timestamp("2026-04-21")] = cdi.iloc[0]
    with pytest.raises(ValueError, match="não tem como útil"):
        juros.cdi_acumulado("2026-04-01", "2026-05-01", cdi=cdi.sort_index())


def test_indice_cdi():
    cdi = _cdi_constante("2026-01-01", "2026-12-31")
    ind = juros.indice_cdi("2026-03-02", "2026-06-01", base=100, cdi=cdi)
    assert ind.iloc[0] == 100
    assert ind.iloc[-1] == pytest.approx(100 * (1 + juros.cdi_acumulado("2026-03-02", "2026-06-01", cdi=cdi)))
    assert ind.index.equals(cal.datas_uteis("2026-03-02", "2026-06-01"))


def test_percentual_do_cdi():
    cdi = _cdi_constante("2026-01-01", "2026-12-31")
    r = juros.cdi_acumulado("2026-01-02", "2026-07-01", cdi=cdi)
    assert juros.percentual_do_cdi(1.2 * r, "2026-01-02", "2026-07-01", cdi=cdi) == pytest.approx(1.2)


def cdi_constante(inicio, fim, d=0.0005):
    return pd.Series(d, index=cal.datas_uteis(inicio, fim), name="cdi")


def test_cdi_por_periodo():
    cdi = cdi_constante("2024-01-01", "2026-06-30")
    t = juros.cdi_por_periodo("2024-03-10", cdi=cdi)
    assert t.index.astype(str).tolist() == ["2024", "2025", "2026"]
    assert t["parcial"].tolist() == [True, False, True]
    assert t.loc["2025", "dias_uteis"] == 252
    assert t.loc["2025", "rentabilidade"] == pytest.approx(1.0005**252 - 1)
    # com o CDI constante, todo período levado a 252 dias úteis dá a mesma taxa
    assert t["ao_ano"].to_numpy() == pytest.approx(np.full(3, 1.0005**252 - 1))
    m = juros.cdi_por_periodo("2025-01-01", "2026-01-01", frequencia="mes", cdi=cdi)
    assert len(m) == 12 and not m["parcial"].any()
    assert np.prod(1 + m["rentabilidade"]) - 1 == pytest.approx(juros.cdi_acumulado("2025-01-01", "2026-01-01", cdi=cdi))
    tri = juros.cdi_por_periodo("2025-01-01", "2026-01-01", frequencia="trimestre", cdi=cdi)
    assert tri["dias_uteis"].sum() == 252
    a110 = juros.cdi_por_periodo("2025-01-01", "2026-01-01", percentual=1.10, cdi=cdi)
    assert a110["rentabilidade"].iloc[0] == pytest.approx(juros.cdi_acumulado("2025-01-01", "2026-01-01", 1.10, cdi=cdi))
    with pytest.raises(ValueError):
        juros.cdi_por_periodo("2025-01-01", frequencia="semana", cdi=cdi)


def test_tabela_de_equivalencia():
    t = juros.tabela_equivalencia(cdis=[0.08, 0.1365])
    assert round(t.loc[0.1365, 1.10], 4) == 0.0129  # 110% do CDI = CDI + 1,29% com o CDI a 13,65%
    assert t.loc[0.08, 1.20] == pytest.approx(juros.spread_equivalente(1.20, 0.08))
    padrao = juros.tabela_equivalencia()
    assert padrao.index[0] == 0.02 and padrao.index[-1] == 0.16
    assert padrao.columns.tolist() == [1.05, 1.10, 1.15, 1.20]
