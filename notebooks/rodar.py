"""Roda os notebooks desta pasta do começo ao fim e grava as saídas no próprio arquivo.

Uso::

    python notebooks/rodar.py                       # todos, em ordem
    python notebooks/rodar.py 05_curva_ntnb.ipynb   # só os nomes passados

Pede o ``nbclient`` e o ``ipykernel`` (``pip install -e ".[notebooks]"``).
"""
import sys
import time
from pathlib import Path

import nbformat
from nbclient import NotebookClient

PASTA = Path(__file__).resolve().parent


def main(nomes: list[str]) -> None:
    cadernos = [PASTA / n for n in nomes] if nomes else sorted(PASTA.glob("*.ipynb"))
    for caminho in cadernos:
        nb = nbformat.read(caminho, as_version=4)
        inicio = time.perf_counter()
        NotebookClient(nb, timeout=1500, kernel_name="python3", resources={"metadata": {"path": str(PASTA)}}).execute()
        with open(caminho, "w", encoding="utf-8", newline="\n") as f:  # LF também no Windows
            nbformat.write(nb, f)
        print(f"{caminho.name}: {time.perf_counter() - inicio:.0f} s", flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
