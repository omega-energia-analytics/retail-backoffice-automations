-- 2ª evidência de pagamento: a PARCELA do Oracle (AP_INSTALLMENTS), exposta pela
-- ap_oracle_view nas colunas aditivas STATUS_PAGAMENTO_INSTALLMENT / _COD.
--
-- Por que existe: stg_pagamentos.sql descobre pagamento só por PAYMENT_DATE (AP_PAYMENTS).
-- Quando o Oracle quita a parcela mas o pagamento não chega em AP_PAYMENTS, a fatura aparece
-- como "A pagar" mesmo paga. Em junho/2026 isso pegou 4 das 6 faturas de usina do mês.
--
-- Fica em arquivo SEPARADO de propósito: as colunas são novas na view e o monitor.py trata a
-- falha desta query como "degrau desligado" (ver carregar_base). Se estivessem dentro do
-- stg_pagamentos.sql, rodar contra uma view ainda não rebuildada derrubaria o monitor inteiro.
--
-- Filtros: só interessa a evidência POSITIVA de pagamento, e nota 'Cancelada' não conta —
-- pode carregar parcela 'Totalmente paga' de um lançamento anterior (nota relançada), como
-- aconteceu com a NFF 194412037 da GO-MNU-01.
--
-- [30/11/2026] Trocado de RETAIL_DEV.BACKOFFICE.AP_ORACLE_VIEW (flow do Prefect 2 apagado em
-- 26/11/2026) para RETAIL_PROD.BACKOFFICE.V_AP_ORACLE_NOVO_PIPE. Mesmo mapeamento do
-- stg_pagamentos_usinas.sql: STATUS_PAGAMENTO_INSTALLMENT (texto) nao existe na view nova, o
-- equivalente e STATUS_PAGAMENTO_INSTALLMENT_COD ('Y' == 'Totalmente paga'); e
-- UPDATED_AT_INSTALLMENT nao existe, o mais proximo e UPDATED_AT_PAYMENTS (~5% de divergencia
-- medida em 09/09/2026). O alias 'Totalmente paga' mantem o contrato com o monitor.py.
select
    INVOICENUMBER                AS NOTA_FISCAL,
    'Totalmente paga'            AS STATUS_INSTALLMENT,
    UPDATED_AT_PAYMENTS          AS DATA_STATUS_INSTALLMENT
FROM RETAIL_PROD.BACKOFFICE.V_AP_ORACLE_NOVO_PIPE
WHERE STATUS_PAGAMENTO_INSTALLMENT_COD = 'Y'
  AND COALESCE(STATUS_INVOICE, '') <> 'Cancelada'
