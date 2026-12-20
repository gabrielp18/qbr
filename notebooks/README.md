# Notebooks de exemplo

Cada notebook mostra um módulo do qbr com dado público baixado na hora, do Banco Central, do Tesouro Nacional e do IBGE. Os arquivos estão salvos com as saídas de 20/12/2026, e dá para ler direto no GitHub sem rodar nada.

| Notebook | O que mostra |
| --- | --- |
| [01_dados](01_dados.ipynb) | Séries do SGS, expectativas do Focus, PTAX, Tesouro Direto, negócios no Selic, número-índice do IPCA e o cache em disco |
| [02_calendario](02_calendario.ipynb) | Feriados, dias úteis, prazo em anos de 252, o calendário que valia antes do feriado de 20 de novembro e os dias úteis de cada mês |
| [03_cdi](03_cdi.ipynb) | CDI acumulado, % do CDI e CDI + spread, valor dia a dia de uma aplicação, CDI de cada ano e de cada mês e a tabela de equivalência |
| [04_titulos](04_titulos.ipynb) | PU, taxa e fluxos de LTN, NTN-F, NTN-B e Renda+, conferência com o Tesouro Direto, duration, convexidade, choques na taxa e VNA |
| [05_curva_ntnb](05_curva_ntnb.ipynb) | Curva de juro real das NTN-B no Selic, resíduo de cada título, parcelas da curva de Svensson e a curva de cada pregão |
| [06_vasicek_cir](06_vasicek_cir.ipynb) | Vasicek e CIR estimados no CDI, distribuição do juro à frente, trajetórias sorteadas, preço da LTN e a média implícita no mercado |
| [07_graficos](07_graficos.ipynb) | Os dois temas, gravar em arquivo, vários gráficos numa figura, desenhar por cima e um tema próprio |

## Para rodar

```bash
pip install "qbr[graficos]" jupyterlab
jupyter lab
```

A primeira execução baixa os dados e guarda num cache em `~/.cache/qbr` (ou na pasta da variável `QBR_CACHE`), e as seguintes leem do disco. Os números mudam conforme as fontes publicam dado novo, e por isso os notebooks fixam as datas dos exemplos, como o pregão de 17/12/2026 na curva.

Para rodar todos de uma vez e salvar as saídas, como se faz antes de subir uma mudança, use `python notebooks/rodar.py` com `pip install -e ".[notebooks]"`.
