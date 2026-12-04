"""Regra de negócio do Monitor de Faturas: pandas puro, sem rede.

A V_MONITOR_FATURAS chega pronta, uma linha por MES_REFERENCIA + DISTRIBUIDORA. O trabalho do app
é o que a view NÃO faz e avisa no próprio COMMENT: juntar linhas. A tela mostra "todas as
distribuidoras" de um mês, e cada tipo de coluna se junta de um jeito:

- QTD_, VALOR_ e KWH_ SOMAM. Uma UC pertence a uma distribuidora só, então somar distribuidoras
  não conta UC duas vezes. Somar MESES contaria (a mesma UC está ativa em vários meses), e por
  isso NENHUM agregado aqui atravessa meses: todo número da tela é de um mês só.
- PCT_ NÃO SOMA nem tira média: vale para a linha. No total ele é RECALCULADO a partir do
  numerador e do denominador (ver RAZOES). Média de 98% numa distribuidora com R$ 1 mil e 50%
  noutra com R$ 1 milhão dá 74%; o certo é ~50%.
- NULO não é ZERO. Na view, 0 é "a fonte tem dado e nada caiu na condição"; nulo é "a fonte não
  tem linha para esse mês e distribuidora". A soma usa `min_count=1` para que tudo-nulo continue
  nulo (e a tela mostre "sem dado"), em vez de virar um 0 que afirma uma coisa que ninguém mediu.

O catálogo (COLUNAS, GRUPOS, CARDS) também mora aqui, e não no JS, para ser testável: o teste
`test_catalogo_cobre_a_sql` garante que toda coluna da SQL tem rótulo e aparece em algum card.
"""
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

import pandas as pd

CHAVES = ['MES_REFERENCIA', 'DISTRIBUIDORA']

MESES_ABREV = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez']

# --- catálogo -------------------------------------------------------------------------------
# unidade: qtd | brl | pct | kwh  (o prefixo da coluna na view diz a mesma coisa)
# sentido: +1 = subir é bom, -1 = subir é ruim, 0 = depende (volume acompanha o tamanho da base;
#          pintar de verde/vermelho seria opinião). Só colore a variação, nunca o valor.
# reservada: coluna que a view publica sempre nula, de propósito (layout completo desde já).
#          Se um dia vier preenchida, o card passa a mostrar o valor sozinho.
COLUNAS = {
    'QTD_UCS_ATIVAS': dict(
        rotulo='UCs ativas', unidade='qtd', sentido=0,
        ajuda='Unidades consumidoras com ordem de pagamento no SIGMA no mês, em qualquer status '
              '(inclusive aguardando fatura e bloqueadas por inadimplência). Oscila com a entrada '
              'e a saída de clientes.'),
    'QTD_UCS_FATURADAS': dict(
        rotulo='UCs faturadas', unidade='qtd', sentido=0,
        ajuda='UCs com fatura Serena faturada e ordem no SIGMA no mês (UC faturada sem ordem no '
              'SIGMA não entra, então nunca passa das UCs ativas). É o numerador da base faturada.'),
    'PCT_FATURADO': dict(
        rotulo='Base faturada', unidade='pct', sentido=+1,
        ajuda='Quanto da base do mês já foi faturado: UCs faturadas ÷ UCs ativas. No total de '
              'várias distribuidoras é recalculado pelas UCs, não é média de percentuais.'),
    'VALOR_FATURADO': dict(
        rotulo='Faturado', unidade='brl', sentido=0,
        ajuda='Soma das faturas Serena do mês em todo status, exceto aguardando fatura, emissão '
              'em atraso, grátis, zerada, título cancelado, cadastro divergente e falha no pagamento.'),
    'VALOR_TICKET_MEDIO_FATURAS': dict(
        rotulo='Ticket médio', unidade='brl', sentido=0, reservada=True,
        ajuda='Reservada na view: ainda sem regra de cálculo. Quando a view passar a preencher, '
              'o card mostra sozinho (por distribuidora; o total precisa de regra própria).'),
    'VALOR_PAGO': dict(
        rotulo='Pago às distribuidoras', unidade='brl', sentido=0,
        ajuda='Soma das ordens do SIGMA com status "pago": fatura da distribuidora paga pela '
              'Serena. "Pago pelo cliente" não entra.'),
    'QTD_FATURAS_PAGAS': dict(
        rotulo='Faturas pagas', unidade='qtd', sentido=0,
        ajuda='Ordens do SIGMA com status "pago", uma por ordem. "Pago pelo cliente" não entra.'),
    'PCT_PAGO_NO_PRAZO': dict(
        rotulo='Pago no prazo', unidade='pct', sentido=+1,
        ajuda='Parte do valor pago com pagamento até o vencimento (inclusive). Ordem paga sem '
              'data de pagamento ou de vencimento não entra em nenhum lado, então no prazo + fora '
              'do prazo pode dar menos de 100%.'),
    'VALOR_PAGO_NO_PRAZO': dict(
        rotulo='Valor pago no prazo', unidade='brl', sentido=0,
        ajuda='Soma das ordens pagas até o vencimento (inclusive).'),
    'PCT_PAGO_FORA_DO_PRAZO': dict(
        rotulo='Pago fora do prazo', unidade='pct', sentido=-1,
        ajuda='Parte do valor pago com pagamento depois do vencimento.'),
    'VALOR_PAGO_FORA_DO_PRAZO': dict(
        rotulo='Valor pago fora do prazo', unidade='brl', sentido=0,
        ajuda='Soma das ordens pagas depois do vencimento.'),
    'VALOR_PENDENTE_DE_PAGAMENTO': dict(
        rotulo='Pendente de pagamento', unidade='brl', sentido=-1,
        ajuda='Ordens do SIGMA ainda a pagar: todo status exceto pago, pago pelo cliente, cadastro '
              'divergente, invoice cancelada, bloqueado por inadimplência, fatura zerada, aguardando '
              'fatura e emissão em atraso. Status novo ou renomeado entra aqui de propósito.'),
    'VALOR_MULTA_POR_ATRASO': dict(
        rotulo='Multa, juros e correção', unidade='brl', sentido=-1,
        ajuda='Cobrados pela distribuidora nas faturas da base Serena. O mês é o da fatura que '
              'COBRA a multa, normalmente o seguinte ao do atraso.'),
    'QTD_FATURAS_NAO_CAPTURADAS': dict(
        rotulo='Faturas não capturadas', unidade='qtd', sentido=-1,
        ajuda='Ordens com status "emissão em atraso" ou "aguardando fatura": a fatura da '
              'distribuidora ainda não foi capturada, então não dá para pagar nem faturar. No mês '
              'corrente e nos futuros é quase a base inteira.'),
    'QTD_FATURAS_CADASTRO_DIVERGENTE': dict(
        rotulo='Cadastro divergente', unidade='qtd', sentido=-1,
        ajuda='Ordens com status "cadastro divergente": não serão pagas até o cadastro ser corrigido.'),
    'QTD_FATURAS_PAGAS_COM_COMPENSACAO': dict(
        rotulo='Pagas com compensação', unidade='qtd', sentido=0,
        ajuda='Faturas pagas com energia compensada no mês. Com + sem compensação pode passar um '
              'pouco das faturas pagas: a fonte repete a fatura quando a UC tem mais de um saldo '
              'no mês (regra herdada da query original, mantida de propósito).'),
    'QTD_FATURAS_PAGAS_SEM_COMPENSACAO': dict(
        rotulo='Pagas sem compensação', unidade='qtd', sentido=0,
        ajuda='Faturas pagas sem energia compensada: sem saldo no mês, ou compensado nulo ou zero.'),
    'VALOR_PAGO_COM_COMPENSACAO': dict(
        rotulo='Valor pago com compensação', unidade='brl', sentido=0,
        ajuda='Soma do valor das faturas pagas com compensação.'),
    'VALOR_PAGO_SEM_COMPENSACAO': dict(
        rotulo='Valor pago sem compensação', unidade='brl', sentido=0,
        ajuda='Soma do valor das faturas pagas sem compensação.'),
    'VALOR_FATURAS_SERENA_RECEBIDO': dict(
        rotulo='Recebido', unidade='brl', sentido=0,
        ajuda='Faturas Serena do mês com status "recebido".'),
    'VALOR_FATURAS_SERENA_PENDENTE_RECEBIMENTO': dict(
        rotulo='Pendente de recebimento', unidade='brl', sentido=-1,
        ajuda='Faturas Serena ainda não recebidas: todo status exceto recebido, título cancelado, '
              'grátis, zerada, aguardando fatura, cadastro divergente e emissão em atraso (inclui '
              'aguardando recebimento e falha no pagamento).'),
    'KWH_ENERGIA_INJETADA': dict(
        rotulo='Energia injetada', unidade='kwh', sentido=0,
        ajuda='Energia injetada nas UCs da base no mês (fattureweb_saldos, a fonte oficial de '
              'saldo). Calculada por balanço de saldo: pode ser negativa numa UC.'),
    'KWH_ENERGIA_DISPONIVEL': dict(
        rotulo='Energia disponível', unidade='kwh', sentido=0, reservada=True,
        ajuda='Reservada na view: ainda não há fonte para a energia disponível para rateio.'),
}
for _c in COLUNAS.values():
    _c.setdefault('reservada', False)

# Percentual = 100 × Σ numerador ÷ Σ denominador, só nas linhas que têm os dois. É a mesma conta
# da view por linha (ela também parte dos valores já arredondados a 2 casas), então para UMA
# distribuidora o app reproduz o percentual da view. A view publica os dois lados de cada % de
# propósito (QTD_UCS_FATURADAS entrou em 04/12/2026 para isso).
RAZOES = {
    'PCT_PAGO_NO_PRAZO': ('VALOR_PAGO_NO_PRAZO', 'VALOR_PAGO'),
    'PCT_PAGO_FORA_DO_PRAZO': ('VALOR_PAGO_FORA_DO_PRAZO', 'VALOR_PAGO'),
    'PCT_FATURADO': ('QTD_UCS_FATURADAS', 'QTD_UCS_ATIVAS'),
}
# Sem regra de junção: média não se soma, e a do ticket médio nem existe ainda. Vale só quando o
# recorte é UMA linha (uma distribuidora num mês).
SEM_AGREGACAO = ['VALOR_TICKET_MEDIO_FATURAS']
SOMAVEIS = [c for c in COLUNAS if c not in RAZOES and c not in SEM_AGREGACAO]

GRUPOS = [
    dict(id='base', titulo='Base e faturamento Serena'),
    dict(id='pagamento', titulo='Pagamento das faturas da distribuidora'),
    dict(id='pendencias', titulo='Pendências de pagamento'),
    dict(id='compensacao', titulo='Compensação de energia nas faturas pagas'),
    dict(id='recebimento', titulo='Recebimento das faturas Serena'),
    dict(id='energia', titulo='Energia'),
]

# Um card = uma coluna principal (valor grande, variação e minilinha) + opcionalmente uma
# secundária na linha de baixo, lida como "<valor> <sub_rotulo>" ('15.758 UCs faturadas').
# Juntar em pares (% + R$, R$ + quantidade) deixa 17 cards para 23 colunas sem esconder nenhuma.
CARDS = [
    dict(grupo='base', col='QTD_UCS_ATIVAS', icone='ucs'),
    dict(grupo='base', col='PCT_FATURADO', sub='QTD_UCS_FATURADAS', sub_rotulo='UCs faturadas',
         icone='doc-check', medidor=True),
    dict(grupo='base', col='VALOR_FATURADO', icone='doc'),
    dict(grupo='base', col='VALOR_TICKET_MEDIO_FATURAS', icone='ticket'),
    dict(grupo='pagamento', col='VALOR_PAGO', sub='QTD_FATURAS_PAGAS', sub_rotulo='faturas pagas', icone='nota'),
    dict(grupo='pagamento', col='PCT_PAGO_NO_PRAZO', sub='VALOR_PAGO_NO_PRAZO', sub_rotulo='pagos no prazo',
         icone='cal-ok', medidor=True),
    dict(grupo='pagamento', col='PCT_PAGO_FORA_DO_PRAZO', sub='VALOR_PAGO_FORA_DO_PRAZO',
         sub_rotulo='pagos fora do prazo', icone='cal-x'),
    dict(grupo='pagamento', col='VALOR_MULTA_POR_ATRASO', icone='alerta'),
    dict(grupo='pendencias', col='VALOR_PENDENTE_DE_PAGAMENTO', icone='ampulheta'),
    dict(grupo='pendencias', col='QTD_FATURAS_NAO_CAPTURADAS', icone='inbox'),
    dict(grupo='pendencias', col='QTD_FATURAS_CADASTRO_DIVERGENTE', icone='user-x'),
    dict(grupo='compensacao', col='QTD_FATURAS_PAGAS_COM_COMPENSACAO', sub='VALOR_PAGO_COM_COMPENSACAO',
         sub_rotulo='pagos', icone='raio'),
    dict(grupo='compensacao', col='QTD_FATURAS_PAGAS_SEM_COMPENSACAO', sub='VALOR_PAGO_SEM_COMPENSACAO',
         sub_rotulo='pagos', icone='raio-off'),
    dict(grupo='recebimento', col='VALOR_FATURAS_SERENA_RECEBIDO', icone='check'),
    dict(grupo='recebimento', col='VALOR_FATURAS_SERENA_PENDENTE_RECEBIMENTO', icone='relogio'),
    dict(grupo='energia', col='KWH_ENERGIA_INJETADA', icone='sol'),
    dict(grupo='energia', col='KWH_ENERGIA_DISPONIVEL', icone='bateria'),
]
for _c in CARDS:
    _c.setdefault('sub', None)
    _c.setdefault('sub_rotulo', None)
    _c.setdefault('medidor', False)


def catalogo():
    return {'colunas': COLUNAS, 'grupos': GRUPOS, 'cards': CARDS}


# --- meses ----------------------------------------------------------------------------------
def mes_chave(d):
    """date/datetime -> 'AAAA-MM' (a chave de mês do app inteiro: ordena como texto)."""
    return f'{d.year:04d}-{d.month:02d}'


def mes_somar(mes, n):
    ano, m = int(mes[:4]), int(mes[5:7])
    total = ano * 12 + (m - 1) + n
    return f'{total // 12:04d}-{total % 12 + 1:02d}'


def mes_anterior(mes):
    return mes_somar(mes, -1)


def meses_entre(inicio, fim):
    """Meses de calendário de `inicio` a `fim`, inclusive. Mês sem linha na base vira buraco
    (None) na série, não some: senão a linha do gráfico ligaria meses distantes como vizinhos."""
    saida, m = [], inicio
    while m <= fim:
        saida.append(m)
        m = mes_somar(m, 1)
    return saida


def rotulo_mes(mes):
    return f'{MESES_ABREV[int(mes[5:7]) - 1]}/{mes[:4]}'


def situacao_mes(mes, corrente):
    """'futuro' | 'em aberto' (mês corrente) | 'passado'.

    A view avisa: o mês corrente ainda está mudando (ordens sendo pagas, faturas sendo
    capturadas) e o SIGMA já cria ordens de meses FUTUROS como 'aguardando fatura'. A tela
    marca os dois para ninguém ler '6 faturas pagas em dezembro' como resultado."""
    if mes > corrente:
        return 'futuro'
    if mes == corrente:
        return 'em aberto'
    return 'passado'


def _corrente(hoje):
    return mes_chave(hoje or date.today())


def listar_meses(df, hoje=None):
    corrente = _corrente(hoje)
    return [{'mes': m, 'rotulo': rotulo_mes(m), 'situacao': situacao_mes(m, corrente)}
            for m in sorted(df['MES'].unique(), reverse=True)]


def mes_padrao(df, hoje=None):
    """Mês em que a tela abre: o ANTERIOR ao corrente (o último disponível até ele).

    Em dezembro, a competência de novembro é a que está sendo paga e capturada. É o mês de
    trabalho. Dezembro em si tem quase tudo 'aguardando fatura' (em 04/12/2026: 16.150 de
    16.817 UCs), e abrir nele mostraria um painel vazio de propósito."""
    meses = sorted(df['MES'].unique())
    if not meses:
        return None
    limite = mes_anterior(_corrente(hoje))
    anteriores = [m for m in meses if m <= limite]
    return anteriores[-1] if anteriores else meses[-1]


def listar_distribuidoras(df):
    return sorted(df['DISTRIBUIDORA'].dropna().unique().tolist())


# --- preparo e junção -----------------------------------------------------------------------
def preparar(df):
    """DataFrame cru da view -> DataFrame do app: chave MES ('AAAA-MM') e números como float
    (NaN = nulo da view). Coluna do catálogo que a view não trouxe vira toda nula ("sem dado"),
    não erro: a tela continua de pé e o teste do catálogo × SQL é quem pega a falta."""
    df = df.copy()
    df.columns = [str(c).upper().strip() for c in df.columns]
    faltando = [c for c in CHAVES if c not in df.columns]
    if faltando:
        raise ValueError(f'A view não trouxe as colunas-chave {faltando}.')
    df['MES'] = pd.to_datetime(df['MES_REFERENCIA'], errors='coerce').dt.strftime('%Y-%m')
    df = df[df['MES'].notna() & df['DISTRIBUIDORA'].notna()].copy()
    df['DISTRIBUIDORA'] = df['DISTRIBUIDORA'].astype(str).str.strip()
    for col in COLUNAS:
        df[col] = pd.to_numeric(df[col], errors='coerce') if col in df.columns else float('nan')
    return df.reset_index(drop=True)


def _num(v):
    """numpy/pandas -> float do Python, NaN -> None (vai para o JSON da tela)."""
    if v is None or pd.isna(v):
        return None
    return float(v)


def _arred2(x):
    """Arredonda a 2 casas como o ROUND do Snowflake: empate vai PARA CIMA.

    O `round` do Python arredonda empate para o PAR, e o empate é real aqui: 25 de 32 UCs são
    78,125% exatos, que a view publica como 78,13 e `round` daria 78,12 (EQUATORIAL PA,
    mai/2024). Sem isto, o % de UMA distribuidora divergiria da própria view em 0,01."""
    return float(Decimal(str(x)).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP))


def agregar(linhas):
    """Junta as linhas do recorte (um mês; uma ou várias distribuidoras) num valor por coluna.
    Ver a docstring do módulo para as três regras. Recorte vazio = tudo None."""
    # Uma redução do DataFrame em vez de 21 somas de Series: o overhead do pandas por chamada é o
    # que pesa aqui (~10 ms por agregar -> a Evolução "Tudo" agrega 46 meses).
    # A view publica tudo com 2 casas; a soma em float traz ruído (6913953.279999999) que iria
    # parar no Excel exportado. round(…, 2) devolve os centavos exatos.
    somas = linhas[SOMAVEIS].sum(min_count=1)
    out = {col: (None if pd.isna(somas[col]) else round(float(somas[col]), 2)) for col in SOMAVEIS}
    for col, (num, den) in RAZOES.items():
        # Só as linhas que têm os dois lados: linha com % nulo na view ('falta fatura Serena ou
        # ordem no SIGMA') não entra nem no numerador nem no denominador do total.
        ok = linhas[num].notna() & linhas[den].notna()
        d = linhas.loc[ok, den].sum()
        out[col] = _arred2(100 * float(linhas.loc[ok, num].sum()) / float(d)) if ok.any() and d else None
    for col in SEM_AGREGACAO:
        out[col] = _num(linhas[col].iloc[0]) if len(linhas) == 1 else None
    return out


def _lista(distribuidoras):
    if not distribuidoras:
        return []
    if isinstance(distribuidoras, str):
        return [distribuidoras]
    return [d for d in distribuidoras if d]


def _recorte(df, distribuidoras):
    dist = _lista(distribuidoras)
    return df[df['DISTRIBUIDORA'].isin(dist)] if dist else df


def _por_mes(rec):
    return {m: agregar(g) for m, g in rec.groupby('MES')}


def variacao(col, atual, anterior):
    """Variação contra o mês anterior. Percentual em pontos percentuais ('abs' em p.p., 'rel'
    None); o resto em valor absoluto e relativo (%). None quando falta um dos lados."""
    if atual is None or anterior is None:
        return None
    dif = round(atual - anterior, 2)
    if COLUNAS[col]['unidade'] == 'pct':
        return {'abs': dif, 'rel': None}
    rel = round(100 * (atual - anterior) / abs(anterior), 1) if anterior else None
    return {'abs': dif, 'rel': rel}


def painel(df, mes, distribuidoras=None, hoje=None, n_serie=12):
    """Tudo o que a Visão geral precisa para um mês e um recorte de distribuidoras: o valor de
    cada coluna, o do mês anterior, a variação e a série dos últimos `n_serie` meses
    (minilinha dos cards)."""
    rec = _recorte(df, distribuidoras)
    ant = mes_anterior(mes)
    janela = [mes_somar(mes, -i) for i in range(n_serie - 1, -1, -1)]
    # Só os meses que a tela usa (janela da minilinha + o anterior): agregar a base inteira a cada
    # troca de filtro custava ~300 ms com 46 meses.
    por_mes = _por_mes(rec[rec['MES'].isin(set(janela) | {mes, ant})])
    atual = por_mes.get(mes) or agregar(rec.iloc[0:0])
    anterior = por_mes.get(ant)
    corrente = _corrente(hoje)
    no_mes = set(rec.loc[rec['MES'] == mes, 'DISTRIBUIDORA'])
    return {
        'mes': mes,
        'rotulo': rotulo_mes(mes),
        'situacao': situacao_mes(mes, corrente),
        'mes_anterior': ant,
        'rotulo_anterior': rotulo_mes(ant),
        'distribuidoras': _lista(distribuidoras),
        # 0 = a distribuidora escolhida não tem linha neste mês (a tela explica, em vez de
        # mostrar uma fileira de traços sem motivo).
        'linhas_no_mes': int((rec['MES'] == mes).sum()),
        # Escolhidas sem linha no mês: o total junta só as outras, e a tela diz quais ficaram de fora.
        'distribuidoras_sem_linha': [d for d in _lista(distribuidoras) if d not in no_mes],
        'valores': atual,
        'anteriores': anterior,
        'variacao': {c: variacao(c, atual[c], anterior[c] if anterior else None) for c in COLUNAS},
        'serie_meses': janela,
        'serie_rotulos': [rotulo_mes(m) for m in janela],
        'series': {c: [(por_mes.get(m) or {}).get(c) for m in janela] for c in COLUNAS},
    }


def por_distribuidora(df, mes, hoje=None):
    """Uma linha por distribuidora no mês + a linha de total (junta pelas mesmas regras: o %
    do total é recalculado, não é a média da coluna)."""
    rec = df[df['MES'] == mes]
    linhas = [{'DISTRIBUIDORA': d, **agregar(g)} for d, g in rec.groupby('DISTRIBUIDORA')]
    return {
        'mes': mes,
        'rotulo': rotulo_mes(mes),
        'situacao': situacao_mes(mes, _corrente(hoje)),
        'linhas': sorted(linhas, key=lambda r: r['DISTRIBUIDORA']),
        'total': agregar(rec),
    }


def mes_a_mes(df, distribuidoras=None, ate_mes=None, n_meses=12, hoje=None):
    """Uma linha por mês do recorte, com TODAS as colunas, de `n_meses` atrás até `ate_mes`
    (0/None = desde o primeiro mês da base). Base da aba Detalhe ('Mês a mês') e da Evolução.

    A janela começa no primeiro mês da BASE, não do recorte: assim a série de uma distribuidora e
    a de todas ficam alinhadas mês a mês. Mês sem linha no recorte vem com tudo nulo (buraco na
    série, "sem dado" na tabela), nunca some. Não há linha de total: somar meses contaria a mesma
    UC uma vez por mês."""
    vazio = {c: None for c in COLUNAS}
    if df.empty:
        return {'meses': [], 'rotulos': [], 'situacoes': [], 'linhas': [],
                'distribuidoras': _lista(distribuidoras)}
    ate = ate_mes or df['MES'].max()
    primeiro = df['MES'].min()
    inicio = max(primeiro, mes_somar(ate, -(int(n_meses) - 1))) if n_meses else primeiro
    meses = meses_entre(inicio, ate)
    rec = _recorte(df, distribuidoras)
    por_mes = _por_mes(rec[rec['MES'].between(inicio, ate)])
    corrente = _corrente(hoje)
    situacoes = [situacao_mes(m, corrente) for m in meses]
    return {
        'meses': meses,
        'rotulos': [rotulo_mes(m) for m in meses],
        'situacoes': situacoes,
        'linhas': [{'MES': m, 'ROTULO': rotulo_mes(m), 'SITUACAO': s, **(por_mes.get(m) or vazio)}
                   for m, s in zip(meses, situacoes)],
        'distribuidoras': _lista(distribuidoras),
    }


def evolucao(df, coluna, distribuidoras=None, ate_mes=None, n_meses=12, hoje=None):
    """Série mensal de uma coluna no recorte (a mesma janela do `mes_a_mes`).

    Com distribuidora escolhida e coluna percentual, devolve também a mesma série para TODAS as
    distribuidoras (`referencia`): '% no prazo da COELBA' só diz algo ao lado do da Serena
    inteira. Em R$/quantidade não, porque o total esmagaria a escala da distribuidora."""
    if coluna not in COLUNAS:
        raise ValueError(f'Coluna desconhecida: {coluna}')
    serie = mes_a_mes(df, distribuidoras, ate_mes, n_meses, hoje)
    referencia = None
    if _lista(distribuidoras) and COLUNAS[coluna]['unidade'] == 'pct' and serie['meses']:
        referencia = [l[coluna] for l in mes_a_mes(df, None, ate_mes, n_meses, hoje)['linhas']]
    return {
        'coluna': coluna,
        'meses': serie['meses'],
        'rotulos': serie['rotulos'],
        'situacoes': serie['situacoes'],
        'valores': [l[coluna] for l in serie['linhas']],
        'referencia': referencia,
        'distribuidoras': serie['distribuidoras'],
    }
