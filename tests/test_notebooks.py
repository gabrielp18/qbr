"""Roda cada notebook de ``notebooks/`` do começo ao fim, com dado público baixado na hora (``--rede``).

Pede o ``nbclient`` e o ``ipykernel`` (``pip install -e ".[notebooks]"``). Sem eles, o teste é pulado.
Para gravar as saídas nos arquivos, use ``python notebooks/rodar.py``.
"""
from pathlib import Path

import pytest

NOTEBOOKS = Path(__file__).resolve().parents[1] / "notebooks"
CADERNOS = sorted(NOTEBOOKS.glob("*.ipynb")) if NOTEBOOKS.is_dir() else []


@pytest.mark.rede
@pytest.mark.parametrize("caminho", CADERNOS, ids=[c.name for c in CADERNOS])
def test_notebook_roda_do_comeco_ao_fim(caminho, cache_dos_testes, monkeypatch):
    nbformat = pytest.importorskip("nbformat")
    nbclient = pytest.importorskip("nbclient")
    pytest.importorskip("ipykernel")
    monkeypatch.setenv("QBR_CACHE", str(cache_dos_testes))
    nb = nbformat.read(caminho, as_version=4)
    nbclient.NotebookClient(nb, timeout=1200, kernel_name="python3",
                            resources={"metadata": {"path": str(NOTEBOOKS)}}).execute()
