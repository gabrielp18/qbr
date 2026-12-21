# Mudanças do qbr

## 0.5.0, 21/12/2026

Risco de mercado, estatística e as contas de spread que faltavam no crédito, com três notebooks novos.

- `qbr.risco`, com `var_es` e `previsao_var` (VaR e ES pelo histórico, pelo ponderado, pelo EWMA e pela simulação filtrada, com calibração conformal opcional), `backtest`, `kupiec`, `christoffersen` e `semaforo`, `drawdown`, `maiores_quedas`, `sharpe` (com erro-padrão de Newey-West e o ajuste de Lo) e `resumo_desempenho`.
- `qbr.estat`, com `ols` (erro-padrão clássico, de White ou de Newey-West), `bootstrap_blocos` e `indices_blocos` (circular e estacionário), `ajustar_pvalores`, `pi0`, `qvalores` e `alfas` (uma regressão por fundo, com q-valor).
- `qbr.credito`, com `dts`, `vol_por_faixa`, `elasticidade_vol`, `var_spread` e `evento_a_frente`. Como o spread de debênture, CRI e CRA não é aberto, `ler_spreads` lê o CSV de quem tem o dado e `spreads_sinteticos` gera um painel sintético para teste.
- `qbr.graficos`, com `backtest_var`, `drawdown`, `pvalores`, `coeficientes` e `dts`.
- Notebooks `11_risco_de_mercado`, `12_estatistica` e `13_spread_de_credito`. O 13 usa o painel sintético e avisa isso no texto e em cada gráfico.

## 0.4.0, 20/12/2026

Crédito, com os dados abertos da CVM e do IF.data, o painel de FIDCs e os modelos de PD, e três notebooks novos.

- `qbr.dados`, com `informe_fidc` (as tabelas do Informe Mensal dos FIDCs, desde 2013), `carteira_fundos` (a carteira de todos os fundos pela CDA, desde 2005), `informe_diario` (cota, patrimônio, captação e resgate de cada fundo, desde 2000), `cadastro_fundos` (o cadastro no formato da Resolução CVM 175), `ifdata` e `ifdata_cadastro` (os relatórios trimestrais do IF.data, do Banco Central).
- `qbr.credito`, com o painel de FIDCs (`painel_fidc`, `universo_fidc`, `resumo_fidc`), a correção dos rótulos de classe e de setor público trocados no informe de out/2026, a cascata de perdas entre as cotas, o preço das debêntures pela CDA, o modelo de Merton e a versão de Bharath e Shumway, o z-spread, a logística com penalidade L2 e a validação por AUC, KS, curva ROC e bootstrap por fundo.
- `qbr.graficos`, com `roc`, `cascata`, `dispersao` e `barras`.
- Notebooks `08_fundos_cvm`, `09_fidc` e `10_risco_de_credito`.
- Os testes rodam no GitHub a cada mudança, do Python 3.10 ao 3.14, e as fontes de dado são conferidas toda segunda-feira.
- Os gráficos guardam a fonte do tema no próprio texto. Antes, o Jupyter desenhava com uma fonte mais larga que a usada para medir o espaço, e os rótulos longos saíam cortados.

## 0.3.0, 20/12/2026

Análises e gráficos para todos os módulos, com sete notebooks de exemplo rodados com dado público.

- `qbr.graficos`, com um gráfico para cada análise, em tema claro ou escuro e com os números em português. Pede o matplotlib, que entra com `pip install "qbr[graficos]"`.
- `qbr.calendario`, com `dias_uteis_por_mes`.
- `qbr.juros`, com `cdi_por_periodo` (o CDI de cada ano, trimestre ou mês), `tabela_equivalencia` (CDI + spread equivalente a cada % do CDI), `residuos_ntnb` (a distância de cada NTN-B até a curva, em pontos-base), `Svensson.componentes` e, nos modelos de Vasicek e CIR, `distribuicao` (quantis exatos do juro à frente) e `simular` (trajetórias pela transição exata).
- `qbr.titulos`, com `convexidade`, `sensibilidade` (o PU para choques na taxa, contra a duration e a convexidade) e `vnas_ntnb` (o VNA da NTN-B em cada dia 15).
- Notebooks `01_dados` a `07_graficos` na pasta `notebooks`, que usam todas as funções públicas do pacote.
- O download de dados tenta de novo quando o Banco Central responde com uma página de erro no lugar do JSON.

## 0.2.0, 19/12/2026

Títulos públicos, curva de juro real e modelos de taxa curta, com os números de dois artigos do site refeitos sobre o pacote.

- `qbr.titulos`, com preço, taxa, cotação, fluxos, duration e DV01 de LTN, NTN-F, NTN-B, NTN-B Principal, LFT, Renda+ e Educa+, pela metodologia do Tesouro, e o VNA da NTN-B e da LFT.
- `qbr.juros.curva`, com a curva de Svensson, o ajuste a qualquer conjunto de títulos e as curvas diárias de NTN-B a partir dos negócios no Selic.
- `qbr.juros.curto_prazo`, com Vasicek e CIR por máxima verossimilhança exata, PU de título sem cupom e média implícita nos preços.
- `qbr.dados`, com `negociacoes_selic` (negócios com títulos públicos no Selic, desde 2003), `tesouro_direto` (taxas e PUs desde 2004) e `ipca_indice` (número-índice do IPCA, do IBGE).
- `qbr.calendario`, com `vigente_em=`, que conta os dias úteis com o calendário de antes da lei do 20 de novembro, publicada em 22/12/2023.
- O pacote passa a instalar o scipy.

## 0.1.0, 19/12/2026

Primeira versão, com o que se repetia em quase todo estudo.

- `qbr.dados`, com `sgs`, `focus`, `ptax` e `moedas_ptax`, do Banco Central, e cache em disco.
- `qbr.calendario`, com os feriados nacionais por regra e os dias úteis na base 252, de 2000 a 2099.
- `qbr.juros`, com o CDI diário, acumulado e em índice, e a conversão entre % do CDI e CDI + spread.

Testada do Python 3.10 ao 3.14 e publicada no PyPI, com `pip install qbr`.
