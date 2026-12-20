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
  <a href="https://gabrielp18.github.io/qbr/"><b>Documentação</b></a>
  ·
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

A versão 0.1 trouxe as séries do Banco Central (SGS, Focus e PTAX), o calendário de dias úteis na base 252 e as contas do CDI. A versão 0.2 acrescenta os títulos públicos federais, com preço, taxa, fluxos e VNA que batem com o Tesouro Direto e com o Selic, a curva de juro real ajustada aos negócios com NTN-B e os modelos de Vasicek e CIR para o CDI.

## Como instalar

```bash
pip install qbr
```

O pacote pede Python 3.10 ou mais novo e instala só numpy, pandas, requests e scipy, e o import é `qbr`. A versão em desenvolvimento, com o que ainda não saiu no PyPI, se instala direto do GitHub com `pip install "git+https://github.com/gabrielp18/qbr"`.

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
| [`qbr.dados`](https://github.com/gabrielp18/qbr#dados-públicos) | Baixa dados do Banco Central, do Tesouro e do IBGE e guarda num cache em disco | `sgs`, `focus`, `ptax`, `negociacoes_selic`, `tesouro_direto`, `ipca_indice` |
| [`qbr.calendario`](https://github.com/gabrielp18/qbr#calendário-de-dias-úteis) | Conta dias úteis de 2000 a 2099, os mesmos em que o CDI é apurado | `dias_uteis`, `prazo_em_anos`, `somar_dias_uteis` |
| [`qbr.juros`](https://github.com/gabrielp18/qbr#contas-do-cdi) | Acumula o CDI, troca % do CDI por CDI + spread, ajusta a curva de juro real e estima Vasicek e CIR | `cdi_acumulado`, `spread_equivalente`, `curva_ntnb`, `vasicek`, `cir` |
| [`qbr.titulos`](https://github.com/gabrielp18/qbr#títulos-públicos) | Calcula preço, taxa, fluxos, VNA e duration de LTN, NTN-F, NTN-B, LFT, Renda+ e Educa+ | `pu`, `taxa`, `fluxos`, `vna_ntnb`, `vna_lft` |

## Dados públicos

O `qbr.dados` baixa da fonte, na máquina de quem usa, e guarda a resposta num cache em disco por 12 horas.

```python
from qbr import dados

dados.sgs("selic_meta", inicio="2024-01-01")              # meta da Selic, em % ao ano
dados.focus("IPCA", frequencia="anual", referencia=2027)  # expectativa de IPCA para 2027
dados.ptax("USD", inicio="2025-01-01")                    # PTAX de compra e de venda
dados.negociacoes_selic("2026-12-01", titulo="NTN-B")     # negócios do dia no Selic, com PU e taxa
dados.tesouro_direto("2026-12-14", "2026-12-14")          # taxas e PUs do Tesouro Direto no dia
dados.ipca_indice()                                       # número-índice do IPCA desde 1979
```

- `sgs(serie, inicio=None, fim=None)` devolve uma série do SGS com os valores como o Banco Central publica, com o CDI em % ao dia e o IPCA em % no mês. A série pode ser o código ou um apelido, como `"cdi"`, `"selic_meta"`, `"ipca"` ou `"ptax_venda"`, e a lista de apelidos está em `qbr.dados.SERIES`.
- `focus(indicador, frequencia="anual", referencia=None, desde=None)` traz as expectativas do Focus, uma linha por data de coleta, nas frequências anual, mensal, trimestral, de 12 e de 24 meses e por reunião do Copom.
- `ptax(moeda="USD", inicio=None, fim=None)` traz a PTAX de compra e de venda, e `moedas_ptax()` lista as moedas.
- `negociacoes_selic(inicio, fim=None, titulo=None, extragrupo=True)` traz os negócios definitivos com títulos públicos registrados no Selic, uma linha por título, vencimento e data de liquidação, com quantidade, PU mínimo, médio e máximo, taxa e VNA. São os arquivos mensais que o Banco Central publica desde 2003, e o mês fechado fica no cache para sempre.
- `tesouro_direto(inicio=None, fim=None, titulo=None)` traz as taxas e os PUs de compra e de venda do Tesouro Direto desde 31/12/2004, do arquivo que o Tesouro publica no Tesouro Transparente.
- `ipca_indice()` traz o número-índice do IPCA da tabela 1737 do IBGE, com o qual o VNA da NTN-B é calculado.

O cache fica em `~/.cache/qbr`, ou na pasta da variável `QBR_CACHE`. Toda função aceita `cache=False`, e `qbr.dados.limpar_cache()` apaga o que estiver guardado. Nenhuma função raspa site da B3 ou da ANBIMA, porque os termos de uso das duas proíbem coleta automatizada.

<details>
<summary>Cuidados com as fontes que já estão dentro das funções</summary>

<br>

- O SGS recusa pedido de série diária com mais de 10 anos e responde 404 quando a janela não tem dado. O `sgs` pede por década e devolve série vazia nesse caso.
- A meta da Selic vem preenchida até a próxima reunião do Copom quando se pede o fim da série, e nada passa da data de hoje.
- O recurso mensal do Focus se chama `ExpectativaMercadoMensais`, no singular, ao contrário dos outros.
- A PTAX de antes de 01/07/1994 está na moeda da época, por isso o histórico padrão começa no Plano Real. A PTAX de fechamento é a média de quatro consultas entre 10h e 13h, então tem uma autocorrelação que a cotação de mercado não tem.
- No arquivo do Selic, a data é a da liquidação, em geral o dia útil seguinte ao pregão. A NTN-B aparece com três códigos, 760199 para o título inteiro, 760198 para o principal e 760197 para os cupons separados, e só o primeiro serve para a curva. A coluna `vna` é o VNA do último dia 15 na NTN-B e o do próprio dia na LFT.
- No Tesouro Direto, a compra liquida no dia útil seguinte e a venda no mesmo dia, desde 13/09/2021 (antes, também no dia seguinte). O Tesouro Direto não liquida em 31/12, e a compra do dia 30 cai em janeiro, já depois do cupom da NTN-F. Com essas datas, o PU publicado de LTN e NTN-F sai ao centavo da taxa publicada.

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
- `vigente_em=` conta com o calendário que o mercado usava na data. A Lei 14.759, que criou o feriado de 20 de novembro, saiu em 22/12/2023, e até esse dia os prazos contavam o 20/11 de 2024 em diante como dia útil. Em 01/06/2023, a LTN de janeiro de 2029 tinha 1.403 dias úteis no preço do Tesouro Direto, e não os 1.399 do calendário de hoje.

As datas podem entrar como `"2026-12-14"`, `"14/12/2026"`, `date`, `Timestamp` ou lista, e uma lista devolve um array.

## Contas do CDI

No `qbr.juros`, toda taxa entra e sai em fração, de modo que 13,65% ao ano é `0.1365` e 110% do CDI é `1.10`.

- `cdi_diario(inicio, fim)` e `cdi_ao_ano(inicio, fim)` trazem as séries 12 e 4389 do SGS em fração.
- `cdi_acumulado(inicio, fim, percentual=1.0, spread=0.0)` dá a rentabilidade do período, e `indice_cdi(...)` dá o valor dia a dia. As duas usam o CDI dos dias úteis de `inicio` (inclusive) a `fim` (exclusive), a convenção do fator DI, e param com erro se faltar o CDI de algum dia, em vez de pular o dia em silêncio.
- `percentual_do_cdi(rentabilidade, inicio, fim)` diz quanto uma rentabilidade foi do CDI no mesmo período.
- `spread_equivalente`, `percentual_equivalente`, `spread_aproximado` e `sensibilidade_do_spread` convertem uma cotação na outra, com a fórmula exata, a regra de bolso e quanto spread se perde por ponto de corte no CDI.
- `taxa_diaria`, `taxa_anual`, `anualizar` e `fator` fazem as passagens entre dia, ano e período na base 252.

## Títulos públicos

O `qbr.titulos` calcula o preço dos títulos do Tesouro com os arredondamentos e truncamentos da metodologia oficial. Para a mesma taxa e a mesma data de liquidação, o PU de LTN e NTN-F sai ao centavo do que o Tesouro Direto publica, e o dos títulos de inflação fica a no máximo um centavo, com o VNA do dia.

```python
from qbr import titulos

titulos.pu("LTN", 0.1444, "2026-12-14", "2032-01-01")      # 508.099181, e o Tesouro Direto publicou R$ 508,09
titulos.taxa("LTN", 508.09, "2026-12-14", "2032-01-01")    # 0.144404
titulos.vna_ntnb("2026-12-15")                             # 4790.185926, o VNA do Selic no dia
titulos.pu("NTN-B", 0.0729, "2026-12-15", "2035-05-15")    # 4454.652562
titulos.fluxos("Renda+", "2026-12-14", "2084-12-15")       # 240 parcelas mensais, de 2065 a 2084
```

- `pu(titulo, taxa, data, vencimento, vna=None)` dá o preço unitário na data de liquidação, e `cotacao(...)` dá o mesmo preço em % do valor de face ou do VNA. Os títulos são LTN, NTN-F, NTN-B, NTN-B Principal, LFT, Renda+ e Educa+, pelo código ou pelo nome do Tesouro Direto, como `"Tesouro IPCA+ com Juros Semestrais"`.
- `taxa(titulo, pu, data, vencimento, vna=None)` faz a conta inversa.
- `fluxos(titulo, data, vencimento)` lista os pagamentos que faltam, com dias úteis, prazo em anos e valor em fração da base. Os cupons da NTN-F são de 10% ao ano em 1/1 e 1/7, os da NTN-B de 6% ao ano em 15/5 e 15/11 (ou 15/2 e 15/8), e o Renda+ e o Educa+ pagam 240 e 60 parcelas mensais que terminam no vencimento.
- `duration`, `duration_modificada` e `dv01` dão a sensibilidade do preço à taxa, em anos de 252 dias úteis e em reais por ponto-base.
- `vna_ntnb(data, projecao=None)` dá o VNA da NTN-B, do Renda+ e do Educa+, e `vna_lft(data)` dá o VNA da LFT, os dois com os dados do Banco Central e do IBGE.

<details>
<summary>Como o VNA é calculado</summary>

<br>

- No dia 15, o VNA da NTN-B é R$ 1.000 vezes a razão entre o número-índice do IPCA do mês anterior e o de junho de 2000, truncado na sexta casa. Encadear a variação mensal publicada, que tem duas casas, dá alguns centavos a mais que o VNA oficial, e por isso a função usa o número-índice do IBGE.
- Entre dois dias 15, o VNA anda pelo IPCA do mês em dias corridos. Quando o IPCA já saiu, a função usa o número divulgado. Antes da divulgação o mercado usa a projeção da ANBIMA, que o pacote não coleta, e a função usa a mediana mensal do Focus, que no período que testei errou o VNA em R$ 0,47 a R$ 1,22, em média. Quem tiver a projeção passa `projecao=` em % no mês. O IPCA é tratado como divulgado a partir do dia 10 do mês seguinte (`DIA_DO_IPCA`), e no mês em que sai antes disso, como setembro de 2026, divulgado em 09/10, o dia da divulgação fica com o Focus.
- O VNA da LFT parte de R$ 1.000 em 01/07/2000 e acumula a Selic de cada dia útil, com o fator truncado na 16ª casa e o VNA na sexta. Bate com o VNA publicado no Selic em 1.430 de 1.432 dias de abril de 2021 a dezembro de 2026, e nos outros dois a diferença é menor que R$ 0,00001.

</details>

## Curva de juro real e modelos de taxa curta

O `qbr.juros` também ajusta uma curva de Svensson aos negócios com NTN-B registrados no Selic e estima os modelos de Vasicek e CIR por máxima verossimilhança exata.

```python
from qbr import juros

c = juros.curva_ntnb("2026-12-03")    # 13 NTN-B, com erro de 3,1 pontos-base na taxa
c.taxa(12.0)                          # 0.0729, o juro real de 12 anos

r = juros.juro_continuo(juros.cdi_diario("2003-01-01", "2026-12-14"))
v = juros.vasicek(r.groupby(r.index.to_period("M")).last())
v.meia_vida                           # 2.95, em anos
v.pu(r.iloc[-1], 1265 / 252)          # 568.80 pela LTN de 2032, que o Tesouro Direto vendia a 508,09
```

- `curvas_ntnb(inicio, fim)` ajusta uma curva por pregão, com os negócios do título inteiro no Selic, peso pelo número de operações (até 20) e títulos com mais de um ano. Os dias úteis contam com o calendário em vigor em cada data, e o VNA segue a mesma regra do `vna_ntnb`. `curva_ntnb(data)` devolve a curva de um dia, e `taxas_zero(curvas, prazos)` monta a tabela de taxas por prazo.
- `ajustar_svensson(prazos, fluxos, precos)` ajusta a curva a qualquer conjunto de títulos, numa grade de pares de decaimento, e cai para Nelson-Siegel com menos de sete títulos. O objeto `Svensson` dá a taxa zero, o fator de desconto, a taxa a termo e o preço de um fluxo.
- `vasicek(r, dt=1/12)` e `cir(r, dt=1/12)` estimam os dois modelos numa série de juro contínuo e devolvem um `ModeloDeJuro`, com meia-vida, média e desvio esperados, PU de título sem cupom e a média de longo prazo implícita num conjunto de preços (`theta_implicito`). `juro_continuo(taxa_diaria)` passa o CDI diário para juro contínuo ao ano.

## Como conferi

Cada função tem teste, e os testes com dado real conferem o resultado contra um número que já publiquei ou contra outra série oficial. Os que baixam dado da fonte só rodam com `--rede`.

```bash
pip install -e ".[teste]"
pytest
pytest --rede
```

Sem rede, os testes usam uma amostra do Tesouro Direto e do Selic que fica na pasta `tests/dados`, como as fontes publicaram, e conferem estes números.

- O PU de compra e de venda de todas as LTN e NTN-F do Tesouro Direto em 01/06/2023, 26/12/2023 e 14/12/2026, calculado pela taxa publicada, igual ao centavo ao PU publicado. A primeira data só fecha com o calendário de antes da lei do 20 de novembro.
- O PU das NTN-B, do Renda+ e do Educa+ nas mesmas datas, a no máximo um centavo do publicado com o VNA que as NTN-B Principal do dia embutem. Em 14/12/2026, o VNA que o pacote calcula fica dentro desse intervalo nas duas pontas.
- O VNA da NTN-B nos dias 15 de agosto a dezembro de 2026, igual ao do Selic.
- Uma curva de Svensson inventada, recuperada a partir dos preços que ela gera.

Com `--rede`, os testes conferem também estes números.

- A grade de spread equivalente do artigo de % do CDI, com 24 valores e a regra de bolso, e o ciclo de 2023 a 2026, com fator de 1,5617 contra 1,5645 e R$ 2.846 de diferença.
- Os números do artigo [O CDI fecha metade da distância até a média em três anos, e a LTN é precificada por outra média](https://gabrielppires.com/artigos/cdi-volta-a-media-e-o-preco-da-ltn/), com o Vasicek de meia-vida de 2,95 anos e média de 9,56%, o CIR de meia-vida de 4,94 anos, o PU de R$ 568,80 para a LTN de 2032 e a média implícita de 15,66% nos preços do Tesouro Direto.
- A taxa parâmetro da PREVIC de 2026, refeita com a média de cinco anos das curvas diárias de NTN-B no Selic. Sai 6,10% no ponto de 12 anos, o número publicado, com erro quadrático médio abaixo de 1,5 ponto-base de 5 a 30 anos. Com o calendário de hoje para todas as datas, saem os 6,11% e a projeção de 6,61% para 2027 do artigo [A taxa parâmetro da PREVIC sobe para 6,61% em 2027](https://gabrielppires.com/artigos/regua-da-previc-sobe-em-2027/).
- O VNA da LFT e o da NTN-B contra o VNA dos negócios no Selic, e o número-índice do IPCA do IBGE contra a variação mensal do SGS.
- A série do CDI, igual dia a dia à que o notebook 05 do repositório quantitativo-brasil baixou.
- O CDI diário contra o CDI anualizado da série 4389, com diferença máxima de 0,0002 ponto.
- A PTAX de fechamento contra a série 1 do SGS em todos os dias de 2025.

## Licença

O código está sob a [licença MIT](https://github.com/gabrielp18/qbr/blob/main/LICENSE). O pacote não traz dado nenhum, e cada série é baixada da fonte na máquina de quem usa.
