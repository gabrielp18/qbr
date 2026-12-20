"""O número publicado que cada função refaz, com o teste que confere.

Cada chave é ``modulo.nome`` (ou ``modulo.Classe``), e cada item é o texto em HTML, o arquivo de
teste e o nome do teste. Só entra aqui o que um teste do repositório confere de fato.
"""

ARTIGO_CDI = "https://gabrielppires.com/artigos/percentual-do-cdi-contra-cdi-mais/"
ARTIGO_MEDIA = "https://gabrielppires.com/artigos/cdi-volta-a-media-e-o-preco-da-ltn/"
ARTIGO_PREVIC = "https://gabrielppires.com/artigos/regua-da-previc-sobe-em-2027/"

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
    "titulos.vna_lft": [
        ("O VNA é igual ao publicado nos negócios do Selic.",
         "test_titulos.py", "test_vna_lft_e_o_oficial_do_selic"),
    ],
}
