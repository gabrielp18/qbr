"""O número publicado que cada função refaz, com o teste que confere.

Cada chave é ``modulo.nome`` (ou ``modulo.Classe``), e cada item é o texto em HTML, o arquivo de
teste e o nome do teste. Só entra aqui o que um teste do repositório confere de fato.
"""

ARTIGO_CDI = "https://gabrielppires.com/artigos/percentual-do-cdi-contra-cdi-mais/"
ARTIGO_MEDIA = "https://gabrielppires.com/artigos/cdi-volta-a-media-e-o-preco-da-ltn/"
ARTIGO_PREVIC = "https://gabrielppires.com/artigos/regua-da-previc-sobe-em-2027/"
ARTIGO_SENIOR = "https://gabrielppires.com/artigos/perda-na-cota-senior-de-fidc/"
ARTIGO_BASILEIA = "https://gabrielppires.com/artigos/basileia-cauda-fundos-credito/"
MODELO_PD = "https://gabrielppires.com/modelos/pd-fidc/"

CONFERIDO = {
    "dados.sgs": [
        ("A série do CDI é igual, dia a dia, à que o notebook 05 do repositório quantitativo-brasil baixou.",
         "test_bcb.py", "test_mesma_serie_que_o_notebook_do_k01"),
    ],
    "dados.ptax": [
        ("A PTAX de fechamento é igual à série 1 do SGS em todos os dias de 2025.",
         "test_bcb.py", "test_ptax_de_fechamento_e_a_serie_1_do_sgs"),
    ],
    "dados.ipca_indice": [
        ("O número-índice da tabela 1737 do IBGE refaz a variação mensal do IPCA publicada no SGS.",
         "test_bcb.py", "test_indice_do_ipca_bate_com_a_variacao_do_sgs"),
    ],
    "dados.informe_fidc": [
        (f'O informe de out/2026 refaz os 2.885 FIDCs com R$ 809 bilhões de PL do <a href="{MODELO_PD}">modelo '
         "de PD de FIDC</a>.",
         "test_credito.py", "test_universo_de_fidcs_de_out_2026_do_site"),
    ],
    "dados.carteira_fundos": [
        (f"A carteira de dez/2025 refaz os 947 fundos com pelo menos R$ 50 milhões e 20% do PL em debêntures do "
         f'artigo <a href="{ARTIGO_BASILEIA}">Basileia diz 3,5%. O fundo de crédito mediano perde 13,4% na '
         "cauda</a>.",
         "test_credito.py", "test_fundos_de_debenture_de_dez_2025_do_artigo"),
    ],
    "dados.ifdata": [
        ("Pelo ativo total de jun/2026, os cinco maiores conglomerados são Itaú, Banco do Brasil, Caixa, "
         "Bradesco e Santander, e o índice de Basileia mediano passa de 10%.",
         "test_credito.py", "test_ifdata_resumo_dos_conglomerados"),
    ],
    "calendario.dias_uteis": [
        ("De 2000 a 2026, os dias com CDI na série 12 do SGS são exatamente os dias úteis do calendário.",
         "test_bcb.py", "test_dias_com_cdi_sao_os_dias_uteis_do_calendario"),
        ("Em 01/06/2023, com o calendário de antes da lei do 20 de novembro, a LTN de janeiro de 2029 tem "
         "os 1.403 dias úteis do preço do Tesouro Direto, e não os 1.399 do calendário de hoje.",
         "test_titulos.py", "test_calendario_antes_da_lei_do_20_de_novembro"),
    ],
    "juros.cdi_acumulado": [
        (f'O ciclo de 02/08/2023 a 30/11/2026 do artigo <a href="{ARTIGO_CDI}">O % do CDI carrega uma aposta '
         "no nível do juro</a>, com fator de 1,5617 a 110% do CDI contra 1,5645 a CDI + 1,29% e R$ 2.846 de "
         "diferença por R$ 1 milhão.",
         "test_bcb.py", "test_ciclo_de_2023_a_2026_do_artigo"),
    ],
    "juros.spread_equivalente": [
        (f'A grade de 24 spreads equivalentes do <a href="{ARTIGO_CDI}">artigo de % do CDI</a>, com a regra '
         "de bolso ao lado.",
         "test_cdi.py", "test_grade_do_artigo"),
    ],
    "juros.cdi_diario": [
        ("O CDI diário levado a ano é igual ao CDI anualizado da série 4389, que o Banco Central publica "
         "com duas casas.",
         "test_bcb.py", "test_cdi_diario_bate_com_o_anualizado"),
    ],
    "juros.curvas_ntnb": [
        ("A média de cinco anos das curvas refaz a taxa parâmetro da PREVIC de 2026 no ponto de 12 anos, "
         "6,10%, o número publicado.",
         "test_curva.py", "test_taxa_parametro_de_2026_e_a_da_previc"),
        (f"Com o calendário de hoje para todas as datas, saem os 6,11% e a projeção de 6,61% para 2027 do "
         f'artigo <a href="{ARTIGO_PREVIC}">A taxa parâmetro da PREVIC sobe para 6,61% em 2027</a>.',
         "test_curva.py", "test_numeros_do_artigo_com_o_calendario_de_hoje"),
    ],
    "juros.ajustar_svensson": [
        ("Uma curva de Svensson inventada é recuperada a partir dos preços que ela gera.",
         "test_curva.py", "test_svensson_recupera_a_curva_que_gerou_os_precos"),
    ],
    "juros.vasicek": [
        (f'Os números do artigo <a href="{ARTIGO_MEDIA}">O CDI fecha metade da distância até a média em três '
         "anos</a>, com meia-vida de 2,95 anos, média de 9,56% e PU de R$ 568,80 para a LTN de 2032.",
         "test_curto_prazo.py", "test_numeros_do_artigo"),
    ],
    "juros.cir": [
        (f'No mesmo <a href="{ARTIGO_MEDIA}">artigo da volta à média</a>, o CIR com meia-vida de 4,94 anos e '
         "média de 8,28%.",
         "test_curto_prazo.py", "test_numeros_do_artigo"),
    ],
    "juros.ModeloDeJuro": [
        (f'A média implícita de 15,66% nos preços do Tesouro Direto, pelo Vasicek, do <a href="{ARTIGO_MEDIA}">'
         "artigo da volta à média</a>.",
         "test_curto_prazo.py", "test_numeros_do_artigo"),
    ],
    "titulos.pu": [
        ("O PU de compra e de venda de todas as LTN e NTN-F do Tesouro Direto em 01/06/2023, 26/12/2023 e "
         "14/12/2026, calculado pela taxa publicada, igual ao centavo.",
         "test_titulos.py", "test_prefixados_batem_ao_centavo"),
        ("O PU das NTN-B, do Renda+ e do Educa+ nas mesmas datas, a no máximo um centavo do publicado.",
         "test_titulos.py", "test_titulos_de_inflacao_com_o_vna_do_dia"),
    ],
    "titulos.vna_ntnb": [
        ("O VNA dos dias 15 de agosto a dezembro de 2026 é igual ao do Selic.",
         "test_titulos.py", "test_vna_do_dia_15_e_o_oficial_do_selic"),
        ("Entre dois dias 15, o VNA bate com o que os preços do Tesouro Direto embutem.",
         "test_titulos.py", "test_vna_entre_dois_dias_15_bate_com_o_tesouro_direto"),
    ],
    "credito.universo_fidc": [
        (f'Os 2.885 FIDCs com R$ 809 bilhões de PL em out/2026 da página do <a href="{MODELO_PD}">modelo de PD '
         "de FIDC</a>.",
         "test_credito.py", "test_universo_de_fidcs_de_out_2026_do_site"),
    ],
    "credito.painel_fidc": [
        (f'Os 256 FIDCs com R$ 25,72 bilhões de crédito judicial em out/2026 do artigo <a href="{ARTIGO_SENIOR}">'
         "Quem perde num FIDC?</a>",
         "test_credito.py", "test_credito_judicial_de_out_2026_do_artigo"),
    ],
    "credito.debentures_por_fundo": [
        ("Os 947 fundos com pelo menos R$ 50 milhões e 20% do PL em debêntures em dez/2025, com R$ 599,9 bilhões "
         f'em debêntures e R$ 1.261 bilhões de PL, do <a href="{ARTIGO_BASILEIA}">artigo sobre Basileia e a cauda '
         "dos fundos de crédito</a>.",
         "test_credito.py", "test_fundos_de_debenture_de_dez_2025_do_artigo"),
    ],
    "credito.merton": [
        ("O exemplo do livro de Hull, com valor dos ativos de 12,40, volatilidade dos ativos de 21,23% e PD de "
         "12,7%.",
         "test_credito.py", "test_merton_no_exemplo_de_hull"),
    ],
    "credito.zspread": [
        ("Contra uma curva plana de 10%, o z-spread de um título a 13% é 1,13/1,10 − 1, a conta fechada, e "
         "contra a curva que gerou o preço ele é zero.",
         "test_credito.py", "test_zspread_com_curva_plana"),
    ],
    "credito.ajustar_logit": [
        ("O gradiente da verossimilhança penalizada fica em zero no ajuste, com e sem penalidade.",
         "test_credito.py", "test_logit_zera_o_gradiente_da_verossimilhanca_penalizada"),
        ("Sem penalidade e com amostra grande, o ajuste devolve os coeficientes que geraram os dados.",
         "test_credito.py", "test_logit_sem_penalidade_acha_os_coeficientes_do_gerador"),
    ],
    "credito.auc": [
        ("A AUC é igual à fração dos pares de evento e não evento em ordem certa, contando empate como meio, "
         "comparando todos os pares um a um.",
         "test_credito.py", "test_auc_igual_a_comparar_todos_os_pares"),
    ],
    "credito.ks": [
        ("O KS é igual à maior distância entre as distribuições acumuladas dos dois grupos.",
         "test_credito.py", "test_ks_igual_a_maior_distancia_entre_acumuladas"),
    ],
    "credito.var_spread": [
        ("Numa carteira de um papel, o VaR e o pior mês são os da variação do spread aplicada à mão.",
         "test_credito.py", "test_var_spread_contra_a_conta_a_mao"),
    ],
    "risco.var_es": [
        ("O exemplo da documentação, com VaR de 1% e ES de 2%, e o EWMA igual à fórmula da normal com a "
         "variância calculada à mão.",
         "test_risco.py", "test_ewma_e_normal_com_a_variancia_ewma"),
    ],
    "risco.kupiec": [
        ("A estatística é a razão de verossimilhança escrita à mão, com p-valor da qui-quadrado de um grau.",
         "test_risco.py", "test_kupiec_contra_a_formula"),
    ],
    "estat.ols": [
        ("Os coeficientes, o erro-padrão clássico e o R² são os da fórmula fechada, e o erro de White é igual "
         "ao de Newey-West sem defasagem.",
         "test_estat.py", "test_ols_classico_igual_a_formula_fechada"),
    ],
    "estat.ajustar_pvalores": [
        ("Bonferroni, Holm, Benjamini e Hochberg e Benjamini e Yekutieli contra a conta à mão em quatro "
         "p-valores.",
         "test_estat.py", "test_ajustes_contra_conta_a_mao"),
    ],
    "titulos.vna_lft": [
        ("O VNA é igual ao publicado nos negócios do Selic.",
         "test_titulos.py", "test_vna_lft_e_o_oficial_do_selic"),
    ],
}
