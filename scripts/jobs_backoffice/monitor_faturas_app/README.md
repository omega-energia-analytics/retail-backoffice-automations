# Monitor de Faturas

App desktop que mostra, para cada **mês de referência** e **distribuidora**, como estão o pagamento das
faturas da distribuidora (SIGMA), o faturamento e o recebimento das faturas Serena, a compensação de
energia, as multas cobradas e a energia injetada. Feito com a Eli (backoffice) a partir do pedido de
02/12/2026; mesmo padrão de app do [monitor de NFF](../monitor_nff_app/README.md).

O insumo dos indicadores é uma view só, a `V_MONITOR_FATURAS` (modelo dbt `v_monitor_faturas`), já agregada
em **uma linha por mês + distribuidora + tipo de pessoa**. As regras de cada coluna estão no `COMMENT` da
view e resumidas no catálogo de [`indicadores.py`](indicadores.py) (é o texto do ícone ⓘ de cada card).
A única leitura fora dela é a **lista de ordens do card Cadastro divergente** (botão de exportar), de uma
segunda view, só no clique: ver [Decisões de projeto](#decisões-de-projeto).
O funcionamento técnico (módulos, fluxo, operação e o que fazer quando quebra) está no
[`DOCUMENTACAO_TECNICA.md`](DOCUMENTACAO_TECNICA.md).

## Rodar

**Para quem não mexe no VS Code:** duplo clique em [`abrir_monitor_faturas.bat`](abrir_monitor_faturas.bat)
(dá para criar um atalho dele na área de trabalho). Ele faz `git pull --ff-only`, cria o `.venv` e instala
as dependências na primeira vez (e quando o `requirements.txt` mudar) e abre o app. Se a atualização
falhar (sem rede/VPN, ou arquivo alterado à mão), avisa e abre a versão que já está na pasta. Precisa de
Git e Python 3 instalados, do repositório clonado e do `scripts/jobs_backoffice/.env`, que não vai no
git. O `git pull` atualiza o branch em que o clone está, então quem só usa o app deve deixar o clone no
`main`.

Pelo terminal:

```
cd scripts\jobs_backoffice\monitor_faturas_app
..\..\..\.venv\Scripts\python.exe main.py
```

- Login no Snowflake por `externalbrowser`, com as variáveis do `scripts/jobs_backoffice/.env`
  (`SF_ACCOUNT`, `SF_USERNAME`, `SF_WAREHOUSE`...). O navegador abre na primeira consulta.
- `MONITOR_FATURAS_WAREHOUSE=<nome>` usa outro warehouse só neste app (o padrão do `.env` vive com fila).
- `MONITOR_FATURAS_DEBUG=1` abre o DevTools do WebView.
- **Sem testes automatizados no repo.** A pasta `tests/` saiu em 09/12/2026 (commit `e8be45d`, junto com a do
  monitor de NFF). As regras seguem escritas como funções puras (`indicadores.py`, `ordens.py`, `resumo.py`,
  `planilha.py`), que não precisam de rede. Para recuperar os testes antigos:
  `git show e8be45d^:scripts/jobs_backoffice/monitor_faturas_app/tests/<arquivo>`.

## Telas

| Tela | O que responde |
|---|---|
| **Visão geral** | Um card por indicador, em 5 grupos (pedido da Eli de 08/12/2026: Pagamento, Compensação, Pendências, Base e faturamento, Recebimento): valor do mês, variação contra o mês anterior e minilinha dos últimos 12 meses. Clicar no card abre a Evolução dele. O card **Cadastro divergente** tem ainda um botão de baixar, ao lado do ⓘ, que exporta em Excel as ordens por trás do número (pedido da chefia do backoffice, 09/12/2026). O Excel da tela leva um indicador por linha, com o mês anterior e a variação. **Copiar resumo** põe na área de transferência um texto para colar no Teams: um card por linha, com a variação e, com 2 ou mais distribuidoras no recorte, "as que mais pedem atenção" (menor % no prazo, maior pendente, mais não capturadas, mais cadastro divergente, menor base faturada). |
| **Por distribuidora** | O mês escolhido, uma linha por distribuidora + **Total**. Clicar numa linha abre a Visão geral dela. O Excel leva todas as colunas. |
| **Evolução** | Um indicador mês a mês (12, 24 meses ou tudo), com tabela embaixo. Com uma distribuidora escolhida e indicador em %, mostra também a linha de todas as distribuidoras para comparar. |
| **Detalhe** | Pedido da Eli (04/12/2026): os indicadores da Visão geral numa tabela, escolhendo **quais colunas** aparecem (lista agrupada como os cards, com busca, Todos, Principais e Limpar) e **quais linhas**: *Por distribuidora* (o mês + Total) ou *Mês a mês* (12, 24 meses ou tudo, da distribuidora escolhida ou de todas; sem total, porque somar meses contaria a mesma UC uma vez por mês). O Excel leva exatamente o que está na tela, na ordem da tela. |

Os dois filtros (mês e distribuidora) ficam numa linha só, no topo, e valem para todas as telas. O de
distribuidora aceita **uma, várias ou todas** (nenhuma marcada = todas). As escolhidas se juntam pelas
mesmas regras do total. Marcar é rascunho e só vale ao Aplicar, com Enter ou ao clicar fora (Esc
cancela), para trocar três distribuidoras recalcular a tela uma vez só. "só esta" aplica uma na hora.
Se uma escolhida não tem linha no mês, o aviso do topo, o resumo e o Excel dizem qual ficou fora do
total. Nas telas que mostram todas as distribuidoras (Por distribuidora e Detalhe nesse modo), o filtro
fica desligado e as escolhidas aparecem destacadas.

A escolha do Detalhe (indicadores, modo e período) fica gravada em
`%LOCALAPPDATA%\MonitorFaturas\preferencias.json` e volta na próxima abertura. O WebView roda em modo
privado e não guarda `localStorage`. Arquivo ausente ou corrompido = volta aos principais, sem erro.

## Arquitetura

```
main.py        → sobe a janela pywebview e injeta a Api como js_api
api.py         → classe Api: cada método devolve {"ok", "data"|"error"}; guarda o CACHE da view
fonte.py       → a única parte de rede: conecta e lê a view (scripts/sql/stg_monitor_faturas.sql) e, só no
                 clique do botão do card, a lista de ordens (scripts/sql/stg_monitor_faturas_cadastro_divergente.sql)
indicadores.py → pandas puro: catálogo (colunas, grupos, cards) e as regras de junção. Testável sem Snowflake.
ordens.py      → pandas puro: a lista de ordens do card Cadastro divergente (preparo, recorte pelas regras do
                 card, conferência com o número do card e linhas do Excel)
planilha.py    → grava o .xlsx das exportações (aba Dados, aba Info, colunas de data de verdade)
resumo.py      → texto do "Copiar resumo", montado com as mesmas funções dos cards (texto e card não discordam)
preferencias.py→ JSON das escolhas da tela no perfil do usuário (ler nunca falha)
ui/            → HTML/CSS/JS sem framework, sem build, sem CDN (gráficos em SVG à mão)
```

`indicadores.mes_a_mes` devolve a linha inteira de cada mês, e a Evolução é um recorte dela (uma coluna).
As duas compartilham a mesma janela e a mesma regra de buraco: mês sem linha vem nulo, não some.

A view inteira são ~1.100 linhas (grão por tipo de pessoa) e ~22 s de consulta (medido em 11/12/2026 no
`SERENA_WH_XS`; eram ~420 linhas e ~9 s em 04/12/2026, antes do tipo). Ela vem **uma vez** para o cache, e
trocar mês, distribuidora ou tela é recorte em memória (~0,1 s). Só o botão **Atualizar** volta ao
Snowflake. A `Api` tem uma trava: o pywebview atende cada chamada numa thread, e sem ela duas telas
pedindo dados na abertura disparariam dois logins.

A barra lateral mostra **de qual objeto o app está lendo** (com selo DEV/PROD). O nome sai do próprio
`.sql`, que é o único lugar para trocar de banco.

## De onde vem cada coluna e a regra de negócio

A view tem 36 colunas: 3 chaves (mês, distribuidora e tipo de pessoa) e 33 indicadores; o app lê 31
(`VALOR_TICKET_MEDIO_FATURAS` e `KWH_ENERGIA_DISPONIVEL`, sempre nulas, saíram da SELECT em 08/12/2026).
**Tudo é calculado no dbt**, no projeto `serena-analytics/retail-backoffice` (modelo
`marts/v_monitor_faturas.sql` e a cadeia `staging/v_monitor_faturas/stg_01…stg_09`); o app lê a view,
junta linhas e calcula só as **razões** (médias por fatura, % da energia faturada, custo médio por kWh e
% da energia injetada, ver
[Regras de junção](#regras-de-junção-o-que-a-view-não-faz)). O texto oficial de cada
coluna é o `description` de `models/schemas/v_monitor_faturas.yml`, que vira o `COMMENT` da view. As
regras foram pedidas pela Eli em 02/12/2026 e confirmadas por ela em 04/12/2026. **Se uma regra mudar,
muda lá (e no `ajuda` de [`indicadores.py`](indicadores.py)), não no app.**

Prefixo do nome = unidade: `QTD_` quantidade, `PCT_` percentual de 0 a 100, `VALOR_` reais (2 casas),
`KWH_` energia em kWh.

### As cinco fontes

| Fonte | Objeto no dbt | O que é | Alimenta |
|---|---|---|---|
| **SIGMA** | `v_sigma_pagamento` → `stg_01` → `stg_02` | Ordens de pagamento da **fatura da distribuidora** no SIGMA (hub transacional). O `stg_01` reduz a **uma linha por ordem** (`INVOICE_PAYMENT_PUBLIC_ID`), porque a view de origem repete algumas dezenas de ordens. | UCs ativas, pago, prazo, pendente de pagamento, não capturadas, cadastro divergente |
| **Fatura Serena** | `v_fatura_serena` → `stg_03` | A fatura que a **Serena cobra do cliente**, uma por fatura (`BILLED_ELECTRICITY_PUBLIC_ID`). O status vem **sem acento** (`emissao em atraso`). | Faturado, UCs faturadas, recebido, pendente de recebimento |
| **Fattureweb (faturamento)** | `v_fattureweb_faturamento` → `stg_04` | A fatura da distribuidora **capturada** pelo Fattureweb. Valores e datas chegam como texto e voltam a número/data no `stg_04`. | Multa, juros e correção |
| **Compensação** | `stg_08` → `stg_09` | Faturas **pagas** separadas em com e sem compensação de energia (cruza SIGMA com `fattureweb_saldos`), **uma fatura por ordem**. Desde 08/12/2026 não lê mais a `v_faturas_pagas_compensacao`, que repetia a fatura quando a instalação tinha mais de um saldo no mês. | Colunas de compensação, consumo e % da energia faturada |
| **Tipo de pessoa** | `v_crm` → `stg_07` | PF/PJ de cada UC (campo "fatura em nome de": CPF = PF, CNPJ = PJ). UC sem cadastro no CRM, ou com o campo fora de CPF/CNPJ, vira `NAO IDENTIFICADO` (~0,3% das UC-mês). | A terceira chave da view: o filtro PF/PJ |
| **Saldos** | `fattureweb_saldos` → `stg_05` | Tabela do saldo de créditos de energia (kWh) por instalação e mês, atualizada por flow do Prefect (04:15, 13:15 e 17:15). Fonte oficial de saldo desde 17/11/2026. | Energia injetada (e a base da compensação) |

O `stg_06` monta a view. A **espinha** são os pares mês × distribuidora que existem no SIGMA (`stg_02`)
**ou** na fatura Serena (`stg_03`); multa, compensação e energia entram por `LEFT JOIN`. Por isso um
mês que só existe no Fattureweb ou nos saldos, sem ordem no SIGMA nem fatura Serena, **não aparece**.

Na tabela abaixo, **Total no app** é como a tela junta as distribuidoras (detalhes em
[Regras de junção](#regras-de-junção-o-que-a-view-não-faz)): *soma*, *recalculado* (o % sai das duas
colunas que o formam) ou *só com 1 distribuidora*.

### Chaves

| Coluna | Origem | Regra |
|---|---|---|
| `MES_REFERENCIA` | `DATA` do SIGMA e da fatura Serena; mês de referência da fatura no Fattureweb e nos saldos | Mês de **competência** da fatura, sempre o dia 1. **Não é a data de pagamento.** Na tela vira o seletor de mês. |
| `DISTRIBUIDORA` | Sigla como grafada no SIGMA (ex.: `COELBA`) | No Fattureweb casa pela `DISTRIBUIDORA_AJUSTADO`. |
| `TIPO_PESSOA` | `stg_07` (CRM) | `PF`, `PJ` ou `NAO IDENTIFICADO`. Junto com mês e distribuidora, é o grão: **uma linha por mês + distribuidora + tipo** (desde 08/12/2026; antes eram ~420 linhas, agora ~1.100). Cada UC tem um tipo só, então somar os tipos devolve o total. Na tela vira o filtro **Pessoa** (Todos / PF / PJ). |

### Base e faturamento Serena

| Coluna (rótulo na tela) | Origem | Regra de negócio | Total no app |
|---|---|---|---|
| `QTD_UCS_ATIVAS` (UCs ativas) | SIGMA (`stg_02`) | UCs **distintas** com ordem de pagamento no mês e distribuidora, **em qualquer status** (inclusive `invoice cancelada`, `bloqueado por inadimplência` e `aguardando fatura`). Conta pela `UNIDADE_CONSUMIDORA_CONSOLIDADO`, então a UC renumerada não conta duas vezes. Oscila com a entrada e a saída de clientes. É o denominador do `PCT_FATURADO`. | soma |
| `QTD_UCS_FATURADAS` (UCs faturadas) | Fatura Serena × SIGMA (`stg_03`) | UCs distintas com fatura Serena **faturada** (mesmos status do `VALOR_FATURADO`) **e** ordem no SIGMA no mesmo mês e distribuidora. UC faturada sem ordem no SIGMA não entra, então **nunca passa das UCs ativas**. É o numerador do `PCT_FATURADO`. | soma |
| `PCT_FATURADO` (Base faturada) | `stg_06` | `100 × QTD_UCS_FATURADAS ÷ QTD_UCS_ATIVAS`, 2 casas. Quanto da base a faturar do mês já foi faturado. **Nulo** quando falta a fatura Serena ou a ordem no SIGMA. | recalculado: Σ faturadas ÷ Σ ativas |
| `VALOR_FATURADO` (Faturado) | Fatura Serena (`stg_03`) | Soma do `TOTAL_FATURAMENTO` das faturas Serena do mês em **todo status exceto** a lista *faturado* abaixo. Faturamento nulo conta 0. | soma |

### Pagamento das faturas da distribuidora

Todas leem as ordens do SIGMA (`stg_02`). "Pago" é `STATUS = 'pago'`: **"pago pelo cliente" não entra**.

| Coluna (rótulo na tela) | Regra de negócio | Total no app |
|---|---|---|
| `QTD_FATURAS_PAGAS` (Faturas pagas) | Ordens com status `pago`, uma por ordem. | soma |
| `VALOR_PAGO` (Pago às distribuidoras) | Soma do `VALOR_TOTAL` das ordens `pago`. É a base dos dois percentuais de prazo. | soma |
| `VALOR_PAGO_NO_PRAZO` | Soma do `VALOR_TOTAL` das ordens pagas com `DATA_PAGAMENTO <= DATA_VENCIMENTO` (vencimento **inclusive**). | soma |
| `PCT_PAGO_NO_PRAZO` (Pago no prazo) | `100 × VALOR_PAGO_NO_PRAZO ÷ VALOR_PAGO`, 2 casas. **Ponderado pelo valor**, não pela quantidade de faturas. Nulo quando `VALOR_PAGO` é 0. | recalculado: Σ no prazo ÷ Σ pago |
| `VALOR_PAGO_FORA_DO_PRAZO` | Soma do `VALOR_TOTAL` das ordens pagas com `DATA_PAGAMENTO > DATA_VENCIMENTO`. | soma |
| `PCT_PAGO_FORA_DO_PRAZO` (Pago fora do prazo) | `100 × VALOR_PAGO_FORA_DO_PRAZO ÷ VALOR_PAGO`, 2 casas. Nulo quando `VALOR_PAGO` é 0. | recalculado: Σ fora ÷ Σ pago |
| `VALOR_MULTA_POR_ATRASO` (Multa, juros e correção) | **Fattureweb** (`stg_04`). Soma de três rubricas da `v_fattureweb_faturamento`: `VALOR_TOTAL_MULTAS_JUROS_CORR_MONETARIA`, `…_DE_AJUSTES_DE_FATURAMENTO` e `…_DE_CONT_ILUM_PUBLICA` (rubrica vazia conta 0). Só faturas da **base Serena**: a mesma instalação + distribuidora + mês precisa ter ordem no SIGMA. O mês é o da **fatura que cobra** a multa, normalmente o seguinte ao do atraso. Mais de uma fatura da instalação no mês (refaturamento) soma todas. | soma |

Ordem paga **sem** `DATA_PAGAMENTO` ou sem `DATA_VENCIMENTO` não entra em nenhum dos dois lados, então
**no prazo + fora do prazo pode dar menos de 100%**.

### Pendências de pagamento

| Coluna (rótulo na tela) | Regra de negócio | Total no app |
|---|---|---|
| `VALOR_PENDENTE_DE_PAGAMENTO` (Pendente de pagamento) | Soma do `VALOR_TOTAL` das ordens do SIGMA ainda a pagar: **todo status exceto** a lista *pendente de pagamento* abaixo. | soma |
| `QTD_FATURAS_NAO_CAPTURADAS` (Faturas não capturadas) | Ordens com status `emissão em atraso` ou `aguardando fatura`: a fatura da distribuidora ainda não foi capturada, então a Serena não consegue pagar nem faturar. **Só quantidade**, porque esses status não têm valor. Inclui as ordens de meses futuros que o SIGMA já cria como `aguardando fatura`. | soma |
| `QTD_FATURAS_CADASTRO_DIVERGENTE` (Cadastro divergente) | Ordens com status `cadastro divergente`: não serão pagas até o cadastro ser corrigido. O botão do card exporta essas ordens (mês, distribuidoras e PF/PJ da tela). | soma |

### Compensação de energia nas faturas pagas

Vêm da `stg_09` (`CLIENTES_COM_COMPENSACAO` da planilha original virou `QTD_FATURAS_PAGAS_*`, porque
contam **faturas**, não clientes). Só entram faturas **pagas**, **uma por ordem do SIGMA**.

**Teve compensação** = a fatura paga tem linha em `fattureweb_saldos` para a mesma instalação
(`UNIDADE_CONSUMIDORA_CONSOLIDADO = NUMERO_DA_INSTALACAO`), distribuidora e mês, **e** essa linha tem
`ENERGIA_COMPENSADA > 0`. Sem linha, ou com compensado nulo ou zero, conta como **sem** compensação.

| Coluna (rótulo na tela) | Regra de negócio | Total no app |
|---|---|---|
| `QTD_FATURAS_PAGAS_COM_COMPENSACAO` (Pagas com compensação) | Faturas pagas com energia compensada no mês. | soma |
| `QTD_FATURAS_PAGAS_SEM_COMPENSACAO` (Pagas sem compensação) | Faturas pagas sem energia compensada. | soma |
| `VALOR_PAGO_COM_COMPENSACAO` (Valor pago com compensação) | Soma do valor dessas faturas, em reais. Nula quando não há fatura nessa condição. | soma |
| `VALOR_PAGO_SEM_COMPENSACAO` (Valor pago sem compensação) | Idem, sem compensação. | soma |

**Com + sem fecha `QTD_FATURAS_PAGAS`** desde 08/12/2026. Antes, se a instalação tinha mais de uma linha
em `fattureweb_saldos` no mês, a fatura se repetia no join e contava mais de uma vez (até 11 a mais numa
linha). A Eli autorizou deduplicar para o ticket médio sair certo, pedindo que o comentário da coluna
dissesse que a contagem mudou: em nov/2026 foram 11 faturas e R$ 6,9 mil a menos (0,1%); no histórico,
401 de 283.677 faturas. A saldo é reduzida a uma linha por instalação, distribuidora e mês antes do
cruzamento.

Colunas **derivadas**, que a view não publica: o app calcula como **Σ ÷ Σ** (nunca média de médias) a
partir das de apoio, que a view publica e o app lê, mas não mostra:

| Coluna derivada (rótulo na tela) | Conta | Base (publicada pela view) |
|---|---|---|
| `VALOR_TICKET_MEDIO_COM_COMPENSACAO` / `…_SEM_…` (Ticket médio com/sem compensação) | R$ por fatura paga | `VALOR_PAGO_*_COMPENSACAO` ÷ `QTD_FATURAS_PAGAS_*_COMPENSACAO` |
| `KWH_CONSUMO_MEDIO_COM_COMPENSACAO` / `…_SEM_…` (Consumo médio) | kWh por fatura paga | `KWH_CONSUMO_PAGAS_*_COMPENSACAO` ÷ `QTD_FATURAS_PAGAS_*_COMPENSACAO_COM_CONSUMO` (só as faturas **com** consumo na `fattureweb_saldos`: 100% das com compensação, 94 a 98% das sem) |
| `PCT_ENERGIA_FATURADA_PAGAS_COM_COMPENSACAO` / `…_SEM_…` (% da energia faturada) | 100 × kWh faturado das UCs com fatura paga com (ou sem) compensação ÷ energia faturada total | `KWH_ENERGIA_FATURADA_PAGAS_*_COMPENSACAO` ÷ `KWH_ENERGIA_FATURADA`. UC sem ordem paga fica fora dos dois lados, então com + sem não fecha 100% |
| `VALOR_CUSTO_MEDIO_KWH` (Custo médio por kWh) | R$ por kWh: quanto a Serena paga por kWh consumido (Eli, 09/12/2026: **valor pago ÷ consumo da UC**, não a energia compensada nem a faturada). Guardado e mostrado com 4/3 casas (`CASAS` no catálogo) | `VALOR_PAGO_COM_CONSUMO` ÷ `KWH_CONSUMO_PAGAS`. O valor é só o das faturas pagas **com** consumo (99,4% do valor pago em nov/2026), para valor e kWh virem das mesmas faturas; ÷ `VALOR_PAGO` daria R$ 0,4250 em vez de 0,4226 |
| `PCT_ENERGIA_FATURADA_SOBRE_INJETADA` / `PCT_ENERGIA_NAO_FATURADA_SOBRE_INJETADA` (% da energia injetada) | 100 × energia faturada (ou não faturada) ÷ energia injetada do recorte (Eli, 09/12/2026: o percentual é sobre a injetada alocada às UCs) | `KWH_ENERGIA_FATURADA` (ou `KWH_ENERGIA_NAO_FATURADA`) ÷ `KWH_ENERGIA_INJETADA`. Linhas sem injetada ficam fora (nov/2026: 10 linhas, 25,9 mil kWh). **Pode passar de 100%** (out/2026: 103,4%) e as duas partes não precisam fechar 100%: a injetada inclui UCs ainda sem fatura |

Na tela, ticket, consumo e % da energia faturada são **linhas dos dois cards de compensação**; as seis
colunas continuam disponíveis no Detalhe, na Evolução e no Excel. O custo médio por kWh é um card do
grupo Pagamento (com o consumo embaixo) e os dois % da injetada são a linha dos cards de energia faturada e
não faturada, em Base e faturamento.

### Recebimento das faturas Serena

Leem a fatura Serena (`stg_03`), pelo `TOTAL_FATURAMENTO` (nulo conta 0).

| Coluna (rótulo na tela) | Regra de negócio | Total no app |
|---|---|---|
| `VALOR_FATURAS_SERENA_RECEBIDO` (Recebido) | Soma das faturas Serena com status `recebido`. | soma |
| `VALOR_FATURAS_SERENA_PENDENTE_RECEBIMENTO` (Pendente de recebimento) | Soma das faturas Serena com status **`aguardando recebimento`, só ele** (regra da Eli desde 08/12/2026: vencida e negociada muitas vezes viram fatura cancelada). Antes era todo status fora de uma lista (nov/2026: ~R$ 9,3 mi; agora ~R$ 6,3 mi). Por isso a variação contra os meses antigos, quase todos já recebidos, é enorme. | soma |

### Energia

| Coluna (rótulo na tela) | Origem | Regra de negócio | Total no app |
|---|---|---|---|
| `KWH_ENERGIA_INJETADA` (Energia injetada) | Saldos (`stg_05`) | Soma de `ENERGIA_INJETADA` da `fattureweb_saldos` por mês e distribuidora, em kWh. A tabela já trata COELBA e CELPE (que não informam compensado em kWh). Calculada por **balanço de saldo**, então **pode ser negativa** numa UC. Nula quando os saldos não têm linha no mês. A Eli tinha citado colunas da `v_fattureweb_faturamento`, mas a indicada para COELBA/CELPE é valor em R$, não kWh; ela aprovou esta fonte em 04/12/2026. | soma |
| `KWH_ENERGIA_FATURADA` (Energia faturada) | Fatura Serena (`stg_03`) | Soma de `ENERGIA_FATURADA` (kWh) das faturas **faturadas** (mesmos status do `VALOR_FATURADO`). Energia nula conta 0. Card ao lado da energia injetada, em Base e faturamento. | soma |
| `KWH_ENERGIA_NAO_FATURADA` (Energia não faturada) | Fatura Serena (`stg_03`) | Soma de `ENERGIA_NAO_FATURADA` (kWh) das faturas **faturadas** (mesmos status do `VALOR_FATURADO`). **Não é medição:** é o **custo de disponibilidade**, uma constante por tipo de ligação da UC (trifásico 100, bifásico 50, monofásico 30 kWh por fatura; a Eli confirmou em 09/12/2026). Tipo de ligação nulo conta 0 (nov/2026: nenhuma fatura faturada sem tipo). Card ao lado da energia faturada. | soma |
| `KWH_CONSUMO_PAGAS` (Consumo das faturas pagas) | Compensação (`stg_09`) | Soma do consumo da UC no mês (`fattureweb_saldos`) das faturas pagas, com + sem compensação (= `KWH_CONSUMO_PAGAS_COM_COMPENSACAO` + `…_SEM_…`). Denominador do custo médio por kWh; aparece embaixo do card dele, no grupo Pagamento. | soma |
| `KWH_ENERGIA_DISPONIVEL` | — | **Não lida pelo app** desde 08/12/2026. A view ainda a publica, sempre nula. A Eli pediu para trocá-la por energia faturada. | — |

### Listas de status (exclusão, de propósito)

Três indicadores contam **todo status fora de uma lista de exclusão**, a pedido da Eli: o time de produto
renomeia status com frequência, e status novo ou renomeado **entra na conta** em vez de sumir calado.
Status comparado em texto exato: o do SIGMA tem acento, o da fatura Serena não.

| Indicador | Fonte | Conta todo status **exceto** |
|---|---|---|
| Pendente de pagamento | SIGMA | `pago`, `pago pelo cliente`, `cadastro divergente`, `invoice cancelada`, `bloqueado por inadimplência`, `fatura zerada`, `aguardando fatura`, `emissão em atraso` |
| Faturado (`VALOR_FATURADO`, `QTD_UCS_FATURADAS` e `KWH_ENERGIA_FATURADA`) | Fatura Serena | `aguardando fatura`, `emissao em atraso`, `fatura gratis`, `fatura zerada`, `titulo cancelado`, `cadastro divergente`, `falha no pagamento`, `aguardando validacao`, `validacao reprovada` |

**Pendente de recebimento é a exceção**: lista **positiva**, só `aguardando recebimento` (pedido da Eli em
08/12/2026), então status novo não entra nele sozinho.

`aguardando validacao` e `validacao reprovada` saíram do faturado em 08/12/2026 (ainda não houve
faturamento). Em nov/2026 isso tirou ~420 UCs da contagem, cerca de 2,4 p.p. do `PCT_FATURADO`; o valor
não mudou, porque essas faturas vêm com `TOTAL_FATURAMENTO` zerado.

### Nulo × zero, por fonte

Nulo = "a fonte **não tem linha** para esse mês e distribuidora"; zero = "a fonte tem dado e nada caiu
na condição". A tela mostra nulo como *sem dado na fonte*.

| Colunas | Nulas quando |
|---|---|
| As do SIGMA (UCs ativas, pago, prazo, pendente, não capturadas, cadastro divergente) | O par mês × distribuidora só existe na fatura Serena, sem ordem no SIGMA. Os dois `PCT_PAGO_*` também ficam nulos com `VALOR_PAGO` = 0. |
| As da fatura Serena (faturado, UCs faturadas, recebido, pendente de recebimento) | Não há fatura Serena no par. `QTD_UCS_FATURADAS` = 0 quando há fatura Serena mas nenhuma casa com a base do SIGMA. |
| `PCT_FATURADO` | Falta um dos dois lados (fatura Serena ou ordem no SIGMA). Com o tipo no grão, o tipo que tem UCs no SIGMA mas nenhuma fatura num par mês + distribuidora que **tem** fatura Serena sai com 0 UCs faturadas (e 0%), não nulo: nulo tiraria essas UCs do denominador de quem soma linhas. |
| `VALOR_MULTA_POR_ATRASO` | O Fattureweb não tem fatura da base Serena no mês (ex.: mês ainda sem fatura capturada). |
| Compensação e consumo | Não há fatura paga no mês, distribuidora e tipo. Os `VALOR_PAGO_*_COMPENSACAO` e `KWH_CONSUMO_PAGAS_*` também ficam nulos quando não há fatura (com consumo) naquela condição. |
| `KWH_ENERGIA_INJETADA` | `fattureweb_saldos` não tem linha no mês. |
| `KWH_ENERGIA_FATURADA` e as de apoio | Não há fatura Serena no mês, distribuidora e tipo. |

### O que pode surpreender nos números

- **Mês corrente e futuros.** O SIGMA e a fatura Serena filtram por vigência de contrato usando a **data
  de execução**, e o mês corrente ainda está em aberto (ordens sendo pagas, faturas sendo capturadas). O
  SIGMA já cria ordens de meses futuros como `aguardando fatura`, então esses meses mostram muitas UCs,
  faturas não capturadas e quase nada pago. Duas leituras em dias diferentes podem dar contagens
  diferentes sem que nada tenha mudado na origem. O app marca esses meses (ver Decisões de projeto).
- **UC sem contrato vigente não aparece.** Nas duas views de origem, a UC sem contrato (e, no SIGMA, sem
  energia faturada correspondente) cobrindo o mês é descartada, não vem com colunas vazias. Herdado do
  legado, de propósito.
- **Energia e compensação mudam com o horário.** `fattureweb_saldos` é recarregada 3 vezes por dia, e
  duas leituras no mesmo dia podem diferir por isso, não por regra.
- **O dado pessoal não está na view.** `CLIENTE`, `APROVADO_POR` e afins existem na `v_sigma_pagamento`,
  mas o `stg_01` lê só as 7 colunas de que o monitor precisa.

## Regras de junção (o que a view não faz)

A view vale **por linha**. A tela mostra "todas as distribuidoras", e aí cada tipo de coluna se junta
de um jeito (`indicadores.agregar`):

- **`QTD_`, `VALOR_`, `KWH_` somam.** Uma UC é de uma distribuidora só, então somar distribuidoras não
  conta UC duas vezes. Somar **meses** contaria, e por isso nenhum número da tela atravessa meses.
- **`PCT_` é recalculado, nunca somado nem tirado média**: `100 × Σ numerador ÷ Σ denominador`
  (`RAZOES`). Em nov/2026 a média simples dos % daria 99,18% pago no prazo; o certo, ponderado pelo
  valor pago, é 98,74%.
- **Nulo não é zero.** Na view, 0 = "tem dado e nada caiu na condição"; nulo = "a fonte não tem linha".
  A soma usa `min_count=1` (tudo nulo continua nulo) e o card mostra "sem dado na fonte".
- **`PCT_FATURADO` do total = Σ `QTD_UCS_FATURADAS` ÷ Σ `QTD_UCS_ATIVAS`.** A view publica o
  numerador desde 04/12/2026 justamente para isso. Antes o app reconstruía as UCs faturadas a partir
  do %; conferido na base real, a reconstrução batia nas 420 linhas, mas agora não há conta
  escondida. View sem a coluna = total do % "sem dado", nunca inventado.
- **Arredondamento igual ao do Snowflake** (empate vai para cima). 25 de 32 UCs = 78,125%: a view
  publica 78,13 e o `round` do Python daria 78,12. Conferido contra a base real em 04/12/2026: o %
  recalculado bate com o da view nas 420 linhas, nos três percentuais.
- **Médias por fatura, custo por kWh e % da energia são razões de somas** (`RAZOES`): ticket =
  Σ valor ÷ Σ faturas, consumo = Σ kWh ÷ Σ faturas com consumo, % da energia = Σ kWh das pagas ÷ Σ kWh
  faturado, custo por kWh = Σ valor das faturas com consumo ÷ Σ kWh de consumo, % da injetada = Σ kWh
  faturado (ou não faturado) ÷ Σ kWh injetado. Valem igual para uma linha, um recorte ou o total, e só entram linhas que têm os dois lados.
  Média das médias daria outro número (ex.: 10 R$/fatura numa distribuidora e 111 noutra dá 101 no
  total, não 60). Conferido na base real em 08/12/2026 (nov/2026, todas as distribuidoras): ticket com
  compensação R$ 293,88 e sem R$ 1.521,23; consumo 1.090,7 e 1.309,8 kWh; 75,21% e 15,97% da energia
  faturada. Em 09/12/2026, na view do DEV (mesma nov/2026): custo médio R$ 0,4226/kWh (out: 0,4354),
  energia não faturada 945.920 kWh (= soma da `V_FATURA_SERENA`), 5,35% da injetada, e 93,96% faturada.
- **Filtro Pessoa (Todos / PF / PJ).** A view tem uma linha por tipo; o filtro recorta antes de juntar,
  em todas as telas, no resumo e no Excel (a aba Info diz qual tipo estava ativo). "Todos" soma os tipos,
  inclusive `NAO IDENTIFICADO`, que **só aparece em Todos**: PF + PJ fica um pouco abaixo (nov/2026: 24 de
  14.655 faturas pagas). View antiga, sem `TIPO_PESSOA`, vira tudo `NAO IDENTIFICADO`.

## Decisões de projeto

- **Abre no mês anterior ao corrente.** Em dezembro, é a competência de novembro que está sendo paga e
  capturada. O mês corrente tem quase tudo "aguardando fatura" (dez/2026: 16.150 de 16.817 UCs).
- **Mês corrente e futuro são marcados** (etiqueta no seletor, aviso no topo, faixa no gráfico) e a
  **variação deles fica neutra**, sem verde ou vermelho: "base faturada ▼ 91 p.p." em dezembro é o mês
  ainda não ter acontecido, não piora real.
- **A cor da variação depende do sentido do indicador** (`sentido` no catálogo): subir multa é ruim,
  subir % no prazo é bom. Volume (R$ pago, UCs) fica neutro, porque cresce com a base. Sempre com
  seta ▲▼, nunca só cor.
- **Colunas reservadas** (sempre nulas na view, `reservada=True` no catálogo) aparecem como card
  tracejado "em breve". Hoje nenhuma está em uso: o ticket médio virou linha dos cards de compensação e a
  energia disponível foi trocada por energia faturada.
- **Cards com linhas extras** (`extras` no catálogo): os de compensação trazem, sob o valor e a variação,
  o ticket médio, o consumo por fatura e o % da energia faturada. Entram no Detalhe, na Evolução e no
  Excel, e o card ainda abre a evolução do indicador principal.
- **Colunas explícitas no `.sql`**: coluna renomeada na view quebra com erro. Coluna nova na view não aparece
  no app até entrar no `.sql` **e** no catálogo (`COLUNAS` e `CARDS` em `indicadores.py`). O teste que cobrava
  isso (`test_catalogo_cobre_a_sql`) saiu do repo em 09/12/2026, então a conferência agora é manual: toda
  coluna do `SELECT` precisa de rótulo (ou estar em `APOIO`) e toda coluna do catálogo precisa estar em algum
  card.
- **Cores validadas, não escolhidas no olho.** Port em Python das contas do `validate_palette.js`
  (contraste WCAG e ΔE OKLab com simulação de daltonismo) contra o fundo do card `#2B2B2B`. O Coral
  Escuro oficial (`#D23532`) tem contraste 2,9 no fundo escuro e reprova como texto, então a variação
  "piorou" usa `#FF6B5E` (5,1). Detalhes no topo do `styles.css`.
- **Lista de ordens do Cadastro divergente: segunda view, só no clique.** O número do card continua vindo
  da `V_MONITOR_FATURAS` (agregada, sem as ordens). Para exportar as ordens, o botão do card lê a
  `V_MONITOR_FATURAS_CADASTRO_DIVERGENTE` (dbt `v_monitor_faturas_cadastro_divergente`, uma linha por ordem,
  ~270 no total), **só no 1º clique**; fica em cache até o **Atualizar**. Abrir o app não a lê, e, se ela falhar
  (sem acesso, fora do ar), só o botão dá erro: cards, telas e os outros Excel seguem de pé. A lista **não
  traz o nome do titular** nem quem aprovou ou cancelou a ordem (decisão de 09/12/2026; a view de origem
  limita o acesso por causa desses campos). As regras de recorte são as do card (`indicadores._recorte`):
  `NAO IDENTIFICADO` só aparece em "Todos". **Conferência**: a cada exportação o app compara as ordens do
  recorte com o número do card; se diferem, avisa na tela e na aba `Info` e manda clicar em Atualizar (a
  regra do status mora nas duas views de propósito, e o invariante `LISTA_DIFERE_DO_CARD` do dbt as mantém
  iguais). O arquivo sai com o vencimento mais antigo no topo e a data como data de verdade, e traz as duas
  UCs: a do SIGMA (para achar a ordem lá) e a consolidada (numeração do Fattureweb, outro número na maioria
  das ordens).
- **O export leva uma aba `Info`**: quando a base foi consultada, a fonte, o recorte e a regra dos
  totais. Quem recebe o arquivo precisa conseguir conferir de onde saiu cada número. Os valores vão
  crus (sem "mi"/"mil", com centavos), o cabeçalho traz a unidade e a 1ª linha/coluna ficam
  congeladas.

## Pendências

- **Acesso da Eli**: leitura na `RETAIL_PROD.BACKOFFICE.V_MONITOR_FATURAS` e uso de um warehouse. O app
  lê PROD desde 04/12/2026 (antes, `RETAIL_DEV`); trocar de banco é editar só o `FROM` do
  `scripts/sql/stg_monitor_faturas.sql`.
- **Custo médio por kWh e energia não faturada: já em `RETAIL_PROD`.** A Eli respondeu em 09/12/2026 (custo
  = valor pago ÷ consumo da UC; não faturada = custo de disponibilidade; % sobre a injetada). A view de PROD
  já traz as 3 colunas novas (`KWH_ENERGIA_NAO_FATURADA`, `VALOR_PAGO_COM_CONSUMO`, `KWH_CONSUMO_PAGAS`; 36
  colunas no total, conferido em 11/12/2026), então o app abre normalmente. Vale para as próximas mudanças:
  **promover o dbt antes de subir o app**, ou ele falha com "invalid identifier" ao abrir.
- **Promoção**: as duas views estão em `RETAIL_PROD` e foram validadas lá em 09/12/2026 (o grão por tipo e
  as colunas novas; a lista de ordens, que fecha com o card em todo mês e recorte). Para testar uma mudança
  de view antes de promovê-la, troque o `FROM` do `.sql` correspondente para `RETAIL_DEV` e volte antes
  de commitar; sem a view em PROD o app falha com "invalid identifier" (a lista, só no botão).
