"""Tema, cores, formato dos números e acabamento comum a todos os gráficos da qbr."""
from __future__ import annotations

import contextlib
import functools
import math
from dataclasses import dataclass

import matplotlib
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
from cycler import cycler
from matplotlib import font_manager
from matplotlib.ticker import FuncFormatter, MaxNLocator
from matplotlib.transforms import offset_copy

MESES = ("jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez")
FONTES = ["Inter", "Segoe UI", "Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"]
LINHA = 1.7  # espessura das linhas de dado, em pontos
TRACO = (0, (6, 4))  # linha de referência: tracejada, na cor do texto secundário
TAMANHO = (8.0, 4.5)  # polegadas


@dataclass(frozen=True)
class Tema:
    """As cores de um tema.

    ``series`` tem oito cores numa ordem fixa, conferida para que cores vizinhas continuem
    distintas para quem tem daltonismo. A série ``i`` de um gráfico usa sempre a cor ``i``.
    ``apoio`` é um tom da primeira cor para o que acompanha a série principal (o valor de face atrás
    do valor presente, por exemplo), e ``neutro`` é o cinza de preenchimento.
    """

    nome: str
    fundo: str
    tinta: str
    tinta_secundaria: str
    grade: str
    eixo: str
    apoio: str
    neutro: str
    series: tuple[str, ...]

    def cor(self, i: int) -> str:
        if not 0 <= i < len(self.series):
            raise ValueError(f"o tema tem {len(self.series)} cores de série: junte o resto em 'outros' ou "
                             "separe em mais de um gráfico")
        return self.series[i]


CLARO = Tema(
    "claro", fundo="#ffffff", tinta="#191919", tinta_secundaria="#666666", grade="#e7e7e7", eixo="#c2c2c2",
    apoio="#b6d5f8", neutro="#ececec",
    series=("#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"),
)
ESCURO = Tema(
    "escuro", fundo="#0f1b27", tinta="#eef2f5", tinta_secundaria="#9fb0bf", grade="#1f2e3c", eixo="#3a4b5c",
    apoio="#1d4f86", neutro="#1c2a38",
    series=("#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"),
)
TEMAS = {"claro": CLARO, "escuro": ESCURO}
_atual = CLARO


def _resolver(tema) -> Tema:
    if tema is None:
        return _atual
    if isinstance(tema, Tema):
        return tema
    try:
        return TEMAS[tema]
    except KeyError:
        raise ValueError(f"tema '{tema}' não existe. Use um de {list(TEMAS)}") from None


def usar_tema(nome) -> None:
    """Troca o tema de todos os gráficos seguintes: ``"claro"`` (padrão), ``"escuro"`` ou um :class:`Tema`."""
    global _atual
    _atual = _resolver(nome)


@contextlib.contextmanager
def tema(nome):
    """Usa outro tema só dentro de um bloco ``with``."""
    global _atual
    anterior = _atual
    _atual = _resolver(nome)
    try:
        yield _atual
    finally:
        _atual = anterior


@functools.lru_cache(maxsize=1)
def _fonte() -> str:
    """A primeira fonte de ``FONTES`` instalada na máquina.

    O nome vai inteiro para ``font.family``. Com a família genérica (``"sans-serif"``), o matplotlib só
    escolhe a fonte na hora de desenhar, com o ``rcParams`` daquele momento: o ``tight_layout`` media o
    texto com a fonte do tema e o Jupyter desenhava depois, fora do tema, com outra mais larga, e os rótulos
    longos saíam cortados.
    """
    for nome in FONTES:
        try:
            font_manager.findfont(font_manager.FontProperties(family=nome), fallback_to_default=False)
            return nome
        except ValueError:
            continue
    return "DejaVu Sans"


def _rc(t: Tema) -> dict:
    return {
        "font.family": [_fonte()],
        "font.sans-serif": FONTES,
        "font.size": 9.5,
        "axes.facecolor": t.fundo,
        "figure.facecolor": t.fundo,
        "savefig.facecolor": t.fundo,
        "text.color": t.tinta,
        "axes.labelcolor": t.tinta_secundaria,
        "axes.labelsize": 9,
        "xtick.color": t.tinta_secundaria,
        "ytick.color": t.tinta_secundaria,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "axes.edgecolor": t.eixo,
        "axes.prop_cycle": cycler(color=list(t.series)),
        "legend.frameon": False,
        "legend.fontsize": 9,
        "lines.solid_capstyle": "round",
        "lines.solid_joinstyle": "round",
        "figure.dpi": 110,
        "savefig.dpi": 200,
        "axes.unicode_minus": True,
    }


@contextlib.contextmanager
def _desenho(tema, ax, tamanho=TAMANHO):
    """Abre o desenho: resolve o tema, cria a figura se ``ax`` não veio e deixa o eixo no estilo da qbr."""
    t = _resolver(tema)
    with plt.rc_context(_rc(t)):
        dono = ax is None
        if dono:
            fig, ax = plt.subplots(figsize=tamanho)
            fig.set_facecolor(t.fundo)
        ax.set_facecolor(t.fundo)
        for lado in ("top", "right", "left"):
            ax.spines[lado].set_visible(False)
        ax.spines["bottom"].set_color(t.eixo)
        ax.spines["bottom"].set_linewidth(0.8)
        ax.grid(axis="y", color=t.grade, linewidth=0.6)
        ax.grid(axis="x", visible=False)
        ax.set_axisbelow(True)
        ax.tick_params(axis="both", colors=t.tinta_secundaria, labelsize=9, length=0, pad=5)
        ax.tick_params(axis="x", length=3, color=t.eixo)
        interativo = matplotlib.is_interactive()
        yield t, ax, dono
    # No Jupyter, é a primeira figura que carrega o backend inline e liga o modo interativo. O
    # rc_context devolve o modo de antes ao sair, e sem esta linha só o primeiro gráfico apareceria.
    matplotlib.interactive(interativo)


# ----------------------------------------------------------------------------- números em português


def numero(x: float, casas: int = 2) -> str:
    """``1234.5`` em ``"1.234,50"``, com o sinal de menos tipográfico."""
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "–"
    v = round(float(x), casas)
    s = f"{abs(v):,.{casas}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return ("−" if v < 0 else "") + s


def formatar(x: float, unidade: str | None, casas: int = 2) -> str:
    """Um valor na unidade do gráfico: ``"fracao"`` (0,1365 → 13,65%), ``"%"``, ``"R$"``, ``"pb"`` ou nada."""
    if unidade == "fracao":
        return numero(x * 100, casas) + "%"
    if unidade == "%":
        return numero(x, casas) + "%"
    if unidade == "R$":
        return "R$ " + numero(x, casas)
    if unidade == "pb":
        return numero(x, casas) + " pb"
    if unidade == "anos":
        return numero(x, casas) + (" ano" if x == 1 else " anos")
    return numero(x, casas)


def _casas_dos_ticks(locs, escala: float) -> int:
    for c in range(4):
        if all(abs(round(v * escala, c) - v * escala) < 1e-9 for v in locs):
            return c
    return 4


def _eixo_numerico(eixo, unidade: str | None) -> None:
    """Ticks em português, com o número de casas que os próprios ticks pedem."""
    escala = 100 if unidade == "fracao" else 1

    def f(v, pos=None):
        return formatar(v, unidade, _casas_dos_ticks(eixo.get_majorticklocs(), escala))

    eixo.set_major_locator(MaxNLocator(nbins=6, steps=[1, 2, 2.5, 5, 10]))
    eixo.set_major_formatter(FuncFormatter(f))


def _eixo_datas(ax) -> None:
    """Datas em português, no formato que os ticks pedem: ``2026`` se todos caem em 1º de janeiro,
    ``jul/26`` se caem no dia 1º e ``17/dez`` nos demais casos."""
    ax.xaxis.set_major_locator(mdates.AutoDateLocator(minticks=4, maxticks=8))

    def f(x, pos=None):
        d = mdates.num2date(x)
        ticks = [mdates.num2date(v) for v in ax.xaxis.get_majorticklocs()]
        if all(t.month == 1 and t.day == 1 for t in ticks):
            return f"{d.year}"
        if all(t.day == 1 for t in ticks):
            return f"{MESES[d.month - 1]}/{d:%y}"
        return f"{d.day:02d}/{MESES[d.month - 1]}"

    ax.xaxis.set_major_formatter(FuncFormatter(f))


# ----------------------------------------------------------------------------- acabamento


def _rotulo(ax, t: Tema, x, y, texto: str, *, dx: float = 6, dy: float = 0, ha: str = "left", va: str = "center"):
    """Rótulo de um ponto, na cor do texto (nunca na cor da série)."""
    return ax.annotate(texto, (x, y), xytext=(dx, dy), textcoords="offset points", ha=ha, va=va, fontsize=9,
                       color=t.tinta, annotation_clip=False, zorder=5,
                       bbox=dict(boxstyle="round,pad=0.18", fc=t.fundo, ec="none", alpha=0.85))


def _ponto(ax, t: Tema, x, y, cor: str, **kw):
    """Marcador com anel na cor do fundo, para não sumir quando cruza uma linha."""
    return ax.plot(x, y, "o", ms=6.5, color=cor, mec=t.fundo, mew=1.6, zorder=4, **kw)


def _referencia(ax, t: Tema, y: float, texto: str | None = None, *, horizontal: bool = True):
    """Linha de referência tracejada na cor do texto secundário, com o nome no fim."""
    if horizontal:
        ax.axhline(y, color=t.tinta_secundaria, lw=1.1, ls=TRACO, zorder=1.5)
        if texto:
            ax.annotate(texto, (1, y), xycoords=("axes fraction", "data"), xytext=(0, 4), textcoords="offset points",
                        ha="right", va="bottom", fontsize=8.5, color=t.tinta_secundaria, zorder=5,
                        bbox=dict(boxstyle="round,pad=0.18", fc=t.fundo, ec="none", alpha=0.85))
    else:
        ax.axvline(y, color=t.tinta_secundaria, lw=1.1, ls=TRACO, zorder=1.5)


def _colunas_da_legenda(nomes, largura: int = 100) -> int:
    """Até 4 colunas, enquanto a soma dos nomes mais longos couber em ``largura`` caracteres."""
    tamanhos = sorted((len(str(n)) for n in nomes), reverse=True)
    n = min(len(tamanhos), 4)
    while n > 1 and sum(tamanhos[:n]) + 6 * n > largura:
        n -= 1
    return n


def _acabamento(ax, t: Tema, dono: bool, *, titulo=None, subtitulo=None, fonte=None, legenda: bool = False,
                colunas: int | None = None) -> None:
    """Legenda acima do gráfico, subtítulo acima dela e título no alto, alinhados à esquerda, e a fonte no pé."""
    fig = ax.figure
    altura = 6.0
    if legenda:
        alcas, nomes = ax.get_legend_handles_labels()
        if alcas:
            n = colunas or _colunas_da_legenda(nomes)
            ax.legend(alcas, nomes, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=n, frameon=False,
                      borderaxespad=0.25, borderpad=0, handlelength=1.5, handletextpad=0.5, columnspacing=1.6,
                      fontsize=9, labelcolor=t.tinta_secundaria)
            altura += 15.0 * math.ceil(len(alcas) / n) + 2
    if subtitulo:
        ax.text(0, 1, subtitulo, transform=offset_copy(ax.transAxes, fig=fig, y=altura, units="points"),
                ha="left", va="bottom", fontsize=9.5, color=t.tinta_secundaria)
        altura += 16.0
    if titulo:
        ax.text(0, 1, titulo, transform=offset_copy(ax.transAxes, fig=fig, y=altura, units="points"),
                ha="left", va="bottom", fontsize=12.5, fontweight="bold", color=t.tinta)
    if dono:
        base = 0.0
        if fonte:
            fig.text(0.012, 0.015, fonte, ha="left", va="bottom", fontsize=8, color=t.tinta_secundaria)
            base = 20 / (fig.get_figheight() * 72)
        fig.tight_layout(rect=(0, base, 1, 1))


def salvar(grafico, caminho, *, dpi: int = 200) -> None:
    """Grava a figura de um gráfico (o ``Axes`` que as funções devolvem, ou a ``Figure``) em PNG, SVG ou PDF.

    A borda é cortada no conteúdo e o fundo segue o tema.
    """
    fig = grafico.figure if hasattr(grafico, "figure") and not hasattr(grafico, "savefig") else grafico
    fig.savefig(caminho, dpi=dpi, bbox_inches="tight", pad_inches=0.18, facecolor=fig.get_facecolor())


def _com_datas(dados):
    """Troca um índice de períodos (``2026-12`` mensal, ``2026`` anual) pela data do fim de cada período,
    que o matplotlib sabe desenhar. Os demais índices passam como estão."""
    import pandas as pd

    if isinstance(dados.index, pd.PeriodIndex):
        dados = dados.copy()
        dados.index = dados.index.to_timestamp(how="end").normalize()
    return dados


def _linhas(ax, t: Tema, tabela, *, unidade, rotulo_final: bool, datas: bool | None = None) -> None:
    """Uma linha por coluna da tabela, contra o índice, com o último valor rotulado quando há uma série só."""
    import pandas as pd

    tabela = _com_datas(tabela)
    if tabela.shape[1] > len(t.series):
        raise ValueError(f"no máximo {len(t.series)} séries num gráfico: junte o resto ou separe em mais gráficos")
    datas = isinstance(tabela.index, pd.DatetimeIndex) if datas is None else datas
    for i, (nome, s) in enumerate(tabela.items()):
        s = s.dropna()
        ax.plot(s.index, s.to_numpy(dtype=float), color=t.cor(i), lw=LINHA, label=str(nome))
    if datas:
        _eixo_datas(ax)
    _eixo_numerico(ax.yaxis, unidade)
    if rotulo_final and tabela.shape[1] == 1:
        s = tabela.iloc[:, 0].dropna()
        if len(s):
            _ponto(ax, t, s.index[-1], s.iloc[-1], t.cor(0))
            _rotulo(ax, t, s.index[-1], s.iloc[-1], formatar(float(s.iloc[-1]), unidade))
    ax.margins(x=0.01)


__all__ = ["Tema", "TEMAS", "CLARO", "ESCURO", "usar_tema", "tema", "salvar", "numero", "formatar"]
