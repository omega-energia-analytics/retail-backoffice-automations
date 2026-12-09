"""Texto do "Copiar resumo": mesmos números dos cards, sem ruído, colável no Teams."""
from datetime import datetime

import pandas as pd

import indicadores as ind
import resumo
from test_indicadores import linha

HOJE = datetime(2026, 12, 4, 9, 30)    # sexta


def base(*linhas):
    return ind.preparar(pd.DataFrame(list(linhas)))


def _nov(dist, **v):
    return linha('2026-11', dist, **v)


DF = base(
    linha('2026-10', 'A', VALOR_PAGO=200.0, VALOR_PAGO_NO_PRAZO=180.0, PCT_PAGO_NO_PRAZO=90.0, QTD_UCS_ATIVAS=10.0),
    _nov('A', VALOR_PAGO=250.0, VALOR_PAGO_NO_PRAZO=237.5, PCT_PAGO_NO_PRAZO=95.0, QTD_UCS_ATIVAS=10.0,
         QTD_FATURAS_PAGAS=1234.0, VALOR_PENDENTE_DE_PAGAMENTO=0.0, QTD_FATURAS_NAO_CAPTURADAS=3.0),
    _nov('B', VALOR_PAGO=100.0, VALOR_PAGO_NO_PRAZO=100.0, PCT_PAGO_NO_PRAZO=100.0, QTD_UCS_ATIVAS=5.0,
         QTD_FATURAS_PAGAS=10.0, VALOR_PENDENTE_DE_PAGAMENTO=1234.5, QTD_FATURAS_NAO_CAPTURADAS=7.0),
    _nov('C', VALOR_PAGO=50.0, VALOR_PAGO_NO_PRAZO=40.0, PCT_PAGO_NO_PRAZO=80.0, QTD_UCS_ATIVAS=2.0,
         VALOR_PENDENTE_DE_PAGAMENTO=10.0),
    linha('2026-12', 'A', VALOR_PAGO=1.0, VALOR_PAGO_NO_PRAZO=1.0, PCT_PAGO_NO_PRAZO=100.0),
)


def test_cabecalho_e_cards_com_os_mesmos_numeros_do_painel():
    t = resumo.texto_resumo(DF, '2026-11', ['A'], base_em='2026-12-04T08:15:00', hoje=HOJE)
    assert t.splitlines()[:3] == ['📊 Monitor de Faturas — sexta, 04/12/2026', 'Novembro/2026 · A',
                                  'Base consultada em 04/12 08:15']
    # variação colada no valor principal; secundário depois, com o rótulo do card
    assert '• Pago às distribuidoras: R$ 250,00 (▲ 25,0% vs out/2026) · 1.234 faturas pagas' in t
    assert '• Pago no prazo: 95,00% (▲ 5,00 p.p. vs out/2026) · R$ 237,50 pagos no prazo' in t


def test_sem_dado_e_reservada_nao_aparecem_nem_o_grupo_vazio():
    t = resumo.texto_resumo(DF, '2026-11', ['A'], hoje=HOJE)
    assert 'Multa' not in t                # nulo na fonte: não vira "R$ 0,00"
    assert 'Ticket médio' not in t and 'Energia disponível' not in t
    assert 'Energia' not in t.splitlines()  # grupo sem nenhuma linha some com o título


def test_mes_em_aberto_avisa_e_nao_compara():
    t = resumo.texto_resumo(DF, '2026-12', None, hoje=HOJE)
    assert 'Mês corrente' in t
    assert 'vs nov/2026' not in t


def test_destaques_so_com_duas_ou_mais_e_sem_os_perfeitos():
    todas = resumo.texto_resumo(DF, '2026-11', None, hoje=HOJE)
    assert '• Menor % pago no prazo: C 80,00% · A 95,00%' in todas          # B (100%) fica fora
    assert '• Maior pendente de pagamento: B R$ 1.234,50 · C R$ 10,00' in todas   # A (0) fica fora
    assert '• Mais faturas não capturadas: B 7 · A 3' in todas
    assert 'Mais cadastro divergente' not in todas                          # ninguém tem: sem linha
    duas = resumo.texto_resumo(DF, '2026-11', ['A', 'B'], hoje=HOJE)
    assert 'Novembro/2026 · A, B' in duas and '• Menor % pago no prazo: A 95,00%' in duas
    assert '🔎 Por distribuidora (as 2 que mais pedem atenção)' in duas    # não promete 3 com 2
    assert 'C 80' not in duas                                               # só as escolhidas
    assert 'Por distribuidora' not in resumo.texto_resumo(DF, '2026-11', ['A'], hoje=HOJE)


def test_escolhida_sem_linha_no_mes_e_avisada():
    t = resumo.texto_resumo(DF, '2026-11', ['A', 'Z'], hoje=HOJE)
    assert '⚠️ Sem linha na view neste mês (fora do total): Z' in t
    vazio = resumo.texto_resumo(DF, '2026-11', ['Z'], hoje=HOJE)
    assert vazio.endswith('Sem dado na view para este mês e recorte.')


def test_formato_brasileiro_sem_locale():
    assert resumo.fmt(6914396.36, 'brl') == 'R$ 6.914.396,36'
    assert resumo.fmt(-12.5, 'brl') == '-R$ 12,50'
    assert resumo.fmt(0.4251, 'brl_kwh') == 'R$ 0,425/kWh'
    assert resumo.fmt(98.74, 'pct') == '98,74%'
    assert resumo.fmt(17241, 'qtd') == '17.241'
    assert resumo.fmt(1500.4, 'kwh') == '1.500 kWh'


def test_resumo_leva_o_tipo_no_cabecalho_e_recorta_pelos_mesmos_numeros_do_painel():
    df = base(
        _nov('A', TIPO_PESSOA='PF', VALOR_PAGO=100.0, QTD_FATURAS_PAGAS=4.0),
        _nov('A', TIPO_PESSOA='PJ', VALOR_PAGO=900.0, QTD_FATURAS_PAGAS=6.0),
    )
    t = resumo.texto_resumo(df, '2026-11', None, hoje=HOJE, tipo='PF')
    assert t.splitlines()[1] == 'Novembro/2026 · Todas as distribuidoras · PF'
    assert '• Pago às distribuidoras: R$ 100,00 · 4 faturas pagas' in t
    assert 'PF' not in resumo.texto_resumo(df, '2026-11', None, hoje=HOJE).splitlines()[1]


def test_card_de_compensacao_leva_ticket_consumo_e_pct_na_mesma_linha():
    df = base(_nov('A', QTD_FATURAS_PAGAS_COM_COMPENSACAO=2.0, VALOR_PAGO_COM_COMPENSACAO=600.0,
                   KWH_CONSUMO_PAGAS_COM_COMPENSACAO=2000.0, QTD_FATURAS_PAGAS_COM_COMPENSACAO_COM_CONSUMO=2.0,
                   KWH_ENERGIA_FATURADA=1000.0, KWH_ENERGIA_FATURADA_PAGAS_COM_COMPENSACAO=750.0))
    t = resumo.texto_resumo(df, '2026-11', None, hoje=HOJE)
    assert ('• Pagas com compensação: 2 · R$ 600,00 pagos · R$ 300,00 ticket médio · '
            '1.000 kWh de consumo por fatura · 75,00% da energia faturada') in t
