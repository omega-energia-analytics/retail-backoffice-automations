"""Aba Contratos: validação do aluguel dos contratos de arrendamento contra a fórmula do contrato.

O app NÃO calcula nada: a conta (fórmula do Anexo II com energia compensada, tarifa compensável e CUSD,
comparada com o que o contas a pagar lançou) mora na view dbt RETAIL_PROD.BACKOFFICE.V_VALIDACAO_CONTRATO
(modelo `v_validacao_contrato` do repo serena-analytics/retail-backoffice; a regra de cada coluna está em
`models/schemas/v_validacao_contrato.yml`). Aqui só se lê a view, se converte para JSON e se resume.

Colunas EXPLÍCITAS de propósito, como na V_MONITOR_NFF: coluna renomeada ou removida na view quebra a
leitura com erro claro, em vez de virar campo vazio na tela.

Acesso: role RETAIL_PROD_BACKOFFICE_V_VALIDACAO_CONTRATO_RO.
"""
import datetime
import decimal
import threading
import time
import uuid
from collections import Counter

# Ordem e nomes da view (26 colunas). STATUS_VALIDACAO e OBSERVACOES são as que a tela mostra com mais destaque.
COLUNAS = [
    "CONTRATO_ID", "ACRONIMO", "MES_GERACAO", "INJETADA_KWH", "COMPENSADA_KWH", "MES_RATEIO",
    "N_UCS_RATEIO", "N_UCS_COMPENSANDO", "TARIFA_COMPENSAVEL_MWH", "FATOR_REAJUSTE",
    "CUSD_FATURA_USINA", "OEM_MENSAL", "ALUGUEL_FIXO", "PARCELA_PERFORMANCE",
    "ALUGUEL_DEVIDO_COMPENSADA", "ALUGUEL_DEVIDO_INJETADA", "PAGO_SUNO", "N_FATURAS_AP",
    "MES_REF_AP_ORIGEM", "DIFERENCA_RS", "DIFERENCA_PCT", "ENERGIA_IMPLICITA_MWH",
    "FATURADO_COM_COMPENSACAO", "RECEBIDO_CONSORCIADOS", "STATUS_VALIDACAO", "OBSERVACOES",
]

# Colunas opcionais: número, data de criação e valor de cada fatura do contas a pagar do mês (listas alinhadas,
# separadas por "; "). Servem para conferir o pago no Oracle. Se a view do PROD ainda não as tiver (a promoção do
# dbt vem antes do app), a leitura segue e elas ficam vazias; as de COLUNAS continuam obrigatórias.
# MES_CONTRATO também é opcional: é o mês da competência do contrato (o da planilha de conferência), MES_GERACAO + 1
# mês. Quando a view o traz, ele vira o mês mostrado (ver linha_de); sem ele, o mês segue o MES_GERACAO de antes.
# ALUGUEL_FORMULA e PAGAMENTO_MINIMO abrem a conta do mês em fórmula e piso (o devido é o maior dos dois).
COLUNAS_OPCIONAIS = ["FATURAS_AP_NUMEROS", "FATURAS_AP_CRIACAO", "FATURAS_AP_VALORES", "MES_CONTRATO",
                     "ALUGUEL_FORMULA", "PAGAMENTO_MINIMO"]

# Um contrato por validação (o escolhido no seletor). %s = CONTRATO_ID, via bind do conector.
# SELECT * porque as colunas são lidas pelo NOME (ver linha_de), não pela posição.
SQL = (
    "SELECT * FROM RETAIL_PROD.BACKOFFICE.V_VALIDACAO_CONTRATO WHERE CONTRATO_ID = %s ORDER BY MES_GERACAO"
)

# A view recalcula a cada consulta (lê a V_PNL_GD, que é pesada): ~15-20 s com o warehouse livre.
# A fila do warehouse conta no timeout; 180 s estourou com o warehouse lotado (10/12/2026), então 300 s.
TIMEOUT_S = 300

# Status que entram nos totais de "pago x devido": os que de fato compararam o pago com a fórmula.
STATUS_AVALIADOS = ("OK", "ATENCAO", "DIVERGENTE")

# Os limites da validação (energia paga, O&M, data do pagamento etc.) moram em PARAMETROS, por contrato
# (chaves entra / nao_entra), e aparecem no painel recolhido da aba. Mudou a view? Atualize lá.


# Parâmetros mostrados na tela, por contrato. É um ESPELHO do que está digitado no dbt, em
# stg_02_contrato_parametros (serena-analytics/retail-backoffice): não existe cadastro de contratos no
# Snowflake (busca de 10/12/2026), então a entrada é manual de qualquer jeito. Mudou lá, mude aqui.
# `de`: "contrato" = cláusula do contrato; "validação" = premissa nossa, que não vem do contrato.
# aluguel_fixo_base / tarifa_base_mwh também servem à conferência contra a view (ver _conferir).
PARAMETROS = {
    "CON-2025-59-GD": {
        # como a pessoa reconhece o contrato (o número sozinho não diz nada); aparece no seletor, na
        # linha de info e no export. `locador` rotula a coluna do valor pago.
        "nome": "SUNO · UFV Itabira",
        "locador": "SUNO",
        "acronimo": "MG-SUN-01",
        # Escopo da conta DESTE contrato (o que entra e o que não entra), mostrado no painel de
        # parâmetros para o status não ser lido como mais do que é. Cada item: (destaque, texto).
        # Se a view passar a ter uma dessas fontes (energia paga, O&M, data do pagamento), atualize aqui.
        # Conferido contra o PDF assinado do contrato em 10/12/2026 (cláusulas citadas abaixo).
        "entra": [
            ("Energia compensada",
             "nas faturas dos consorciados, no mês de referência (um mês depois da fatura da usina; Anexo II, 2.4). "
             "As UCs são as dos rateios dos últimos 3 meses."),
            ("CUSD",
             "a fatura da distribuidora da usina, a do mês anterior ao de referência (a mesma coluna CUSD da planilha "
             "de conferência). O contrato só escreve \"CUSD\" na fórmula, sem definir: usamos essa fatura."),
            ("Piso do aluguel",
             "30% do aluguel fixo menos o CUSD (aba Dados da planilha de conferência do backoffice). O devido é o "
             "maior entre a fórmula e o piso: nos 3 primeiros meses a fórmula dava negativo e o pago foi o piso."),
            ("Valor pago",
             "as faturas de arrendamento do locador lançadas no contas a pagar (Oracle), no mês seguinte ao de "
             "referência: a competência é o mês anterior ao da criação da fatura."),
        ],
        "nao_entra": [
            ("Energia paga pelos consorciados.",
             "O contrato remunera a energia compensada e paga (cl. 2.4 e 2.8), mas não há fonte do pago por UC. "
             "Usa-se a compensada, então a inadimplência não é descontada e o devido tende a ficar para cima. "
             "O Anexo II (2.5) prevê um relatório mensal de pagamentos dos consorciados: se ele for obtido, é a fonte."),
            ("O&M.",
             "A fórmula do Anexo II não tem O&M, mas a cláusula 3.1 (ix) manda descontar do locador o O&M que a "
             "Locatária paga à empresa contratada. O valor não está no contrato: entra como R$ 0, e o devido fica "
             "acima do correto."),
            ("Data do pagamento.",
             "O contas a pagar não traz a data, só se está paga. O prazo do contrato (dia 30 do mês seguinte, "
             "cl. 2.8) não é validado, só o valor."),
            ("Antecipação (cl. 2.13).",
             "Não há janela própria: o piso de 30% vale em todos os meses, como na planilha de conferência. O saldo "
             "da antecipação, que o contrato manda descontar a partir do 7º mês, não é modelado."),
            ("Energia compensada da planilha.",
             "A planilha de conferência usa a energia compensada do relatório de geração compartilhada da CEMIG "
             "(consumo das UCs recebedoras menos a disponibilidade por classe), que chega por arquivo e não está no "
             "Snowflake. O nosso número vem do PNL e fica abaixo dele em dez/25 a jun/26 (10 a 30 MWh por mês) e em "
             "out/26 (UCs que saíram da base mas a CEMIG ainda compensa: ~21 MWh). É a principal origem das "
             "divergências que sobram."),
            ("Meta após 12 meses.",
             "O Anexo I permite ajustar a tabela de performance alvo por acordo depois de 12 meses. Usamos 368 MWh "
             "em todos os meses: se houve ajuste, o cálculo a partir de jul/26 pode estar desatualizado."),
            ("Compensação de performance entre meses (cl. 2.4.1).",
             "A diferença de performance de um mês pode ser usada nos seguintes. Não é modelado."),
            ("Reajuste pela tarifa.",
             "O Anexo II reajusta o aluguel fixo pela tarifa compensável, mas a planilha de conferência, que "
             "reproduz o pago, usa o valor base com o reajuste digitado (+5,22% a partir de ago/2026, que segue "
             "valendo; o de out/26 foi pago depois, em nota complementar). Seguimos a planilha; a tarifa do mês "
             "fica só como referência."),
        ],
        "nota": "O status diz se o valor pago bate com a fórmula com essas premissas. Diferença não é prova de "
                "erro no pagamento: é um ponto para conferir.",
        "aluguel_fixo_base": 233431.42,
        "tarifa_base_mwh": 1056.97,
        "meta_mwh": 368,  # só para o exemplo da aba Documentações; a conta de verdade é a da view
        "itens": [
            ("Contrato", "CON-2025-59-GD, locação da UFV Itabira (MG-SUN-01)", "contrato"),
            ("Locador", "SUNO Energias Limpas FII", "contrato"),
            ("Início", "01/07/2025", "contrato"),
            ("Aluguel fixo base", "R$ 233.431,42 por mês (cl. 2.2 e Anexo II); reajuste digitado na planilha: "
                                  "+5,22% a partir de ago/2026", "contrato"),
            ("Meta de geração", "368 MWh por mês, em todos os meses (Anexo I, PVSyst P95); a parcela de "
                                "performance mede a compensada contra ela", "contrato"),
            ("Piso do aluguel", "30% do aluguel fixo menos o CUSD, em todos os meses (planilha de conferência); o "
                                "devido é o maior entre a fórmula e o piso", "validação"),
            ("Mês do contrato", "o \"mês referência\" da planilha de conferência: um mês depois da fatura da usina "
                                "(o CUSD de jul/26 é a linha de ago/26)", "validação"),
            ("Defasagem da compensação", "1 mês: a energia injetada em M aparece compensada nas faturas de M+1 "
                                         "(Anexo II, 2.4)", "contrato"),
            ("Prazo de pagamento", "dia 30 do mês seguinte à entrega dos créditos (cl. 2.8); não é validado", "contrato"),
            ("O&M", "R$ 0: a cl. 3.1 (ix) prevê o desconto, mas o valor não está no contrato", "validação"),
            ("Tolerâncias do status", "OK até 5% de diferença; Atenção até 15%; acima disso, Divergente", "validação"),
            ("Janela do rateio", "UCs dos rateios dos últimos 3 meses", "validação"),
        ],
    },
}

TOLERANCIA_ESPELHO = 0.005  # 0,5%: acima disso o espelho da tela não bate com o que a view usou


def _params(cid):
    """O que a tela mostra do contrato: parâmetros, o que entra / não entra na conta e a nota."""
    p = PARAMETROS.get(cid, {})
    par = lambda pares: [{"destaque": d, "texto": t} for d, t in pares]  # noqa: E731
    return {
        "itens": [{"rotulo": r, "valor": v, "de": d} for r, v, d in p.get("itens", [])],
        "entra": par(p.get("entra", [])),
        "nao_entra": par(p.get("nao_entra", [])),
        "nota": p.get("nota"),
    }


def _br(v):
    """1234.5 -> '1.234,50'"""
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _conferir(cid, linhas):
    """Avisos se o espelho de PARAMETROS não bate com a view (o aluguel base é recuperável das linhas:
    fixo ÷ fator)."""
    p = PARAMETROS.get(cid)
    if p is None:
        return ["Este contrato não tem parâmetros cadastrados no app (contratos.py): a tela não "
                "mostra o que a conta usou."]
    avisos = []
    amostra = next((l for l in linhas if l.get("FATOR_REAJUSTE") and l.get("ALUGUEL_FIXO") is not None), None)
    if amostra is None:
        return avisos
    fator = amostra["FATOR_REAJUSTE"]
    for rotulo, na_view, na_tela in (
        ("aluguel fixo base", amostra["ALUGUEL_FIXO"] / fator, p["aluguel_fixo_base"]),
    ):
        if abs(na_view - na_tela) > TOLERANCIA_ESPELHO * na_tela:
            avisos.append(
                f"Os parâmetros desta tela estão desatualizados: a view usou {rotulo} "
                f"{_br(na_view)} e a tela mostra {_br(na_tela)}. Atualize PARAMETROS no contratos.py."
            )
    return avisos


def _valor(v):
    """Converte o que o conector devolve para algo que o JSON da tela aceita."""
    if isinstance(v, decimal.Decimal):
        return float(v)
    if isinstance(v, (datetime.datetime, datetime.date)):
        return v.isoformat()[:10]
    return v


def linha_de(registro, nomes=None):
    """Uma linha da view -> dict pronto para a tela.

    Sem `nomes`, a tupla vem na ordem de COLUNAS. Com `nomes` (cursor.description), as colunas são lidas pelo nome:
    falta de uma de COLUNAS é erro claro; falta de uma de COLUNAS_OPCIONAIS só deixa o campo vazio."""
    if nomes is None:
        return {c: _valor(v) for c, v in zip(COLUNAS, registro)}
    por_nome = dict(zip(nomes, registro))
    faltam = [c for c in COLUNAS if c not in por_nome]
    if faltam:
        raise RuntimeError(f"A view V_VALIDACAO_CONTRATO não traz as colunas esperadas: {', '.join(faltam)}.")
    linha = {c: _valor(por_nome.get(c)) for c in COLUNAS + COLUNAS_OPCIONAIS}
    if linha["MES_CONTRATO"]:
        # O mês da tela é o do contrato; o da view (mês de referência da fatura da distribuidora) fica à parte.
        linha["MES_FATURA_DISTRIBUIDORA"] = linha["MES_GERACAO"]
        linha["MES_GERACAO"] = linha["MES_CONTRATO"]
    return linha


def resumir(linhas):
    """Resumo de UM contrato: contagem por status e o total pago x devido dos meses avaliados."""
    por_status = Counter(l["STATUS_VALIDACAO"] for l in linhas)
    avaliadas = [
        l for l in linhas
        if l["STATUS_VALIDACAO"] in STATUS_AVALIADOS
        and l["PAGO_SUNO"] is not None and l["ALUGUEL_DEVIDO_COMPENSADA"] is not None
    ]
    pago = sum(l["PAGO_SUNO"] for l in avaliadas)
    devido = sum(l["ALUGUEL_DEVIDO_COMPENSADA"] for l in avaliadas)
    return {
        "total": len(linhas),
        "por_status": dict(por_status),
        "avaliados": len(avaliadas),
        "pago": pago,
        "devido": devido,
        "diferenca_rs": pago - devido,
        "diferenca_pct": (pago - devido) / devido if devido else None,
        "com_observacao": sum(1 for l in linhas if l["OBSERVACOES"]),
    }


def montar(linhas, validado_em=None):
    """Lista de linhas (dicts) -> o que a tela consome: linhas, resumo por contrato e a lista de contratos."""
    ordem = []
    por_contrato = {}
    for l in linhas:
        cid = l["CONTRATO_ID"]
        if cid not in por_contrato:
            p = PARAMETROS.get(cid, {})
            ordem.append({
                "id": cid,
                "acronimo": l["ACRONIMO"],
                # sem cadastro em PARAMETROS, cai no acrônimo da usina (melhor que só o número)
                "nome": p.get("nome") or l["ACRONIMO"] or cid,
                "locador": p.get("locador"),
            })
            por_contrato[cid] = []
        por_contrato[cid].append(l)
    return {
        "linhas": linhas,
        "contratos": ordem,
        "resumos": {cid: resumir(ls) for cid, ls in por_contrato.items()},
        "parametros": {
            cid: {**_params(cid), "avisos": _conferir(cid, ls)}
            for cid, ls in por_contrato.items()
        },
        "validado_em": validado_em or datetime.datetime.now().isoformat(timespec="seconds"),
    }


# Estados da consulta no Snowflake (nome do QueryStatus do conector) agrupados pelo que significam para quem espera.
# "QUEUED_REPARING_WAREHOUSE" é como o conector escreve; a grafia certa fica junto por segurança.
ESTADOS_FILA = {"QUEUED", "QUEUED_REPARING_WAREHOUSE", "QUEUED_REPAIRING_WAREHOUSE", "BLOCKED", "RESUMING_WAREHOUSE"}
ESTADOS_EXECUCAO = {"RUNNING"}
INTERVALO_S = 1.0  # de quanto em quanto tempo a consulta é perguntada


class _Cancelado(Exception):
    """A pessoa cancelou a leitura pelo botão."""


class ContratosService:
    """Lê a V_VALIDACAO_CONTRATO. A conexão é criada na 1ª validação e reaproveitada.

    A tela usa iniciar/status/cancelar: a consulta roda em segundo plano e o andamento (conectando, fila do
    warehouse, executando) fica visível, com o tempo de fila separado do de execução. `validar` é a leitura
    direta, que bloqueia até acabar (scripts e testes)."""

    def __init__(self):
        self._conn = None
        self._jobs = {}
        self._trava = threading.Lock()

    def _conexao(self):
        if self._conn is None:
            from utils.src_usinas import initialize_snowflake_connection
            self._conn = initialize_snowflake_connection()
        return self._conn

    def _resetar_conexao(self):
        try:
            if self._conn is not None:
                self._conn.close()
        except Exception:  # noqa: BLE001 — conexão já morta
            pass
        self._conn = None

    def validar(self, contrato_id):
        """Lê da view os meses do contrato escolhido (a conta já vem feita) e devolve o resumo para a tela."""
        if contrato_id not in PARAMETROS:
            raise ValueError(f"Contrato desconhecido: {contrato_id!r}. Escolha um da lista.")
        try:
            cur = self._conexao().cursor()
            cur.execute(SQL, (contrato_id,), timeout=TIMEOUT_S)
            registros = cur.fetchall()
            nomes = [d[0].upper() for d in cur.description]
        except Exception as e:
            self._resetar_conexao()
            raise RuntimeError(_mensagem_de_erro(e)) from e
        return montar([linha_de(r, nomes) for r in registros])

    # --- leitura em segundo plano, com andamento visível ---

    def iniciar(self, contrato_id):
        """Começa a leitura em segundo plano e devolve o id para acompanhar. Uma leitura por vez: clicar de novo
        no mesmo contrato devolve a que já está rodando."""
        if contrato_id not in PARAMETROS:
            raise ValueError(f"Contrato desconhecido: {contrato_id!r}. Escolha um da lista.")
        with self._trava:
            for j in self._jobs.values():
                if j["fim"] is None:
                    if j["contrato"] == contrato_id:
                        return j["id"]
                    raise ValueError("Já existe uma validação em andamento. Espere terminar ou cancele.")
            job = {
                "id": uuid.uuid4().hex[:12], "contrato": contrato_id, "inicio": time.monotonic(), "fim": None,
                "etapa": "conectando", "estado": "", "fila_s": 0.0, "exec_s": 0.0, "query_id": None,
                "cancelar": False, "resultado": None, "erro": None, "cancelado": False,
            }
            self._jobs[job["id"]] = job
        threading.Thread(target=self._rodar, args=(job,), daemon=True, name="contratos-validar").start()
        return job["id"]

    def cancelar(self, job_id):
        """Pede o cancelamento; quem cancela de fato é a própria leitura, no próximo intervalo."""
        job = self._jobs.get(job_id)
        if job is not None and job["fim"] is None:
            job["cancelar"] = True
        return {"cancelando": job is not None and job["fim"] is None}

    def status(self, job_id):
        """Andamento da leitura. Quando termina, devolve o resultado (ou o erro) uma única vez e esquece o job."""
        job = self._jobs.get(job_id)
        if job is None:
            raise ValueError("Esta validação não existe mais (o app foi reaberto?). Clique em Validar de novo.")
        concluido = job["fim"] is not None
        agora = job["fim"] if concluido else time.monotonic()
        out = {
            "concluido": concluido, "etapa": job["etapa"], "estado": job["estado"],
            "segundos": round(agora - job["inicio"], 1),
            "fila_s": round(job["fila_s"], 1), "exec_s": round(job["exec_s"], 1),
            "cancelado": job["cancelado"], "erro": job["erro"], "data": job["resultado"],
        }
        if concluido:
            with self._trava:
                self._jobs.pop(job_id, None)
        return out

    def _cancelar_consulta(self, conn, qid):
        try:
            conn.cursor().execute("SELECT SYSTEM$CANCEL_QUERY(%s)", (qid,))
        except Exception as e:  # noqa: BLE001 — a consulta pode já ter terminado
            print(f"[contratos] cancelamento da consulta {qid}: {e}", flush=True)

    def _rodar(self, job):
        """Corpo da thread: executa de forma assíncrona e vai anotando em que estado a consulta está."""
        try:
            job["etapa"] = "conectando"
            conn = self._conexao()
            cur = conn.cursor()
            job["etapa"] = "consultando"
            cur.execute_async(SQL, (job["contrato"],))
            qid = job["query_id"] = cur.sfqid
            t0 = ultimo = time.monotonic()
            while True:
                if job["cancelar"]:
                    self._cancelar_consulta(conn, qid)
                    raise _Cancelado()
                status = conn.get_query_status(qid)
                job["estado"] = status.name
                agora = time.monotonic()
                if status.name in ESTADOS_FILA:
                    job["fila_s"] += agora - ultimo
                elif status.name in ESTADOS_EXECUCAO:
                    job["exec_s"] += agora - ultimo
                ultimo = agora
                if not conn.is_still_running(status):
                    break
                if agora - t0 > TIMEOUT_S:
                    self._cancelar_consulta(conn, qid)
                    raise TimeoutError("timeout")
                time.sleep(INTERVALO_S)
            conn.get_query_status_throw_if_error(qid)
            job["etapa"] = "lendo"
            cur.get_results_from_sfqid(qid)
            registros = cur.fetchall()
            nomes = [d[0].upper() for d in cur.description]
            job["etapa"] = "montando"
            job["resultado"] = montar([linha_de(r, nomes) for r in registros])
        except _Cancelado:
            job["cancelado"] = True
            job["erro"] = "Validação cancelada."
        except TimeoutError:
            fila, exe = round(job["fila_s"]), round(job["exec_s"])
            causa = ("O warehouse estava ocupado: tente de novo mais tarde." if job["fila_s"] > job["exec_s"] else
                     "A consulta em si ficou mais lenta que o normal (costuma levar uns 20 s): tente de novo e, se repetir, "
                     "avise quem cuida da view.")
            job["erro"] = (f"A leitura passou de {TIMEOUT_S} s e foi cancelada ({fila} s na fila do warehouse, "
                           f"{exe} s executando). {causa}")
            self._resetar_conexao()
        except Exception as e:  # noqa: BLE001 — qualquer falha vira mensagem para a tela
            self._resetar_conexao()
            job["erro"] = _mensagem_de_erro(e) if not isinstance(e, RuntimeError) else str(e)
            print(f"[contratos] ERRO na validação em segundo plano: {type(e).__name__}: {e}", flush=True)
        finally:
            job["etapa"] = "fim"
            job["fim"] = time.monotonic()


def listar():
    """Contratos que o app sabe validar, para o seletor. Não consulta o banco: a lista vem de PARAMETROS
    (não existe cadastro de contratos no Snowflake), então o seletor já aparece preenchido ao abrir a aba."""
    return {
        "contratos": [
            {"id": cid, "acronimo": p.get("acronimo"), "nome": p.get("nome") or cid, "locador": p.get("locador")}
            for cid, p in PARAMETROS.items()
        ],
        "parametros": {cid: _params(cid) for cid in PARAMETROS},
    }


def _mensagem_de_erro(e):
    """Diz a causa provável. Timeout e permissão pedem ações opostas; a mensagem antiga sugeria role
    até quando o warehouse estava só ocupado (a fila conta no tempo do timeout)."""
    sqlstate = str(getattr(e, "sqlstate", "") or "")
    errno = getattr(e, "errno", None)
    texto = str(e).lower()
    if sqlstate == "57014" or errno == 604 or "timeout" in texto:
        return (
            f"A leitura da V_VALIDACAO_CONTRATO passou de {TIMEOUT_S} s e foi cancelada. Com o warehouse "
            "livre ela leva uns 20 s: provavelmente ele está ocupado (a fila conta no tempo). "
            "Tente de novo mais tarde."
        )
    if errno in (2003, 3001, 2043) or "insufficient privileges" in texto or "does not exist or not authorized" in texto:
        return (
            "Sem permissão para ler a V_VALIDACAO_CONTRATO. Peça a role "
            "RETAIL_PROD_BACKOFFICE_V_VALIDACAO_CONTRATO_RO."
        )
    return f"Não foi possível ler a V_VALIDACAO_CONTRATO ({type(e).__name__}: {e})."
