# Monitor de Faturas — documentação técnica

Para quem vai dar sustentação ao app. O [`README.md`](README.md) explica **o que cada indicador significa**
(de onde vem cada coluna e a regra de negócio, pedidas pela Eli do backoffice); este arquivo explica **como o app
funciona por dentro** e **o que fazer quando quebra ou precisa mudar**. Onde os dois se cruzam, este aponta para
o README em vez de repetir.

Última revisão: 11/12/2026.

## 1. O que é, em um minuto

App desktop (Windows) que mostra, para cada **mês de referência** e **distribuidora**, como estão o pagamento
das faturas da distribuidora (SIGMA), o faturamento e o recebimento das faturas Serena, a compensação de
energia, as multas e a energia injetada. Quatro telas: Visão geral (cards), Por distribuidora, Evolução (mês a
mês) e Detalhe (tabela com colunas escolhidas).

- **Uma view só alimenta tudo:** `RETAIL_PROD.BACKOFFICE.V_MONITOR_FATURAS` (dbt), já agregada em uma linha por
  mês + distribuidora + tipo de pessoa (PF/PJ). A regra de cada coluna mora no dbt.
- **O app só junta linhas e calcula razões.** Somas e percentuais recalculados (Σ ÷ Σ) ficam em
  `indicadores.py`; nada de regra de negócio da fatura mora aqui.
- **Não tem servidor.** É uma janela `pywebview` mostrando HTML local; o JavaScript chama métodos Python.
- **Uma exceção de leitura:** a lista de ordens do card *Cadastro divergente* vem de uma 2ª view, só no clique
  do botão de exportar.

## 2. Stack e requisitos

| Item | Valor |
|---|---|
| Linguagem | Python 3.11+ (back) e JavaScript puro, sem framework, sem build, sem CDN (front; gráficos em SVG à mão) |
| Janela | `pywebview` (1440×920, mínimo 1100×700) |
| Dados | `pandas`, `openpyxl`; Snowflake via `snowflake-connector-python` (login pelo navegador, SSO) |
| Segredos | `scripts/jobs_backoffice/.env` (não vai no git) |
| Rede | VPN da empresa |
| Dependências | [`requirements.txt`](requirements.txt) desta pasta |

Diferente do monitor de NFF, **este app não usa Microsoft Graph, SharePoint nem Excel instalado**: só Snowflake.

Variáveis de ambiente:

| Variável | Para quê |
|---|---|
| `SF_ACCOUNT`, `SF_USERNAME` | conta e usuário do Snowflake (login `externalbrowser`); obrigatórias |
| `SF_WAREHOUSE`, `SF_DATABASE`, `SF_SCHEMA` | contexto da sessão (do `.env`) |
| `MONITOR_FATURAS_WAREHOUSE` | opcional: usa outro warehouse **só neste app** (o padrão do `.env` costuma ter fila) |
| `MONITOR_FATURAS_DEBUG=1` | opcional: abre o DevTools do WebView |

Acesso no Snowflake: leitura em `V_MONITOR_FATURAS` e em `V_MONITOR_FATURAS_CADASTRO_DIVERGENTE` (a 2ª só para
o botão do card; sem ela só o botão falha) e um warehouse utilizável. As roles de leitura seguem o padrão do
dbt do projeto (`RETAIL_PROD_BACKOFFICE_<VIEW>_RO`). O acesso da Eli ainda aparece como pendência no README.

## 3. Mapa de arquivos

Pasta: `scripts/jobs_backoffice/monitor_faturas_app/`.

| Arquivo | Responsabilidade |
|---|---|
| `main.py` | sobe a janela, aponta para `ui/index.html`, injeta a `Api` como `js_api` |
| `api.py` | classe `Api`: **toda** a superfície que o JS enxerga; guarda o cache da base e o da lista de ordens |
| `fonte.py` | a **única** parte de rede: conecta, lê a view e (no clique) a lista de ordens |
| `indicadores.py` | pandas puro: **catálogo** (colunas, grupos, cards), junção de linhas, razões, variação, meses |
| `ordens.py` | pandas puro: lista de ordens do card *Cadastro divergente* (preparo, recorte, conferência, linhas do Excel) |
| `resumo.py` | texto do "Copiar resumo" para o Teams, montado com as mesmas funções dos cards |
| `planilha.py` | grava o `.xlsx` das exportações (aba `Dados`, aba `Info`, datas de verdade) |
| `preferencias.py` | JSON com as escolhas da tela no perfil do usuário (ler nunca falha) |
| `ui/index.html` | menu e as 4 telas (`<section id="view-…">`), filtros do topo |
| `ui/app.js` | toda a lógica da UI (~1.150 linhas, blocos `// ----- …`) |
| `ui/styles.css` | tema (tokens de cor no topo, com as contas de contraste) |
| `abrir_monitor_faturas.bat` | atalho de quem não usa o VS Code: `git pull`, cria o `.venv`, instala deps e abre |

Fora desta pasta (em `scripts/sql/`), os dois `SELECT` que o app executa:

| Arquivo | Lê |
|---|---|
| `stg_monitor_faturas.sql` | `RETAIL_PROD.BACKOFFICE.V_MONITOR_FATURAS` (34 colunas explícitas) |
| `stg_monitor_faturas_cadastro_divergente.sql` | `RETAIL_PROD.BACKOFFICE.V_MONITOR_FATURAS_CADASTRO_DIVERGENTE` (9 colunas) |

E, no repo do dbt (`serena-analytics/retail-backoffice/dbt-resources/src/models/`): `marts/v_monitor_faturas.sql`
e `marts/v_monitor_faturas_cadastro_divergente.sql`, a cadeia `staging/v_monitor_faturas/stg_01…stg_09`,
`staging/v_monitor_faturas_cadastro_divergente/stg_01…stg_02` e a descrição de cada coluna em
`schemas/v_monitor_faturas.yml` (vira o `COMMENT` da view).

## 4. Como o app sobe e como a tela fala com o Python

```
abrir_monitor_faturas.bat  (ou: python main.py)
        │
        ▼
main.py ──► webview.create_window(ui/index.html, js_api=Api())
        │
        ▼
index.html carrega app.js ──► tentarIniciar() ──► ligarEventos() + carregarBase(false)
                                                   └► api.carregar()  ──► (1ª vez) lê a view no Snowflake
```

- **Ponte JS → Python:** `window.pywebview.api.<método>(args)`; no JS, `api().metodo(...)` dentro do helper
  `chamar(fn, {overlay, msg})`, que mostra o overlay só na carga da base (trocar filtro é em memória e só
  esmaece o quadro) e transforma `ok: false` em toast.
- **Contrato de retorno:** todo método da `Api` devolve `{"ok": true, "data": …}` ou `{"ok": false, "error": "…"}`.
  Isso é garantido por `_resposta(nome, fn)` em `api.py`: captura a exceção, imprime o traceback no terminal e
  devolve o erro. **Método novo deve passar pelo `_resposta`.**
- **Threads e trava:** o `pywebview` atende cada chamada do JS numa thread. Na abertura, duas telas pedindo dados
  ao mesmo tempo disparariam **dois logins** e duas consultas; por isso `Api._base()` roda sob
  `threading.Lock` (a segunda chamada espera e reaproveita o cache). A lista de ordens tem trava própria.
- **Início robusto:** o `pywebviewready` pode disparar antes do script registrar o listener; `tentarIniciar()`
  cobre os dois caminhos. Se a API não aparecer em 8 s, a tela mostra o erro em vez de ficar em branco.
- **Erros de JS** (`window.error`, `unhandledrejection`) viram uma caixa vermelha no topo da tela
  (`falhaFatal`), com o stack.
- **Console:** o terminal onde o app foi aberto imprime `[api]` e `[fonte]` (linhas lidas, objeto lido, erros). É a
  primeira coisa a olhar quando algo falha (§11).

## 5. Fluxo de dados

```
Snowflake: V_MONITOR_FATURAS  (dbt; ~1.100 linhas; ~22 s medidos em 11/12/2026)
        │   cur.fetch_pandas_all(), timeout 180 s
        ▼
fonte.carregar_view()  ── conecta (SSO) ── SELECT de stg_monitor_faturas.sql
        │
        ▼
indicadores.preparar(df)   chave MES 'AAAA-MM', números → float (NaN = nulo da view),
        │                  TIPO_PESSOA nulo/ausente → 'NAO IDENTIFICADO', coluna que faltou → toda nula
        ▼
Api._df  (CACHE em memória; só o botão Atualizar volta ao Snowflake)
        │
        ├─► indicadores.painel(df, mes, distribuidoras, tipo)        → Visão geral
        ├─► indicadores.por_distribuidora(df, mes, tipo)             → Por distribuidora
        ├─► indicadores.evolucao / mes_a_mes(df, …)                  → Evolução e Detalhe
        └─► resumo.texto_resumo(df, …)                               → "Copiar resumo"
                ▼
        JSON ─► app.js (state.painel, state.evol …) ─► template string ─► DOM
```

Pontos que seguram o desenho:

- **Base cara, recorte barato.** Trocar mês, distribuidora, tipo ou tela é recorte em memória (~0,1 s). Só o
  **Atualizar** reconsulta (e também descarta o cache da lista de ordens, para a lista seguinte nascer da mesma
  hora do card).
- **A view vale por linha; a tela soma.** As regras de junção (`QTD_`, `VALOR_`, `KWH_` somam; `PCT_` é recalculado
  como Σ numerador ÷ Σ denominador; nulo não é zero) estão em `indicadores.agregar` e `RAZOES`. O README
  ("Regras de junção") tem os números que justificam cada uma. **Nenhum número da tela atravessa meses**,
  porque somar meses contaria a mesma UC várias vezes.
- **Arredondamento igual ao do Snowflake** (empate vai para cima, `_arred`), senão o % de uma distribuidora
  divergiria da própria view em 0,01.
- **Mês corrente e futuros** são marcados (`situacao_mes`): a tela abre no mês **anterior** ao corrente
  (`mes_padrao`) e a variação desses meses fica neutra.
- **A fonte mostrada na barra lateral** (selo DEV/PROD) sai do próprio `.sql` (`fonte.nome_fonte`, que lê o
  `FROM`). Trocar de banco é editar só o `FROM`.

## 6. O catálogo (`indicadores.py`) é o coração do app

Três estruturas definem o que a tela mostra:

| Estrutura | O que define |
|---|---|
| `COLUNAS` | para cada indicador: `rotulo`, `unidade` (`qtd`, `brl`, `pct`, `kwh`), `sentido` (+1 subir é bom, −1 é ruim, 0 neutro), `ajuda` (o texto do ⓘ), `reservada` |
| `GRUPOS` | os 5 blocos da Visão geral, na ordem pedida pela Eli (pagamento, compensação, pendências, base, recebimento) |
| `CARDS` | um card = coluna principal + opcionalmente `sub`/`sub_rotulo`, `extras` (linhas extras), `medidor`, `icone`, `lista` (botão de exportar) |

Colunas que **não são indicador de tela**: `APOIO` (numeradores/denominadores que a view publica e o app lê, mas
não mostra) e as **derivadas** de `RAZOES` que a view não publica (ticket médio, consumo médio, % da energia
faturada, custo médio por kWh, % sobre a injetada), que só o app calcula. O que o app lê da view é
`LIDAS = (COLUNAS − DERIVADAS) + APOIO` (31 colunas; com as 3 chaves, 34 no `SELECT`).

Regra de ouro: **o `SELECT`, o catálogo e os cards têm que concordar.** Não há mais teste que confira isso
(ver §12), então a conferência é manual:

- toda coluna do `SELECT` precisa ter rótulo em `COLUNAS` ou estar em `APOIO`;
- toda coluna de `COLUNAS` precisa aparecer em algum card (principal, `sub` ou `extras`), ou estar `reservada`;
- toda razão de `RAZOES` precisa de numerador e denominador no `SELECT`/`APOIO`.

`preparar()` tolera coluna que a view não trouxe (vira toda nula, a tela mostra "sem dado na fonte"): **o app
abre mesmo com a view desatualizada**, mas mostra buraco. É de propósito, e é por isso que a falta tem que ser
pega na conferência, não na tela.

## 7. Estado local

| O que | Onde | Para quê |
|---|---|---|
| Preferências do Detalhe | `%LOCALAPPDATA%\MonitorFaturas\preferencias.json` | indicadores marcados, modo (por distribuidora / mês a mês) e período. Escrita atômica (arquivo temporário + `replace`), limite de 64 KB. Ausente ou corrompido = volta aos principais, sem erro |

O WebView roda em **modo privado**: `localStorage` some ao fechar, e por isso as preferências ficam num JSON.
Não há banco local, nem arquivo de histórico.

## 8. Módulo a módulo (o que saber antes de mexer)

**`fonte.py`**: `carregar_view()` e `carregar_ordens()`. Cada leitura abre uma conexão, executa com
`TIMEOUT_S = 180` e fecha. O `.env` vem de `scripts/jobs_backoffice/.env` (caminho fixo no módulo). O warehouse é
`MONITOR_FATURAS_WAREHOUSE` ou, na falta, `SF_WAREHOUSE`. O token do login fica no cache do conector graças ao
`secure-local-storage` (keyring) no `requirements.txt`; sem ele o app pede login a cada abertura.

**`api.py`**: orquestra. Cada método é fino: pega a base (`_base()`), chama `indicadores`/`ordens`/`resumo`,
embrulha em `{ok, data|error}`. `preferencias` e `salvar_preferencias` não dependem da base (respondem mesmo
sem Snowflake).

**`ordens.py`** (card *Cadastro divergente*): o número do card vem da view agregada; as ordens por trás dele vêm
da 2ª view, lidas **só no 1º clique do botão** e guardadas em cache. O recorte usa o **mesmo** filtro de
distribuidora/tipo do resto do app (`indicadores._recorte`). A cada exportação `conferir()` compara as ordens do
recorte com o número do card; se diferem, avisa na tela e na aba `Info` do Excel e manda clicar em Atualizar. A
lista **não traz o nome do titular** nem quem aprovou ou cancelou a ordem (decisão de 09/12/2026, por restrição
de acesso da view de origem): não inclua esses campos. As duas views repetem de propósito a regra do status; o
invariante `LISTA_DIFERE_DO_CARD` do dbt as mantém iguais.

**`resumo.py`**: texto simples (emoji e quebra de linha) para o Teams, com um card por linha, a variação e, com
2+ distribuidoras, os "destaques de atenção". Reaproveita `painel` e `por_distribuidora`; texto que contradiz o
card seria pior que não ter texto.

**`planilha.py`**: grava `Dados` e `Info` com `openpyxl`, datas como data de verdade (`DD/MM/YYYY`) e primeira
linha/coluna congeladas. A `Info` diz quando a base foi consultada, a fonte, o recorte (mês, distribuidoras,
tipo) e a regra dos totais, para quem recebe o arquivo conseguir conferir.

## 9. A camada de tela

- **`index.html`:** menu (`<button class="nav-btn" data-view="x">`: geral, distribuidoras, evolucao, detalhe) e
  uma `<section id="view-x" class="view">` por tela; os filtros (mês, distribuidoras, Pessoa PF/PJ) ficam numa
  linha só no topo e valem para todas as telas.
- **`app.js`:** `state` global (filtros, dados de cada tela, escolhas do Detalhe) → ícones SVG → formatação →
  `chamar`/`toast` → carga e filtros → filtro de distribuidoras (seleção múltipla com rascunho: só vale ao
  Aplicar, Enter ou clicar fora) → uma seção por tela → exportação → copiar resumo → listas por trás dos cards
  → eventos e início.
- **Navegação:** `irPara(view)` troca `state.view` e chama `renderView()`.
- **Render:** template strings em `innerHTML`; todo texto vindo de dado passa por `esc()`.
- **Detalhe:** `state.detPedido` descarta a resposta atrasada quando se troca de modo depressa.
- **Cor da variação** depende do `sentido` do catálogo e vem sempre com seta ▲▼, nunca só cor. A paleta foi
  validada por contraste (WCAG) e daltonismo contra o fundo do card; cor nova de **texto** precisa do cálculo.
  As contas estão no topo do `styles.css`.
- **Sem build:** editou `app.js`/`styles.css`/`index.html`? Feche e reabra o app.

## 10. Receitas de mudança

### 10.1 Coluna (indicador) nova na view
1. Criar no dbt (`v_monitor_faturas.yml` com `description`, etapa de staging) e **promover a view**.
2. Acrescentar a coluna ao `SELECT` de `scripts/sql/stg_monitor_faturas.sql`.
3. Catalogar em `indicadores.COLUNAS` (rótulo, unidade, sentido, `ajuda`) **ou** em `APOIO` se for só parte de uma conta.
4. Se for razão, declarar em `RAZOES` (numerador, denominador, fator; `CASAS` se precisar de mais casas).
5. Colocar num card (`CARDS`, como principal, `sub` ou `extras`); ela entra sozinha no Detalhe, na Evolução e no Excel.
6. Se a tela **Por distribuidora** deve mostrá-la, acrescentar em `COLS_DIST` do `app.js`.
7. Conferir a regra de ouro do §6 e abrir o app contra o PROD.

**Ordem de entrega:** promover o dbt **antes** de subir o app. Com o app novo e a view antiga, o `SELECT` falha com
"invalid identifier" ao abrir.

### 10.2 Mudar a regra de um indicador
No dbt (e no `ajuda` do catálogo), **não** no app. O app só muda quando muda a **conta de junção** (`RAZOES`).

### 10.3 Card novo, ou mudar a ordem dos grupos
`CARDS` e `GRUPOS` em `indicadores.py`. A ordem do arquivo é a ordem na tela.

### 10.4 Outra lista exportável por trás de um card (como a de Cadastro divergente)
1. View de detalhe no dbt (sem dado pessoal), promovida.
2. `.sql` novo em `scripts/sql/` e `SQL_…_PATH` + `carregar_…` em `fonte.py`.
3. Módulo de preparo/recorte/conferência (modelo: `ordens.py`) e método na `Api` (por `_resposta`, com cache e
   trava próprios, descartado no Atualizar).
4. `lista='<id>'` no card (`CARDS`) e o tratamento do botão em `app.js` (`exportarLista`).

### 10.5 Trocar DEV ↔ PROD para testar uma view
Edite só o `FROM` do `.sql` correspondente (`RETAIL_DEV` ↔ `RETAIL_PROD`). A barra lateral mostra o selo. **Volte
para PROD antes de commitar.**

### 10.6 Tela nova
`<button data-view>` + `<section id="view-…">` no `index.html`, ramo em `renderView()`, método na `Api` que fatia o
cache (nunca vá ao Snowflake por tela) e render em `app.js`.

## 11. Quando algo quebra

| Sintoma | Causa provável | Onde olhar / o que fazer |
|---|---|---|
| Caixa "Não deu para ler a view no Snowflake" | login, permissão ou view fora do ar | o terminal mostra o erro completo (`[api] ERRO em carregar`); conferir o acesso à view citada na caixa; botão "Tentar de novo" |
| Abre o navegador pedindo login a cada vez | o conector não está guardando o token | falta `secure-local-storage` (keyring); reinstalar pelo `requirements.txt` |
| Erro "invalid identifier" ao abrir | o `SELECT` pede coluna que a view do PROD ainda não tem | promover o dbt antes do app (§10.1); ou o `FROM` está em DEV |
| Timeout de 180 s | warehouse com fila | tentar fora do pico ou apontar `MONITOR_FATURAS_WAREHOUSE` para outro; a leitura em si leva ~20 s |
| Card "sem dado na fonte" onde havia número | a view não trouxe a coluna, ou o par mês × distribuidora não existe na fonte | comparar o `SELECT` com a view; ver "Nulo × zero" no README |
| Número de um card difere do total do dbt | média de médias ou soma onde devia ser razão | `RAZOES` em `indicadores.py`; README, "Regras de junção" |
| Botão de baixar do *Cadastro divergente* dá erro, o resto funciona | sem acesso à 2ª view, ou ela falhou | só o botão depende dela; conferir a role da `V_MONITOR_FATURAS_CADASTRO_DIVERGENTE` |
| Aviso de que a lista não bate com o card | a base do card é mais antiga que a lista (ou vice-versa) | clicar em Atualizar e exportar de novo; se persistir, o invariante `LISTA_DIFERE_DO_CARD` do dbt |
| Mês corrente com "quase tudo aguardando fatura" | é o comportamento da fonte (o SIGMA cria ordens futuras) | não é bug; o mês vem marcado como `em aberto`/`futuro` |
| Duas leituras no mesmo dia com energia diferente | `fattureweb_saldos` é recarregada 3 vezes por dia | não é bug (README, "O que pode surpreender nos números") |
| App abre numa versão antiga | o `git pull` do `.bat` falhou (sem VPN, ou arquivo alterado à mão) | o `.bat` avisa; resolver o git e reabrir; o clone de quem só usa deve ficar no `main` |
| `ModuleNotFoundError: webview` e afins | ambiente sem as dependências | rodar pelo `.bat` (recria o `.venv`) ou `pip install -r requirements.txt` |
| Tela em branco | a API não ficou disponível em 8 s ou erro de JS | a caixa vermelha mostra o stack; abrir com `MONITOR_FATURAS_DEBUG=1` para o DevTools |

## 12. Operação e testes

- **Rodar:** duplo clique no `.bat`, ou, da pasta do app, `..\..\..\.venv\Scripts\python.exe main.py`. O `.bat`
  faz `git pull --ff-only`, cria/atualiza o `.venv` (compartilhado com o monitor de NFF, na raiz do repo) e abre.
- **Primeira carga:** abre o navegador para o SSO; é esperado.
- **Empacotar `.exe`:** `pip install -r requirements.txt pyinstaller`, de dentro da pasta; `ui/` entra como dado.
  Não há `.spec` versionado.
- **Quem mantém os dados:** as views são do dbt (`serena-analytics/retail-backoffice`); a carga do FattureWeb e dos
  saldos é dos flows de ingestão (o app não escreve nada).
- **Testes:** **não há testes automatizados no repo.** A pasta `tests/` saiu em 09/12/2026 (commit `e8be45d`).
  Para recuperar: `git show e8be45d^:scripts/jobs_backoffice/monitor_faturas_app/tests/<arquivo>`. As regras
  continuam em funções puras (`indicadores`, `ordens`, `resumo`, `planilha`), fáceis de testar sem rede. Duas
  observações nos `.sql` (`scripts/sql/stg_monitor_faturas*.sql`) ainda citam testes que não existem mais; leia
  como "conferir à mão".

Verificação manual depois de qualquer mudança:
1. Abrir o app e deixar carregar; o selo da barra lateral deve dizer `PROD` e o mês abrir no anterior ao corrente.
2. Conferir um mês e uma distribuidora conhecidos contra o dbt (`SELECT` direto na view).
3. Conferir que o total com várias distribuidoras é a soma (e que os `%` batem com Σ ÷ Σ), em Visão geral e Detalhe.
4. Exportar um Excel e ler a aba `Info`.
5. Se mexeu no card *Cadastro divergente*, clicar no botão e conferir que o número da lista fecha com o do card.

## 13. Glossário

| Termo | Significado |
|---|---|
| SIGMA | hub transacional onde ficam as **ordens de pagamento** da fatura da distribuidora |
| Fatura Serena | a fatura que a Serena **cobra do cliente** (uma por fatura) |
| Fattureweb / FW | captura das faturas das distribuidoras; fonte de multa, juros e correção |
| `fattureweb_saldos` | saldo de créditos de energia (kWh) por instalação e mês; fonte da injetada e da compensação |
| UC | unidade consumidora (cliente) |
| Mês de referência | competência da fatura (dia 1 do mês); **não** é a data do pagamento |
| Compensação | a fatura paga teve energia compensada no mês (`ENERGIA_COMPENSADA > 0` nos saldos) |
| Energia não faturada | custo de disponibilidade (100/50/30 kWh por fatura, trifásico/bifásico/monofásico), não medição |
| Tipo de pessoa | PF (CPF) / PJ (CNPJ) / `NAO IDENTIFICADO` (só aparece em "Todos") |
| APOIO | colunas que a view publica só como parte de uma conta |

## 14. Onde está o resto

- [`README.md`](README.md): de onde vem cada coluna, regra de negócio, regras de junção e decisões de projeto, com
  números reais conferidos.
- `schemas/v_monitor_faturas.yml` e `schemas/v_monitor_faturas_cadastro_divergente.yml` no dbt: a descrição
  oficial de cada coluna.
- [`../monitor_nff_app/DOCUMENTACAO_TECNICA.md`](../monitor_nff_app/DOCUMENTACAO_TECNICA.md): o app irmão (mesmo
  `.venv`, mesma ponte JS↔Python e mesmo visual).
