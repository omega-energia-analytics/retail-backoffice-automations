"""Regras de junção do Monitor de Faturas (indicadores.py), sem Snowflake.

As linhas imitam a V_MONITOR_FATURAS: uma por mês + distribuidora + tipo de pessoa, percentuais já
calculados por linha e nulos onde a fonte não tem dado."""
import re
from datetime import date

import pandas as pd
import pytest

import fonte
import indicadores as ind

HOJE = date(2026, 12, 4)


def linha(mes, dist, **valores):
    base = {c: None for c in ind.LIDAS}
    base.update(MES_REFERENCIA=date(int(mes[:4]), int(mes[5:]), 1), DISTRIBUIDORA=dist, TIPO_PESSOA='PJ')
    base.update(valores)
    return base


def base(*linhas):
    return ind.preparar(pd.DataFrame(list(linhas)))


# --- percentual: recalculado, nunca média -----------------------------------------------------
def test_pct_do_total_e_ponderado_pelo_valor_pago_nao_media():
    df = base(
        linha('2026-11', 'A', VALOR_PAGO=1_000.0, VALOR_PAGO_NO_PRAZO=980.0, PCT_PAGO_NO_PRAZO=98.0),
        linha('2026-11', 'B', VALOR_PAGO=1_000_000.0, VALOR_PAGO_NO_PRAZO=500_000.0, PCT_PAGO_NO_PRAZO=50.0),
    )
    total = ind.agregar(df)
    # média dos % daria 74,00; o certo é (980 + 500.000) / 1.001.000
    assert total['PCT_PAGO_NO_PRAZO'] == 50.05
    assert total['VALOR_PAGO'] == 1_001_000.0


def test_pct_nulo_quando_nada_foi_pago():
    df = base(linha('2026-11', 'A', VALOR_PAGO=0.0, VALOR_PAGO_NO_PRAZO=0.0, PCT_PAGO_NO_PRAZO=None))
    assert ind.agregar(df)['PCT_PAGO_NO_PRAZO'] is None


def test_pct_de_uma_linha_reproduz_a_view_inclusive_no_empate():
    # 25 de 32 UCs = 78,125%: a view (ROUND do Snowflake) publica 78,13; round() do Python daria 78,12
    df = base(linha('2024-05', 'EQUATORIAL PA', QTD_UCS_ATIVAS=32.0, QTD_UCS_FATURADAS=25.0, PCT_FATURADO=78.13))
    assert ind.agregar(df)['PCT_FATURADO'] == 78.13


def test_pct_faturado_do_total_usa_as_ucs_e_ignora_linha_sem_os_dois_lados():
    df = base(
        linha('2026-11', 'A', QTD_UCS_ATIVAS=100.0, QTD_UCS_FATURADAS=90.0, PCT_FATURADO=90.0),
        linha('2026-11', 'B', QTD_UCS_ATIVAS=300.0, QTD_UCS_FATURADAS=150.0, PCT_FATURADO=50.0),
        linha('2026-11', 'C', QTD_UCS_ATIVAS=50.0),                         # sem fatura Serena: fora
        linha('2026-11', 'D', QTD_UCS_FATURADAS=0.0),                       # sem par no SIGMA: fora
    )
    total = ind.agregar(df)
    assert total['QTD_UCS_FATURADAS'] == 240
    assert total['PCT_FATURADO'] == 60.0            # 240 / 400, não 240 / 450 nem média 70
    assert total['QTD_UCS_ATIVAS'] == 450           # a soma de UCs continua com todas


def test_coluna_que_a_view_nao_trouxe_fica_nula_e_nao_e_inventada():
    # view antiga, sem QTD_UCS_FATURADAS: o total do % fica "sem dado", nunca reconstruído do %
    sem = {k: v for k, v in linha('2026-11', 'A', QTD_UCS_ATIVAS=10.0, PCT_FATURADO=40.0).items()
           if k != 'QTD_UCS_FATURADAS'}
    df = ind.preparar(pd.DataFrame([sem]))
    assert df['QTD_UCS_FATURADAS'].isna().all()
    assert ind.agregar(df)['PCT_FATURADO'] is None


# --- nulo x zero ---------------------------------------------------------------------------------
def test_soma_tudo_nulo_continua_nulo_e_zero_continua_zero():
    df = base(
        linha('2026-11', 'A', VALOR_MULTA_POR_ATRASO=None, QTD_FATURAS_CADASTRO_DIVERGENTE=0.0),
        linha('2026-11', 'B', VALOR_MULTA_POR_ATRASO=None, QTD_FATURAS_CADASTRO_DIVERGENTE=0.0),
    )
    total = ind.agregar(df)
    assert total['VALOR_MULTA_POR_ATRASO'] is None           # fonte sem dado: não vira 0
    assert total['QTD_FATURAS_CADASTRO_DIVERGENTE'] == 0.0   # tem dado, nada na condição


def test_soma_ignora_nulo_quando_alguma_linha_tem_dado():
    df = base(linha('2026-11', 'A', VALOR_MULTA_POR_ATRASO=10.5),
              linha('2026-11', 'B', VALOR_MULTA_POR_ATRASO=None))
    assert ind.agregar(df)['VALOR_MULTA_POR_ATRASO'] == 10.5


def test_recorte_vazio_e_tudo_nulo():
    df = base(linha('2026-11', 'A', VALOR_PAGO=1.0))
    assert all(v is None for v in ind.agregar(df.iloc[0:0]).values())


# --- derivadas: razão de somas, nunca média de médias ----------------------------------------------------
def test_ticket_medio_do_total_e_soma_de_valor_sobre_soma_de_faturas_nao_media_de_medias():
    df = base(
        linha('2026-11', 'A', VALOR_PAGO_COM_COMPENSACAO=10.0, QTD_FATURAS_PAGAS_COM_COMPENSACAO=1.0,
              VALOR_PAGO_SEM_COMPENSACAO=500.0, QTD_FATURAS_PAGAS_SEM_COMPENSACAO=1.0),
        linha('2026-11', 'B', VALOR_PAGO_COM_COMPENSACAO=1000.0, QTD_FATURAS_PAGAS_COM_COMPENSACAO=9.0,
              VALOR_PAGO_SEM_COMPENSACAO=100.0, QTD_FATURAS_PAGAS_SEM_COMPENSACAO=9.0),
    )
    t = ind.agregar(df)
    assert t['VALOR_TICKET_MEDIO_COM_COMPENSACAO'] == 101.0     # 1010 / 10; média de 10 e 111,11 daria 60,56
    assert t['VALOR_TICKET_MEDIO_SEM_COMPENSACAO'] == 60.0      # 600 / 10; média de 500 e 11,11 daria 255,56
    # uma linha só reproduz a conta da própria linha
    assert ind.agregar(df.iloc[:1])['VALOR_TICKET_MEDIO_COM_COMPENSACAO'] == 10.0


def test_consumo_medio_usa_a_base_so_das_faturas_com_consumo():
    # 10 faturas sem compensação, mas só 4 com consumo: o kWh por fatura divide por 4, não por 10
    df = base(linha('2026-11', 'A', QTD_FATURAS_PAGAS_SEM_COMPENSACAO=10.0,
                    KWH_CONSUMO_PAGAS_SEM_COMPENSACAO=2000.0, QTD_FATURAS_PAGAS_SEM_COMPENSACAO_COM_CONSUMO=4.0))
    assert ind.agregar(df)['KWH_CONSUMO_MEDIO_SEM_COMPENSACAO'] == 500.0


def test_pct_da_energia_faturada_e_kwh_das_pagas_sobre_o_faturado_total():
    df = base(
        linha('2026-11', 'A', KWH_ENERGIA_FATURADA=1000.0, KWH_ENERGIA_FATURADA_PAGAS_COM_COMPENSACAO=750.0,
              KWH_ENERGIA_FATURADA_PAGAS_SEM_COMPENSACAO=150.0),
        linha('2026-11', 'B', KWH_ENERGIA_FATURADA=1000.0, KWH_ENERGIA_FATURADA_PAGAS_COM_COMPENSACAO=250.0,
              KWH_ENERGIA_FATURADA_PAGAS_SEM_COMPENSACAO=50.0),
    )
    t = ind.agregar(df)
    assert t['PCT_ENERGIA_FATURADA_PAGAS_COM_COMPENSACAO'] == 50.0    # 1000 / 2000
    assert t['PCT_ENERGIA_FATURADA_PAGAS_SEM_COMPENSACAO'] == 10.0    # 200 / 2000
    assert t['KWH_ENERGIA_FATURADA'] == 2000.0


def test_derivada_sem_denominador_ou_sem_dado_e_nula_nao_zero():
    df = base(linha('2026-11', 'A', VALOR_PAGO_COM_COMPENSACAO=None, QTD_FATURAS_PAGAS_COM_COMPENSACAO=0.0,
                    KWH_ENERGIA_FATURADA=0.0, KWH_ENERGIA_FATURADA_PAGAS_COM_COMPENSACAO=0.0))
    t = ind.agregar(df)
    assert t['VALOR_TICKET_MEDIO_COM_COMPENSACAO'] is None             # lado vazio: valor nulo
    assert t['PCT_ENERGIA_FATURADA_PAGAS_COM_COMPENSACAO'] is None     # 0 ÷ 0
    assert t['KWH_CONSUMO_MEDIO_COM_COMPENSACAO'] is None              # nenhuma fatura com consumo


def test_derivada_ignora_linha_sem_os_dois_lados():
    df = base(
        linha('2026-11', 'A', VALOR_PAGO_COM_COMPENSACAO=300.0, QTD_FATURAS_PAGAS_COM_COMPENSACAO=3.0),
        linha('2026-11', 'B', QTD_FATURAS_PAGAS_COM_COMPENSACAO=7.0),          # sem valor: fora da razão
    )
    assert ind.agregar(df)['VALOR_TICKET_MEDIO_COM_COMPENSACAO'] == 100.0     # 300 / 3, não 300 / 10


# --- tipo de pessoa (PF/PJ) -----------------------------------------------------------------------------
def _base_tipos():
    return base(
        linha('2026-11', 'A', TIPO_PESSOA='PF', VALOR_PAGO=100.0, VALOR_PAGO_NO_PRAZO=100.0, QTD_UCS_ATIVAS=10.0),
        linha('2026-11', 'A', TIPO_PESSOA='PJ', VALOR_PAGO=900.0, VALOR_PAGO_NO_PRAZO=450.0, QTD_UCS_ATIVAS=5.0),
        linha('2026-11', 'A', TIPO_PESSOA='NAO IDENTIFICADO', VALOR_PAGO=10.0, VALOR_PAGO_NO_PRAZO=10.0, QTD_UCS_ATIVAS=1.0),
        linha('2026-11', 'B', TIPO_PESSOA='PF', VALOR_PAGO=50.0, VALOR_PAGO_NO_PRAZO=50.0, QTD_UCS_ATIVAS=2.0),
        linha('2026-10', 'A', TIPO_PESSOA='PF', VALOR_PAGO=40.0, VALOR_PAGO_NO_PRAZO=40.0, QTD_UCS_ATIVAS=9.0),
    )


def test_sem_filtro_de_tipo_soma_os_tipos_inclusive_nao_identificado():
    p = ind.painel(_base_tipos(), '2026-11', None, HOJE)
    assert p['valores']['VALOR_PAGO'] == 1060.0 and p['valores']['QTD_UCS_ATIVAS'] == 18.0
    assert p['valores']['PCT_PAGO_NO_PRAZO'] == 57.55          # 610 / 1060, não a média dos % das linhas
    assert p['tipo'] is None
    for vazio in ('', 'todos', None):
        assert ind.painel(_base_tipos(), '2026-11', None, HOJE, tipo=vazio)['valores']['VALOR_PAGO'] == 1060.0


def test_filtro_de_tipo_recorta_e_pf_mais_pj_nao_inclui_nao_identificado():
    df = _base_tipos()
    pf = ind.painel(df, '2026-11', None, HOJE, tipo='PF')['valores']
    pj = ind.painel(df, '2026-11', None, HOJE, tipo='pj')['valores']       # caixa não importa
    assert (pf['VALOR_PAGO'], pj['VALOR_PAGO']) == (150.0, 900.0)
    assert pj['PCT_PAGO_NO_PRAZO'] == 50.0
    assert pf['VALOR_PAGO'] + pj['VALOR_PAGO'] == 1050.0                    # os R$ 10 sem tipo só estão em Todos


def test_filtro_de_tipo_combina_com_distribuidora_e_vale_na_variacao_e_na_serie():
    df = _base_tipos()
    p = ind.painel(df, '2026-11', ['A'], HOJE, n_serie=2, tipo='PF')
    assert p['valores']['VALOR_PAGO'] == 100.0
    assert p['variacao']['VALOR_PAGO'] == {'abs': 60.0, 'rel': 150.0}      # contra out/2026 PF (40)
    assert p['series']['VALOR_PAGO'] == [40.0, 100.0]
    sem = ind.painel(df, '2026-11', ['B'], HOJE, tipo='PJ')                # B só tem PF
    assert sem['linhas_no_mes'] == 0 and sem['distribuidoras_sem_linha'] == ['B']


def test_por_distribuidora_mes_a_mes_e_evolucao_respeitam_o_tipo():
    df = _base_tipos()
    d = ind.por_distribuidora(df, '2026-11', HOJE, tipo='PF')
    assert [(l['DISTRIBUIDORA'], l['VALOR_PAGO']) for l in d['linhas']] == [('A', 100.0), ('B', 50.0)]
    assert d['total']['VALOR_PAGO'] == 150.0 and d['tipo'] == 'PF'
    mm = ind.mes_a_mes(df, None, '2026-11', 12, HOJE, tipo='PF')
    assert [l['VALOR_PAGO'] for l in mm['linhas']] == [40.0, 150.0]
    e = ind.evolucao(df, 'PCT_PAGO_NO_PRAZO', ['A'], '2026-11', 12, HOJE, tipo='PJ')
    assert e['valores'] == [None, 50.0] and e['referencia'] == [None, 50.0]   # a referência é do mesmo tipo


def test_tipo_invalido_e_erro_e_view_sem_a_coluna_cai_em_nao_identificado():
    with pytest.raises(ValueError):
        ind.painel(_base_tipos(), '2026-11', None, HOJE, tipo='XX')
    sem = {k: v for k, v in linha('2026-11', 'A', VALOR_PAGO=1.0).items() if k != 'TIPO_PESSOA'}
    df = ind.preparar(pd.DataFrame([sem]))
    assert df['TIPO_PESSOA'].tolist() == ['NAO IDENTIFICADO']
    assert ind.painel(df, '2026-11', None, HOJE)['valores']['VALOR_PAGO'] == 1.0          # Todos: entra
    assert ind.painel(df, '2026-11', None, HOJE, tipo='PF')['valores']['VALOR_PAGO'] is None   # PF: não


# --- meses ---------------------------------------------------------------------------------------
def test_meses_marcam_corrente_e_futuro_e_vem_do_mais_recente():
    df = base(linha('2026-10', 'A'), linha('2026-12', 'A'), linha('2027-01', 'A'), linha('2026-11', 'A'))
    meses = ind.listar_meses(df, HOJE)
    assert [m['mes'] for m in meses] == ['2027-01', '2026-12', '2026-11', '2026-10']
    assert [m['situacao'] for m in meses] == ['futuro', 'em aberto', 'passado', 'passado']
    assert meses[0]['rotulo'] == 'jan/2027'


def test_mes_padrao_e_o_anterior_ao_corrente():
    df = base(linha('2026-10', 'A'), linha('2026-11', 'A'), linha('2026-12', 'A'), linha('2027-01', 'A'))
    assert ind.mes_padrao(df, HOJE) == '2026-11'


def test_mes_padrao_sem_o_anterior_pega_o_ultimo_disponivel_antes_dele():
    df = base(linha('2026-09', 'A'), linha('2026-12', 'A'))
    assert ind.mes_padrao(df, HOJE) == '2026-09'
    so_futuro = base(linha('2027-02', 'A'))
    assert ind.mes_padrao(so_futuro, HOJE) == '2027-02'


def test_aritmetica_de_mes_vira_o_ano():
    assert ind.mes_anterior('2026-01') == '2025-12'
    assert ind.mes_somar('2026-11', 3) == '2027-02'
    assert ind.meses_entre('2026-11', '2027-02') == ['2026-11', '2026-12', '2027-01', '2027-02']


# --- painel ----------------------------------------------------------------------------------------
def test_painel_variacao_em_pp_para_pct_e_relativa_para_valor():
    df = base(
        linha('2026-10', 'A', VALOR_PAGO=200.0, VALOR_PAGO_NO_PRAZO=180.0, PCT_PAGO_NO_PRAZO=90.0),
        linha('2026-11', 'A', VALOR_PAGO=250.0, VALOR_PAGO_NO_PRAZO=237.5, PCT_PAGO_NO_PRAZO=95.0),
    )
    p = ind.painel(df, '2026-11', None, HOJE)
    assert p['variacao']['PCT_PAGO_NO_PRAZO'] == {'abs': 5.0, 'rel': None}
    assert p['variacao']['VALOR_PAGO'] == {'abs': 50.0, 'rel': 25.0}
    assert p['rotulo_anterior'] == 'out/2026'


def test_painel_sem_mes_anterior_nao_inventa_variacao():
    df = base(linha('2026-11', 'A', VALOR_PAGO=250.0))
    assert ind.painel(df, '2026-11', None, HOJE)['variacao']['VALOR_PAGO'] is None


def test_painel_serie_tem_buraco_no_mes_sem_linha_e_termina_no_mes_escolhido():
    df = base(linha('2026-08', 'A', VALOR_PAGO=1.0), linha('2026-10', 'A', VALOR_PAGO=3.0),
              linha('2026-11', 'A', VALOR_PAGO=4.0))
    p = ind.painel(df, '2026-11', None, HOJE, n_serie=4)
    assert p['serie_meses'] == ['2026-08', '2026-09', '2026-10', '2026-11']
    assert p['series']['VALOR_PAGO'] == [1.0, None, 3.0, 4.0]


def test_painel_recorta_distribuidora_e_conta_linhas_no_mes():
    df = base(linha('2026-11', 'A', VALOR_PAGO=10.0), linha('2026-11', 'B', VALOR_PAGO=5.0),
              linha('2026-10', 'C', VALOR_PAGO=7.0))
    assert ind.painel(df, '2026-11', ['B'], HOJE)['valores']['VALOR_PAGO'] == 5.0
    assert ind.painel(df, '2026-11', 'B', HOJE)['valores']['VALOR_PAGO'] == 5.0     # str também
    assert ind.painel(df, '2026-11', [], HOJE)['valores']['VALOR_PAGO'] == 15.0     # vazio = todas
    sem = ind.painel(df, '2026-11', ['C'], HOJE)
    assert sem['linhas_no_mes'] == 0 and sem['valores']['VALOR_PAGO'] is None


def test_painel_com_varias_distribuidoras_soma_e_diz_quem_ficou_de_fora():
    df = base(linha('2026-11', 'A', VALOR_PAGO=10.0), linha('2026-11', 'B', VALOR_PAGO=5.0),
              linha('2026-11', 'C', VALOR_PAGO=1.0), linha('2026-10', 'D', VALOR_PAGO=7.0))
    p = ind.painel(df, '2026-11', ['A', 'B', 'D'], HOJE)
    assert p['valores']['VALOR_PAGO'] == 15.0          # C não foi escolhida; D não tem linha no mês
    assert p['linhas_no_mes'] == 2
    assert p['distribuidoras_sem_linha'] == ['D']
    assert ind.painel(df, '2026-11', [], HOJE)['distribuidoras_sem_linha'] == []


# --- por distribuidora e evolução ---------------------------------------------------------------------
def test_por_distribuidora_total_segue_as_mesmas_regras():
    df = base(
        linha('2026-11', 'B', VALOR_PAGO=100.0, VALOR_PAGO_NO_PRAZO=100.0, PCT_PAGO_NO_PRAZO=100.0),
        linha('2026-11', 'A', VALOR_PAGO=300.0, VALOR_PAGO_NO_PRAZO=150.0, PCT_PAGO_NO_PRAZO=50.0),
        linha('2026-10', 'A', VALOR_PAGO=999.0),
    )
    d = ind.por_distribuidora(df, '2026-11', HOJE)
    assert [l['DISTRIBUIDORA'] for l in d['linhas']] == ['A', 'B']
    assert d['total']['VALOR_PAGO'] == 400.0
    assert d['total']['PCT_PAGO_NO_PRAZO'] == 62.5          # 250 / 400, não (100 + 50) / 2


def test_evolucao_referencia_so_para_pct_com_distribuidora_escolhida():
    df = base(
        linha('2026-10', 'A', VALOR_PAGO=100.0, VALOR_PAGO_NO_PRAZO=50.0),
        linha('2026-10', 'B', VALOR_PAGO=100.0, VALOR_PAGO_NO_PRAZO=100.0),
        linha('2026-11', 'A', VALOR_PAGO=100.0, VALOR_PAGO_NO_PRAZO=100.0),
        linha('2026-11', 'B', VALOR_PAGO=100.0, VALOR_PAGO_NO_PRAZO=100.0),
    )
    e = ind.evolucao(df, 'PCT_PAGO_NO_PRAZO', ['A'], '2026-11', 12, HOJE)
    assert e['meses'] == ['2026-10', '2026-11']          # não começa antes do 1º mês da base
    assert e['valores'] == [50.0, 100.0]
    assert e['referencia'] == [75.0, 100.0]
    assert ind.evolucao(df, 'VALOR_PAGO', ['A'], '2026-11', 12, HOJE)['referencia'] is None
    assert ind.evolucao(df, 'PCT_PAGO_NO_PRAZO', [], '2026-11', 12, HOJE)['referencia'] is None


def test_mes_a_mes_traz_todas_as_colunas_e_buraco_no_mes_sem_linha():
    df = base(
        linha('2026-09', 'A', VALOR_PAGO=1.0, QTD_UCS_ATIVAS=10.0, QTD_UCS_FATURADAS=5.0, PCT_FATURADO=50.0),
        linha('2026-11', 'A', VALOR_PAGO=3.0),
        linha('2026-11', 'B', VALOR_PAGO=4.0),
    )
    mm = ind.mes_a_mes(df, None, '2026-11', 12, HOJE)
    assert mm['meses'] == ['2026-09', '2026-10', '2026-11']     # não começa antes do 1º mês da base
    set_cols = set(ind.COLUNAS)
    assert all(set_cols <= set(l) for l in mm['linhas'])
    assert mm['linhas'][0]['PCT_FATURADO'] == 50.0
    out = mm['linhas'][1]
    assert out['MES'] == '2026-10' and out['ROTULO'] == 'out/2026'
    assert all(out[c] is None for c in ind.COLUNAS)              # mês sem linha: buraco, não some
    assert mm['linhas'][2]['VALOR_PAGO'] == 7.0                  # todas as distribuidoras do mês


def test_mes_a_mes_recorta_distribuidora_mantendo_a_janela_da_base():
    df = base(linha('2026-09', 'A', VALOR_PAGO=1.0), linha('2026-11', 'A', VALOR_PAGO=3.0),
              linha('2026-11', 'B', VALOR_PAGO=4.0), linha('2026-12', 'B', VALOR_PAGO=9.0))
    mm = ind.mes_a_mes(df, ['B'], '2026-12', 12, HOJE)
    assert mm['meses'] == ['2026-09', '2026-10', '2026-11', '2026-12']
    assert [l['VALOR_PAGO'] for l in mm['linhas']] == [None, None, 4.0, 9.0]
    assert [l['SITUACAO'] for l in mm['linhas']][-2:] == ['passado', 'em aberto']
    assert ind.mes_a_mes(df, ['B'], '2026-12', 2, HOJE)['meses'] == ['2026-11', '2026-12']
    assert ind.mes_a_mes(df.iloc[0:0], None, '2026-11', 12, HOJE)['linhas'] == []


def test_evolucao_janela_corta_e_tudo_vai_ao_inicio():
    df = base(*[linha(m, 'A', VALOR_PAGO=1.0) for m in ['2026-01', '2026-06', '2026-11']])
    assert ind.evolucao(df, 'VALOR_PAGO', None, '2026-11', 3, HOJE)['meses'] == ['2026-09', '2026-10', '2026-11']
    tudo = ind.evolucao(df, 'VALOR_PAGO', None, '2026-11', 0, HOJE)
    assert tudo['meses'][0] == '2026-01' and len(tudo['meses']) == 11
    with pytest.raises(ValueError):
        ind.evolucao(df, 'NAO_EXISTE', None, '2026-11', 12, HOJE)


# --- custo médio por kWh e % sobre a energia injetada (Eli, 09/12/2026) -------------------------------
def test_custo_medio_por_kwh_e_soma_de_valor_sobre_soma_de_kwh_nao_media():
    df = base(
        linha('2026-11', 'A', VALOR_PAGO_COM_CONSUMO=100.0, KWH_CONSUMO_PAGAS=1_000.0),     # R$ 0,10/kWh
        linha('2026-11', 'B', VALOR_PAGO_COM_CONSUMO=3_000.0, KWH_CONSUMO_PAGAS=6_000.0),   # R$ 0,50/kWh
        linha('2026-11', 'C', KWH_CONSUMO_PAGAS=500.0),                                     # sem valor: fora
        linha('2026-11', 'D', VALOR_PAGO_COM_CONSUMO=50.0),                                 # sem kWh: fora
    )
    # média dos dois custos daria 0,30; o certo é 3.100 / 7.000
    assert ind.agregar(df)['VALOR_CUSTO_MEDIO_KWH'] == 0.4429


def test_custo_medio_por_kwh_guarda_4_casas_e_empate_vai_para_cima():
    um = lambda valor, kwh: ind.agregar(base(linha('2026-11', 'A', VALOR_PAGO_COM_CONSUMO=valor, KWH_CONSUMO_PAGAS=kwh)))
    assert um(1.0, 3.0)['VALOR_CUSTO_MEDIO_KWH'] == 0.3333
    assert um(1.0, 16_000.0)['VALOR_CUSTO_MEDIO_KWH'] == 0.0001      # 0,0000625 -> 0,0001
    assert um(5.0, 0.0)['VALOR_CUSTO_MEDIO_KWH'] is None             # sem consumo não divide
    assert um(5.0, 8.0)['VALOR_CUSTO_MEDIO_KWH'] == 0.625


def test_variacao_do_custo_por_kwh_nao_perde_as_casas():
    df = base(linha('2026-10', 'A', VALOR_PAGO_COM_CONSUMO=420.0, KWH_CONSUMO_PAGAS=1_000.0),
              linha('2026-11', 'A', VALOR_PAGO_COM_CONSUMO=423.0, KWH_CONSUMO_PAGAS=1_000.0))
    # com 2 casas seria 0,42 -> 0,42 ("igual"); a alta real é de R$ 0,003 (0,7%)
    assert ind.painel(df, '2026-11', None, HOJE)['variacao']['VALOR_CUSTO_MEDIO_KWH'] == {'abs': 0.003, 'rel': 0.7}


def test_pct_da_injetada_faturada_e_nao_faturada_sao_razoes_de_somas():
    df = base(
        linha('2026-11', 'A', KWH_ENERGIA_INJETADA=1_000.0, KWH_ENERGIA_FATURADA=900.0, KWH_ENERGIA_NAO_FATURADA=50.0),
        linha('2026-11', 'B', KWH_ENERGIA_INJETADA=3_000.0, KWH_ENERGIA_FATURADA=2_400.0, KWH_ENERGIA_NAO_FATURADA=250.0),
        linha('2026-11', 'C', KWH_ENERGIA_FATURADA=999.0, KWH_ENERGIA_NAO_FATURADA=99.0),    # sem injetada: fora
    )
    t = ind.agregar(df)
    assert t['PCT_ENERGIA_FATURADA_SOBRE_INJETADA'] == 82.5          # 3.300 / 4.000, não média (90 e 80)
    assert t['PCT_ENERGIA_NAO_FATURADA_SOBRE_INJETADA'] == 7.5       # 300 / 4.000
    assert t['KWH_ENERGIA_NAO_FATURADA'] == 399.0                    # a soma do kWh, sim, traz todas as linhas


def test_pct_da_injetada_passa_de_100_sem_travar_e_sem_injetada_fica_nulo():
    acima = ind.agregar(base(linha('2026-10', 'A', KWH_ENERGIA_INJETADA=1_000.0, KWH_ENERGIA_FATURADA=1_036.0)))
    assert acima['PCT_ENERGIA_FATURADA_SOBRE_INJETADA'] == 103.6
    zero = ind.agregar(base(linha('2026-10', 'A', KWH_ENERGIA_INJETADA=0.0, KWH_ENERGIA_FATURADA=5.0)))
    assert zero['PCT_ENERGIA_FATURADA_SOBRE_INJETADA'] is None


def test_pct_da_injetada_respeita_o_filtro_de_tipo_de_pessoa():
    df = base(linha('2026-11', 'A', TIPO_PESSOA='PF', KWH_ENERGIA_INJETADA=100.0, KWH_ENERGIA_NAO_FATURADA=30.0),
              linha('2026-11', 'A', TIPO_PESSOA='PJ', KWH_ENERGIA_INJETADA=900.0, KWH_ENERGIA_NAO_FATURADA=100.0))
    assert ind.painel(df, '2026-11', None, HOJE, tipo='PF')['valores']['PCT_ENERGIA_NAO_FATURADA_SOBRE_INJETADA'] == 30.0
    assert ind.painel(df, '2026-11', None, HOJE)['valores']['PCT_ENERGIA_NAO_FATURADA_SOBRE_INJETADA'] == 13.0


def test_casas_so_para_razoes_conhecidas():
    assert set(ind.CASAS) <= set(ind.RAZOES)


def test_cards_do_custo_por_kwh_e_da_energia_nao_faturada():
    por_col = {c['col']: c for c in ind.CARDS}
    custo = por_col['VALOR_CUSTO_MEDIO_KWH']
    assert (custo['grupo'], custo['sub']) == ('pagamento', 'KWH_CONSUMO_PAGAS')
    grupo_pagamento = [c['col'] for c in ind.CARDS if c['grupo'] == 'pagamento']
    assert grupo_pagamento.index('VALOR_CUSTO_MEDIO_KWH') == grupo_pagamento.index('VALOR_PAGO') + 1
    assert [e['col'] for e in por_col['KWH_ENERGIA_FATURADA']['extras']] == ['PCT_ENERGIA_FATURADA_SOBRE_INJETADA']
    assert [e['col'] for e in por_col['KWH_ENERGIA_NAO_FATURADA']['extras']] == ['PCT_ENERGIA_NAO_FATURADA_SOBRE_INJETADA']
    grupo_base = [c['col'] for c in ind.CARDS if c['grupo'] == 'base']
    assert grupo_base.index('KWH_ENERGIA_NAO_FATURADA') == grupo_base.index('KWH_ENERGIA_FATURADA') + 1


# --- catálogo x SQL ----------------------------------------------------------------------------------
def _colunas_da_sql():
    sql = re.sub(r'--[^\n]*', '', fonte.ler_sql())
    corpo = re.search(r'SELECT(.*?)\bFROM\b', sql, flags=re.IGNORECASE | re.DOTALL).group(1)
    return [c.strip().upper() for c in corpo.split(',') if c.strip()]


def test_catalogo_cobre_a_sql():
    """Coluna nova na SQL sem rótulo (nem papel de apoio), ou rótulo de coluna que a SQL não traz: os
    dois quebram aqui, em vez de virar card vazio ou coluna esquecida. As DERIVADAS ficam de fora da
    SQL de propósito (o app as calcula); o tipo de pessoa é filtro, não indicador."""
    da_sql = set(_colunas_da_sql()) - set(ind.CHAVES) - {'TIPO_PESSOA'}
    assert 'TIPO_PESSOA' in _colunas_da_sql()
    assert da_sql == (set(ind.COLUNAS) - set(ind.DERIVADAS)) | set(ind.APOIO)
    assert set(ind.LIDAS) == da_sql


def test_razoes_so_usam_colunas_conhecidas_e_derivada_nao_esta_na_sql():
    lidas = set(ind.LIDAS)
    for col, (num, den, fator) in ind.RAZOES.items():
        assert col in ind.COLUNAS and num in lidas and den in lidas and fator in (1, 100)
    assert not set(ind.DERIVADAS) & set(_colunas_da_sql())
    assert not set(ind.APOIO) & set(ind.COLUNAS)


def test_toda_coluna_aparece_em_algum_card_e_apoio_em_nenhum():
    nos_cards = ({c['col'] for c in ind.CARDS} | {c['sub'] for c in ind.CARDS if c['sub']}
                 | {e['col'] for c in ind.CARDS for e in c['extras']})
    assert nos_cards == set(ind.COLUNAS)
    assert not nos_cards & set(ind.APOIO)
    assert {c['grupo'] for c in ind.CARDS} <= {g['id'] for g in ind.GRUPOS}


def test_card_de_compensacao_traz_ticket_consumo_e_pct_da_energia_faturada():
    por_col = {c['col']: c for c in ind.CARDS}
    for lado in ('COM', 'SEM'):
        extras = [e['col'] for e in por_col[f'QTD_FATURAS_PAGAS_{lado}_COMPENSACAO']['extras']]
        assert extras == [f'VALOR_TICKET_MEDIO_{lado}_COMPENSACAO', f'KWH_CONSUMO_MEDIO_{lado}_COMPENSACAO',
                          f'PCT_ENERGIA_FATURADA_PAGAS_{lado}_COMPENSACAO']
    # energia faturada ao lado da injetada, no grupo Base
    grupo_base = [c['col'] for c in ind.CARDS if c['grupo'] == 'base']
    assert grupo_base.index('KWH_ENERGIA_FATURADA') == grupo_base.index('KWH_ENERGIA_INJETADA') + 1


def test_fonte_e_lida_do_proprio_sql():
    assert fonte.nome_fonte() == 'RETAIL_PROD.BACKOFFICE.V_MONITOR_FATURAS'
    assert fonte.nome_fonte('-- FROM x.y.z\nselect 1 from retail_prod.backoffice.v') == 'RETAIL_PROD.BACKOFFICE.V'
