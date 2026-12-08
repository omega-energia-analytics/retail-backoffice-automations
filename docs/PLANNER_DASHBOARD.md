# Planner — dashboards neste repo (padrão `dashboard-resources`)

Objetivo: este repo passa a ser a casa das automações do backoffice de Retail em **dois formatos**:
apps desktop (o que já existe em `scripts/jobs_backoffice/`) e **dashboards web** no padrão
`dashboard-resources` da Serena. O primeiro dashboard a portar é o **Monitor de Faturas**.

Criado em 08/12/2026. Referência estudada: `omega-energia/cust-billing-backoffice-validation-analytics`
(branch `develop`, o repo da Dah), que é uma instância do template `serena-analytics/data-stack`.

---

## 1. O que o padrão exige (resumo do `AGENTS.md` do dashboard-resources)

| Camada | Como é no padrão |
|---|---|
| Frontend | React 18 + Vite + TypeScript estrito + Tailwind + MSAL (login Entra). Node 22 (`.nvmrc`). |
| UI | **Só** `@omega-energia/ds-mega-watt` (DS Mega Watt), cores por token (`brand-*`, `feedback-*`), nunca hex. Poppins no funcional, fonte Serena só em h1/h2. |
| Gráficos | Só os builders de `src/lib/charts/` (`buildLineChart`, `buildBarChart`...) sobre ECharts + `serenaChartTheme`. |
| Dados | O front não fala com Snowflake. Chama `GET /query` (catálogo filtrado pelos grupos Entra do JWT) e `GET /cache?id=<QUERY_ID>`; o hook `useDashboardQueries` entrega um `store` por query. Resposta validada com Zod. |
| Backend | Lambda + API Gateway + CloudFront via CDK. **Congelado**, exceto `backend/queries/queries.json`. O resultado de cada query é cacheado (refresh a cada 6 h no repo da Dah). |
| Deploy | `develop` → PR em `release/v*` = **staging**; PR em `main` = **produção**. Workflows `dashboard-stg.yml` / `dashboard-prod.yml` com caminho rápido (só queries, só frontend, ou CDK completo). Nada manual em stg/prod. |
| Acesso | Por query: `allowed_groups` aponta para um GUID de grupo Entra em `_groups`. O usuário de serviço Snowflake (`snowflake_service_user` do `cdk.json`) precisa de `GRANT SELECT` no objeto. |
| Qualidade | Estados loading (Skeleton + `aria-busy`), erro (com retry) e vazio; teclado e ARIA; contraste AA; `Intl.NumberFormat` + `date-fns` pt-BR; sem `any`. |

**Guardrails que não se quebram:** nada de commit/teste direto em `main` ou `release/*`; backend fora de
`queries.json` é com o Ivan; query nova só com grant confirmado + `_groups` válido; UI sempre via DS,
tokens e chart builders.

---

## 2. Onde este repo está hoje × o padrão (o que precisa equalizar)

| # | Item | Hoje | Padrão | Ação |
|---|---|---|---|---|
| 1 | Pasta do dashboard | não existe | `dashboard-resources/{frontend,backend}` na raiz | criar a partir do template (Fase 1) |
| 2 | CI/CD | **sem `.github/`** | `dashboard-stg.yml` e `dashboard-prod.yml` com filtro de path `dashboard-resources/**` | criar, com aprovação do Ivan (workflow é congelado) |
| 3 | Branches | `main`, `develop` | `develop` → `release/v*` → `main` | criar `release/v1.0.0` |
| 4 | Infra AWS/Entra | nada provisionado | `domain`, `service`, `repository`, `snowflake_service_user` no `cdk.json`, role OIDC, ambientes `stg`/`prod` no GitHub, app registration MSAL, certificado/zona DNS | **pedir à Plataforma** (Fase 0) |
| 5 | Usuário de serviço Snowflake | não existe | um `_SVC` por projeto, criado pela Plataforma | pedir (Fase 0) |
| 6 | Grupo Entra do backoffice | não existe | GUID em `_groups` do `queries.json` | pedir (Fase 0) |
| 7 | Grant da view | grant atual é para pessoas/roles de leitura | `GRANT SELECT` da `V_MONITOR_FATURAS` ao `_SVC` | declarar no repo dbt (`serena-analytics/retail-backoffice`, var `DBT_V_MONITOR_FATURAS`) por PR lá |
| 8 | Pacote npm do DS | n/a | `@omega-energia/ds-mega-watt` via GitHub Packages, `NPM_TOKEN` (`read:packages`, SSO) | token local de cada dev + liberar este repo para ler o pacote no CI |
| 9 | `.gitignore` | já ignora `.env`, `dist/` e tem as exceções de `dashboard-resources/frontend/src/lib/` | também `node_modules/`, `coverage/`, `.vite/` | conferir/adicionar |
| 10 | Docs do repo | README geral e README por automação | `AGENTS.md` raiz e do `dashboard-resources` | levar o `AGENTS.md` do template e acrescentar a seção do repo (Fase 1) |
| 11 | Estrutura de testes | pytest offline por app | vitest no frontend | manter os dois; ver Fase 3 |
| 12 | dbt | mora em outro repo | repo da Dah tem `dbt-resources/` junto | **não copiar `dbt-resources/`**: a view continua no `retail-backoffice` |

**Pontos para confirmar com o Ivan, que podem mudar o plano:**
- Este repo está na org `omega-energia-analytics`; o repo da Dah, o pacote do DS e o `NPM_TOKEN`
  citam `omega-energia`. A relação de confiança do OIDC e o acesso ao pacote dependem da org/nome do repo.
  É preciso saber se este repo serve como está ou se o dashboard precisa de repo próprio.
- Valores propostos para o `cdk.json` (a Plataforma decide): `domain` = `retail`, `service` =
  `backoffice-dashboards`, `repository` = `retail-backoffice-automations`. O padrão de nome do `_SVC` é
  `<domain>_<service>_svc`.

---

## 3. Fases

### Fase 0 — Pedido à Plataforma (bloqueia o resto do deploy)
- [ ] Apresentar o projeto no Teams (Ivan Bassi, Beatriz Soares) e pedir:
  - [ ] confirmação de que este repo pode hospedar `dashboard-resources/` (ou repo novo);
  - [ ] valores de `domain`/`service`, criação do `_SVC` e da role OIDC;
  - [ ] ambientes `stg` e `prod` com variáveis e secrets de AWS;
  - [ ] app registration MSAL (redirect URIs do domínio do dashboard) e **grupo Entra do backoffice**
        (quem entra: Eli e o time; definir dono do grupo);
  - [ ] leitura do pacote `@omega-energia/ds-mega-watt` pelo CI deste repo;
  - [ ] aprovação para adicionar os dois workflows de dashboard.
- [ ] Obter o `NPM_TOKEN` pessoal (PAT `read:packages` com SSO autorizado) e Node 22 na máquina.

### Fase 1 — Esqueleto no repo (pode andar em paralelo com a Fase 0)
- [ ] Branch `feat/dashboard-resources` a partir de `develop`.
- [ ] Copiar `dashboard-resources/` do template **sem** o que é da Dah: páginas `Laura` e `Overview` de
      exemplo, `.env copy.example`, e qualquer arquivo de dado.
- [ ] `backend/cdk.json` com os valores que a Plataforma devolver (**não editar `infra/` nem `lambda/`**).
- [ ] `backend/queries/queries.json` começa só com `_groups` (GUID real, sem placeholder).
- [ ] `frontend/.env` a partir do `.env.example`; `VITE_API_BASE_URL` vem do output `ApiURL` do
      `dashboard-stg.yml`. Fica fora do git.
- [ ] `.gitignore` com `node_modules/`, `coverage/`, `.vite/`.
- [ ] `AGENTS.md` na raiz: regras do repo (dois formatos de automação, onde cada um mora, o que é
      congelado) apontando para o `AGENTS.md` do dashboard.
- [ ] Atualizar o README do repo: nova linha na tabela de automações, estrutura de pastas e como rodar
      o front local.
- [ ] Criar `release/v1.0.0`.
- [ ] **Não copiar da Dah:** `.tmp_dbt_profiles/`, `dbt-resources/src/target` e `logs` (versionados
      lá). Vale conferir o que há neles antes de qualquer cópia.

### Fase 2 — Dados (Fluxo B do template, em PR próprio)
- [ ] PR no repo dbt: `GRANT SELECT` da `V_MONITOR_FATURAS` ao `_SVC` (var `DBT_V_MONITOR_FATURAS`).
- [ ] `queries.json`: entrada `MONITOR_FATURAS`, `sql` com **colunas explícitas** e objeto qualificado
      (as 25 colunas de `scripts/sql/stg_monitor_faturas.sql`, de `RETAIL_PROD.BACKOFFICE.V_MONITOR_FATURAS`),
      `allowed_groups: ["DASHBOARD_BACKOFFICE"]`, descrição legível.
- [ ] PR-A só com a query → `release/v*` → conferir `/cache?id=MONITOR_FATURAS` com `status: "ready"`.
- [ ] Zod schema das 25 colunas com `.nullish()` (nulo = "fonte sem linha", não zero).
- [ ] Teste equivalente ao `test_catalogo_cobre_a_sql`: toda coluna da query tem rótulo e card, e o
      contrário.

### Fase 3 — Portar o Monitor de Faturas (PR-B, frontend)
A regra de negócio mora hoje em `indicadores.py` (catálogo + junção) e `resumo.py`. No dashboard ela vira
**funções puras em `src/lib/`**, nunca dentro de componente, com vitest espelhando os testes do Python.

| Desktop hoje | No dashboard |
|---|---|
| `indicadores.py` (catálogo: rótulo, grupo, unidade, `sentido`, texto do ⓘ) | `src/lib/faturas/catalogo.ts` |
| `indicadores.agregar` (QTD/VALOR/KWH somam, `PCT_` recalculado, nulo ≠ zero, `min_count=1`) | `src/lib/faturas/agregar.ts` + testes de paridade com os números conferidos em 04/12 (420 linhas) |
| Arredondamento half-up igual ao Snowflake (78,125 → 78,13) | helper próprio; `Math.round` e `toFixed` falham nesse caso, então teste explícito |
| `indicadores.mes_a_mes` (janela de 12/24/tudo, mês sem linha vem nulo) | `src/lib/faturas/mesAMes.ts` |
| `resumo.py` ("Copiar resumo" para o Teams) | `src/lib/faturas/resumo.ts` + `navigator.clipboard` |
| Cache da view na `Api`, recorte em memória | `useDashboardQueries` entrega o `store`; `useMemo` para recortes |
| Visão geral (cards + variação + minilinha 12 meses) | `StatCard` do DS + `buildLineChart` para a minilinha |
| Por distribuidora | `Table` do DS |
| Evolução (linha + comparação com todas) | `buildLineChart` |
| Detalhe (escolher colunas e linhas) | `Table` + `FilterGroup`/`DropDownAutocomplete` |
| Filtros mês + distribuidora (uma, várias, todas; rascunho + Aplicar) | seletores do DS; mesma regra de rascunho |
| Export Excel (aba `Info`, valores crus, cabeçalho com unidade) | **decisão em aberto** (ver §4) |
| `preferencias.json` em `%LOCALAPPDATA%` | `localStorage` (no browser é o equivalente) |
| Barra lateral com selo DEV/PROD da fonte | selo do ambiente + `cacheUpdatedAt` do hook |

Estrutura: `src/pages/MonitorFaturas/{index.tsx, VisaoGeral, PorDistribuidora, Evolucao, Detalhe}` com
`NavLink + Outlet` (referência: `SampleDashboard`), rota em kebab-case (`monitor-faturas`) com `lazy` +
`Suspense` em `App.tsx`, item no `Sidebar`.

Pontos de design a refazer, não copiar:
- **Cores.** O app desktop usa cards escuros e coral `#FF6B5E` para passar em contraste. No dashboard o
  fundo é claro e vale o token `feedback-negative`, sem hex. Rever contraste AA no fundo real.
  A variação segue o `sentido` do indicador, sempre com seta ▲▼, e **neutra** para mês corrente/futuro.
- **Estados** obrigatórios: loading (Skeleton), erro com retry, vazio. "sem dado na fonte" continua
  para nulo.
- **Atualizar.** No desktop o botão volta ao Snowflake. No dashboard o dado vem do cache (refresh de
  6 h). A tela mostra "dados de HH:MM" e não promete tempo real.

### Fase 4 — Qualidade e entrega
- [ ] Checklist de qualidade do `AGENTS.md` do dashboard, item a item.
- [ ] `npm run lint`, `npm run build`, `npm test` limpos.
- [ ] Conferir contra o app desktop: mesmo mês e mesma distribuidora dão os mesmos números nos 25
      indicadores (usar o recorte de nov/2026 já conferido).
- [ ] PR para `develop` → `release/v1.0.0` (staging) → validar com a Eli → `main` (produção).
- [ ] README do `monitor_faturas_app` ganha nota: o dashboard é o canal principal e o desktop continua
      como fallback (ou é aposentado, decisão do time).

### Fase 5 — Depois do primeiro dashboard
- [ ] Avaliar o **Monitor NFF**: a parte de leitura (Dashboard, Por usina, Histórico) é portável; a tela
      QuickInvoices **grava no Excel via xlwings e não cabe em dashboard**, então fica no desktop.
- [ ] Definir o critério do repo: leitura/acompanhamento → dashboard; grava em Excel/Oracle ou usa o
      ADFDI → desktop.

---

## 4. Decisões em aberto

1. **Export para Excel.** O template não tem biblioteca de planilha. Opções: CSV (sem dependência
   nova), ou uma biblioteca de xlsx (dependência nova, vale validar com o Ivan). A Eli usa o Excel
   com aba `Info`, então é requisito dela, não só enfeite.
2. **Domínio e nome do serviço** (§2): proposta acima, quem decide é a Plataforma.
3. **Acesso.** Quem entra no grupo do backoffice. A view não tem dado pessoal, mas valores de
   faturamento por distribuidora são internos.
4. **Desktop continua?** Depois de o dashboard estar validado, manter o app desktop ou aposentar.
5. **Repo hospedeiro** (org `omega-energia-analytics` × `omega-energia`), a confirmar na Fase 0.

## 5. Riscos conhecidos

- **Falha silenciosa de query:** sem grant, o `/cache` fica `pending` para sempre; sem `_groups`
  válido, a tela vem vazia sem erro. Por isso o grant (Fase 2) vem antes do frontend.
- **Paridade numérica:** o % do total é recalculado, não é média, e o arredondamento é half-up. Sem
  teste de paridade, o dashboard e o app desktop vão discordar nos totais.
- **Mudança na view:** coluna renomeada no dbt quebra a query. O teste de cobertura da Fase 2
  e as colunas explícitas existem para falhar alto.
- **Dependência da Plataforma:** a Fase 0 é caminho crítico; só a Fase 1 e o código da Fase 3 andam
  sem ela. Staging só existe depois do primeiro deploy do CDK.
- **Workflows e `backend/` são congelados:** qualquer ajuste nesses arquivos é conversa com o Ivan,
  não PR.
