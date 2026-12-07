"""Contagem do mês e texto do "Resumo do dia" para colar no Teams.

Puro: recebe as linhas que o `monitor` já montou e devolve números / texto. Sem rede, sem
Snowflake, sem pywebview — por isso é testável (a `Api` não é).

`contar_mes` é a regra dos cards do Dashboard (era inline no `Api.resumo_dashboard`) e o texto
do resumo usa a MESMA função: um número que o card mostra e o texto contradiz seria pior que
não ter o texto. Os chips de Faturas (`FATURA_CHIPS` em app.js) seguem a mesma régua.
"""
from datetime import datetime

DIAS_SEMANA = ['segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado', 'domingo']
MESES = ['Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho',
         'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro']


def contar_mes(f):
    """Números do Dashboard para as linhas de um mês (`monitor.montar_mes`)."""
    total = len(f)
    chegou = sum(1 for x in f if x['Status'] == 'Chegou')
    chegou_atrasada = sum(1 for x in f if x['Status'] == 'Chegou atrasada')
    atrasadas = sum(1 for x in f if x['Status'] == 'Atrasada')
    pendentes = sum(1 for x in f if x['Status'] == 'Pendente')
    atrasadas_fw = sum(1 for x in f if x['Status'] == 'Atrasada' and x['Forma Recebimento'] == 'FW')
    proximas = sum(1 for x in f if x['Status'] == 'Pendente' and x.get('Dias Restantes') is not None and x['Dias Restantes'] <= 3)
    # Pago: só conta entre as que já chegaram
    ja_chegou = [x for x in f if x['Status'] in ('Chegou', 'Chegou atrasada')]
    pagas = sum(1 for x in ja_chegou if x.get('Pago'))
    # fatura de valor zero não tem o que pagar: sai do "A pagar" (ver montar_mes)
    zeradas = sum(1 for x in ja_chegou if not x.get('Pago') and x.get('Fatura Zerada'))
    # NFF cancelada no Oracle (sem versão válida da competência) também não é "a pagar"
    canceladas = sum(1 for x in ja_chegou if not x.get('Pago') and not x.get('Fatura Zerada')
                     and x.get('NFF Cancelada'))
    nao_pagas = len(ja_chegou) - pagas - zeradas - canceladas
    # prazo de pagamento (vencimento da fatura) já passou e não foi paga — mesma regra da coluna Prazo
    vencidas = [x for x in f if x.get('Situação Prazo') == 'Vencida']
    # a vencer em até DIAS_ALERTA_PRAZO dias (ver monitor._situacao_prazo)
    vence_logo = [x for x in f if x.get('Vence Logo')]
    soma = lambda xs: round(sum(x['Valor Fatura'] for x in xs if x.get('Valor Fatura') is not None), 2)
    return {
        "total_projetos": total,
        "chegou": chegou,
        "chegou_atrasada": chegou_atrasada,
        "atrasadas": atrasadas,
        "atrasadas_fw": atrasadas_fw,
        "pendentes": pendentes,
        "proximas_vencimento": proximas,
        "pagas": pagas,
        "nao_pagas": nao_pagas,
        "vencidas": len(vencidas),
        "vencidas_valor": soma(vencidas),
        "vence_logo": len(vence_logo),
        "vence_logo_valor": soma(vence_logo),
        "zeradas": zeradas,
        "canceladas": canceladas,
    }


# --- série dos cards (variação contra o mês anterior + minilinha) ---
def meses_ate(ano, mes, n):
    """Os `n` meses que terminam em ano/mes, do mais antigo ao escolhido: [(ano, mes), ...]."""
    fim = ano * 12 + (mes - 1)
    return [(i // 12, i % 12 + 1) for i in range(fim - n + 1, fim + 1)]


def situacao_mes(ano, mes, hoje):
    """'passado' (já fechou), 'aberto' (o mês de hoje) ou 'futuro'."""
    escolhido, atual = (ano, mes), (hoje.year, hoje.month)
    if escolhido < atual:
        return 'passado'
    return 'aberto' if escolhido == atual else 'futuro'


def serie_dashboard(ano, mes, meses_na_base, contar, n=12, hoje=None):
    """Contagens do Dashboard (`contar_mes`) dos `n` meses até ano/mes, para os cards.

    `contar(ano, mes)` devolve as contagens de um mês (a Api passa montar_mes + contar_mes).
    Mês fora da base vira None, buraco na linha e não zero: antes de a base começar o
    `montar_mes` poria toda usina como 'Atrasada'. `situacao` é a do mês escolhido.

    A UI mostra a variação SEM julgar (nem verde nem vermelho): os status são medidos contra
    hoje, então o mês mais velho sempre teve mais tempo para a fatura chegar e ser paga —
    "melhorou/piorou" entre dois meses seria o efeito do tempo, não da operação.
    """
    hoje = hoje or datetime.today()
    na_base = {(m['ano'], m['mes']) for m in meses_na_base}
    meses = meses_ate(ano, mes, n)
    return {
        "meses": [{"ano": a, "mes": m} for a, m in meses],
        "contagens": [contar(a, m) if (a, m) in na_base else None for a, m in meses],
        "situacao": situacao_mes(ano, mes, hoje),
    }


# --- texto do resumo ---
def _brl(v):
    """R$ 1.234,56 — sem depender do locale da máquina."""
    if v is None:
        return 'valor n/d'
    s = f"{abs(float(v)):,.2f}".replace(',', '§').replace('.', ',').replace('§', '.')
    return f"{'-' if v < 0 else ''}R$ {s}"


def _quando(iso):
    """'dd/mm HH:MM' de um ISO; vazio se não der para ler."""
    try:
        return datetime.fromisoformat(str(iso)).strftime('%d/%m %H:%M')
    except (TypeError, ValueError):
        return ''


def _plural(n, um, varios):
    return f"{n} {um if n == 1 else varios}"


def _bloco(titulo, linhas, fmt, max_linhas):
    """Título + até `max_linhas` itens + '… e mais N'. Texto longo vira parede no chat."""
    out = [titulo]
    out += [fmt(l) for l in linhas[:max_linhas]]
    if len(linhas) > max_linhas:
        out.append(f"• … e mais {len(linhas) - max_linhas} (veja o app)")
    return out


def _prazo(l):
    d = l.get('Dias Prazo')
    if l.get('Situação Prazo') == 'Vencida':
        return f"{abs(d)} d de atraso" if d is not None else 'vencida'
    if d is None:
        return 'a vencer'
    return 'vence hoje' if d == 0 else f"vence em {d} d"


def _item_cobranca(l):
    mes = l.get('Mês Painel') or ''
    mes_txt = f" · chegou em {mes[5:7]}/{mes[:4]}" if len(mes) == 7 else ''
    nff = f"NF {l['NFF']}" if l.get('NFF') else 'sem NF'
    return f"• {l['ACRONIMO']} · {nff} · {_brl(l.get('Valor Fatura'))} · {_prazo(l)}{mes_txt}"


def texto_resumo(resumo, mes_linhas, em_aberto, ano, mes, mudancas=None, hoje=None,
                 base_em=None, carga_fw=None, meses_janela=3, max_linhas=10):
    """Resumo do dia em texto simples (colável no Teams).

    - `resumo`: `contar_mes` do mês mostrado.
    - `mes_linhas`: `montar_mes` desse mês (para quem não chegou e as divergências).
    - `em_aberto`: `montar_em_aberto` da janela (vencidas e a vencer, de todos os meses).
    - `mudancas`: dado de `Api.resumo_mudancas` (ou None / sem `desde` = não há comparação).

    Texto simples de propósito: emoji e quebra de linha colam igual em qualquer lugar; negrito e
    tabela dependem de como o Teams interpreta a colagem. Cada seção só aparece se tem algo.
    """
    hoje = hoje or datetime.today()
    r = resumo
    out = [f"📊 Monitor NFF — {DIAS_SEMANA[hoje.weekday()]}, {hoje.strftime('%d/%m/%Y')}"]
    frescor = []
    if base_em:
        frescor.append(f"Base consultada em {_quando(base_em)}")
    if carga_fw:
        frescor.append(f"FattureWeb no Snowflake até {_quando(carga_fw)}")
    if frescor:
        out.append(' · '.join(frescor))

    chegaram = r['chegou'] + r['chegou_atrasada']
    out += ['', f"{MESES[mes - 1]}/{ano} — {_plural(r['total_projetos'], 'usina', 'usinas')}",
            f"• Chegaram: {chegaram}" + (f" ({r['chegou_atrasada']} depois da data esperada)" if r['chegou_atrasada'] else '')
            + f" · Pendentes: {r['pendentes']} · Atrasadas (não chegaram): {r['atrasadas']}",
            f"• Pagas: {r['pagas']} · A pagar: {r['nao_pagas']}"]

    vencidas = [l for l in em_aberto if l.get('Situação Prazo') == 'Vencida']
    logo = [l for l in em_aberto if l.get('Vence Logo')]
    soma = lambda xs: sum(x['Valor Fatura'] for x in xs if x.get('Valor Fatura') is not None)
    secoes = []
    if vencidas:
        secoes.append(_bloco(
            f"🔴 Vencidas — {len(vencidas)} ({_brl(soma(vencidas))}), últimos {meses_janela} meses",
            vencidas, _item_cobranca, max_linhas))
    if logo:
        secoes.append(_bloco(
            f"🟡 Vencem em até 2 dias — {len(logo)} ({_brl(soma(logo))})",
            logo, _item_cobranca, max_linhas))

    # quem não chegou, agrupado por distribuidora: é assim que se cobra (um contato por distribuidora)
    nao_chegou = [l for l in mes_linhas if l.get('Status') == 'Atrasada']
    if nao_chegou:
        por_dist = {}
        for l in nao_chegou:
            por_dist.setdefault(l.get('Distribuidora') or 'Sem distribuidora', []).append(l['ACRONIMO'])
        grupos = sorted(por_dist.items(), key=lambda kv: (-len(kv[1]), kv[0]))
        secoes.append(_bloco(
            f"📭 Ainda não chegaram (atrasadas) — {len(nao_chegou)}", grupos,
            lambda kv: f"• {kv[0]} ({len(kv[1])}): " + ', '.join(sorted(kv[1])[:12])
                       + (f" +{len(kv[1]) - 12}" if len(kv[1]) > 12 else ''),
            max_linhas))

    diverg = [l for l in mes_linhas
              if l.get('Divergência Valor') is not None and abs(l['Divergência Valor']) >= 0.01]
    if diverg:
        secoes.append(_bloco(
            f"⚠️ Valor diferente entre FattureWeb e Oracle — {len(diverg)}", diverg,
            lambda l: (f"• {l['ACRONIMO']} · NF {l.get('NFF') or '—'} · diferença "
                       f"{_brl(l['Divergência Valor'])} (Oracle {_brl(l.get('Valor Oracle'))})"),
            max_linhas))

    if mudancas and mudancas.get('desde'):
        m = mudancas
        itens = []
        if m.get('chegaram'):
            itens.append(_plural(m['chegaram'], 'fatura chegou', 'faturas chegaram'))
        if m.get('pagas'):
            itens.append(_plural(m['pagas'], 'fatura paga', 'faturas pagas'))
        nv = len(m.get('novas_vencidas') or [])
        if nv:
            itens.append(_plural(nv, 'ficou vencida', 'ficaram vencidas'))
        if m.get('valor_mudou'):
            itens.append(_plural(m['valor_mudou'], 'valor alterado', 'valores alterados'))
        secoes.append([f"🔄 Desde a última abertura ({_quando(m['desde'])}): "
                       + (' · '.join(itens) if itens else 'nada mudou')])

    if not (vencidas or logo or nao_chegou or diverg):
        out += ['', '✅ Sem vencidas, nada vencendo em até 2 dias e nenhuma fatura atrasada.']
    for s in secoes:
        out += [''] + s
    return '\n'.join(out)
