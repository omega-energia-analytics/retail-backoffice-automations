"""Lista das ordens com cadastro divergente: o que está por trás do número do card "Cadastro divergente".

O card vem da V_MONITOR_FATURAS, que é agregada (mês + distribuidora + tipo) e não guarda as ordens. A lista
vem de outra view, a V_MONITOR_FATURAS_CADASTRO_DIVERGENTE (uma linha por ordem), lida só quando alguém clica
no botão do card. Os indicadores NÃO leem esta lista: ela só detalha o número do card, e o número do card
continua vindo da view original. Por isso o app confere, a cada exportação, se as linhas do recorte são
as que o card mostra (`conferir`).

Sem rede aqui (a leitura está em `fonte.carregar_ordens`): preparo, recorte e linhas do Excel são pandas
em memória, testados sem Snowflake. O recorte usa o MESMO filtro de distribuidoras e de tipo de pessoa do
resto do app (`indicadores._recorte`): 'NAO IDENTIFICADO' só aparece em "Todos", como no card.

A lista NÃO tem o nome do titular nem quem aprovou ou cancelou a ordem (decisão de 09/12/2026).
"""
import pandas as pd

import indicadores as ind

# As colunas que a SQL (scripts/sql/stg_monitor_faturas_cadastro_divergente.sql) traz, na ordem dela.
COLUNAS = [
    'MES_REFERENCIA', 'DISTRIBUIDORA', 'TIPO_PESSOA', 'UNIDADE_CONSUMIDORA', 'UNIDADE_CONSUMIDORA_CONSOLIDADO',
    'ID_ORDEM_PAGAMENTO', 'VALOR_TOTAL', 'DATA_VENCIMENTO', 'MOTIVO_DIVERGENCIA',
]
# A coluna do card que esta lista detalha.
COL_CARD = 'QTD_FATURAS_CADASTRO_DIVERGENTE'

# Cabeçalhos do Excel, na ordem do arquivo. 'Vencimento' sai como data de verdade (ver `COLUNAS_DATA`).
CAB_MES = 'Mês de referência'
CAB_VENC = 'Vencimento'
CABECALHOS = [CAB_MES, 'Distribuidora', 'Tipo de pessoa', 'UC (SIGMA)', 'UC consolidada (Fattureweb)',
              'ID da ordem de pagamento', 'Valor total (R$)', CAB_VENC, 'Motivo da divergência']
COLUNAS_DATA = [CAB_VENC]

_ROTULO_SEM_TIPO = 'Não identificado'


def preparar(df):
    """DataFrame cru da view -> DataFrame do app: chave MES ('AAAA-MM'), tipo normalizado como em
    `indicadores.preparar` (nulo vira 'NAO IDENTIFICADO'), valor em float e vencimento como data."""
    df = df.copy()
    df.columns = [str(c).upper().strip() for c in df.columns]
    faltando = [c for c in COLUNAS if c not in df.columns]
    if faltando:
        raise ValueError(f'A lista de ordens não trouxe as colunas {faltando}.')
    df['MES'] = pd.to_datetime(df['MES_REFERENCIA'], errors='coerce').dt.strftime('%Y-%m')
    df = df[df['MES'].notna() & df['DISTRIBUIDORA'].notna()].copy()
    df['DISTRIBUIDORA'] = df['DISTRIBUIDORA'].astype(str).str.strip()
    df['TIPO_PESSOA'] = (df['TIPO_PESSOA'].fillna(ind.SEM_TIPO).astype(str).str.strip().str.upper()
                         .replace('', ind.SEM_TIPO))
    df['VALOR_TOTAL'] = pd.to_numeric(df['VALOR_TOTAL'], errors='coerce')
    df['DATA_VENCIMENTO'] = pd.to_datetime(df['DATA_VENCIMENTO'], errors='coerce')
    return df.reset_index(drop=True)


def recortar(df, mes, distribuidoras=None, tipo=None):
    """As ordens do mês no recorte da tela (distribuidoras e tipo de pessoa), pelas regras do card."""
    return ind._recorte(df[df['MES'] == mes], distribuidoras, tipo)


def valor_do_card(base, mes, distribuidoras=None, tipo=None):
    """O que o card mostra para o mesmo mês e recorte: a coluna do card, somada como o painel soma. 0 quando
    a view agregada não tem linha (o card mostra traço, e a lista, por construção, também não tem ordem)."""
    v = ind.painel(base, mes, distribuidoras, n_serie=1, tipo=tipo)['valores'][COL_CARD]
    return 0 if v is None else int(v)


def conferir(qtd_lista, qtd_card):
    """A lista do recorte tem as mesmas ordens que o card conta? Devolve (confere, aviso). O aviso é o texto
    da tela e da aba Info do Excel quando não confere."""
    if qtd_lista == qtd_card:
        return True, ''
    return False, (f'A lista tem {qtd_lista} ordens e o card mostra {qtd_card}. Costuma ser o card estar com a '
                   f'base mais antiga: clique em Atualizar e exporte de novo. Se continuar diferente, avise '
                   f'quem mantém o app.')


def _txt(v):
    return None if pd.isna(v) else str(v)


def linhas_excel(rec):
    """Linhas do Excel, com cabeçalhos legíveis. A mais urgente primeiro: vencimento mais antigo no topo
    (sem vencimento por último), depois distribuidora e UC, para a ordem ser sempre a mesma."""
    ordenado = rec.sort_values(['DATA_VENCIMENTO', 'DISTRIBUIDORA', 'UNIDADE_CONSUMIDORA', 'ID_ORDEM_PAGAMENTO'],
                               na_position='last', kind='mergesort')
    saida = []
    for r in ordenado.itertuples(index=False):
        tipo = _txt(r.TIPO_PESSOA)
        saida.append({
            CAB_MES: ind.rotulo_mes(r.MES),
            'Distribuidora': r.DISTRIBUIDORA,
            'Tipo de pessoa': _ROTULO_SEM_TIPO if tipo == ind.SEM_TIPO else tipo,
            'UC (SIGMA)': _txt(r.UNIDADE_CONSUMIDORA),
            'UC consolidada (Fattureweb)': _txt(r.UNIDADE_CONSUMIDORA_CONSOLIDADO),
            'ID da ordem de pagamento': _txt(r.ID_ORDEM_PAGAMENTO),
            'Valor total (R$)': None if pd.isna(r.VALOR_TOTAL) else round(float(r.VALOR_TOTAL), 2),
            CAB_VENC: None if pd.isna(r.DATA_VENCIMENTO) else r.DATA_VENCIMENTO.strftime('%Y-%m-%d'),
            'Motivo da divergência': _txt(r.MOTIVO_DIVERGENCIA),
        })
    return saida


def valor_total(rec):
    """Soma dos valores das ordens do recorte (centavos exatos); None se nenhuma ordem tem valor."""
    soma = rec['VALOR_TOTAL'].sum(min_count=1)
    return None if pd.isna(soma) else round(float(soma), 2)
