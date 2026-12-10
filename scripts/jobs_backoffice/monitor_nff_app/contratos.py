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

SQL = (
    "SELECT " + ", ".join(COLUNAS) +
    " FROM RETAIL_PROD.BACKOFFICE.V_VALIDACAO_CONTRATO ORDER BY CONTRATO_ID, MES_GERACAO"
)

# A view recalcula a cada consulta (lê a V_PNL_GD, que é pesada): ~15-20 s com o warehouse livre.
# A fila do warehouse conta no timeout; 180 s estourou com ele lotado (10/12/2026), então 300 s.
TIMEOUT_S = 300

# Status que entram nos totais de "pago x devido": os que de fato compararam o pago com a fórmula.
STATUS_AVALIADOS = ("OK", "ATENCAO", "DIVERGENTE")

# Os limites da validação (energia paga, O&M, data do pagamento) ficam num bloco fixo na tela
# (#ct-escopo, em ui/index.html), visível antes mesmo de validar. Mudou a view? Atualize lá.


def _valor(v):
    """Converte o que o conector devolve para algo que o JSON da tela aceita."""
    if isinstance(v, decimal.Decimal):
        return float(v)
    if isinstance(v, (datetime.datetime, datetime.date)):
        return v.isoformat()[:10]
    return v


def linha_de(registro):
    """Uma linha da view (tupla na ordem de COLUNAS) -> dict pronto para a tela."""
    return {c: _valor(v) for c, v in zip(COLUNAS, registro)}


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
            ordem.append({"id": cid, "acronimo": l["ACRONIMO"]})
            por_contrato[cid] = []
        por_contrato[cid].append(l)
    return {
        "linhas": linhas,
        "contratos": ordem,
        "resumos": {cid: resumir(ls) for cid, ls in por_contrato.items()},
        "validado_em": validado_em or datetime.datetime.now().isoformat(timespec="seconds"),
    }


class ContratosService:
    """Lê a V_VALIDACAO_CONTRATO. A conexão é criada na 1ª validação e reaproveitada."""

    def __init__(self):
        self._conn = None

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

    def validar(self):
        """Lê a view (que refaz a conta de todos os contratos e meses) e devolve o resumo para a tela."""
        try:
            cur = self._conexao().cursor()
            cur.execute(SQL, timeout=TIMEOUT_S)
            registros = cur.fetchall()
        except Exception as e:
            self._resetar_conexao()
            raise RuntimeError(_mensagem_de_erro(e)) from e
        return montar([linha_de(r) for r in registros])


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
