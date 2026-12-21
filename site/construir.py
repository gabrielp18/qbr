"""Gera o site do qbr na pasta ``_site``, pronto para o GitHub Pages.

A página inicial e as notas saem de ``site/paginas``. A referência sai das docstrings do pacote
importado, então o site documenta exatamente o código da versão que foi construída. No fim, o
script confere todos os links internos e para com erro se algum apontar para página ou âncora que
não existe.

Uso, na raiz do repositório:

    pip install -e .
    python site/construir.py
    python -m http.server -d _site 8000
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import importlib
import inspect
import io
import json
import keyword
import math
import re
import shutil
import tokenize
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlparse

import qbr
from conferido import CONFERIDO

AQUI = Path(__file__).resolve().parent
REPO = AQUI.parent
URL = "https://qbr.gabrielppires.com/"
GITHUB = "https://github.com/gabrielp18/qbr"
PYPI = "https://pypi.org/project/qbr/"
VERSAO = qbr.__version__
PACOTE = Path(qbr.__file__).resolve().parent
# Versão do código para onde apontam os links "código" e os testes. O workflow passa a tag.
CODIGO = "main"
# Raiz do código documentado, de onde vêm o CHANGELOG.md e os testes citados. O workflow passa
# uma cópia da última tag.
FONTE = REPO

# Títulos das seções da referência, pelo submódulo onde cada função foi escrita.
GRUPOS = {
    "qbr.dados.bcb": ("bcb", "Banco Central"),
    "qbr.dados.selic": ("selic", "Negócios no Selic"),
    "qbr.dados.tesouro": ("tesouro", "Tesouro Direto"),
    "qbr.dados.ibge": ("ibge", "IBGE"),
    "qbr.dados.cvm": ("cvm", "CVM"),
    "qbr.dados.ifdata": ("ifdata", "IF.data do Banco Central"),
    "qbr._cache": ("cache", "Cache e erros"),
    "qbr._rede": ("cache", "Cache e erros"),
    "qbr.juros.cdi": ("cdi", "CDI"),
    "qbr.juros.curva": ("curva", "Curva de juros"),
    "qbr.juros.curto_prazo": ("curto_prazo", "Modelos de taxa curta"),
    "qbr.credito.fidc": ("fidc", "FIDC"),
    "qbr.credito.fundos": ("fundos", "Carteira dos fundos"),
    "qbr.credito.merton": ("merton", "Modelo de Merton"),
    "qbr.credito.spread": ("spread", "z-spread"),
    "qbr.credito.painel_spreads": ("painel_spreads", "Painel de spreads"),
    "qbr.credito.dts": ("dts", "DTS e VaR de spread"),
    "qbr.risco.var": ("var", "VaR e ES"),
    "qbr.risco.backtest": ("backtest", "Backtest do VaR"),
    "qbr.risco.desempenho": ("desempenho", "Drawdown e Sharpe"),
    "qbr.estat.regressao": ("regressao", "Regressão"),
    "qbr.estat.bootstrap": ("bootstrap", "Bootstrap em blocos"),
    "qbr.estat.multiplos": ("multiplos", "Testes múltiplos"),
    "qbr.graficos._risco": ("risco", "Risco e estatística"),
    "qbr.credito.logit": ("logit", "Logística com penalidade L2"),
    "qbr.credito.validacao": ("validacao", "Validação de modelos"),
    "qbr.graficos._credito": ("credito", "Crédito"),
    "qbr.graficos._calendario": ("calendario", "Calendário"),
    "qbr.graficos._titulos": ("titulos", "Títulos"),
}

# Descrição das constantes, que não têm docstring.
CONSTANTES = {
    "calendario.ANO_MIN": "Primeiro ano aceito pelas funções do calendário.",
    "calendario.ANO_MAX": "Último ano aceito pelas funções do calendário.",
    "calendario.BASE": "Dias úteis num ano, a base em que o mercado conta prazo.",
    "calendario.LEI_20_DE_NOVEMBRO": "Publicação da Lei 14.759, que criou o feriado de 20 de novembro. Até essa "
                                     "data, o 20/11 de 2024 em diante contava como dia útil.",
    "dados.SERIES": "Apelidos que :func:`sgs` aceita, com o código de cada série no SGS.",
    "titulos.TITULOS": "Códigos dos títulos aceitos.",
    "titulos.NOMES_TESOURO_DIRETO": "Nome de cada título no Tesouro Direto, com o código correspondente.",
    "titulos.LTN": "Código da LTN, o Tesouro Prefixado.",
    "titulos.NTNF": "Código da NTN-F, o Tesouro Prefixado com Juros Semestrais.",
    "titulos.NTNB": "Código da NTN-B, o Tesouro IPCA+ com Juros Semestrais.",
    "titulos.NTNB_PRINCIPAL": "Código da NTN-B Principal, o Tesouro IPCA+.",
    "titulos.LFT": "Código da LFT, o Tesouro Selic.",
    "titulos.RENDA": "Código do Tesouro Renda+ Aposentadoria Extra.",
    "titulos.EDUCA": "Código do Tesouro Educa+.",
    "titulos.CUPOM_NTNF": "Cupom semestral da NTN-F, em reais por R$ 1.000 de face: 1.000 × (1,10^0,5 − 1), na 5ª casa.",
    "titulos.CUPOM_NTNB": "Cupom semestral da NTN-B, em % do VNA: 100 × (1,06^0,5 − 1), na 6ª casa.",
    "titulos.DIA_DO_IPCA": "Dia do mês seguinte a partir do qual o VNA usa o IPCA divulgado. O IBGE divulga entre "
                           "os dias 8 e 12.",
}

# Páginas escritas à mão, na ordem do menu. A referência entra depois de "guia".
NOTAS = [
    ("conferencia/", "Como conferi", "conferencia.html",
     "Os números publicados que os testes do qbr refazem, e como rodar os testes."),
    ("notas/fontes/", "Cuidados com as fontes", "fontes.html",
     "O que cada fonte de dado pede e que as funções do qbr já resolvem."),
    ("notas/vna/", "Como o VNA é calculado", "vna.html",
     "A conta do VNA da NTN-B e da LFT, e como ela foi conferida contra o Selic e o Tesouro Direto."),
]


def esc(t: str) -> str:
    return html.escape(str(t), quote=False)


def attr(t: str) -> str:
    return html.escape(str(t), quote=True)


# ---------------------------------------------------------------------------------------------
# Realce de código Python, com o tokenize da biblioteca padrão

_STRINGS = {tokenize.STRING} | {getattr(tokenize, n) for n in
                                ("FSTRING_START", "FSTRING_MIDDLE", "FSTRING_END",
                                 "TSTRING_START", "TSTRING_MIDDLE", "TSTRING_END") if hasattr(tokenize, n)}
_PULA = {tokenize.NEWLINE, tokenize.NL, tokenize.INDENT, tokenize.DEDENT, tokenize.ENDMARKER}


def realcar(codigo: str) -> str:
    codigo = codigo.strip("\n")
    linhas = codigo.splitlines(keepends=True)
    inicios = [0]
    for linha in linhas:
        inicios.append(inicios[-1] + len(linha))
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(codigo + "\n").readline))
    except (tokenize.TokenError, SyntaxError):
        return esc(codigo)
    sig = [t for t in toks if t.type not in _PULA and t.type != tokenize.COMMENT]
    seguinte = {id(a): b for a, b in zip(sig, sig[1:])}
    saida, ultimo = [], 0
    for t in toks:
        if t.type in _PULA:
            continue
        ini = inicios[t.start[0] - 1] + t.start[1]
        fim = inicios[t.end[0] - 1] + t.end[1]
        if fim <= ini:
            continue
        saida.append(esc(codigo[ultimo:ini]))
        texto = codigo[ini:fim]
        classe = None
        if t.type == tokenize.NAME:
            prox = seguinte.get(id(t))
            if keyword.iskeyword(texto):
                classe = "k"
            elif prox is not None and prox.string == "(":
                classe = "f"
        elif t.type in _STRINGS:
            classe = "s"
        elif t.type == tokenize.NUMBER:
            classe = "n"
        elif t.type == tokenize.COMMENT:
            classe = "c"
        saida.append(f'<span class="{classe}">{esc(texto)}</span>' if classe else esc(texto))
        ultimo = fim
    saida.append(esc(codigo[ultimo:]))
    return "".join(saida)


# ---------------------------------------------------------------------------------------------
# Inventário da API pública

class Item:
    """Uma função, classe ou constante pública, com o endereço dela no site."""

    def __init__(self, modulo: str, nome: str, obj):
        self.modulo, self.nome, self.obj = modulo, nome, obj
        self.chave = f"{modulo}.{nome}"
        self.url = f"referencia/{modulo}/#{nome}"
        if inspect.isclass(obj):
            self.tipo = "classe"
        elif callable(obj):
            self.tipo = "função"
        else:
            self.tipo = "constante"
        origem = getattr(obj, "__module__", "") if self.tipo != "constante" else ""
        self.grupo = GRUPOS.get(origem)
        if self.grupo is None and origem.startswith(f"qbr.{modulo}."):
            parte = origem.rsplit(".", 1)[1].lstrip("_")
            self.grupo = (parte, parte.replace("_", " ").capitalize())


# Ordem dos módulos no site: do dado bruto ao preço do título. Módulo novo entra no fim.
ORDEM = ["dados", "calendario", "juros", "titulos", "credito", "risco", "estat"]


def modulos_publicos() -> list[str]:
    nomes = [n for n in qbr.__all__ if n != "__version__"]
    nomes.sort(key=lambda n: (ORDEM.index(n) if n in ORDEM else len(ORDEM), n))
    for pasta in sorted(PACOTE.iterdir()):
        nome = pasta.stem
        if nome.startswith("_") or nome in nomes or not (pasta.is_dir() or pasta.suffix == ".py"):
            continue
        if pasta.is_dir() and not (pasta / "__init__.py").exists():
            continue
        try:
            importlib.import_module(f"qbr.{nome}")
        except ImportError as erro:  # um módulo opcional sem a dependência instalada
            print(f"aviso: qbr.{nome} ficou fora do site ({erro})")
            continue
        nomes.append(nome)
    return nomes


def inventario(modulos: list[str]) -> dict[str, list[Item]]:
    api = {}
    for m in modulos:
        mod = importlib.import_module(f"qbr.{m}")
        nomes = getattr(mod, "__all__", [n for n in vars(mod) if not n.startswith("_")])
        api[m] = [Item(m, n, getattr(mod, n)) for n in nomes]
    return api


def montar_alvos(api: dict[str, list[Item]]) -> dict[str, str]:
    """Nome completo (qbr.juros.cdi_acumulado) para o endereço no site, para resolver :func:`...`."""
    alvos = {}
    for m, itens in api.items():
        alvos[f"qbr.{m}"] = f"referencia/{m}/"
        for it in itens:
            alvos[f"qbr.{it.chave}"] = it.url
            if it.grupo:
                origem = it.obj.__module__
                alvos.setdefault(origem, f"referencia/{m}/#grupo-{it.grupo[0]}")
            if it.tipo == "classe":
                for nome, _ in membros(it.obj):
                    alvos[f"qbr.{it.chave}.{nome}"] = f"referencia/{m}/#{it.nome}.{nome}"
    return alvos


def membros(classe) -> list[tuple[str, object]]:
    saida = []
    for nome, valor in vars(classe).items():
        if nome.startswith("_"):
            continue
        if isinstance(valor, (staticmethod, classmethod)):
            valor = valor.__func__
        if inspect.isfunction(valor) or isinstance(valor, property):
            saida.append((nome, valor))
    return saida


# ---------------------------------------------------------------------------------------------
# Docstring para HTML: parágrafos, listas, tabelas simples, blocos literais e :func:`...`

RE_PAPEL = re.compile(r":(func|class|mod|data|meth|attr):`([^`]+)`|``(.+?)``")
RE_BORDA = re.compile(r"^\s*=+(\s+=+)+\s*$")
RE_NUM = re.compile(r"^(\d+)\.\s+")


class Contexto:
    def __init__(self, alvos: dict[str, str], raiz: str, modulo: str = "", classe: str = ""):
        self.alvos, self.raiz, self.modulo, self.classe = alvos, raiz, modulo, classe

    def resolver(self, alvo: str) -> str | None:
        alvo = alvo.lstrip("~").rstrip("()")
        candidatos = [alvo] if alvo.startswith("qbr.") else []
        if self.classe:
            candidatos.append(f"qbr.{self.modulo}.{self.classe}.{alvo}")
        candidatos += [f"qbr.{self.modulo}.{alvo}", f"qbr.{alvo}"]
        for c in candidatos:
            if c in self.alvos:
                return self.alvos[c]
        fim = [k for k in self.alvos if k.endswith("." + alvo)]
        return self.alvos[fim[0]] if len(fim) == 1 else None


def inline(texto: str, ctx: Contexto) -> str:
    partes, pos = [], 0
    for m in RE_PAPEL.finditer(texto):
        partes.append(esc(texto[pos:m.start()]))
        if m.group(1):
            url = ctx.resolver(m.group(2))
            codigo = f"<code>{esc(m.group(2))}</code>"
            partes.append(f'<a href="{ctx.raiz}{url}">{codigo}</a>' if url else codigo)
        else:
            partes.append(f"<code>{esc(m.group(3))}</code>")
        pos = m.end()
    partes.append(esc(texto[pos:]))
    return "".join(partes)


def _tabela_simples(linhas: list[str], ctx: Contexto) -> str:
    borda = next(ln for ln in linhas if RE_BORDA.match(ln))
    inicios = [m.start() for m in re.finditer(r"=+", borda)]
    conteudo = [ln for ln in linhas if not RE_BORDA.match(ln) and ln.strip()]

    def celulas(ln):
        cortes = inicios[1:] + [None]
        return [ln[a:b].strip() if a < len(ln) else "" for a, b in zip(inicios, cortes)]

    cab, corpo = celulas(conteudo[0]), [celulas(ln) for ln in conteudo[1:]]
    th = "".join(f"<th>{inline(c, ctx)}</th>" for c in cab)
    tr = "".join("<tr>" + "".join(f"<td>{inline(c, ctx)}</td>" for c in linha) + "</tr>" for linha in corpo)
    return f'<div class="tabela"><table><thead><tr>{th}</tr></thead><tbody>{tr}</tbody></table></div>'


def docstring(doc: str | None, ctx: Contexto) -> str:
    if not doc:
        return ""
    linhas = doc.expandtabs().split("\n")
    saida, i, n = [], 0, len(linhas)

    def comeca_bloco(ln):
        s = ln.lstrip()
        return ln.startswith("- ") or RE_NUM.match(ln) or RE_BORDA.match(ln) or not s

    while i < n:
        ln = linhas[i]
        if not ln.strip():
            i += 1
            continue
        if RE_BORDA.match(ln):
            bloco, bordas = [], 0
            while i < n and bordas < 3:
                if RE_BORDA.match(linhas[i]):
                    bordas += 1
                bloco.append(linhas[i])
                i += 1
            saida.append(_tabela_simples(bloco, ctx))
            continue
        lista = None
        if ln.startswith("- "):
            lista, marca, recuo = "ul", re.compile(r"^- "), 2
        elif RE_NUM.match(ln):
            lista, marca, recuo = "ol", RE_NUM, 3
        if lista:
            itens = []
            while i < n and (marca.match(linhas[i]) or (itens and linhas[i].startswith(" " * recuo) and linhas[i].strip())):
                if marca.match(linhas[i]):
                    itens.append(marca.sub("", linhas[i], count=1).strip())
                else:
                    itens[-1] += " " + linhas[i].strip()
                i += 1
            lis = "".join(f"<li>{inline(t, ctx)}</li>" for t in itens)
            saida.append(f"<{lista}>{lis}</{lista}>")
            continue
        par = []
        while i < n and linhas[i].strip() and not (par and comeca_bloco(linhas[i])):
            par.append(linhas[i].strip())
            i += 1
        texto = " ".join(par)
        literal = texto.endswith("::")
        if literal:
            texto = texto[:-1]
        saida.append(f"<p>{inline(texto, ctx)}</p>")
        if literal:
            while i < n and not linhas[i].strip():
                i += 1
            bloco = []
            while i < n and (not linhas[i].strip() or linhas[i].startswith(" ")):
                bloco.append(linhas[i])
                i += 1
            recuo = min(len(b) - len(b.lstrip()) for b in bloco if b.strip())
            codigo = "\n".join(b[recuo:] for b in bloco).strip("\n")
            saida.append(f'<div class="codigo"><pre><code>{realcar(codigo)}</code></pre></div>')
    return "\n".join(saida)


def resumo(doc: str | None, ctx: Contexto) -> str:
    """A primeira linha da docstring, em HTML."""
    if not doc:
        return ""
    return inline(doc.strip().split("\n\n")[0].replace("\n", " "), ctx)


def texto_puro(t: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", "", t))


# ---------------------------------------------------------------------------------------------
# Assinaturas, código-fonte e constantes

def _valor_padrao(v) -> str:
    if isinstance(v, float) and math.isclose(v, 1 / 12):
        return "1/12"
    return repr(v)


def assinatura(obj, nome: str, prefixo: str, metodo: bool = False) -> str:
    try:
        sig = inspect.signature(obj)
    except (TypeError, ValueError):
        return f'<span class="mod">{esc(prefixo)}</span><span class="nome">{esc(nome)}</span>'
    params = list(sig.parameters.values())
    if metodo and params and params[0].name in ("self", "cls"):
        params = params[1:]
    partes, viu_estrela = [], False
    for p in params:
        if p.kind == p.KEYWORD_ONLY and not viu_estrela:
            partes.append("*")
            viu_estrela = True
        if p.kind == p.VAR_POSITIONAL:
            viu_estrela = True
            partes.append("*" + p.name)
        elif p.kind == p.VAR_KEYWORD:
            partes.append("**" + p.name)
        elif p.default is p.empty:
            partes.append(p.name)
        else:
            partes.append(f"{p.name}={_valor_padrao(p.default)}")
    ret = sig.return_annotation
    retorno = ""
    if not inspect.isclass(obj) and ret not in (inspect.Signature.empty, None, "None"):
        retorno = f' <span class="ret">→ {esc(ret if isinstance(ret, str) else getattr(ret, "__name__", ret))}</span>'
    cabeca = f'<span class="mod">{esc(prefixo)}</span><span class="nome">{esc(nome)}</span>'
    plano = prefixo + nome + "(" + ", ".join(partes) + ")"
    if len(plano) <= 78:
        return f"{cabeca}({esc(', '.join(partes))}){retorno}"
    corpo = "".join(f"\n    {esc(p)}," for p in partes)
    return f"{cabeca}({corpo}\n){retorno}"


def fonte(obj) -> str | None:
    try:
        arquivo = Path(inspect.getsourcefile(obj)).resolve()
        linha = inspect.getsourcelines(obj)[1]
        caminho = arquivo.relative_to(PACOTE.parent).as_posix()
    except (TypeError, OSError, ValueError):
        return None
    return f"{GITHUB}/blob/{CODIGO}/src/{caminho}#L{linha}"


def doc_da_constante(item: Item) -> str:
    if item.chave in CONSTANTES:
        return CONSTANTES[item.chave]
    mod = importlib.import_module(f"qbr.{item.modulo}")
    base = Path(mod.__file__).parent if mod.__file__.endswith("__init__.py") else Path(mod.__file__)
    arquivos = sorted(base.rglob("*.py")) if base.is_dir() else [base]
    padrao = re.compile(rf"^{re.escape(item.nome)}\s*(:[^=]+)?=")
    for arq in arquivos:
        linhas = arq.read_text(encoding="utf-8").splitlines()
        for k, ln in enumerate(linhas):
            if padrao.match(ln):
                antes = []
                j = k - 1
                while j >= 0 and linhas[j].strip().startswith("#:"):
                    antes.insert(0, linhas[j].strip()[2:].strip())
                    j -= 1
                if antes:
                    return " ".join(antes)
                if "  # " in ln:
                    return ln.split("  # ", 1)[1].strip()
    return ""


def valor_constante(v) -> str:
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, dt.date):
        return f"date({v.year}, {v.month}, {v.day})"
    if isinstance(v, dict):
        return f"dicionário com {len(v)} itens"
    texto = repr(v)
    return texto if len(texto) <= 70 else texto[:67] + "..."


# ---------------------------------------------------------------------------------------------
# Páginas da referência

def conferir_testes() -> list[str]:
    """Os testes citados em conferido.py precisam existir no código documentado."""
    erros = []
    for chave, itens in CONFERIDO.items():
        for _, arquivo, teste in itens:
            caminho = FONTE / "tests" / arquivo
            texto = caminho.read_text(encoding="utf-8") if caminho.exists() else ""
            if not re.search(rf"^def {re.escape(teste)}\(", texto, flags=re.M):
                erros.append(f"{chave}: {arquivo}::{teste} não existe")
    return erros


def bloco_conferido(chave: str) -> str:
    itens = CONFERIDO.get(chave)
    if not itens:
        return ""
    lis = []
    for texto, arquivo, teste in itens:
        link = f"{GITHUB}/blob/{CODIGO}/tests/{arquivo}"
        lis.append(f'<li>{texto} <a class="teste" href="{link}">{esc(arquivo)}::{esc(teste)}</a></li>')
    marca = ('<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
             'stroke-width="2.4" aria-hidden="true"><path d="M20 6 9 17l-5-5"/></svg>')
    return (f'<div class="conferido">{marca}<div><b>Conferido contra</b><ul>{"".join(lis)}</ul></div></div>')


def verbete(item: Item, ctx: Contexto) -> str:
    obj = item.obj
    prefixo = f"qbr.{item.modulo}."
    link_fonte = fonte(obj)
    fonte_html = f'<a class="fonte" href="{link_fonte}">código</a>' if link_fonte else ""
    if item.tipo == "classe":
        ctx_c = Contexto(ctx.alvos, ctx.raiz, item.modulo, item.nome)
        sig = "class " + assinatura(obj, item.nome, prefixo)
        corpo = docstring(inspect.getdoc(obj), ctx_c)
        ms = []
        for nome, valor in membros(obj):
            alvo = f"{item.nome}.{nome}"
            if isinstance(valor, property):
                cab = f'<span class="nome">.{esc(nome)}</span> <span class="ret">propriedade</span>'
                doc = inspect.getdoc(valor.fget)
            else:
                cab = assinatura(valor, nome, ".", metodo=True)
                doc = inspect.getdoc(valor)
            ms.append(f'<div class="membro" id="{attr(alvo)}"><div class="membro-sig">{cab}</div>'
                      f'{docstring(doc, ctx_c)}</div>')
        membros_html = f'<div class="membros">{"".join(ms)}</div>' if ms else ""
    else:
        sig = assinatura(obj, item.nome, prefixo)
        corpo = docstring(inspect.getdoc(obj), ctx)
        membros_html = ""
    rotulo = '<span class="tipo">classe</span>' if item.tipo == "classe" else ""
    return (f'<h3 id="{attr(item.nome)}" class="verbete-titulo"><code>{esc(item.nome)}</code>{rotulo}{fonte_html}</h3>\n'
            f'<div class="verbete"><div class="assinatura">{sig}</div>'
            f'<div class="verbete-corpo">{corpo}{membros_html}{bloco_conferido(item.chave)}</div></div>')


def tabela_constantes(itens: list[Item], ctx: Contexto) -> str:
    linhas, extras = [], []
    for it in itens:
        desc = inline(doc_da_constante(it), ctx)
        linhas.append(f'<tr id="{attr(it.nome)}"><td><code>{esc(it.nome)}</code></td>'
                      f'<td><code>{esc(valor_constante(it.obj))}</code></td><td>{desc}</td></tr>')
        if isinstance(it.obj, dict):
            corpo = "".join(f"<tr><td><code>{esc(repr(k))}</code></td><td><code>{esc(repr(v))}</code></td></tr>"
                            for k, v in it.obj.items())
            extras.append(f'<details class="dicionario"><summary><code>{esc(it.nome)}</code>, '
                          f'{len(it.obj)} itens</summary><table><tbody>{corpo}</tbody></table></details>')
    return (f'<div class="tabela"><table class="constantes"><thead><tr><th>Nome</th><th>Valor</th>'
            f'<th>O que é</th></tr></thead><tbody>{"".join(linhas)}</tbody></table></div>{"".join(extras)}')


def pagina_modulo(m: str, itens: list[Item], alvos: dict[str, str]) -> str:
    ctx = Contexto(alvos, "../../", m)
    mod = importlib.import_module(f"qbr.{m}")
    partes = [f'<h1><code class="h1-codigo">qbr.{esc(m)}</code></h1>',
              f'<div class="doc-modulo">{docstring(inspect.getdoc(mod), ctx)}</div>']
    funcoes = [it for it in itens if it.tipo != "constante"]
    constantes = [it for it in itens if it.tipo == "constante"]
    grupos: list[tuple[tuple[str, str] | None, list[Item]]] = []
    for it in funcoes:
        if grupos and grupos[-1][0] == it.grupo:
            grupos[-1][1].append(it)
        else:
            achado = next((g for g in grupos if g[0] == it.grupo), None)
            if achado:
                achado[1].append(it)
            else:
                grupos.append((it.grupo, [it]))
    for grupo, lista in grupos:
        if grupo and len(grupos) > 1:
            partes.append(f'<h2 id="grupo-{attr(grupo[0])}" class="secao">{esc(grupo[1])}</h2>')
        elif len(grupos) == 1:
            partes.append('<h2 id="funcoes" class="secao">Funções</h2>')
        partes += [verbete(it, ctx) for it in lista]
    if constantes:
        partes.append('<h2 id="constantes" class="secao">Constantes</h2>')
        partes.append(tabela_constantes(constantes, ctx))
    return "\n".join(partes)


def pagina_indice_referencia(api: dict[str, list[Item]], alvos: dict[str, str]) -> str:
    ctx = Contexto(alvos, "../")
    partes = ['<h1>Referência</h1>',
              f'<p class="lede">Todas as funções públicas do qbr, módulo a módulo, com a assinatura e a descrição '
              f'que estão no código. Estas páginas saem das docstrings da versão {esc(VERSAO)}, então o que está '
              f'aqui é o que o <code>pip install qbr</code> instala.</p>']
    for m, itens in api.items():
        mod = importlib.import_module(f"qbr.{m}")
        ctx.modulo = m
        partes.append(f'<h2 id="{attr(m)}" class="secao"><a href="{m}/"><code>qbr.{esc(m)}</code></a></h2>')
        partes.append(f"<p>{resumo(inspect.getdoc(mod), ctx)}</p>")
        linhas = "".join(
            f'<tr><td><a href="{m}/#{attr(it.nome)}"><code>{esc(it.nome)}</code></a></td>'
            f'<td>{resumo(inspect.getdoc(it.obj), ctx)}</td></tr>'
            for it in itens if it.tipo != "constante")
        partes.append(f'<div class="tabela"><table class="lista-funcoes"><tbody>{linhas}</tbody></table></div>')
    return "\n".join(partes)


# ---------------------------------------------------------------------------------------------
# Mudanças, a partir do CHANGELOG.md

def markdown_simples(texto: str) -> str:
    def inl(t):
        t = esc(t)
        t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
        t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
        return re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r'<a href="\2">\1</a>', t)

    saida, lista, par = [], [], []

    def fecha():
        if par:
            saida.append(f"<p>{inl(' '.join(par))}</p>")
            par.clear()
        if lista:
            saida.append("<ul>" + "".join(f"<li>{inl(x)}</li>" for x in lista) + "</ul>")
            lista.clear()

    for ln in texto.splitlines():
        if ln.startswith("# "):
            fecha()
        elif ln.startswith("## "):
            fecha()
            titulo = ln[3:].strip()
            ident = "v" + re.sub(r"[^0-9]", "", titulo.split(",")[0])
            saida.append(f'<h2 id="{ident}" class="secao">{inl(titulo)}</h2>')
        elif ln.startswith("- "):
            if par:
                fecha()
            lista.append(ln[2:].strip())
        elif ln.startswith("  ") and lista:
            lista[-1] += " " + ln.strip()
        elif not ln.strip():
            fecha()
        else:
            par.append(ln.strip())
    fecha()
    return "\n".join(saida)


# ---------------------------------------------------------------------------------------------
# Moldura das páginas de documentação

class Pagina:
    def __init__(self, slug: str, titulo: str, conteudo: str, descricao: str, secao: str,
                 trilha: str, editar: str | None = None, modulo: str | None = None):
        self.slug, self.titulo, self.conteudo, self.descricao = slug, titulo, conteudo, descricao
        self.secao, self.trilha, self.editar, self.modulo = secao, trilha, editar, modulo

    @property
    def raiz(self) -> str:
        return "../" * self.slug.count("/")


def menu_lateral(pag: Pagina, paginas: list[Pagina], api: dict[str, list[Item]]) -> str:
    r = pag.raiz

    def link(slug, rotulo, codigo=False):
        atual = ' aria-current="page"' if slug == pag.slug else ""
        texto = f"<code>{esc(rotulo)}</code>" if codigo else esc(rotulo)
        return f'<li><a href="{r}{slug}"{atual}>{texto}</a></li>'

    partes = ["<h2>Começar</h2><ul>", link("guia/", "Começar"), "</ul>",
              "<h2>Referência</h2><ul>", link("referencia/", "Visão geral")]
    for m, itens in api.items():
        slug = f"referencia/{m}/"
        partes.append(link(slug, f"qbr.{m}", codigo=True)[:-5])
        if pag.modulo == m:
            subs = "".join(f'<li><a href="#{attr(it.nome)}">{esc(it.nome)}</a></li>'
                           for it in itens if it.tipo != "constante")
            if any(it.tipo == "constante" for it in itens):
                subs += '<li><a href="#constantes">Constantes</a></li>'
            partes.append(f'<ul class="sub">{subs}</ul>')
        partes.append("</li>")
    partes.append("</ul><h2>Notas</h2><ul>")
    for slug, rotulo, _, _ in NOTAS:
        partes.append(link(slug, rotulo))
    partes.append(link("mudancas/", "Mudanças"))
    partes.append("</ul>")
    return "".join(partes)


def nesta_pagina(conteudo: str) -> str:
    itens = []
    for nivel, ident, texto in re.findall(r'<h([23]) id="([^"]+)"[^>]*>(.*?)</h\1>', conteudo, re.S):
        rotulo = texto_puro(re.sub(r'<span class="tipo">.*?</span>|<a class="fonte".*?</a>', "", texto)).strip()
        classe = ' class="n3"' if nivel == "3" else ""
        itens.append(f'<li{classe}><a href="#{attr(ident)}">{esc(rotulo)}</a></li>')
    return "".join(itens)


def preparar_fragmento(texto: str, raiz: str) -> str:
    texto = texto.replace("{{raiz}}", raiz).replace("{{versao}}", VERSAO)

    def py(m):
        return f"<pre><code>{realcar(html.unescape(m.group(1)))}</code></pre>"

    texto = re.sub(r'<pre class="py">(.*?)</pre>', py, texto, flags=re.S)
    return re.sub(r'<pre class="sh">(.*?)</pre>', lambda m: f"<pre><code>{m.group(1).strip()}</code></pre>",
                  texto, flags=re.S)


def preencher(modelo: str, valores: dict[str, str]) -> str:
    def troca(m):
        chave = m.group(1)
        if chave not in valores:
            raise KeyError(f"o modelo pede {{{{{chave}}}}}, que não foi passado")
        return valores[chave]
    return re.sub(r"\{\{(\w+)\}\}", troca, modelo)


def gravar_pagina(saida: Path, pag: Pagina, paginas: list[Pagina], api, modelo: str) -> None:
    i = paginas.index(pag)
    ant = paginas[i - 1] if i > 0 else None
    prox = paginas[i + 1] if i + 1 < len(paginas) else None
    r = pag.raiz
    rodape = ""
    if ant:
        rodape += f'<a class="vizinha" href="{r}{ant.slug}"><small>Anterior</small>{esc(ant.titulo)}</a>'
    else:
        rodape += "<span></span>"
    if prox:
        rodape += f'<a class="vizinha proxima" href="{r}{prox.slug}"><small>Próxima</small>{esc(prox.titulo)}</a>'
    nav = {"guia": "", "referencia": "", "conferencia": "", "mudancas": ""}
    if pag.secao in nav:
        nav[pag.secao] = ' aria-current="page"'
    if pag.editar:
        editar = f'<a class="editar" href="{pag.editar}">{"Ver o código no GitHub" if pag.modulo else "Editar esta página no GitHub"}</a>'
    else:
        editar = ""
    texto = preencher(modelo, {
        "titulo": esc(pag.titulo), "descricao": attr(pag.descricao), "raiz": r, "versao": esc(VERSAO),
        "url": URL + pag.slug, "url_site": URL, "trilha": pag.trilha, "conteudo": pag.conteudo,
        "lateral": menu_lateral(pag, paginas, api), "nesta": nesta_pagina(pag.conteudo), "editar": editar,
        "rodape": rodape, "nav_guia": nav["guia"], "nav_referencia": nav["referencia"],
        "nav_conferencia": nav["conferencia"], "nav_mudancas": nav["mudancas"],
        "ano": str(dt.date.today().year),
    })
    destino = saida / pag.slug / "index.html"
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(texto, encoding="utf-8", newline="\n")


# ---------------------------------------------------------------------------------------------
# Busca e conferência de links

def indice_busca(api: dict[str, list[Item]], alvos: dict[str, str]) -> list[dict]:
    itens = []
    for m, lista in api.items():
        ctx = Contexto(alvos, "", m)
        itens.append({"n": f"qbr.{m}", "u": f"referencia/{m}/", "t": "módulo",
                      "d": texto_puro(resumo(inspect.getdoc(importlib.import_module(f"qbr.{m}")), ctx))})
        for it in lista:
            if it.tipo == "constante":
                d = texto_puro(inline(doc_da_constante(it), ctx))
            else:
                d = texto_puro(resumo(inspect.getdoc(it.obj), ctx))
            itens.append({"n": f"qbr.{it.chave}", "u": it.url, "t": it.tipo, "d": d})
            if it.tipo == "classe":
                for nome, valor in membros(it.obj):
                    doc = inspect.getdoc(valor.fget if isinstance(valor, property) else valor)
                    itens.append({"n": f"qbr.{it.chave}.{nome}", "u": f"referencia/{m}/#{it.nome}.{nome}",
                                  "t": "propriedade" if isinstance(valor, property) else "método",
                                  "d": texto_puro(resumo(doc, ctx))})
    for slug, titulo, _, desc in [("guia/", "Começar", None, "Instalação, um exemplo com dado real e as convenções do pacote.")] + NOTAS + [("mudancas/", "Mudanças", None, "O que entrou em cada versão.")]:
        itens.append({"n": titulo, "u": slug, "t": "página", "d": desc})
    return itens


def conferir_links(saida: Path) -> list[str]:
    erros, ids = [], {}
    paginas = sorted(saida.rglob("*.html"))
    for p in paginas:
        ids[p] = set(re.findall(r'\sid="([^"]+)"', p.read_text(encoding="utf-8")))
    for p in paginas:
        if p.name == "404.html":
            continue
        texto = p.read_text(encoding="utf-8")
        for ref in re.findall(r'\s(?:href|src)="([^"]+)"', texto):
            ref = html.unescape(ref)
            if re.match(r"^(https?:|mailto:|data:)", ref):
                continue
            caminho, _, ancora = ref.partition("#")
            caminho = caminho.partition("?")[0]
            if caminho:
                alvo = (p.parent / caminho).resolve()
                if caminho.endswith("/") or alvo.is_dir():
                    alvo = alvo / "index.html"
            else:
                alvo = p
            if not alvo.exists():
                erros.append(f"{p.relative_to(saida)}: {ref} não existe")
            elif ancora and alvo.suffix == ".html" and ancora not in ids.get(alvo, set()):
                erros.append(f"{p.relative_to(saida)}: âncora {ref} não existe")
    return erros


def carimbar(saida: Path) -> None:
    """Põe ``?v=`` com o hash do conteúdo nos links de CSS e JS.

    O GitHub Pages manda o navegador guardar os arquivos por 10 minutos, e sem o carimbo uma
    página nova pode abrir com o CSS da versão anterior.
    """
    carimbos = {a.name: hashlib.sha1(a.read_bytes()).hexdigest()[:10]
                for a in (saida / "estatico").iterdir() if a.suffix in (".css", ".js")}
    padrao = re.compile(r'(estatico/([\w.-]+\.(?:css|js)))"')

    def troca(m):
        nome = m.group(2)
        return f'{m.group(1)}?v={carimbos[nome]}"' if nome in carimbos else m.group(0)

    for p in saida.rglob("*.html"):
        texto = p.read_text(encoding="utf-8")
        p.write_text(padrao.sub(troca, texto), encoding="utf-8", newline="\n")


# ---------------------------------------------------------------------------------------------

def construir(saida: Path) -> None:
    if saida.exists():
        shutil.rmtree(saida)
    (saida / "estatico").mkdir(parents=True)

    modulos = modulos_publicos()
    api = inventario(modulos)
    alvos = montar_alvos(api)
    modelo = (AQUI / "modelos" / "docs.html").read_text(encoding="utf-8")
    paginas_src = AQUI / "paginas"

    paginas = [Pagina("guia/", "Começar",
                      preparar_fragmento((paginas_src / "guia.html").read_text(encoding="utf-8"), "../"),
                      "Como instalar o qbr, um exemplo com dado real e as convenções que valem para o pacote todo.",
                      "guia", "Começar", f"{GITHUB}/blob/main/site/paginas/guia.html")]
    paginas.append(Pagina("referencia/", "Referência", pagina_indice_referencia(api, alvos),
                          "Todas as funções públicas do qbr, módulo a módulo.", "referencia", "Referência"))
    for m, itens in api.items():
        mod = importlib.import_module(f"qbr.{m}")
        pasta = Path(mod.__file__).relative_to(PACOTE.parent).as_posix()
        pasta = pasta.removesuffix("/__init__.py")
        tipo = "tree" if mod.__file__.endswith("__init__.py") else "blob"
        paginas.append(Pagina(
            f"referencia/{m}/", f"qbr.{m}", pagina_modulo(m, itens, alvos),
            texto_puro(resumo(inspect.getdoc(mod), Contexto(alvos, "", m))), "referencia",
            f'<a href="../">Referência</a> / qbr.{esc(m)}', f"{GITHUB}/{tipo}/{CODIGO}/src/{pasta}", modulo=m))
    for slug, titulo, arquivo, desc in NOTAS:
        raiz = "../" * slug.count("/")
        secao = "conferencia" if slug == "conferencia/" else "notas"
        trilha = esc(titulo) if secao == "conferencia" else f"Notas / {esc(titulo)}"
        paginas.append(Pagina(slug, titulo,
                              preparar_fragmento((paginas_src / arquivo).read_text(encoding="utf-8"), raiz),
                              desc, secao, trilha, f"{GITHUB}/blob/main/site/paginas/{arquivo}"))
    mudancas = markdown_simples((FONTE / "CHANGELOG.md").read_text(encoding="utf-8"))
    paginas.append(Pagina("mudancas/", "Mudanças",
                          '<h1>Mudanças</h1><p class="lede">O que entrou em cada versão publicada no PyPI.</p>' + mudancas,
                          "O que entrou em cada versão do qbr.", "mudancas", "Mudanças",
                          f"{GITHUB}/blob/{CODIGO}/CHANGELOG.md"))

    for pag in paginas:
        gravar_pagina(saida, pag, paginas, api, modelo)

    # página inicial
    inicio = (paginas_src / "inicio.html").read_text(encoding="utf-8")
    inicio = preencher(inicio, {"raiz": "", "versao": esc(VERSAO), "url": URL, "ano": str(dt.date.today().year)})
    (saida / "index.html").write_text(inicio, encoding="utf-8", newline="\n")

    # página de erro, com endereços absolutos porque o GitHub a serve em qualquer caminho
    erro = (paginas_src / "404.html").read_text(encoding="utf-8")
    base = urlparse(URL).path or "/"
    (saida / "404.html").write_text(preencher(erro, {"base": base, "versao": esc(VERSAO)}),
                                    encoding="utf-8", newline="\n")

    # arquivos estáticos e imagens do repositório
    for arq in (AQUI / "estatico").iterdir():
        if arq.is_dir():
            shutil.copytree(arq, saida / "estatico" / arq.name)
        else:
            shutil.copy2(arq, saida / "estatico" / arq.name)
    for arq in ("banner.jpg", "logo.jpg", "social-preview.jpg"):
        shutil.copy2(REPO / "assets" / arq, saida / "estatico" / arq)
    indice = json.dumps(indice_busca(api, alvos), ensure_ascii=False, separators=(",", ":"))
    (saida / "estatico" / "indice.js").write_text(f"window.QBR_INDICE={indice};\n", encoding="utf-8", newline="\n")

    carimbar(saida)
    erros = conferir_links(saida)
    if erros:
        raise SystemExit("links quebrados:\n" + "\n".join(erros))
    erros = conferir_testes()
    if erros:
        raise SystemExit("testes citados em conferido.py:\n" + "\n".join(erros))
    total = len(list(saida.rglob("*.html")))
    print(f"qbr {VERSAO}: {total} páginas em {saida}, {sum(len(v) for v in api.values())} objetos na referência")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--saida", default=str(REPO / "_site"), help="pasta de saída (padrão: _site na raiz do repositório)")
    ap.add_argument("--codigo", default="main", help="tag ou ramo do GitHub para os links do código e dos testes")
    ap.add_argument("--fonte", default=str(FONTE), help="raiz do código documentado (CHANGELOG.md e tests/)")
    args = ap.parse_args()
    CODIGO = args.codigo
    FONTE = Path(args.fonte)
    construir(Path(args.saida).resolve())
