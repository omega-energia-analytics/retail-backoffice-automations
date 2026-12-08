# Monitor de Faturas

App desktop que mostra, para cada **mês de referência** e **distribuidora**, como estão o pagamento das
faturas da distribuidora (SIGMA), o faturamento e o recebimento das faturas Serena, a compensação de
energia, as multas cobradas e a energia injetada. Feito com a Eli (backoffice) a partir do pedido de
02/12/2026; mesmo padrão de app do [monitor de NFF](../monitor_nff_app/README.md).

O insumo é uma view só, a `V_MONITOR_FATURAS` (modelo dbt `v_monitor_faturas`), já agregada em **uma
linha por mês + distribuidora**. As regras de cada coluna estão no `COMMENT` da view e resumidas no
catálogo de [`indicadores.py`](indicadores.py) (é o texto do ícone ⓘ de cada card).

## Rodar

```
cd scripts\jobs_backoffice\monitor_faturas_app
..\..\..\.venv\Scripts\python.exe main.py
```

- Login no Snowflake por `externalbrowser`, com as variáveis do `scripts/jobs_backoffice/.env`
  (`SF_ACCOUNT`, `SF_USERNAME`, `SF_WAREHOUSE`...). O navegador abre na primeira consulta.
- `MONITOR_FATURAS_WAREHOUSE=<nome>` usa outro warehouse só neste app (o padrão do `.env` vive com fila).
- `MONITOR_FATURAS_DEBUG=1` abre o DevTools do WebView.
- Testes (sem Snowflake): `..\..\..\.venv\Scripts\python.exe -m pytest tests`

## Telas

| Tela | O que responde |
|---|---|
| **Visão geral** | Um card por indicador, em 5 grupos (pedido da Eli de 08/12/2026: Pagamento, Compensação, Pendências, Base e faturamento, Recebimento): valor do mês, variação contra o mês anterior e minilinha dos últimos 12 meses. Clicar no card abre a Evolução dele. O Excel leva um indicador por linha, com o mês anterior e a variação. **Copiar resumo** põe na área de transferência um texto para colar no Teams: um card por linha, com a variação e, com 2 ou mais distribuidoras no recorte, "as que mais pedem atenção" (menor % no prazo, maior pendente, mais não capturadas, mais cadastro divergente, menor base faturada). |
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
fonte.py       → a única parte de rede: conecta e lê a view (scripts/sql/stg_monitor_faturas.sql)
indicadores.py → pandas puro: catálogo (colunas, grupos, cards) e as regras de junção. Testável sem Snowflake.
resumo.py      → texto do "Copiar resumo", montado com as mesmas funções dos cards (texto e card não discordam)
preferencias.py→ JSON das escolhas da tela no perfil do usuário (ler nunca falha)
ui/            → HTML/CSS/JS sem framework, sem build, sem CDN (gráficos em SVG à mão)
```

`indicadores.mes_a_mes` devolve a linha inteira de cada mês, e a Evolução é um recorte dela (uma coluna).
As duas compartilham a mesma janela e a mesma regra de buraco: mês sem linha vem nulo, não some.

A view inteira são ~420 linhas e ~9 s de consulta (04/12/2026). Ela vem **uma vez** para o cache, e
trocar mês, distribuidora ou tela é recorte em memória (~0,1 s). Só o botão **Atualizar** volta ao
Snowflake. A `Api` tem uma trava: o pywebview atende cada chamada numa thread, e sem ela duas telas
pedindo dados na abertura disparariam dois logins.

A barra lateral mostra **de qual objeto o app está lendo** (com selo DEV/PROD). O nome sai do próprio
`.sql`, que é o único lugar para trocar de banco.

## De onde vem cada coluna e a regra de negócio

A view tem 25 colunas: 2 chaves e 23 indicadores; o app lê 24 (a `KWH_ENERGIA_DISPONIVEL`, sempre nula, saiu da SELECT em 08/12/2026). **Tudo é calculado no dbt**, no projeto
`serena-analytics/retail-backoffice` (modelo `marts/v_monitor_faturas.sql` e a cadeia
`staging/v_monitor_faturas/stg_01…stg_06`); o app só lê a view e junta linhas. O texto oficial de cada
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
| **Compensação** | `v_faturas_pagas_compensacao` | Faturas **pagas** separadas em com e sem compensação de energia (cruza SIGMA com `fattureweb_saldos`). | As 4 colunas de compensação |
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
| `DISTRIBUIDORA` | Sigla como grafada no SIGMA (ex.: `COELBA`) | No Fattureweb casa pela `DISTRIBUIDORA_AJUSTADO`. Junto com o mês, é o grão: **uma linha por mês + distribuidora**. |

### Base e faturamento Serena

| Coluna (rótulo na tela) | Origem | Regra de negócio | Total no app |
|---|---|---|---|
| `QTD_UCS_ATIVAS` (UCs ativas) | SIGMA (`stg_02`) | UCs **distintas** com ordem de pagamento no mês e distribuidora, **em qualquer status** (inclusive `invoice cancelada`, `bloqueado por inadimplência` e `aguardando fatura`). Conta pela `UNIDADE_CONSUMIDORA_CONSOLIDADO`, então a UC renumerada não conta duas vezes. Oscila com a entrada e a saída de clientes. É o denominador do `PCT_FATURADO`. | soma |
| `QTD_UCS_FATURADAS` (UCs faturadas) | Fatura Serena × SIGMA (`stg_03`) | UCs distintas com fatura Serena **faturada** (mesmos status do `VALOR_FATURADO`) **e** ordem no SIGMA no mesmo mês e distribuidora. UC faturada sem ordem no SIGMA não entra, então **nunca passa das UCs ativas**. É o numerador do `PCT_FATURADO`. | soma |
| `PCT_FATURADO` (Base faturada) | `stg_06` | `100 × QTD_UCS_FATURADAS ÷ QTD_UCS_ATIVAS`, 2 casas. Quanto da base a faturar do mês já foi faturado. **Nulo** quando falta a fatura Serena ou a ordem no SIGMA. | recalculado: Σ faturadas ÷ Σ ativas |
| `VALOR_FATURADO` (Faturado) | Fatura Serena (`stg_03`) | Soma do `TOTAL_FATURAMENTO` das faturas Serena do mês em **todo status exceto** a lista *faturado* abaixo. Faturamento nulo conta 0. | soma |
| `VALOR_TICKET_MEDIO_FATURAS` (Ticket médio) | — | **Reservada, sempre nula.** A Eli pediu para não calcular agora; não há regra. | só com 1 distribuidora (e hoje é sempre vazio) |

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
| `QTD_FATURAS_CADASTRO_DIVERGENTE` (Cadastro divergente) | Ordens com status `cadastro divergente`: não serão pagas até o cadastro ser corrigido. | soma |

### Compensação de energia nas faturas pagas

Vêm da `v_faturas_pagas_compensacao` (`CLIENTES_COM_COMPENSACAO` etc., renomeadas no `stg_06` porque
contam **faturas**, não clientes). Só entram faturas **pagas**.

**Teve compensação** = a fatura paga tem linha em `fattureweb_saldos` para a mesma instalação
(`UNIDADE_CONSUMIDORA_CONSOLIDADO = NUMERO_DA_INSTALACAO`), distribuidora e mês, **e** essa linha tem
`ENERGIA_COMPENSADA > 0`. Sem linha, ou com compensado nulo ou zero, conta como **sem** compensação.

| Coluna (rótulo na tela) | Regra de negócio | Total no app |
|---|---|---|
| `QTD_FATURAS_PAGAS_COM_COMPENSACAO` (Pagas com compensação) | Faturas pagas com energia compensada no mês. | soma |
| `QTD_FATURAS_PAGAS_SEM_COMPENSACAO` (Pagas sem compensação) | Faturas pagas sem energia compensada. | soma |
| `VALOR_PAGO_COM_COMPENSACAO` (Valor pago com compensação) | Soma do valor dessas faturas, em reais. Nula quando não há fatura nessa condição. | soma |
| `VALOR_PAGO_SEM_COMPENSACAO` (Valor pago sem compensação) | Idem, sem compensação. | soma |

**Com + sem pode passar de `QTD_FATURAS_PAGAS`** (até 11 numa linha em 04/12/2026): se a instalação tem
mais de uma linha em `fattureweb_saldos` no mês, a fatura se repete no join e conta mais de uma vez. É
a regra herdada da query original da Eli, **mantida de propósito**.

### Recebimento das faturas Serena

Leem a fatura Serena (`stg_03`), pelo `TOTAL_FATURAMENTO` (nulo conta 0).

| Coluna (rótulo na tela) | Regra de negócio | Total no app |
|---|---|---|
| `VALOR_FATURAS_SERENA_RECEBIDO` (Recebido) | Soma das faturas Serena com status `recebido`. | soma |
| `VALOR_FATURAS_SERENA_PENDENTE_RECEBIMENTO` (Pendente de recebimento) | Soma das faturas Serena **não recebidas**: **todo status exceto** a lista *pendente de recebimento* abaixo. Inclui `aguardando recebimento` e `falha no pagamento`. | soma |

### Energia

| Coluna (rótulo na tela) | Origem | Regra de negócio | Total no app |
|---|---|---|---|
| `KWH_ENERGIA_INJETADA` (Energia injetada) | Saldos (`stg_05`) | Soma de `ENERGIA_INJETADA` da `fattureweb_saldos` por mês e distribuidora, em kWh. A tabela já trata COELBA e CELPE (que não informam compensado em kWh). Calculada por **balanço de saldo**, então **pode ser negativa** numa UC. Nula quando os saldos não têm linha no mês. A Eli tinha citado colunas da `v_fattureweb_faturamento`, mas a indicada para COELBA/CELPE é valor em R$, não kWh; ela aprovou esta fonte em 04/12/2026. | soma |
| `KWH_ENERGIA_DISPONIVEL` | — | **Não lida pelo app** desde 08/12/2026. A view ainda a publica, sempre nula. A Eli pediu para trocá-la por energia faturada. | — |

### Listas de status (exclusão, de propósito)

Três indicadores contam **todo status fora de uma lista de exclusão**, a pedido da Eli: o time de produto
renomeia status com frequência, e status novo ou renomeado **entra na conta** em vez de sumir calado.
Status comparado em texto exato: o do SIGMA tem acento, o da fatura Serena não.

| Indicador | Fonte | Conta todo status **exceto** |
|---|---|---|
| Pendente de pagamento | SIGMA | `pago`, `pago pelo cliente`, `cadastro divergente`, `invoice cancelada`, `bloqueado por inadimplência`, `fatura zerada`, `aguardando fatura`, `emissão em atraso` |
| Faturado (`VALOR_FATURADO` e `QTD_UCS_FATURADAS`) | Fatura Serena | `aguardando fatura`, `emissao em atraso`, `fatura gratis`, `fatura zerada`, `titulo cancelado`, `cadastro divergente`, `falha no pagamento` |
| Pendente de recebimento | Fatura Serena | `recebido`, `titulo cancelado`, `fatura gratis`, `fatura zerada`, `aguardando fatura`, `cadastro divergente`, `emissao em atraso` |

`falha no pagamento` fica **fora do faturado e dentro do pendente de recebimento** de propósito
(confirmado pela Eli): a fatura ainda não foi faturada, mas vai ser quando corrigirem, e entra no
pendente para ficar à vista como valor a receber.

### Nulo × zero, por fonte

Nulo = "a fonte **não tem linha** para esse mês e distribuidora"; zero = "a fonte tem dado e nada caiu
na condição". A tela mostra nulo como *sem dado na fonte*.

| Colunas | Nulas quando |
|---|---|
| As do SIGMA (UCs ativas, pago, prazo, pendente, não capturadas, cadastro divergente) | O par mês × distribuidora só existe na fatura Serena, sem ordem no SIGMA. Os dois `PCT_PAGO_*` também ficam nulos com `VALOR_PAGO` = 0. |
| As da fatura Serena (faturado, UCs faturadas, recebido, pendente de recebimento) | Não há fatura Serena no par. `QTD_UCS_FATURADAS` = 0 quando há fatura Serena mas nenhuma casa com a base do SIGMA. |
| `PCT_FATURADO` | Falta um dos dois lados (fatura Serena ou ordem no SIGMA). |
| `VALOR_MULTA_POR_ATRASO` | O Fattureweb não tem fatura da base Serena no mês (ex.: mês ainda sem fatura capturada). |
| Compensação | A `v_faturas_pagas_compensacao` não tem linha para o par (nenhuma fatura paga no mês). Os dois `VALOR_PAGO_*_COMPENSACAO` também ficam nulos quando não há fatura naquela condição. |
| `KWH_ENERGIA_INJETADA` | `fattureweb_saldos` não tem linha no mês. |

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
- **Ticket médio não tem junção** (média não soma): só aparece com uma distribuidora escolhida.

## Decisões de projeto

- **Abre no mês anterior ao corrente.** Em dezembro, é a competência de novembro que está sendo paga e
  capturada. O mês corrente tem quase tudo "aguardando fatura" (dez/2026: 16.150 de 16.817 UCs).
- **Mês corrente e futuro são marcados** (etiqueta no seletor, aviso no topo, faixa no gráfico) e a
  **variação deles fica neutra**, sem verde ou vermelho: "base faturada ▼ 91 p.p." em dezembro é o mês
  ainda não ter acontecido, não piora real.
- **A cor da variação depende do sentido do indicador** (`sentido` no catálogo): subir multa é ruim,
  subir % no prazo é bom. Volume (R$ pago, UCs) fica neutro, porque cresce com a base. Sempre com
  seta ▲▼, nunca só cor.
- **Colunas reservadas** (`VALOR_TICKET_MEDIO_FATURAS`, sempre nula na
  view) aparecem como card tracejado "em breve". Quando a view preencher, o card passa a mostrar o valor
  sozinho.
- **Colunas explícitas no `.sql`** e o teste `test_catalogo_cobre_a_sql`: coluna renomeada na view
  quebra com erro; coluna nova não some calada, porque o teste exige rótulo e card para ela.
- **Cores validadas, não escolhidas no olho.** Port em Python das contas do `validate_palette.js`
  (contraste WCAG e ΔE OKLab com simulação de daltonismo) contra o fundo do card `#2B2B2B`. O Coral
  Escuro oficial (`#D23532`) tem contraste 2,9 no fundo escuro e reprova como texto, então a variação
  "piorou" usa `#FF6B5E` (5,1). Detalhes no topo do `styles.css`.
- **O export leva uma aba `Info`**: quando a base foi consultada, a fonte, o recorte e a regra dos
  totais. Quem recebe o arquivo precisa conseguir conferir de onde saiu cada número. Os valores vão
  crus (sem "mi"/"mil", com centavos), o cabeçalho traz a unidade e a 1ª linha/coluna ficam
  congeladas.

## Pendências

- **Acesso da Eli**: leitura na `RETAIL_PROD.BACKOFFICE.V_MONITOR_FATURAS` e uso de um warehouse. O app
  lê PROD desde 04/12/2026 (antes, `RETAIL_DEV`); trocar de banco é editar só o `FROM` do
  `scripts/sql/stg_monitor_faturas.sql`.
- **Ticket médio**, quando ganhar regra, precisa também da regra do total (provavelmente Σ valor ÷ Σ
  quantidade, e para isso a view teria que publicar as duas partes).
