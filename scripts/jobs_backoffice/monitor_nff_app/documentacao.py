"""Aba Documentações: como cada contrato funciona e como a conta do aluguel é feita.

Conteúdo estático, escrito a partir do PDF assinado do contrato (conferido em 10/12/2026) e do que a
validação da aba Contratos faz. NÃO consulta o Snowflake. Os parâmetros e os limites da validação vêm do
mesmo PARAMETROS de contratos.py, para não existirem duas versões dos números do contrato.

Para documentar um contrato novo: cadastre-o em contratos.PARAMETROS e acrescente uma função
`_secoes_<contrato>` aqui, registrando-a em DOCS. Cada seção é {id, titulo, aberta, blocos}; os tipos de
bloco que a tela sabe desenhar estão em _BLOCOS (ver ui/app.js, dcBloco).

A documentação é um resumo para consulta e NÃO substitui o contrato. Não copie para cá dados pessoais de
quem assinou (nomes, CPF, e-mail) nem dados bancários.
"""
import contratos

# tipos de bloco aceitos pela tela:
#   {"t": "p",       "texto": str}
#   {"t": "ul"|"ol", "itens": [str | [destaque, texto], ...]}
#   {"t": "formula", "linhas": [[rotulo, expressao], ...]}
#   {"t": "tabela",  "colunas": [str, ...], "linhas": [[str, ...], ...]}
#   {"t": "nota",    "texto": str}
_BLOCOS = ("p", "ul", "ol", "formula", "tabela", "nota")


def _br(v, casas=2):
    """1234.5 -> '1.234,50'"""
    return f"{v:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _rs(v):
    """-130895.9 -> '−R$ 130.895,90' (sinal antes do R$)"""
    return f"{'−' if v < 0 else ''}R$ {_br(abs(v))}"


def _p(texto):
    return {"t": "p", "texto": texto}


def _nota(texto):
    return {"t": "nota", "texto": texto}


def _exemplo(p):
    """Conta de um mês ILUSTRATIVO, com números redondos, usando os parâmetros do contrato. Não é um mês real."""
    base, meta = p["aluguel_fixo_base"], p["meta_mwh"]
    compensada, cusd, oem, piso_pct = 170.0, 45000.0, 0.0, 0.30
    fixo = base
    desempenho = compensada / meta
    parcela = fixo * (desempenho - 1)
    formula = fixo + parcela - cusd - oem
    piso = fixo * piso_pct - cusd - oem
    devido = max(formula, piso)
    return [
        ["Aluguel fixo do mês", f"R$ {_br(base)} (sem reajuste neste exemplo)"],
        ["Energia compensada no mês", f"{_br(compensada, 0)} MWh, contra a meta de {_br(meta, 0)} MWh"],
        ["Desempenho", f"{_br(compensada, 0)} ÷ {_br(meta, 0)} = {_br(desempenho * 100, 1)}%"],
        ["Parcela de performance", f"R$ {_br(fixo)} × ({_br(desempenho * 100, 1)}% − 100%) = {_rs(parcela)}"],
        ["CUSD (exemplo)", f"R$ {_br(cusd)}"],
        ["O&M (como na validação)", f"R$ {_br(oem)}"],
        ["Aluguel pela fórmula", f"R$ {_br(fixo)} {'−' if parcela < 0 else '+'} R$ {_br(abs(parcela))} − R$ {_br(cusd)} − R$ {_br(oem)} = {_rs(formula)}"],
        ["Piso do aluguel", f"R$ {_br(fixo)} × {_br(piso_pct * 100, 0)}% − R$ {_br(cusd)} − R$ {_br(oem)} = {_rs(piso)}"],
        ["Aluguel devido", f"o maior entre a fórmula e o piso = {_rs(devido)}"],
    ]


def _secoes_con_2025_59_gd():
    p = contratos.PARAMETROS["CON-2025-59-GD"]
    par = contratos._params("CON-2025-59-GD")
    return [
        {"id": "resumo", "titulo": "Resumo do contrato", "aberta": True, "blocos": [
            {"t": "ul", "itens": [
                ["Contrato:", "CON-2025-59-GD, Contrato de Locação de Imóvel, de 01/07/2025 (assinado eletronicamente em 03 e 04/07/2025)."],
                ["Locador:", "SUNO Energias Limpas FII, com a SUNO Gestora de Recursos como interveniente anuente (gestora do fundo)."],
                ["Locatária:", "Consórcio Omega GD 6 (a Serena)."],
                ["Objeto:", "locação da área de superfície, com as acessões e benfeitorias, do empreendimento de minigeração "
                            "distribuída em Itabira (MG), usina MG-SUN-01, 3,06 MWp / 2,40 MWac, GD I, na área da CEMIG. A "
                            "locação existe para os consorciados da Locatária compensarem energia no SCEE. O contrato diz "
                            "que não é comercialização de energia (cl. 1.3)."],
                ["Vigência:", "5 anos contados da primeira entrega de créditos de energia (cl. 2.1). A cláusula 6.1 fala em 5 anos "
                              "da assinatura: o texto é inconsistente nesse ponto. Prorrogável por igual período."],
                ["Em uma frase:", "a Serena paga ao locador um aluguel fixo reajustado pela tarifa, mais ou menos uma parcela que "
                                  "acompanha quanta energia da usina foi de fato compensada (e paga) pelos consorciados, menos "
                                  "o CUSD e o O&M."],
            ]},
        ]},
        {"id": "funciona", "titulo": "Como funciona, do mês de geração ao pagamento", "aberta": True, "blocos": [
            {"t": "ol", "itens": [
                ["Geração e injeção (mês M).", "A usina gera e injeta energia na rede da distribuidora."],
                ["Rateio.", "Todo mês, a contratada envia à distribuidora a lista de unidades consumidoras (UCs) dos consorciados e "
                            "quanto dos créditos vai para cada uma (Anexo II, 2.3)."],
                ["Compensação (mês M+1).", "No ciclo de faturamento seguinte ao da injeção, a distribuidora compensa os créditos nas "
                                           "faturas das UCs. A contratada lê as faturas e confirma a compensação (Anexo II, 2.4)."],
                ["Cobrança dos consorciados.", "Confirmada a compensação, a contratada emite os boletos aos consorciados, com o vencimento "
                                               "da fatura da distribuidora (Anexo II, 2.4)."],
                ["Relatório de pagamentos.", "Recebidas as contribuições, a contratada entrega ao locador o relatório dos pagamentos até "
                                             "5 dias úteis depois do dia 25 de cada mês (Anexo II, 2.5)."],
                ["Recibo e nota.", "O locador envia o recibo do aluguel do mês em até 5 dias úteis do relatório (Anexo II, 2.6); as "
                                   "notas fiscais vão para os e-mails indicados no contrato (cl. 2.12)."],
                ["Pagamento do aluguel.", "A Locatária paga o Valor de Locação até o dia 30 do mês seguinte à entrega dos créditos, "
                                          "conforme recebe dos consorciados (cl. 2.8). A cobrança só é exigível 30 dias depois da "
                                          "primeira compensação efetiva (Anexo II, 2.1)."],
            ]},
            _nota("Pelo contrato o aluguel acompanha o que os consorciados PAGARAM, não só o que foi compensado (cl. 2.4). "
                  "Essa é a maior diferença entre o contrato e o que a validação consegue calcular hoje."),
        ]},
        {"id": "calculo", "titulo": "O cálculo do aluguel (Anexo II)", "aberta": True, "blocos": [
            {"t": "formula", "linhas": [
                ["Aluguel fixo", f"R$ {_br(p['aluguel_fixo_base'])} × reajuste do mês (1 até jul/2026; 1,0522 a partir de ago/2026). O contrato "
                                 "reajusta pela tarifa compensável; a validação segue a planilha do backoffice, que digita o reajuste"],
                ["Desempenho", f"Energia real (P_real) ÷ Performance alvo (P_alvo = {_br(p['meta_mwh'], 0)} MWh)"],
                ["Parcela de performance", "Aluguel fixo × (Desempenho − 100%)"],
                ["Aluguel pela fórmula", "Aluguel fixo + Parcela de performance − CUSD  (− O&M, cl. 3.1 ix)"],
                ["Piso do aluguel", "Aluguel fixo × 30% − CUSD  (− O&M): o mínimo que a planilha do backoffice paga"],
                ["Aluguel devido", "o maior entre o Aluguel pela fórmula e o Piso"],
            ]},
            _p("Na prática, a fórmula dá Aluguel fixo × Desempenho − CUSD − O&M: acima da meta o aluguel passa do fixo, "
               "abaixo cai proporcionalmente, e nunca fica abaixo do piso. A P_real é a energia efetivamente compensada nas "
               "faturas dos consorciados no mês de competência (Anexo II, 1.1.2)."),
            {"t": "ul", "itens": [
                ["Resultado negativo (cl. 2.4.2).", "Se a performance for tão baixa que a conta dê valor negativo, o aluguel do mês é reduzido pelo locador."],
                ["Primeiro e último mês (cl. 2.5).", "A parcela fixa e a de performance são calculadas pro rata die."],
                ["Performance entre meses (cl. 2.4.1).", "A diferença de performance de um mês pode ser usada para compensar os seguintes."],
                ["Reajuste (cl. 2.6 e Anexo II).", "Acompanha os reajustes tarifários da ANEEL; no cálculo isso é o Fator de reajuste."],
            ]},
            {"t": "p", "texto": "Exemplo ILUSTRATIVO, com números redondos (não é um mês real):"},
            {"t": "formula", "linhas": _exemplo(p)},
        ]},
        {"id": "parametros", "titulo": "Parâmetros do contrato usados na conta", "aberta": False, "blocos": [
            {"t": "tabela", "colunas": ["Parâmetro", "Valor", "Origem"],
             "linhas": [[i["rotulo"], i["valor"], "do contrato" if i["de"] == "contrato" else "premissa da validação"]
                        for i in par["itens"]]},
            _nota("Digitados à mão a partir do contrato: não existe cadastro de contratos de locação no Snowflake. "
                  "Estão no dbt (stg_02_contrato_parametros) e espelhados em contratos.py."),
        ]},
        {"id": "prazos", "titulo": "Prazos, multas e rescisão (resumo do contrato)", "aberta": False, "blocos": [
            {"t": "ul", "itens": [
                ["Prazo de pagamento.", "Dia 30 do mês seguinte à entrega dos créditos (cl. 2.8)."],
                ["Atraso da Locatária.", "Multa de 2% mais juros de 1% ao mês, pro rata die (cl. 2.9.1). Mora acima de 60 dias permite ao "
                                         "locador pedir o descadastramento das UCs (cl. 2.10) e rescindir com multa (cl. 6.2 ii)."],
                ["Multa de rescisão.", "20% do aluguel do período remanescente, para quem der causa (cl. 6.2) ou em rescisão imotivada, "
                                       "que exige aviso prévio de 12 meses (cl. 6.2.1)."],
                ["Sem penalidade.", "Mútuo acordo, impedimento da distribuidora, força maior, mudança de lei sem novo acordo e "
                                    "desapropriação, entre outros (cl. 6.3)."],
                ["Ocupação mínima (cl. 6.3.1).", "O locador pode notificar a rescisão sem penalidade se a energia compensada (ou paga) ficar "
                                                 "abaixo de patamares que sobem com o tempo: 50% até o 9º mês, 75% do 10º ao 18º e 95% a "
                                                 "partir do 19º. A Locatária pode então manter a locação por 150 dias pagando 50%, 75% ou "
                                                 "95% do valor devido, ou rescindir."],
                ["Antecipação (cl. 2.13).", "Nos 6 primeiros meses o locador tem direito a antecipação de até 30% do aluguel fixo; o saldo "
                                            "é descontado a partir dos pagamentos do 7º mês."],
                ["Tributos (cl. 2.7).", "O valor já considera os tributos da data da assinatura; mudanças de tributo são ajustadas pelo "
                                        "efeito real, mas a cl. 2.7.1 diz que reformas tributárias não reajustam o valor."],
            ]},
            _nota("Este quadro é um resumo. A aba Contratos NÃO valida prazo, multa nem ocupação mínima: só o valor do aluguel. "
                  "A redação da ocupação mínima é ambígua em alguns trechos; consulte o jurídico antes de aplicar."),
        ]},
        {"id": "fontes", "titulo": "De onde vêm os números na validação", "aberta": False, "blocos": [
            {"t": "tabela", "colunas": ["O que", "De onde vem", "Observação"], "linhas": [
                ["Energia injetada e CUSD", "usinas_geracao (a mesma base do monitor NFF)",
                 "CUSD = total da fatura da distribuidora da usina, do mês anterior ao mês do contrato"],
                ["Tarifa compensável", "v_tarifas_simplificadas (TE e TUSD da ANEEL)",
                 "Só referência: não entra no aluguel (a planilha do backoffice não a usa)"],
                ["UCs dos consorciados", "v_hist_rateio",
                 "União dos rateios dos últimos 3 meses, porque o rateio de um mês pode vir parcial"],
                ["Energia compensada", "v_pnl_gd (fattureweb_saldos)",
                 "Por UC, na fatura do mês seguinte ao da geração"],
                ["Valor pago", "DW_AP_INVOICE_CF (contas a pagar, Oracle)",
                 "Faturas do fornecedor somadas por mês de competência: o mês anterior ao da criação da fatura"],
                ["Parâmetros do contrato", "stg_02_contrato_parametros (dbt)", "Digitados à mão do contrato"],
                ["A conta e o status", "view V_VALIDACAO_CONTRATO", "O app só lê e mostra; não calcula"],
            ]},
        ]},
        {"id": "status", "titulo": "Como ler o status de cada mês", "aberta": False, "blocos": [
            {"t": "tabela", "colunas": ["Status", "Significa"], "linhas": [
                ["OK", "O pago ficou a até 5% do devido (o maior entre a fórmula e o piso)."],
                ["Atenção", "Diferença entre 5% e 15%."],
                ["Divergente", "Diferença acima de 15%, para mais ou para menos."],
                ["Aguardando compensação", "As faturas dos consorciados que compensam o mês ainda estão chegando; comparar agora daria divergência falsa."],
                ["Aguardando pagamento", "O aluguel do mês ainda não foi lançado no contas a pagar (ele entra no mês seguinte)."],
                ["Sem fatura no AP", "O mês já devia ter sido lançado e não há fatura."],
                ["Sem dado", "Falta CUSD ou compensação para calcular o devido."],
            ]},
            _nota("O status compara o pago com a fórmula, com as premissas da aba Contratos. Diferença não é prova de erro no pagamento: é um ponto para conferir."),
        ]},
        {"id": "limites", "titulo": "O que a validação cobre e o que não cobre", "aberta": False, "blocos": [
            {"t": "ul", "itens": [[i["destaque"], i["texto"]] for i in par["entra"]]},
            {"t": "p", "texto": "O que NÃO entra, e o efeito:"},
            {"t": "ul", "itens": [[i["destaque"], i["texto"]] for i in par["nao_entra"]]},
            _nota(par["nota"] or ""),
        ]},
        {"id": "glossario", "titulo": "Glossário", "aberta": False, "blocos": [
            {"t": "tabela", "colunas": ["Termo", "O que é"], "linhas": [
                ["Aluguel fixo", "Parte fixa do Valor de Locação: R$ 233.431,42, com o reajuste digitado na planilha de conferência."],
                ["Piso do aluguel", "30% do aluguel fixo menos o CUSD: o menor valor que se paga no mês, mesmo com a performance baixa."],
                ["Parcela de performance", "Parte que sobe ou desce conforme a energia compensada em relação à meta."],
                ["Performance alvo (meta)", "368 MWh por mês, da projeção PVSyst P95 (Anexo I)."],
                ["Energia injetada", "O que a usina colocou na rede no mês."],
                ["Energia compensada", "O que a distribuidora abateu nas faturas das UCs dos consorciados."],
                ["Mês do contrato", "O \"mês referência\" da planilha de conferência do backoffice: um mês depois da fatura da "
                                    "distribuidora da usina. O CUSD do mês é o \"Total Fatura\" da linha do mês anterior (coluna "
                                    "Mês Geração) da aba Faturas - Usinas: ago/26 usa o CUSD de jul/26."],
                ["CUSD", "Termo da fórmula, sem definição no contrato; na validação, a fatura da distribuidora da usina."],
                ["Tarifa compensável", "TE + TUSD com ICMS, sem PIS/COFINS: o que o contrato chama de tarifa B3. Só referência na validação."],
                ["Rateio", "Lista de UCs dos consorciados e a fatia dos créditos de cada uma, enviada à distribuidora."],
                ["UC", "Unidade consumidora (o ponto de consumo de cada consorciado)."],
                ["SCEE", "Sistema de Compensação de Energia Elétrica (REN 1.000/2021 e Lei 14.300/2022)."],
                ["GD I", "Enquadramento da geração distribuída nas regras da Lei 14.300/2022."],
            ]},
        ]},
    ]


# contrato -> função que monta as seções. Contrato sem entrada aqui não aparece na aba.
DOCS = {
    "CON-2025-59-GD": _secoes_con_2025_59_gd,
}


def listar():
    """Contratos documentados, para o filtro da aba."""
    return {
        "contratos": [
            {"id": cid,
             "acronimo": contratos.PARAMETROS.get(cid, {}).get("acronimo"),
             "nome": contratos.PARAMETROS.get(cid, {}).get("nome") or cid}
            for cid in DOCS
        ]
    }


def obter(contrato_id):
    """Documentação de um contrato: título e seções (só conteúdo, sem acesso a banco)."""
    if contrato_id not in DOCS:
        raise ValueError(f"Contrato sem documentação: {contrato_id!r}.")
    nome = contratos.PARAMETROS.get(contrato_id, {}).get("nome") or contrato_id
    secoes = DOCS[contrato_id]()
    for s in secoes:
        for b in s["blocos"]:
            assert b["t"] in _BLOCOS, f"bloco desconhecido: {b['t']}"
    return {
        "id": contrato_id,
        "titulo": f"{nome} ({contrato_id})",
        "fonte": "Resumo do contrato assinado (PDF, conferido em 10/12/2026). Não substitui o contrato.",
        "secoes": secoes,
    }
