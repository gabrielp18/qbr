<p align="center">
  <img alt="qbr, modelagem quantitativa e pesquisa algorítmica, com gráficos de mercado e equações numa mesa de operações" src="https://raw.githubusercontent.com/gabrielp18/qbr/main/assets/banner.jpg" width="100%">
</p>

<p align="center">
  <a href="https://pypi.org/project/qbr/"><img alt="versão no PyPI" src="https://img.shields.io/pypi/v/qbr?label=PyPI&color=1E56B8"></a>
  <img alt="Python 3.10 ou mais novo" src="https://img.shields.io/badge/python-3.10%2B-1E56B8?logo=python&logoColor=white">
  <a href="https://github.com/gabrielp18/qbr/actions/workflows/testes.yml"><img alt="testes no GitHub Actions" src="https://img.shields.io/github/actions/workflow/status/gabrielp18/qbr/testes.yml?branch=main&label=testes"></a>
  <img alt="testes conferidos contra números publicados" src="https://img.shields.io/badge/testes-n%C3%BAmeros%20publicados-1B2A4A">
  <img alt="licença MIT" src="https://img.shields.io/badge/licen%C3%A7a-MIT-1B2A4A">
</p>

<p align="center">
  <a href="https://qbr.gabrielppires.com/"><b>Documentação</b></a>
  ·
  <a href="https://gabrielppires.com/"><b>Site</b></a>
  ·
  <a href="https://github.com/gabrielp18/qbr#como-instalar"><b>Instalação</b></a>
  ·
  <a href="https://github.com/gabrielp18/qbr#um-exemplo-com-dado-real"><b>Exemplo</b></a>
  ·
  <a href="https://github.com/gabrielp18/qbr#o-que-tem-em-cada-módulo"><b>Módulos</b></a>
  ·
  <a href="https://github.com/gabrielp18/qbr#crédito"><b>Crédito</b></a>
  ·
  <a href="https://github.com/gabrielp18/qbr#risco-de-mercado"><b>Risco</b></a>
  ·
  <a href="https://github.com/gabrielp18/qbr#estatística"><b>Estatística</b></a>
  ·
  <a href="https://github.com/gabrielp18/qbr#gráficos"><b>Gráficos</b></a>
  ·
  <a href="https://github.com/gabrielp18/qbr#notebooks"><b>Notebooks</b></a>
  ·
  <a href="https://github.com/gabrielp18/qbr#como-conferi"><b>Testes</b></a>
  ·
  <a href="https://github.com/gabrielp18/qbr/blob/main/CHANGELOG.md"><b>Mudanças</b></a>
</p>

---

<img align="right" width="150" alt="logo do qbr" src="https://raw.githubusercontent.com/gabrielp18/qbr/main/assets/logo.jpg">

O qbr é o pacote Python com as contas que eu repetia em quase todo estudo que publico sobre juros e crédito no Brasil. Antes dele, a função que baixa uma série do Banco Central estava copiada em 24 pastas minhas, cada cópia com um cuidado diferente, e o mesmo acontecia com o calendário de dias úteis e com o CDI acumulado. Juntei tudo aqui, com testes que conferem cada função contra números que já publiquei, de modo que um resultado do site e o pacote nunca discordam sem que um teste quebre.

A versão 0.1 trouxe as séries do Banco Central (SGS, Focus e PTAX), o calendário de dias úteis na base 252 e as contas do CDI. A versão 0.2 acrescenta os títulos públicos federais, com preço, taxa, fluxos e VNA que batem com o Tesouro Direto e com o Selic, a curva de juro real ajustada aos negócios com NTN-B e os modelos de Vasicek e CIR para o CDI.

A versão 0.3 acrescenta a cada módulo as análises que costumo fazer em cima das contas, um gráfico para cada uma no mesmo estilo dos estudos do site e um notebook de exemplo rodado com dado real.

A versão 0.4 traz o crédito. O pacote passa a ler os dados abertos da CVM (o Informe Mensal dos FIDCs, a carteira dos fundos, a cota diária e o cadastro) e o IF.data do Banco Central, e o módulo `qbr.credito` monta o painel de FIDCs que uso nos modelos do site, com o modelo de Merton, o z-spread, a logística dos modelos de PD e a validação deles por AUC, KS e bootstrap por fundo.

A versão 0.5 traz o risco de mercado e a estatística dos estudos. O `qbr.risco` calcula o VaR e o ES por quatro métodos, com backtest e calibração conformal, o drawdown e o Sharpe com erro-padrão de Newey-West e o ajuste de Lo para série autocorrelacionada. O `qbr.estat` tem a regressão com erro-padrão robusto, o bootstrap em blocos e as correções para quando se testam milhares de fundos de uma vez. O crédito ganha o DTS e o VaR de spread. Como o spread de debênture, CRI e CRA não é dado aberto, essas funções leem o seu arquivo por `ler_spreads` e vêm com um painel sintético para teste.

## Como instalar

```bash
pip install qbr
```

O pacote pede Python 3.10 ou mais novo e instala só numpy, pandas, requests e scipy, e o import é `qbr`. Os gráficos usam o matplotlib, que entra com `pip install "qbr[graficos]"`. A versão em desenvolvimento, com o que ainda não saiu no PyPI, se instala direto do GitHub com `pip install "git+https://github.com/gabrielp18/qbr"`.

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
| [`qbr.dados`](https://github.com/gabrielp18/qbr#dados-públicos) | Baixa dados do Banco Central, do Tesouro, do IBGE e da CVM e guarda num cache em disco | `sgs`, `focus`, `ptax`, `negociacoes_selic`, `tesouro_direto`, `ipca_indice`, `informe_fidc`, `carteira_fundos`, `informe_diario`, `ifdata` |
| [`qbr.calendario`](https://github.com/gabrielp18/qbr#calendário-de-dias-úteis) | Conta dias úteis de 2000 a 2099, os mesmos em que o CDI é apurado | `dias_uteis`, `prazo_em_anos`, `somar_dias_uteis`, `dias_uteis_por_mes` |
| [`qbr.juros`](https://github.com/gabrielp18/qbr#contas-do-cdi) | Acumula o CDI, troca % do CDI por CDI + spread, ajusta a curva de juro real e estima Vasicek e CIR | `cdi_acumulado`, `cdi_por_periodo`, `spread_equivalente`, `curva_ntnb`, `residuos_ntnb`, `vasicek`, `cir` |
| [`qbr.titulos`](https://github.com/gabrielp18/qbr#títulos-públicos) | Calcula preço, taxa, fluxos, VNA, duration e convexidade de LTN, NTN-F, NTN-B, LFT, Renda+ e Educa+ | `pu`, `taxa`, `fluxos`, `sensibilidade`, `vna_ntnb`, `vna_lft` |
| [`qbr.credito`](https://github.com/gabrielp18/qbr#crédito) | Monta o painel de FIDCs da CVM, tira o preço das debêntures da carteira dos fundos, ajusta e valida modelos de PD e mede o risco de spread | `painel_fidc`, `cascata_cotas`, `precos_cda`, `merton`, `zspread`, `ajustar_logit`, `auc`, `bootstrap`, `ler_spreads`, `var_spread` |
| [`qbr.risco`](https://github.com/gabrielp18/qbr#risco-de-mercado) | Calcula VaR e ES, faz o backtest deles e mede drawdown e Sharpe com erro-padrão | `var_es`, `previsao_var`, `backtest`, `kupiec`, `christoffersen`, `drawdown`, `sharpe`, `resumo_desempenho` |
| [`qbr.estat`](https://github.com/gabrielp18/qbr#estatística) | Roda regressão com erro-padrão robusto, bootstrap em blocos e testes múltiplos | `ols`, `bootstrap_blocos`, `ajustar_pvalores`, `qvalores`, `alfas` |
| [`qbr.graficos`](https://github.com/gabrielp18/qbr#gráficos) | Desenha cada análise no matplotlib, em tema claro ou escuro, com os números em português | `curva`, `leque`, `preco_taxa`, `roc`, `cascata`, `barras` |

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
dados.informe_fidc("2026-10-31", tabela="IV")             # PL de cada FIDC no Informe Mensal da CVM
dados.carteira_fundos("2026-10-31", bloco=4)              # ações e debêntures na carteira de cada fundo
dados.ifdata("2026-09-30", relatorio=1)                   # resumo trimestral de cada conglomerado
```

- `sgs(serie, inicio=None, fim=None)` devolve uma série do SGS com os valores como o Banco Central publica, com o CDI em % ao dia e o IPCA em % no mês. A série pode ser o código ou um apelido, como `"cdi"`, `"selic_meta"`, `"ipca"` ou `"ptax_venda"`, e a lista de apelidos está em `qbr.dados.SERIES`.
- `focus(indicador, frequencia="anual", referencia=None, desde=None)` traz as expectativas do Focus, uma linha por data de coleta, nas frequências anual, mensal, trimestral, de 12 e de 24 meses e por reunião do Copom.
- `ptax(moeda="USD", inicio=None, fim=None)` traz a PTAX de compra e de venda, e `moedas_ptax()` lista as moedas.
- `negociacoes_selic(inicio, fim=None, titulo=None, extragrupo=True)` traz os negócios definitivos com títulos públicos registrados no Selic, uma linha por título, vencimento e data de liquidação, com quantidade, PU mínimo, médio e máximo, taxa e VNA. São os arquivos mensais que o Banco Central publica desde 2003, e o mês fechado fica no cache para sempre.
- `tesouro_direto(inicio=None, fim=None, titulo=None)` traz as taxas e os PUs de compra e de venda do Tesouro Direto desde 31/12/2004, do arquivo que o Tesouro publica no Tesouro Transparente.
- `ipca_indice()` traz o número-índice do IPCA da tabela 1737 do IBGE, com o qual o VNA da NTN-B é calculado.
- `informe_fidc(inicio, fim=None, tabela="I")` traz uma tabela do Informe Mensal dos FIDCs da CVM, de 2013 em diante, com as colunas que se repetem em português (`cnpj` só com os dígitos, `nome`, `data`) e as demais com o nome da CVM. A lista de tabelas está em `TABELAS_FIDC`.
- `carteira_fundos(mes, bloco=4)` traz a carteira de todos os fundos no fim do mês pela CDA, de 2005 em diante, um bloco de ativos por vez (`BLOCOS_CDA`), ou o PL de cada fundo com `bloco="PL"`.
- `informe_diario(inicio, fim=None, cnpj=None)` traz cota, patrimônio, captação, resgate e cotistas de cada fundo, dia a dia, desde 2000, e `cadastro_fundos(nivel="classe")` traz o cadastro no formato da Resolução CVM 175.
- `ifdata(data_base, relatorio=1, tipo=1)` traz um relatório trimestral do IF.data do Banco Central, uma linha por instituição e coluna, com o nome do conglomerado, e `ifdata_cadastro(data_base)` traz segmento prudencial e conglomerado de cada instituição. A lista de relatórios está em `RELATORIOS_IFDATA`.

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
- A CVM guarda os meses recentes num arquivo por mês e os anos antigos num arquivo por ano, na pasta `HIST`, e as funções procuram nos dois. O fundo pode reenviar o informe e pôr a carteira em sigilo por até 90 dias, então o arquivo de um mês muda por um tempo: o cache guarda o mês para sempre só 180 dias depois do fim dele. O portal pede 10 segundos entre um download e outro, e as funções esperam esse tempo.
- Uma denominação social com `;` no meio quebra a linha do CSV da CVM em colunas a mais. As funções juntam as partes de novo, com vírgula no lugar do `;`.
- O IF.data traz os conglomerados com um código próprio (`C00...`), que o cadastro não lista. O `ifdata` dá a eles o nome da instituição líder.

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
- `dias_uteis_por_mes(ano_inicial, ano_final)` monta a tabela de dias úteis de cada mês, com o total do ano (249 em 2026).
- `vigente_em=` conta com o calendário que o mercado usava na data. A Lei 14.759, que criou o feriado de 20 de novembro, saiu em 22/12/2023, e até esse dia os prazos contavam o 20/11 de 2024 em diante como dia útil. Em 01/06/2023, a LTN de janeiro de 2029 tinha 1.403 dias úteis no preço do Tesouro Direto, e não os 1.399 do calendário de hoje.

As datas podem entrar como `"2026-12-14"`, `"14/12/2026"`, `date`, `Timestamp` ou lista, e uma lista devolve um array.

## Contas do CDI

No `qbr.juros`, toda taxa entra e sai em fração, de modo que 13,65% ao ano é `0.1365` e 110% do CDI é `1.10`.

- `cdi_diario(inicio, fim)` e `cdi_ao_ano(inicio, fim)` trazem as séries 12 e 4389 do SGS em fração.
- `cdi_acumulado(inicio, fim, percentual=1.0, spread=0.0)` dá a rentabilidade do período, e `indice_cdi(...)` dá o valor dia a dia. As duas usam o CDI dos dias úteis de `inicio` (inclusive) a `fim` (exclusive), a convenção do fator DI, e param com erro se faltar o CDI de algum dia, em vez de pular o dia em silêncio.
- `percentual_do_cdi(rentabilidade, inicio, fim)` diz quanto uma rentabilidade foi do CDI no mesmo período.
- `spread_equivalente`, `percentual_equivalente`, `spread_aproximado` e `sensibilidade_do_spread` convertem uma cotação na outra, com a fórmula exata, a regra de bolso e quanto spread se perde por ponto de corte no CDI.
- `taxa_diaria`, `taxa_anual`, `anualizar` e `fator` fazem as passagens entre dia, ano e período na base 252.
- `cdi_por_periodo(inicio, fim, frequencia="ano")` junta o CDI de cada ano, trimestre ou mês, com os dias úteis, a taxa levada a 252 dias e a marca do período incompleto.
- `tabela_equivalencia(percentuais, cdis)` monta a grade de CDI + spread equivalente a cada % do CDI, para cada nível de CDI.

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
- `duration`, `duration_modificada` e `dv01` dão a sensibilidade do preço à taxa, em anos de 252 dias úteis e em reais por ponto-base, e `convexidade` dá a curvatura que a duration deixa de fora.
- `sensibilidade(titulo, taxa, data, vencimento)` reprecifica o título para choques de −300 a +300 pontos-base e compara a variação do PU com a da duration e a da duration com convexidade. Na LTN de 2032 a 14,44%, um corte de 300 pontos-base sobe o PU em 14,26%, a duration diz 13,16% e a convexidade leva a 14,20%.
- `vna_ntnb(data, projecao=None)` dá o VNA da NTN-B, do Renda+ e do Educa+, e `vna_lft(data)` dá o VNA da LFT, os dois com os dados do Banco Central e do IBGE. `vnas_ntnb(inicio, fim)` dá o VNA de cada dia 15.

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

- `residuos_ntnb(data)` compara, para cada NTN-B do pregão, a taxa negociada com a que a curva dá aos mesmos fluxos, em pontos-base. Em 17/12/2026, o maior resíduo foi o da NTN-B de agosto de 2040, 11,5 pontos-base abaixo da curva. `Svensson.componentes` separa a taxa de cada prazo em nível, inclinação e as duas curvaturas.
- `curvas_ntnb(inicio, fim)` ajusta uma curva por pregão, com os negócios do título inteiro no Selic, peso pelo número de operações (até 20) e títulos com mais de um ano. Os dias úteis contam com o calendário em vigor em cada data, e o VNA segue a mesma regra do `vna_ntnb`. `curva_ntnb(data)` devolve a curva de um dia, e `taxas_zero(curvas, prazos)` monta a tabela de taxas por prazo.
- `ajustar_svensson(prazos, fluxos, precos)` ajusta a curva a qualquer conjunto de títulos, numa grade de pares de decaimento, e cai para Nelson-Siegel com menos de sete títulos. O objeto `Svensson` dá a taxa zero, o fator de desconto, a taxa a termo e o preço de um fluxo.
- `vasicek(r, dt=1/12)` e `cir(r, dt=1/12)` estimam os dois modelos numa série de juro contínuo e devolvem um `ModeloDeJuro`, com meia-vida, média e desvio esperados, PU de título sem cupom e a média de longo prazo implícita num conjunto de preços (`theta_implicito`). `juro_continuo(taxa_diaria)` passa o CDI diário para juro contínuo ao ano. `distribuicao(r0, prazos)` dá os quantis exatos do juro em cada prazo, normal no Vasicek e qui-quadrado não central no CIR, e `simular(r0, anos)` sorteia trajetórias pela transição exata, sem erro de discretização.

## Crédito

O `qbr.credito` junta o que eu refazia em todo estudo de crédito com dado aberto: o painel de FIDCs montado do Informe Mensal da CVM, o preço que os fundos dão a cada debênture, o modelo de Merton, o z-spread, a logística dos modelos de PD e a validação desses modelos.

```python
from qbr import credito

painel = credito.painel_fidc("2026-10-31")   # uma linha por FIDC, com inadimplência, provisão e subordinação
universo = credito.universo_fidc(painel)     # 2.885 fundos com R$ 809 bilhões de PL
credito.resumo_fidc(universo)                # fundos, PL, inadimplência e subordinação por segmento

credito.merton(3.0, 0.80, 10.0, 0.05)        # V = 12,40, σV = 21,2% e PD de 12,7%, o exemplo de Hull
```

- `painel_fidc(inicio, fim=None)` lê sete tabelas do informe e devolve uma linha por FIDC e mês com ativo, carteira, direitos creditórios, provisão, vencido acima de 90 dias, segmento, crédito judicial, PL de cada cota, subordinação, rentabilidade da sênior e da subordinada, cobertura da provisão e o índice Texas (o vencido acima de 90 dias sobre o que absorve a perda antes da sênior).
- O informe de out/2026 trocou o rótulo de 403 classes, em 389 fundos, e passou para setor público a carteira de 248 fundos, com o mesmo valor de antes. `corrigir_tipos` devolve a cada classe o tipo do mês anterior pela quantidade de cotas, e `corrigir_setor_publico` devolve a carteira ao segmento de antes. O painel aplica as duas e lê o mês anterior a cada troca, listada em `TROCAS_DE_ROTULO`.
- `universo_fidc(painel)` fica com os fundos que de fato carregam crédito, o recorte dos modelos do site, e `cascata_cotas(perda, subordinada=, mezanino=, senior=)` divide uma perda da carteira entre as cotas, na ordem em que elas absorvem.
- `precos_cda(carteira)` tira da CDA o preço que os fundos dão a cada ativo, a mediana entre eles, e `debentures_por_fundo(mes)` soma as debêntures de cada fundo com o PL dele.
- `merton(valor_acoes, vol_acoes, divida, taxa, prazo=1)` resolve as duas equações de Merton para o valor e a volatilidade dos ativos e dá a distância até o default e a PD. `merton_ingenuo` é a versão de Bharath e Shumway, sem equação a resolver.
- `zspread(prazos, fluxos, preco, curva)` acha o spread constante sobre uma curva (uma `Svensson`, uma função ou um número) que leva o valor presente dos fluxos ao preço.
- `ajustar_logit(X, evento, penalidade=1.0)` ajusta a logística com as variáveis padronizadas e penalidade L2, por Newton com passo amortecido, e devolve um `Logit` com `prever` e `recalibrar` (que acerta o nível da PD sem mexer na ordem).
- `auc`, `ks` e `curva_roc` medem quanto um escore separa os eventos, e `bootstrap(escore, evento, grupos=)` dá o intervalo de confiança sorteando fundos inteiros, o certo quando o mesmo fundo aparece em vários meses.

Preço e taxa de debênture da ANBIMA ou da B3 não entram no pacote, porque os termos de uso das duas proíbem coleta automatizada. As funções de spread recebem o painel de quem tem acesso a esse dado, lido de um CSV por `ler_spreads`.

```python
painel = credito.ler_spreads("spreads.csv", unidade="%", duration_em="dias_uteis")
# para testar sem dado: painel = credito.spreads_sinteticos(semente=2026)

credito.elasticidade_vol(painel)             # 1 se o spread varia em proporção ao nível, 0 se varia igual
credito.var_spread(carteira, painel, 0.95)   # VaR e ES de um mês, com cada mês do histórico como cenário
```

- `ler_spreads(caminho, unidade=, duration_em=, colunas=)` lê um CSV com data, código, spread e duration, e opcionalmente emissor, setor e evento. Ele descobre o separador, aceita vírgula decimal, reconhece os nomes de coluna de `SINONIMOS` e recebe os outros por `colunas`.
- `spreads_sinteticos(emissores, meses, elasticidade=1.0, semente=)` gera um painel no mesmo formato, com defaults sorteados a partir do spread de cada emissor. Ele serve para ver as funções rodando e para conferir que elas recuperam o que foi posto na simulação, e é marcado como sintético em `attrs`.
- `dts(duration, spread)`, `vol_por_faixa(painel)` e `elasticidade_vol(painel)` testam a hipótese do DTS de Ben Dor e outros (2007), de que o spread varia em proporção ao nível dele.
- `var_spread(carteira, painel, nivel, metodo="dts")` aplica cada mês do histórico à carteira de hoje, em variação relativa (`"dts"`) ou em pontos-base (`"absoluto"`), e devolve VaR, ES, CS01 e DTS da carteira.
- `evento_a_frente(painel, meses=12)` marca as linhas cujo emissor dá default nos meses seguintes, o alvo de um modelo de PD feito com o spread.

## Risco de mercado

O `qbr.risco` mede o risco de uma série de retornos e confere se a medida acertou.

```python
from qbr import dados, risco

dolar = dados.ptax("USD", "2000-01-01", "2026-12-18")["venda"].pct_change().dropna()
risco.var_es(dolar, 0.99, metodo="fhs")               # VaR de 3,13% e ES de 4,01% no dia seguinte
previsao = risco.previsao_var(dolar, 0.99, metodo="fhs")
risco.backtest(previsao)                              # 74 violações contra 65 esperadas, Kupiec p = 0,28
```

- `var_es(retornos, nivel, metodo=)` calcula o VaR e o ES pelos métodos de `METODOS`: o histórico, o ponderado pela idade do retorno, o EWMA do RiskMetrics e a simulação histórica filtrada pela volatilidade de hoje.
- `previsao_var(retornos, nivel, metodo=, janela=250, conformal=False)` refaz a previsão dia a dia, cada uma só com o passado, e marca as violações. Com `conformal=True`, o nível do quantil se ajusta depois de cada violação, como em Gibbs e Candès (2021).
- `backtest(previsoes)` resume um ou mais modelos com os testes de Kupiec e de Christoffersen e a perda média nos dias de violação contra o ES previsto. `kupiec`, `christoffersen` e `semaforo` (as zonas de Basileia) estão também em separado.
- `drawdown(serie)` e `maiores_quedas(serie, n)` medem cada queda desde o pico, quanto tempo ela levou até o fundo e quanto levou para voltar.
- `sharpe(retornos, livre=)` calcula o Sharpe com erro-padrão pelo método delta e a variância de longo prazo de Newey-West, e anualiza pela fórmula de Lo (2002), que leva em conta a autocorrelação. Numa cota suavizada, o Sharpe convencional fica alto demais.

No backtest do dólar de 2001 a 2026, com VaR de 99% e janela de 250 dias, o histórico teve 96 violações contra 65 esperadas, e o EWMA e a simulação filtrada passaram nos dois testes.

## Estatística

O `qbr.estat` junta a estatística que os estudos de mercado pedem e que o `statsmodels` resolve com mais peso.

```python
from qbr import estat

reg = estat.ols(titulo, dolar, erro="hac")     # Tesouro IPCA+ 2035 contra o dólar: β de −0,54, erro de 0,058
estat.bootstrap_blocos(excesso, sharpe, bloco=20)
estat.alfas(excesso_sobre_cdi)                  # uma linha por fundo, com p-valor e q-valor de Storey
```

- `ols(y, X, erro=)` roda a regressão com erro-padrão clássico, de White ou de Newey-West, com a regra de defasagens de `defasagens_automaticas`, e devolve uma `Regressao` com a tabela, o R², os resíduos e `prever`. No exemplo, o erro clássico do Tesouro IPCA+ 2035 contra o dólar sai em 0,020, menos da metade do de White e de Newey-West.
- `bootstrap_blocos(dados, estatistica, bloco=, tipo=)` sorteia trechos seguidos da série, circulares ou estacionários, e preserva a autocorrelação que o bootstrap comum perde.
- `ajustar_pvalores(p, metodo=)` aplica Bonferroni, Holm, Benjamini e Hochberg ou Benjamini e Yekutieli. `pi0` estima a fração de hipóteses nulas verdadeiras e `qvalores` dá o q-valor de Storey.
- `alfas(retornos, fatores=)` roda uma regressão por fundo e devolve alfa, erro-padrão, p-valor e q-valor. Nas 2.007 cotas subordinadas de FIDC com 24 meses de out/2023 a out/2026, 850 renderam acima do CDI com q-valor de até 10%.

## Gráficos

O `qbr.graficos` desenha cada análise no matplotlib, num estilo só. Toda função devolve o `Axes`, aceita `titulo`, `subtitulo`, `fonte`, `ax` e `tema` e escreve os números em português. As cores seguem uma ordem fixa, conferida para que séries vizinhas continuem distintas para quem tem daltonismo, e o tema escuro tem as próprias cores.

```python
from qbr import graficos, juros

c = juros.curva_ntnb("2026-12-17")
ax = graficos.curva(c, residuos=juros.residuos_ntnb("2026-12-17"))
graficos.salvar(ax, "curva.png")

r = juros.juro_continuo(juros.cdi_diario("2003-01-01", "2026-12-14"))
mensal = r.groupby(r.index.to_period("M")).last()
with graficos.tema("escuro"):
    graficos.leque(juros.vasicek(mensal), r.iloc[-1], historico=mensal["2016":])
```

<p align="center">
  <img alt="Curva de juro real das NTN-B em 17/12/2026, com a taxa zero, a taxa a termo e os 13 títulos negociados" src="https://raw.githubusercontent.com/gabrielp18/qbr/main/assets/graficos/curva_ntnb.png" width="49%">
  <img alt="Vasicek estimado no CDI desde 2003, com o histórico desde 2016, o juro esperado, as faixas de 50% e 90% e trajetórias sorteadas" src="https://raw.githubusercontent.com/gabrielp18/qbr/main/assets/graficos/vasicek_cdi.png" width="49%">
</p>
<p align="center">
  <img alt="Preço e taxa da LTN de janeiro de 2032, com a aproximação pela duration" src="https://raw.githubusercontent.com/gabrielp18/qbr/main/assets/graficos/preco_taxa_ltn.png" width="49%">
  <img alt="CDI de cada ano de 2011 a 2026, com 2026 marcado como período incompleto" src="https://raw.githubusercontent.com/gabrielp18/qbr/main/assets/graficos/cdi_por_ano.png" width="49%">
</p>

| Módulo | Gráficos |
| --- | --- |
| `qbr.dados` | `serie` (qualquer série, uma ou várias colunas), `focus` (expectativas por coleta), `barras` (um valor por nome, como os bancos do IF.data) |
| `qbr.calendario` | `calendario` (dias úteis e feriados de um ano) |
| `qbr.juros` | `cdi_por_periodo`, `equivalencia_cdi`, `curva`, `componentes_curva`, `historico_curva`, `leque`, `estrutura_modelo` |
| `qbr.titulos` | `fluxos`, `preco_taxa` |
| `qbr.credito` | `roc` (curva ROC e AUC de um ou mais escores), `cascata` (perda de cada cota), `dispersao` (dois indicadores por fundo), `dts` (a variação do spread em cada nível) |
| `qbr.risco` | `backtest_var` (retornos, VaR e violações), `drawdown` (distância até o pico anterior) |
| `qbr.estat` | `coeficientes` (coeficiente e intervalo de uma ou mais regressões), `pvalores` (histograma dos p-valores com a linha das nulas) |

`usar_tema` e `tema` trocam o tema, `salvar` grava em PNG, SVG ou PDF e `Tema` monta um tema com outras cores.

## Notebooks

A pasta [`notebooks`](https://github.com/gabrielp18/qbr/tree/main/notebooks) tem um notebook por módulo, salvos com as saídas e rodados com dado público. Juntos, eles usam todas as funções e todos os métodos públicos do pacote, e um teste confere isso. A exceção ao dado público é o notebook 13, que usa o painel sintético de `credito.spreads_sinteticos` porque o spread de debênture, CRI e CRA não é aberto, e avisa isso no texto e na fonte de cada gráfico.

| Notebook | O que mostra |
| --- | --- |
| [01_dados](https://github.com/gabrielp18/qbr/blob/main/notebooks/01_dados.ipynb) | SGS, Focus, PTAX, Tesouro Direto, negócios no Selic e número-índice do IPCA |
| [02_calendario](https://github.com/gabrielp18/qbr/blob/main/notebooks/02_calendario.ipynb) | Feriados, dias úteis, prazos e o calendário de antes do feriado de 20 de novembro |
| [03_cdi](https://github.com/gabrielp18/qbr/blob/main/notebooks/03_cdi.ipynb) | CDI acumulado, % do CDI contra CDI + spread e o CDI de cada ano e de cada mês |
| [04_titulos](https://github.com/gabrielp18/qbr/blob/main/notebooks/04_titulos.ipynb) | PU, taxa, fluxos, conferência com o Tesouro Direto, duration, convexidade e VNA |
| [05_curva_ntnb](https://github.com/gabrielp18/qbr/blob/main/notebooks/05_curva_ntnb.ipynb) | Curva de juro real, resíduo de cada NTN-B e a curva de cada pregão |
| [06_vasicek_cir](https://github.com/gabrielp18/qbr/blob/main/notebooks/06_vasicek_cir.ipynb) | Vasicek e CIR no CDI, distribuição do juro, simulação e preço da LTN |
| [07_graficos](https://github.com/gabrielp18/qbr/blob/main/notebooks/07_graficos.ipynb) | Temas, arquivos, vários gráficos numa figura e um tema próprio |
| [08_fundos_cvm](https://github.com/gabrielp18/qbr/blob/main/notebooks/08_fundos_cvm.ipynb) | Cadastro, cota diária, carteira dos fundos e preço das debêntures pela CDA, e o IF.data dos bancos |
| [09_fidc](https://github.com/gabrielp18/qbr/blob/main/notebooks/09_fidc.ipynb) | Painel de FIDCs, segmentos, correção dos rótulos, subordinação e cascata de perdas |
| [10_risco_de_credito](https://github.com/gabrielp18/qbr/blob/main/notebooks/10_risco_de_credito.ipynb) | Modelo de PD de FIDC com AUC, KS e bootstrap por fundo, Merton nas cotas e z-spread |
| [11_risco_de_mercado](https://github.com/gabrielp18/qbr/blob/main/notebooks/11_risco_de_mercado.ipynb) | VaR e ES do dólar por quatro métodos, backtest desde 2001, drawdown e Sharpe do Tesouro IPCA+ 2035 |
| [12_estatistica](https://github.com/gabrielp18/qbr/blob/main/notebooks/12_estatistica.ipynb) | Erro-padrão de Newey-West, bootstrap em blocos e as cotas subordinadas de FIDC contra o CDI com q-valores |
| [13_spread_de_credito](https://github.com/gabrielp18/qbr/blob/main/notebooks/13_spread_de_credito.ipynb) | DTS, VaR de spread e o spread contra o default à frente num painel sintético, e a leitura do CSV de quem tem o dado |

## Como conferi

Cada função tem teste, e os testes com dado real conferem o resultado contra um número que já publiquei ou contra outra série oficial. Os que baixam dado da fonte só rodam com `--rede`.

```bash
pip install -e ".[teste]"
pytest
pytest --rede
```

Os testes também conferem o padrão de cada módulo, descrito em [CONTRIBUTING.md](https://github.com/gabrielp18/qbr/blob/main/CONTRIBUTING.md). Toda função pública precisa aparecer num notebook, todo notebook precisa estar rodado de cima a baixo e sem erro e todo gráfico precisa de teste nos dois temas.

Sem rede, os testes usam uma amostra do Tesouro Direto e do Selic que fica na pasta `tests/dados`, como as fontes publicaram, e conferem estes números.

- O PU de compra e de venda de todas as LTN e NTN-F do Tesouro Direto em 01/06/2023, 26/12/2023 e 14/12/2026, calculado pela taxa publicada, igual ao centavo ao PU publicado. A primeira data só fecha com o calendário de antes da lei do 20 de novembro.
- O PU das NTN-B, do Renda+ e do Educa+ nas mesmas datas, a no máximo um centavo do publicado com o VNA que as NTN-B Principal do dia embutem. Em 14/12/2026, o VNA que o pacote calcula fica dentro desse intervalo nas duas pontas.
- O VNA da NTN-B nos dias 15 de agosto a dezembro de 2026, igual ao do Selic.
- Uma curva de Svensson inventada, recuperada a partir dos preços que ela gera.
- O exemplo de Merton do livro de Hull, com valor dos ativos de 12,40, volatilidade de 21,23% e PD de 12,7%.
- A AUC contra a comparação de todos os pares, o KS contra a maior distância entre as acumuladas e a logística contra o gradiente zero da verossimilhança penalizada.
- O VaR e o ES do exemplo da documentação, o EWMA contra a fórmula da normal, o teste de Kupiec contra a razão de verossimilhança escrita à mão e o semáforo de Basileia numa sequência montada.
- A regressão contra a fórmula fechada, o erro de White igual ao de Newey-West sem defasagem e os ajustes de Bonferroni, Holm, Benjamini e Hochberg e Benjamini e Yekutieli contra a conta à mão.
- O VaR de spread contra a conta à mão e o painel sintético, do qual a elasticidade volta perto de 1 quando a simulação usa 1 e perto de 0 quando usa 0.

Com `--rede`, os testes conferem também estes números.

- A grade de spread equivalente do artigo de % do CDI, com 24 valores e a regra de bolso, e o ciclo de 2023 a 2026, com fator de 1,5617 contra 1,5645 e R$ 2.846 de diferença.
- Os números do artigo [O CDI fecha metade da distância até a média em três anos, e a LTN é precificada por outra média](https://gabrielppires.com/artigos/cdi-volta-a-media-e-o-preco-da-ltn/), com o Vasicek de meia-vida de 2,95 anos e média de 9,56%, o CIR de meia-vida de 4,94 anos, o PU de R$ 568,80 para a LTN de 2032 e a média implícita de 15,66% nos preços do Tesouro Direto.
- A taxa parâmetro da PREVIC de 2026, refeita com a média de cinco anos das curvas diárias de NTN-B no Selic. Sai 6,10% no ponto de 12 anos, o número publicado, com erro quadrático médio abaixo de 1,5 ponto-base de 5 a 30 anos. Com o calendário de hoje para todas as datas, saem os 6,11% e a projeção de 6,61% para 2027 do artigo [A taxa parâmetro da PREVIC sobe para 6,61% em 2027](https://gabrielppires.com/artigos/regua-da-previc-sobe-em-2027/).
- O VNA da LFT e o da NTN-B contra o VNA dos negócios no Selic, e o número-índice do IPCA do IBGE contra a variação mensal do SGS.
- A série do CDI, igual dia a dia à que o notebook 05 do repositório quantitativo-brasil baixou.
- O CDI diário contra o CDI anualizado da série 4389, com diferença máxima de 0,0002 ponto.
- A PTAX de fechamento contra a série 1 do SGS em todos os dias de 2025.
- O universo de FIDCs da página de PD de FIDC do site, com 2.885 fundos e R$ 809 bilhões de PL em out/2026, e os 256 fundos com R$ 25,72 bilhões de crédito judicial do artigo [Perda na cota sênior de FIDC](https://gabrielppires.com/artigos/perda-na-cota-senior-de-fidc/).
- Os 947 fundos com pelo menos R$ 50 milhões e 20% do PL em debêntures em dez/2025, com R$ 599,9 bilhões de debêntures e R$ 1.261 bilhões de PL, pela CDA.
- Os treze notebooks, rodados do começo ao fim.

## Licença

O código está sob a [licença MIT](https://github.com/gabrielp18/qbr/blob/main/LICENSE). O pacote não traz dado nenhum, e cada série é baixada da fonte na máquina de quem usa.
