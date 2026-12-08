-- [30/11/2026] Trocado de RETAIL_DEV.BACKOFFICE.AP_ORACLE_VIEW para
-- RETAIL_PROD.BACKOFFICE.V_AP_ORACLE_NOVO_PIPE: o flow do Prefect 2 que alimentava a view
-- legada foi apagado em 26/11/2026 (a MONITORAMENTO_CUSD_AWS parou junto). Mesma troca que o
-- stg_pagamentos_usinas.sql ja tinha feito em 09/09/2026.
--
-- O QUALIFY devolve o grao da view legada (uma linha por nota): na view nova o INVOICENUMBER
-- nao e unico -- nota relancada aparece como 'Cancelada' (valor 0) + 'Validada' com o pagamento
-- real. Fica a linha nao cancelada e, entre essas, a mais recente (mesmo criterio do
-- NOTAS_DEDUP do stg_pagamentos_usinas.sql).
select
INVOICENUMBER AS NOTA_FISCAL,
INVOICEAMOUNT AS FATURA_VALOR,
-- UNIDADE_CONSUMIDORA AS NUMERO_DA_INSTALACAO,
PAYMENT_DATE AS DATA_DE_PAGAMENTO,
INVOICEDATE AS DATA_INVOICE
FROM RETAIL_PROD.BACKOFFICE.V_AP_ORACLE_NOVO_PIPE
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY INVOICENUMBER
    ORDER BY IFF(COALESCE(STATUS_INVOICE, '') = 'Cancelada', 1, 0),
             UPDATED_AT_INVOICE DESC
) = 1
