"""Rede do Monitor de Faturas: conecta no Snowflake e lê a V_MONITOR_FATURAS.

É a ÚNICA parte cara do app (login no navegador + ~9 s de consulta). Tudo o que vem depois
(recorte de mês, de distribuidora, totais, variação) é pandas em memória, em `indicadores.py`.
Mesma divisão do monitor de NFF: rede em `carregar_view()`, regra fora dela.
"""
import os
import re

import pandas as pd
import snowflake.connector as snowflake
from dotenv import load_dotenv

# monitor_faturas_app -> jobs_backoffice -> scripts
SCRIPTS_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
ENV_PATH = os.path.join(SCRIPTS_ROOT, 'jobs_backoffice', '.env')
SQL_PATH = os.path.join(SCRIPTS_ROOT, 'sql', 'stg_monitor_faturas.sql')
# Lista das ordens do botão "exportar" do card Cadastro divergente (lida só no clique).
SQL_ORDENS_PATH = os.path.join(SCRIPTS_ROOT, 'sql', 'stg_monitor_faturas_cadastro_divergente.sql')

# A view inteira leva ~9 s (medido em 04/12/2026, warehouse livre). O teto é folgado para
# warehouse com fila, mas existe: sem ele a tela ficaria carregando para sempre.
TIMEOUT_S = 180


def ler_sql(caminho=None):
    with open(caminho or SQL_PATH, 'r', encoding='utf-8') as f:
        return f.read()


def nome_fonte(sql=None):
    """Objeto lido pelo app ('RETAIL_PROD.BACKOFFICE.V_MONITOR_FATURAS'), tirado do próprio .sql.

    A barra lateral mostra isso: quem olha o painel precisa saber se está vendo DEV ou PROD,
    e o .sql é a única fonte da verdade desse nome (trocar de banco é editar só ele)."""
    sem_comentario = re.sub(r'--[^\n]*', '', sql if sql is not None else ler_sql())
    m = re.search(r'\bFROM\s+([\w.$"]+)', sem_comentario, flags=re.IGNORECASE)
    return m.group(1).replace('"', '').upper() if m else '?'


def _conectar():
    load_dotenv(ENV_PATH)
    account, user = os.getenv('SF_ACCOUNT'), os.getenv('SF_USERNAME')
    if not account or not user:
        raise ValueError(f'Variáveis Snowflake ausentes (SF_ACCOUNT/SF_USERNAME) em {ENV_PATH}.')
    print(f'[fonte] conectando Snowflake (account={account}, user={user})...', flush=True)
    print('[fonte] >>> pode abrir o navegador para autenticar (externalbrowser) <<<', flush=True)
    return snowflake.connect(
        account=account,
        user=user,
        authenticator='externalbrowser',
        # O warehouse padrão do .env (SF_WAREHOUSE) vive com fila; dá para apontar este app para
        # outro sem mexer no dos demais.
        warehouse=os.getenv('MONITOR_FATURAS_WAREHOUSE') or os.getenv('SF_WAREHOUSE'),
        database=os.getenv('SF_DATABASE'),
        schema=os.getenv('SF_SCHEMA'),
        clientStoreTemporaryCredential=True,
    )


def _ler(sql):
    conn = _conectar()
    try:
        cur = conn.cursor()
        cur.execute(sql, timeout=TIMEOUT_S)
        df = cur.fetch_pandas_all()
    finally:
        conn.close()
    print(f'[fonte] {len(df)} linhas lidas de {nome_fonte(sql)}', flush=True)
    return pd.DataFrame(df)


def carregar_view():
    """A view inteira como DataFrame cru (tipos do conector; `indicadores.preparar` normaliza)."""
    return _ler(ler_sql())


def carregar_ordens():
    """A lista de ordens com cadastro divergente, crua (`ordens.preparar` normaliza). Só o botão do
    card chama isto: o app abre e funciona sem ela."""
    return _ler(ler_sql(SQL_ORDENS_PATH))
