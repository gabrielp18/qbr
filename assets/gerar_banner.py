"""Gera assets/banner.svg e assets/banner-escuro.svg com o CDI real desde 2000, baixado pelo próprio qbr.

Uso:  python assets/gerar_banner.py

As letras saem como caminho de SVG, porque o GitHub não carrega fonte dentro de imagem. As fontes são
Montserrat e Inter, lidas da pasta em ``QBR_FONTES`` (padrão: ../reel-di-10/assets/fonts, ao lado do
repositório), e o script precisa do fonttools, que não é dependência do pacote.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

import pandas as pd
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

from qbr import juros

RAIZ = Path(__file__).resolve().parents[1]
FONTES = Path(os.environ.get("QBR_FONTES", RAIZ.parent / "reel-di-10" / "assets" / "fonts"))
MONTSERRAT, INTER = FONTES / "Montserrat.ttf", FONTES / "Inter[opsz,wght].ttf"

W, H = 1200, 300
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]

CORES = {
    "claro": dict(marca="#1B2A4A", destaque="#C2401F", sub="#4A5872", rotulo="#4A5872", fraco="#8A94A6",
                  linha="#1E56B8", area="#1E56B8", base="#D5DCE8", separador="#D5DCE8"),
    "escuro": dict(marca="#EEF2FA", destaque="#E4683F", sub="#A9B6CC", rotulo="#A9B6CC", fraco="#6E7A90",
                   linha="#5B93F0", area="#5B93F0", base="#33415C", separador="#33415C"),
}

_fontes: dict = {}


def _fonte(arquivo: Path, peso: int) -> TTFont:
    chave = (arquivo, peso)
    if chave not in _fontes:
        f = TTFont(str(arquivo))
        if "fvar" in f:
            eixos = {a.axisTag: a.defaultValue for a in f["fvar"].axes}
            eixos["wght"] = peso
            f = instancer.instantiateVariableFont(f, eixos)
        _fontes[chave] = f
    return _fontes[chave]


def texto(s: str, arquivo: Path, peso: int, altura: float, x: float, y: float, cor: str,
          espaco: float = 0, ancora: str = "inicio") -> tuple[str, float]:
    """Texto em caminho de SVG com altura de maiúscula ``altura`` e linha de base em ``y``. Devolve (svg, largura)."""
    f = _fonte(arquivo, peso)
    gs, cmap = f.getGlyphSet(), f.getBestCmap()
    cap = f["OS/2"].sCapHeight or 700
    esc = altura / cap
    cx, partes = 0.0, []
    for ch in s:
        nome = cmap[ord(ch)]
        pen = SVGPathPen(gs)
        gs[nome].draw(TransformPen(pen, (1, 0, 0, -1, cx, 0)))
        partes.append(pen.getCommands())
        cx += gs[nome].width + espaco / esc
    largura = (cx - espaco / esc) * esc
    x0 = x - largura if ancora == "fim" else x - largura / 2 if ancora == "meio" else x
    d = re.sub(r"-?\d+\.\d+", lambda m: str(round(float(m.group()))), " ".join(partes))
    return f'<path transform="translate({x0:.1f} {y:.1f}) scale({esc:.5f})" fill="{cor}" d="{d}"/>', largura


def pct(v: float, casas: int) -> str:
    return f"{100 * v:.{casas}f}".replace(".", ",") + "%"


def serie_mensal() -> pd.Series:
    """CDI anualizado (SGS 4389), média de cada mês, desde jan/2000."""
    return juros.cdi_ao_ano("2000-01-01").resample("MS").mean().dropna()


def banner(cdi: pd.Series, c: dict) -> str:
    partes = []
    # marca: "qbr" com o traço de destaque, como no banner do quantitativo-brasil
    svg, larg = texto("qbr", MONTSERRAT, 700, 96, 70, 162, c["marca"], espaco=-2)
    partes.append(svg)
    partes.append(f'<rect x="{70 + larg + 14:.1f}" y="154" width="42" height="8" fill="{c["destaque"]}"/>')
    partes.append(texto("Dados do Banco Central,", INTER, 450, 17, 72, 214, c["sub"])[0])
    partes.append(texto("dias úteis e CDI na base 252", INTER, 450, 17, 72, 242, c["sub"])[0])
    partes.append(f'<rect x="470" y="60" width="2" height="186" fill="{c["separador"]}"/>')

    # gráfico do CDI
    x0, x1, y_topo, y_base = 520, 1130, 92, 246
    t = (cdi.index - cdi.index[0]).days.to_numpy()
    xs = x0 + (x1 - x0) * t / t[-1]
    teto = 0.30
    ys = y_base - (y_base - y_topo) * cdi.to_numpy() / teto
    pontos = " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))
    partes.append(f'<polygon points="{x0},{y_base} {pontos} {x1:.1f},{y_base}" fill="{c["area"]}" fill-opacity="0.10"/>')
    partes.append(f'<rect x="{x0}" y="{y_base}" width="{x1 - x0}" height="1.5" fill="{c["base"]}"/>')
    partes.append(f'<polyline points="{pontos}" fill="none" stroke="{c["linha"]}" stroke-width="2.5" '
                  'stroke-linejoin="round" stroke-linecap="round"/>')

    partes.append(texto("CDI ao ano desde 2000, baixado com o qbr", INTER, 500, 13, x0, 62, c["rotulo"])[0])
    for ano in (2000, 2010, 2020):
        i = (pd.Timestamp(f"{ano}-01-01") - cdi.index[0]).days
        partes.append(texto(str(ano), INTER, 450, 11, x0 + (x1 - x0) * i / t[-1], y_base + 22, c["fraco"])[0])

    def rotulo(i: int, linhas: list[str], dy: float, ancora: str = "meio", dx: float = 0) -> None:
        partes.append(f'<circle cx="{xs[i]:.1f}" cy="{ys[i]:.1f}" r="4.5" fill="{c["linha"]}"/>')
        for k, s in enumerate(linhas):
            partes.append(texto(s, INTER, 600 if k == 0 else 450, 13 if k == 0 else 11, xs[i] + dx,
                                ys[i] + dy + 17 * k, c["rotulo"], ancora=ancora)[0])

    def quando(i: int) -> str:
        d = cdi.index[i]
        return f"{MESES[d.month - 1]}/{d.year}"

    imax, imin, ifim = int(cdi.argmax()), int(cdi.argmin()), len(cdi) - 1
    rotulo(imax, [pct(cdi.iloc[imax], 1), quando(imax)], 2, ancora="inicio", dx=14)
    rotulo(imin, [pct(cdi.iloc[imin], 1), quando(imin)], -50, dx=-16)
    rotulo(ifim, [pct(cdi.iloc[ifim], 2), quando(ifim)], -44, ancora="fim")

    rotulo_acess = (f"qbr: dados do Banco Central, dias úteis e CDI na base 252, em Python. Gráfico do CDI ao ano "
                    f"de {quando(0)} a {quando(ifim)}, com máxima de {pct(cdi.iloc[imax], 1)} em {quando(imax)}, "
                    f"mínima de {pct(cdi.iloc[imin], 1)} em {quando(imin)} e {pct(cdi.iloc[ifim], 2)} em {quando(ifim)}.")
    corpo = "\n  ".join(partes)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" '
            f'aria-label="{rotulo_acess}">\n  {corpo}\n</svg>\n')


if __name__ == "__main__":
    cdi = serie_mensal()
    for tema, arquivo in (("claro", "banner.svg"), ("escuro", "banner-escuro.svg")):
        (RAIZ / "assets" / arquivo).write_bytes(banner(cdi, CORES[tema]).encode("utf-8"))
    print(f"ok: {cdi.index[0]:%m/%Y} a {cdi.index[-1]:%m/%Y}, máx {cdi.max():.4f} em {cdi.idxmax():%m/%Y}, "
          f"mín {cdi.min():.4f} em {cdi.idxmin():%m/%Y}, último {cdi.iloc[-1]:.4f}")
