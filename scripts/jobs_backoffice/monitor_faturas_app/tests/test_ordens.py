"""Lista de ordens do botão do card Cadastro divergente (ordens.py), sem Snowflake.

As linhas imitam a V_MONITOR_FATURAS_CADASTRO_DIVERGENTE (uma por ordem). O que mais importa aqui é o
recorte da lista ser o MESMO do card: mesmo mês, mesmas distribuidoras e o mesmo filtro de tipo."""
import re
from datetime import date

import pandas as pd
import pytest

import fonte
import indicadores as ind
import ordens

PESSOAIS = {'CLIENTE', 'APROVADO_POR', 'CANCELADO_POR', 'STATUS'}


def ordem(id_='O1', mes='2026-11', dist='COELBA', tipo='PF', uc='111', consol='999111', valor=100.0,
          venc='2026-11-20', motivo='CPF/CNPJ divergente do cadastro'):
    return {
        'MES_REFERENCIA': date(int(mes[:4]), int(mes[5:]), 1), 'DISTRIBUIDORA': dist, 'TIPO_PESSOA': tipo,
        'UNIDADE_CONSUMIDORA': uc, 'UNIDADE_CONSUMIDORA_CONSOLIDADO': consol, 'ID_ORDEM_PAGAMENTO': id_,
        'VALOR_TOTAL': valor, 'DATA_VENCIMENTO': date.fromisoformat(venc) if venc else None,
        'MOTIVO_DIVERGENCIA': motivo,
    }


def lista(*linhas):
    return ordens.preparar(pd.DataFrame(list(linhas)))


def card(mes, dist, tipo, qtd):
    """Linha da view agregada (a do card), com só a coluna que a lista detalha."""
    base = {c: None for c in ind.LIDAS}
    base.update(MES_REFERENCIA=date(int(mes[:4]), int(mes[5:]), 1), DISTRIBUIDORA=dist, TIPO_PESSOA=tipo,
                **{ordens.COL_CARD: qtd})
    return base


def base(*linhas):
    return ind.preparar(pd.DataFrame(list(linhas)))


# --- a SQL ----------------------------------------------------------------------------------------
def _colunas_da_sql():
    sql = re.sub(r'--[^\n]*', '', fonte.ler_sql(fonte.SQL_ORDENS_PATH))
    corpo = re.search(r'SELECT(.*?)\bFROM\b', sql, flags=re.IGNORECASE | re.DOTALL).group(1)
    return [c.strip().upper() for c in corpo.split(',') if c.strip()]


def test_sql_da_lista_traz_as_colunas_de_ordens():
    assert _colunas_da_sql() == ordens.COLUNAS


def test_sql_da_lista_nao_le_dado_pessoal():
    assert not PESSOAIS & set(_colunas_da_sql())


def test_lista_vem_da_view_de_ordens_em_prod():
    sql = fonte.ler_sql(fonte.SQL_ORDENS_PATH)
    assert fonte.nome_fonte(sql) == 'RETAIL_PROD.BACKOFFICE.V_MONITOR_FATURAS_CADASTRO_DIVERGENTE'


def test_a_sql_do_monitor_nao_foi_trocada():
    # a lista é outra leitura: os indicadores seguem vindo só da view agregada
    assert fonte.nome_fonte() == 'RETAIL_PROD.BACKOFFICE.V_MONITOR_FATURAS'
    assert ordens.COL_CARD in ind.COLUNAS


# --- o card ---------------------------------------------------------------------------------------
def test_so_o_card_do_cadastro_divergente_tem_lista():
    com_lista = [c['col'] for c in ind.CARDS if c['lista']]
    assert com_lista == [ordens.COL_CARD]
    assert [c for c in ind.catalogo()['cards'] if c['lista']][0]['lista'] == 'cadastro_divergente'


# --- preparo --------------------------------------------------------------------------------------
def test_preparar_cria_a_chave_de_mes_e_normaliza_tipo_valor_e_vencimento():
    df = lista(ordem(tipo=None, valor='12.5'), ordem(id_='O2', tipo=' pj '), ordem(id_='O3', tipo=''))
    assert list(df['MES']) == ['2026-11'] * 3
    assert list(df['TIPO_PESSOA']) == [ind.SEM_TIPO, 'PJ', ind.SEM_TIPO]
    assert df['VALOR_TOTAL'].iloc[0] == 12.5
    assert str(df['DATA_VENCIMENTO'].dtype).startswith('datetime64')


def test_preparar_aceita_cabecalho_em_minusculas():
    cru = pd.DataFrame([ordem()]).rename(columns=str.lower)
    assert list(ordens.preparar(cru)['ID_ORDEM_PAGAMENTO']) == ['O1']


def test_preparar_reclama_de_coluna_que_a_view_nao_trouxe():
    cru = pd.DataFrame([ordem()]).drop(columns=['MOTIVO_DIVERGENCIA'])
    with pytest.raises(ValueError, match='MOTIVO_DIVERGENCIA'):
        ordens.preparar(cru)


def test_preparar_descarta_linha_sem_mes_ou_distribuidora():
    df = lista(ordem(), ordem(id_='O2', dist=None))
    assert list(df['ID_ORDEM_PAGAMENTO']) == ['O1']


# --- recorte: o mesmo do card ---------------------------------------------------------------------
def test_recorta_o_mes():
    df = lista(ordem(id_='O1', mes='2026-11'), ordem(id_='O2', mes='2026-10'))
    assert list(ordens.recortar(df, '2026-11')['ID_ORDEM_PAGAMENTO']) == ['O1']


@pytest.mark.parametrize('dists,esperado', [
    (None, ['O1', 'O2', 'O3']), ([], ['O1', 'O2', 'O3']), (['COELBA'], ['O1', 'O3']),
    (['CELPE'], ['O2']), (['COELBA', 'CELPE'], ['O1', 'O2', 'O3']), (['NAO_EXISTE'], []),
])
def test_recorta_distribuidoras(dists, esperado):
    df = lista(ordem(id_='O1'), ordem(id_='O2', dist='CELPE'), ordem(id_='O3'))
    assert sorted(ordens.recortar(df, '2026-11', dists)['ID_ORDEM_PAGAMENTO']) == esperado


@pytest.mark.parametrize('tipo,esperado', [
    (None, ['O1', 'O2', 'O3']), ('', ['O1', 'O2', 'O3']), ('PF', ['O1']), ('PJ', ['O2']),
])
def test_nao_identificado_so_aparece_em_todos(tipo, esperado):
    df = lista(ordem(id_='O1', tipo='PF'), ordem(id_='O2', tipo='PJ'), ordem(id_='O3', tipo=ind.SEM_TIPO))
    assert sorted(ordens.recortar(df, '2026-11', None, tipo)['ID_ORDEM_PAGAMENTO']) == esperado


def test_tipo_desconhecido_e_erro_como_no_resto_do_app():
    with pytest.raises(ValueError):
        ordens.recortar(lista(ordem()), '2026-11', None, 'MEI')


@pytest.mark.parametrize('dists,tipo', [
    (None, None), (None, 'PF'), (None, 'PJ'), (['COELBA'], None), (['COELBA'], 'PF'),
    (['COELBA', 'CELPE'], 'PJ'), (['CELPE'], 'PF'),
])
def test_lista_e_card_batem_em_todo_recorte(dists, tipo):
    """O card soma a view agregada; a lista conta as ordens. Em dados coerentes, o mesmo número."""
    df = lista(
        ordem(id_='A', dist='COELBA', tipo='PF'), ordem(id_='B', dist='COELBA', tipo='PF'),
        ordem(id_='C', dist='COELBA', tipo='PJ'), ordem(id_='D', dist='CELPE', tipo='PJ'),
        ordem(id_='E', dist='CELPE', tipo='PJ'), ordem(id_='F', dist='COELBA', tipo=ind.SEM_TIPO),
        ordem(id_='G', mes='2026-10', dist='COELBA', tipo='PF'),
    )
    agregada = base(
        card('2026-11', 'COELBA', 'PF', 2), card('2026-11', 'COELBA', 'PJ', 1), card('2026-11', 'CELPE', 'PJ', 2),
        card('2026-11', 'COELBA', ind.SEM_TIPO, 1), card('2026-10', 'COELBA', 'PF', 1),
    )
    rec = ordens.recortar(df, '2026-11', dists, tipo)
    assert len(rec) == ordens.valor_do_card(agregada, '2026-11', dists, tipo)
    assert ordens.conferir(len(rec), ordens.valor_do_card(agregada, '2026-11', dists, tipo))[0]


def test_valor_do_card_e_zero_quando_a_view_nao_tem_linha_no_recorte():
    agregada = base(card('2026-11', 'COELBA', 'PF', 2))
    assert ordens.valor_do_card(agregada, '2026-11', ['CELPE']) == 0
    assert ordens.valor_do_card(agregada, '2026-09') == 0


def test_conferir_avisa_com_os_dois_numeros_quando_nao_bate():
    assert ordens.conferir(41, 41) == (True, '')
    ok, aviso = ordens.conferir(42, 41)
    assert not ok and '42' in aviso and '41' in aviso and 'Atualizar' in aviso


# --- linhas do Excel ------------------------------------------------------------------------------
def test_linhas_do_excel_seguem_a_ordem_dos_cabecalhos_e_nao_levam_dado_pessoal():
    linhas = ordens.linhas_excel(lista(ordem()))
    assert list(linhas[0]) == ordens.CABECALHOS
    assert linhas[0] == {
        'Mês de referência': 'nov/2026', 'Distribuidora': 'COELBA', 'Tipo de pessoa': 'PF',
        'UC (SIGMA)': '111', 'UC consolidada (Fattureweb)': '999111', 'ID da ordem de pagamento': 'O1',
        'Valor total (R$)': 100.0, 'Vencimento': '2026-11-20', 'Motivo da divergência': 'CPF/CNPJ divergente do cadastro',
    }
    assert not {p.lower() for p in PESSOAIS} & {c.lower() for c in ordens.CABECALHOS}


def test_mais_urgente_primeiro_e_sem_vencimento_por_ultimo():
    df = lista(ordem(id_='A', venc='2026-11-25'), ordem(id_='B', venc='2026-11-10'), ordem(id_='C', venc=None),
               ordem(id_='D', venc='2026-11-10', dist='ABC'))
    ids = [l['ID da ordem de pagamento'] for l in ordens.linhas_excel(df)]
    assert ids == ['D', 'B', 'A', 'C']          # mesmo dia: distribuidora em ordem; sem data no fim


def test_ordem_das_linhas_e_deterministica():
    df = lista(ordem(id_='B', uc='2'), ordem(id_='A', uc='2'), ordem(id_='C', uc='1'))
    assert [l['ID da ordem de pagamento'] for l in ordens.linhas_excel(df)] == ['C', 'A', 'B']


def test_nao_identificado_ganha_rotulo_legivel_e_nulos_viram_none():
    df = lista(ordem(tipo=ind.SEM_TIPO, motivo=None, valor=None, venc=None, uc=None))
    l = ordens.linhas_excel(df)[0]
    assert l['Tipo de pessoa'] == 'Não identificado'
    assert (l['Motivo da divergência'], l['Valor total (R$)'], l['Vencimento'], l['UC (SIGMA)']) == (None, None, None, None)


def test_valor_total_soma_com_centavos_exatos():
    assert ordens.valor_total(lista(ordem(id_='A', valor=0.1), ordem(id_='B', valor=0.2))) == 0.3
    assert ordens.valor_total(lista(ordem(valor=None))) is None
    assert ordens.valor_total(lista(ordem()).iloc[0:0]) is None
