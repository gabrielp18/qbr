"""Gera ``site/estatico/dados.js``, com os números do gráfico da página inicial.

O gráfico mostra quanto uma aplicação de R$ 1 milhão a CDI + spread equivalente ganhou de outra a
110% do CDI, de 02/08/2023 a 30/11/2026, o exemplo do guia. O período é fechado, então o arquivo
só precisa ser refeito se o exemplo mudar. Baixa o CDI do SGS, por isso pede rede.

Uso, na raiz do repositório:

    python site/dados_inicio.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

import qbr
from qbr import juros

INICIO, FIM = "2023-08-02", "2026-11-30"
DESTINO = Path(__file__).resolve().parent / "estatico" / "dados.js"


def main() -> None:
    s = juros.spread_equivalente(1.10, 0.1365)
    a = juros.indice_cdi(INICIO, FIM, percentual=1.10)
    b = juros.indice_cdi(INICIO, FIM, spread=s)
    diferenca = (b - a) * 1e6
    cdi = juros.cdi_ao_ano(INICIO, FIM)
    # um ponto por semana, no último dia útil de cada uma
    pontos = []
    for _, semana in diferenca.groupby(pd.Grouper(freq="W-FRI")):
        if len(semana):
            dia = semana.index[-1]
            pontos.append([dia.strftime("%Y-%m-%d"), round(float(semana.iloc[-1]), 2),
                           round(float(cdi.loc[:dia].iloc[-1]), 5)])
    dados = {"spread": round(float(s), 6), "fim_a": round(float(a.iloc[-1]), 4),
             "fim_b": round(float(b.iloc[-1]), 4), "diferenca": pontos}
    cabecalho = (f"// Gerado por site/dados_inicio.py com o qbr {qbr.__version__}: diferença entre CDI + spread "
                 f"equivalente e 110% do CDI, por R$ 1 milhão, de {INICIO} a {FIM}.\n")
    DESTINO.write_text(cabecalho + "window.QBR = " + json.dumps(dados, ensure_ascii=False) + ";\n",
                       encoding="utf-8", newline="\n")
    print(f"{len(pontos)} semanas, de {pontos[0][0]} a {pontos[-1][0]}: R$ {pontos[-1][1]:,.2f} no fim")


if __name__ == "__main__":
    main()
