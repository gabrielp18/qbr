"""Gera os dois gráficos do ``qbr.graficos`` que aparecem na página inicial, no tema escuro do pacote.

São os gráficos do exemplo do README: a curva de juro real das NTN-B de 17/12/2026, com os títulos
negociados, e o leque do Vasicek estimado no CDI desde 2003. As datas são fixas, então os arquivos só
precisam ser refeitos se o exemplo mudar. Baixa dado do Banco Central e do IBGE, por isso pede rede.

Uso, na raiz do repositório:

    pip install ".[graficos]"
    python site/graficos_inicio.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")

from qbr import graficos, juros  # noqa: E402

DESTINO = Path(__file__).resolve().parent / "estatico" / "graficos"
DIA = "2026-12-17"


def main() -> None:
    DESTINO.mkdir(parents=True, exist_ok=True)
    with graficos.tema("escuro"):
        c = juros.curva_ntnb(DIA)
        ax = graficos.curva(c, residuos=juros.residuos_ntnb(DIA))
        graficos.salvar(ax, DESTINO / "curva_ntnb.png", dpi=150)

        r = juros.juro_continuo(juros.cdi_diario("2003-01-01", "2026-12-14"))
        mensal = r.groupby(r.index.to_period("M")).last()
        modelo = juros.vasicek(mensal)
        ax = graficos.leque(modelo, r.iloc[-1], historico=mensal["2016":],
                            simulacao=modelo.simular(r.iloc[-1], 5, caminhos=8, semente=7))
        graficos.salvar(ax, DESTINO / "vasicek_cdi.png", dpi=150)
    for arq in sorted(DESTINO.glob("*.png")):
        print(arq.name, f"{arq.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
