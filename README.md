<p align="center">
  <img alt="qbr, modelagem quantitativa e pesquisa algorítmica, com gráficos de mercado e equações numa mesa de operações" src="https://raw.githubusercontent.com/gabrielp18/qbr/main/assets/banner.jpg" width="100%">
</p>

<p align="center">
  <a href="https://pypi.org/project/qbr/"><img alt="versão no PyPI" src="https://img.shields.io/pypi/v/qbr?label=PyPI&color=1E56B8"></a>
  <img alt="Python 3.10 ou mais novo" src="https://img.shields.io/badge/python-3.10%2B-1E56B8?logo=python&logoColor=white">
  <img alt="testes conferidos contra números publicados" src="https://img.shields.io/badge/testes-n%C3%BAmeros%20publicados-1B2A4A">
  <img alt="licença MIT" src="https://img.shields.io/badge/licen%C3%A7a-MIT-1B2A4A">
</p>

<p align="center">
  <a href="https://gabrielppires.com/"><b>Site</b></a>
  ·
  <a href="https://github.com/gabrielp18/qbr#como-instalar"><b>Instalação</b></a>
  ·
  <a href="https://github.com/gabrielp18/qbr#um-exemplo-com-dado-real"><b>Exemplo</b></a>
  ·
  <a href="https://github.com/gabrielp18/qbr#o-que-tem-em-cada-módulo"><b>Módulos</b></a>
  ·
  <a href="https://github.com/gabrielp18/qbr#como-conferi"><b>Testes</b></a>
  ·
  <a href="https://github.com/gabrielp18/qbr/blob/main/CHANGELOG.md"><b>Mudanças</b></a>
</p>

---

<img align="right" width="150" alt="logo do qbr" src="https://raw.githubusercontent.com/gabrielp18/qbr/main/assets/logo.jpg">

O qbr é o pacote Python com as contas que eu repetia em quase todo estudo que publico sobre juros e crédito no Brasil. Antes dele, a função que baixa uma série do Banco Central estava copiada em 24 pastas minhas, cada cópia com um cuidado diferente, e o mesmo acontecia com o calendário de dias úteis e com o CDI acumulado. Juntei tudo aqui, com testes que conferem cada função contra números que já publiquei, de modo que um resultado do site e o pacote nunca discordam sem que um teste quebre.

A versão 0.1 cobre as séries do Banco Central (SGS, Focus e PTAX), o calendário de dias úteis na base 252 e as contas do CDI.

## Como instalar

```bash
pip install qbr
```

O pacote pede Python 3.10 ou mais novo e instala só numpy, pandas e requests, e o import é `qbr`. A versão em desenvolvimento, com o que ainda não saiu no PyPI, se instala direto do GitHub com `pip install "git+https://github.com/gabrielp18/qbr"`.

## Um exemplo com dado real

Em 02/08/2023, com o CDI em 13,65%, uma debênture a 110% do CDI rendia o mesmo que outra a CDI + 1,29%. Para saber quanto R$ 1 milhão em cada uma tinha rendido até 30/11/2026, bastam quatro linhas.

```python
from qbr import juros

s = juros.spread_equivalente(1.10, 0.1365)    # 0.01287, ou CDI + 1,29%
a = juros.cdi_acumulado("2023-08-02", "2026-11-30", percentual=1.10)
b = juros.cdi_acumulado("2023-08-02", "2026-11-30", spread=s)
print(round(1 + a, 4), round(1 + b, 4), round(1e6 * (b - a)))
# 1.5617 1.5645 2846
```

A função baixa o CDI diário do Banco Central, confere se não falta nenhum dia útil no período e acumula. Os três números são os do artigo [O % do CDI carrega uma aposta no nível do juro](https://gabrielppires.com/artigos/percentual-do-cdi-contra-cdi-mais/), e o mesmo exemplo está nos testes do pacote.

## O que tem em cada módulo

| Módulo | Para que serve | Funções principais |
| --- | --- | --- |
| [`qbr.dados`](https://github.com/gabrielp18/qbr#dados-do-banco-central) | Baixa séries do Banco Central e guarda num cache em disco | `sgs`, `focus`, `ptax` |
| [`qbr.calendario`](https://github.com/gabrielp18/qbr#calendário-de-dias-úteis) | Conta dias úteis de 2000 a 2099, os mesmos em que o CDI é apurado | `dias_uteis`, `prazo_em_anos`, `somar_dias_uteis` |
| [`qbr.juros`](https://github.com/gabrielp18/qbr#contas-do-cdi) | Acumula o CDI e troca % do CDI por CDI + spread na base 252 | `cdi_acumulado`, `indice_cdi`, `spread_equivalente` |

## Dados do Banco Central

O `qbr.dados` baixa da fonte, na máquina de quem usa, e guarda a resposta num cache em disco por 12 horas.

```python
from qbr import dados

dados.sgs("selic_meta", inicio="2024-01-01")              # meta da Selic, em % ao ano
dados.focus("IPCA", frequencia="anual", referencia=2027)  # expectativa de IPCA para 2027
dados.ptax("USD", inicio="2025-01-01")                    # PTAX de compra e de venda
```

- `sgs(serie, inicio=None, fim=None)` devolve uma série do SGS com os valores como o Banco Central publica, com o CDI em % ao dia e o IPCA em % no mês. A série pode ser o código ou um apelido, como `"cdi"`, `"selic_meta"`, `"ipca"` ou `"ptax_venda"`, e a lista de apelidos está em `qbr.dados.SERIES`.
- `focus(indicador, frequencia="anual", referencia=None, desde=None)` traz as expectativas do Focus, uma linha por data de coleta, nas frequências anual, mensal, trimestral, de 12 e de 24 meses e por reunião do Copom.
- `ptax(moeda="USD", inicio=None, fim=None)` traz a PTAX de compra e de venda, e `moedas_ptax()` lista as moedas.

O cache fica em `~/.cache/qbr`, ou na pasta da variável `QBR_CACHE`. Toda função aceita `cache=False`, e `qbr.dados.limpar_cache()` apaga o que estiver guardado. Nenhuma função raspa site da B3 ou da ANBIMA, porque os termos de uso das duas proíbem coleta automatizada.

<details>
<summary>Cuidados com as APIs do Banco Central que já estão dentro das funções</summary>

<br>

- O SGS recusa pedido de série diária com mais de 10 anos e responde 404 quando a janela não tem dado. O `sgs` pede por década e devolve série vazia nesse caso.
- A meta da Selic vem preenchida até a próxima reunião do Copom quando se pede o fim da série, e nada passa da data de hoje.
- O recurso mensal do Focus se chama `ExpectativaMercadoMensais`, no singular, ao contrário dos outros.
- A PTAX de antes de 01/07/1994 está na moeda da época, por isso o histórico padrão começa no Plano Real. A PTAX de fechamento é a média de quatro consultas entre 10h e 13h, então tem uma autocorrelação que a cotação de mercado não tem.

</details>

## Calendário de dias úteis

O `qbr.calendario` conta os dias úteis do mercado financeiro, os mesmos em que o CDI é apurado. Os feriados saem de regra, com as datas fixas, as móveis a partir da Páscoa e o 20 de novembro desde 2024, e conferi o resultado de dois jeitos. De 2000 a 2026, os dias com CDI no SGS são exatamente os dias úteis do calendário, e de 2000 a 2099 os feriados batem com o calendário ANBIMA. Antes de 2000 o mercado fechou em dias que não seguem regra, como a quinta-feira santa, o 24 e o 31 de dezembro e dias de eleição, e por isso as funções recusam datas fora de 2000 a 2099.

```python
from qbr import calendario

calendario.dias_uteis("2026-12-14", "2032-01-01")    # 1265, até a LTN de janeiro de 2032
calendario.somar_dias_uteis("24/12/2026", 1)         # Timestamp('2026-12-28 00:00:00')
```

- `dias_uteis(inicio, fim)` conta os dias úteis de `inicio` (inclusive) a `fim` (exclusive), como se conta o prazo de um título.
- `prazo_em_anos(inicio, fim)` dá o mesmo prazo em anos de 252 dias úteis.
- `datas_uteis(inicio, fim)` lista os dias úteis do período, com as duas pontas.
- `eh_dia_util(data)`, `somar_dias_uteis(data, n)`, `dia_util_ou_seguinte(data)` e `dia_util_ou_anterior(data)` fazem o que o nome diz.
- `feriados(ano_inicial, ano_final)` e `pascoa(ano)` dão as datas da regra.

As datas podem entrar como `"2026-12-14"`, `"14/12/2026"`, `date`, `Timestamp` ou lista, e uma lista devolve um array.

## Contas do CDI

No `qbr.juros`, toda taxa entra e sai em fração, de modo que 13,65% ao ano é `0.1365` e 110% do CDI é `1.10`.

- `cdi_diario(inicio, fim)` e `cdi_ao_ano(inicio, fim)` trazem as séries 12 e 4389 do SGS em fração.
- `cdi_acumulado(inicio, fim, percentual=1.0, spread=0.0)` dá a rentabilidade do período, e `indice_cdi(...)` dá o valor dia a dia. As duas usam o CDI dos dias úteis de `inicio` (inclusive) a `fim` (exclusive), a convenção do fator DI, e param com erro se faltar o CDI de algum dia, em vez de pular o dia em silêncio.
- `percentual_do_cdi(rentabilidade, inicio, fim)` diz quanto uma rentabilidade foi do CDI no mesmo período.
- `spread_equivalente`, `percentual_equivalente`, `spread_aproximado` e `sensibilidade_do_spread` convertem uma cotação na outra, com a fórmula exata, a regra de bolso e quanto spread se perde por ponto de corte no CDI.
- `taxa_diaria`, `taxa_anual`, `anualizar` e `fator` fazem as passagens entre dia, ano e período na base 252.

## Como conferi

Cada função tem teste, e os testes com dado real conferem o resultado contra um número que já publiquei ou contra outra série oficial. Os que baixam do Banco Central só rodam com `--rede`.

```bash
pip install -e ".[teste]"
pytest
pytest --rede
```

Com `--rede`, os testes conferem estes números.

- A grade de spread equivalente do artigo de % do CDI, com 24 valores e a regra de bolso, e o ciclo de 2023 a 2026, com fator de 1,5617 contra 1,5645 e R$ 2.846 de diferença.
- Os dias úteis até cada LTN na tabela do artigo [O CDI fecha metade da distância até a média em três anos, e a LTN é precificada por outra média](https://gabrielppires.com/artigos/cdi-volta-a-media-e-o-preco-da-ltn/).
- A série do CDI, igual dia a dia à que o notebook 05 do repositório quantitativo-brasil baixou.
- O CDI diário contra o CDI anualizado da série 4389, com diferença máxima de 0,0002 ponto.
- A PTAX de fechamento contra a série 1 do SGS em todos os dias de 2025.

## Licença

O código está sob a [licença MIT](https://github.com/gabrielp18/qbr/blob/main/LICENSE). O pacote não traz dado nenhum, e cada série é baixada da fonte na máquina de quem usa.
