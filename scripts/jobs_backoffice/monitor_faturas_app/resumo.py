"""Texto do "Copiar resumo" da Visão geral, para colar no Teams (mesma ideia do monitor NFF).

Puro: recebe a base já preparada e monta o texto com as MESMAS funções da tela (`painel` para os
cards, `por_distribuidora` para os destaques). Um número no texto diferente do card seria pior que
não ter texto.

Texto simples de propósito: emoji e quebra de linha colam igual em qualquer lugar; negrito e
tabela dependem de como o Teams interpreta a colagem. Indicador sem dado na fonte não aparece, e
coluna reservada (sempre nula na view) nunca aparece.
"""
from datetime import datetime

import indicadores as ind

DIAS_SEMANA = ['segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado', 'domingo']
MESES = ['Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho',
         'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro']

# "Quem mais pede atenção" quando o recorte tem 2+ distribuidoras: (coluna, título, menor primeiro?)
# % só entra abaixo de 100 e R$/quantidade só acima de 0: lista de "piores" com tudo perfeito é ruído.
DESTAQUES = [
    ('PCT_PAGO_NO_PRAZO', 'Menor % pago no prazo', True),
    ('VALOR_PENDENTE_DE_PAGAMENTO', 'Maior pendente de pagamento', False),
    ('QTD_FATURAS_NAO_CAPTURADAS', 'Mais faturas não capturadas', False),
    ('QTD_FATURAS_CADASTRO_DIVERGENTE', 'Mais cadastro divergente', False),
    ('PCT_FATURADO', 'Menor base faturada', True),
]


def _num(v, casas=0):
    """1.234,56 sem depender do locale da máquina."""
    s = f"{abs(float(v)):,.{casas}f}".replace(',', '§').replace('.', ',').replace('§', '.')
    return ('-' if v < 0 else '') + s


def fmt(v, unidade):
    if unidade == 'pct':
        return f'{_num(v, 2)}%'
    if unidade == 'brl':
        return ('-' if v < 0 else '') + f'R$ {_num(abs(v), 2)}'
    if unidade == 'kwh':
        return f'{_num(v)} kWh'
    if unidade == 'brl_kwh':
        return ('-' if v < 0 else '') + f'R$ {_num(abs(v), 3)}/kWh'
    return _num(v)


def _quando(iso):
    try:
        return datetime.fromisoformat(str(iso)).strftime('%d/%m %H:%M')
    except (TypeError, ValueError):
        return ''


def recorte_txt(distribuidoras, tipo=None):
    lista = ind._lista(distribuidoras)
    t = ind._tipo(tipo)
    return (', '.join(lista) if lista else 'Todas as distribuidoras') + (f' · {t}' if t else '')


def _variacao(p, col):
    """' (▲ 1,85 p.p. vs out/2026)'. Mês em aberto/futuro não compara: a queda seria o mês ainda
    não ter acontecido (a tela deixa a variação neutra pelo mesmo motivo)."""
    v = p['variacao'].get(col)
    if p['situacao'] != 'passado' or not v or not v['abs']:
        return ''
    seta = '▲' if v['abs'] > 0 else '▼'
    if ind.COLUNAS[col]['unidade'] == 'pct':
        txt = f"{_num(abs(v['abs']), 2)} p.p."
    elif v['rel'] is not None:
        txt = f"{_num(abs(v['rel']), 0 if abs(v['rel']) >= 100 else 1)}%"
    else:
        return ''
    return f" ({seta} {txt} vs {p['rotulo_anterior']})"


def _linha_card(card, p):
    col, meta = card['col'], ind.COLUNAS[card['col']]
    v = p['valores'].get(col)
    if meta['reservada'] or v is None:
        return None
    # a variação é do valor principal: vem colada nele, antes do secundário
    txt = f"• {meta['rotulo']}: {fmt(v, meta['unidade'])}{_variacao(p, col)}"
    sv = p['valores'].get(card['sub']) if card['sub'] else None
    if sv is not None:
        sm = ind.COLUNAS[card['sub']]
        txt += f" · {fmt(sv, sm['unidade'])} {card['sub_rotulo'] or sm['rotulo'].lower()}"
    for ex in card['extras']:
        ev = p['valores'].get(ex['col'])
        if ev is not None:
            txt += f" · {fmt(ev, ind.COLUNAS[ex['col']]['unidade'])} {ex['rotulo']}"
    return txt


def _destaques(linhas, top):
    out = []
    for col, titulo, menor in DESTAQUES:
        unidade = ind.COLUNAS[col]['unidade']
        cand = [l for l in linhas if l.get(col) is not None
                and (l[col] < 100 if unidade == 'pct' else l[col] > 0)]
        cand.sort(key=lambda l: (l[col] if menor else -l[col], l['DISTRIBUIDORA']))
        if cand:
            out.append(f'• {titulo}: ' + ' · '.join(
                f"{l['DISTRIBUIDORA']} {fmt(l[col], unidade)}" for l in cand[:top]))
    return out


def texto_resumo(df, mes, distribuidoras=None, base_em=None, hoje=None, top=3, tipo=None):
    """Resumo do mês e do recorte (distribuidoras e tipo de pessoa) em texto simples."""
    hoje = hoje or datetime.today()
    p = ind.painel(df, mes, distribuidoras, hoje.date() if isinstance(hoje, datetime) else hoje, tipo=tipo)
    escolhidas = ind._lista(distribuidoras)
    out = [f"📊 Monitor de Faturas — {DIAS_SEMANA[hoje.weekday()]}, {hoje.strftime('%d/%m/%Y')}",
           f"{MESES[int(mes[5:7]) - 1]}/{mes[:4]} · {recorte_txt(escolhidas, tipo)}"]
    if base_em:
        out.append(f'Base consultada em {_quando(base_em)}')

    avisos = []
    if p['situacao'] == 'em aberto':
        avisos.append('⏳ Mês corrente: ordens ainda sendo pagas e faturas sendo capturadas. Os números vão mudar até o fechamento.')
    elif p['situacao'] == 'futuro':
        avisos.append('⏳ Mês futuro: o SIGMA já cria as ordens como "aguardando fatura", então quase nada está pago.')
    if p['distribuidoras_sem_linha']:
        avisos.append('⚠️ Sem linha na view neste mês (fora do total): ' + ', '.join(p['distribuidoras_sem_linha']))
    if avisos:
        out += [''] + avisos

    if p['linhas_no_mes'] == 0:
        return '\n'.join(out + ['', 'Sem dado na view para este mês e recorte.'])

    for g in ind.GRUPOS:
        linhas = [l for l in (_linha_card(c, p) for c in ind.CARDS if c['grupo'] == g['id']) if l]
        if linhas:
            out += ['', g['titulo']] + linhas

    por_dist = ind.por_distribuidora(df, mes, tipo=tipo)['linhas']
    if escolhidas:
        por_dist = [l for l in por_dist if l['DISTRIBUIDORA'] in escolhidas]
    if len(por_dist) >= 2:
        destaques = _destaques(por_dist, top)
        if destaques:
            out += ['', f'🔎 Por distribuidora (as {min(top, len(por_dist))} que mais pedem atenção)'] + destaques
    return '\n'.join(out)
