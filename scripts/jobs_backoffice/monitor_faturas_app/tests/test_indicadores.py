"""Regras de junção do Monitor de Faturas (indicadores.py), sem Snowflake.

As linhas imitam a V_MONITOR_FATURAS: uma por mês + distribuidora, percentuais já calculados
por linha e nulos onde a fonte não tem dado."""
import re
from datetime import date

import pandas as pd
import pytest

import fonte
import indicadores as ind

HOJE = date(2026, 12, 4)


def linha(mes, dist, **valores):
    base = {c: None for c in ind.COLUNAS}
    base.update(MES_REFERENCIA=date(int(mes[:4]), int(mes[5:]), 1), DISTRIBUIDORA=dist)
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


def test_ticket_medio_so_vale_para_uma_linha():
    um = base(linha('2026-11', 'A', VALOR_TICKET_MEDIO_FATURAS=150.0))
    dois = base(linha('2026-11', 'A', VALOR_TICKET_MEDIO_FATURAS=150.0),
                linha('2026-11', 'B', VALOR_TICKET_MEDIO_FATURAS=90.0))
    assert ind.agregar(um)['VALOR_TICKET_MEDIO_FATURAS'] == 150.0
    assert ind.agregar(dois)['VALOR_TICKET_MEDIO_FATURAS'] is None   # média não soma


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


# --- catálogo x SQL ----------------------------------------------------------------------------------
def _colunas_da_sql():
    sql = re.sub(r'--[^\n]*', '', fonte.ler_sql())
    corpo = re.search(r'SELECT(.*?)\bFROM\b', sql, flags=re.IGNORECASE | re.DOTALL).group(1)
    return [c.strip().upper() for c in corpo.split(',') if c.strip()]


def test_catalogo_cobre_a_sql():
    """Coluna nova na SQL sem rótulo, ou rótulo de coluna que a SQL não traz: os dois quebram aqui,
    em vez de virar card vazio ou coluna esquecida."""
    da_sql = set(_colunas_da_sql()) - set(ind.CHAVES)
    assert da_sql == set(ind.COLUNAS)


def test_toda_coluna_aparece_em_algum_card():
    nos_cards = {c['col'] for c in ind.CARDS} | {c['sub'] for c in ind.CARDS if c['sub']}
    assert nos_cards == set(ind.COLUNAS)
    assert {c['grupo'] for c in ind.CARDS} <= {g['id'] for g in ind.GRUPOS}


def test_fonte_e_lida_do_proprio_sql():
    assert fonte.nome_fonte() == 'RETAIL_PROD.BACKOFFICE.V_MONITOR_FATURAS'
    assert fonte.nome_fonte('-- FROM x.y.z\nselect 1 from retail_prod.backoffice.v') == 'RETAIL_PROD.BACKOFFICE.V'
