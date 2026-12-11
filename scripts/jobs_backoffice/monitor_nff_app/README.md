# Monitor NFF

App desktop que responde, para cada usina GD e cada mês: **a fatura CUSD da distribuidora chegou?
chegou no prazo? já foi paga? e o prazo de pagar, está em dia ou venceu?** Uma linha por
projeto/mês, com NFF, UC, status, pagamento e vencimento.

## Por que existe

O acompanhamento era manual: abrir o FattureWeb, abrir o Oracle, conferir na planilha de controle,
repetir para ~80 usinas. O primeiro passo de automação foi o
[`jobs_adhoc/0_monitoramento_total_nff.py`](../jobs_adhoc/0_monitoramento_total_nff.py) — menu no
terminal, que já cruzava monitoramento × projetos. Ele mostrou o valor e os limites: terminal não
serve para quem só quer *olhar*, não dá para filtrar, e não tem como exportar para levar à reunião.

Daí este app. E a diferença real não é a interface: é que **uma fatura "não chegou" quase nunca
significa que ela não chegou**. Significa que ela chegou por um caminho que a fonte principal não
enxerga, ou que o número da nota está escrito diferente nas duas pontas, ou que o pagamento entrou
por outra porta do Oracle. Quase toda a regra que monta a base é sobre isso. Desde 07/12/2026 ela
mora no dbt, na view `V_MONITOR_NFF` (ver *Fontes de dados*), e o [`monitor.py`](monitor.py) ficou
com a regra do painel. O porquê de cada regra, com números de casos reais, estava no
`tests/README.md` do app, que saiu do repositório junto com a pasta de testes em 09/12/2026 (ver
*Limitações conhecidas*, no fim). **Leia esse arquivo, no histórico do git, antes de mexer na
lógica**, aqui ou no dbt. Aqui estão a arquitetura, a operação e as decisões de projeto; o
funcionamento técnico, módulo a módulo, e o que fazer quando algo quebra estão no
[`DOCUMENTACAO_TECNICA.md`](DOCUMENTACAO_TECNICA.md).

## Arquitetura

```
main.py     → sobe a janela pywebview, aponta pra ui/index.html, injeta a Api como js_api
api.py      → classe Api: cada método é chamado do JS e devolve {"ok": bool, "data"|"error"}
              guarda o CACHE da base (o pedaço caro)
monitor.py  → lê a base pronta (V_MONITOR_NFF) e aplica a regra do PAINEL: Pago, recorte do mês,
              Status, linha exibida, prazo. Pandas puro. A regra da BASE mora no dbt (ver Fontes)
db.py       → SQLite local: controle_nff (NFFs enviadas pro Oracle) + historico_fatura
              (o que mudou no painel ao longo do tempo)
config.py   → caminhos portáveis: env var > settings.json > default (~/Faturas Oracle/)
resumo.py   → contagem do mês (cards do Dashboard) e texto do "Resumo do dia" p/ o Teams — puro
anotacoes.py → anotações por fatura, compartilhadas pelo SharePoint (um JSON imutável por evento)
quick_invoices.py → tela "QuickInvoices - Usinas": busca, classifica e envia à planilha ADFDI
              (reaproveita scripts/app/create_quick_invoices.py — ver a seção própria abaixo)
contratos.py → aba Contratos: lê a V_VALIDACAO_CONTRATO (aluguel do contrato SUNO/Itabira) em
              segundo plano; os parâmetros do contrato são um espelho manual do dbt (PARAMETROS)
documentacao.py → aba Documentações: texto fixo de cada contrato, sem Snowflake
ui/         → HTML/CSS/JS servidos localmente (sem framework, sem build, sem CDN)
parceiros.py → tela "Faturas Parceiro" (planilha de contratos): DESLIGADA no menu desde 09/12/2026
              (não está em uso). O código segue todo no lugar; para religar, descomente o botão
              `data-view="parceiros"` no menu do ui/index.html.
```

Não há servidor nem porta: o `pywebview` embute o WebView do sistema e o JS chama Python direto via
`window.pywebview.api.<método>`. Por isso **não existe passo de build para a UI** — editar
`ui/app.js` e reabrir o app já reflete.

### Abas

| Aba (menu) | De onde vem | Estado |
|---|---|---|
| Dashboard | base cacheada (`V_MONITOR_NFF`) | ativa |
| Faturas - Usinas | a mesma base, recortada pelo mês de chegada | ativa |
| Em aberto - Usinas | a mesma base, janela de meses (vencidas e a vencer) | ativa |
| QuickInvoices - Usinas | `MONITORAMENTO_CUSD_NOVO_PIPE`, Oracle, logs do SharePoint e Excel (ADFDI) | ativa |
| Contratos | `V_VALIDACAO_CONTRATO`, só ao clicar em Validar | ativa (10/12/2026) |
| Documentações | texto fixo em `documentacao.py` | ativa (10/12/2026) |
| Faturas Parceiro | planilha de contratos dos parceiros | desligada desde 09/12/2026 |
| Histórico | SQLite local | desligada desde 10/12/2026 (o log segue sendo gravado) |
| NFFs, Processar Excel | SQLite local / planilha ADFDI | fora do menu (botões comentados no `index.html`) |

Religar uma aba desligada é descomentar o botão em `ui/index.html`; o código segue no lugar.

### Fontes de dados

Desde 07/12/2026 é **uma leitura só**: a view dbt `RETAIL_PROD.BACKOFFICE.V_MONITOR_NFF`, pela
chave `monitor_nff` do `conf_cusd_invoices.yml` ([`stg_v_monitor_nff.sql`](../../sql/stg_v_monitor_nff.sql),
colunas explícitas). Ela é o antigo `df_merged` pronto, uma linha por nota (~2.400), e o
`carregar_base()` só tipa as colunas (`_preparar_view`: datas para datetime, dinheiro para float).
Quem usa o app precisa da role `RETAIL_PROD_BACKOFFICE_V_MONITOR_NFF_RO`.

A view mora no repo `serena-analytics/retail-backoffice` (modelo `v_monitor_nff`; a regra de cada
coluna está em `models/schemas/v_monitor_nff.yml`) e lê as mesmas fontes que o app lia:
`USINAS_GERACAO` (âncora nota → acrônimo), `V_FATTUREWEB_USINAS`, `V_AP_ORACLE_NOVO_PIPE`,
`V_MONITORAMENTO_HIST_USINA` (cadastro, de/para UC) e `MAPA_USINAS` (usina nova chega no
FattureWeb com `CLIENTE_APELIDO` nulo, e é a UC do mapa que a mantém no universo — caso das Rio
Quente). Por dentro ela reaproveita as etapas do `monitor_nff_historico`, que são o port em SQL do
que este app fazia em pandas até 06/12/2026:

| Regra (como se chamava no app) | Etapa no dbt |
|---|---|
| âncora nota → acrônimo (query `job_monitoramento`) | `stg_02_faturas_monitoramento` |
| FattureWeb, uma linha por nota (query `fattureweb_usinas` + dedup) | `stg_03_fattureweb_usinas` |
| pagamento e parcela do Oracle (query `pagamentos_usinas`, `_prep_pag`, `_prep_inst`) | `stg_04` a `stg_06` |
| as duas cascatas de data (`_cascata_datas`) | `stg_07_faturas_cruzadas` (âncora) e `stg_10` (suplemento) |
| de/para de UC: cadastro e endereço (query `hist_usina_livia`, `_depara_uc_por_endereco`) | `stg_08`, `stg_09` |
| suplemento FW+Oracle | `stg_10_suplemento_fw` |
| âncora + suplemento numa base só | `stg_11_faturas_unificadas` |
| 2º passe de chave normalizada (`_completar_por_chave_normalizada`) | `stg_12_chave_normalizada` |

**Regra da base mudou? Muda no dbt**, com a suíte da view (`tests/v_monitor_nff`, invariantes e
monitores) antes do build. Aqui ficaram `pagamento_efetivo`, `marcar_substituidas`, `listar_meses`,
`montar_mes` e `montar_em_aberto`. As etapas `stg_13` a `stg_15` são o `montar_mes` em SQL (para o
histórico mensal do dbt); o desempate da linha exibida tem que ser o mesmo nos dois lados (ver
*Desempate da linha exibida*).

**Sem fallback, de propósito.** Se a view falhar (permissão, build quebrado), o `carregar_base()`
levanta erro com a role a pedir, em vez de abrir com uma regra diferente da validada. As chaves
antigas `pagamentos`, `pagamentos_installment` e `pagamentos_usinas` ficaram sem consumidor neste
repo (o conf diz isso); `job_monitoramento`, `fattureweb_usinas` e `hist_usina_livia` continuam
servindo outros jobs.

Há ainda uma 2ª leitura, só informativa: `_ler_carga_fw` pega o `MAX(UPLOADED_AT)` dos últimos 7
dias na `CONSUME_PROD.FATTUREWEB.CONSUMPTION_BILL_HISTORY_API` para o selo "última carga do
FattureWeb" (UTC convertido para BRT). Falhou, o selo some e o monitor segue.

A aba **Contratos** é uma leitura à parte: `RETAIL_PROD.BACKOFFICE.V_VALIDACAO_CONTRATO`, só quando se
clica em Validar, por uma conexão própria (`contratos.ContratosService`, que usa
`utils.src_usinas.initialize_snowflake_connection`). Não passa pelo cache da base nem pelo `carregar_base()`.

A view não filtra data: a base vem inteira e o recorte de mês é feito em memória (ver cache, abaixo).
A carga leva ~13–16 s no `SERENA_WH_XS` (medido sem cache de resultado em 07/12/2026; as 4 queries
antigas levavam ~12–14 s).

> O **Quick Invoices** (`app/create_quick_invoices.py`) **não** usa a âncora da view: desde
> 23/11/2026 ele lê a `MONITORAMENTO_CUSD_NOVO_PIPE` (réplica da lambda no Prefect 3,
> `stg_cusd_monitoring.sql`) mais o suplemento do FattureWeb. São duas fontes de nota diferentes
> para dois consumidores diferentes — mexeu numa, confira a outra.

#### Mudanças visíveis da troca (07/12/2026)

Validada contra o `carregar_base()` antigo em RETAIL_PROD: mesmas 2.416 linhas e as mesmas 3.444
linhas de painel em 42 meses. Em aberto, o texto do Resumo e os dois KPIs do observability saíram
idênticos (o KPI 1 conferido com um log sintético de 446 notas, porque o log real fica no
SharePoint). O que muda:

- **2ª via no FattureWeb.** A mesma nota com duas faturas (64 notas no histórico, nenhuma nos
  últimos 3 meses na data da troca). A view exibe a via **mais recente** (`DATA_INSERCAO`) e lista as
  outras em `OUTRAS_VIAS_FW`, que o painel ainda não mostra; antes a via exibida dependia da ordem
  das linhas. Efeito: `Fatura ID` de 22 usina-mês entre 2024-07 e 2026-06, e uma nota de COELBA
  (competência 01/2025) cuja via mais recente tem total zero passou a sair como **Zerada** (o card
  daquele mês muda, e o histórico de cada máquina grava uma alteração de `Total Fatura` dela na 1ª
  abertura).
- **`Total Fatura` virou número**: a coluna mostra `R$ 32.810,15` em vez do texto cru `32810,15`, e
  o export para Excel sai numérico. O histórico não vê mudança: o `db._num` já normalizava as duas
  formas (conferido: 3.443 de 3.444 faturas gravariam o mesmo texto; a outra é a nota acima).
- **Ordem de `NFF Adicionais`** em 17 usina-mês: as mesmas notas, em outra ordem, porque a ordem das
  linhas da base mudou (o `.sql` ordena por fonte, acrônimo, chegada e nota).
- **Ordem das tabelas dos KPIs** (observability): linhas da mesma usina, mês e status (ou origem)
  agora saem em ordem de NFF; antes saíam na ordem da base, que mudou (no KPI 2, 2 linhas de 2026
  mudariam de lugar sem esse desempate). Contagens e conteúdo iguais.

## Decisões de projeto (e por quê)

### A lista `PROJETOS` é hardcoded no código

As ~83 usinas, com `Dia` (prazo esperado de chegada) e `Forma Recebimento`, estão numa lista
literal no topo do [`monitor.py`](monitor.py). Não é elegante, e é proposital: o `Dia` é **acordo
comercial por usina**, não existe em nenhuma tabela, e mantê-lo em planilha significaria mais um
arquivo não versionado no caminho crítico. Aqui ele fica em `git log`.

Consequências que você precisa saber:

- **Usina nova / prazo mudou / distribuidora trocou → edite `PROJETOS`.** Não há outro lugar.
- **A mesma lista está duplicada** no `jobs_adhoc/0_monitoramento_total_nff.py`. Elas **já
  divergiram** no passado. O `0_` é o predecessor e está congelado; se você mexer nele, saiba que a
  fonte de verdade é o `monitor.py`.
- `Forma Recebimento = 'N/A'` (PI-JCO-01, PI-SRN-01, PI-SRN-04) **fica fora do painel**: fluxo
  manual, sem NFF rastreável. São as mesmas usinas da lista `nff_bloqueados` do
  `conf_cusd_invoices.yml` — nunca geram nota, então também não faz sentido cobrar fatura delas.
- `PROJETOS` **não tem data de entrada em operação**. Por isso mês anterior à primeira fatura da
  usina aparece como "Atrasada" — limitação conhecida, concentrada em 2025, some a partir de
  12/2025.

### O cache: base cara, recorte barato

`carregar_base()` conecta, lê a `V_MONITOR_NFF` e devolve a base inteira. `montar_mes()` fatia um
mês dessa base, em pandas puro, sem rede. A `Api` guarda o resultado de `carregar_base()` em memória.

Isso não é micro-otimização: **conectar reautentica no navegador**. Sem o cache, trocar o mês no
seletor abriria uma aba de login e releria a view para olhar *os mesmos dados* em outro mês. O
botão de recarregar (`force_refresh=True`) é o único caminho para bater no Snowflake de novo.

Se você adicionar algo ao pipeline, respeite a divisão: **regra da base no dbt (a view), rede em
`carregar_base()`, regra de mês em `montar_mes()`**. Foi o que permitiu testar a regra do painel
inteira sem mock de Snowflake.

### O export é o retrato da tela, e a aba `Info` diz de qual

Os botões de exportar gravam um `.xlsx` com o que a UI está mostrando: **base cacheada + filtros
ativos**. Quem recebe o arquivo não vê nada disso, então a pergunta "por que a NFF X não aparece no
relatório?" ficava sem resposta — base carregada horas antes? chip ou filtro escondendo a linha?

Por isso o export de **Faturas** (`exportar_excel(linhas, nome, info)`) ganha uma 2ª aba, `Info`, com
pares campo/valor: quando foi exportado, **quando a base foi consultada no Snowflake**, o mês do
painel, linhas exportadas × linhas do mês sem filtro, e o chip, a busca e os filtros de Status, Pago
e Prazo. A aba `Dados` continua igual (mesma ordem de colunas). Os exports de Parceiros, Histórico e
NFFs passam sem `info` e saem só com `Dados`; `info` é opcional na `Api`.

Se você criar um filtro novo na aba Faturas, acrescente-o em `infoExportFaturas()` ([`ui/app.js`](ui/app.js)) —
filtro que não está na `Info` volta a ser filtro invisível.

### O histórico grava mudança, não snapshot

> **A aba Histórico está desligada desde 10/12/2026** (sem uso): o botão do menu está comentado no
> `index.html`. A tela, a API e o gravador seguem intactos, e o histórico **continua sendo gravado**.
> Na faixa "o que mudou" do Dashboard, os itens que abriam o Histórico (chegaram, pagas, valor
> alterado) viram texto simples; "ficou vencida" segue levando a Em aberto. Para religar, descomente o
> botão: a faixa volta a linkar sozinha (`abaLigada('historico')` no `app.js`).

A aba **Histórico** responde "o que mudou nesta usina ao longo do tempo?" — a pergunta que o painel,
que só mostra o agora, não respondia. Grava em `historico_fatura` (mesmo SQLite do `controle_nff`,
então sobrevive a fechar o app).

A regra é **só mudança entra**. `registrar_snapshot` compara cada fatura com o último valor gravado
dela e insere uma linha por campo que mudou; abrir o app cinco vezes no mesmo dia sem nada mudar não
grava nada. Snapshot completo por carga seria ~83 projetos × meses × aberturas de fotos idênticas —
e a busca devolveria repetição em vez de história.

Decisões que não são óbvias:

- **A chave é (projeto, mês do painel, competência, NFF).** As quatro partes são necessárias, e
  cada uma pagou o preço de faltar:
  - sem `NFF`, a 2ª nota do mês (que o painel joga em `NFF Adicionais`) entraria no log como se a
    primeira tivesse mudado de número;
  - sem `mês do painel`, fatura que ainda **não chegou** — que não tem competência nem nota — teria
    a chave `(projeto, '', '')` e **todos os meses dela colapsariam numa só**. Como o mesmo projeto
    aparece `Pendente` no mês corrente e `Atrasada` num mês vencido, cada mês sobrescrevia o outro e
    o log registrava um vai-e-volta infinito, a cada carga (observado em produção: `PE-BMD-01` indo
    `Pendente → Atrasada` e `Atrasada → Pendente` no mesmo segundo, 170 linhas assim);
  - `competência` separa faturas de competências diferentes que caem no mesmo mês do painel, já que
    o recorte da aba Faturas é por data de **chegada**.

  Por isso a tabela mostra **Mês** e **Compet.** como colunas distintas: a fatura que ainda não
  chegou tem mês e não tem competência.
- **Fatura que ganha nota é adotada, não renasce** (`_adotar_sem_nff`). A NFF na chave cria um caso
  a resolver: a fatura aparece no painel *antes* de ter nota (como `Atrasada`/`Pendente`) e ganha a
  nota quando chega. Sem adoção isso a partiria em duas — a sem-nota congelando no último status e
  a com-nota nascendo do zero —, e `Atrasada → Chegou`, a transição que motivou a aba, nunca
  apareceria. A adoção transfere o histórico e registra a chegada da nota como um evento `NFF`. Só
  adota se a nota ainda não tem história própria: se já tem, a sem-nota é outra fatura.
- **NFF ausente vira `''`, não `NULL`.** `NULL` não casa com `=` em SQL, então a linha nunca
  reencontraria o próprio estado anterior e "apareceu" se repetiria a cada carga.
- **A comparação é textual e a representação precisa ser estável** (`db._txt`): bool vira
  `sim`/`nao` e dinheiro vira sempre `1234.56`. Sem isso, ruído de ponto flutuante
  (`19142.039999999997`) viraria mudança a cada carga. Um centavo de diferença continua sendo
  mudança — a divergência FW × Oracle é real e é justamente o que se quer ver.
- **`Total Fatura` chegava do FattureWeb como TEXTO em formato brasileiro** (`'32810,15'`), enquanto
  `Valor Oracle` chega como float. São a mesma grandeza e precisam virar a mesma coisa antes de
  comparar (`db._num`, que também trata o separador de milhar `'1.234,56'`). Sem isso `'7575,1'` e
  `'7575,10'` contariam como mudança, e a tela mostrava o texto cru porque `Number('32810,15')` é
  `NaN` no JS. No `monitor.py` a armadilha é a mesma: `pd.to_numeric('32810,15')` também é `NaN`, e
  por isso a `Divergência Valor` nunca era calculada fora dos testes (que montam o total como float).
  Lá a conversão é `monitor._dinheiro`, mesma regra do `db._num`. Desde 07/12/2026 o total chega
  **numérico** da `V_MONITOR_NFF` e a tela passou a formatá-lo em R$; foi a normalização do `db._num`
  que fez a troca de tipo não virar "valor alterado" em todo o histórico. É a mesma família de
  armadilha que as datas (ver *Datas: nenhuma fonte concorda com a outra*): **nada aqui garante que
  uma coluna tenha o tipo que o nome sugere.**
- **`Divergência Valor` fica fora dos campos vigiados**: é derivado de `Total Fatura` e
  `Valor Oracle`, então registrá-lo duplicaria toda mudança de valor.
- **A gravação roda no `_base()`, não no `carregar_faturas()`.** Precisa cobrir todos os meses da
  base, não só o que o usuário abriu — senão mês que ninguém olhou nunca entraria no log. E falha
  ali não derruba a carga: ficar sem app por causa do log seria pior que ficar sem uma linha dele.

A busca (por acrônimo, projeto ou NFF) é uma só e acontece no SQL, indexada. É o que permite seguir
a mesma usina — ou a mesma nota — ao longo de vários meses.

**A carga inicial fica escondida por padrão.** A primeira gravação de um banco registra todo o
acervo que já estava no painel (~2.000 faturas, milhares de linhas, todas com `De` vazio e o mesmo
timestamp). Isso não é mudança, é o retrato de quando o log passou a existir — e mostrá-lo afoga a
mudança de verdade. `db.carga_inicial_em()` marca esse instante e `buscar_historico` corta a partir
dele; o check *incluir carga inicial* na UI traz de volta. O corte é a **primeira** gravação e não
desliza: se deslizasse, a cada carga a anterior viraria "inicial" e sumiria da tela.

O rodapé da aba mostra onde o arquivo mora (`~/Faturas Oracle/controle_nff.db`) e desde quando grava
— "onde isso fica salvo?" é a primeira pergunta de quem abre.

### Toda fonte nova entra como degrau, nunca como substituição

O padrão de todo o pipeline: a fonte que já existia continua mandando, e a nova só preenche o
que ficou vazio (`fillna`, ou escrita condicionada a `isna()`). Vale para pagamento (3 degraus,
`pagamento_efetivo` aqui), data (2 cascatas), de/para de UC (3 fontes) e chave de nota (2 passes) —
essas três no dbt desde 07/12/2026, com a mesma regra (`COALESCE` no lugar do `fillna`).

Por que: as saídas deste app vão para reunião e para planilha de acompanhamento. Uma mudança que
altera linha que já estava certa é ruído que ninguém consegue auditar. Assim, o pior caso de um
degrau novo é *não melhorar* uma linha — nunca piorar.

Corolário nas colunas de saída: **coluna nova entra no fim da lista**, nunca no meio (`Fonte
Pagamento`, `Competência`, `Faturas no Mês`, `NFF Adicionais`, `Valor Oracle`, `Divergência Valor`,
`Fatura Zerada`, `NFF Cancelada` e as de vencimento entraram assim). Quem consome lê por nome, mas quem exporta para Excel lê por posição.

### Valor da fatura: o painel mostra as DUAS pontas, não escolhe

`Total Fatura` vem do FattureWeb e `Valor Oracle` (`V_AP_ORACLE_NOVO_PIPE.INVOICEAMOUNT`) vem da mesma
fonte que responde o `Pago`. Elas **deveriam** bater e não batem: a NFF `047744547` vale
`19.142,04` no FattureWeb e `7.525,59` no Oracle. Como o ✓ de pagamento é do Oracle e o valor
exibido era só o do FattureWeb, a leitura natural do painel era "os 19.142,04 foram quitados" —
quando o que entrou na AP foi 7.525,59.

O painel não tenta decidir qual está certo (fatura lançada parcialmente, valor digitado errado e
NFF reutilizada produzem o mesmo sintoma e a resposta é caso a caso). Ele mostra os dois números e
`Divergência Valor` = `Total Fatura − Valor Oracle`; a UI marca em vermelho com ⚠ quando a
diferença passa de 1 centavo (abaixo disso é arredondamento das duas pontas). Fatura ainda não
lançada no Oracle sai com as duas colunas vazias, não como divergência do total inteiro.

O `Valor Oracle` depende do **2º passe de chave**, não só do merge exato: NFF com zero à esquerda
(`047744547` no monitoramento, `47744547` no Oracle) não casa no merge, e sem completar o valor
nesse passe ela aparecia paga com o valor em branco. O passe do valor é uma chamada **separada** da
do pagamento — ver a seção correspondente do `tests/README.md` (no histórico do git), que explica por
que juntá-los quebraria o resgate de pagamento do GO-MNU-01. Desde 07/12/2026 o passe é a etapa
`stg_12_chave_normalizada` do dbt, com a mesma separação.

### Geração da usina no mês (aba Faturas - Usinas)

Desde 09/12/2026 a aba traz, a pedido da Neiva, a geração que a `usinas_geracao` calcula: `Mês
Geração`, `Injetado`, `Consumo Usina` e `Saldo Acumulado` **da fatura** e **da planilha manual**
(`GERACAO_MANUAL`), e `Crédito Disponível`, tudo em kWh. As colunas vêm da `V_MONITOR_NFF` (9 colunas
no fim, ver o `v_monitor_nff.yml`); o app só as tipa e exibe. Os nomes na tela seguem o padrão do
painel (`Injetado Fatura (kWh)`, ...); na view são os da `usinas_geracao` (`INJETADO_FATURA_KWH_FATURA`,
`INJETADO_FATURA_KWH_MANUAL`, `CREDITO_DISPONIVEL_KWH`, ...).

O que é preciso saber para ler certo:

- **É da usina no mês, não da nota.** O valor vem na nota que a `usinas_geracao` escolheu para o
  par usina/mês. Nota do suplemento FW+Oracle sai com `—`, e quando a usina tem duas notas
  candidatas no mesmo mês a escolha é arbitrária (98 pares na validação de 17/11/2026; no recorte
  vivo foram 3 de 534 usina-mês): a outra pode aparecer sem valor. O selo `+1` do `NFF Adicionais`
  já marca esses casos.
- **O mês dos kWh quase nunca é o mês da aba.** A aba recorta pela chegada da nota; a geração é do mês
  anterior em ~72% dos casos (medido em 09/12/2026). Por isso a coluna `Mês Geração` (MM/AAAA) vem
  junto: ela diz de que mês são os kWh. Não confundir com `Compet.`, que é a competência da fatura.
- **`Crédito Disponível` pode não ser confiável.** Com `Saldo Inconsistente` (a variação do saldo
  supera a injeção do mês) a tela mostra o número em vermelho com ⚠ e o motivo no tooltip, igual ao
  `Valor Oracle` divergente — não esconde. Exemplo real: BA-IRM-01 em 11/2026, crédito de
  −363.457 kWh. No Excel a coluna `Saldo Inconsistente` sai por extenso (`Sim`/`Não`).
- **Vazio não é zero.** `—` é "sem informação" (sem linha manual, sem fatura, suplemento); `0` é
  zero kWh de verdade e aparece como `0`.
- **Fica de fora o mês manual sem nota.** Os meses preenchidos só na planilha manual não têm nota,
  logo não têm data de chegada e a aba (que recorta por chegada) não os mostra (37 linhas em
  09/12/2026). Uma visão por usina e mês resolveria; hoje não existe.
- **Histórico e "Em aberto" não mudam:** as colunas não entram em `CAMPOS_HISTORICO` (nem no export do
  Em aberto); é só da aba Faturas e do export dela, no fim das colunas.

### Código de barras (aba Faturas - Usinas)

Desde 09/12/2026 a aba traz o `Código de Barras` da nota, ao lado do `Fatura ID`, com clique para
copiar. Vem da `V_MONITOR_NFF` (`CODIGO_DE_BARRAS`, 32ª coluna, a última); o app só repassa como
**texto** — 47 dígitos não cabem em número, e o export grava texto para o Excel não arredondar.

- **Só dígitos.** A view tira pontos, traços e espaços, e também o prefixo de banco no formato
  `NNN-N` (seguido de espaço) que algumas faturas trazem (sem tirar, o número ficaria com 51 dígitos). Sobram só 47 (boleto
  bancário) ou 48 (arrecadação); em 09/12/2026 eram 1.733 e 178 das 2.416 notas.
- **É o código "oficial" da nota, não o da via exibida.** A nota com 2ª via no FattureWeb mostra a via
  mais recente, que costuma ser uma recoleta do WEBCRAWLER sem código, PIX e total (46 de 66 notas
  com 2ª via estavam sem código). A view usa o código da via exibida e, se ela não traz, o da via mais
  recente da mesma nota que traga. Medido: a emissão é igual em todas as vias e nenhuma nota tem dois
  códigos diferentes (20 de 20 iguais), então é o mesmo boleto. Só o código faz esse fallback: o
  `Fatura ID`, o total e as datas seguem os da via exibida.
- **Vazio = nenhuma via da nota tem código** na fonte (~1,4% das linhas, 15 notas com 2ª via). A tela
  mostra `—`.
- **Busca:** colar o código do boleto na caixa de busca da aba acha a nota.
- **Histórico e "Em aberto" não mudam:** a coluna é só da aba Faturas e do export dela, no fim.
- A regra e as travas (invariantes e monitores) estão em `tests/v_monitor_nff/README.md` do dbt.

### Fatura zerada: chegou, mas não há o que pagar

Fatura com `Total Fatura` = 0 no FattureWeb não tem pagamento — e aparecia como "A pagar" para
sempre. Caso real em out/2026 (GO-MNU-01 e GO-RIQ-04), confirmado pelo Backoffice: são faturas
zeradas que não precisam ser pagas.

A marca é a coluna `Fatura Zerada`, e **não** um valor novo em `Status` nem em `Pago`:

- `Status` responde só "chegou no prazo?" — e a fatura zerada chegou (às vezes atrasada, o que
  continua valendo informar). Um status novo também ficaria fora de toda regra que testa
  `Chegou`/`Chegou atrasada` (cards, chips, filtros).
- `Pago` continua booleano porque é campo vigiado do histórico e lido pela exportação; virar um
  terceiro estado mudaria valor de coluna existente.

Quem traduz é a UI: com `Pago` falso e `Fatura Zerada` verdadeiro, a célula mostra **Zerada** (cinza),
a fatura sai do card/chip "A pagar" e entra em "Zeradas", e a exportação escreve `Zerada` na coluna
Pago. Total **ausente** não é zero: sem `Total Fatura`, a fatura segue "A pagar".

### Vencimento: o prazo de pagar é outra pergunta que o `Status`

`Status` responde "a fatura **chegou** no prazo?" (contra a `Data Esperada`, o `Dia` de `PROJETOS`).
Não diz se ela já passou do **prazo de pagar**, e uma fatura chegada e não paga não mostrava isso.
Desde 13/11/2026 o painel cruza o **vencimento impresso na fatura** (`VENCIMENTO_FW`, FattureWeb)
com o pagamento — as colunas `Vencimento`, `Prazo Pagamento`, `Situação Prazo`, `Dias Prazo`,
`Vence Logo` e `Valor Fatura`, todas no fim da lista de saída. `Status` e `Pago` não mudaram.

- **Prazo = vencimento; sábado/domingo vale até a segunda** (`_prazo_util`). Feriado não é tratado.
  A mesma regra está em `observability/.../kpis.py` (`prazo_util`), porque o KPI 2 e este painel
  precisam julgar "vencida" igual. **Mudou aqui? Mude lá.** São duas cópias de 3 linhas, de propósito:
  o `kpis.py` é puro e testável sem importar o `monitor.py` (que puxa Snowflake).
- **`Situação Prazo`** (`_situacao_prazo`): `Vencida` (não paga e o prazo passou), `Em dia` (não paga e
  o prazo ainda vale — vencer **hoje** ainda é em dia), `Paga no prazo`, `Paga com atraso`, `Paga`
  (paga pela parcela do Oracle sem data nenhuma: não dá para julgar) ou vazio (sem vencimento no
  FattureWeb, fatura zerada ou NFF cancelada: não há prazo a cobrar). `Dias Prazo` é a folga entre o
  prazo e o pagamento (ou hoje, se não paga): positivo sobrou prazo, negativo é atraso.
- **`Vence Logo`** = `Em dia` com folga ≤ `DIAS_ALERTA_PRAZO` (2). Alimenta o selo âmbar, o chip e o
  card "Vence ≤2d". O número também está escrito nos rótulos da UI (`app.js`) — mexeu na constante,
  ajuste os textos.
- **`Valor Fatura`** = `Total Fatura` do FW e, sem ele, `Valor Oracle`. Existe para o card somar as
  vencidas em R$. Não é o valor pago (ver *Limitações*).
- **A UI**: `Vencimento` em vermelho só quando `Vencida`; coluna `Prazo` com o selo; chips/cards
  `Vencidas` e `Vence ≤2d` (com R$); filtro `Prazo`; linha vencida ganha o fundo de `row-danger`.
  O chip antigo "Vence ≤3d" virou **"Chega ≤3d"**: ele sempre mediu a **chegada** da fatura
  pendente (`Dias Restantes`), e o nome colidia com o vencimento de verdade.
- **Só vale para o mês de chegada** que a aba está mostrando: uma fatura de outubro vencida e sem
  pagamento não aparece em novembro. Para "o que está vencido agora, de qualquer mês" existe a página
  **Em aberto - Usinas** (próxima seção). A visão por mês do vencimento é a da aba KPIs do observability.
- Data de pagamento do degrau 3 (parcela) é aproximada, então `Paga no prazo`/`Paga com atraso`
  nessas faturas também é (a coluna `Fonte Pagamento` sinaliza).

### Refaturamento: a versão válida é a exibida

A distribuidora às vezes reemite a fatura do mês (mesma competência, outra NFF), e só a última
versão vira NFF ativa e é paga. Caso real, Equatorial GO, competência 09/2026: emissões de 07/09
reemitidas em 09/09. O painel escolhia a linha exibida só por fonte e data — preferindo a linha do
monitoramento — e exibia a versão morta como "a pagar", com a paga escondida em `NFF Adicionais`
(GO-NVP-01 mostrava a NFF **cancelada** no Oracle; GO-RIQ-02, uma versão que nunca foi lançada).

- `fatura_valida()`: tem NFF ativa no Oracle (lançada e não Cancelada) ou já foi paga.
- `marcar_substituidas()`: fatura não válida cuja usina tem outra **válida da mesma competência**
  (`MES_REF_FW`). Só mesma competência: faturas de competências diferentes no mesmo mês
  (BA-BAR-01, mai/2026) não são substituição. Sem competência, nada é marcado.
- `montar_mes` troca a linha escolhida pela versão válida **só** quando a escolhida é substituída;
  qualquer outra escolha sai idêntica. A substituída segue contada em `Faturas no Mês` e listada em
  `NFF Adicionais`.
- `STATUS_NFF` (status da NFF no Oracle; hoje vem da `V_MONITOR_NFF`, etapa `stg_04`) alimenta a
  coluna nova `NFF Cancelada`: NFF cancelada sem versão válida aparece como **Cancelada** (mesmo
  tratamento da Zerada) e sai do "A pagar".

No mesmo dia: a `stg_pagamentos_usinas.sql` ganhou a perna `MAPA_USINAS` que a
`stg_fattureweb_usinas.sql` já tinha. Sem ela, usina com apelido nulo no FattureWeb (Rio Quente)
entrava no painel mas nunca tinha o pagamento buscado — a regra "mude aqui também" do header não
tinha sido seguida em 15/10/2026. (As duas pernas hoje estão nas etapas `stg_03` e `stg_04` do dbt.)

### Desempate da linha exibida

Quando uma usina tem mais de uma fatura no mês de chegada, `montar_mes` exibe uma e joga as outras
em `NFF Adicionais`. A ordem é `ORDEM_LINHA_EXIBIDA`: linha do monitoramento antes da suplementar,
depois a maior `DATA_REFERENCIA`, a maior `DATA_CHEGADA` e, desde 07/12/2026, a maior
`NOTA_FISCAL`. Sem esse último critério, empate total (mesma fonte, competência e chegada) era
decidido pela ordem das linhas que o Snowflake devolvia — o mesmo mês podia exibir outra nota a cada
carga (13 usina-mês nessa situação entre 2024 e 2025, nenhum nos últimos 3 meses). A troca do
refaturamento (`_trocar_substituidas`) usa o mesmo desempate.

É a mesma ordem da etapa `stg_14_fatura_do_mes` do dbt. **Mexeu num, mexa no outro**, senão o
histórico mensal do dbt e o painel passam a exibir notas diferentes para o mesmo usina-mês.

### Em aberto - Usinas: vencidas de todos os meses

A aba Faturas recorta pelo mês de **chegada**, então a fatura de outubro vencida e sem pagamento
some em novembro — justo quando é a mais urgente. A página **Em aberto** responde outra pergunta:
"o que eu preciso pagar ou cobrar agora?".

`monitor.montar_em_aberto(df_merged, df_projetos, meses)` percorre os meses da janela, chama
`montar_mes` em cada um e fica com `Situação Prazo == 'Vencida'` ou `Vence Logo`, acrescentando
`Mês Painel` ('AAAA-MM', o mês de chegada). **Não tem regra própria**: o que ela diz é, por
construção, o que a aba do mês diz. Ordem: vencidas antes das que ainda vencem e, dentro do grupo,
a de maior urgência primeiro (`Dias Prazo` crescente).

- **Janela padrão de 3 meses** (corrente + 2; `EM_ABERTO_MESES`), ajustável na tela (1/2/3/6/12).
  Fatura vencida há muito e "sem pagamento" costuma ser pagamento que o Oracle não enxerga, não
  cobrança de verdade; uma lista de trabalho cheia de histórico velho é uma lista que ninguém usa.
  **Ainda não foi medido com a base real** quantas vencidas aparecem por janela — meça antes de
  confiar no número de 6 e 12 meses.
- **Herda a limitação do `montar_mes`**: uma linha por usina/mês. Uma 2ª fatura do mesmo mês fica
  em `NFF Adicionais` na aba do mês e não entra aqui.
- Os cards **Vencidas** e **Vence ≤2d** do Dashboard contam a janela inteira (o rótulo diz "últimos
  N meses") e abrem esta página. Se a busca da janela falhar, caem nos números do mês.
- Não é cacheada: "vencida" depende de hoje e a conta (alguns `montar_mes`) é barata.

### O que mudou desde a última abertura (faixa do Dashboard)

Faixa no topo do Dashboard: "Desde sua última abertura (02/12 08:50): 4 faturas chegaram · 1 paga ·
2 ficaram vencidas (AA-01, BB-01) · 1 valor alterado". Cada item é um link: os de chegada, pagamento
e valor abrem o **Histórico** recortado a partir daquele instante (`desde`) e no campo certo; o de
vencidas abre a página Em aberto.

- **Baseline por sessão.** A `Api` lê a visita anterior **uma vez**, no `__init__`, e a cada carga
  sobrescreve a tabela `visita` (1 linha: instante da carga + conjunto de vencidas). Como o baseline
  fica fixo na sessão, recarregar ou auto-atualizar *soma* mudanças em vez de zerar o aviso.
- **O instante gravado é o `observado_em` do histórico** (mesma string), e a conta é
  `observado_em > ultima_em`, estrito: as linhas da própria carga que a visita guardou já foram vistas.
- **Chegaram / pagas / valor alterado** vêm do `historico_fatura` (`db.mudancas_desde`), contando
  **faturas** (chave projeto/mês/competência/NFF) e não linhas. `Chegou ↔ Chegou atrasada` não é
  chegada; a 1ª aparição de um valor (`valor_de` vazio) não é alteração; a carga inicial nunca entra.
- **"Ficou vencida" NÃO vem do histórico.** Vencer não muda nenhum campo vigiado — é o tempo
  passando. Por isso a `visita` guarda o conjunto de vencidas (`db.chave_vencida`: acrônimo|mês|NFF)
  e `db.novas_vencidas` é a diferença contra o conjunto de agora. Não use `Situação Prazo` como campo
  vigiado: na 1ª carga depois da mudança, todas as faturas existentes gerariam uma linha "de vazio
  para X" e afogariam o log.
- **Limites conhecidos:** é por PC (o SQLite é local); o histórico só registra o que o app viu com a
  base carregada, então um fim de semana sem abrir aparece junto na segunda; usina nova em `PROJETOS`
  que já tenha faturas na base conta como "chegaram" nos meses antigos; os links de chegada/pagamento
  mostram *todas* as transições do campo `Status`/`Pago` no recorte (inclui `Pendente → Atrasada`),
  então o número da faixa pode ser menor que as linhas do Histórico.
- Primeira abertura com o recurso (sem `visita`): a faixa só explica que passa a valer na próxima.

### Resumo do dia para colar no Teams

Botão **Copiar resumo do dia** no Dashboard. `Api.gerar_resumo_dia` junta o mês do seletor, a
janela de Em aberto da tela e a faixa "o que mudou" e devolve **texto simples** (emoji + quebra de
linha) — negrito e tabela dependem de como o Teams interpreta a colagem; só vale a v2 depois de testar
no PC de quem usa. Seções: mês (chegaram/pendentes/atrasadas/pagas/a pagar), vencidas, vencem em até
2 dias, ainda não chegaram (agrupadas por distribuidora, que é como se cobra), divergência de valor
FW × Oracle e "desde a última abertura". Seção vazia não aparece; até 10 itens por seção, com
"… e mais N". O cabeçalho diz de quando é a base e a última carga do FattureWeb.

O texto mora em `resumo.py` (puro, testado). A **contagem do mês também**: `resumo.contar_mes` era
inline no `resumo_dashboard`, e agora cards e texto usam a mesma função — número que o card mostra e
o texto contradiz seria pior que não ter o texto. A extração foi conferida contra o código antigo
em 2.000 conjuntos de linhas aleatórias (resultado idêntico).

### Anotações por fatura: o mesmo princípio do log do Quick Invoices

Coluna **Obs** em *Faturas - Usinas* e *Em aberto - Usinas* (e chip **Com obs**): clicar abre um
modal com a conversa daquela fatura e um campo para anotar. Existe porque a cobrança tem coisas que o
dado não guarda ("liguei na distribuidora, prometeram a 2ª via para quarta") e **mais de uma pessoa
olha a mesma fatura** — por isso não é SQLite local, e sim a pasta compartilhada do SharePoint.

O princípio é o do `app/quick_invoices_log.py` (ler o docstring de `anotacoes.py`):

- **Um JSON imutável por evento**, nome `AAAAMMDDTHHMMSS_usuário_máquina_sufixo.json`. Ninguém edita
  arquivo de ninguém, então **não há conflito de escrita** — o motivo de não pôr o SQLite numa pasta
  compartilhada/OneDrive (dois escritores corrompem o arquivo).
- **Local primeiro**: grava em `~/Faturas Oracle/anotacoes_monitor_nff/pendentes/`, sobe pelo Graph e
  move para `enviados/`. Sem rede a anotação fica salva (marcada com um relógio, "só neste PC") e sobe no próximo
  sincronismo; nunca se perde.
- **Leitura listando a pasta**, com a janela (`JANELA_DIAS` = 365) filtrada pelo nome do arquivo antes
  do download. O que já veio fica em `enviados/`, então só o que é novo baixa.
- **Pasta própria no SharePoint** (`anotacoes_monitor_nff.pasta_shp` no `conf_cusd_invoices.yml`),
  separada de `log_quickinvoices`: o `baixar_logs_sharepoint` baixa **todo `.json`** de lá e o KPI 1 lê
  esse log. Misturar formatos desperdiçaria download e arriscaria o KPI.
- **Quem escreve é o app** (client_credentials, `.env`); o autor é o usuário do Windows, gravado dentro
  do JSON. Serve para anotação interna, **não é trilha de auditoria**.

Decisões que não são óbvias:

- **A chave é (acrônimo, mês do painel), sem NFF.** A anotação de cobrança nasce *antes* da nota
  ("a fatura não chegou, cobrei a distribuidora"); com a NFF na chave ela se perderia no dia em que a
  nota chega — o mesmo problema de órfã do histórico (`_adotar_sem_nff`). Consequência: a mesma
  anotação aparece nas duas páginas (o `Mês Painel` da linha de Em aberto é o mês de chegada, igual ao
  mês do seletor de Faturas) e **uma 2ª fatura da mesma usina no mesmo mês compartilha a conversa**.
- **Editar não existe; excluir é um evento novo** (`exclusao`, com o `alvo`), porque arquivo não se
  altera. Qualquer pessoa pode excluir (pede confirmação). O arquivo da anotação **continua no
  SharePoint**; a tela é a junção dos eventos (`consolidar`). Para corrigir, escreve-se outra anotação.
- **`criado_em` tem microssegundos** de propósito: com segundos, duas anotações seguidas empatavam e o
  desempate pelo id (aleatório) embaralhava a conversa.
- **Não é ao vivo.** Quem escreveu vê na hora; as outras pessoas veem depois do próximo sincronismo:
  abrir uma tela com a coluna, **botão Atualizar** (e o auto-atualizar de 15 min, que usa o mesmo
  caminho) ou ao salvar. A tela abre com o que está no disco e sincroniza em seguida, sem travar. As
  telas Parceiros, QuickInvoices e Histórico não sincronizam (não têm a coluna). A aba Info do export
  diz quando foi o último sincronismo — "por que a anotação X não aparece?" tem resposta.
- **Texto digitado entra sempre escapado** (`esc`) antes de virar HTML; limite de 1.000 caracteres.
  `Esc` não fecha o modal com texto digitado; `Ctrl+Enter` salva.
- Os exports de Faturas e Em aberto ganham a coluna **Observações** (no fim) com autor, data e texto.

O serviço (`AnotacoesService`) recebe token, upload e download por injeção; os testes
(`tests/test_anotacoes.py`, no git antes de 09/12/2026) simulavam o SharePoint com um dict e duas "máquinas" (duas pastas locais).
**O que os testes nunca cobriram:** a escrita real na pasta nova do SharePoint (a permissão do app já vale
para `log_quickinvoices`, no mesmo drive, mas a pasta nova só passa a existir no primeiro envio — teste
salvando uma anotação e conferindo o arquivo no SharePoint antes de divulgar).

### A aba KPIs do monitor de observability lê esta base

`observability/monitor_observability_app` (aba KPIs) não tem query própria: chama
`carregar_base()` e aplica `pagamento_efetivo()` em todas as linhas, para que NFF, "Pago", data
de pagamento e valores batam com este painel por construção. Consequências para quem mexe aqui:

- **`pagamento_efetivo()` é a regra única de "Pago".** Era inline no `montar_mes`; saiu para uma
  função para os dois consumidores usarem a mesma. Mudou a cascata? Muda ali.
- **`VENCIMENTO_FW`** (vencimento impresso na fatura, do FattureWeb) nasceu para o KPI 2 e hoje é
  dividido: o painel também o exibe (ver *Vencimento*, acima).
- **`DATA_NFF`** (INVOICEDATE do Oracle, completada pela chave normalizada em passe próprio, hoje na
  `stg_12`) existe só para os KPIs; o painel não a exibe. É coluna nova e não reaproveita
  `DATA_INVOICE` de propósito: completar `DATA_INVOICE` moveria faturas de mês na cascata.
- Renomear ou remover coluna da `V_MONITOR_NFF` quebra o painel e a aba KPIs. O
  `stg_v_monitor_nff.sql` lista as colunas, então a falha é na carga (erro claro), não coluna vazia;
  e um teste (`test_colunas_do_kpi_estao_no_select_da_v_monitor_nff`, em
  `scripts/jobs_backoffice/tests/test_kpis_cusd.py`) confere que o SELECT traz as colunas do KPI
  (`COLUNAS_ESPERADAS` do `kpis.py`). O teste equivalente do painel saiu com a pasta de testes do app:
  ao mexer nas colunas, confira à mão que o `.sql` traz tudo o que `monitor.py` e `app.js` leem.

### QuickInvoices - Usinas: o notebook dentro do monitor, em dois passos

A tela faz o que `notebooks/nb_quick_invoices.ipynb` faz (`CreateQuickInvoices.run`), reaproveitando
a **mesma classe** — query, bloqueio de usinas, `rename_maps`, escrita e log do KPI. O notebook
continua existindo e funcionando igual; a diferença é que aqui o `run()` vira dois passos:

1. **Buscar** (`Api.qi_buscar`) — só consulta. Dias de 1 a 365 (campo livre + atalhos 7/15/30/60/90) e
   data final (padrão: hoje). Não abre o Excel nem grava nada.
2. **Enviar** (`Api.qi_enviar`) — escreve **as linhas marcadas** na planilha, depois de um modal de
   confirmação. O envio usa os `_id` da última busca guardada em memória: o que a pessoa viu e marcou
   é exatamente o que vai, sem reconsultar.

O que a busca acrescenta sobre o notebook:

- **Cada NFF tem um de três status**: `Nova` / `Já no Oracle` / `Processada`. O Oracle é consultado por
  `sql/stg_quick_invoices_oracle.sql` (só as NFFs da busca, chave normalizada como no `_nf_key`);
  `Processada` vem dos logs do KPI — os do disco **e** os do SharePoint, ou seja, de qualquer usuário —
  e mostra a **data e hora do envio** na própria linha. A seleção padrão é só `Nova` sem alerta, então
  duas buscas sobrepostas não duplicam nota. Oracle manda sobre o log. Sem Oracle (falha), a tela avisa
  e classifica só pelos logs. NFF que no Oracle só tem versão **cancelada** continua `Nova`, mas não vem
  marcada e o detalhe avisa (relançar é decisão de quem conferiu).
- **`Processada` quer dizer "passou pela automação", não "está no Oracle".** O log prova que a NFF foi
  escrita na planilha; nada prova que o Upload foi feito. Quem sai do Excel sem salvar deixa a NFF
  `Processada` sem ela ter ido ao Oracle — ela continua selecionável (o envio substitui a planilha, então
  reenviar não duplica nada lá), mas não vem marcada. Para devolvê-la à fila como `Nova`, apague o log
  daquele envio (disco e SharePoint, `log_quickinvoices/`); o monitor só considera os logs que ainda
  estão listados no SharePoint, então não precisa reiniciar.
- **O que ficou de fora aparece**: usinas barradas por `nff_bloqueados` e linhas descartadas por dado
  incompleto (com o campo que falta). No notebook isso só saía no `print` do terminal. As duas listas
  usam a mesma janela de datas da busca — o bloqueio roda antes do filtro de data, então sem recortar
  contaria o histórico inteiro da fonte.
- **Alertas por linha**: campo obrigatório vazio (unidade de negócio, fornecedor, nº do fornecedor,
  CNPJ) ou valor zerado. Os `rename_maps` devolvem `None` para valor desconhecido (distribuidora nova),
  e a NFF iria com a célula vazia. Linha com alerta não vem marcada; o modal avisa se for enviada.
- **Falha de leitura não é silenciosa**: o suplemento (COELBA/CELPE/CEMIG) indisponível agora vira
  aviso na tela — no notebook a falha era engolida e a lista saía sem essas notas.

Decisões que não são óbvias:

- **Limite de 100 NFFs por envio.** A aba `NFFs` do template só desbloqueia as linhas 9–108; escrever
  além dá `com_error 0x800A03EC` no meio da gravação — e o fluxo **limpa as colunas antes de escrever**,
  então a planilha ficaria pela metade. A tela barra acima de 100 (o backend também) e orienta o lote:
  enviar, fazer o Upload no Oracle e buscar de novo (o que foi enviado sai da seleção).
- **O envio substitui o conteúdo da planilha**, como o `run()` sempre fez. O modal diz isso.
- **`xlwings` precisa de `CoInitialize` por thread.** Os métodos do pywebview rodam em threads do pool,
  não na principal; sem isso a gravação falha com "CoInitialize não foi chamado". Por isso o envio abre
  a planilha dentro de `_com()` e não guarda objetos COM entre chamadas.
- **A janela de dias é por data de emissão e inclusiva** (`até − dias` a `até`, ambos os dias). O
  notebook passa `datetime.now()`, que tem hora, e por isso perdia o primeiro dia da janela; aqui
  passa-se a data.
- **Auto-atualizar (15 min) não refaz a busca** desta tela: apagaria a seleção sem aviso.
- **`xlwings` só é exigido para enviar**; buscar funciona sem o Excel. `api.py` importa o serviço sob
  demanda, então dependência faltando aqui não impede o monitor de abrir.
- O envio grava o log do KPI (`registrar_run`) com `origem: monitor_nff` nos parâmetros, e a tela
  mostra se o log ficou `ok`, `pendente` (sobe no próximo envio) ou `falhou` (a NFF contaria como manual).

Teste manual (Snowflake, SharePoint e Excel): buscar 30 dias e conferir
que as contagens fecham com o Oracle; enviar **3 linhas para uma cópia** da planilha (apontar
`MONITOR_NFF_ARQUIVO_EXCEL`) e checar a aba `NFFs`. Não teste o envio na planilha em uso: ele grava
log de verdade e suja o KPI 1.

### Contratos: o aluguel pago bate com a fórmula do contrato?

Aba nova (10/12/2026), hoje com um contrato: **SUNO / UFV Itabira (CON-2025-59-GD)**. O botão
**Validar** lê a `RETAIL_PROD.BACKOFFICE.V_VALIDACAO_CONTRATO` (dbt, `retail-backoffice`) e mostra, por
mês, o aluguel devido (como na planilha de conferência do backoffice) contra o que foi lançado no contas a pagar
do Oracle. Clicar numa linha abre a conta do mês passo a passo (reajuste → aluguel fixo → parcela de
performance → CUSD → O&M → fórmula → piso → devido → pago → diferença).

- **O app não calcula nada.** A conta vive no dbt; `contratos.py` só lê, resume por status e devolve.
  Mudou a regra? Muda no dbt.
- **Parâmetros do contrato: entrada manual, não existe cadastro no Snowflake** (busca de 10/12/2026:
  só há contratos de venda de energia). Os números (aluguel fixo base, piso, meta,
  tolerâncias) estão digitados no dbt, em `stg_02_contrato_parametros`, e a aba os mostra num painel
  ("Parâmetros do contrato usados na conta"), marcando o que é do contrato e o que é premissa da
  validação (O&M zero, tolerâncias, janela do rateio). O painel vem de `PARAMETROS` no `contratos.py`,
  um **espelho** do dbt: contrato que muda exige atualizar os dois. Para não passar despercebido, o app
  recupera da própria view o aluguel base (`ALUGUEL_FIXO ÷ FATOR_REAJUSTE`) e mostra um aviso se divergir do painel.
- **Nome amigável:** o número do contrato (CON-2025-59-GD) não diz nada para quem abre a aba, então cada
  contrato tem um `nome` em `PARAMETROS` ("SUNO · UFV Itabira") que aparece no seletor, na linha de info,
  no título do painel e no export, sempre junto do número. O `locador` rotula a coluna do valor pago
  ("Pago ao SUNO"). Sem cadastro, cai no acrônimo da usina.
- **Mais de um contrato:** a view já suporta (cada passo liga pelo `CONTRATO_ID` e pelos parâmetros; basta
  uma linha nova no `stg_02`). O seletor "Contrato" fica preenchido ao abrir a aba, com os contratos de
  `PARAMETROS` (não há cadastro no Snowflake, então a lista vem do app; `api.contratos_listar` não toca
  no banco). Você escolhe o contrato e o **Validar lê só aquele** (`WHERE CONTRATO_ID = %s`); trocar o
  contrato limpa o resultado anterior. Contrato novo precisa de uma entrada em `PARAMETROS`, senão a
  aba avisa que não há parâmetros cadastrados. Limites: a fórmula do Anexo II é a mesma para todos, e o
  contas a pagar é somado por fornecedor (dois contratos do mesmo locador somariam as mesmas faturas).
- **Só lê quando clica em Validar** — abrir a aba não consulta o banco.
- **Status:** `OK` (até 5% de diferença), `Atenção` (5–15%), `Divergente` (> 15%), `Aguardando compensação` / `Aguardando pagamento` / `Sem fatura
  no AP` / `Sem dado` (ainda não dá para comparar). Totais e % do card "Avaliados" somam só os meses
  OK/Atenção/Divergente.
- **Conferido contra o PDF assinado do contrato (10/12/2026):** aluguel fixo, meta, fórmula,
  início, defasagem e prazo de pagamento batem. A conta segue a planilha de conferência do backoffice e não
  a tarifa do Anexo II (ver "Alinhado à planilha", abaixo). Os textos do painel citam as cláusulas e listam o que o
  contrato prevê e a validação não cobre: O&M (cl. 3.1 ix, valor fora do contrato), saldo da antecipação
  (cl. 2.13), ajuste da meta após 12 meses (Anexo I), compensação de performance entre meses (cl. 2.4.1) e
  o relatório mensal de pagamentos dos consorciados (Anexo II, 2.5), que seria a fonte da energia paga.
- **Role necessária:** `RETAIL_PROD_BACKOFFICE_V_VALIDACAO_CONTRATO_RO`. Sem ela o erro diz qual pedir.
- **O que entra e o que não entra na conta é do contrato, não da tela:** fica em `PARAMETROS` (chaves
  `entra`, `nao_entra`, `nota`) e aparece dentro do painel recolhido "Parâmetros e limites do contrato
  <nome>", ao lado dos parâmetros, para o status não ser lido como mais do que é. No SUNO/Itabira: a base é
  a energia *compensada*, não a *compensada e paga* (não há fonte do pago por UC, então a inadimplência
  não é descontada); o O&M entra como R$ 0; o contas a pagar não traz a data do pagamento, então só o
  valor é validado, não o prazo. O painel abre sozinho se houver aviso de
  parâmetros desatualizados. Se a view passar a ter alguma dessas fontes, atualize `PARAMETROS` e esta lista.
- **Leitura sem margem para engano (10/12/2026):** a legenda "Como ler" fica acima da tabela (devido = o maior entre a fórmula e o piso, pago = contas
  a pagar, diferença = pago − devido, positivo = pagou a mais; só a compensada entra na conta, a injetada é referência).
  Mês que não entra na comparação (aguardando compensação, sem fatura) mostra traço (—) com o motivo no
  tooltip, em vez de um devido ou uma diferença que induziria a erro; o devido some só quando a compensada está incompleta.
  A conta do mês tem a coluna "De onde vem" (o CUSD aponta para o Total Fatura da aba Faturas - Usinas) e uma "prova real"
  só com soma e subtração, em cima dos números da própria view. A linha do pago lista cada fatura do contas a pagar
  (número, data de criação e valor) para buscar no Oracle; vem das colunas `FATURAS_AP_NUMEROS/_CRIACAO/_VALORES` da view
  (listas alinhadas, separadas por "; "). São opcionais no app: as colunas são lidas pelo nome, e com a view do PROD ainda
  sem elas a tela funciona e só não lista as faturas. O export ganha a coluna "Nº das faturas no AP".
- **Alinhado à planilha de conferência do backoffice (10/12/2026, aba Faturas.Prov, "fonte da verdade"):** a view foi
  refeita para reproduzir a planilha, que bate com o AP ao centavo (exceto jul/26, R$ 492, e set/26, R$ 0,70).
  - **Mês:** o mês mostrado é o "mês referência" da planilha (`MES_CONTRATO` = `MES_GERACAO` + 1), um mês depois da
    fatura da distribuidora ("mês fatura" = `MES_GERACAO`). `linha_de` troca o mês mostrado quando a coluna existe; sem
    ela a leitura segue como antes. O CUSD é o "Total Fatura" da aba Faturas - Usinas na linha do `MES_GERACAO` (a do
    mês anterior ao mostrado: ago/26 usa o CUSD de jul/26). A correção anterior do dia, que deslocava o mês para o lado
    errado, foi desfeita.
  - **Conta:** fixo = base × reajuste digitado (1,0522 a partir de ago/2026); fórmula = fixo + parcela − CUSD − O&M; piso =
    fixo × 30% − CUSD − O&M; **devido = o maior dos dois**. A tarifa compensável deixou de entrar (a planilha não a usa)
    e a antecipação deixou de ser janela própria: o piso vale em todos os meses (nos 3 primeiros a fórmula dava negativo
    e o pago foi o piso). A conta do mês mostra fórmula, piso e devido (`ALUGUEL_FORMULA` e `PAGAMENTO_MINIMO`, colunas
    opcionais) e o export traz as duas colunas novas.
  - **AP:** a competência de cada fatura é o mês anterior ao da criação (a descrição trocou de convenção em jun/26); uma
    fatura lançada fora do mês fica fixada à mão no `stg_03` (observação "mês fixado à mão").
  - **Em aberto: a energia compensada (análise de 11/12/2026).** A coluna que a Neiva digita vem do relatório de
    geração compartilhada da CEMIG (consumo das UCs recebedoras menos a disponibilidade por classe, somado pelo mês
    de uso, que é o mês referência). Esse relatório chega por arquivo e **não está no Snowflake**: a
    `BACKOFFICE.DEMONSTRATIVO_CEMIG` só existe no RETAIL_DEV, com uma carga de 12/01/2026, e a ingestão (lambda no
    repo `retail-backoffice`, pasta de inputs manuais do SharePoint) nunca virou rotina. De jul a set/26 o PNL fecha
    com o relatório UC a UC (diferença líquida de ~0,3 MWh), então conceito e mês estão certos. Divergem dez/25 a
    jun/26 (PNL 10 a 15% abaixo; causa não achada) e out/26 (14 das 15 UCs que a CEMIG ainda compensa tiveram churn
    em set/26 e o PNL as zera: ~21 MWh). A Neiva respondeu em 11/12/2026: a CLASSE vem vazia no relatório de dez/25 a
    jun/26 (a disponibilidade vira zero e vale o consumo bruto) e a energia das UCs que saíram entra no pago. Ela
    confirmou a nota complementar de out/26 e disse que os relatórios são gerados mês a mês (a compensação muda com
    entradas e saídas de UC; dez/25 a jun/26 eram de outra pessoa do backoffice), então o valor da planilha é a foto
    do relatório de cada mês (explicação dela, não verificada). A chefia (Rafael) decidiu pela opção A: hoje o pago conta as UCs que saíram
    (~R$ 14 mil em out/26), mas o contrato prevê a energia compensada e paga e eles vão migrar para esse formato, sem
    data; o PNL não tem a energia dessas UCs depois do churn, então a divergência de out/26 fica explicada, não
    corrigida. Fica aberto R$ 492 em jul/26 (a Neiva vai procurar a memória de cálculo). É a principal origem das divergências que sobram.
  Exige promover antes a view do dbt.
- **Manutenção (reajuste e virada de ano).** Os meses novos entram sozinhos: a view limita por `CURRENT_DATE()` e o
  app lê tudo, sem filtro de ano. O que **não** é automático: (1) o reajuste do aluguel fixo (cláusula 2.6: segue o
  reajuste tarifário B1/B3 da ANEEL) é digitado por vigência ("fator X a partir do mês Y") em
  `stg_02b_contrato_reajuste_fixo`, no dbt, e espelhado em texto em `PARAMETROS` e num tooltip do `app.js`; o último
  fator segue valendo até entrar uma linha nova (hoje 1,0522 a partir de ago/26); sem linha para um reajuste novo, o
  devido fica menor que o real; (2) a meta de 368 MWh (`stg_02`) pode mudar por aditivo depois de 12 meses; (3) a
  fatura de jun/26 e a nota complementar de out/26 (R$ 6.507,45, reajuste retroativo) estão com o mês fixado à mão
  no `stg_03`.
- **Andamento do Validar (10/12/2026):** a leitura não bloqueia mais a tela numa bolinha. `contratos_validar_iniciar`
  dispara a consulta em segundo plano (`execute_async` do conector, numa thread), `contratos_validar_status` devolve o
  andamento (a tela pergunta a cada 1 s, sem consultar o banco) e `contratos_validar_cancelar` cancela a consulta no
  Snowflake. O painel mostra 4 etapas (Conexão, Fila do warehouse, Cálculo no Snowflake, Resultado), os segundos de
  fila e de execução separados, uma frase dizendo o que está acontecendo e o tempo total contra o limite de 300 s.
  Fila (`QUEUED`, `RESUMING_WAREHOUSE`, `BLOCKED`) e execução (`RUNNING`) vêm do `QueryStatus` real do Snowflake, então a
  tela distingue "warehouse sem vaga" de "view demorando". Terminada a leitura, a linha de informação traz o tempo
  gasto (e quanto foi fila). Uma leitura por vez; o seletor e o Validar ficam travados enquanto roda. O `validar()`
  síncrono continua existindo para scripts.
- **"Atualizar" do topo e o auto-atualizar não fazem nada nesta aba** (só avisam): a leitura é sempre
  pelo botão Validar.

Teste manual: clicar em Validar e conferir um mês na conta passo a passo contra a view no Snowflake;
conferir que os meses `Aguardando compensação` mudam de status quando as faturas chegam.

### Documentações: como cada contrato funciona e a conta, por filtro

Aba pedida pela chefia: escolhe o contrato no seletor e lê, em seções recolhíveis, o resumo, como o contrato
funciona, a fórmula do aluguel com um exemplo numérico, os parâmetros, os prazos, as fontes de dados, o
que a validação cobre, os limites e um glossário. Tem busca por texto (ignora acento e abre as seções que
casam) e o botão **Copiar texto**, para colar em e-mail ou chat.

- **Conteúdo fixo, sem Snowflake.** Abre na hora; o "Atualizar" do topo só avisa que não há o que atualizar.
- **Onde mora o texto:** `documentacao.py`. `DOCS` mapeia o número do contrato para a função que monta as
  seções (`_secoes_con_2025_59_gd`). Os números (aluguel base, tarifa base, meta) e as listas de "o que entra /
  o que não entra" vêm de `contratos.PARAMETROS`, então mudar lá muda a documentação junto. O exemplo da
  conta é calculado com esses parâmetros, não digitado.
- **Contrato novo:** cadastrar em `PARAMETROS` (ver `AGENTS.md` do staging no dbt) e acrescentar uma
  `_secoes_<contrato>` em `DOCS`. Sem entrada em `DOCS` o contrato não aparece no seletor.
- **Sem dado pessoal:** o módulo não pode ter nome de signatário, CPF, e-mail nem dado bancário do contrato.
  O texto foi conferido contra o PDF assinado em 10/12/2026; se o contrato ganhar aditivo, revisar.


### Leitura: a view inteira ou um erro claro

Até 06/12/2026 a leitura tinha degraus opcionais (o fallback de pagamento, a parcela dentro de um
`try/except` largo): fonte nova faltando desligava o degrau e o app seguia. Com a `V_MONITOR_NFF`
não há mais leitura parcial — ou a view responde inteira, ou o `carregar_base()` levanta erro dizendo
qual role pedir (ver *Fontes de dados*). Fonte que some lá dentro é problema do build do dbt, e a
suíte da view é quem avisa.

No `montar_mes()` a ideia antiga continua: colunas que podem faltar são criadas vazias antes do uso.
Isso também é o que permite alimentar o `montar_mes()` com fixture de teste mínima.

### Na dúvida, a usina fica sem fatura

Todo cruzamento heurístico da base (de/para por endereço, 2º passe de chave por nota normalizada —
hoje nas etapas `stg_09` e `stg_12` do dbt) descarta chave ambígua em vez de escolher uma. **Exibir o pagamento de outra fatura é muito pior
que exibir "sem pagamento"** — o segundo caso alguém investiga, o primeiro passa como verdade. Duas
usinas em Morro Agudo (SP-ATN-01 e SP-ATN-02) dividem literalmente o mesmo endereço e por isso
seguem fora do resgate por endereço; está correto que sigam.

### Visual: o mesmo do monitor de faturas

Desde 07/12/2026 a UI segue o desenho do `monitor_faturas_app`: mesmos tokens de cor, ícones de traço
em SVG no lugar dos emojis e cards no formato "stat tile". Para quem for mexer:

- **Ícone** = `ICONES` no `app.js`. No HTML, `<span class="ico" data-icone="nome">` (preenchido no
  `init`); no JS, `ico('nome')`. Emoji colorido não volta: muda de desenho entre máquinas e briga com a
  paleta. O texto do *Resumo do dia* continua com emoji de propósito, porque é para colar no Teams.
- **Card** = `tileHTML()`. O número fica na cor do texto, e o status vai no **ícone tingido + rótulo**,
  nunca só na cor. O tom (`bom`/`aviso`/`ruim`) só acende com valor > 0: card zerado não chama
  atenção. O ⓘ (`ajuda`) diz a regra do número; regra mudou, o texto muda junto. Os cards e os cliques
  são os de antes, só agrupados no Dashboard em **Chegada das faturas** e **Pagamento**. Os medidores
  são frações dos mesmos números: chegaram ÷ projetos, e pagas ÷ (pagas + a pagar). Os cards do
  *Em aberto* passaram a filtrar a lista, como os chips homônimos.
- **Cor como texto passa por contraste.** O Coral Escuro oficial (`#D23532`) dava 2,9 no card e 2,6 no
  selo, e reprovava. O coral de texto é `--danger-texto`, e os selos usam 10% de cor no fundo; as contas
  estão no topo do `styles.css`. Cor nova de texto: calcule o contraste antes, inclusive sobre a linha
  tingida (`row-danger`/`row-warn`) com o hover.
- **Rodapé do card** = variação contra o mês anterior + minilinha dos últimos 12 meses. Vem de
  `api.serie_dashboard` → `resumo.serie_dashboard`, que roda mês a mês o mesmo
  `contar_mes(montar_mes(...))` do card; o último ponto é o próprio número do card.
  - **Variação neutra, sem verde/vermelho, de propósito.** O status é medido contra hoje, então o mês
    mais velho sempre teve mais tempo para a fatura chegar e ser paga. Dezembro contra novembro mede
    o tempo, não a operação. A diferença é absoluta (contagem pequena em %, 3 → 6, é ruído). O hover
    mostra os dois números e avisa quando o mês ainda não fechou.
  - **Só nos 7 cards de contagem do mês.** "Chega em até 3 dias" é relativo a hoje (num mês passado
    daria sempre 0). "Vencidas" e "Vence em até 2 dias" contam todos os meses da janela do *Em
    aberto*, não só o mês, e a série não bateria com o número do card.
  - **Mês fora da base é buraco, não zero.** Antes da primeira fatura, o `montar_mes` poria toda usina
    como "Atrasada". Sem o mês anterior, o rodapé diz "sem comparação". Se a chamada falhar, os cards
    aparecem sem rodapé (só um aviso no console).

### Datas: nenhuma fonte concorda com a outra

Três armadilhas que já custaram meses de número errado, todas resolvidas no caminho dos dados (hoje
a maior parte no dbt) e todas com chance de voltar:

1. **A `AP_ORACLE_VIEW` (legado) misturava dois formatos** na mesma coluna (`2026-05-04 11:31:08` e
   `2026-07-21T00:00:00Z`). `pd.to_datetime` sem `format` infere pela primeira linha não-nula e
   silenciosamente vira `NaT` no resto — todo pagamento recente aparecia como não pago. É o que
   `_to_naive()` resolve, com duas passadas. A `V_MONITOR_NFF` entrega todas as datas como `DATE`
   (o conector devolve `datetime.date`); o `_to_naive()` segue no `_preparar_view` para virar
   datetime sem fuso, o tipo que o resto do `monitor.py` espera.
2. **Competência ≠ emissão ≠ lançamento contábil ≠ chegada.** São quatro datas diferentes, e qual
   usar depende da pergunta. O painel recorta o mês pela **chegada**; as cascatas que a definem
   estão na `stg_07_faturas_cruzadas` (âncora) e na `stg_10_suplemento_fw` (suplemento), e o porquê
   na seção correspondente do `tests/README.md` (no histórico do git).
3. **A NFF passa por float em algum ponto** do caminho, então a mesma nota aparece como
   `42937901`, `42937901.0` e `042937901`. Chave de merge normalizada resolve: no dbt é a macro
   `nf_key`; aqui o `_nf_key` (mesma regra) segue servindo a tela do Quick Invoices e os KPIs. A NFF
   **exibida** continua a original.

## Como rodar

Pré-requisitos: Windows com VPN, `scripts/jobs_backoffice/.env` preenchido (Snowflake + Microsoft
Graph), Python 3.11+. Setup completo no [README raiz](../../../README.md#primeiro-setup).

**Para quem não mexe no VS Code:** duplo clique em [`abrir_monitor_nff.bat`](abrir_monitor_nff.bat) (dá
para criar um atalho dele na área de trabalho). Ele faz `git pull --ff-only`, cria o `.venv` e instala as
dependências na primeira vez (e quando o `requirements.txt` desta pasta mudar) e abre o app. Se a
atualização falhar (sem rede/VPN, ou arquivo alterado à mão), avisa e abre a versão que já está na pasta.
Precisa de Git e Python 3, do repositório clonado e do `scripts/jobs_backoffice/.env`, que não vai no git.
O `git pull` atualiza o branch em que o clone está, então quem só usa o app deve deixar o clone no `main`.
O envio do Quick Invoices continua pedindo o Excel instalado. O mesmo `.bat` existe no
[Monitor de Faturas](../monitor_faturas_app/README.md) e os dois dividem o `.venv` da raiz.

Pelo terminal, a partir da raiz do repo:

```powershell
pip install -r requirements.txt      # deps do repo todo, inclui pywebview
python scripts\jobs_backoffice\monitor_nff_app\main.py
```

Na primeira carga o app **abre o navegador** para o SSO do Snowflake — é esperado. O terminal
imprime o diagnóstico da carga (`[monitor] …`): linhas por fonte (`MONITORAMENTO` / `FW_SUPLEMENTO`),
quantas têm `DATA_REFERENCIA` e `DATA_CHEGADA`, quantas notas têm 2ª via no FattureWeb e quantas
faturas estão pagas pela parcela. **Quando uma usina aparecer errada no painel**, o degrau em que
ela se perdeu se descobre na view: as colunas brutas de cada fonte (`DATA_APRES_FW`,
`DATA_EMISSAO_FW`, `DATA_INVOICE`, `FONTE`, `UC`…) estão lá. As etapas `stg_xx` são `ephemeral`
(viram CTEs dentro da view, não existem como objeto no Snowflake): para isolar uma, rode o SQL
compilado do modelo (`dbt compile -s v_monitor_nff`) até o CTE da etapa.

### Configuração de caminhos

`config.py` resolve cada valor por **env var > `settings.json` > default**:

| Chave | Env var | Default |
|---|---|---|
| `arquivo_excel` | `MONITOR_NFF_ARQUIVO_EXCEL` | `~/Faturas Oracle/CreateQuickInvoices.xlsm` |
| `db_path` | `MONITOR_NFF_DB_PATH` | `~/Faturas Oracle/controle_nff.db` |
| `pasta_anotacoes` | `MONITOR_NFF_PASTA_ANOTACOES` | `~/Faturas Oracle/anotacoes_monitor_nff/` |
| `arquivo_contratos` | `MONITOR_NFF_ARQUIVO_CONTRATOS` | `faturamento_parceiros/contratos completos.xlsx` (só a aba Faturas Parceiro, desligada) |
| `aba` | `MONITOR_NFF_ABA` | `NFFs` |
| `header_linha` | `MONITOR_NFF_HEADER_LINHA` | `7` |

O `settings.json` fica em `%APPDATA%\MonitorNFF\` — pasta gravável, para sobreviver ao
empacotamento como `.exe`. A UI tem seletor de arquivo que persiste a escolha ali. **Nada disso
precisa ser editado no código** para rodar em outra máquina.

O `controle_nff.db` (SQLite, tabela `controle_nff`) registra quais NFFs já foram enviadas ao
Oracle, a partir da planilha ADFDI — é a função "Processar Excel" da UI. `INSERT OR IGNORE`: nota
já registrada não muda de data.

### Empacotar como .exe

O `requirements.txt` **desta pasta** (só as deps do app, mais enxuto que o da raiz) foi mantido
porque o build referencia ele: `pip install -r requirements.txt pyinstaller`, rodado de dentro de
`monitor_nff_app/`. **Não há `.spec` versionado no repo** — o
build era feito na mão. Se você precisar refazer, lembre que `ui/` precisa ir como dado
(`--add-data`) e que `config.py` já grava fora do bundle de propósito. Ao acertar o comando,
commite o `.spec`.

## Limitações conhecidas

- **CELPE, COELBA e CEMIG não preenchem a data de apresentação.** Desde que a âncora virou a
  `USINAS_GERACAO`, as notas delas chegam pela âncora (conferido em 07/12/2026: as 12 usinas dessas
  três distribuidoras em `PROJETOS` têm nota lá), mas sem apresentação — o mês e a chegada saem da
  competência e da emissão do FattureWeb (ver *Datas*). O suplemento FW+Oracle continua como rede
  para nota que não estiver na âncora; ele depende de haver de/para de UC, e sem de/para a usina
  aparece sem fatura. Na `MONITORAMENTO_CUSD_AWS` (a antiga âncora) essas três não subiam, e por isso
  o Quick Invoices, que lê a réplica dela, ainda as busca pelo suplemento próprio
  (`stg_cusd_invoices_suplemento.sql`).
- **O de/para por endereço cobre a virada de UC da CPFL** (padrão ANEEL, competência 06/2026;
  etapa `stg_09` do dbt) porque nenhuma tabela de de-para serve; todas foram verificadas e estão vazias (a tabela com o
  levantamento estava no `tests/README.md`, no histórico do git). Se a CPFL mudar o endereço cadastrado, esse resgate cai.
- **Pagamento do degrau 3 (parcela) tem data aproximada** (`UPDATED_AT_PAYMENTS` da
  `V_AP_ORACLE_NOVO_PIPE`, não a data real do pagamento; a view nova não tem o `UPDATED_AT` da
  parcela que o legado usava, ~5% de divergência medida em 09/09/2026). A coluna `Fonte Pagamento` = `ORACLE_INSTALLMENT` é o que sinaliza isso — não trate
  essa data como data de caixa.
- **`Valor Oracle` é o valor da fatura no Oracle, não o valor pago.** É o `INVOICEAMOUNT` do
  lançamento, e o painel não tem o montante efetivamente liquidado. Uma divergência sinalizada
  merece investigação no Oracle — ela diz que as duas fontes discordam, não qual delas está certa.
- **Sem a `V_MONITOR_NFF`, sem painel.** Não há fallback (ver *Fontes de dados*): permissão
  faltando ou build do dbt quebrado deixa o app sem base, com o erro na tela. Quem opera precisa da
  role `RETAIL_PROD_BACKOFFICE_V_MONITOR_NFF_RO`.
- **A geração (kWh) é da usina no mês, não da nota.** Nota do suplemento e a 2ª nota de um par
  usina/mês sem escolha da `usinas_geracao` saem sem valor, e o mês manual sem nota não aparece na
  aba (ver *Geração da usina no mês*).
- **A 2ª via do FattureWeb ainda não aparece no painel.** A view já traz `OUTRAS_VIAS_FW` (as
  outras faturas da mesma nota), mas o `montar_mes` não a exibe.
- **O app não tem testes automatizados.** A pasta `tests/` (README + 7 arquivos de teste) saiu do repo em
  09/12/2026, na commit `e8be45d`, junto com a do monitor de faturas; sobram só os testes dos KPIs, em
  `scripts/jobs_backoffice/tests/`. A regra da base é testada no dbt, pela suíte da view. A regra do painel
  (`montar_mes` e afins) segue escrita como funções puras, que não precisam de rede: se a suíte voltar, é por aí.
  Para recuperar o que existia: `git show e8be45d^:scripts/jobs_backoffice/monitor_nff_app/tests/README.md`
  (o racional de cada regra, com números de casos reais) e os `test_*.py` no mesmo caminho.
