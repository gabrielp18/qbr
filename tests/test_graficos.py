"""Cada gráfico de ``qbr.graficos`` desenha nos dois temas, sem rede, e escreve os números em português.

Os dados aqui são montados à mão só para exercitar o desenho. Os gráficos com dado público estão nos
notebooks de ``notebooks/``.
"""
import math

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import pytest  # noqa: E402

import qbr  # noqa: E402
from qbr import graficos as G  # noqa: E402
from qbr.juros import ModeloDeJuro, Svensson  # noqa: E402

CURVA = Svensson(0.069, 0.129, -0.152, 0.022, 0.3, 2.5, titulos=13, erro=3.1)
VASICEK = ModeloDeJuro("Vasicek", 0.235, 0.0912, 0.0141, 1 / 12)
CIR = ModeloDeJuro("CIR", 0.14, 0.0797, 0.0486, 1 / 12)


@pytest.fixture(autouse=True)
def fechar_figuras():
    yield
    plt.close("all")


@pytest.fixture(params=["claro", "escuro"])
def tema(request):
    with G.tema(request.param) as t:
        yield t


def textos(ax) -> str:
    partes = [t.get_text() for t in ax.texts] + [t.get_text() for t in ax.figure.texts]
    if ax.get_legend() is not None:
        partes += [t.get_text() for t in ax.get_legend().get_texts()]
    return " | ".join(partes)


def legenda(ax) -> list[str]:
    return [t.get_text() for t in ax.get_legend().get_texts()]


def cdi_constante(inicio, fim, d=0.0005):
    return pd.Series(d, index=qbr.calendario.datas_uteis(inicio, fim), name="cdi")


def test_serie(tema):
    s = pd.Series(np.linspace(10, 12, 50), index=pd.date_range("2025-01-03", periods=50, freq="W-FRI"), name="CDI")
    ax = G.serie(s, unidade="%")
    assert "CDI" in textos(ax) and "12,00%" in textos(ax)
    assert matplotlib.colors.to_hex(ax.figure.get_facecolor()) == tema.fundo
    duas = pd.DataFrame({"a": np.linspace(0.10, 0.12, 50), "b": np.linspace(0.05, 0.04, 50)}, index=s.index)
    ax = G.serie(duas, unidade="fracao", titulo="Duas séries", fonte="Fonte: teste.")
    assert legenda(ax) == ["a", "b"] and "Fonte: teste." in textos(ax)
    mensal = s.groupby(s.index.to_period("M")).last()  # índice de período vai para o fim de cada mês
    assert G.serie(mensal, unidade="%").get_lines()[0].get_xdata()[-1] == pd.Timestamp("2025-12-31")
    with pytest.raises(ValueError):
        G.serie(pd.DataFrame(np.ones((5, 9)), index=pd.date_range("2026-01-01", periods=5)))


def test_focus(tema):
    datas = pd.date_range("2026-01-02", periods=20, freq="W-FRI")
    df = pd.DataFrame([{"indicador": "IPCA", "data": d, "referencia": str(ano), "mediana": 4 + 0.01 * i - 0.2 * (ano - 2026)}
                       for i, d in enumerate(datas) for ano in range(2026, 2031)])
    ax = G.focus(df)
    assert legenda(ax) == ["2026", "2027", "2028", "2029"] and "Focus: IPCA" in textos(ax)
    ax = G.focus(df, referencias=[2027], estatistica="mediana")
    assert ax.get_legend() is None and "3,99%" in textos(ax)


def test_calendario(tema):
    ax = G.calendario(2026)
    assert "Calendário de 2026: 249 dias úteis" in textos(ax)
    assert len(ax.patches) == 365 + 3
    assert "254 dias úteis" in textos(G.calendario(2024, vigente_em="2023-12-22"))


def test_cdi_por_periodo(tema):
    cdi = cdi_constante("2023-01-02", "2026-06-30")
    ax = G.cdi_por_periodo(qbr.juros.cdi_por_periodo("2023-01-02", cdi=cdi))
    assert "CDI de cada ano" in textos(ax) and legenda(ax) == ["período completo", "período incompleto"]
    assert "13,4%" in textos(ax)
    mes = qbr.juros.cdi_por_periodo("2025-01-01", "2026-01-01", frequencia="mes", cdi=cdi)
    ax = G.cdi_por_periodo(mes, coluna="ao_ano")
    assert "levado a 252 dias úteis" in textos(ax) and ax.get_legend() is None


def test_equivalencia_cdi(tema):
    ax = G.equivalencia_cdi(marcar=0.1365)
    assert "CDI + 1,29%" in textos(ax) and "110% do CDI" in legenda(ax)
    ax = G.equivalencia_cdi(qbr.juros.tabela_equivalencia([1.025, 1.30]))
    assert legenda(ax) == ["102,5% do CDI", "130% do CDI"]


def test_curva(tema):
    ax = G.curva(CURVA)
    assert "13 títulos" in textos(ax) and "3,1 pb" in textos(ax)
    res = pd.DataFrame({"vencimento": pd.to_datetime(["2030-08-15", "2040-08-15"]), "prazo": [3.7, 13.6],
                        "duration": [3.3, 9.1], "taxa": [0.0736, 0.0722], "residuo": [-0.5, -6.8]})
    res.attrs["data"] = pd.Timestamp("2026-12-03")
    ax = G.curva(CURVA, residuos=res, a_termo=False)
    assert "03/12/2026" in textos(ax) and "08/2040: −6,8 pb" in textos(ax) and "Fonte" in textos(ax)
    assert legenda(ax) == ["taxa zero", "títulos negociados, pela duration"]
    assert CURVA.grafico(prazo_maximo=20).get_xlim()[1] == pytest.approx(20.4)


def test_componentes_curva(tema):
    assert legenda(G.componentes_curva(CURVA))[0] == "taxa zero"
    assert len(legenda(G.componentes_curva(CURVA))) == 5
    assert len(legenda(G.componentes_curva(Svensson(0.07, 0.02, -0.01, 0.0, 1.0, math.inf)))) == 4


def test_historico_curva(tema):
    curvas = pd.DataFrame([CURVA.parametros()] * 3, index=pd.date_range("2026-12-01", periods=3, freq="B"))
    ax = G.historico_curva(curvas, prazos=(2, 10, 0.5))
    assert legenda(ax) == ["2 anos", "10 anos", "0,5 anos"] and "3 pregões" in textos(ax)


def test_leque(tema):
    ax = G.leque(VASICEK, 0.128)
    assert "meia-vida de 2,95 anos" in textos(ax) and "média de longo prazo: 9,5%" in textos(ax)
    hist = pd.Series(0.12, index=pd.date_range("2024-01-31", periods=24, freq="ME"))
    sim = CIR.simular(0.128, 5, caminhos=10, semente=1)
    ax = G.leque(CIR, 0.128, historico=hist, simulacao=sim, niveis=(0.8,))
    assert legenda(ax) == ["80% de probabilidade", "trajetórias sorteadas", "juro esperado", "histórico"]
    assert "Vasicek" in textos(VASICEK.grafico(0.128, anos=3))
    # histórico mensal com índice de período, como sai de r.groupby(r.index.to_period("M")).last()
    ax = G.leque(VASICEK, 0.128, historico=hist.set_axis(hist.index.to_period("M")))
    linha = next(l for l in ax.get_lines() if l.get_label() == "histórico")
    assert linha.get_xdata()[-1] == pd.Timestamp("2025-12-31")


def test_estrutura_modelo(tema):
    mercado = pd.Series([0.139, 0.137], index=[1.0, 2.0], name="LTN")
    assert legenda(G.estrutura_modelo([VASICEK, CIR], 0.128, mercado=mercado)) == ["Vasicek", "CIR", "LTN"]
    ax = G.estrutura_modelo({"média histórica": VASICEK, "média implícita": VASICEK.com_theta(0.15)}, 0.128)
    assert legenda(ax) == ["média histórica", "média implícita"]
    assert legenda(G.estrutura_modelo(CIR, 0.128)) == ["CIR"]


def test_fluxos(tema):
    ax = G.fluxos("NTN-F", "2026-12-14", "2035-01-01", 0.138)
    assert "17 pagamentos" in textos(ax) and "R$ 1.048,81" in textos(ax) and "valor presente a 13,80%" in textos(ax)
    ax = G.fluxos("Renda+", "2026-12-14", "2049-12-15", 0.07, vna=4789.614476)
    assert "240 pagamentos" in textos(ax) and "R$ 4.789,61" in textos(ax)
    ax = G.fluxos("LTN", "2026-12-14", "2032-01-01")
    assert "1 pagamento a partir de 14/12/2026" in textos(ax) and ax.get_legend() is None
    with pytest.raises(ValueError):
        G.fluxos("LTN", "2026-12-14", "2026-01-01")


def test_preco_taxa(tema):
    ax = G.preco_taxa("LTN", 0.1444, "2026-12-14", "2032-01-01")
    assert "R$ 508,10 a 14,44%" in textos(ax) and "convexidade de 23,1" in textos(ax)
    ax = G.preco_taxa("NTN-B", 0.0729, "2026-12-15", "2050-08-15", vna=4790.185926, choques=[-100, 0, 100])
    assert "Preço e taxa da NTN-B de 08/2050" in textos(ax)


def test_barras(tema):
    s = pd.Series([1259.9, 1119.6, 1412.3], index=["Itaú", "Banco do Brasil", "Caixa"], name="Carteira")
    ax = G.barras(s, unidade="R$", titulo="Carteira de crédito, em R$ bi")
    assert "R$ 1.412,3" in textos(ax) and "Carteira de crédito, em R$ bi" in textos(ax)
    assert [t.get_text() for t in ax.get_yticklabels()] == ["Caixa", "Itaú", "Banco do Brasil"]  # de cima para baixo
    assert G.barras(s).get_legend() is None and len(G.barras(s, maximo=2).patches) == 2
    assert [t.get_text() for t in G.barras(s, ordenar=False).get_yticklabels()] == ["Itaú", "Banco do Brasil", "Caixa"]
    with pytest.raises(ValueError):
        G.barras(pd.Series(dtype=float))


def test_fonte_fica_no_texto(tema):
    # a fonte do tema vai no próprio texto, e o desenho fora do tema mede o mesmo que o tight_layout mediu
    longos = pd.Series([3.0, 2.0], index=["UM NOME DE FUNDO BEM COMPRIDO PARA O EIXO", "outro"])
    ax = G.barras(longos)
    fig = ax.figure
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    assert all(t.get_window_extent(r).x0 >= 0 for t in ax.get_yticklabels())
    assert ax.get_yticklabels()[0].get_fontfamily() == [G._estilo._fonte()]


def test_roc(tema):
    rng = np.random.default_rng(0)
    s = rng.normal(size=300)
    y = (rng.random(300) < 1 / (1 + np.exp(-2 * s))).astype(int)
    ax = G.roc(pd.Series(s, name="escore"), y)
    auc = qbr.credito.auc(s, y)
    assert f"AUC de {G.numero(auc, 3)}" in textos(ax) and "Curva ROC" in textos(ax) and ax.get_legend() is None
    x, v = ax.get_lines()[-1].get_data()
    assert abs(np.sum(np.diff(x) * (v[1:] + v[:-1]) / 2) - auc) < 1e-9  # a área sob a curva desenhada é a AUC
    ax = G.roc({"modelo": s, "sorteio": rng.normal(size=300)}, y)
    assert legenda(ax)[0] == f"modelo (AUC {G.numero(auc, 3)})" and len(legenda(ax)) == 2


def test_cascata(tema):
    ax = G.cascata(subordinada=10, mezanino=10, senior=80)
    assert legenda(ax) == ["subordinada", "mezanino", "sênior"]
    assert "a sênior perde a partir de 20,0%" in textos(ax)
    assert "PL com 10,0% subordinada, 10,0% mezanino e 80,0% sênior" in textos(ax)
    assert legenda(G.cascata(subordinada=30, senior=70)) == ["subordinada", "sênior"]
    with pytest.raises(ValueError):
        G.cascata(subordinada=0, senior=0)


def test_dispersao(tema):
    rng = np.random.default_rng(1)
    d = pd.DataFrame({"subordinacao": rng.random(200), "inadimplencia_90": rng.random(200) * 0.1,
                      "segmento": rng.choice(list("abcdefghij"), 200)})
    d.loc[0, "inadimplencia_90"] = 5.0
    ax = G.dispersao(d, "subordinacao", "inadimplencia_90", unidade_x="fracao", unidade_y="fracao")
    assert "200 pontos" in textos(ax) and "fora dos eixos" in textos(ax)
    ax = G.dispersao(d, "subordinacao", "inadimplencia_90", grupo="segmento", corte=None)
    assert len(legenda(ax)) == 8 and legenda(ax)[-1] == "outros" and "fora" not in textos(ax)


def test_eixo_de_fora_nao_mexe_na_figura():
    fig, (a, b) = plt.subplots(1, 2, figsize=(10, 4))
    G.curva(CURVA, ax=a, fonte="não aparece")
    G.leque(VASICEK, 0.12, ax=b)
    assert fig.texts == [] and a.figure is fig


def test_salvar(tmp_path):
    ax = G.calendario(2026)
    for extensao in ("png", "svg", "pdf"):
        G.salvar(ax, tmp_path / f"calendario.{extensao}")
        assert (tmp_path / f"calendario.{extensao}").stat().st_size > 1000
    G.salvar(ax.figure, tmp_path / "figura.png", dpi=80)
    assert (tmp_path / "figura.png").exists()


def test_temas():
    assert G.TEMAS == {"claro": G.CLARO, "escuro": G.ESCURO}
    G.usar_tema("escuro")
    try:
        ax = G.serie(pd.Series([1.0, 2.0], index=pd.date_range("2026-01-01", periods=2)))
        assert matplotlib.colors.to_hex(ax.get_facecolor()) == G.ESCURO.fundo
    finally:
        G.usar_tema("claro")
    with pytest.raises(ValueError):
        G.usar_tema("azul")
    meu = G.Tema("meu", fundo="#fafafa", tinta="#000000", tinta_secundaria="#555555", grade="#eeeeee", eixo="#bbbbbb",
                 apoio="#cccccc", neutro="#f0f0f0", series=("#123456", "#654321"))
    with G.tema(meu) as t:
        assert t.cor(1) == "#654321"
        with pytest.raises(ValueError):
            t.cor(2)
    assert G.CLARO.cor(0) == "#257de0"


def test_numeros_em_portugues():
    assert G.numero(1234.5) == "1.234,50" and G.numero(-3.14159, 1) == "−3,1" and G.numero(-0.001) == "0,00"
    assert G.formatar(0.1365, "fracao") == "13,65%" and G.formatar(13.65, "%") == "13,65%"
    assert G.formatar(5.4, "R$") == "R$ 5,40" and G.formatar(-6.8, "pb", 1) == "−6,8 pb"
    assert G.formatar(1, "anos", 0) == "1 ano" and G.formatar(2.5, None, 1) == "2,5"


def test_dts(tema):
    tabela = qbr.credito.vol_por_faixa(qbr.credito.spreads_sinteticos(emissores=60, meses=36, semente=1), faixas=5)
    ax = G.dts(tabela, fonte="Dado sintético.")
    beta = qbr.estat.ols(np.log(tabela["desvio"]), np.log(tabela["spread"]), erro="classico").tabela.iloc[1]["coef"]
    assert f"5 faixas, expoente de {G.numero(beta, 2)}" in textos(ax)
    assert "proporcional ao spread (DTS)" in textos(ax) and "igual em todo nível" in textos(ax)
    assert "pb" in ax.get_yticklabels()[1].get_text()


def test_backtest_var(tema):
    rng = np.random.default_rng(0)
    r = pd.Series(rng.standard_t(4, 900) * 0.007, index=pd.bdate_range("2022-01-03", periods=900))
    prev = qbr.risco.previsao_var(r, 0.99)
    ax = G.backtest_var(prev)
    k = qbr.risco.kupiec(prev["violacao"], 0.99)
    assert f"{int(prev['violacao'].sum())} violações em 650 dias" in textos(ax)
    assert f"Kupiec p = {G.numero(k['p_valor'], 3)}" in textos(ax)
    assert legenda(ax) == ["retorno", "−VaR de 99%", "violação"] and "Backtest do VaR" in textos(ax)
    ax = G.backtest_var(prev.loc["2024":], titulo="Recorte")  # o recorte mantém attrs e refaz a contagem
    assert "−VaR de 99%" in legenda(ax) and f"em {G.numero(len(prev.loc['2024':]), 0)} dias" in textos(ax)


def test_drawdown(tema):
    valor = pd.Series([100, 110, 99, 120, 90, 96, 125, 100.0], index=pd.bdate_range("2026-01-05", periods=8))
    ax = G.drawdown(valor, titulo="Queda")
    assert "maior queda de 25,0%, de 08/jan/26 a 09/jan/26" in textos(ax) and "−25,0% em 09/jan/26" in textos(ax)
    ax = G.drawdown(valor.pct_change().dropna(), retornos=True)
    assert "maior queda de 25,0%" in textos(ax)


def test_pvalores(tema):
    rng = np.random.default_rng(1)
    p = np.r_[rng.uniform(size=400), rng.beta(0.1, 8, size=100)]
    ax = G.pvalores(p)
    q = qbr.estat.qvalores(p)
    assert f"500 testes, {int((q <= 0.10).sum())} com q-valor até 10%" in textos(ax)
    assert f"π₀ = {G.numero(qbr.estat.pi0(p), 2)}" in textos(ax)
    assert len(ax.patches) == 20
    ax = G.pvalores(p, pi0=0.8, faixas=10)
    assert "π₀ = 0,80" in textos(ax) and len(ax.patches) == 10


def test_coeficientes(tema):
    rng = np.random.default_rng(2)
    x = pd.DataFrame({"a": rng.normal(size=300), "b": rng.normal(size=300)})
    y = 1 + 0.5 * x["a"] - 0.3 * x["b"] + rng.normal(size=300)
    regs = {"clássico": qbr.estat.ols(y, x, erro="classico"), "Newey-West": qbr.estat.ols(y, x)}
    ax = G.coeficientes(regs)
    assert legenda(ax) == ["clássico", "Newey-West"] and "300 observações" in textos(ax)
    assert [t.get_text() for t in ax.get_yticklabels()] == ["a", "b"]  # sem a constante, na ordem da tabela
    ax = G.coeficientes(regs["clássico"], variaveis=["b"])
    assert [t.get_text() for t in ax.get_yticklabels()] == ["b"] and ax.get_legend() is None
