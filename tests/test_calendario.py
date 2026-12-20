import datetime as dt

import numpy as np
import pandas as pd
import pytest

from qbr import calendario as cal


@pytest.mark.parametrize("ano, dia", [(2000, dt.date(2000, 4, 23)), (2024, dt.date(2024, 3, 31)),
                                      (2025, dt.date(2025, 4, 20)), (2026, dt.date(2026, 4, 5))])
def test_pascoa(ano, dia):
    assert cal.pascoa(ano) == dia


def test_feriados_de_2026():
    esperado = ["01-01", "02-16", "02-17", "04-03", "04-21", "05-01", "06-04", "09-07", "10-12",
                "11-02", "11-15", "11-20", "12-25"]
    assert cal.feriados(2026) == [dt.date.fromisoformat(f"2026-{x}") for x in esperado]


def test_consciencia_negra_so_a_partir_de_2024():
    assert dt.date(2023, 11, 20) not in cal.feriados(2023)
    assert dt.date(2024, 11, 20) in cal.feriados(2024)
    assert cal.eh_dia_util("2023-11-20") and not cal.eh_dia_util("2026-11-20")


def test_dias_uteis_das_ltn_do_k01():
    """Tabela do artigo do K01 (18/12/2026): dias úteis de 14/12/2026 ao vencimento de cada LTN."""
    vencimentos = ["2027-01-01", "2028-01-01", "2029-01-01", "2031-01-01", "2032-01-01"]
    assert list(cal.dias_uteis("2026-12-14", vencimentos)) == [13, 264, 512, 1013, 1265]


def test_formatos_de_data():
    referencia = cal.dias_uteis("2026-12-14", "2027-01-01")
    for ini in ("14/12/2026", dt.date(2026, 12, 14), pd.Timestamp("2026-12-14"), np.datetime64("2026-12-14")):
        assert cal.dias_uteis(ini, "2027-01-01") == referencia
    assert isinstance(referencia, int)


def test_dias_uteis_com_lista():
    r = cal.dias_uteis(["2026-12-14", "2026-12-15"], "2027-01-01")
    assert isinstance(r, np.ndarray) and list(r) == [13, 12]
    assert cal.dias_uteis("2027-01-01", "2026-12-14") == -13


def test_datas_uteis_inclui_as_duas_pontas_e_31_de_dezembro():
    d = cal.datas_uteis("2026-12-21", "2026-12-31")
    assert [x.day for x in d] == [21, 22, 23, 24, 28, 29, 30, 31]
    assert len(cal.datas_uteis("2026-01-01", "2026-12-31")) == cal.dias_uteis("2026-01-01", "2027-01-01")


def test_somar_dias_uteis():
    sabado = "2026-12-19"
    assert cal.somar_dias_uteis(sabado, 1) == pd.Timestamp("2026-12-21")
    assert cal.somar_dias_uteis(sabado, -1) == pd.Timestamp("2026-12-18")
    assert cal.somar_dias_uteis(sabado, 0) == pd.Timestamp("2026-12-21")
    assert cal.somar_dias_uteis("2026-12-24", 1) == pd.Timestamp("2026-12-28")  # 25/12 é sexta
    assert list(cal.somar_dias_uteis("2026-12-14", np.array([13]))) == [pd.Timestamp("2027-01-04")]


def test_dia_util_ou_seguinte_e_anterior():
    assert cal.dia_util_ou_seguinte("2026-12-25") == pd.Timestamp("2026-12-28")
    assert cal.dia_util_ou_anterior("2026-12-25") == pd.Timestamp("2026-12-24")
    assert cal.dia_util_ou_seguinte("2026-12-24") == pd.Timestamp("2026-12-24")


def test_prazo_em_anos():
    assert cal.prazo_em_anos("2026-12-14", "2032-01-01") == pytest.approx(1265 / 252)


@pytest.mark.parametrize("ini, fim", [("1999-12-31", "2000-01-10"), ("2099-12-01", "2100-01-05")])
def test_fora_do_calendario(ini, fim):
    with pytest.raises(ValueError, match="fora do calendário"):
        cal.dias_uteis(ini, fim)


def test_calendario_em_vigor_antes_da_lei_do_20_de_novembro():
    """A Lei 14.759 saiu em 22/12/2023, e o Tesouro Direto trocou de calendário no pregão seguinte, em 26/12."""
    assert cal.dias_uteis("2023-06-01", "2026-01-01") == 651
    assert cal.dias_uteis("2023-06-01", "2026-01-01", vigente_em="2023-06-01") == 653
    assert cal.dias_uteis("2023-12-22", "2026-01-01", vigente_em="2023-12-22") == 512
    assert cal.dias_uteis("2023-12-26", "2026-01-01", vigente_em="2023-12-26") == 509
    assert cal.dias_uteis("2023-12-22", "2026-01-01", vigente_em="22/12/2023") == cal.dias_uteis(
        "2023-12-22", "2026-01-01", vigente_em="2023-12-21")
    assert dt.date(2024, 11, 20) in cal.feriados(2024)
    assert dt.date(2024, 11, 20) not in cal.feriados(2024, vigente_em="2023-12-22")


def test_dias_uteis_por_mes():
    t = cal.dias_uteis_por_mes(2024, 2026)
    assert t.loc[2026, "ano"] == 249 and t.loc[2025, "ano"] == 252 and t.loc[2024, "ano"] == 253
    assert t.loc[2026, 11] == 19  # 2 e 20 de novembro caem em dia de semana
    assert (t[list(range(1, 13))].sum(axis=1) == t["ano"]).all()
    assert t.loc[2025, "ano"] == cal.dias_uteis("2025-01-01", "2026-01-01")
    antes = cal.dias_uteis_por_mes(2024, vigente_em="2023-12-22")
    assert antes.loc[2024, 11] == 20 and antes.loc[2024, "ano"] == 254
    with pytest.raises(ValueError):
        cal.dias_uteis_por_mes(1999)
