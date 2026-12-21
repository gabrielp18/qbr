# Como cada módulo do qbr é montado

Todo módulo do qbr, os de hoje e os que vierem, sai com quatro partes: as contas, as análises, o gráfico e o notebook. O arquivo `tests/test_padrao.py` confere as quatro sempre que os testes rodam, e um módulo novo que entra em `qbr.__all__` passa a ser conferido sem que ninguém mexa no teste.

## As quatro partes

1. **Contas.** As funções do domínio ficam no módulo (`qbr.juros`, `qbr.titulos`, ...) e cada uma tem teste contra um número publicado, seja um artigo do site, o Tesouro Direto, o Selic ou uma série oficial. Uma conta que só confere consigo mesma não entra.
2. **Análises.** O que se costuma fazer com as contas sai pronto, em funções que devolvem `DataFrame`, `Series` ou número e não importam o matplotlib. Exemplos: `juros.cdi_por_periodo`, `juros.residuos_ntnb`, `titulos.sensibilidade` e `ModeloDeJuro.distribuicao`.
3. **Gráfico.** Cada análise ganha um gráfico em `qbr.graficos`, num arquivo `_<dominio>.py`, exportado em `qbr/graficos/__init__.py` e listado na tabela do docstring do pacote. Quando a análise é um método, o objeto ganha também um atalho `.grafico()` que chama a função de `qbr.graficos`.
4. **Notebook.** Um notebook `notebooks/NN_assunto.ipynb` mostra cada função e cada método público com dado real, rodado de cima a baixo e salvo com as saídas.

## Regras dos gráficos

- A função recebe a análise (ou o objeto) e devolve o `Axes`. Os argumentos `titulo`, `subtitulo`, `fonte`, `ax` e `tema` existem em todas, e com `ax=` o gráfico desenha num eixo que já existe sem mexer no resto da figura.
- O desenho passa por `_desenho` e termina em `_acabamento`, de `_estilo.py`, que cuidam do tema, da legenda acima do gráfico, do título, do subtítulo e da nota de fonte.
- As cores das séries saem de `Tema.cor(i)`, na ordem fixa do tema, e nunca de um ciclo. Com mais de oito séries, o gráfico deve juntar o resto em "outros" ou separar em painéis.
- Um eixo y só. Duas grandezas de escala diferente ficam em dois gráficos.
- Os números saem em português por `formatar` e `numero` ("13,65%", "R$ 1.048,81", "−6,8 pb"), e as datas com os meses em português.
- O texto fica nas cores de texto do tema, nunca na cor da série. Os rótulos diretos são poucos, no ponto que importa, e a legenda aparece a partir de duas séries.
- O tema escuro tem as próprias cores, conferidas contra o fundo escuro, e todo teste de gráfico roda nos dois temas.

## Testes

- **Sem rede:** os testes usam as amostras de `tests/dados` e dados sintéticos com resposta conhecida. São os que o GitHub Actions roda em cada versão do Python.
- **Com rede:** `pytest --rede` baixa os dados das fontes e confere os números publicados, além de rodar todos os notebooks com `tests/test_notebooks.py`.
- **Gráficos:** todo nome de `qbr.graficos.__all__` aparece em `tests/test_graficos.py`, com pelo menos um texto do gráfico conferido (um rótulo, um título ou um número formatado).

## Notebooks

- Os notebooks usam só dado público e real. Dado sintético fica nos testes. A única exceção é o `13_spread_de_credito`, porque o spread de debênture, CRI e CRA não é aberto: ele usa o painel de `credito.spreads_sinteticos` e avisa no texto e na fonte de cada gráfico que o dado é sintético.
- Toda função pública aparece pelo menos uma vez no código dos notebooks, e todo método público aparece como `.metodo`. Uma função que não pode rodar num notebook entra em `FORA_DOS_NOTEBOOKS`, em `tests/test_padrao.py`, com o motivo (hoje só `dados.limpar_cache`, que apagaria o cache de quem roda).
- As saídas não podem mostrar caminho da máquina de quem rodou, como a pasta do usuário ou a do cache. O teste procura esses trechos.
- Para rodar todos e salvar as saídas:

```bash
pip install -e ".[notebooks]"
python notebooks/rodar.py
```

O script roda cada notebook do começo ao fim, na ordem, e grava o resultado no próprio arquivo. Com um nome, como `python notebooks/rodar.py 05_curva_ntnb.ipynb`, roda só aquele.

## Versões

O `CHANGELOG.md` só lista versões publicadas. A publicação no PyPI sai pelo GitHub Actions quando uma tag `v*` chega ao repositório, e o número da versão fica em `src/qbr/__init__.py`.
