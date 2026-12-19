"""Banco Central: a mecânica do SGS sem internet e, com ``--rede``, o dado real contra números publicados."""
import datetime as dt
import glob
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from qbr import calendario as cal
from qbr import dados, juros
from qbr.dados import bcb

# ----------------------------------------------------------------------------- sem internet


@pytest.fixture
def sgs_falso(monkeypatch):
    """Troca o SGS por um que devolve 1,0 em cada dia útil da janela pedida e anota os pedidos."""
    pedidos = []

    def obter_json(url, params=None, **kw):
        a = dt.datetime.strptime(params["dataInicial"], "%d/%m/%Y").date()
        b = dt.datetime.strptime(params["dataFinal"], "%d/%m/%Y").date()
        pedidos.append((a, b))
        if b.year < 2000:
            return None  # o SGS responde 404 quando a janela não tem dado
        dias = cal.datas_uteis(max(a, dt.date(2000, 1, 1)), b)
        return [{"data": d.strftime("%d/%m/%Y"), "valor": "1.0"} for d in dias]

    monkeypatch.setattr(bcb, "obter_json", obter_json)
    return pedidos


def test_sgs_pede_no_maximo_dez_anos_por_vez(sgs_falso):
    s = dados.sgs(99999, "2003-01-01", "2026-12-14")
    assert [a.year for a, _ in sgs_falso] == [2000, 2010, 2020]
    assert all(b <= dt.date(a.year + 9, 12, 31) for a, b in sgs_falso)
    assert s.index[0] == pd.Timestamp("2003-01-02") and s.index[-1] == pd.Timestamp("2026-12-14")
    assert s.name == "sgs_99999"


def test_sgs_usa_o_cache_na_segunda_vez(sgs_falso):
    dados.sgs(99998, "2015-01-01", "2016-01-01")
    n = len(sgs_falso)
    dados.sgs(99998, "2012-01-01", "2019-12-31")
    assert len(sgs_falso) == n
    dados.sgs(99998, "2015-01-01", "2016-01-01", cache=False)
    assert len(sgs_falso) == n + 1


def test_sgs_janela_sem_dado_vira_serie_vazia(sgs_falso):
    s = dados.sgs(99997, "1985-01-01", "1999-12-31")
    assert s.empty and isinstance(s.index, pd.DatetimeIndex)


def test_sgs_nao_passa_de_hoje(sgs_falso):
    s = dados.sgs(99996, "2026-01-01", "2099-01-01", cache=False)
    assert s.index[-1] <= pd.Timestamp(dt.date.today())


def test_apelidos():
    assert bcb._codigo("cdi") == 12 and bcb._codigo("432") == 432 and bcb._codigo(4389) == 4389
    with pytest.raises(ValueError, match="sem apelido"):
        bcb._codigo("dolar")


def test_focus_recusa_frequencia_errada():
    with pytest.raises(ValueError, match="frequência"):
        dados.focus("IPCA", "semanal")
    with pytest.raises(ValueError, match="indicador"):
        dados.focus()


# ----------------------------------------------------------------------------- com internet

rede = pytest.mark.rede


@rede
def test_ciclo_de_2023_a_2026_do_artigo():
    """R$ 1 milhão a 110% do CDI e a CDI + 1,29% de 02/08/2023 a 30/11/2026 (artigo de 10/12/2026)."""
    s0 = juros.spread_equivalente(1.10, 0.1365)
    pct = 1 + juros.cdi_acumulado("2023-08-03", "2026-12-01", 1.10)
    mais = 1 + juros.cdi_acumulado("2023-08-03", "2026-12-01", spread=s0)
    assert round(pct, 4) == 1.5617
    assert round(mais, 4) == 1.5645
    assert round(1e6 * (mais - pct)) == 2846


@rede
def test_cdi_ao_ano_nas_datas_do_artigo():
    c = juros.cdi_ao_ano("2023-08-01", "2026-12-01")
    publicados = {"2023-08-02": 0.1365, "2024-05-09": 0.1040, "2025-06-20": 0.1490, "2026-12-01": 0.1365}
    for dia, valor in publicados.items():
        assert c.loc[dia] == pytest.approx(valor, abs=1e-9)


@rede
def test_cdi_diario_bate_com_o_anualizado():
    d = juros.cdi_diario("2000-01-01")
    a = juros.cdi_ao_ano("2000-01-01").reindex(d.index)
    assert np.nanmax(np.abs(juros.taxa_anual(d) - a)) < 1e-5  # 4389 vem com duas casas


@rede
def test_dias_com_cdi_sao_os_dias_uteis_do_calendario():
    d = juros.cdi_diario("2000-01-01")
    assert d.index.equals(cal.datas_uteis("2000-01-01", d.index[-1]))


@rede
def test_mesma_serie_que_o_notebook_do_k01():
    """O CDI que o notebook 05 do quantitativo-brasil baixou, procurado na pasta ao lado desta."""
    raiz = Path(os.environ.get("QUANTITATIVO_BRASIL", Path(__file__).resolve().parents[2] / "quantitativo-brasil"))
    pasta = raiz / "posts" / "05-vasicek-cir-no-cdi" / "dados"
    arquivos = sorted(glob.glob(str(pasta / "cdi_*.json")))
    if not arquivos:
        pytest.skip("o cache do notebook 05 não está nesta máquina")
    k = pd.concat([pd.DataFrame(json.loads(Path(p).read_text())) for p in arquivos])
    k.index = pd.to_datetime(k["data"], format="%d/%m/%Y")
    k = k[~k.index.duplicated()]["valor"].astype(float).loc[:"2026-12-14"]
    q = dados.sgs(12, "2003-01-01", "2026-12-14")
    assert np.array_equal(k.index.values, q.index.values) and np.array_equal(k.values, q.values)


@rede
def test_meta_selic_para_em_hoje():
    s = dados.sgs("selic_meta", "2026-01-01")
    assert s.name == "selic_meta" and s.index[-1] <= pd.Timestamp(dt.date.today())


@rede
def test_focus():
    f = dados.focus("IPCA", referencia=2027, desde="2026-11-01")
    assert {"data", "referencia", "mediana", "respondentes"} <= set(f.columns)
    assert (f["referencia"] == "2027").all() and (f["base_calculo"] == 0).all()
    m = dados.focus("IPCA", "mensal", desde="2026-12-01")  # o recurso mensal tem nome no singular
    assert not m.empty
    s = dados.focus(frequencia="selic", desde="2026-12-01")
    assert s["reuniao"].str.match(r"R\d/\d{4}").all()


@rede
def test_ptax_de_fechamento_e_a_serie_1_do_sgs():
    p = dados.ptax("USD", "2025-01-01", "2025-12-31")
    s = dados.sgs("ptax_venda", "2025-01-01", "2025-12-31")
    assert p.index.equals(s.index) and np.allclose(p["venda"], s)
    assert "EUR" in set(dados.moedas_ptax()["simbolo"])
