# Notebooks de exemplo

Cada notebook mostra um módulo do qbr com dado público baixado na hora, do Banco Central, do Tesouro Nacional, do IBGE e da CVM. Os arquivos estão salvos com as saídas de 20 e 21/12/2026, e dá para ler direto no GitHub sem rodar nada. O notebook 13 é a exceção ao dado público: o spread de debênture, CRI e CRA não é aberto, e ele usa um painel sintético, marcado como tal no texto e em cada gráfico.

| Notebook | O que mostra |
| --- | --- |
| [01_dados](01_dados.ipynb) | Séries do SGS, expectativas do Focus, PTAX, Tesouro Direto, negócios no Selic, número-índice do IPCA e o cache em disco |
| [02_calendario](02_calendario.ipynb) | Feriados, dias úteis, prazo em anos de 252, o calendário que valia antes do feriado de 20 de novembro e os dias úteis de cada mês |
| [03_cdi](03_cdi.ipynb) | CDI acumulado, % do CDI e CDI + spread, valor dia a dia de uma aplicação, CDI de cada ano e de cada mês e a tabela de equivalência |
| [04_titulos](04_titulos.ipynb) | PU, taxa e fluxos de LTN, NTN-F, NTN-B e Renda+, conferência com o Tesouro Direto, duration, convexidade, choques na taxa e VNA |
| [05_curva_ntnb](05_curva_ntnb.ipynb) | Curva de juro real das NTN-B no Selic, resíduo de cada título, parcelas da curva de Svensson e a curva de cada pregão |
| [06_vasicek_cir](06_vasicek_cir.ipynb) | Vasicek e CIR estimados no CDI, distribuição do juro à frente, trajetórias sorteadas, preço da LTN e a média implícita no mercado |
| [07_graficos](07_graficos.ipynb) | Os dois temas, gravar em arquivo, vários gráficos numa figura, desenhar por cima e um tema próprio |
| [08_fundos_cvm](08_fundos_cvm.ipynb) | Cadastro de fundos, cota diária contra o CDI, carteira dos fundos e preço das debêntures pela CDA, Informe Mensal dos FIDCs e o IF.data dos bancos |
| [09_fidc](09_fidc.ipynb) | Painel de FIDCs, universo dos modelos, segmentos, correção dos rótulos de out/2026, subordinação, cascata de perdas e um teste de perda na sênior |
| [10_risco_de_credito](10_risco_de_credito.ipynb) | Modelo de PD de FIDC fora da amostra, com AUC, KS, curva ROC, bootstrap por fundo e recalibração, Merton nas cotas e z-spread dos prefixados |
| [11_risco_de_mercado](11_risco_de_mercado.ipynb) | VaR e ES do dólar pelos quatro métodos, backtest de 2001 a 2026 com Kupiec, Christoffersen e o semáforo de Basileia, calibração conformal, drawdown e Sharpe do Tesouro IPCA+ 2035 |
| [12_estatistica](12_estatistica.ipynb) | Regressão com erro-padrão clássico, de White e de Newey-West, bootstrap em blocos do Sharpe, as cotas subordinadas de FIDC contra o CDI com q-valores e o Sharpe de cota suavizada |
| [13_spread_de_credito](13_spread_de_credito.ipynb) | Painel sintético de spreads, leitura de um CSV, DTS, elasticidade da volatilidade, VaR de spread e o spread contra o default nos 12 meses seguintes |

## Para rodar

```bash
pip install "qbr[graficos]" jupyterlab
jupyter lab
```

A primeira execução baixa os dados e guarda num cache em `~/.cache/qbr` (ou na pasta da variável `QBR_CACHE`), e as seguintes leem do disco. Os notebooks de crédito baixam dezenas de arquivos da CVM, que pede 10 segundos entre um download e outro, e a primeira execução do `10_risco_de_credito` leva alguns minutos. Os números mudam conforme as fontes publicam dado novo, e por isso os notebooks fixam as datas dos exemplos, como o pregão de 17/12/2026 na curva.

Para rodar todos de uma vez e salvar as saídas, como se faz antes de subir uma mudança, use `python notebooks/rodar.py` com `pip install -e ".[notebooks]"`.
