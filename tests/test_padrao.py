"""O padrão da biblioteca, conferido sempre que os testes rodam.

1. Toda função pública (e todo método público das classes) aparece em algum notebook de ``notebooks/``.
2. Todo notebook foi rodado de cima a baixo, sem erro e sem caminho da máquina de quem rodou nas saídas.
3. Todo nome de ``qbr.graficos`` aparece em ``tests/test_graficos.py``.

Um módulo novo entra em ``qbr.__all__`` e passa a ser conferido aqui sem mudar nada neste arquivo:
o teste falha até ele ganhar exemplo num notebook e gráfico com teste. Ver ``CONTRIBUTING.md``.
"""
import inspect
import json
import re
from pathlib import Path

import pytest

import qbr

RAIZ = Path(__file__).resolve().parents[1]
NOTEBOOKS = RAIZ / "notebooks"
sem_notebooks = pytest.mark.skipif(not NOTEBOOKS.is_dir(), reason="a pasta notebooks/ não vai no pacote do PyPI")

#: Funções públicas que ficam de fora dos notebooks, com o motivo.
FORA_DOS_NOTEBOOKS = {
    "qbr.dados.limpar_cache": "apagaria o cache de quem roda o notebook",
}


def _modulos():
    import qbr.graficos

    return [getattr(qbr, nome) for nome in qbr.__all__ if nome != "__version__"] + [qbr.graficos]


def _notebooks():
    return sorted(NOTEBOOKS.glob("*.ipynb"))


def _celulas(caminho):
    return json.loads(caminho.read_text(encoding="utf-8"))["cells"]


def _codigo_dos_notebooks() -> str:
    return "\n".join("".join(c["source"]) for nb in _notebooks() for c in _celulas(nb) if c["cell_type"] == "code")


def _o_que_precisa_de_exemplo():
    """Pares (nome completo, padrão que precisa aparecer no código dos notebooks)."""
    for mod in _modulos():
        for nome in mod.__all__:
            obj = getattr(mod, nome)
            completo = f"{mod.__name__}.{nome}"
            if completo in FORA_DOS_NOTEBOOKS:
                continue
            if inspect.isfunction(obj):
                yield completo, rf"\b{re.escape(nome)}\("
            elif inspect.isclass(obj) and obj.__module__.startswith("qbr") and not issubclass(obj, BaseException):
                for metodo, atributo in vars(obj).items():
                    if metodo.startswith("_") or not (callable(atributo) or isinstance(atributo, property)):
                        continue
                    if f"{completo}.{metodo}" not in FORA_DOS_NOTEBOOKS:
                        yield f"{completo}.{metodo}", rf"\.{re.escape(metodo)}\b"


@sem_notebooks
def test_toda_funcao_publica_tem_exemplo_num_notebook():
    codigo = _codigo_dos_notebooks()
    faltam = [nome for nome, padrao in _o_que_precisa_de_exemplo() if not re.search(padrao, codigo)]
    assert not faltam, "sem exemplo em notebooks/: " + ", ".join(faltam)


@sem_notebooks
def test_notebooks_rodados_de_cima_a_baixo_sem_erro():
    assert _notebooks(), "a pasta notebooks/ está vazia"
    for nb in _notebooks():
        codigo = [c for c in _celulas(nb) if c["cell_type"] == "code"]
        ordem = [c.get("execution_count") for c in codigo]
        assert ordem == list(range(1, len(codigo) + 1)), f"{nb.name}: rode o notebook inteiro, em ordem, antes de subir"
        erros = [o for c in codigo for o in c.get("outputs", []) if o.get("output_type") == "error"]
        assert not erros, f"{nb.name}: há célula com erro"


#: Trechos que denunciam a máquina de quem rodou o notebook: pasta de usuário, pasta temporária, cache.
CAMINHOS_LOCAIS = re.compile(r"[A-Za-z]:[\\/]+Users[\\/]|/home/[^/\s]+/|/Users/[^/\s]+/|AppData|\.cache[\\/]qbr")


@sem_notebooks
def test_saidas_dos_notebooks_sem_caminho_local():
    for nb in _notebooks():
        for c in _celulas(nb):
            for o in c.get("outputs", []):
                textos = [o.get("text", "")] + [v for k, v in o.get("data", {}).items() if k.startswith("text/")]
                texto = "".join("".join(t) if isinstance(t, list) else t for t in textos)
                achado = CAMINHOS_LOCAIS.search(texto)
                assert not achado, f"{nb.name}: a saída mostra um caminho da máquina ({achado.group(0)!r})"


@sem_notebooks
def test_notebooks_seguem_a_numeracao():
    for nb in _notebooks():
        assert re.fullmatch(r"\d{2}_[a-z0-9_]+\.ipynb", nb.name), f"{nb.name}: use NN_assunto.ipynb"


def test_todo_grafico_tem_teste():
    import qbr.graficos

    texto = (RAIZ / "tests" / "test_graficos.py").read_text(encoding="utf-8")
    faltam = [n for n in qbr.graficos.__all__ if not re.search(rf"\b{re.escape(n)}\b", texto)]
    assert not faltam, "sem teste em test_graficos.py: " + ", ".join(faltam)
