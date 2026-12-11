-- Monitor NFF (jobs_backoffice/monitor_nff_app). Insumo único do carregar_base() desde 07/12/2026.
--
-- A V_MONITOR_NFF (modelo dbt v_monitor_nff, repo serena-analytics/retail-backoffice) é o antigo
-- df_merged pronto: UMA LINHA POR NOTA (~2.400 linhas), juntando a âncora USINAS_GERACAO, o
-- FattureWeb, o pagamento do Oracle (V_AP_ORACLE_NOVO_PIPE), o de/para de UC e o suplemento
-- FW+Oracle. Substitui as 4 queries que o app rodava e cruzava em pandas
-- (stg_query_monitor_usinas_geracao, stg_pagamentos_usinas, stg_fattureweb_usinas e
-- stg_hist_usina_livia). A regra de cada coluna está na documentação do modelo
-- (models/schemas/v_monitor_nff.yml); o recorte do mês, o Status e a escolha da linha exibida
-- continuam no app (monitor.montar_mes).
--
-- Colunas EXPLÍCITAS de propósito: coluna renomeada ou removida na view quebra aqui, com erro, em
-- vez de virar coluna vazia no painel. OUTRAS_VIAS_FW (as outras faturas da mesma nota no
-- FattureWeb, quando há 2ª via) vem junto, mas o painel ainda não a exibe.
--
-- GERACAO (09/12/2026, pedido da Neiva): as 9 ultimas colunas (MES_GERACAO ... SALDO_INCONSISTENTE)
-- sao da USINA no mes (usinas_geracao), nao da nota: vem na nota que a usinas_geracao escolheu para
-- o par usina/mes e fica nula nas notas do suplemento. So a aba Faturas - Usinas as exibe.
--
-- CODIGO_DE_BARRAS (09/12/2026, pedido da Neiva): a ultima coluna e da NOTA, so digitos (47 = boleto,
-- 48 = arrecadacao). E o da via exibida; se ela nao traz codigo, o da via mais recente da mesma nota
-- que traga (a recoleta do WEBCRAWLER costuma vir sem). So a aba Faturas - Usinas a exibe.
--
-- ORDER BY porque a ordem das linhas aparece no painel: é a ordem da lista 'NFF Adicionais'.
-- Âncora antes do suplemento, como no concat antigo.
SELECT
    ACRONIMO,
    NOTA_FISCAL,
    FONTE,
    UC,
    FATURA_ID,
    OUTRAS_VIAS_FW,
    DATA_DA_APRESENTACAO_DA_FATURA,
    DATA_APRES_FW,
    DATA_EMISSAO_FW,
    MES_REF_FW,
    DATA_INVOICE,
    DATA_REFERENCIA,
    DATA_CHEGADA,
    VENCIMENTO_FW,
    TOTAL_DA_FATURA,
    FATURA_VALOR,
    STATUS_NFF,
    DATA_NFF,
    DATA_DE_PAGAMENTO,
    PAGAMENTO,
    STATUS_INSTALLMENT,
    DATA_STATUS_INSTALLMENT,
    MES_GERACAO,
    INJETADO_FATURA_KWH_FATURA,
    CONSUMO_USINA_KWH_FATURA,
    SALDO_ACUMULADO_KWH_FATURA,
    INJETADO_FATURA_KWH_MANUAL,
    CONSUMO_USINA_KWH_MANUAL,
    SALDO_ACUMULADO_KWH_MANUAL,
    CREDITO_DISPONIVEL_KWH,
    SALDO_INCONSISTENTE,
    CODIGO_DE_BARRAS
FROM RETAIL_PROD.BACKOFFICE.V_MONITOR_NFF
ORDER BY FONTE DESC, ACRONIMO, DATA_CHEGADA, NOTA_FISCAL
