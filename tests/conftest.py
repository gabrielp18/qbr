import os

import pytest

import qbr


def pytest_addoption(parser):
    parser.addoption("--rede", action="store_true", default=False,
                     help="roda também os testes que baixam dado público (Banco Central, Tesouro, IBGE, CVM)")


def pytest_collection_modifyitems(config, items):
    if config.getoption("--rede"):
        return
    pular = pytest.mark.skip(reason="baixa dado público: rode com --rede")
    for item in items:
        if "rede" in item.keywords:
            item.add_marker(pular)


@pytest.fixture(scope="session", autouse=True)
def cache_dos_testes(tmp_path_factory):
    """Cache separado do cache do usuário. ``QBR_CACHE_TESTES`` reaproveita uma pasta entre rodadas."""
    pasta = os.environ.get("QBR_CACHE_TESTES") or tmp_path_factory.mktemp("cache_qbr")
    qbr.dados.definir_cache(pasta)
    yield pasta
    qbr.dados.definir_cache(None)
