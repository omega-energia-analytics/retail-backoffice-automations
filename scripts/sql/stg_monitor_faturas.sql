-- Monitor de Faturas (jobs_backoffice/monitor_faturas_app). Insumo único do app.
--
-- A view já vem agregada: UMA LINHA POR MES_REFERENCIA + DISTRIBUIDORA + TIPO_PESSOA (PF/PJ). Por isso
-- vem inteira, sem filtro: o app guarda em cache e fatia mês, distribuidora e tipo em memória. As
-- regras de cada coluna estão no COMMENT da própria view (modelo dbt v_monitor_faturas) e estão
-- resumidas no catálogo de indicadores.py.
--
-- Colunas EXPLÍCITAS de propósito: coluna renomeada ou removida na view quebra aqui, com erro,
-- em vez de virar um card vazio. Coluna nova na view não aparece no app até entrar aqui E no
-- catálogo (confira as duas pontas à mão: os testes automatizados foram removidos em 09/12/2026).
--
-- [08/12/2026] Pedidos da Eli: TIPO_PESSOA entra no grão (filtro PF/PJ); entram a energia faturada e as
-- colunas de APOIO das médias por fatura e do "% da energia faturada" (o app calcula as razões, ver
-- RAZOES em indicadores.py). VALOR_TICKET_MEDIO_FATURAS (reservada, sempre nula) e KWH_ENERGIA_DISPONIVEL
-- (a Eli pediu para trocá-la por energia faturada) deixaram de ser lidas; a view ainda as publica.
--
-- [09/12/2026] Pedidos da Eli: entram KWH_ENERGIA_NAO_FATURADA (custo de disponibilidade), KWH_CONSUMO_PAGAS e
-- VALOR_PAGO_COM_CONSUMO (custo médio por kWh = valor pago das faturas com consumo ÷ consumo da UC).
--
-- [04/12/2026] Trocado de RETAIL_DEV para RETAIL_PROD: a view foi promovida no mesmo dia em que
-- nasceu em DEV. A barra lateral do app mostra de qual banco está lendo (selo DEV/PROD).
--
-- [09/12/2026] A view com o grão por tipo e as colunas novas já está em RETAIL_PROD e foi validada lá. Para
-- testar uma mudança de view antes de promovê-la, troque o FROM abaixo por RETAIL_DEV (e volte antes de
-- commitar).
SELECT
    MES_REFERENCIA,
    DISTRIBUIDORA,
    TIPO_PESSOA,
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
    QTD_UCS_FATURADAS,
    PCT_FATURADO,
    VALOR_FATURADO,
    VALOR_PENDENTE_DE_PAGAMENTO,
    QTD_FATURAS_CADASTRO_DIVERGENTE,
    QTD_FATURAS_NAO_CAPTURADAS,
    VALOR_FATURAS_SERENA_RECEBIDO,
    VALOR_FATURAS_SERENA_PENDENTE_RECEBIMENTO,
    KWH_ENERGIA_INJETADA,
    KWH_ENERGIA_FATURADA,
    KWH_ENERGIA_NAO_FATURADA,
    KWH_ENERGIA_FATURADA_PAGAS_COM_COMPENSACAO,
    KWH_ENERGIA_FATURADA_PAGAS_SEM_COMPENSACAO,
    KWH_CONSUMO_PAGAS_COM_COMPENSACAO,
    KWH_CONSUMO_PAGAS_SEM_COMPENSACAO,
    QTD_FATURAS_PAGAS_COM_COMPENSACAO_COM_CONSUMO,
    QTD_FATURAS_PAGAS_SEM_COMPENSACAO_COM_CONSUMO,
    VALOR_PAGO_COM_CONSUMO,
    KWH_CONSUMO_PAGAS
FROM RETAIL_PROD.BACKOFFICE.V_MONITOR_FATURAS
