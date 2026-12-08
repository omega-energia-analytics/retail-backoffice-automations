-- Monitor de Faturas (jobs_backoffice/monitor_faturas_app). Insumo único do app.
--
-- A view já vem agregada: UMA LINHA POR MES_REFERENCIA + DISTRIBUIDORA (~420 linhas em
-- 04/12/2026, ~9 s). Por isso vem inteira, sem filtro: o app guarda em cache e fatia mês e
-- distribuidora em memória. As regras de cada coluna estão no COMMENT da própria view (modelo dbt
-- v_monitor_faturas) e estão resumidas no catálogo de indicadores.py.
--
-- Colunas EXPLÍCITAS de propósito: coluna renomeada ou removida na view quebra aqui, com erro,
-- em vez de virar um card vazio. Coluna nova na view não aparece no app até entrar aqui E no
-- catálogo (o teste test_catalogo_cobre_a_sql confere as duas pontas).
--
-- [08/12/2026] KWH_ENERGIA_DISPONIVEL deixou de ser lida: a Eli pediu para trocá-la por energia
-- faturada. A view ainda publica a coluna (sempre nula); sai da SELECT e do catálogo do app.
--
-- [04/12/2026] Trocado de RETAIL_DEV para RETAIL_PROD: a view foi promovida no mesmo dia em que
-- nasceu em DEV. A barra lateral do app mostra de qual banco está lendo (selo DEV/PROD).
SELECT
    MES_REFERENCIA,
    DISTRIBUIDORA,
    QTD_UCS_ATIVAS,
    QTD_FATURAS_PAGAS,
    VALOR_PAGO,
    PCT_PAGO_NO_PRAZO,
    VALOR_PAGO_NO_PRAZO,
    PCT_PAGO_FORA_DO_PRAZO,
    VALOR_PAGO_FORA_DO_PRAZO,
    VALOR_MULTA_POR_ATRASO,
    QTD_FATURAS_PAGAS_COM_COMPENSACAO,
    QTD_FATURAS_PAGAS_SEM_COMPENSACAO,
    VALOR_PAGO_COM_COMPENSACAO,
    VALOR_PAGO_SEM_COMPENSACAO,
    VALOR_TICKET_MEDIO_FATURAS,
    QTD_UCS_FATURADAS,
    PCT_FATURADO,
    VALOR_FATURADO,
    VALOR_PENDENTE_DE_PAGAMENTO,
    QTD_FATURAS_CADASTRO_DIVERGENTE,
    QTD_FATURAS_NAO_CAPTURADAS,
    VALOR_FATURAS_SERENA_RECEBIDO,
    VALOR_FATURAS_SERENA_PENDENTE_RECEBIMENTO,
    KWH_ENERGIA_INJETADA
FROM RETAIL_PROD.BACKOFFICE.V_MONITOR_FATURAS
