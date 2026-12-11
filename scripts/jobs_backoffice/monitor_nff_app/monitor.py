import os
import socket
import sys
import threading
import warnings
import requests
import yaml
import numpy as np
import pandas as pd
import snowflake.connector as snowflake
from datetime import datetime, timedelta
from dotenv import load_dotenv

# sobe 2 níveis: monitor_nff_app -> jobs_backoffice -> retail-apps
RETAIL_APPS_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
sys.path.append(RETAIL_APPS_ROOT)

from utils.utils_usinas import log_error

warnings.filterwarnings("ignore", message="pandas only supports SQLAlchemy connectable.*")

PROJECT_ROOT = RETAIL_APPS_ROOT  # conf/ e sql/ ficam em retail-apps/

PROJETOS = [
    ['GUI02','PI-GUI-02','Equatorial PI',7,'FW'],
    ['UFV Santa Lucia I','SP-SLU-01','CPFL Paulista',11,'E-MAIL'],
    ['UFV Rincão','SP-RIN-01','CPFL Paulista',15,'E-MAIL'],
    ['UFV Boa Esperança do Sul II','SP-BES-02','CPFL Paulista',12,'E-MAIL'],
    ['UFV Dourado III','SP-DOR-03','CPFL Paulista',12,'E-MAIL'],
    ['UFV Descalvado I','SP-DES-01','CPFL Paulista',14,'E-MAIL'],
    ['UFV Altair I','SP-ALT-01','CPFL Paulista',11,'E-MAIL'],
    ['UFV Morro Agudo 101','SP-ATN-01','CPFL Paulista',19,'E-MAIL'],
    ['UFV Morro Agudo 102','SP-ATN-02','CPFL Paulista',18,'E-MAIL'],
    ['UFV Morro Agudo 103','SP-ATN-03','CPFL Paulista',18,'E-MAIL'],
    ['SERENA 01','PI-SRN-01','Equatorial PI',9,'N/A'],
    ['JUNCO','PI-JCO-01','Equatorial PI',7,'N/A'],
    ['UFV Araraquara IV','SP-ARQ-04','CPFL Paulista',13,'E-MAIL'],
    ['UFV Araraquara III','SP-ARQ-03','CPFL Paulista',19,'E-MAIL'],
    ['UFV Piacatu I','SP-PIA-01','CPFL Paulista',13,'E-MAIL'],
    ['UFV Guapó 1','GO-HLX-01.1','Equatorial GO',20,'E-MAIL'],
    ['UFV Guapó 2','GO-HLX-01.2','Equatorial GO',20,'E-MAIL'],
    ['UFV Guapó 3','GO-HLX-01.3','Equatorial GO',20,'E-MAIL'],
    ['UFV Guapó 4','GO-HLX-01.4','Equatorial GO',20,'E-MAIL'],
    ['UFV Guapó 5','GO-HLX-01.5','Equatorial GO',20,'E-MAIL'],
    ['UFV Miguelópolis','SP-MIG-01','CPFL Paulista',14,'E-MAIL'],
    ['UFV Porangatu I','GO-PRG-01','Equatorial GO',11,'E-MAIL'],
    ['UFV Getulina II','SP-GET-02','CPFL Paulista',18,'E-MAIL'],
    ['SERRA DO RAMALHO','BA-SRR-01','COELBA',20,'E-MAIL'],
    ['UFV SMP 101','PA-ATN-01','Equatorial PA',8,'FW'],
    ['UFV SMP 102','PA-ATN-02','Equatorial PA',8,'FW'],
    ['UFV SMP 103','PA-ATN-03','Equatorial PA',8,'FW'],
    ['UFV SMP 104','PA-ATN-04','Equatorial PA',8,'FW'],
    ['UFV SMP 105','PA-ATN-05','Equatorial PA',8,'FW'],
    ['UFV SMP 106','PA-ATN-06','Equatorial PA',7,'FW'],
    ['UFV SMP 107','PA-ATN-07','Equatorial PA',8,'FW'],
    ['UFV Boa Esperança do Sul V','SP-BES-05','CPFL Paulista',22,'E-MAIL'],
    ['UFV Avanhandava I','SP-AVA-01','CPFL Paulista',19,'E-MAIL'],
    ['UFV GOY 400','RJ-ATN-01','Enel RJ',14,'FW'],
    ['UFV Pompéia II','SP-POM-02','CPFL Paulista',18,'E-MAIL'],
    ['UFV TIM 201','MA-ATN-01','Equatorial MA',8,'FW'],
    ['UFV TIM 202','MA-ATN-02','Equatorial MA',7,'FW'],
    ['UFV TIM 203','MA-ATN-03','Equatorial MA',8,'FW'],
    ['UFV TIM 204','MA-ATN-04','Equatorial MA',9,'FW'],
    ['UFV TIM 205','MA-ATN-05','Equatorial MA',8,'FW'],
    ['UFV CXPO DO OURO','MT-TOV-01','EMT',8,'FW'],
    ['UFV Nova Crixás II','GO-NVC-02','Equatorial GO',10,'E-MAIL'],
    ['UFV Nova Crixás I','GO-NVC-01','Equatorial GO',10,'E-MAIL'],
    ['UFV Minaçu I','GO-MNU-01','Equatorial GO',8,'E-MAIL'],
    ['UFV Cezarina 1','GO-HLX-02.1','Equatorial GO',10,'E-MAIL'],
    ['UFV Cezarina 2','GO-HLX-02.2','Equatorial GO',10,'E-MAIL'],
    ['UFV Cezarina 3','GO-HLX-02.3','Equatorial GO',10,'E-MAIL'],
    ['UFV Cezarina 4','GO-HLX-02.4','Equatorial GO',10,'E-MAIL'],
    ['UFV Cezarina 5','GO-HLX-02.5','Equatorial GO',10,'E-MAIL'],
    # Rio Quente: entraram em operação em jun/jul 2026 e nunca apareceram no painel
    # porque não casavam no MONITORAMENTO_CUSD_AWS (sem CLIENTE_APELIDO no snapshot).
    # A USINAS_GERACAO casa pela UC nova, então agora só faltava a entrada aqui.
    # Dia e forma de recebimento (E-MAIL) informados pela Neiva.
    ['UFV Rio Quente I','GO-RIQ-01','Equatorial GO',15,'E-MAIL'],
    ['UFV Rio Quente II','GO-RIQ-02','Equatorial GO',6,'E-MAIL'],
    ['UFV Rio Quente IV','GO-RIQ-04','Equatorial GO',15,'E-MAIL'],
    ['UFV CPP 101','PA-ATN-08','Equatorial PA',3,'FW'],
    ['UFV CPP 102','PA-ATN-09','Equatorial PA',4,'FW'],
    ['UFV CPP 103','PA-ATN-10','Equatorial PA',4,'FW'],
    ['UFV CPP 104','PA-ATN-11','Equatorial PA',6,'FW'],
    ['UFV CPP 105','PA-ATN-12','Equatorial PA',4,'FW'],
    ['UFV CPP 106','PA-ATN-13','Equatorial PA',4,'FW'],
    ['UFV CPP 107','PA-ATN-14','Equatorial PA',4,'FW'],
    ['UFV GOY 701','RJ-ATN-02','Enel RJ',13,'FW'],
    ['UFV SOLONOPOLE','CE-TOV-01','ENEL CE',13,'FW'],
    ['UFV Venturosa I','PE-VEN-01','CELPE',20,'E-MAIL'],
    ['UFV Apolo Sanharo II','PE-APS-02','CELPE',21,'E-MAIL'],
    ['UFV Aliança I','PE-ALI-01','CELPE',25,'E-MAIL'],
    ['UFV Rio do Antônio I','BA-RAN-01','COELBA',20,'E-MAIL'],
    ['UFV Rio do Antônio II','BA-RAN-02','COELBA',18,'E-MAIL'],
    ['UFV Novo Planalto II','GO-NVP-02','Equatorial GO',25,'E-MAIL'],
    ['UFV Pesqueira I','PE-PES-01','CELPE',21,'E-MAIL'],
    ['UFV Iramaia I','BA-IRM-01','COELBA',23,'E-MAIL'],
    ['UFV Barreiras','BA-BAR-01','COELBA',18,'E-MAIL'],
    ['UFV Beberibe','CE-HLX-02','Enel CE',10,'FW'],
    ['UFV Brejo Madre de Deus I','PE-BMD-01','CELPE',22,'E-MAIL'],
    ['UFV ITABIRA','MG-SUN-01','CEMIG',5,'E-MAIL'],
    ['SERENA 04','PI-SRN-04','Equatorial PI',2,'N/A'],
    ['UFV JCD 101','PA-ATN-15','Equatorial PA',2,'FW'],
    ['UFV JCD 102','PA-ATN-16','Equatorial PA',2,'FW'],
    ['UFV JCD 103','PA-ATN-17','Equatorial PA',2,'FW'],
    ['UFV JCD 104','PA-ATN-18','Equatorial PA',2,'FW'],
    ['UFV JCD 105','PA-ATN-19','Equatorial PA',2,'FW'],
    ['UFV JCD 106','PA-ATN-20','Equatorial PA',2,'FW'],
    ['UFV JCD 107','PA-ATN-21','Equatorial PA',2,'FW'],
    ['UFV JCD 108','PA-ATN-22','Equatorial PA',2,'FW'],
    ['UFV JCD 109','PA-ATN-23','Equatorial PA',2,'FW'],
    ['UFV Novo Planalto I','GO-NVP-01','Equatorial GO',5,'E-MAIL'],
    ['UFV Gravatá','PE-GRA-01','CELPE',20,'E-MAIL']
]

# Limite rígido, em segundos, para os passos de rede da abertura do app. O `timeout=` do requests cobre
# conectar e ler, mas NÃO cobre a resolução do DNS: com o DNS fora (VPN reconectando, Wi-Fi trocando) o
# app ficava parado em "solicitando token Microsoft..." sem erro, e só reiniciar a máquina destravava.
LIMITE_TOKEN_MS_S = 25
LIMITE_DNS_S = 15


def _com_limite(fn, limite_s, descricao):
    """Roda fn() numa thread daemon e levanta TimeoutError, com mensagem clara, se não voltar em limite_s.

    A thread que ficou presa não é morta (o Python não mata thread), mas é daemon: não impede o app de
    fechar. O erro da própria fn é repassado como estava."""
    resultado = {}

    def alvo():
        try:
            resultado["valor"] = fn()
        except BaseException as e:  # repassado abaixo, na thread de quem chamou
            resultado["erro"] = e

    t = threading.Thread(target=alvo, daemon=True)
    t.start()
    t.join(limite_s)
    if t.is_alive():
        raise TimeoutError(
            f"Sem resposta de {descricao} em {limite_s}s. Costuma ser rede: confira a VPN e o Wi-Fi e, num "
            "terminal, rode `ipconfig /flushdns` e `nslookup login.microsoftonline.com`. Depois abra o app de novo."
        )
    if "erro" in resultado:
        raise resultado["erro"]
    return resultado["valor"]


def _init_connections():
    print("[monitor] carregando .env...")
    load_dotenv()
    tenant_id = os.getenv("TENANT_ID")
    client_id = os.getenv("CLIENT_ID")
    client_secret = os.getenv("CLIENT_SECRET")
    if not all([tenant_id, client_id, client_secret]):
        raise ValueError("Variáveis de ambiente Microsoft ausentes (TENANT_ID/CLIENT_ID/CLIENT_SECRET).")

    print("[monitor] solicitando token Microsoft...")
    token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
    token_data = {
        'grant_type': 'client_credentials',
        'client_id': client_id,
        'client_secret': client_secret,
        'scope': 'https://graph.microsoft.com/.default'
    }
    r = _com_limite(lambda: requests.post(token_url, data=token_data, timeout=15),
                    LIMITE_TOKEN_MS_S, "login.microsoftonline.com (token da Microsoft)")
    r.raise_for_status()
    access_token = r.json()['access_token']
    print("[monitor] token Microsoft OK")

    sf_account = os.getenv("SF_ACCOUNT")
    sf_user = os.getenv("SF_USERNAME")
    if not sf_account or not sf_user:
        raise ValueError("Variáveis Snowflake ausentes (SF_ACCOUNT/SF_USERNAME).")

    # Checa só se o DNS do Snowflake responde (travou = erro claro). Nome que não resolve (gaierror) NÃO
    # bloqueia: a conta pode ter host próprio (privatelink etc.) e o conector tenta e erra por conta dele.
    host_sf = f"{sf_account}.snowflakecomputing.com"
    try:
        _com_limite(lambda: socket.getaddrinfo(host_sf, 443), LIMITE_DNS_S, f"o DNS do Snowflake ({host_sf})")
    except socket.gaierror as e:
        print(f"[monitor] aviso: DNS não resolveu {host_sf} ({e}); seguindo com o conector", flush=True)

    print(f"[monitor] conectando Snowflake (account={sf_account}, user={sf_user})...")
    print("[monitor] >>> vai abrir browser pra autenticar (externalbrowser) <<<")
    conn = snowflake.connect(
        account=sf_account,
        user=sf_user,
        authenticator="externalbrowser",
        warehouse=os.getenv("SF_WAREHOUSE"),
        database=os.getenv("SF_DATABASE"),
        schema=os.getenv("SF_SCHEMA"),
        clientStoreTemporaryCredential=True
    )
    print("[monitor] Snowflake conectado")
    return access_token, conn


def _get_conf():
    with open(os.path.join(PROJECT_ROOT, "conf", "conf_cusd_invoices.yml"), "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def _get_query(query_name, model_parameters):
    qp = os.path.join(PROJECT_ROOT, "sql", model_parameters["queries"][query_name])
    with open(qp, "r", encoding="utf-8") as f:
        return f.read()

def _to_naive(series, dayfirst=False):
    """Parseia pra datetime e remove o timezone, se houver.

    A AP_ORACLE_VIEW (RETAIL_DEV) passou a devolver TIMESTAMP com fuso; sem
    normalizar, o DATA_REFERENCIA vira tz-aware e a comparação com o mês
    corrente (tz-naive) quebra com "Cannot compare tz-naive and tz-aware".
    A saída final é só data (%d/%m/%Y), então descartar o fuso é seguro.

    [fix] Segunda passada em ISO8601. A AP_ORACLE_VIEW hoje mistura DOIS
    formatos na mesma coluna: '2026-05-04 11:31:08' nos registros até ~maio/2026
    e '2026-07-21T00:00:00Z' daí em diante. `pd.to_datetime` sem format INFERE o
    padrão da primeira linha não-nula e coage o resto para NaT — como as antigas
    vêm primeiro, TODO pagamento recente virava NaT e a fatura aparecia como não
    paga. A primeira passada continua mandando (preserva o dayfirst brasileiro do
    fattureweb); a segunda só recupera o que sobrou como NaT.
    """
    s = pd.to_datetime(series, errors='coerce', dayfirst=dayfirst)
    if getattr(s.dtype, 'tz', None) is not None:
        s = s.dt.tz_localize(None)

    # Segunda passada só preenche o que ficou NaT. Rodar o parser ISO8601 na série
    # inteira é seguro: data brasileira ('03/04/2026') não é ISO e vira NaT lá, então
    # o fillna nunca sobrescreve o resultado do dayfirst.
    s2 = pd.to_datetime(series, errors='coerce', utc=True, format='ISO8601')
    if getattr(s2.dtype, 'tz', None) is not None:
        s2 = s2.dt.tz_localize(None)

    return s.fillna(s2)


def _fmt_nf(series):
    """Normaliza a coluna de nota fiscal pra servir de chave de merge.

    `.astype(str)` transforma NULL em 'None' e vazio em '' — chaves VÁLIDAS, que
    sobrevivem ao dedup por nota e depois casam entre si no merge, colando uma
    nota nula do monitoramento numa nota nula do fattureweb.

    Devolvendo NaN, o `groupby('NOTA_FISCAL')` do dedup descarta essas linhas
    (chave nula não forma grupo) e elas nunca chegam ao merge. Atenção: o merge
    do pandas casa NaN com NaN — quem resolve é a eliminação no dedup, não a
    normalização sozinha.
    """
    s = series.astype(str).str.strip()
    return s.where(~s.isin(['', 'nan', 'None', 'NaN', '<NA>', 'NaT']))


def _nf_key(series):
    """Chave de JOIN por nota fiscal, tolerante ao lixo de formato: '42937901.0',
    '042937901' e '42937901' são a MESMA nota.

    Usada só como chave — a NFF exibida continua saindo de `_fmt_nf`, intacta (regra
    aditiva: nenhum valor de coluna existente muda).

    Por quê: a NFF passa por float em algum ponto do caminho (ganha '.0' e perde o zero
    à esquerda) e a CPFL usa 9 dígitos com zero à esquerda. As pontas nem sempre sujam
    igual, e aí o merge exato não acha a nota — ou acha a ERRADA. Caso real (GO-MNU-01,
    jun/2026): o monitoramento guarda '194412037' e no Oracle esse número exato é uma
    nota Cancelada de valor 0; a nota boa, paga, está como '194412037.0'.

    [07/12/2026] O 2º passe de chave da base (que usava esta função) mudou para a view
    V_MONITOR_NFF — macro `nf_key` do dbt, mesma regra. Esta função segue sendo a regra
    canônica do lado Python: a tela Quick Invoices e a aba KPIs do observability casam
    notas com ela (e o teste test_nf_key_igual_ao_monitor amarra as duas).
    """
    s = (
        _fmt_nf(series)
        .str.replace(r'\.0$', '', regex=True)
        .str.replace(r'^0+', '', regex=True)
    )
    # nota que era só zeros virou '' — chave inútil, fora (mesma ideia do _fmt_nf)
    return s.where(s.ne(''))


def _fmt_uc(v):
    """Normaliza a UC (Unidade Consumidora).

    Vem do fattureweb como NUMERO_DA_INSTALACAO e pode chegar como float
    (ex.: 12345.0); devolve string sem o ".0" (e None quando ausente).
    """
    if pd.isna(v):
        return None
    s = str(v).strip()
    return s[:-2] if s.endswith('.0') else s


def _dinheiro(series):
    """Converte dinheiro para float, aceitando o texto em formato BR do FattureWeb.

    `TOTAL_DA_FATURA` chegava como TEXTO ('32810,15', '0,0'), e `pd.to_numeric` direto
    devolve NaN pra qualquer valor com vírgula — então a 'Divergência Valor' nunca era
    calculada fora dos testes (que usam float). Mesma regra do `db._num`: o ponto só é
    decimal quando não há vírgula ('1.234,56' -> 1234.56). Float passa intacto e
    ausente/ilegível vira NaN.

    [07/12/2026] Desde a troca para a V_MONITOR_NFF o total já chega NUMÉRICO (o carregar_base
    converte para float). O texto BR continua aceito: os fixtures de teste usam, e o
    kpis.dinheiro do observability (valor do log do quickinvoices) tem teste de paridade com esta
    função. O histórico não passa por aqui: normaliza com o db._num.
    """
    s = series.astype(str).str.strip()
    br = s.str.contains(',', regex=False)
    s = s.where(~br, s.str.replace('.', '', regex=False).str.replace(',', '.', regex=False))
    return pd.to_numeric(s, errors='coerce')


def _status(row, hoje_date):
    """Status da fatura de um projeto no mês corrente.

    Se já chegou: 'Chegou' (no prazo) ou 'Chegou atrasada' (depois da data
    esperada). Se não chegou: 'Pendente' (ainda dentro do prazo) ou 'Atrasada'.
    """
    if pd.notna(row['Data Chegada']):
        return 'Chegou' if row['Data Chegada'].date() <= row['Data Esperada'].date() else 'Chegou atrasada'
    return 'Pendente' if row['Data Esperada'].date() >= hoje_date else 'Atrasada'


# Fatura não paga que vence em até N dias (inclui hoje) entra como "Vence logo": dá tempo de agir.
# A UI (chip/card 'Vence ≤2d' em app.js) usa o mesmo número no rótulo — mexeu aqui, mexa lá.
DIAS_ALERTA_PRAZO = 2


def _prazo_util(venc):
    """Vencimento em sábado/domingo vale até a segunda-feira seguinte (feriado não é tratado).

    Mesma regra do KPI 2 da aba KPIs do monitor de observability (kpis.prazo_util): o painel
    e o KPI têm que julgar "vencida" do mesmo jeito. Recebe e devolve Series de datetime."""
    wd = venc.dt.weekday
    return venc + pd.to_timedelta(((7 - wd) % 7).where(wd >= 5, 0).fillna(0), unit='D')


def _situacao_prazo(df, hoje_date):
    """Vencimento impresso na fatura (FattureWeb) x pagamento -> (vencimento, prazo, situação, folga, vence logo).

    situação: 'Vencida' (não paga e o prazo passou), 'Em dia' (não paga, prazo ainda vale —
    inclusive vence hoje), 'Paga no prazo', 'Paga com atraso', 'Paga' (paga pela parcela do
    Oracle sem data nenhuma: não dá para julgar) ou None (sem vencimento no FattureWeb, fatura
    zerada ou NFF cancelada: não há prazo a cobrar). folga = dias entre o prazo e a data de
    pagamento (ou hoje, se não paga): positivo = sobrou prazo, negativo = dias de atraso.
    vence logo = 'Em dia' com folga <= DIAS_ALERTA_PRAZO.
    """
    venc = pd.to_datetime(df['VENCIMENTO_FW'], errors='coerce').dt.normalize()
    prazo = _prazo_util(venc)
    hoje = pd.Timestamp(hoje_date)
    pago = df['Pago'].astype(bool)
    data_pg = df['Data Pagamento Efetiva'].dt.normalize()
    sem_cobranca = prazo.isna() | df['Fatura Zerada'] | df['NFF Cancelada']
    situacao = pd.Series(np.select(
        [sem_cobranca,
         pago & data_pg.notna() & (data_pg <= prazo),
         pago & data_pg.notna(),
         pago,
         prazo < hoje],
        ['', 'Paga no prazo', 'Paga com atraso', 'Paga', 'Vencida'],
        default='Em dia'), index=df.index)
    ref = data_pg.where(pago & data_pg.notna(), hoje)
    folga = (prazo - ref).dt.days.astype('Int64').where(~situacao.isin(['', 'Paga']))
    fmt = lambda c: c.dt.strftime('%d/%m/%Y').where(c.notna(), None)
    vence_logo = (situacao == 'Em dia') & (folga.fillna(DIAS_ALERTA_PRAZO + 1) <= DIAS_ALERTA_PRAZO)
    return fmt(venc), fmt(prazo), situacao.where(situacao != '', None), folga, vence_logo


def _dias_para_vencer(row, hoje_date):
    """Dias até a data esperada (negativo se já passou). None se a fatura já chegou."""
    if pd.notna(row['Data Chegada']):
        return None
    return int((row['Data Esperada'].date() - hoje_date).days)


# Tipos das colunas da V_MONITOR_NFF (scripts/sql/stg_v_monitor_nff.sql). O conector devolve
# DATE como datetime.date e NUMBER com casas como Decimal; o resto do app (montar_mes, Status,
# prazo, KPIs) faz conta de data com datetime64 e de dinheiro com float — o carregar_base
# converte aqui, uma vez. Coluna que não está nas listas segue como veio (texto).
COLS_DATA_VIEW = [
    'DATA_DA_APRESENTACAO_DA_FATURA', 'DATA_APRES_FW', 'DATA_EMISSAO_FW', 'MES_REF_FW',
    'DATA_INVOICE', 'DATA_REFERENCIA', 'DATA_CHEGADA', 'VENCIMENTO_FW', 'DATA_NFF',
    'DATA_DE_PAGAMENTO', 'PAGAMENTO', 'DATA_STATUS_INSTALLMENT', 'MES_GERACAO',
]
COLS_DINHEIRO_VIEW = ['TOTAL_DA_FATURA', 'FATURA_VALOR']

# [09/12/2026] Geração da USINA no mês (usinas_geracao), pedido da Neiva. Não é da nota: vem na linha
# da nota que a usinas_geracao escolheu para o par usina/mês, e fica vazia nas notas do suplemento
# FW+Oracle. A view traz o FLOAT cru; SALDO_INCONSISTENTE é BOOLEAN (nulo = sem base para julgar).
COLS_KWH_VIEW = [
    'INJETADO_FATURA_KWH_FATURA', 'CONSUMO_USINA_KWH_FATURA', 'SALDO_ACUMULADO_KWH_FATURA',
    'INJETADO_FATURA_KWH_MANUAL', 'CONSUMO_USINA_KWH_MANUAL', 'SALDO_ACUMULADO_KWH_MANUAL',
    'CREDITO_DISPONIVEL_KWH',
]
COLS_GERACAO_VIEW = ['MES_GERACAO'] + COLS_KWH_VIEW + ['SALDO_INCONSISTENTE']
# coluna da view -> nome na saída do montar_mes (a UI e o export leem por esses nomes)
SAIDA_KWH = {
    'INJETADO_FATURA_KWH_FATURA': 'Injetado Fatura (kWh)',
    'CONSUMO_USINA_KWH_FATURA': 'Consumo Usina Fatura (kWh)',
    'SALDO_ACUMULADO_KWH_FATURA': 'Saldo Acumulado Fatura (kWh)',
    'INJETADO_FATURA_KWH_MANUAL': 'Injetado Manual (kWh)',
    'CONSUMO_USINA_KWH_MANUAL': 'Consumo Usina Manual (kWh)',
    'SALDO_ACUMULADO_KWH_MANUAL': 'Saldo Acumulado Manual (kWh)',
    'CREDITO_DISPONIVEL_KWH': 'Crédito Disponível (kWh)',
}

# Teto da leitura da view. Ela recalcula a cada consulta (~10-15 s com o warehouse livre,
# medido em 07/12/2026); o teto é folgado para fila, mas existe para a abertura do app não
# ficar carregando para sempre. Mesmo valor do monitor de faturas.
TIMEOUT_VIEW_S = 180


def _preparar_view(df):
    """Tipa a leitura crua da V_MONITOR_NFF: datas -> datetime64 sem fuso, dinheiro -> float.
    Devolve um DataFrame novo. Puro pandas, sem rede (é o que o teste exercita)."""
    df = df.copy()
    df.columns = df.columns.str.upper().str.strip()
    for c in COLS_DATA_VIEW:
        if c in df.columns:
            df[c] = _to_naive(df[c])
    for c in COLS_DINHEIRO_VIEW:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors='coerce').astype('float64')
    for c in COLS_KWH_VIEW:
        if c in df.columns:
            df[c] = pd.to_numeric(df[c], errors='coerce').astype('float64')
    # O merge com PROJETOS e o groupby do montar_mes são por ACRONIMO exato (o carregar_base
    # antigo também tirava as bordas).
    if 'ACRONIMO' in df.columns:
        df['ACRONIMO'] = df['ACRONIMO'].str.strip()
    return df


# Frescura do FattureWeb no Snowflake: instante da última carga FW -> Snowflake, já em BRT
# (ISO, sem fuso). Fica em variável de módulo, e não no retorno de carregar_base(), porque
# a aba KPIs do observability consome essa função e desempacota (df_merged, df_projetos).
ULTIMA_CARGA_FW = None

# O flow que grava a CONSUMPTION_BILL_HISTORY_API (repo fattureweb-ingestion-service)
# carimba UPLOADED_AT com datetime.now() numa VM em UTC, mas agenda o cron em BRT
# (America/Sao_Paulo): o lote das 04h BRT aparece como 07:12 no UPLOADED_AT (medido em
# 25/11/2026). Brasil sem horário de verão desde 2019, então a diferença é fixa.
_UPLOADED_AT_UTC_PARA_BRT = timedelta(hours=-3)


def _utc_para_brt_iso(valor):
    """UPLOADED_AT (UTC) -> ISO em BRT, ou None se vazio/ilegível."""
    if valor is None:
        return None
    ts = pd.to_datetime(valor, errors='coerce')
    if pd.isna(ts):
        return None
    return (ts + _UPLOADED_AT_UTC_PARA_BRT).isoformat(timespec='seconds')


def _ler_carga_fw(conn):
    """Quando o Snowflake recebeu o FattureWeb pela última vez (ISO, BRT) ou None.

    Lê direto da tabela bruta porque a view FATTUREWEB_USINAS não expõe UPLOADED_AT.
    É só informativo (o selo da tela): qualquer falha devolve None e o monitor segue
    sem ele, em vez de ficar sem base por causa de um carimbo.

    A janela de 7 dias é por desempenho: sem filtro o MAX pode varrer a tabela inteira.
    UPLOADED_AT é texto 'YYYY-MM-DD HH:MM:SS', então a
    comparação com string poda a leitura. Sem nenhuma carga em 7 dias devolve None, que
    na tela aparece como "indisponível" — o que, nesse caso, já é o alarme. O timeout
    garante que o selo nunca segure a abertura do app.
    """
    try:
        cur = conn.cursor()
        cur.execute(
            "SELECT MAX(TRY_TO_TIMESTAMP(UPLOADED_AT)) "
            "FROM CONSUME_PROD.FATTUREWEB.CONSUMPTION_BILL_HISTORY_API "
            "WHERE UPLOADED_AT >= TO_CHAR(DATEADD(day, -7, CURRENT_TIMESTAMP()), 'YYYY-MM-DD')",
            timeout=60,
        )
        return _utc_para_brt_iso(cur.fetchone()[0])
    except Exception as e:
        print(f"[monitor] AVISO: carga do FW indisponível ({type(e).__name__}: {e})", flush=True)
        return None


def carregar_base():
    """Parte cara do pipeline: conecta, lê a V_MONITOR_NFF e devolve o `df_merged` (uma
    linha por nota, já com DATA_REFERENCIA e DATA_CHEGADA) + o `df_projetos` estático.

    NÃO recorta mês — quem fatia é `montar_mes()`. É feito pra ser cacheado e
    reaproveitado entre trocas de mês, evitando re-consultar o Snowflake (que
    reautentica no browser) só pra olhar outro mês dos MESMOS dados. A view não filtra
    data, então a base traz todo o histórico disponível.

    [07/12/2026] A base vem PRONTA da view dbt V_MONITOR_NFF (scripts/sql/stg_v_monitor_nff.sql).
    Até aqui o app rodava 4 queries (âncora USINAS_GERACAO, pagamento e parcela do Oracle,
    FattureWeb e cadastro de usinas) e cruzava tudo em pandas: dedup do FattureWeb por nota, as
    duas cascatas de data, o suplemento FW+Oracle com o de/para de UC (cadastro, aprendido e
    endereço), a parcela e o 2º passe de chave normalizada. A mesma regra, em SQL, são as etapas
    stg_01 a stg_12 do monitor_nff_historico (repo serena-analytics/retail-backoffice), que a
    view reaproveita. Validada contra o carregar_base antigo em RETAIL_PROD em 07/12/2026: mesmas
    2.416 linhas e colunas; a única diferença é o FATURA_ID das notas com 2ª via no FattureWeb (a
    view exibe sempre a via mais recente; aqui dependia da ordem das linhas). Regra da base
    mudou? Muda no dbt — este arquivo só tipa as colunas.

    Sem fallback de propósito: se a view falhar (permissão, build quebrado), o app avisa em vez
    de abrir com uma regra diferente. Acesso: role RETAIL_PROD_BACKOFFICE_V_MONITOR_NFF_RO.
    """
    global ULTIMA_CARGA_FW
    conf = _get_conf()
    mp = conf['model_parameters']
    _, conn = _init_connections()
    try:
        print("[monitor] carregando a base (V_MONITOR_NFF)...", flush=True)
        try:
            cur = conn.cursor()
            cur.execute(_get_query("monitor_nff", mp), timeout=TIMEOUT_VIEW_S)
            df_merged = pd.DataFrame(cur.fetchall(), columns=[d[0] for d in cur.description])
        except Exception as e:
            raise RuntimeError(
                f"Não foi possível ler a V_MONITOR_NFF ({type(e).__name__}: {e}). Se for "
                "permissão, peça a role RETAIL_PROD_BACKOFFICE_V_MONITOR_NFF_RO."
            ) from e
        df_merged = _preparar_view(df_merged)

        ULTIMA_CARGA_FW = _ler_carga_fw(conn)
        print(f"[monitor] última carga do FW no Snowflake (BRT): {ULTIMA_CARGA_FW}", flush=True)
    finally:
        conn.close()

    n_ref = int(df_merged['DATA_REFERENCIA'].notna().sum())
    n_cheg = int(df_merged['DATA_CHEGADA'].notna().sum())
    n_vias = int(df_merged['OUTRAS_VIAS_FW'].notna().sum()) if 'OUTRAS_VIAS_FW' in df_merged else 0
    print(
        f"[monitor] base: {len(df_merged)} linhas {df_merged['FONTE'].value_counts().to_dict()}; "
        f"REFERENCIA={n_ref}, CHEGADA={n_cheg}; {n_vias} notas com 2ª via no FattureWeb",
        flush=True
    )

    df_projetos = pd.DataFrame(
        PROJETOS,
        columns=['Projeto','ACRONIMO','Distribuidora','Dia','Forma Recebimento']
    )
    # Escopo do dashboard: usinas FW (Fattureweb) + E-MAIL. N/A fica de fora (fluxo
    # manual, sem NFF rastreável).
    df_projetos = df_projetos[df_projetos['Forma Recebimento'].isin(['FW', 'E-MAIL'])].copy()
    df_projetos['ACRONIMO'] = df_projetos['ACRONIMO'].str.strip()
    print(f"[monitor] {len(df_projetos)} projetos FW em monitoramento", flush=True)

    n_inst = int(df_merged['STATUS_INSTALLMENT'].eq('Totalmente paga').sum())
    n_so_inst = int((
        df_merged['STATUS_INSTALLMENT'].eq('Totalmente paga')
        & df_merged['DATA_DE_PAGAMENTO'].isna()
        & df_merged['PAGAMENTO'].isna()
    ).sum())
    print(f"[monitor] parcela paga: {n_inst} faturas ({n_so_inst} só por essa fonte)", flush=True)

    return df_merged, df_projetos


def pagamento_efetivo(df):
    """Responde "essa fatura foi paga, e quando?". Altera `df` no lugar e devolve.

    Cria 'Data Pagamento Efetiva' (datetime), 'Pago' (bool) e 'Fonte Pagamento'. Precisa de
    DATA_DE_PAGAMENTO, PAGAMENTO, STATUS_INSTALLMENT e DATA_STATUS_INSTALLMENT.

    Função própria (era inline no montar_mes) para ser A regra única de pagamento: o painel a
    aplica na linha exibida de cada projeto/mês, e a aba KPIs do monitor de observability a
    aplica em todas as linhas do carregar_base() — os dois têm que dar o mesmo "Pago" para a
    mesma NFF. Mudou a regra? Muda aqui e vale para os dois.

    "Pago" combina TRÊS fontes, em cascata de precedência (todas chegam pela V_MONITOR_NFF):
      1. PAYMENT_DATE do Oracle        (DATA_DE_PAGAMENTO) — data real do pagamento (stg_05)
      2. PAGAMENTO da âncora           (PAGAMENTO)         — USINAS_GERACAO (stg_02); até
                                                             15/10/2026 era a monitoramento_cusd_aws
      3. status da parcela no Oracle   (STATUS_INSTALLMENT) — [add] ver abaixo (stg_06)
    É OR, nunca AND: as fontes divergem nos dois sentidos (há fatura paga em AP_PAYMENTS cuja
    parcela ainda diz 'Não paga'). Basta uma indicar pagamento.
    """
    df['Data Pagamento Efetiva'] = df['DATA_DE_PAGAMENTO'].fillna(df['PAGAMENTO'])
    # [add] 3º degrau. O Oracle marcou a parcela como 'Totalmente paga' mas o pagamento não
    # chegou em AP_PAYMENTS — sem este degrau a fatura fica "A pagar" mesmo paga (jun/2026:
    # 2.372 faturas, 4 das 6 usinas do mês). Aqui NÃO existe data de pagamento real; a melhor
    # âncora é UPDATED_AT_INSTALLMENT, o instante em que o Oracle virou o status — daí a data
    # ser marcada como aproximada em "Fonte Pagamento".
    # ADITIVO: só alcança linhas que hoje ficariam sem pagamento nenhum (o fillna não
    # sobrescreve), então quem já tinha data pelos degraus 1/2 sai idêntico.
    pago_parcela = (
        df['Data Pagamento Efetiva'].isna()
        & df['STATUS_INSTALLMENT'].eq('Totalmente paga')
    )
    df['Data Pagamento Efetiva'] = df['Data Pagamento Efetiva'].fillna(
        df['DATA_STATUS_INSTALLMENT'].where(pago_parcela)
    )
    # `| pago_parcela` blinda o caso de parcela paga com UPDATED_AT nulo/ilegível: a fatura
    # está paga mesmo sem data, e sem isso ela voltaria a aparecer como "A pagar".
    df['Pago'] = df['Data Pagamento Efetiva'].notna() | pago_parcela
    # [add] Qual degrau respondeu — a UI usa pra sinalizar que a data do 3º é aproximada, e
    # serve de rastro na exportação. A ordem das atribuições espelha a precedência da cascata
    # (a última que se aplica vence); pago_parcela por construção só é True quando 1 e 2 falharam.
    df['Fonte Pagamento'] = None
    df.loc[df['PAGAMENTO'].notna(), 'Fonte Pagamento'] = 'MONITORAMENTO'
    df.loc[df['DATA_DE_PAGAMENTO'].notna(), 'Fonte Pagamento'] = 'ORACLE_PAYMENTS'
    df.loc[pago_parcela, 'Fonte Pagamento'] = 'ORACLE_INSTALLMENT'
    return df


def fatura_valida(df):
    """Série booleana: a fatura tem NFF ATIVA no Oracle ou já foi paga.

    NFF ativa = há lançamento (FATURA_VALOR) e ele não está Cancelado. Paga = qualquer um dos
    três degraus de pagamento (mesmas fontes do pagamento_efetivo). Colunas ausentes contam
    como vazias — fixture antiga ou degrau desligado não quebra.
    """
    def col(c):
        return df[c] if c in df.columns else pd.Series(None, index=df.index, dtype=object)

    cancelada = col('STATUS_NFF').eq('Cancelada')
    nff_ativa = col('FATURA_VALOR').notna() & ~cancelada
    pago = (
        col('DATA_DE_PAGAMENTO').notna()
        | col('PAGAMENTO').notna()
        | col('STATUS_INSTALLMENT').eq('Totalmente paga')
    )
    return nff_ativa | pago


def marcar_substituidas(df):
    """Cria 'Fatura Válida' e 'Substituída'. Altera `df` no lugar e devolve.

    Substituída = fatura SEM NFF ativa e SEM pagamento cuja usina tem OUTRA fatura VÁLIDA da
    MESMA competência (MES_REF_FW). É o refaturamento: a distribuidora reemite a fatura do mês
    e só a última versão vira NFF e é paga. Caso real, Equatorial GO, competência 09/2026:
      - GO-NVP-01: 206974381 (07/09, NFF Cancelada no Oracle) -> 207222589 (09/09, paga 15/09)
      - GO-RIQ-02: 206974485 (07/09) e 207222540 (09/09), nunca lançadas -> 207533537 (10/09,
        paga 09/10)
    Sem isto o painel exibia a versão morta como "a pagar" e escondia a paga em NFF Adicionais.

    Só pela MESMA competência, de propósito: usina que recebe faturas de competências
    diferentes no mesmo mês (BA-BAR-01, mai/2026: 02, 03 e 04) não tem substituição nenhuma.
    Sem competência (MES_REF_FW nulo) nada é marcado. Na dúvida, a fatura segue sendo cobrada.

    Usada pelo montar_mes (escolha da linha exibida) e pela aba KPIs do monitor de
    observability (fora da contagem de não pagas) — mesma regra nos dois.
    """
    df['Fatura Válida'] = fatura_valida(df)
    df['Substituída'] = False
    if 'MES_REF_FW' not in df.columns or df.empty:
        return df
    com_comp = df['MES_REF_FW'].notna() & df['ACRONIMO'].notna()
    if com_comp.any():
        grupo_tem_valida = (
            df.loc[com_comp]
            .groupby(['ACRONIMO', 'MES_REF_FW'])['Fatura Válida']
            .transform('any')
        )
        df.loc[com_comp, 'Substituída'] = ~df.loc[com_comp, 'Fatura Válida'] & grupo_tem_valida
    return df


# Qual fatura do mês é a linha exibida de cada usina: ordem crescente, vence a ÚLTIMA (tail(1)).
# Âncora antes do suplemento (_PRIO_FONTE), depois competência/mês (DATA_REFERENCIA), chegada e,
# por fim, a maior NOTA_FISCAL — para o resultado não depender da ordem das linhas. É o mesmo
# critério do stg_14 do monitor_nff_historico (dbt); mudou aqui, mude lá.
ORDEM_LINHA_EXIBIDA = ['_PRIO_FONTE', 'DATA_REFERENCIA', 'DATA_CHEGADA', 'NOTA_FISCAL']


def _trocar_substituidas(df_mes, df_recent):
    """Se a linha escolhida pelo tail(1) é uma fatura substituída, exibe no lugar a versão
    válida da mesma competência (a que chegou por último). Linha escolhida que não é
    substituída sai idêntica — a regra só alcança o refaturamento."""
    if df_recent.empty or df_mes.empty:
        return df_recent
    marcadas = marcar_substituidas(df_mes.copy())
    trocar = [i for i in df_recent.index if bool(marcadas.at[i, 'Substituída'])]
    if not trocar:
        return df_recent
    novas = []
    for i in trocar:
        r = marcadas.loc[i]
        irmas = marcadas[
            (marcadas['ACRONIMO'] == r['ACRONIMO'])
            & (marcadas['MES_REF_FW'] == r['MES_REF_FW'])
            & marcadas['Fatura Válida']
        ]
        # Empate na chegada cai na ordem padrão (fonte, referência, nota) — mesmo critério do
        # montar_mes e do stg_14 do monitor_nff_historico; ver ORDEM_LINHA_EXIBIDA.
        chaves = ['DATA_CHEGADA'] + [c for c in ORDEM_LINHA_EXIBIDA
                                     if c in irmas.columns and c != 'DATA_CHEGADA']
        novas.append(irmas.sort_values(chaves, na_position='first').index[-1])
    return pd.concat([df_recent.drop(index=trocar), df_mes.loc[novas]])


def listar_meses(df_merged, hoje=None):
    """Meses (ano/mês) em que alguma fatura CHEGOU + o corrente, mais recente
    primeiro. Alimenta o seletor de mês da UI; o mês corrente entra sempre,
    mesmo sem fatura ainda, pra poder ser o default.

    Usa a mesma coluna que `montar_mes` recorta (DATA_CHEGADA) — senão o seletor
    ofereceria mês sem nenhuma chegada e esconderia mês que teve. Cai na
    DATA_REFERENCIA quando a base não tem DATA_CHEGADA (fixture antiga).
    """
    hoje = hoje or datetime.today()
    col = 'DATA_CHEGADA' if 'DATA_CHEGADA' in df_merged.columns else 'DATA_REFERENCIA'
    ref = df_merged[col].dropna()
    pares = {(int(t.year), int(t.month)) for t in ref}
    pares.add((hoje.year, hoje.month))
    return [{"ano": a, "mes": m} for (a, m) in sorted(pares, reverse=True)]


def montar_mes(df_merged, df_projetos, ano=None, mes=None, hoje=None):
    """Recorta um mês do `df_merged` (default = corrente) e monta a lista de
    dicts de saída — mesmas colunas de antes, mais 3 aditivas no fim.

    - `Data Esperada` é calculada pro mês ESCOLHIDO (ano/mes), não pra hoje.
    - `Status`/`Dias Restantes` continuam medidos contra hoje: uma fatura de um
      mês passado que nunca chegou aparece como "Atrasada" (leitura correta),
      e uma que chegou aparece "Chegou/Chegou atrasada" pela Data Esperada do
      próprio mês.

    Puro pandas, sem rede — feito pra rodar a cada troca de mês sobre a base
    cacheada por `carregar_base()`.

    [fix] O MÊS DA ABA É O DE CHEGADA (`DATA_CHEGADA`), não o de referência.

    O painel responde uma pergunta operacional — "o que eu tinha pra receber neste
    mês?" — e o `Dia` de PROJETOS sempre foi calibrado pro mês em que a fatura
    CHEGA. Recortar por `DATA_REFERENCIA` (que para CELPE/COELBA/CEMIG é a
    COMPETÊNCIA) cobrava a fatura no mês da competência, e essas distribuidoras
    emitem 31-57 dias depois dela. Consequência medida em 205 faturas de histórico
    dessas 12 usinas:

        âncora na competência -> 0 de 205 no prazo   (0,0%)
        âncora na chegada     -> 134 de 205 no prazo (65,4%)

    Os 0,0% eram artefato da âncora, não régua apertada: a fatura de competência M
    chega em M+1 e é lá que o `Dia` a espera. O sintoma era a aba do mês corrente
    sempre vazia e vermelha — jul/2026 mostrava 12 "Atrasada" com NFF/UC em branco
    enquanto as 12 faturas já tinham chegado (01/07 a 17/07), todas dentro do prazo
    e 8 pagas, arquivadas na aba de JUNHO como "Chegou atrasada".

    Não é aditivo para quem tem lag: essas linhas MUDAM de mês (é o objetivo). Para
    quem preenche apresentação (CPFL, Equatorial, Enel) nada muda — as duas cascatas
    de data (hoje montadas na V_MONITOR_NFF, stg_07/stg_10 do dbt) compartilham os dois
    primeiros degraus, então ali
    DATA_CHEGADA == DATA_REFERENCIA e o recorte cai no mesmo mês de antes.

    A competência não se perde: sai na coluna nova `Competência`, que é o que
    permite ver uma competência PULADA agora que a aba é por chegada.
    """
    hoje = hoje or datetime.today()
    ano = ano or hoje.year
    mes = mes or hoje.month

    # Data Esperada é relativa ao mês selecionado (Dia máximo em PROJETOS é 25,
    # então datetime(ano, mes, Dia) é sempre válido).
    df_projetos = df_projetos.copy()
    df_projetos['Data Esperada'] = df_projetos['Dia'].apply(
        lambda d: datetime(ano, mes, d)
    )

    # Colunas que podem faltar em fixtures antigas ou quando um degrau está desligado.
    # Precisam existir ANTES do recorte porque agora é a DATA_CHEGADA que define o mês.
    # Sem DATA_CHEGADA cai na DATA_REFERENCIA — exatamente o comportamento anterior.
    df_merged = df_merged.copy()
    if 'DATA_CHEGADA' not in df_merged.columns:
        df_merged['DATA_CHEGADA'] = df_merged['DATA_REFERENCIA']
    if 'MES_REF_FW' not in df_merged.columns:
        df_merged['MES_REF_FW'] = pd.NaT

    mes_inicio = pd.Timestamp(ano, mes, 1)
    mes_fim = mes_inicio + pd.DateOffset(months=1)
    df_mes = df_merged[
        (df_merged['DATA_CHEGADA'] >= mes_inicio) &
        (df_merged['DATA_CHEGADA'] < mes_fim)
    ]
    print(f"[monitor] {len(df_mes)} faturas chegaram em {mes_inicio.strftime('%m/%Y')}", flush=True)

    # Prioridade de fonte: dentro do mesmo ACRONIMO/mês, a linha de
    # monitoramento SEMPRE vence a suplementar (FW+Oracle). Como o tail(1) pega a
    # última após ordenar asc, ordenar por [_PRIO_FONTE, DATA_REFERENCIA] faz o
    # monitoramento (prio 1) sair por último e, entre linhas de monitoramento,
    # vence a de maior DATA_REFERENCIA — exatamente o comportamento de antes.
    # A suplementar só é escolhida quando não há NENHUMA linha de monitoramento
    # no grupo (garante aditividade). Sem coluna FONTE (ex.: fixtures de teste
    # antigos), trata tudo como monitoramento e o critério recai só em DATA_REFERENCIA.
    df_mes = df_mes.copy()
    if 'FONTE' in df_mes.columns:
        df_mes['_PRIO_FONTE'] = (df_mes['FONTE'] == 'MONITORAMENTO').astype(int)
    else:
        df_mes['_PRIO_FONTE'] = 1

    # Colunas do 3º degrau de pagamento (status da parcela no Oracle). Podem faltar quando a
    # ap_oracle_view ainda não expõe o status (degrau desligado em carregar_base) ou em
    # fixtures de teste montadas à mão — garantir a presença mantém o resto do fluxo igual.
    for c in ('STATUS_INSTALLMENT', 'DATA_STATUS_INSTALLMENT', 'FATURA_ID', 'TOTAL_DA_FATURA',
              'FATURA_VALOR', 'STATUS_NFF', 'VENCIMENTO_FW', 'CODIGO_DE_BARRAS', *COLS_GERACAO_VIEW):
        if c not in df_mes.columns:
            df_mes[c] = None

    # [add] Quais faturas chegaram no mês pra cada projeto, na ordem em que o tail(1) as
    # avalia. O painel é UMA linha por projeto/mês, então uma 2ª fatura que chegue no mesmo
    # mês ficava simplesmente invisível — e isso acontece de verdade: a BA-BAR-01 recebeu
    # TRÊS faturas em maio/2026 (competências 02, 03 e 04, duas delas cobrança atrasada
    # emitida 26/05 e ausente do Oracle). Guardar a lista aqui, ANTES do tail(1), é o que
    # permite expor as descartadas em `NFF Adicionais` sem mudar o formato da saída.
    # dict-comp iterando o groupby (e não .apply().to_dict()) porque em mês VAZIO o apply
    # devolve um objeto de forma instável entre versões do pandas; iterar dá {} sempre.
    nffs_por_acronimo = {
        acr: list(dict.fromkeys(notas))
        for acr, notas in df_mes.dropna(subset=['NOTA_FISCAL']).groupby('ACRONIMO')['NOTA_FISCAL']
    }

    # DATA_CHEGADA entra como último critério de desempate: dentro do mês, vence a de
    # competência mais recente (a fatura "da vez") e, empatada a competência, a que chegou
    # depois. Antes o critério era só DATA_REFERENCIA.
    #
    # [fix 07/12/2026] NOTA_FISCAL é o desempate final (vence a maior). Sem ele, duas faturas
    # empatadas nas três chaves (mesma competência, mesma chegada) eram decididas pela ORDEM em
    # que as linhas chegavam do Snowflake — que não é garantida: embaralhando a base, 6 a 9
    # usinas-mês trocavam de NFF exibida, todas em 2024-2025. Mesmo critério do stg_14 do
    # monitor_nff_historico (ROW_NUMBER ... NOTA_FISCAL DESC), então app e histórico escolhem
    # a mesma linha.
    df_recent = (
        df_mes
        .sort_values(ORDEM_LINHA_EXIBIDA, na_position='first')
        .groupby('ACRONIMO')
        .tail(1)
        .copy()
    )
    # [fix 12/11/2026] Refaturamento: se a escolhida é uma versão substituída (NFF cancelada ou
    # nunca lançada, com outra fatura válida da mesma competência), exibe a válida. Ver
    # marcar_substituidas. A substituída continua contada em 'Faturas no Mês' e listada em
    # 'NFF Adicionais' (que sai de nffs_por_acronimo, calculado antes).
    df_recent = _trocar_substituidas(df_mes, df_recent).copy()
    df_recent['_NFFS_MES'] = df_recent['ACRONIMO'].map(nffs_por_acronimo)

    # Diagnóstico: acrônimos que ficaram sem fatura no mês
    acronimos_projeto = set(df_projetos['ACRONIMO'])
    acronimos_com_fatura = set(df_recent['ACRONIMO'])
    sem_fatura = sorted(acronimos_projeto - acronimos_com_fatura)
    print(f"[monitor] {len(sem_fatura)} projetos sem fatura em {mes_inicio.strftime('%m/%Y')}: {sem_fatura}", flush=True)

    df = df_projetos.merge(
        df_recent[['ACRONIMO','NOTA_FISCAL','DATA_REFERENCIA','DATA_CHEGADA','DATA_DE_PAGAMENTO',
                   'PAGAMENTO','UC','STATUS_INSTALLMENT','DATA_STATUS_INSTALLMENT',
                   'MES_REF_FW','_NFFS_MES','FATURA_ID','TOTAL_DA_FATURA','FATURA_VALOR',
                   'STATUS_NFF', 'VENCIMENTO_FW', 'CODIGO_DE_BARRAS', *COLS_GERACAO_VIEW]],
        on='ACRONIMO',
        how='left'
    )
    # Mês sem NENHUMA fatura (ex.: mês corrente recém-começado): o merge left
    # devolve essas colunas como all-NaN float e o .dt.strftime abaixo quebraria.
    # Coagir pra datetime mantém tudo como NaT e é no-op quando já há dados.
    for c in ('DATA_REFERENCIA', 'DATA_CHEGADA', 'DATA_DE_PAGAMENTO', 'PAGAMENTO',
              'DATA_STATUS_INSTALLMENT', 'MES_REF_FW', 'MES_GERACAO'):
        df[c] = pd.to_datetime(df[c], errors='coerce')
    # [fix] a data exibida (e usada pelo Status) é a de CHEGADA, não a âncora de mês.
    # Antes as duas eram a mesma coluna, então uma fatura posicionada pela competência
    # aparecia "chegando" no dia 1º, e uma posicionada pelo lançamento contábil aparecia
    # chegando semanas depois do que de fato chegou.
    df['Data Chegada'] = df['DATA_CHEGADA']
    pagamento_efetivo(df)
    df['Data Pagamento'] = df['Data Pagamento Efetiva'].dt.strftime('%d/%m/%Y').where(df['Data Pagamento Efetiva'].notna(), None)
    df['NFF'] = df['NOTA_FISCAL']

    # [add] Competência (MES_DE_REFERENCIA do FattureWeb, sempre dia 1º) exibida como MM/AAAA.
    # Virou informação necessária quando a aba passou a ser por mês de CHEGADA: é ela que diz
    # QUAL fatura é a da linha e, comparando mês a mês, denuncia competência pulada — que uma
    # visão por chegada não acusa sozinha.
    df['Competência'] = df['MES_REF_FW'].dt.strftime('%m/%Y').where(df['MES_REF_FW'].notna(), None)

    # [add] Rastro das faturas que chegaram no mês e NÃO são a exibida (ver nffs_por_acronimo).
    # Sem isso a 2ª/3ª fatura do mesmo mês some do painel sem deixar vestígio.
    df['Faturas no Mês'] = df['_NFFS_MES'].apply(lambda v: len(v) if isinstance(v, list) else 0)
    df['NFF Adicionais'] = [
        (', '.join(n for n in lst if n != nff) or None) if isinstance(lst, list) else None
        for lst, nff in zip(df['_NFFS_MES'], df['NFF'])
    ]

    # UC normalizada via _fmt_uc (tira o ".0" de valores que vêm como float).
    df['UC'] = df['UC'].apply(_fmt_uc)
    hoje_date = hoje.date()

    df['Status'] = df.apply(lambda r: _status(r, hoje_date), axis=1)
    df['Dias Restantes'] = df.apply(lambda r: _dias_para_vencer(r, hoje_date), axis=1)

    df['Data Esperada'] = df['Data Esperada'].dt.strftime('%d/%m/%Y')
    df['Data Chegada'] = df['Data Chegada'].dt.strftime('%d/%m/%Y').where(df['Data Chegada'].notna(), None)
    # [add] FATURA_ID e Total Fatura, do FattureWeb — ajudam a identificar a fatura além da NFF.
    # Nota com 2ª via no FattureWeb: FATURA_ID é a via mais recente (regra da V_MONITOR_NFF).
    # Total Fatura chega numérico da view desde 07/12/2026 (antes era o texto BR do FW).
    df['Fatura ID'] = df['FATURA_ID']
    df['Total Fatura'] = df['TOTAL_DA_FATURA']
    # [add] Valor Oracle (INVOICEAMOUNT da nota no Oracle, coluna FATURA_VALOR da base) e a
    # diferença contra o Total Fatura do FattureWeb.
    #
    # As duas pontas deveriam bater e NÃO batem: NFF 047744547 vale 19.142,04 no FattureWeb e
    # 7.525,59 no Oracle. Como "Pago" vem do Oracle e "Total Fatura" do FW, o painel dava a
    # entender que os 19.142,04 foram quitados — quando o que entrou na AP foi 7.525,59.
    # A divergência é o sinal: fatura lançada parcialmente, valor digitado errado, ou NFF
    # reutilizada. Só expõe o número das duas fontes; nenhuma coluna existente muda.
    df['Valor Oracle'] = pd.to_numeric(df['FATURA_VALOR'], errors='coerce')
    # [fix] _dinheiro e não pd.to_numeric: o Total Fatura vem do FW como texto BR.
    total_fw = _dinheiro(df['Total Fatura'])
    # Só compara quando AS DUAS pontas têm valor — sem lançamento no Oracle a diferença
    # seria o total inteiro e todo mês novo apareceria como divergente.
    df['Divergência Valor'] = (total_fw - df['Valor Oracle']).round(2)
    # [add] Fatura de valor ZERO não tem o que pagar (caso real, out/2026: GO-MNU-01 e
    # GO-RIQ-04, confirmado pelo Backoffice) e aparecia como "A pagar" pra sempre. Fica
    # numa coluna própria em vez de mexer em 'Pago', que continua booleano — histórico,
    # exportação e filtros seguem lendo o mesmo valor. É a UI que exibe "Zerada".
    # Total AUSENTE não é zero: NaN.eq(0) é False, então fatura sem total segue "A pagar".
    df['Fatura Zerada'] = total_fw.eq(0)
    # [add 12/11/2026] NFF cancelada no Oracle: não é "a pagar". Depois do _trocar_substituidas
    # ela só é exibida quando não existe versão válida da mesma competência. Mesma lógica da
    # 'Fatura Zerada': coluna própria, 'Pago' continua booleano, e é a UI que exibe "Cancelada".
    df['NFF Cancelada'] = df['STATUS_NFF'].eq('Cancelada') & ~df['Pago']
    # [add 13/11/2026] Vencimento da fatura (prazo da distribuidora, do FattureWeb) e a situação
    # contra o pagamento. Antes o painel só tinha 'Data Esperada' (quando a fatura deveria CHEGAR),
    # então uma fatura chegada e não paga não mostrava se já tinha passado do prazo de pagar.
    # Colunas novas: nada do que já existe muda.
    (df['Vencimento'], df['Prazo Pagamento'], df['Situação Prazo'],
     df['Dias Prazo'], df['Vence Logo']) = _situacao_prazo(df, hoje_date)
    # [add 13/11/2026] Valor da cobrança, pra somar vencidas em R$: Total Fatura do FattureWeb e,
    # sem ele, o valor que o Oracle tem para a nota.
    df['Valor Fatura'] = total_fw.where(total_fw.notna(), df['Valor Oracle'])
    # [add 09/12/2026] Geração da usina no mês (usinas_geracao), a pedido da Neiva. É da USINA no
    # mês, não da nota: acompanha a nota exibida só quando ela é a que a usinas_geracao escolheu
    # para o par usina/mês; nota do suplemento FW+Oracle sai vazia, e o mês de geração
    # (MM/AAAA) diz de que mês são os kWh — quase nunca é o mês de chegada da aba. O crédito
    # disponível não é confiável com 'Saldo Inconsistente' (a UI marca com aviso, não esconde).
    df['Mês Geração'] = df['MES_GERACAO'].dt.strftime('%m/%Y').where(df['MES_GERACAO'].notna(), None)
    for origem, saida in SAIDA_KWH.items():
        df[saida] = pd.to_numeric(df[origem], errors='coerce')
    df['Saldo Inconsistente'] = df['SALDO_INCONSISTENTE'].map(
        lambda v: bool(v) if pd.notna(v) else None)
    # [add 09/12/2026] Código de barras (pedido da Neiva), da NOTA: a view já entrega só dígitos
    # (47 boleto / 48 arrecadação) e já resolve a via — o da exibida ou, se ela não traz, o da via
    # mais recente da mesma nota que traga. Texto, nunca número: 47 dígitos não cabem em float.
    df['Código de Barras'] = df['CODIGO_DE_BARRAS']
    # Colunas novas entram no FIM: consumidores existentes leem por nome, então a ordem antiga
    # segue intacta ('Fonte Pagamento' entrou pela mesma razão).
    cols = ['Projeto','ACRONIMO','Distribuidora','Dia','Forma Recebimento',
             'Data Esperada','Data Chegada','Status','Dias Restantes',
             'NFF','UC','Pago','Data Pagamento','Fonte Pagamento',
             'Competência','Faturas no Mês','NFF Adicionais','Fatura ID','Total Fatura',
             'Valor Oracle','Divergência Valor','Fatura Zerada','NFF Cancelada',
             'Vencimento','Prazo Pagamento','Situação Prazo','Dias Prazo','Vence Logo','Valor Fatura',
             'Mês Geração', *SAIDA_KWH.values(), 'Saldo Inconsistente', 'Código de Barras']
    df_out = df[cols]

    # sanitiza NaN/NaT -> None pra JSON válido
    records = df_out.astype(object).where(df_out.notna(), None).to_dict(orient='records')
    return records


# Janela padrão da visão "Em aberto" (meses, contando o corrente). Fatura vencida há mais que isso
# e sem pagamento detectado costuma ser pagamento que o Oracle não enxerga, não cobrança de verdade:
# uma lista de trabalho cheia de histórico velho é uma lista que ninguém usa. A UI deixa ampliar.
EM_ABERTO_MESES = 3


def montar_em_aberto(df_merged, df_projetos, meses=EM_ABERTO_MESES, hoje=None):
    """Faturas vencidas (ou que vencem em até `DIAS_ALERTA_PRAZO` dias) de TODOS os meses da janela.

    Existe porque `montar_mes` recorta pelo mês de CHEGADA: a fatura de outubro vencida e sem
    pagamento some da aba em novembro, justo quando é a mais urgente. Aqui a pergunta é outra —
    "o que eu preciso pagar/cobrar agora?" — e o mês de chegada vira só uma coluna (`Mês Painel`).

    Reaproveita `montar_mes` mês a mês (mesma regra de Situação Prazo, mesmas colunas), então o que
    esta lista diz é, por construção, o que a aba do mês diz. Herda a limitação dele: é UMA linha
    por usina/mês, e uma 2ª fatura do mesmo mês fica em `NFF Adicionais`, não aqui.

    `meses` conta o corrente (3 = corrente + 2 anteriores). Ordem: vencidas antes das que ainda
    vencem e, dentro de cada grupo, a de maior urgência primeiro (`Dias Prazo` crescente: -9 antes
    de -1, e 0 antes de 2).
    """
    hoje = hoje or datetime.today()
    meses = max(1, int(meses))
    corte = hoje.year * 12 + (hoje.month - 1) - (meses - 1)
    linhas = []
    for m in listar_meses(df_merged, hoje):
        if m['ano'] * 12 + (m['mes'] - 1) < corte:
            continue
        mes_painel = f"{m['ano']:04d}-{m['mes']:02d}"
        for r in montar_mes(df_merged, df_projetos, m['ano'], m['mes'], hoje=hoje):
            if r['Situação Prazo'] == 'Vencida' or r['Vence Logo']:
                linhas.append({**r, 'Mês Painel': mes_painel})
    linhas.sort(key=lambda r: (
        0 if r['Situação Prazo'] == 'Vencida' else 1,
        r['Dias Prazo'] if r['Dias Prazo'] is not None else 0,
        r['ACRONIMO'],
    ))
    return linhas


def consultar_faturas(ano=None, mes=None):
    """Retorna a lista de dicts (projetos + status + pagamento) pro mês pedido
    (default = corrente). Wrapper de compat: carrega a base e monta o mês numa
    tacada. Pra trocar de mês SEM re-consultar o Snowflake, cacheie o retorno de
    `carregar_base()` e chame `montar_mes()` direto — é o que a Api faz.
    """
    df_merged, df_projetos = carregar_base()
    return montar_mes(df_merged, df_projetos, ano, mes)