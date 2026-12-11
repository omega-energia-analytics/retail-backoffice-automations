# Monitor NFF — documentação técnica

Para quem vai dar sustentação ao app. O [`README.md`](README.md) conta **por que** cada regra existe e
tem o histórico das decisões; este arquivo conta **como a coisa funciona por dentro** e **o que fazer quando
quebra ou quando é preciso mudar**. Quando os dois se cruzam, este aponta para o README em vez de repetir.

Última revisão: 11/12/2026.

## 1. O que é, em um minuto

App desktop (Windows) para o Backoffice de GD acompanhar as faturas de CUSD das usinas: chegou, chegou no
prazo, foi paga, venceu? Mais três ferramentas na mesma janela: o **Quick Invoices** (envia notas à planilha
ADFDI do Oracle), a aba **Contratos** (confere o aluguel pago ao locador contra a fórmula do contrato) e a
aba **Documentações** (texto de como cada contrato funciona).

- **Não tem servidor.** É uma janela `pywebview` (WebView do sistema) que mostra HTML local; o JavaScript
  chama métodos Python direto.
- **Não calcula a regra da base.** A base de notas vem pronta da view dbt `V_MONITOR_NFF`; o Python só tipa,
  recorta o mês e aplica a regra do painel (status, prazo, pago).
- **Estado local pequeno:** um SQLite, um `settings.json` e uma pasta de anotações. Tudo o mais é leitura de
  Snowflake ou SharePoint.

## 2. Stack e requisitos

| Item | Valor |
|---|---|
| Linguagem | Python 3.11+ (back) e JavaScript puro, sem framework, sem build (front) |
| Janela | `pywebview` (1400×900, mínimo 1100×700) |
| Dados | `pandas`, `openpyxl`; Snowflake via `snowflake-connector-python` (login pelo navegador, SSO) |
| Segredos | `scripts/jobs_backoffice/.env` (não vai no git) |
| Excel | `xlwings` + Excel instalado, **só** para enviar no Quick Invoices |
| Rede | VPN da empresa |
| Dependências | [`requirements.txt`](requirements.txt) desta pasta (mais enxuto que o da raiz) |

Variáveis do `.env` que o app lê (os valores ficam só no `.env`):

| Variável | Para quê |
|---|---|
| `SF_ACCOUNT`, `SF_USERNAME` | conta e usuário do Snowflake (login `externalbrowser`) |
| `SF_WAREHOUSE`, `SF_DATABASE`, `SF_SCHEMA` | contexto da sessão Snowflake |
| `TENANT_ID`, `CLIENT_ID`, `CLIENT_SECRET` | aplicativo Microsoft (Graph, `client_credentials`): SharePoint das anotações e dos logs do Quick Invoices |

Roles do Snowflake que o usuário precisa: `RETAIL_PROD_BACKOFFICE_V_MONITOR_NFF_RO` (painel) e
`RETAIL_PROD_BACKOFFICE_V_VALIDACAO_CONTRATO_RO` (aba Contratos). O Quick Invoices lê outras fontes (ver §8).

## 3. Mapa de arquivos

Pasta: `scripts/jobs_backoffice/monitor_nff_app/`.

| Arquivo | Responsabilidade |
|---|---|
| `main.py` | sobe a janela, aponta para `ui/index.html`, injeta a `Api` como `js_api` |
| `api.py` | classe `Api`: **toda** a superfície que o JS enxerga; guarda o cache da base; registra histórico e visita |
| `monitor.py` | `carregar_base()` (lê a view e tipa) e a regra do painel: `montar_mes`, `montar_em_aberto`, `pagamento_efetivo`, prazo, status. Contém a lista `PROJETOS` |
| `db.py` | SQLite local: `controle_nff`, `historico_fatura`, `visita` |
| `config.py` | caminhos configuráveis: variável de ambiente > `settings.json` > default |
| `resumo.py` | contagem do mês (cards do Dashboard) e texto do "Resumo do dia" para o Teams. Puro |
| `anotacoes.py` | anotações por fatura, compartilhadas pelo SharePoint (um JSON imutável por evento) |
| `quick_invoices.py` | tela Quick Invoices: buscar, classificar e enviar à planilha ADFDI |
| `contratos.py` | aba Contratos: leitura assíncrona da `V_VALIDACAO_CONTRATO`, `PARAMETROS` do contrato, resumo por status |
| `documentacao.py` | aba Documentações: texto fixo por contrato (`DOCS`) |
| `parceiros.py` | aba Faturas Parceiro (**desligada**): planilha de contratos + marcação "Chegou?" em `chegou_parceiros.json` |
| `ui/index.html` | as telas (uma `<section id="view-…">` por aba) e o menu |
| `ui/app.js` | toda a lógica da UI (~2.700 linhas, um arquivo, organizado em blocos `// --- …`) |
| `ui/styles.css` | tema (tokens de cor no topo, com as contas de contraste) |
| `abrir_monitor_nff.bat` | atalho de quem não usa o VS Code: `git pull`, cria o `.venv`, instala deps e abre |

Fora desta pasta, mas parte do app (todos em `scripts/`):

| Caminho | Papel |
|---|---|
| `sql/stg_v_monitor_nff.sql` | o `SELECT` com colunas explícitas que lê a `V_MONITOR_NFF` |
| `conf/conf_cusd_invoices.yml` | chaves usadas: `monitor_nff` (nome do .sql), `anotacoes_monitor_nff.pasta_shp` (pasta do SharePoint) e as do Quick Invoices |
| `app/create_quick_invoices.py` | classe `CreateQuickInvoices`, reaproveitada pelo Quick Invoices |
| `app/quick_invoices_log.py` | log do KPI 1 (local + SharePoint); o padrão que o `anotacoes.py` copia |
| `utils/src_usinas.py` | `initialize_snowflake_connection()`, usada por Contratos e Quick Invoices |
| `jobs_backoffice/observability/monitor_observability_app` | outro app que **importa** `monitor.carregar_base` e `monitor.pagamento_efetivo` |

## 4. Como o app sobe e como a tela fala com o Python

```
abrir_monitor_nff.bat  (ou: python main.py)
        │
        ▼
main.py ──► webview.create_window(ui/index.html, js_api=Api())
        │                                   │
        │                                   └─ Api.__init__: db.init_db() (cria as tabelas) e lê a
        │                                      "visita anterior" UMA vez (para a faixa "o que mudou")
        ▼
index.html carrega app.js ──► evento 'pywebviewready' ──► init() ──► switchView('dashboard')
```

- **Ponte JS → Python:** `window.pywebview.api.<método>(args)` devolve uma `Promise`. No `app.js`,
  `const api = () => window.pywebview.api;` e as chamadas passam pelo helper `call(() => api().metodo(...))`.
- **Contrato de retorno:** todo método da `Api` devolve `{"ok": true, "data": ...}` ou
  `{"ok": false, "error": "texto"}`. O `call()` mostra o spinner, devolve `data` e, se `ok` for falso, mostra
  um toast com o erro e devolve `null`. **Método novo na `Api` deve seguir o mesmo contrato**, senão a tela
  trata como "sem resposta".
- **Threads:** os métodos do `pywebview` rodam em threads do pool, não na principal. Duas consequências:
  o Quick Invoices precisa de `CoInitialize` por thread (COM do Excel) e o Validar do Contratos roda numa
  thread própria, de propósito (ver §9).
- **Imports:** `main.py` e os módulos incluem `jobs_backoffice` e `scripts/` no `sys.path` para achar
  `app/`, `utils/` e os módulos irmãos. Rode sempre por `main.py` (ou pelo `.bat`).
- **Console:** o terminal onde o app foi aberto imprime o diagnóstico com prefixos `[monitor]`, `[api]`,
  `[contratos]`. É a primeira coisa a olhar quando algo falha (§12). Para abrir o inspetor do navegador,
  troque `webview.start(debug=False)` por `debug=True` no `main.py`.

## 5. Fluxo de dados da base de NFFs (Dashboard, Faturas, Em aberto)

```
Snowflake: RETAIL_PROD.BACKOFFICE.V_MONITOR_NFF  (dbt, repo serena-analytics/retail-backoffice)
        │   uma leitura, ~13–16 s no SERENA_WH_XS, timeout 180 s
        ▼
monitor.carregar_base()  ── conecta (SSO) ─► SELECT (stg_v_monitor_nff.sql) ─► _preparar_view()
        │                                     (datas → datetime sem fuso, dinheiro/kWh → float,
        │                                      ACRONIMO sem espaços)
        │   devolve (df_merged, df_projetos)   +  ULTIMA_CARGA_FW (selo "FW no Snowflake")
        ▼
Api._base()  ── CACHE em memória (self._cache_base) ──► grava histórico e visita (db.py)
        │
        ├─► monitor.montar_mes(df, projetos, ano, mes)   → linhas da aba Faturas (barato, só pandas)
        ├─► monitor.montar_em_aberto(df, projetos, meses) → vencidas / a vencer de vários meses
        └─► resumo.contar_mes / serie_dashboard           → cards e rodapé do Dashboard
                ▼
        JSON ─► app.js (state.faturas …) ─► filtros e render em template string ─► DOM
```

Regras que seguram o desenho:

- **Base cara, recorte barato.** Conectar reautentica no navegador, então a base é carregada uma vez por
  sessão e o botão Atualizar (`force_refresh=True`) é o único caminho que volta ao Snowflake. Trocar o mês
  só roda `montar_mes` sobre a base em memória.
- **A regra da base mora no dbt**, na view; o Python não a repete. Mudou de/para de UC, cascata de datas,
  pagamento ou chave de nota? É no dbt (`stg_01` a `stg_12` do `monitor_nff_historico`). O README tem a
  tabela "regra do app → etapa do dbt".
- **Sem fallback.** Se a view falhar, `carregar_base()` levanta um erro dizendo qual role pedir. Isso é
  intencional: nunca abrir com uma regra diferente da validada.
- **Coluna nova na view** segue um caminho fixo (receita em §11.2). Nada garante que uma coluna tenha o
  tipo que o nome sugere (a NFF já chegou como float, texto e inteiro; as datas já vieram em dois formatos).
- **Efeitos colaterais da carga** (`Api._base`): `_registrar_historico()` grava só o que **mudou** no SQLite
  e `_registrar_visita()` guarda o instante e o conjunto de vencidas para a próxima abertura. Falha em
  qualquer um dos dois vira linha de log e **não** derruba a carga.
- **Auto-atualizar** (checkbox no topo) chama o mesmo caminho do botão a cada 15 min. Nas abas Quick Invoices
  e Contratos ele só avisa e não faz nada (apagaria a seleção / dispararia a consulta pesada).

## 6. Estado local

| O que | Onde | Para quê |
|---|---|---|
| SQLite `controle_nff.db` | `~/Faturas Oracle/` (config `db_path`) | tabela `controle_nff` (NFFs enviadas ao Oracle), `historico_fatura` (log de mudanças) e `visita` (última abertura, 1 linha) |
| `settings.json` | `%APPDATA%\MonitorNFF\` | escolhas feitas na UI (arquivo Excel etc.); fora da pasta do app para sobreviver a um `.exe` |
| Anotações pendentes e enviadas | `~/Faturas Oracle/anotacoes_monitor_nff/{pendentes,enviados}/` | um JSON por evento; `enviados/` também funciona de cache de leitura |
| Logs do Quick Invoices | `~/Faturas Oracle/log_quickinvoices/{pendentes,enviados}/` + pasta `log_quickinvoices` no SharePoint | alimentam o KPI 1 e a classificação "Processada" |
| `chegou_parceiros.json` | pasta do app (versionado) | marcação da aba Faturas Parceiro, desligada |

Apagar o `controle_nff.db` é seguro para o painel (ele se recria), mas perde o histórico de mudanças e o
baseline de "o que mudou desde a última abertura". É por PC: duas pessoas têm históricos diferentes.

## 7. Configuração de caminhos

`config.py` resolve cada chave por **variável de ambiente > `settings.json` > default**, com o prefixo
`MONITOR_NFF_` (`arquivo_excel` → `MONITOR_NFF_ARQUIVO_EXCEL`). A tabela completa está no README
("Configuração de caminhos"). Para rodar em outra máquina não é preciso editar código.

## 8. Módulo a módulo (o que saber antes de mexer)

**`monitor.py`**
- `PROJETOS`: lista literal das usinas, com `Dia` (prazo de chegada combinado) e `Forma Recebimento`. É a
  única fonte do `Dia`. `Forma Recebimento = 'N/A'` fica fora do painel (`carregar_base` filtra).
- `montar_mes` é a função central: dado o mês, escolhe a linha exibida de cada usina, calcula `Status`
  (chegou no prazo?), `Pago` (via `pagamento_efetivo`) e o prazo de pagar (`Situação Prazo`,
  `Dias Prazo`, `Vence Logo`). O desempate da linha exibida (`ORDEM_LINHA_EXIBIDA`) tem a **mesma ordem** da
  etapa `stg_14_fatura_do_mes` do dbt: mexeu num, mexa no outro.
- Constantes de regra: `DIAS_ALERTA_PRAZO = 2`, `EM_ABERTO_MESES = 3`, `TIMEOUT_VIEW_S = 180`. O `2` também
  está escrito em rótulos do `app.js`.
- A regra de "prazo útil" (`_prazo_util`: sábado/domingo valem até segunda) tem uma cópia em
  `observability/.../kpis.py`. Mudou aqui, mude lá.

**`api.py`**: só orquestra. Cada método é fino: pega a base (`_base()`), chama `monitor`/`resumo`/`db`, embrulha
em `{ok, data|error}`. Os serviços pesados (`QuickInvoicesService`, `ContratosService`, `AnotacoesService`) são
criados **sob demanda**, na primeira vez que a tela os usa, para que dependência faltando (por exemplo `xlwings`)
não impeça o app de abrir.

**`db.py`**: o histórico guarda **mudança**, não foto. A chave de uma fatura é
`(projeto, mês do painel, competência, NFF)`; NFF ausente é `''` e não `NULL`; a comparação é textual com
representação estável (`_txt`, `_num`). As quatro partes da chave e os campos vigiados (`CAMPOS_HISTORICO`)
têm um porquê detalhado no README ("O histórico grava mudança, não snapshot"). Não mude a chave nem a
normalização sem ler essa seção: o efeito é uma avalanche de "mudanças" falsas na próxima carga.

**`anotacoes.py`**: um arquivo JSON imutável por evento, nome `AAAAMMDDTHHMMSS_usuário_máquina_sufixo.json`.
Grava local em `pendentes/`, sobe pelo Graph e move para `enviados/`; sem rede a nota fica pendente e sobe
depois. Editar não existe; excluir é um evento novo. A pasta do SharePoint é **só** das anotações (o KPI 1
baixa todo `.json` da pasta dos logs do Quick Invoices; misturar formatos quebraria o KPI).

**`quick_invoices.py`** + `app/create_quick_invoices.py`: o serviço reaproveita a classe `CreateQuickInvoices`
(query, bloqueio de usinas, `rename_maps`, escrita). Dois passos: `buscar` (só consulta, sem efeito) e
`enviar` (escreve na planilha ADFDI via `xlwings`, no máximo **100 linhas**, e registra o log do KPI). A fonte
é `MONITORAMENTO_CUSD_NOVO_PIPE` mais o suplemento do FattureWeb, **não** a `V_MONITOR_NFF`. Testar o envio só
em **cópia** da planilha (`MONITOR_NFF_ARQUIVO_EXCEL`), porque envio de verdade suja o KPI 1.

**`resumo.py`**: funções puras. `contar_mes` é usada pelos cards e pelo texto do resumo (mesma conta, de
propósito).

**`contratos.py`** e **`documentacao.py`**: ver §9.

## 9. A aba Contratos por dentro

Objetivo: para o contrato SUNO / UFV Itabira (`CON-2025-59-GD`), comparar mês a mês o **aluguel devido**
(calculado no dbt) com o **pago** (contas a pagar do Oracle). O app **não calcula nada**: só lê, resume por
status e mostra a conta passo a passo.

```
[Validar] ─► api.contratos_validar_iniciar(contrato_id)
                 │  cria um "job" e dispara uma thread (daemon "contratos-validar")
                 ▼
          ContratosService._rodar(job)
                 │  conexão própria (utils.src_usinas), reaproveitada entre validações
                 │  cur.execute_async(SQL, (contrato,))      SQL = SELECT * FROM V_VALIDACAO_CONTRATO
                 │                                              WHERE CONTRATO_ID = %s ORDER BY MES_GERACAO
                 │  laço de 1 s: conn.get_query_status(qid)  → estado (fila × execução) e segundos de cada
                 │  fim ► cur.get_results_from_sfqid ► linha_de() por registro ► montar() ► job["resultado"]
                 ▼
tela: setInterval 1 s ─► api.contratos_validar_status(job_id) ─► pinta as 4 etapas
                          (Conexão · Fila do warehouse · Cálculo no Snowflake · Resultado)
[Cancelar] ─► api.contratos_validar_cancelar(job_id) ─► cancela a query no Snowflake
```

Pontos que importam:

- **Só lê ao clicar em Validar.** Abrir a aba monta o seletor (a lista vem de `PARAMETROS`) sem tocar no banco.
- **Timeout de 300 s** (`TIMEOUT_S`), contado desde a consulta. O erro diz quanto foi **fila** do warehouse e
  quanto foi **execução**, porque a causa e a ação são diferentes (warehouse cheio × view lenta). A view leva
  ~20 s no `SERENA_WH_XS`; o warehouse configurado no `.env` pode ter fila em horário de pico.
- **Uma validação por vez**, travada por `threading.Lock`. Em erro ou timeout a conexão é descartada
  (`_resetar_conexao`) e recriada na próxima.
- **Colunas lidas pelo nome** (`linha_de`), não pela posição. `COLUNAS` são obrigatórias; `COLUNAS_OPCIONAIS`
  (`FATURAS_AP_*`, `MES_CONTRATO`, `ALUGUEL_FORMULA`, `PAGAMENTO_MINIMO`) podem faltar: o app abre com a view
  antiga. Quando `MES_CONTRATO` existe, `linha_de` troca o mês exibido (`MES_GERACAO` vira o "mês fatura" e
  `MES_CONTRATO` passa a ser o mês mostrado). **A view do dbt é promovida antes do app.**
- **`PARAMETROS` é um espelho manual** do dbt (`stg_02_contrato_parametros`, `stg_02b_contrato_reajuste_fixo`):
  não existe cadastro de contratos no Snowflake. O app confere só o aluguel fixo base (`_conferir`:
  `ALUGUEL_FIXO ÷ FATOR_REAJUSTE`) e avisa se divergir; o resto (meta, piso, reajuste) é conferido por quem mexe.
- **Status** (`OK`, `ATENCAO`, `DIVERGENTE`, `AGUARDANDO_COMPENSACAO`, `AGUARDANDO_PAGAMENTO`,
  `SEM_FATURA_AP`, `SEM_DADO`) vêm prontos da view; o app só soma os três primeiros em "Avaliados".
- **Contrato novo:** (1) linha nova em `stg_02` no dbt (e, se tiver reajuste, em `stg_02b`); (2) entrada em
  `PARAMETROS`; (3) `_secoes_<contrato>` em `documentacao.DOCS` (sem isso ele não aparece no seletor de
  Documentações). O guia do lado dbt é o `AGENTS.md` em
  `serena-analytics/retail-backoffice/dbt-resources/src/models/staging/v_validacao_contrato/`.
- **Aba Documentações** não toca em Snowflake: `documentacao.py` monta as seções a partir de `PARAMETROS` e
  calcula o exemplo numérico com esses mesmos parâmetros. Não pode ter dado pessoal (nome de signatário,
  CPF, e-mail, banco).
- **Pontos do contrato que dependem de gente, não de código:** reajuste anual do aluguel fixo (cláusula 2.6),
  meta de 368 MWh (pode mudar por aditivo), fatura de jun/26 fixada à mão. Ver o README, bullet "Manutenção".

## 10. A camada de tela

- **`index.html`:** menu lateral (`<button class="nav-btn" data-view="x">`) e uma
  `<section id="view-x" class="view">` por aba. Aba desligada = botão comentado.
- **`app.js`**, na ordem do arquivo: `state` global (todo o estado da tela) → ícones SVG (`ICONES`) → cards
  (`tileHTML`) → helpers (`call`, `esc`, formatadores) → blocos por aba (Faturas Parceiro, Histórico, Quick
  Invoices, Contratos, Documentações) → seletor de mês → faixa "o que mudou" → anotações → Em aberto →
  exportação → atualização/auto-refresh → configuração → `switchView` → `init`.
- **Navegação:** `switchView(view)` ativa a `section` e chama o carregador da aba (`loadFaturas`, `ctOnOpen`…).
- **Render:** template strings que viram `innerHTML`. **Todo texto vindo de dado ou digitado passa por `esc()`**
  antes (anotações, nomes, mensagens). Não interpole dado cru.
- **Ícones:** `ICONES` + `ico('nome')`, e `<span data-icone="nome">` no HTML. Sem emoji colorido na UI
  (o texto do Resumo do dia é exceção, porque é para colar no Teams).
- **Cores:** tokens no topo do `styles.css`. Cor nova de **texto** precisa de contraste calculado
  (ver README, "Visual").
- **Exportar para Excel:** `api.exportar_excel(linhas, nome, info)` grava `.xlsx` com `openpyxl` num caminho
  escolhido por diálogo "Salvar como". É o retrato da tela (base cacheada + filtros); a aba `Info` diz de
  quando é a base e o que estava filtrado. Filtro novo na aba Faturas entra em `infoExportFaturas()`.
- **Não há build.** Editou `app.js`/`styles.css`/`index.html`? Feche e reabra o app.

## 11. Receitas de mudança

### 11.1 Usina nova, prazo ou distribuidora que mudou
Edite `PROJETOS` em `monitor.py`. Só ali (a cópia em `jobs_adhoc/0_monitoramento_total_nff.py` está congelada).
Se a usina é nova no FattureWeb com apelido nulo, ela precisa estar no `MAPA_USINAS` para entrar na base.

### 11.2 Coluna nova na `V_MONITOR_NFF`
1. Criar no dbt (`serena-analytics/retail-backoffice`, etapa e `schemas/v_monitor_nff.yml`) e **promover a view**.
2. Acrescentar a coluna no **fim** do `SELECT` de `scripts/sql/stg_v_monitor_nff.sql`.
3. Tipar em `monitor._preparar_view` se for data, dinheiro ou kWh (`COLS_DATA_VIEW`, `COLS_DINHEIRO_VIEW`,
   `COLS_KWH_VIEW`).
4. Expor em `montar_mes` (e na lista de saída, **no fim**: quem exporta para Excel lê por posição).
5. Mostrar no `app.js` e, se for o caso, no export (`exportar_excel`).
6. Se o KPI também usa, atualizar `COLUNAS_ESPERADAS` em `kpis.py`.
Renomear ou remover coluna quebra o painel **e** a aba KPIs do observability.

### 11.3 Mudar uma regra do painel (status, prazo, pago)
Em `monitor.py`. Se mexer em `pagamento_efetivo` ou `_prazo_util`, mexa também na cópia do `kpis.py`. Se mexer
no desempate da linha exibida, mexa na etapa `stg_14` do dbt.

### 11.4 Mudar a regra da base (de/para de UC, datas, chave de nota, pagamento)
No dbt, com a suíte da view, **não** aqui. O texto do README ("Fontes de dados") lista o que é de cada etapa.

### 11.5 Contratos: reajuste anual, meta nova, contrato novo
Ver §9 e o bullet "Manutenção" do README. Resumo do reajuste: nova linha em `stg_02b` (dbt), atualizar os textos
de `PARAMETROS` e o tooltip do reajuste em `app.js` (função `ctRenderConta`), promover a view.

### 11.6 Aba nova
1. `<button data-view="x">` e `<section id="view-x" class="view">` no `index.html`.
2. Ramo em `switchView` chamando o carregador.
3. Métodos na `Api` com o contrato `{ok, data|error}`.
4. Decidir como a aba se comporta no Atualizar/auto-atualizar (`refreshData`): refazer a leitura, avisar ou ignorar.
5. Se usar Snowflake, **não** reaproveite o cache da base para uma fonte diferente.

### 11.7 Religar Faturas Parceiro ou Histórico
Descomentar o botão no `index.html`. O código e a API seguem intactos. O Histórico continua sendo gravado
mesmo desligado.

## 12. Quando algo quebra

| Sintoma | Causa provável | Onde olhar / o que fazer |
|---|---|---|
| Para em "solicitando token Microsoft..." ou dá "Sem resposta de … em 25 s" / "… do DNS do Snowflake" | rede: DNS fora, VPN reconectando ou Wi-Fi trocando. O `timeout=` do requests não cobre o DNS; por isso `monitor._com_limite` (thread daemon, `LIMITE_TOKEN_MS_S` = 25 s e `LIMITE_DNS_S` = 15 s) transforma o travamento em erro | num terminal: `ipconfig /flushdns` e `nslookup login.microsoftonline.com`; religar VPN/Wi-Fi e abrir o app de novo (reiniciar a máquina não deve ser preciso). Erro 400/401 na hora = `TENANT_ID`/`CLIENT_ID`/`CLIENT_SECRET` do `.env` |
| Abre o navegador pedindo login a cada vez | o conector não está guardando o token | falta `secure-local-storage` (keyring) no ambiente; reinstalar pelo `requirements.txt` |
| "Não foi possível ler a V_MONITOR_NFF… peça a role" | permissão ou build do dbt quebrado | pedir `RETAIL_PROD_BACKOFFICE_V_MONITOR_NFF_RO`; se já tem, ver se a view existe e abre no Snowflake |
| Carga passa de 180 s e dá timeout | warehouse com fila | o terminal mostra o tempo; tentar fora do pico; a view em si leva ~15 s |
| Aba Contratos: "leitura passou de 300 s" | a mensagem separa fila e execução | fila alta = warehouse cheio (tentar depois); execução alta = view lenta, avisar quem cuida do dbt |
| Aba Contratos abre mas faltam fatura/fórmula/piso na conta | view do PROD ainda sem as colunas opcionais | promover a view do dbt; o app segue funcionando sem elas |
| Selo "FW no Snowflake: indisponível" | sem carga do FattureWeb nos últimos 7 dias, ou a leitura do carimbo falhou | normal se a ingestão do FW parou; não afeta o painel |
| Usina não aparece no painel | fora de `PROJETOS`, `Forma Recebimento = 'N/A'`, ou sem nota na âncora | conferir `PROJETOS`; depois a view (`V_MONITOR_NFF`) para o acrônimo |
| Usina aparece "sem fatura" ou "sem pagamento" | de/para de UC ou chave de nota não casou (por design, na dúvida fica vazio) | investigar na view pelas colunas brutas (`DATA_*`, `FONTE`, `UC`); ver README "Na dúvida, a usina fica sem fatura" |
| Anotação com relógio ("só neste PC") | sem rede/Graph na hora de salvar | sobe sozinha no próximo sincronismo; checar `pendentes/` |
| Anotação de outra pessoa não aparece | sincronismo ainda não rodou | botão Atualizar ou aguardar o auto-atualizar; o Info do export diz o último sincronismo |
| Quick Invoices: erro `0x800A03EC` | mais de 100 linhas na planilha ADFDI | enviar em lotes de até 100 |
| Quick Invoices: "CoInitialize não foi chamado" | objeto COM guardado entre chamadas / thread diferente | o envio deve abrir a planilha dentro de `_com()`; não guardar objetos COM |
| Quick Invoices não envia, mas busca funciona | falta `xlwings` ou o Excel | instalar; só o envio exige Excel |
| App abre numa versão antiga | o `git pull` do `.bat` falhou (sem VPN, ou arquivo alterado à mão) | o `.bat` avisa; resolver o git e reabrir; o clone de quem só usa deve ficar no `main` |
| `ModuleNotFoundError: webview` e afins | ambiente sem as dependências | rodar pelo `.bat` (recria o `.venv`) ou `pip install -r requirements.txt` |
| Histórico/visita com milhares de "mudanças" de uma vez | mudou a chave, a normalização ou o tipo de uma coluna | ver README, histórico; típico após mudar tipo de coluna da view |
| Valores de `Total Fatura` viram `NaN` | coluna voltou como texto brasileiro (`'32810,15'`) | `monitor._dinheiro` e `db._num` tratam; ver as seções "Valor da fatura" e "Datas: nenhuma fonte concorda com a outra" do README |

## 13. Operação

- **Rodar:** duplo clique no `.bat`, ou `python scripts\jobs_backoffice\monitor_nff_app\main.py` a partir da
  raiz do repo, com o `.venv` ativo.
- **Primeira carga:** abre o navegador para o SSO; é esperado.
- **Atualização de versão:** `git pull --ff-only` pelo `.bat`. Quem só usa o app deve deixar o clone no `main`.
- **Empacotar `.exe`:** não há `.spec` versionado. `ui/` precisa ir como dado (`--add-data`); o `config.py` já
  grava fora do bundle. Detalhes no README ("Empacotar como .exe").
- **Dados dos quais o app depende (donos):** a view `V_MONITOR_NFF` e a `V_VALIDACAO_CONTRATO` são do dbt
  (`serena-analytics/retail-backoffice`); a ingestão do FattureWeb é do repo `fattureweb-ingestion-service`
  (carga FW → Snowflake 04h/13h/17h BRT; lag de 2–3 dias vem da captura, não do app).

## 14. Testes

O app **não tem testes automatizados** desde 09/12/2026 (a pasta `tests/` saiu do repo na commit `e8be45d`).
Existem só os testes dos KPIs em `scripts/jobs_backoffice/tests/`. A regra da base é testada no dbt (suíte da
view). Para recuperar o que havia: `git show e8be45d^:scripts/jobs_backoffice/monitor_nff_app/tests/README.md`
(racional de cada regra, com números reais) e os `test_*.py` no mesmo caminho.

Verificação manual sugerida depois de qualquer mudança:
1. Abrir o app, deixar a base carregar e conferir o Dashboard contra um mês conhecido.
2. Aba Faturas: filtrar uma usina e conferir `Status`, `Pago` e `Situação Prazo` contra o FattureWeb/Oracle.
3. Contratos: clicar em Validar e conferir um mês, passo a passo, contra a view no Snowflake.
4. Quick Invoices: buscar 30 dias e conferir as contagens com o Oracle. Envio só em cópia da planilha.

## 15. Glossário

| Termo | Significado |
|---|---|
| NFF | nota fiscal da fatura (número usado para cruzar FattureWeb e Oracle) |
| CUSD | contrato de uso do sistema de distribuição: a fatura que a distribuidora cobra da usina |
| UC | unidade consumidora (cliente ou usina) |
| Acrônimo | código da usina (ex.: `MG-SUN-01`), chave de quase tudo |
| FW | FattureWeb, fonte das faturas capturadas das distribuidoras |
| AP / Oracle | contas a pagar no Oracle ERP, lido pelo Snowflake (`V_AP_ORACLE_NOVO_PIPE`) |
| ADFDI | planilha Excel (Oracle) para o upload das notas; destino do Quick Invoices |
| PNL | `V_PNL_GD`: faturamento e energia compensada por UC |
| Rateio | distribuição da energia da usina entre as UCs consorciadas, enviada à distribuidora |
| Mês fatura × mês referência | no contrato: a fatura da distribuidora é de M, o mês referência do aluguel é M+1 |
| Piso | 30% do aluguel fixo menos o CUSD; o devido é o maior entre a fórmula e o piso |

## 16. Onde está o resto

- [`README.md`](README.md): por que cada regra existe, decisões de projeto e limitações, com casos reais.
- `AGENTS.md` em `serena-analytics/retail-backoffice/dbt-resources/src/models/staging/v_validacao_contrato/`:
  como a view dos contratos funciona e como cadastrar um contrato novo.
- `models/schemas/v_monitor_nff.yml` e `v_validacao_contrato.yml` no dbt: a descrição de cada coluna.
- [`../monitor_faturas_app/README.md`](../monitor_faturas_app/README.md): o app irmão (mesmo `.venv`, mesmo visual).
