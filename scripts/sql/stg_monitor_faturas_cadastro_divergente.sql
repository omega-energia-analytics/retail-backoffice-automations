-- Monitor de Faturas (jobs_backoffice/monitor_faturas_app). Lista do botão "exportar" do card "Cadastro
-- divergente": as ordens do SIGMA que o card conta, uma por linha, para a tratativa.
--
-- É lida só quando alguém clica no botão (não na abertura do app), e vem inteira, sem filtro: são dezenas de
-- ordens por mês, e o app fatia mês, distribuidora e tipo em memória, com as mesmas regras do card. O número
-- de linhas do recorte tem que ser o do card; o app confere e avisa na tela quando não bate.
--
-- A view NÃO traz o nome do titular nem quem aprovou ou cancelou a ordem (decisão de 09/12/2026): só os
-- identificadores da ordem e da UC. O motivo da divergência é o texto que o SIGMA registra e pode juntar
-- mais de um erro, separados por vírgula.
--
-- Colunas EXPLÍCITAS de propósito, como na SQL do monitor: coluna renomeada ou removida na view quebra aqui,
-- com erro. O teste test_sql_da_lista_traz_as_colunas_de_ordens (tests/test_ordens.py) confere esta lista
-- contra ordens.COLUNAS.
SELECT
    MES_REFERENCIA,
    DISTRIBUIDORA,
    TIPO_PESSOA,
    UNIDADE_CONSUMIDORA,
    UNIDADE_CONSUMIDORA_CONSOLIDADO,
    ID_ORDEM_PAGAMENTO,
    VALOR_TOTAL,
    DATA_VENCIMENTO,
    MOTIVO_DIVERGENCIA
FROM RETAIL_PROD.BACKOFFICE.V_MONITOR_FATURAS_CADASTRO_DIVERGENTE
