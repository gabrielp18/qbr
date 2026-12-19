# Mudanças do qbr

## 0.1.0, 19/12/2026

Primeira versão, com o que se repetia em quase todo estudo.

- `qbr.dados`, com `sgs`, `focus`, `ptax` e `moedas_ptax`, do Banco Central, e cache em disco.
- `qbr.calendario`, com os feriados nacionais por regra e os dias úteis na base 252, de 2000 a 2099.
- `qbr.juros`, com o CDI diário, acumulado e em índice, e a conversão entre % do CDI e CDI + spread.

Testada do Python 3.10 ao 3.14 e publicada no PyPI, com `pip install qbr`.
