# Mudanças do qbr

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
