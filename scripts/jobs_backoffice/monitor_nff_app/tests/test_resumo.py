"""Testes do resumo.py: contagem do mês (cards do Dashboard) e texto do "Resumo do dia".

Funções puras: recebem as linhas que o monitor monta (dicts) e devolvem número / texto.
"""
from datetime import datetime

import resumo

HOJE = datetime(2026, 12, 2)   # quarta-feira


def L(acr='A-01', **kw):
    """Linha de um mês, como `monitor.montar_mes` devolve. Default = chegou no prazo, a pagar."""
    base = {
        'ACRONIMO': acr, 'Projeto': f'Usina {acr}', 'Distribuidora': 'CPFL', 'Forma Recebimento': 'FW',
        'Status': 'Chegou', 'Dias Restantes': None, 'Pago': False, 'Fatura Zerada': False,
        'NFF Cancelada': False, 'Situação Prazo': None, 'Vence Logo': False, 'Valor Fatura': None,
        'Dias Prazo': None, 'NFF': f'NF-{acr}', 'Divergência Valor': None, 'Valor Oracle': None,
        'Mês Painel': '2026-11',
    }
    base.update(kw)
    return base


# --- contar_mes ---
def test_contar_mes_status_e_pagamento():
    f = [L('A', Pago=True),
         L('B'),                                              # a pagar
         L('C', **{'Fatura Zerada': True}),
         L('D', **{'NFF Cancelada': True}),
         L('E', Status='Chegou atrasada'),
         L('F', Status='Atrasada'),
         L('G', Status='Atrasada', **{'Forma Recebimento': 'Email'}),
         L('H', Status='Pendente', **{'Dias Restantes': 2}),
         L('I', Status='Pendente', **{'Dias Restantes': 9})]
    r = resumo.contar_mes(f)
    assert r['total_projetos'] == 9
    assert (r['chegou'], r['chegou_atrasada'], r['atrasadas'], r['pendentes']) == (4, 1, 2, 2)
    assert r['atrasadas_fw'] == 1
    assert r['proximas_vencimento'] == 1
    # entre as 5 que chegaram: 1 paga, 1 zerada, 1 cancelada -> sobram 2 a pagar (B e E)
    assert (r['pagas'], r['zeradas'], r['canceladas'], r['nao_pagas']) == (1, 1, 1, 2)


def test_contar_mes_vencidas_e_valor():
    f = [L('A', **{'Situação Prazo': 'Vencida', 'Valor Fatura': 100.5}),
         L('B', **{'Situação Prazo': 'Vencida', 'Valor Fatura': None}),   # sem valor: conta, não soma
         L('C', **{'Situação Prazo': 'Em dia', 'Vence Logo': True, 'Valor Fatura': 40.0}),
         L('D', **{'Situação Prazo': 'Paga no prazo', 'Valor Fatura': 999.0})]
    r = resumo.contar_mes(f)
    assert (r['vencidas'], r['vencidas_valor']) == (2, 100.5)
    assert (r['vence_logo'], r['vence_logo_valor']) == (1, 40.0)


def test_contar_mes_vazio_nao_quebra():
    r = resumo.contar_mes([])
    assert r['total_projetos'] == 0 and r['nao_pagas'] == 0 and r['vencidas_valor'] == 0


# --- formatação ---
def test_brl_formata_sem_depender_do_locale():
    assert resumo._brl(1234.5) == 'R$ 1.234,50'
    assert resumo._brl(0) == 'R$ 0,00'
    assert resumo._brl(-100) == '-R$ 100,00'
    assert resumo._brl(None) == 'valor n/d'


def test_quando_formata_iso_e_tolera_lixo():
    assert resumo._quando('2026-12-02T08:50:00') == '02/12 08:50'
    assert resumo._quando(None) == '' and resumo._quando('lixo') == ''


# --- texto ---
def _texto(mes_linhas, em_aberto=(), **kw):
    return resumo.texto_resumo(resumo.contar_mes(mes_linhas), mes_linhas, list(em_aberto),
                               2026, 12, hoje=HOJE, **kw)


def test_texto_cabecalho_dia_da_semana_e_frescor():
    t = _texto([L()], base_em='2026-12-02T09:05:00', carga_fw='2026-12-02T04:12:00')
    assert t.splitlines()[0] == '📊 Monitor NFF — quarta, 02/12/2026'
    assert 'Base consultada em 02/12 09:05 · FattureWeb no Snowflake até 02/12 04:12' in t
    assert 'Dezembro/2026 — 1 usina' in t


def test_texto_sem_frescor_nao_inventa_linha():
    assert 'Base consultada' not in _texto([L()])


def test_texto_sem_pendencia_diz_que_esta_tudo_certo():
    t = _texto([L(Pago=True)])
    assert '✅ Sem vencidas' in t
    assert '🔴' not in t and '🟡' not in t and '📭' not in t and '⚠️' not in t


def test_texto_vencidas_e_a_vencer_com_valor_e_prazo():
    ea = [L('A', **{'Situação Prazo': 'Vencida', 'Dias Prazo': -24, 'Valor Fatura': 1000.5,
                    'Mês Painel': '2026-10', 'NFF': '123'}),
          L('B', **{'Situação Prazo': 'Em dia', 'Dias Prazo': 0, 'Vence Logo': True, 'Valor Fatura': 500.0}),
          L('C', **{'Situação Prazo': 'Em dia', 'Dias Prazo': 2, 'Vence Logo': True, 'Valor Fatura': None})]
    t = _texto([L()], ea, meses_janela=3)
    assert '🔴 Vencidas — 1 (R$ 1.000,50), últimos 3 meses' in t
    assert '• A · NF 123 · R$ 1.000,50 · 24 d de atraso · chegou em 10/2026' in t
    assert '🟡 Vencem em até 2 dias — 2 (R$ 500,00)' in t
    assert 'vence hoje' in t and 'vence em 2 d' in t
    assert 'valor n/d' in t                       # fatura sem valor não quebra nem vira R$ 0,00
    assert '✅' not in t


def test_texto_limita_linhas_por_secao():
    ea = [L(f'U-{i:02d}', **{'Situação Prazo': 'Vencida', 'Dias Prazo': -i - 1, 'Valor Fatura': 10.0})
          for i in range(14)]
    t = _texto([L()], ea, max_linhas=10)
    assert t.count('• U-') == 10
    assert '• … e mais 4 (veja o app)' in t
    assert '🔴 Vencidas — 14' in t              # o título conta todas, mesmo mostrando 10


def test_texto_nao_chegou_agrupa_por_distribuidora_do_maior_para_o_menor():
    f = [L('A', Status='Atrasada', Distribuidora='Enel'),
         L('B', Status='Atrasada', Distribuidora='CPFL'),
         L('C', Status='Atrasada', Distribuidora='CPFL'),
         L('D', Status='Pendente')]                              # pendente não é atrasada
    t = _texto(f)
    assert '📭 Ainda não chegaram (atrasadas) — 3' in t
    linhas = [l for l in t.splitlines() if l.startswith('• CPFL') or l.startswith('• Enel')]
    assert linhas == ['• CPFL (2): B, C', '• Enel (1): A']


def test_texto_divergencia_de_valor_ignora_centavo_de_arredondamento():
    f = [L('A', **{'Divergência Valor': 100.0, 'Valor Oracle': 1900.0}),
         L('B', **{'Divergência Valor': 0.004, 'Valor Oracle': 50.0}),
         L('C', **{'Divergência Valor': None})]
    t = _texto(f)
    assert '⚠️ Valor diferente entre FattureWeb e Oracle — 1' in t
    assert '• A · NF NF-A · diferença R$ 100,00 (Oracle R$ 1.900,00)' in t


def test_texto_mudancas_so_aparecem_quando_ha_comparacao():
    assert '🔄' not in _texto([L()], mudancas=None)
    assert '🔄' not in _texto([L()], mudancas={'desde': None})
    m = {'desde': '2026-12-02T08:50:00', 'chegaram': 4, 'pagas': 1, 'valor_mudou': 0,
         'novas_vencidas': [{'ACRONIMO': 'A'}, {'ACRONIMO': 'B'}]}
    t = _texto([L()], mudancas=m)
    assert '🔄 Desde a última abertura (02/12 08:50): 4 faturas chegaram · 1 fatura paga · 2 ficaram vencidas' in t
    zero = {'desde': '2026-12-02T08:50:00', 'chegaram': 0, 'pagas': 0, 'valor_mudou': 0, 'novas_vencidas': []}
    assert 'nada mudou' in _texto([L()], mudancas=zero)


# --- série dos cards (variação + minilinha) ---
def test_meses_ate_atravessa_a_virada_do_ano():
    assert resumo.meses_ate(2026, 2, 4) == [(2025, 11), (2025, 12), (2026, 1), (2026, 2)]
    assert resumo.meses_ate(2026, 12, 1) == [(2026, 12)]


def test_situacao_mes_contra_hoje():
    assert resumo.situacao_mes(2026, 11, HOJE) == 'passado'
    assert resumo.situacao_mes(2025, 12, HOJE) == 'passado'
    assert resumo.situacao_mes(2026, 12, HOJE) == 'aberto'
    assert resumo.situacao_mes(2027, 1, HOJE) == 'futuro'


def test_serie_mes_fora_da_base_e_buraco_e_nao_e_contado():
    """Antes de a base começar o montar_mes poria toda usina como 'Atrasada': vira None, e o
    contar nem é chamado para esse mês."""
    chamados = []
    def contar(a, m):
        chamados.append((a, m))
        return {'chegou': m}
    na_base = [{'ano': 2026, 'mes': 12}, {'ano': 2026, 'mes': 10}]
    s = resumo.serie_dashboard(2026, 12, na_base, contar, n=3, hoje=HOJE)
    assert s['meses'] == [{'ano': 2026, 'mes': 10}, {'ano': 2026, 'mes': 11}, {'ano': 2026, 'mes': 12}]
    assert s['contagens'] == [{'chegou': 10}, None, {'chegou': 12}]
    assert chamados == [(2026, 10), (2026, 12)]
    assert s['situacao'] == 'aberto'


def test_serie_o_ultimo_ponto_e_o_proprio_mes_escolhido():
    """O card mostra resumo_dashboard do mês e o rodapé compara o último ponto da série com o
    penúltimo: o último tem que ser o mês escolhido, senão número e variação descasam."""
    na_base = [{'ano': 2026, 'mes': m} for m in range(1, 13)]
    s = resumo.serie_dashboard(2026, 9, na_base, lambda a, m: {'mes': m}, n=12, hoje=HOJE)
    assert s['meses'][-1] == {'ano': 2026, 'mes': 9}
    assert s['contagens'][-1] == {'mes': 9}
    assert s['situacao'] == 'passado'
