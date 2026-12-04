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
| **Visão geral** | Um card por indicador, em 6 grupos: valor do mês, variação contra o mês anterior e minilinha dos últimos 12 meses. Clicar no card abre a Evolução dele. O Excel leva um indicador por linha, com o mês anterior e a variação. **Copiar resumo** põe na área de transferência um texto para colar no Teams: um card por linha, com a variação e, com 2 ou mais distribuidoras no recorte, "as que mais pedem atenção" (menor % no prazo, maior pendente, mais não capturadas, mais cadastro divergente, menor base faturada). |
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
- **Colunas reservadas** (`VALOR_TICKET_MEDIO_FATURAS`, `KWH_ENERGIA_DISPONIVEL`, sempre nulas na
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
