'use strict';
// Monitor de Faturas — UI. Sem framework, sem build, sem CDN: o JS chama a Api Python via
// window.pywebview.api. Toda regra de número (somar, recalcular %, nulo × zero, variação) mora em
// indicadores.py; aqui só se formata e desenha.

const api = () => window.pywebview.api;

const state = {
  catalogo: null,         // {colunas, grupos, cards} — de indicadores.catalogo()
  meses: [],              // [{mes:'AAAA-MM', rotulo, situacao}] mais recente primeiro
  distribuidoras: [],
  mes: null,              // filtro global: mês de referência
  dists: [],              // filtro global: distribuidoras escolhidas; [] = todas
  tipo: '',               // filtro global: tipo de pessoa; '' = todos, 'PF' ou 'PJ'
  distRascunho: null,     // Set enquanto a lista de distribuidoras está aberta (vale ao Aplicar)
  view: 'geral',
  carregadoEm: null,
  fonte: '',
  painel: null,
  porDist: null,
  evol: null,
  evolCol: 'PCT_PAGO_NO_PRAZO',
  evolJanela: 12,         // meses; 0 = tudo
  sortDist: { key: 'DISTRIBUIDORA', asc: true },
  // Detalhe: modo, período e indicadores marcados ficam gravados (preferencias.py)
  detModo: 'distribuidora',   // 'distribuidora' | 'mes'
  detJanela: 12,
  detCols: new Set(),
  detBusca: '',
  detDados: null,
  sortDet: { key: 'DISTRIBUIDORA', asc: true },
  detPedido: 0,               // descarta resposta atrasada quando a Eli troca de modo rápido
  prefsLidas: false,
};

const JANELAS = [{ n: 12, rotulo: '12 meses' }, { n: 24, rotulo: '24 meses' }, { n: 0, rotulo: 'Tudo' }];
const MODOS_DET = [{ id: 'distribuidora', rotulo: 'Por distribuidora' }, { id: 'mes', rotulo: 'Mês a mês' }];
const TIPOS = [{ id: '', rotulo: 'Todos' }, { id: 'PF', rotulo: 'PF' }, { id: 'PJ', rotulo: 'PJ' }];

// Colunas da tela Por distribuidora (o Excel leva todas).
const COLS_DIST = [
  'QTD_UCS_ATIVAS', 'PCT_FATURADO', 'VALOR_FATURADO', 'VALOR_PAGO', 'PCT_PAGO_NO_PRAZO',
  'VALOR_PENDENTE_DE_PAGAMENTO', 'VALOR_MULTA_POR_ATRASO', 'QTD_FATURAS_NAO_CAPTURADAS',
  'QTD_FATURAS_CADASTRO_DIVERGENTE', 'VALOR_FATURAS_SERENA_RECEBIDO',
  'VALOR_FATURAS_SERENA_PENDENTE_RECEBIMENTO', 'KWH_ENERGIA_INJETADA', 'KWH_ENERGIA_FATURADA',
];

const MESES_NOMES = ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto',
  'setembro', 'outubro', 'novembro', 'dezembro'];

// ---------------------------------------------------------------- ícones (traço, 24×24)
const ICONES = {
  ucs: '<path d="M3 11.5 12 4l9 7.5"/><path d="M5.5 10v10h13V10"/><path d="M10 20v-5h4v5"/>',
  doc: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M9 13h6M9 17h4"/>',
  'doc-check': '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="m9 14.5 2 2 4-4"/>',
  ticket: '<path d="M3 7h18v3.5a1.5 1.5 0 0 0 0 3V17H3v-3.5a1.5 1.5 0 0 0 0-3z"/><path d="M14 7v2M14 11v2M14 15v2"/>',
  nota: '<rect x="2.5" y="6" width="19" height="12" rx="2"/><circle cx="12" cy="12" r="2.5"/><path d="M6 12h.01M18 12h.01"/>',
  'cal-ok': '<rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/><path d="m9 15 2 2 4-4"/>',
  'cal-x': '<rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/><path d="m10 13.5 4 4M14 13.5l-4 4"/>',
  ampulheta: '<path d="M6.5 3h11M6.5 21h11"/><path d="M7.5 3v3.5L12 12l4.5-5.5V3"/><path d="M7.5 21v-3.5L12 12l4.5 5.5V21"/>',
  alerta: '<path d="M10.3 4.2 2.6 17.5a2 2 0 0 0 1.7 3h15.4a2 2 0 0 0 1.7-3L13.7 4.2a2 2 0 0 0-3.4 0z"/><path d="M12 9.5v4M12 17h.01"/>',
  inbox: '<path d="M3 13h5l1.5 2.5h5L16 13h5"/><path d="M5.5 5.5h13L21 13v5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-5z"/>',
  'user-x': '<circle cx="9" cy="8" r="3.5"/><path d="M3 20v-1a5 5 0 0 1 5-5h2.5"/><path d="m15.5 14.5 5 5M20.5 14.5l-5 5"/>',
  raio: '<path d="M13 2.5 4.5 13.5H11l-1 8 8.5-11H12z"/>',
  'raio-off': '<path d="M13 2.5 4.5 13.5H11l-1 8 8.5-11H12z"/><path d="m3.5 3.5 17 17"/>',
  check: '<circle cx="12" cy="12" r="9"/><path d="m8 12.5 2.8 2.8L16.5 9"/>',
  relogio: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
  sol: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4"/>',
  bateria: '<rect x="2.5" y="7" width="16" height="10" rx="2"/><path d="M21.5 10.5v3"/><path d="M6 10.5v3M9.5 10.5v3"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.5h.01"/>',
  grade: '<rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.5"/>',
  tabela: '<rect x="3.5" y="4" width="17" height="16" rx="2"/><path d="M3.5 9.5h17M3.5 14.5h17M9.5 9.5V20"/>',
  grafico: '<path d="M3.5 3.5v17h17"/><path d="m7.5 14.5 4-4.5 3 3 5-6"/>',
  atualizar: '<path d="M20.5 12a8.5 8.5 0 1 1-2.6-6.1l2.6 2.6"/><path d="M20.5 3.5v5h-5"/>',
  baixar: '<path d="M12 3.5v11M7.5 10l4.5 4.5 4.5-4.5M4.5 20.5h15"/>',
  filtro: '<path d="M3.5 5h17l-6.5 8v5.5l-4 2V13z"/>',
  copiar: '<rect x="8.5" y="8.5" width="12" height="12" rx="2"/><path d="M15.5 8.5v-3a2 2 0 0 0-2-2h-8a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h3"/>',
};
function icone(nome) {
  return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" ` +
         `stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONES[nome] || ''}</svg>`;
}

// ---------------------------------------------------------------- formatação
const $ = id => document.getElementById(id);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const NF0 = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 0 });
const NF1 = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const NF2 = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const NF3 = new Intl.NumberFormat('pt-BR', { minimumFractionDigits: 3, maximumFractionDigits: 3 });
const NFc = new Intl.NumberFormat('pt-BR', { maximumFractionDigits: 1 });

const COL = c => state.catalogo.colunas[c];
// Ordem do catálogo = ordem da Visão geral: grupo a grupo, cada card com a principal e logo
// depois a secundária. Seletor da Evolução, lista do Detalhe e colunas exportadas seguem ela.
const colunasDoGrupo = g => state.catalogo.cards.filter(c => c.grupo === g)
  .flatMap(c => [c.col, c.sub, ...c.extras.map(e => e.col)]).filter(Boolean);
const ordemCatalogo = () => state.catalogo.grupos.flatMap(g => colunasDoGrupo(g.id));
const principais = () => state.catalogo.cards.map(c => c.col).filter(c => !COL(c).reservada);
const normalizar = s => String(s ?? '').normalize('NFD').replace(/[̀-ͯ]/g, '').toLowerCase();

// 1.234 / 92,5 mil / 6,91 mi — a partir de `minimo` (contagem só compacta de 1 milhão para cima)
function compacto(v, minimo = 1e4) {
  const a = Math.abs(v);
  if (a < minimo) return NF0.format(v);
  if (a >= 1e9) return NF2.format(v / 1e9) + ' bi';
  if (a >= 1e6) return NF2.format(v / 1e6) + ' mi';
  return NF1.format(v / 1e3) + ' mil';
}
// valor por unidade; `curto` = cards (compacto); sem `curto` = completo (tooltip, tabela, Excel)
function fmt(v, unidade, curto = false) {
  if (v == null) return '—';
  switch (unidade) {
    case 'pct': return NF2.format(v) + '%';
    case 'brl': return 'R$ ' + (curto ? compacto(v) : NF2.format(v));
    case 'kwh': return (curto ? compacto(v) : NF0.format(v)) + ' kWh';
    case 'brl_kwh': return 'R$ ' + NF3.format(v) + '/kWh';   // R$ por kWh: centavos não bastam (0,425)
    default: return curto ? compacto(v, 1e6) : NF0.format(v);
  }
}
// eixo: um estilo só por eixo — inteiro abaixo de 10 mil, compacto se algum tick chega lá
function fmtEixo(v, unidade, compactar) {
  if (unidade === 'brl_kwh') return 'R$ ' + NF3.format(v);
  const n = compactar
    ? (Math.abs(v) >= 1e6 ? NFc.format(v / 1e6) + ' mi' : Math.abs(v) >= 1e3 ? NFc.format(v / 1e3) + ' mil' : NF0.format(v))
    : (unidade === 'pct' ? NFc.format(v) : NF0.format(v));
  if (unidade === 'pct') return n + '%';
  if (unidade === 'brl') return 'R$ ' + n;
  return n;
}
const mesInfo = mes => state.meses.find(m => m.mes === mes) || { mes, rotulo: mes, situacao: 'passado' };
const mesExtenso = mes => `${MESES_NOMES[+mes.slice(5, 7) - 1]}/${mes.slice(0, 4)}`;
const capital = s => s.charAt(0).toUpperCase() + s.slice(1);
// Recorte em texto curto (títulos, nome da série, nome do arquivo): muitas distribuidoras viram
// contagem. O Excel (aba Info) leva sempre a lista completa (recorteCompleto).
function recorteTxt() {
  const d = state.dists;
  const tipo = state.tipo ? ` · ${state.tipo}` : '';
  if (!d.length) return 'Todas as distribuidoras' + tipo;
  const junto = d.join(', ');
  return (d.length <= 3 && junto.length <= 40 ? junto : `${d.length} distribuidoras`) + tipo;
}
const recorteCompleto = () => (state.dists.length ? state.dists.join(', ') : 'Todas as distribuidoras');
const distArgs = () => [...state.dists];
const tipoTxt = () => ({ PF: 'PF (pessoa física, CPF)', PJ: 'PJ (pessoa jurídica, CNPJ)' }[state.tipo] || 'Todos (PF, PJ e UCs sem cadastro no CRM)');
function dataHora(iso) {
  const d = new Date(iso);
  return isNaN(d) ? '—' : d.toLocaleString('pt-BR', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
}

// ---------------------------------------------------------------- infra
let toastTimer = null;
function toast(msg, tipo = '') {
  const t = $('toast');
  t.textContent = msg;
  t.className = 'show ' + tipo;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { t.className = ''; }, 6000);
}

// overlay: só a carga da base (Snowflake). Trocar filtro é em memória e segura o quadro anterior
// esmaecido em vez de piscar.
async function chamar(fn, { overlay = false, msg = '' } = {}) {
  if (overlay) { $('loading-msg').textContent = msg; $('loading').classList.remove('hidden'); }
  else $('main').classList.add('recarregando');
  try {
    const r = await fn();
    if (!r) throw new Error('sem resposta da API');
    if (!r.ok) { toast('Erro: ' + r.error, 'erro'); return null; }
    return r.data;
  } catch (e) {
    console.error(e);
    toast('Erro: ' + (e && e.message ? e.message : e), 'erro');
    return null;
  } finally {
    $('loading').classList.add('hidden');
    $('main').classList.remove('recarregando');
  }
}

// ---------------------------------------------------------------- carga e filtros
async function carregarBase(force) {
  const d = await chamar(() => api().carregar(!!force), {
    overlay: true,
    msg: force ? 'Consultando a view de novo no Snowflake…'
               : 'Consultando o Snowflake… Se for o primeiro acesso, o navegador abre para o login.',
  });
  if (!d) { mostrarErroCarga(); return; }
  Object.assign(state, {
    catalogo: d.catalogo, meses: d.meses, distribuidoras: d.distribuidoras,
    carregadoEm: d.carregado_em, fonte: d.fonte,
  });
  if (!state.mes || !state.meses.some(m => m.mes === state.mes)) state.mes = d.mes_padrao;
  state.dists = state.dists.filter(d => state.distribuidoras.includes(d));   // sumiu da base: sai do filtro
  await lerPreferencias();
  montarFiltros();
  montarRodape();
  montarSelectIndicador();
  montarSeletorDet();
  if (force) toast(`Base atualizada: ${d.linhas} linhas.`);
  await renderView();
}

function mostrarErroCarga() {
  $('grupos').innerHTML = `<div class="erro-carga">Não deu para ler a view no Snowflake.
    Confira o login no navegador e o acesso à <code>${esc(state.fonte || 'V_MONITOR_FATURAS')}</code>; o erro completo
    aparece no terminal onde o app foi aberto.<br><button class="secondary" id="btn-tentar">Tentar de novo</button></div>`;
  $('btn-tentar').onclick = () => carregarBase(false);
}

function montarFiltros() {
  $('sel-mes').innerHTML = state.meses.map(m => {
    const tag = m.situacao === 'passado' ? '' : ` · ${m.situacao}`;
    return `<option value="${m.mes}"${m.mes === state.mes ? ' selected' : ''}>${esc(m.rotulo + tag)}</option>`;
  }).join('');
  definirDists(state.dists);
  montarTipo();
  atualizarTagMes();
}

function montarTipo() {
  $('chips-tipo').innerHTML = TIPOS.map(t =>
    `<button class="chip${t.id === state.tipo ? ' active' : ''}" data-tipo="${t.id}" aria-pressed="${t.id === state.tipo}">${esc(t.rotulo)}</button>`).join('');
}

function atualizarTagMes() {
  const s = mesInfo(state.mes).situacao;
  const tag = $('tag-mes');
  tag.className = 'tag ' + (s === 'passado' ? 'hidden' : s.replace(' ', '-'));
  tag.textContent = s;
  // Por distribuidora (e o Detalhe nesse modo) mostram todas: o filtro só destaca a linha.
  const todas = state.view === 'distribuidoras' || (state.view === 'detalhe' && state.detModo === 'distribuidora');
  if (todas) fecharDist(false);
  $('btn-dist').disabled = todas;
  $('btn-dist').title = todas ? 'Esta tela mostra todas as distribuidoras (as escolhidas ficam destacadas)'
    : (state.dists.length > 1 ? state.dists.join(', ') : '');
}

// ---------------------------------------------------------------- filtro de distribuidoras
// Lista com checkbox: marcar é rascunho e só vale ao Aplicar, Enter ou clique fora (Esc e
// Cancelar descartam). Assim trocar 3 distribuidoras recalcula a tela uma vez, não três.
// "só esta" aplica uma distribuidora na hora, que é o uso mais comum.
function definirDists(lista) {
  state.dists = lista;
  const d = lista, junto = d.join(', ');
  $('dist-rotulo').textContent = !d.length ? 'Todas' : d.length === 1 ? d[0]
    : junto.length <= 26 ? junto : `${d.length} distribuidoras`;
}

function abrirDist() {
  state.distRascunho = new Set(state.dists);
  $('dist-busca').value = '';
  montarListaDist();
  $('dist-pop').classList.remove('hidden');
  $('btn-dist').setAttribute('aria-expanded', 'true');
  $('dist-busca').focus();
}

function fecharDist(aplicar) {
  if (!state.distRascunho) return;
  const novo = state.distribuidoras.filter(d => state.distRascunho.has(d));   // ordem da lista
  state.distRascunho = null;
  $('dist-pop').classList.add('hidden');
  $('btn-dist').setAttribute('aria-expanded', 'false');
  if (aplicar && novo.join('|') !== state.dists.join('|')) {
    definirDists(novo);
    renderView();
  }
}

function montarListaDist() {
  const termo = $('dist-busca').value.trim(), busca = normalizar(termo);
  const vis = state.distribuidoras.filter(d => !busca || normalizar(d).includes(busca));
  $('dist-lista').innerHTML = vis.map(d =>
    `<div class="multi-item"><label><input type="checkbox" value="${esc(d)}"${state.distRascunho.has(d) ? ' checked' : ''}>` +
    `<span>${esc(d)}</span></label>` +
    `<button type="button" class="link so" data-so="${esc(d)}" title="Ver só ${esc(d)}">só esta</button></div>`).join('') ||
    `<p class="seletor-vazio">Nenhuma distribuidora com “${esc(termo)}”.</p>`;
  contarDist();
}

function contarDist() {
  const n = state.distRascunho.size;
  $('dist-conta').textContent = n ? `${n} de ${state.distribuidoras.length} marcadas` : 'Nenhuma marcada = todas';
}

function montarRodape() {
  $('carregado-em').textContent = `Base consultada em ${dataHora(state.carregadoEm)}`;
  const amb = /_DEV\./.test(state.fonte) ? 'dev' : /_PROD\./.test(state.fonte) ? 'prod' : '';
  // quebra só nos pontos (BANCO.SCHEMA.VIEW), nunca no meio do nome
  $('fonte').innerHTML = (amb ? `<span class="amb ${amb}">${amb.toUpperCase()}</span>` : '') +
    state.fonte.split('.').map(esc).join('.<wbr>');
}

// Aviso de mês: o corrente ainda está mudando e o futuro é quase todo 'aguardando fatura' (ver o
// COMMENT da view). Também explica a distribuidora sem linha no mês, em vez de só mostrar traços.
function atualizarAviso() {
  const info = mesInfo(state.mes);
  const msgs = [];
  if (info.situacao === 'em aberto') {
    msgs.push(`<strong>${capital(mesExtenso(state.mes))} é o mês corrente</strong>: ordens ainda sendo pagas e faturas sendo
      capturadas. Os números vão mudar até o fechamento.`);
  } else if (info.situacao === 'futuro') {
    msgs.push(`<strong>${capital(mesExtenso(state.mes))} é um mês futuro</strong>: o SIGMA já cria as ordens como
      "aguardando fatura", então aparecem UCs e faturas não capturadas e quase nada pago.`);
  }
  const p = state.painel, sem = (p && p.distribuidoras_sem_linha) || [];
  if (state.view === 'geral' && sem.length) {
    const mes = esc(mesExtenso(state.mes));
    const emTipo = state.tipo ? ` para ${esc(state.tipo)}` : '';
    msgs.push(p.linhas_no_mes === 0
      ? (sem.length === 1 ? `<strong>${esc(sem[0])}</strong> não tem linha na view em ${mes}${emTipo}.`
                          : `Nenhuma das distribuidoras escolhidas tem linha na view em ${mes}${emTipo}.`)
      : `Sem linha na view em ${mes}${emTipo}, então fora do total: <strong>${sem.map(esc).join(', ')}</strong>.`);
  }
  $('aviso').innerHTML = msgs.join('<br>');
  $('aviso').classList.toggle('hidden', !msgs.length);
}

async function renderView() {
  atualizarTagMes();
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.toggle('active', b.dataset.view === state.view));
  document.querySelectorAll('.view').forEach(v => v.classList.toggle('active', v.id === 'view-' + state.view));
  if (!state.catalogo) return;
  if (state.view === 'geral') await carregarGeral();
  else if (state.view === 'distribuidoras') await carregarDist();
  else if (state.view === 'detalhe') await carregarDetalhe();
  else await carregarEvol();
  atualizarAviso();
}

// ---------------------------------------------------------------- Visão geral
async function carregarGeral() {
  const p = await chamar(() => api().painel(state.mes, distArgs(), state.tipo));
  if (!p) return;
  state.painel = p;
  $('geral-titulo').textContent = `${capital(mesExtenso(p.mes))} · ${recorteTxt()}`;
  $('geral-sub').textContent = `Variação contra ${p.rotulo_anterior} · minilinha = últimos 12 meses (o ponto verde é o mês escolhido) · ` +
    `clique num card para ver a evolução.`;
  const cards = state.catalogo.cards;
  $('grupos').innerHTML = state.catalogo.grupos.map(g => {
    const doGrupo = cards.filter(c => c.grupo === g.id);
    return `<h2>${esc(g.titulo)}</h2><div class="tiles">${doGrupo.map(c => tileHTML(c, p)).join('')}</div>`;
  }).join('');
}

function tileHTML(card, p) {
  const meta = COL(card.col);
  const v = p.valores[card.col];
  const topo = (extra = '') => `<div class="tile-topo">
      <span class="tile-icone">${icone(card.icone)}</span>
      <span class="tile-rotulo">${esc(meta.rotulo)}</span>${extra}
      <span class="tile-info" title="${esc(meta.ajuda)}">${icone('info')}</span>
    </div>`;

  // Coluna reservada (sempre nula na view, de propósito): card tracejado "em breve".
  if (meta.reservada && v == null) {
    return `<div class="tile reservada">${topo('<span class="selo-breve">em breve</span>')}
      <div class="tile-valor vazio">—</div><div class="tile-sub">${esc(meta.ajuda)}</div></div>`;
  }

  let sub = '', extras = '';
  if (v == null) {
    sub = 'Sem dado na fonte para este mês e recorte.';
  } else if (card.sub) {
    const sm = COL(card.sub), sv = p.valores[card.sub];
    sub = `<span title="${esc(sm.rotulo)}: ${esc(fmt(sv, sm.unidade))}">` +
          `${esc(fmt(sv, sm.unidade, true))} ${esc(card.sub_rotulo || sm.rotulo)}</span>`;
  }
  // linhas extras (compensação): valor em destaque + texto; sem dado na fonte aparece como traço
  if (v != null && card.extras.length) {
    extras = `<div class="tile-extras">` + card.extras.map(e => {
      const em = COL(e.col), ev = p.valores[e.col];
      return `<div class="tile-extra" title="${esc(em.rotulo)}: ${esc(fmt(ev, em.unidade))}. ${esc(em.ajuda)}">` +
             `<strong>${esc(fmt(ev, em.unidade, true))}</strong> ${esc(e.rotulo)}</div>`;
    }).join('') + `</div>`;
  }
  const medidor = card.medidor && v != null
    ? `<div class="medidor" role="meter" aria-label="${esc(meta.rotulo)}" aria-valuemin="0" aria-valuemax="100" aria-valuenow="${v}">` +
      `<span style="width:${Math.max(0, Math.min(100, v))}%"></span></div>`
    : '';
  // Card com lista por trás (Cadastro divergente): botão para exportar as ordens, só quando há alguma.
  // Fica ao lado do ⓘ e NÃO abre a Evolução (ver o clique em ligarEventos).
  const baixar = card.lista && v > 0
    ? `<button type="button" class="tile-baixar" data-lista="${esc(card.lista)}"
         title="Exportar em Excel as ${esc(NF0.format(v))} ordens (mês e filtros da tela)"
         aria-label="Exportar em Excel as ${esc(NF0.format(v))} ordens de ${esc(meta.rotulo)}">${icone('baixar')}</button>`
    : '';
  return `<div class="tile" role="button" tabindex="0" data-col="${card.col}"
            aria-label="${esc(meta.rotulo)}: ${esc(fmt(v, meta.unidade))}. Abrir a evolução.">
      ${topo(baixar)}
      <div class="tile-valor${v == null ? ' vazio' : ''}" title="${esc(fmt(v, meta.unidade))}">${esc(fmt(v, meta.unidade, true))}</div>
      ${medidor}
      <div class="tile-sub">${sub}</div>
      ${extras}
      <div class="tile-rodape">${deltaHTML(card.col, p)}${sparkSVG(p.series[card.col], p.serie_rotulos, meta.unidade)}</div>
    </div>`;
}

// Variação contra o mês anterior. Cor = sentido da mudança × se subir é bom (catálogo); sempre com
// seta, para não depender só da cor. Volume (sentido 0) fica neutro: subir R$ pago acompanha a base.
function deltaHTML(col, p) {
  const meta = COL(col);
  const vari = p.variacao[col];
  const ant = esc(p.rotulo_anterior);
  if (!vari) return `<span class="delta sem" title="Sem valor em ${ant} para comparar">sem comparação</span>`;
  if (vari.abs === 0) return `<span class="delta neutro">= <span class="vs">igual a ${ant}</span></span>`;
  const sobe = vari.abs > 0;
  // Mês em aberto/futuro contra um mês já maduro: a queda é o mês ainda não ter acontecido, não
  // piora real ('Base faturada ▼ 91 p.p.' em dezembro). Fica neutro, sem verde nem vermelho.
  const incompleto = p.situacao !== 'passado';
  const classe = meta.sentido === 0 || incompleto ? 'neutro' : ((sobe ? 1 : -1) === meta.sentido ? 'bom' : 'ruim');
  let txt;
  if (meta.unidade === 'pct') txt = `${NF2.format(Math.abs(vari.abs))} p.p.`;
  // acima de 100% a casa decimal é ruído (out R$ 3,7 mil -> nov R$ 92 mil = 2.387%)
  else if (vari.rel != null) txt = `${(Math.abs(vari.rel) >= 100 ? NF0 : NF1).format(Math.abs(vari.rel))}%`;
  else txt = fmt(Math.abs(vari.abs), meta.unidade, true);
  const titulo = `${p.rotulo}: ${fmt(p.valores[col], meta.unidade)} · ${p.rotulo_anterior}: ${fmt(p.anteriores[col], meta.unidade)}` +
    (incompleto ? ` · ${p.rotulo} está ${p.situacao}: a comparação ainda não diz se melhorou ou piorou` : '');
  return `<span class="delta ${classe}" title="${esc(titulo)}">${sobe ? '▲' : '▼'} ${esc(txt)} <span class="vs">vs ${ant}</span></span>`;
}

// Minilinha: linha no cinza de apoio, o mês escolhido em destaque. Mês sem dado é buraco, não zero.
function sparkSVG(valores, rotulos, unidade) {
  const W = 116, H = 34, P = 5, n = valores.length; // P >= raio do ponto (3,5) + metade do contorno (1)
  const nums = valores.filter(v => v != null);
  if (nums.length < 2) return `<svg class="spark" width="${W}" height="${H}" aria-hidden="true"></svg>`;
  let lo = Math.min(...nums), hi = Math.max(...nums);
  if (lo === hi) { lo -= 1; hi += 1; }
  const x = i => P + i * (W - 2 * P) / (n - 1);
  const y = v => H - P - (v - lo) * (H - 2 * P) / (hi - lo);
  let d = '', caneta = false;
  valores.forEach((v, i) => {
    if (v == null) { caneta = false; return; }
    d += `${caneta ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`;
    caneta = true;
  });
  const ult = valores[n - 1];
  const ponto = ult != null
    ? `<circle cx="${x(n - 1).toFixed(1)}" cy="${y(ult).toFixed(1)}" r="3.5" fill="var(--serie-destaque)" stroke="var(--panel)" stroke-width="2"/>`
    : '';
  const passo = (W - 2 * P) / (n - 1);
  const alvos = valores.map((v, i) =>
    `<rect x="${(x(i) - passo / 2).toFixed(1)}" y="0" width="${passo.toFixed(1)}" height="${H}" fill="transparent">` +
    `<title>${esc(rotulos[i])}: ${esc(fmt(v, unidade))}</title></rect>`).join('');
  return `<svg class="spark" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMaxYMid meet" role="img" aria-label="Últimos ${n} meses">` +
    `<path d="${d}" fill="none" stroke="var(--serie-referencia)" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"/>` +
    `${ponto}${alvos}</svg>`;
}

// ---------------------------------------------------------------- Por distribuidora
async function carregarDist() {
  const d = await chamar(() => api().por_distribuidora(state.mes, state.tipo));
  if (!d) return;
  state.porDist = d;
  $('dist-titulo').textContent = `Por distribuidora · ${capital(mesExtenso(d.mes))}${state.tipo ? ` · ${state.tipo}` : ''}`;
  renderTabelaDist();
}

function celula(col, v) {
  const meta = COL(col);
  if (v == null) return `<td class="num vazio" title="Sem dado na fonte">—</td>`;
  if (meta.unidade === 'pct') {
    return `<td class="num"><span class="cel-medidor"><span class="medidor"><span style="width:${Math.max(0, Math.min(100, v))}%"></span></span>` +
           `<span class="cel-pct">${esc(fmt(v, 'pct'))}</span></span></td>`;
  }
  // R$ sem centavos na tela (cabe a tabela); o completo fica no title e no Excel
  const curto = meta.unidade === 'brl' ? 'R$ ' + NF0.format(v) : fmt(v, meta.unidade);
  return `<td class="num" title="${esc(fmt(v, meta.unidade))}">${esc(curto)}</td>`;
}

function ordenar(linhas, { key, asc }) {
  return [...linhas].sort((a, b) => {
    const va = a[key], vb = b[key];
    if (va == null && vb == null) return 0;
    if (va == null) return 1;            // nulo sempre no fim, nos dois sentidos
    if (vb == null) return -1;
    const r = typeof va === 'string' ? va.localeCompare(vb, 'pt-BR') : va - vb;
    return asc ? r : -r;
  });
}

function renderTabelaDist() {
  const d = state.porDist;
  const { key, asc } = state.sortDist;
  const linhas = ordenar(d.linhas, state.sortDist);
  const ind = k => (k === key ? `<span class="sort-ind">${asc ? '▲' : '▼'}</span>` : '');
  const head = `<thead><tr><th data-sort="DISTRIBUIDORA">Distribuidora${ind('DISTRIBUIDORA')}</th>` +
    COLS_DIST.map(c => `<th class="num" data-sort="${c}" title="${esc(COL(c).ajuda)}">${esc(COL(c).rotulo)}${ind(c)}</th>`).join('') +
    `</tr></thead>`;
  const body = linhas.map(l =>
    `<tr data-dist="${esc(l.DISTRIBUIDORA)}" class="${state.dists.includes(l.DISTRIBUIDORA) ? 'selecionada' : ''}" title="Abrir a visão geral de ${esc(l.DISTRIBUIDORA)}">` +
    `<td>${esc(l.DISTRIBUIDORA)}</td>${COLS_DIST.map(c => celula(c, l[c])).join('')}</tr>`).join('');
  const foot = `<tfoot><tr><td>Total</td>${COLS_DIST.map(c => celula(c, d.total[c])).join('')}</tr></tfoot>`;
  $('tbl-dist').innerHTML = head + `<tbody>${body}</tbody>` + foot;
  $('tbl-dist').querySelectorAll('th[data-sort]').forEach(th => th.onclick = () => {
    const k = th.dataset.sort;
    state.sortDist = { key: k, asc: state.sortDist.key === k ? !state.sortDist.asc : k === 'DISTRIBUIDORA' };
    renderTabelaDist();
  });
  $('tbl-dist').querySelectorAll('tbody tr').forEach(tr => tr.onclick = () => {
    definirDists([tr.dataset.dist]);
    irPara('geral');
  });
}

// ---------------------------------------------------------------- Evolução
function montarSelectIndicador() {
  $('sel-indicador').innerHTML = state.catalogo.grupos.map(g => {
    const cols = colunasDoGrupo(g.id).filter(c => !COL(c).reservada);
    if (!cols.length) return '';
    return `<optgroup label="${esc(g.titulo)}">` + cols.map(c =>
      `<option value="${c}"${c === state.evolCol ? ' selected' : ''}>${esc(COL(c).rotulo)}</option>`).join('') + `</optgroup>`;
  }).join('');
  $('chips-janela').innerHTML = JANELAS.map(j =>
    `<button class="chip${j.n === state.evolJanela ? ' active' : ''}" data-n="${j.n}">${j.rotulo}</button>`).join('');
}

async function carregarEvol() {
  const e = await chamar(() => api().evolucao(state.evolCol, distArgs(), state.mes, state.evolJanela, state.tipo));
  if (!e) return;
  state.evol = e;
  renderEvol();
}

function seriesEvol(e) {
  const s = [{ nome: recorteTxt(), valores: e.valores, cor: 'var(--serie-destaque)', principal: true }];
  if (e.referencia) s.push({ nome: 'Todas as distribuidoras' + (state.tipo ? ` · ${state.tipo}` : ''), valores: e.referencia, cor: 'var(--serie-referencia)' });
  return s;
}

function renderEvol() {
  const e = state.evol, meta = COL(e.coluna), series = seriesEvol(e);
  $('sel-indicador').value = e.coluna;   // o seletor nunca diverge do que está desenhado
  $('evol-titulo').textContent = `${meta.rotulo} · ${recorteTxt()}`;
  // legenda só com 2+ séries; com uma, o título já diz o que está plotado
  $('evol-legenda').innerHTML = series.length > 1
    ? series.map(s => `<span><span class="chave" style="background:${s.cor}"></span>${esc(s.nome)}</span>`).join('')
    : '';
  desenharLinha($('chart'), e, series, meta);
  const abertos = e.meses.filter((m, i) => e.situacoes[i] !== 'passado').map(m => mesInfo(m).rotulo);
  $('evol-nota').textContent = (abertos.length
    ? `${abertos.join(', ')}: mês corrente ou futuro (faixa sombreada), o número ainda vai mudar. ` : '') +
    meta.ajuda;
  // tabela-gêmea do gráfico: todo valor do tooltip também está aqui
  $('tbl-evol').innerHTML = `<thead><tr><th>Mês</th>${series.map(s => `<th class="num">${esc(s.nome)}</th>`).join('')}</tr></thead><tbody>` +
    e.meses.map((m, i) => `<tr><td>${esc(e.rotulos[i])}${e.situacoes[i] !== 'passado' ? ` · ${esc(e.situacoes[i])}` : ''}</td>` +
      series.map(s => `<td class="num${s.valores[i] == null ? ' vazio' : ''}">${esc(fmt(s.valores[i], meta.unidade))}</td>`).join('') + `</tr>`)
      .reverse().join('') + `</tbody>`;
}

function ticksBonitos(lo, hi, alvo = 5) {
  if (lo === hi) { const d = Math.abs(lo) * 0.1 || 1; lo -= d; hi += d; }
  const bruto = (hi - lo) / alvo;
  const mag = 10 ** Math.floor(Math.log10(bruto));
  const norm = bruto / mag;
  const passo = (norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 2.5 ? 2.5 : norm <= 5 ? 5 : 10) * mag;
  const t0 = Math.floor(lo / passo) * passo, t1 = Math.ceil(hi / passo) * passo;
  const ticks = [];
  for (let v = t0; v <= t1 + passo / 2; v += passo) ticks.push(+v.toFixed(10));
  return ticks;
}

// Linha: 2px, ponto final r=4 com anel da superfície, lavagem de 10% só com uma série, grade em
// filete sólido, rótulo direto só no fim. Hover: crosshair que acha o mês + um tooltip com todas
// as séries; teclado (setas) faz o mesmo.
function desenharLinha(el, e, series, meta) {
  const tip = $('chart-tip');
  tip.classList.add('hidden');
  const todos = series.flatMap(s => s.valores).filter(v => v != null);
  if (!todos.length) {
    el.innerHTML = `<div class="vazio-grafico">Sem dado na fonte para este recorte.</div>`;
    el.onpointermove = el.onpointerleave = el.onkeydown = el.onfocus = el.onblur = null;
    return;
  }
  const W = Math.max(el.clientWidth, 480), H = el.clientHeight || 330;
  const M = { t: 18, r: 104, b: 34, l: 76 };
  const pw = W - M.l - M.r, ph = H - M.t - M.b, n = e.meses.length;
  let lo = Math.min(...todos), hi = Math.max(...todos);
  if (meta.unidade !== 'pct' && meta.unidade !== 'brl_kwh') lo = Math.min(lo, 0);   // magnitude parte do zero; % e preço unitário aproximam
  const ticks = ticksBonitos(lo, hi);
  const t0 = ticks[0], t1 = ticks[ticks.length - 1];
  const compactar = ticks.some(t => Math.abs(t) >= 1e4);
  const x = i => M.l + (n === 1 ? pw / 2 : i * pw / (n - 1));
  const y = v => M.t + ph - (v - t0) / (t1 - t0) * ph;
  const passo = n > 1 ? pw / (n - 1) : pw;
  let svg = `<svg width="${W}" height="${H}" viewBox="0 0 ${W} ${H}">`;

  // faixa dos meses em aberto/futuros (recessiva)
  const iAberto = e.situacoes.findIndex(s => s !== 'passado');
  if (iAberto >= 0) {
    const xa = Math.max(M.l, x(iAberto) - passo / 2);
    svg += `<rect x="${xa}" y="${M.t}" width="${M.l + pw - xa + 6}" height="${ph}" fill="rgba(245,158,11,0.06)"/>` +
           `<text class="rotulo-faixa" x="${xa + 4}" y="${M.t + 11}">em aberto</text>`;
  }
  // grade + eixo y
  ticks.forEach(t => {
    svg += `<line x1="${M.l}" x2="${M.l + pw}" y1="${y(t)}" y2="${y(t)}" stroke="var(--grade)" stroke-width="1"/>` +
           `<text x="${M.l - 10}" y="${y(t) + 4}" text-anchor="end">${esc(fmtEixo(t, meta.unidade, compactar))}</text>`;
  });
  // eixo x: rótulos espaçados para não colidir, sempre com o último
  const cada = Math.max(1, Math.ceil(n / Math.max(1, Math.floor(pw / 62))));
  e.rotulos.forEach((r, i) => {
    if (i % cada !== 0 && i !== n - 1) return;
    if (i !== n - 1 && n - 1 - i < cada && i % cada === 0 && (n - 1) % cada !== 0) return; // evita colar no último
    svg += `<text x="${x(i)}" y="${M.t + ph + 20}" text-anchor="middle">${esc(r)}</text>`;
  });
  // séries
  const caminho = vals => {
    let d = '', caneta = false;
    vals.forEach((v, i) => {
      if (v == null) { caneta = false; return; }
      d += `${caneta ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`;
      caneta = true;
    });
    return d;
  };
  if (series.length === 1) {   // lavagem de 10% sob a série única, por trecho contínuo
    let trecho = [];
    const fechar = () => {
      if (trecho.length > 1) {
        const base = y(Math.max(t0, Math.min(0, t1)));
        svg += `<path d="M${x(trecho[0])} ${base}` + trecho.map(i => `L${x(i)} ${y(series[0].valores[i])}`).join('') +
               `L${x(trecho[trecho.length - 1])} ${base}Z" fill="${series[0].cor}" fill-opacity="0.10"/>`;
      }
      trecho = [];
    };
    series[0].valores.forEach((v, i) => (v == null ? fechar() : trecho.push(i)));
    fechar();
  }
  [...series].reverse().forEach(s => {   // principal por cima
    svg += `<path d="${caminho(s.valores)}" fill="none" stroke="${s.cor}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`;
  });
  // pontos finais + rótulo direto (só se não colidirem: senão legenda + tooltip carregam)
  const finais = series.map(s => {
    let i = s.valores.length - 1;
    while (i >= 0 && s.valores[i] == null) i--;
    return i >= 0 ? { s, i, v: s.valores[i] } : null;
  }).filter(Boolean);
  finais.forEach(f => {
    svg += `<circle cx="${x(f.i)}" cy="${y(f.v)}" r="4" fill="${f.s.cor}" stroke="var(--panel)" stroke-width="2"/>`;
  });
  const rotulados = [];
  finais.forEach(f => {
    const yy = y(f.v);
    if (rotulados.some(r => Math.abs(r - yy) < 16)) return;
    rotulados.push(yy);
    svg += `<text class="rotulo-fim" x="${x(f.i) + 10}" y="${yy + 4}">${esc(fmt(f.v, meta.unidade, true))}</text>`;
  });
  // crosshair (escondido até o hover/foco)
  svg += `<g id="cross" visibility="hidden"><line id="cross-l" y1="${M.t}" y2="${M.t + ph}" stroke="#777" stroke-width="1"/>` +
         series.map((s, k) => `<circle id="cross-p${k}" r="4" fill="${s.cor}" stroke="var(--panel)" stroke-width="2"/>`).join('') + `</g>`;
  svg += `</svg>`;
  el.innerHTML = svg;
  el.setAttribute('aria-label', `${meta.rotulo}, ${recorteTxt()}, de ${e.rotulos[0]} a ${e.rotulos[n - 1]}. Use as setas para percorrer os meses; a tabela abaixo tem todos os valores.`);

  let atual = null;
  const mostrar = i => {
    atual = i;
    const cross = el.querySelector('#cross');
    cross.setAttribute('visibility', 'visible');
    const cx = x(i);
    el.querySelector('#cross-l').setAttribute('x1', cx);
    el.querySelector('#cross-l').setAttribute('x2', cx);
    series.forEach((s, k) => {
      const p = el.querySelector('#cross-p' + k);
      const v = s.valores[i];
      p.setAttribute('visibility', v == null ? 'hidden' : 'visible');
      if (v != null) { p.setAttribute('cx', cx); p.setAttribute('cy', y(v)); }
    });
    // tooltip montado com textContent: nome de distribuidora é dado, não HTML
    tip.replaceChildren();
    const cab = document.createElement('div');
    cab.className = 't-mes';
    cab.textContent = e.rotulos[i] + (e.situacoes[i] !== 'passado' ? ` · ${e.situacoes[i]}` : '');
    tip.appendChild(cab);
    series.forEach(s => {
      const linha = document.createElement('div'); linha.className = 't-linha';
      const chave = document.createElement('span'); chave.className = 't-chave'; chave.style.background = s.cor;
      const val = document.createElement('span'); val.className = 't-valor'; val.textContent = fmt(s.valores[i], meta.unidade);
      const nome = document.createElement('span'); nome.className = 't-serie'; nome.textContent = s.nome;
      linha.append(chave, val, nome);
      tip.appendChild(linha);
    });
    tip.classList.remove('hidden');
    const card = el.parentElement.getBoundingClientRect(), caixa = el.getBoundingClientRect();
    const tw = tip.offsetWidth;
    let left = caixa.left - card.left + cx + 14;
    if (left + tw > card.width - 8) left = caixa.left - card.left + cx - tw - 14;
    tip.style.left = `${left}px`;
    tip.style.top = `${caixa.top - card.top + M.t + 8}px`;
  };
  const esconder = () => {
    atual = null;
    const cross = el.querySelector('#cross');
    if (cross) cross.setAttribute('visibility', 'hidden');
    tip.classList.add('hidden');
  };
  el.onpointermove = ev => {
    const r = el.getBoundingClientRect();
    const px = ev.clientX - r.left;
    if (px < M.l - passo / 2 || px > M.l + pw + passo / 2) { esconder(); return; }
    mostrar(Math.max(0, Math.min(n - 1, Math.round((px - M.l) / (passo || 1)))));
  };
  el.onpointerleave = esconder;
  el.onfocus = () => mostrar(atual ?? n - 1);
  el.onblur = esconder;
  el.onkeydown = ev => {
    if (ev.key === 'ArrowLeft' || ev.key === 'ArrowRight') {
      ev.preventDefault();
      mostrar(Math.max(0, Math.min(n - 1, (atual ?? n - 1) + (ev.key === 'ArrowRight' ? 1 : -1))));
    } else if (ev.key === 'Escape') esconder();
  };
}

// ---------------------------------------------------------------- Detalhe
// Os indicadores da Visão geral numa tabela. A Eli escolhe as colunas (lista à esquerda) e as
// linhas: as distribuidoras do mês (+ Total) ou os meses do recorte (sem total: somar meses
// contaria a mesma UC uma vez por mês). O Excel leva exatamente o que está na tela.
async function lerPreferencias() {
  if (state.prefsLidas) return;
  state.prefsLidas = true;
  let p = {};
  try {
    const r = await api().preferencias();
    if (r && r.ok && r.data) p = r.data;
  } catch (e) { console.warn('preferências:', e); }
  // coluna que saiu do catálogo some calada; seleção vazia volta aos principais
  const validas = new Set(ordemCatalogo());
  const cols = Array.isArray(p.detalhe_colunas) ? p.detalhe_colunas.filter(c => validas.has(c)) : [];
  state.detCols = new Set(cols.length ? cols : principais());
  if (MODOS_DET.some(m => m.id === p.detalhe_modo)) state.detModo = p.detalhe_modo;
  if (JANELAS.some(j => j.n === p.detalhe_janela)) state.detJanela = p.detalhe_janela;
  state.sortDet = sortPadraoDet();
}

let prefsTimer = null;
function salvarPreferencias() {
  clearTimeout(prefsTimer);
  prefsTimer = setTimeout(() => {
    api().salvar_preferencias({
      detalhe_colunas: colunasDet(), detalhe_modo: state.detModo, detalhe_janela: state.detJanela,
    }).then(r => { if (r && !r.ok) console.warn('preferências:', r.error); }).catch(e => console.warn(e));
  }, 500);
}

const sortPadraoDet = () => (state.detModo === 'mes' ? { key: 'MES', asc: false } : { key: 'DISTRIBUIDORA', asc: true });
const colunasDet = () => ordemCatalogo().filter(c => state.detCols.has(c));
const periodoTxt = () => (state.detJanela ? `últimos ${state.detJanela} meses` : 'desde o início da base');

function montarControlesDet() {
  const chip = (ativo, attr, rotulo) =>
    `<button class="chip${ativo ? ' active' : ''}" ${attr} aria-pressed="${ativo}">${esc(rotulo)}</button>`;
  $('chips-modo').innerHTML = MODOS_DET.map(m => chip(m.id === state.detModo, `data-modo="${m.id}"`, m.rotulo)).join('');
  $('chips-det-janela').innerHTML = JANELAS.map(j => chip(j.n === state.detJanela, `data-n="${j.n}"`, j.rotulo)).join('');
  const mensal = state.detModo === 'mes';
  $('chips-det-janela').classList.toggle('hidden', !mensal);
  $('det-periodo-rotulo').classList.toggle('hidden', !mensal);
}

// Reconstrói a lista (só ao abrir e ao buscar). Marcar/desmarcar usa sincronizarSeletorDet, que
// não recria os checkboxes: quem usa teclado não perde o foco a cada clique.
function montarSeletorDet() {
  const busca = normalizar(state.detBusca.trim());
  const html = state.catalogo.grupos.map(g => {
    const cols = colunasDoGrupo(g.id).filter(c => !busca || normalizar(`${COL(c).rotulo} ${g.titulo}`).includes(busca));
    if (!cols.length) return '';
    return `<fieldset class="sel-grupo"><legend><label class="sel-grupo-titulo">` +
      `<input type="checkbox" data-grupo="${g.id}" data-cols="${cols.join(',')}">${esc(g.titulo)}</label></legend>` +
      cols.map(c => {
        const m = COL(c);
        return `<label class="sel-item" title="${esc(m.ajuda)}"><input type="checkbox" value="${c}">` +
          `<span class="sel-rotulo">${esc(m.rotulo)}</span>` +
          (m.reservada ? '<span class="selo-breve">em breve</span>' : '') +
          `<span class="sel-un">${sufixo(m.unidade)}</span></label>`;
      }).join('') + `</fieldset>`;
  }).join('');
  $('det-lista').innerHTML = html || `<p class="seletor-vazio">Nenhum indicador com “${esc(state.detBusca.trim())}”.</p>`;
  sincronizarSeletorDet();
}

function sincronizarSeletorDet() {
  $('det-lista').querySelectorAll('input[value]').forEach(i => { i.checked = state.detCols.has(i.value); });
  $('det-lista').querySelectorAll('input[data-grupo]').forEach(i => {
    const cols = i.dataset.cols.split(',');
    const n = cols.filter(c => state.detCols.has(c)).length;
    i.checked = n === cols.length;
    i.indeterminate = n > 0 && n < cols.length;
  });
  $('det-conta').textContent = `${state.detCols.size} de ${ordemCatalogo().length} indicadores na tabela`;
}

function mudouColunasDet() {
  sincronizarSeletorDet();
  renderDetalhe();
  salvarPreferencias();
}

async function carregarDetalhe() {
  montarControlesDet();
  const modo = state.detModo, pedido = ++state.detPedido;
  const d = modo === 'distribuidora'
    ? await chamar(() => api().por_distribuidora(state.mes, state.tipo))
    : await chamar(() => api().mes_a_mes(distArgs(), state.mes, state.detJanela, state.tipo));
  if (!d || pedido !== state.detPedido) return;
  state.detDados = { modo, ...d };
  renderDetalhe();
}

function renderDetalhe() {
  const d = state.detDados;
  if (!d) return;
  const porDist = d.modo === 'distribuidora';
  const chave = porDist ? 'DISTRIBUIDORA' : 'MES';
  const cols = colunasDet();
  $('det-titulo').textContent = `Detalhe · ${porDist ? capital(mesExtenso(d.mes)) + (state.tipo ? ` · ${state.tipo}` : '') : recorteTxt()}`;
  $('det-sub').textContent = porDist
    ? `Uma linha por distribuidora em ${d.rotulo}, mais o Total com as regras da Visão geral (soma quantidades, ` +
      `R$ e kWh; recalcula os percentuais). Clique no cabeçalho para ordenar.`
    : `${recorteTxt()}, ${periodoTxt()} até ${mesInfo(state.mes).rotulo}. Sem linha de total: somar meses ` +
      `contaria a mesma UC uma vez por mês. Clique no cabeçalho para ordenar.`;
  $('btn-export-det').disabled = !cols.length;
  if (!cols.length) {
    $('tbl-det').innerHTML = `<tbody><tr><td class="vazio-sel">Marque pelo menos um indicador na lista ao lado.</td></tr></tbody>`;
    return;
  }
  // ordenado por uma coluna que acabou de ser desmarcada: volta ao padrão em vez de ordenar pelo invisível
  if (state.sortDet.key !== chave && !cols.includes(state.sortDet.key)) state.sortDet = sortPadraoDet();
  const { key, asc } = state.sortDet;
  const ind = k => (k === key ? `<span class="sort-ind">${asc ? '▲' : '▼'}</span>` : '');
  const rotulo = l => (porDist ? esc(l.DISTRIBUIDORA)
    : esc(l.ROTULO) + (l.SITUACAO !== 'passado' ? `<span class="tag ${l.SITUACAO.replace(' ', '-')}">${esc(l.SITUACAO)}</span>` : ''));
  const destaque = l => (porDist ? state.dists.includes(l.DISTRIBUIDORA) : l.MES === state.mes);
  const head = `<thead><tr><th data-sort="${chave}">${porDist ? 'Distribuidora' : 'Mês'}${ind(chave)}</th>` +
    cols.map(c => `<th class="num" data-sort="${c}" title="${esc(COL(c).ajuda)}">${esc(COL(c).rotulo)} ` +
      `<span class="th-un">${sufixo(COL(c).unidade)}</span>${ind(c)}</th>`).join('') + `</tr></thead>`;
  const body = ordenar(d.linhas, state.sortDet).map(l =>
    `<tr class="${destaque(l) ? 'selecionada' : ''}"><td>${rotulo(l)}</td>${cols.map(c => celula(c, l[c])).join('')}</tr>`).join('');
  const foot = porDist ? `<tfoot><tr><td>Total</td>${cols.map(c => celula(c, d.total[c])).join('')}</tr></tfoot>` : '';
  $('tbl-det').innerHTML = head + `<tbody>${body}</tbody>` + foot;
  $('tbl-det').querySelectorAll('th[data-sort]').forEach(th => th.onclick = () => {
    const k = th.dataset.sort;
    state.sortDet = { key: k, asc: state.sortDet.key === k ? !state.sortDet.asc : k === 'DISTRIBUIDORA' };
    renderDetalhe();
  });
}

// ---------------------------------------------------------------- exportação
// `comRegras` = false nas listas de ordens: as regras de total e de nulo × zero são dos indicadores.
function infoExport(extra = [], comRegras = true) {
  return [
    ['Exportado em', new Date().toLocaleString('pt-BR')],
    ['Base consultada no Snowflake em', dataHora(state.carregadoEm)],
    ['Fonte', state.fonte],
    ['Mês de referência', `${mesExtenso(state.mes)} (${mesInfo(state.mes).situacao})`],
    ['Tipo de pessoa', tipoTxt()],
    ...extra,
    ...(comRegras ? [
      ['Regra dos totais', 'Quantidade, R$ e kWh somam; percentuais e médias por fatura são recalculados a partir das somas (Σ ÷ Σ), não são média de % nem de médias.'],
      ['Nulo × zero', 'Vazio = a fonte não tem dado para o mês e a distribuidora; 0 = tem dado e nada caiu na condição.'],
    ] : []),
  ];
}
const sufixo = u => ({ pct: '%', brl: 'R$', brl_kwh: 'R$/kWh', kwh: 'kWh', qtd: 'qtd' }[u]);
const cabecalho = c => `${COL(c).rotulo} (${sufixo(COL(c).unidade)})`;

async function exportarDist() {
  const d = state.porDist;
  if (!d) return;
  const cols = Object.keys(state.catalogo.colunas);
  const linha = (nome, l) => {
    const o = { 'Mês de referência': d.rotulo, Distribuidora: nome };
    cols.forEach(c => { o[cabecalho(c)] = l[c]; });
    return o;
  };
  const linhas = [...d.linhas.map(l => linha(l.DISTRIBUIDORA, l)), linha('TOTAL', d.total)];
  await exportar(linhas, `monitor_faturas_${d.mes}_por_distribuidora${sufTipo()}.xlsx`,
    infoExport([['Linhas', `${d.linhas.length} distribuidoras + total`]]));
}

async function exportarEvol() {
  const e = state.evol;
  if (!e) return;
  const series = seriesEvol(e), meta = COL(e.coluna);
  const linhas = e.meses.map((m, i) => {
    const o = { 'Mês de referência': e.rotulos[i], 'Situação do mês': e.situacoes[i] };
    series.forEach(s => { o[`${s.nome} — ${meta.rotulo} (${sufixo(meta.unidade)})`] = s.valores[i]; });
    return o;
  });
  const janela = JANELAS.find(j => j.n === state.evolJanela);
  await exportar(linhas, `monitor_faturas_evolucao_${e.coluna.toLowerCase()}.xlsx`,
    infoExport([['Indicador', meta.rotulo], ['Distribuidora', recorteCompleto()], ['Período', janela ? janela.rotulo : '']]));
}

// Visão geral: um indicador por linha (todos os dos cards, secundários inclusive), com o mês
// anterior e a variação — o que o card mostra, sem arredondar para caber.
async function exportarGeral() {
  const p = state.painel;
  if (!p) return;
  const linhas = state.catalogo.grupos.flatMap(g => colunasDoGrupo(g.id).map(c => {
    const m = COL(c), v = p.variacao[c];
    return {
      Indicador: m.rotulo,
      Grupo: g.titulo,
      Unidade: sufixo(m.unidade),
      [p.rotulo]: p.valores[c],
      [p.rotulo_anterior]: p.anteriores ? p.anteriores[c] : null,
      'Variação (absoluta; p.p. nos %)': v ? v.abs : null,
      'Variação relativa (%)': v ? v.rel : null,
      Observação: m.reservada ? 'Reservada na view: ainda sem regra (em breve)' : '',
    };
  }));
  const extra = [['Distribuidora', recorteCompleto()], ['Comparação', `contra ${p.rotulo_anterior}`]];
  if (p.distribuidoras_sem_linha && p.distribuidoras_sem_linha.length) {
    extra.push(['Sem linha no mês (fora do total)', p.distribuidoras_sem_linha.join(', ')]);
  }
  if (p.situacao !== 'passado') {
    extra.push(['Atenção', `${p.rotulo} está ${p.situacao}: os números ainda vão mudar e a variação não diz se melhorou ou piorou.`]);
  }
  await exportar(linhas, `monitor_faturas_${p.mes}_${arquivoSeguro(recorteTxt())}_visao_geral.xlsx`, infoExport(extra));
}

async function exportarDetalhe() {
  const d = state.detDados, cols = colunasDet();
  if (!d || !cols.length) return;
  const porDist = d.modo === 'distribuidora';
  const linha = (base, l) => { cols.forEach(c => { base[cabecalho(c)] = l[c]; }); return base; };
  const linhas = ordenar(d.linhas, state.sortDet).map(l => (porDist
    ? linha({ 'Mês de referência': d.rotulo, Distribuidora: l.DISTRIBUIDORA }, l)
    : linha({ 'Mês de referência': l.ROTULO, 'Situação do mês': l.SITUACAO, Distribuidora: recorteCompleto() }, l)));
  if (porDist) linhas.push(linha({ 'Mês de referência': d.rotulo, Distribuidora: 'TOTAL' }, d.total));
  const nome = porDist
    ? `monitor_faturas_detalhe_${d.mes}_por_distribuidora${sufTipo()}.xlsx`
    : `monitor_faturas_detalhe_mes_a_mes_${arquivoSeguro(recorteTxt())}_ate_${state.mes}.xlsx`;
  await exportar(linhas, nome, infoExport([
    ['Linhas', porDist ? `Por distribuidora: ${d.linhas.length} distribuidoras + total`
                       : `Mês a mês: ${d.linhas.length} meses (${periodoTxt()}), sem total`],
    ['Distribuidora', porDist ? 'Todas (uma linha cada)' : recorteCompleto()],
    ['Indicadores', `${cols.length} de ${ordemCatalogo().length}: ${cols.map(c => COL(c).rotulo).join(', ')}`],
  ]));
}

const sufTipo = () => (state.tipo ? '_' + state.tipo.toLowerCase() : '');
const arquivoSeguro = s => normalizar(s).replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '');

// ---------------------------------------------------------------- copiar resumo (Teams)
// O texto é montado no backend (resumo.py) com as mesmas funções dos cards: texto e card não
// podem discordar. Mesmo mês e mesmo recorte de distribuidoras da tela.
async function copiarResumo() {
  const texto = await chamar(() => api().resumo_texto(state.mes, distArgs(), state.tipo));
  if (!texto) return;
  const ok = await copiarTexto(texto);
  toast(ok ? 'Resumo copiado: é só colar no Teams.' : 'Não deu para copiar o resumo.', ok ? '' : 'erro');
}

// Clipboard API com fallback (execCommand): no WebView a API nem sempre está liberada (igual ao NFF).
async function copiarTexto(txt) {
  try {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      await navigator.clipboard.writeText(txt);
      return true;
    }
  } catch (e) { /* cai no fallback */ }
  try {
    const ta = document.createElement('textarea');
    ta.value = txt;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    const ok = document.execCommand('copy');
    ta.remove();
    return ok;
  } catch (e) {
    return false;
  }
}

async function exportar(linhas, nome, info, colunasData) {
  const r = await chamar(() => api().exportar_excel(linhas, nome, info, colunasData || null));
  if (r && !r.cancelado) toast(`Exportado: ${r.caminho}`);
  return r;
}

// ---------------------------------------------------------------- listas por trás dos cards
// O número do card vem da view agregada; as ordens, de outra view, lida só neste clique (1ª vez; depois
// fica em cache até o Atualizar). Mesmo mês e mesmos filtros da tela. O backend confere o número de
// linhas com o do card, e a tela avisa quando não bate em vez de entregar uma lista que contradiz o card.
let listaOcupada = false;
async function exportarLista(id) {
  if (listaOcupada) return;
  listaOcupada = true;
  try {
    if (id === 'cadastro_divergente') await exportarCadastroDivergente();
  } finally {
    listaOcupada = false;
  }
}

async function exportarCadastroDivergente() {
  const d = await chamar(() => api().ordens_cadastro_divergente(state.mes, distArgs(), state.tipo), {
    overlay: true, msg: 'Lendo as ordens com cadastro divergente no Snowflake…',
  });
  if (!d) return;
  if (!d.qtd) { toast('Nenhuma ordem com cadastro divergente neste mês e recorte.'); return; }
  const situacao = mesInfo(state.mes).situacao;
  const extra = [
    ['Lista', 'Ordens de pagamento do SIGMA com status "cadastro divergente", uma por linha: as que o card "Cadastro divergente" conta.'],
    ['Distribuidora', recorteCompleto()],
    ['Ordens na lista', d.qtd],
    ['Valor total das ordens (R$)', d.valor_total],
    ['Card "Cadastro divergente" na tela', d.card],
    ['Conferência', d.confere ? 'A lista fecha com o card.' : `ATENÇÃO: ${d.aviso}`],
    ['Lista consultada no Snowflake em', dataHora(d.lista_em)],
    ['Fonte da lista', d.fonte],
    ['UC (SIGMA) e UC consolidada', 'A UC (SIGMA) é o código para procurar a ordem no SIGMA. A consolidada é a numeração do Fattureweb, outro número na maioria das ordens.'],
    ['Motivo da divergência', 'Texto que o SIGMA registra; pode juntar mais de um erro, separados por vírgula.'],
    ['Privacidade', 'A lista não traz o nome do titular nem quem aprovou ou cancelou a ordem.'],
  ];
  if (situacao !== 'passado') {
    extra.push(['Atenção', `${d.rotulo} está ${situacao}: ordens podem entrar ou sair da lista até o mês fechar.`]);
  }
  const nome = `monitor_faturas_cadastro_divergente_${d.mes}_${arquivoSeguro(recorteTxt())}.xlsx`;
  const r = await exportar(d.linhas, nome, infoExport(extra, false), d.colunas_data);
  if (r && !r.cancelado && !d.confere) toast(`Exportado, mas ${d.aviso}`, 'erro');
}

// ---------------------------------------------------------------- eventos e início
function irPara(view) {
  state.view = view;
  renderView();
}

function ligarEventos() {
  document.querySelectorAll('[data-icone]').forEach(s => { s.innerHTML = icone(s.dataset.icone); });
  document.querySelectorAll('.nav-btn').forEach(b => b.onclick = () => irPara(b.dataset.view));
  $('btn-refresh').onclick = () => carregarBase(true);
  $('sel-mes').onchange = ev => { state.mes = ev.target.value; renderView(); };
  // tipo de pessoa: vale em todas as telas e recalcula na hora (recorte em memória)
  $('chips-tipo').onclick = ev => {
    const b = ev.target.closest('.chip');
    if (!b || b.dataset.tipo === state.tipo) return;
    state.tipo = b.dataset.tipo;
    montarTipo();
    renderView();
  };
  // filtro de distribuidoras (seleção múltipla)
  $('btn-dist').onclick = () => (state.distRascunho ? fecharDist(true) : abrirDist());
  $('dist-busca').oninput = montarListaDist;
  $('dist-busca').onkeydown = ev => { if (ev.key === 'Enter') { ev.preventDefault(); fecharDist(true); } };
  $('dist-lista').onchange = ev => {
    const i = ev.target;
    if (!i.value) return;
    if (i.checked) state.distRascunho.add(i.value); else state.distRascunho.delete(i.value);
    contarDist();
  };
  $('dist-lista').onclick = ev => {
    const b = ev.target.closest('[data-so]');
    if (!b) return;
    state.distRascunho = new Set([b.dataset.so]);
    fecharDist(true);
  };
  $('dist-todas').onclick = () => { state.distRascunho.clear(); montarListaDist(); };
  $('dist-aplicar').onclick = () => fecharDist(true);
  $('dist-cancelar').onclick = () => fecharDist(false);
  document.addEventListener('pointerdown', ev => {
    if (state.distRascunho && !$('dist-multi').contains(ev.target)) fecharDist(true);
  });
  document.addEventListener('keydown', ev => {
    if (ev.key === 'Escape' && state.distRascunho) { fecharDist(false); $('btn-dist').focus(); }
  });
  $('btn-copiar-resumo').onclick = copiarResumo;
  $('sel-indicador').onchange = ev => { state.evolCol = ev.target.value; carregarEvol(); };
  $('chips-janela').onclick = ev => {
    const b = ev.target.closest('.chip');
    if (!b) return;
    state.evolJanela = +b.dataset.n;
    $('chips-janela').querySelectorAll('.chip').forEach(c => c.classList.toggle('active', c === b));
    carregarEvol();
  };
  $('btn-export-dist').onclick = exportarDist;
  $('btn-export-evol').onclick = exportarEvol;
  $('btn-export-geral').onclick = exportarGeral;
  $('btn-export-det').onclick = exportarDetalhe;
  // Detalhe
  $('chips-modo').onclick = ev => {
    const b = ev.target.closest('.chip');
    if (!b || b.dataset.modo === state.detModo) return;
    state.detModo = b.dataset.modo;
    state.sortDet = sortPadraoDet();
    salvarPreferencias();
    renderView();   // também liga/desliga o filtro de distribuidora
  };
  $('chips-det-janela').onclick = ev => {
    const b = ev.target.closest('.chip');
    if (!b) return;
    state.detJanela = +b.dataset.n;
    salvarPreferencias();
    carregarDetalhe();
  };
  $('det-busca').oninput = ev => { state.detBusca = ev.target.value; montarSeletorDet(); };
  $('det-lista').onchange = ev => {
    const i = ev.target;
    const marcar = c => (i.checked ? state.detCols.add(c) : state.detCols.delete(c));
    if (i.dataset.grupo) i.dataset.cols.split(',').forEach(marcar);   // o grupo marca o que está visível
    else if (i.value) marcar(i.value);
    mudouColunasDet();
  };
  $('det-todos').onclick = () => {
    $('det-lista').querySelectorAll('input[value]').forEach(i => state.detCols.add(i.value));
    mudouColunasDet();
  };
  $('det-principais').onclick = () => { state.detCols = new Set(principais()); mudouColunasDet(); };
  $('det-limpar').onclick = () => { state.detCols.clear(); mudouColunasDet(); };
  // card -> evolução daquele indicador (clique ou Enter/Espaço)
  const abrirCard = t => {
    const tile = t.closest('.tile[data-col]');
    if (!tile) return;
    state.evolCol = tile.dataset.col;
    $('sel-indicador').value = state.evolCol;
    irPara('evolucao');
  };
  $('grupos').onclick = ev => {
    const baixar = ev.target.closest('.tile-baixar');
    if (baixar) { exportarLista(baixar.dataset.lista); return; }
    if (!ev.target.closest('.tile-info')) abrirCard(ev.target);
  };
  $('grupos').onkeydown = ev => {
    // Enter/Espaço no botão do card ativam o botão (clique nativo), não abrem a Evolução do card.
    if (ev.target.closest('.tile-baixar')) return;
    if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); abrirCard(ev.target); }
  };
  let redim = null;
  window.addEventListener('resize', () => {
    clearTimeout(redim);
    redim = setTimeout(() => { if (state.view === 'evolucao' && state.evol) renderEvol(); }, 150);
  });
}

function falhaFatal(onde, err) {
  console.error('[fatal]', onde, err);
  const box = document.createElement('div');
  box.className = 'erro-carga';
  box.style.marginBottom = '16px';
  box.textContent = `[${onde}] ${err && err.stack ? err.stack : err}`;
  $('main').prepend(box);
}
window.addEventListener('error', e => falhaFatal('window.error', e.error || e.message));
window.addEventListener('unhandledrejection', e => falhaFatal('unhandledrejection', e.reason));

// O pywebview pode disparar 'pywebviewready' ANTES deste script registrar o listener: checa se a
// API já existe e, se nada aparecer em 8 s, mostra erro em vez de tela em branco (igual ao NFF).
let iniciado = false;
function tentarIniciar() {
  if (iniciado || !(window.pywebview && window.pywebview.api)) return;
  iniciado = true;
  ligarEventos();
  carregarBase(false);
}
window.addEventListener('pywebviewready', tentarIniciar);
document.addEventListener('DOMContentLoaded', tentarIniciar);
tentarIniciar();
setTimeout(() => {
  if (!iniciado) falhaFatal('init', 'window.pywebview.api não ficou disponível em 8 s. Veja o terminal onde rodou `python main.py`.');
}, 8000);
