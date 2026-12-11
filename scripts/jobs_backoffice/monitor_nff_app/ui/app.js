const api = () => window.pywebview.api;

const state = {
  faturas: [],
  faturasFiltradas: [],
  nffs: [],
  nffsFiltradas: [],
  sortKey: null,
  sortAsc: true,
  quickFilter: 'all',
  lastUpdateTs: null,
  // quando o Snowflake recebeu o FattureWeb pela última vez (ISO, BRT) — ver monitor.ULTIMA_CARGA_FW
  lastLoadFw: null,
  // seletor de mês (recorte por data de apresentação). Default = mês corrente.
  mesSelecionado: null,
  mesesDisponiveis: [],
  // Faturas Parceiro: lista da planilha de contratos + seu próprio seletor de
  // mês (fechamento), independente do das Faturas Usinas (recorte diferente).
  parceiros: [],
  parceirosFiltrados: [],
  parceirosQuickFilter: 'all',
  mesParceiroSelecionado: null,
  mesesParceiro: [],
  // Histórico: a busca por termo acontece no backend (SQL, indexado); o filtro
  // de campo é local, por cima do que voltou.
  historico: [],
  historicoFiltrado: [],
  // Total de linhas no log, independente do corte da consulta (ver hist-count).
  historicoTotal: 0,
  // Em aberto: vencidas / a vencer de TODOS os meses da janela (a aba Faturas é por mês de
  // chegada). A janela vale também para os cards de vencidas do Dashboard.
  emAberto: [],
  emAbertoFiltradas: [],
  emAbertoMeses: 3,
  emAbertoChip: 'all',
  // "O que mudou desde a última abertura": resposta de resumo_mudancas (faixa do Dashboard).
  // historicoDesde recorta o Histórico a partir desse instante quando se chega por um link da
  // faixa; histPreservarDesde diz à próxima troca de view que o recorte foi pedido (e não é resto).
  mudancas: null,
  historicoDesde: null,
  histPreservarDesde: false,
  // Anotações por fatura (compartilhadas pelo SharePoint — ver anotacoes.py). `anotacoes` é
  // 'ACRONIMO|AAAA-MM' -> [notas, da mais antiga à mais nova]; anotStatus vem do último sync.
  anotacoes: {},
  anotStatus: { pendentes: 0, avisos: [], sincronizado_em: null },
  anotCarregadas: false,
  anotSincronizando: false,
  obsAberta: null,        // { acr, mes } da fatura cujo modal está aberto
  obsConfirmar: null      // evento_id aguardando "excluir mesmo?"
};

const MESES_NOMES = ['Janeiro', 'Fevereiro', 'Março', 'Abril', 'Maio', 'Junho',
  'Julho', 'Agosto', 'Setembro', 'Outubro', 'Novembro', 'Dezembro'];

// --- ícones de traço (24×24), os mesmos do monitor de faturas + os que só este app usa ---
// No lugar dos emojis: emoji colorido muda de desenho entre máquinas e brigava com a paleta.
const ICONES = {
  doc: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="M9 13h6M9 17h4"/>',
  'doc-check': '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="m9 14.5 2 2 4-4"/>',
  'doc-x': '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/><path d="M14 3v5h5"/><path d="m10 12.5 4 4M14 12.5l-4 4"/>',
  ticket: '<path d="M3 7h18v3.5a1.5 1.5 0 0 0 0 3V17H3v-3.5a1.5 1.5 0 0 0 0-3z"/><path d="M14 7v2M14 11v2M14 15v2"/>',
  nota: '<rect x="2.5" y="6" width="19" height="12" rx="2"/><circle cx="12" cy="12" r="2.5"/><path d="M6 12h.01M18 12h.01"/>',
  'cal-x': '<rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/><path d="m10 13.5 4 4M14 13.5l-4 4"/>',
  'cal-alerta': '<rect x="3.5" y="5" width="17" height="15" rx="2"/><path d="M3.5 10h17M8 3v4M16 3v4"/><path d="M12 13v3M12 18.3h.01"/>',
  ampulheta: '<path d="M6.5 3h11M6.5 21h11"/><path d="M7.5 3v3.5L12 12l4.5-5.5V3"/><path d="M7.5 21v-3.5L12 12l4.5 5.5V21"/>',
  alerta: '<path d="M10.3 4.2 2.6 17.5a2 2 0 0 0 1.7 3h15.4a2 2 0 0 0 1.7-3L13.7 4.2a2 2 0 0 0-3.4 0z"/><path d="M12 9.5v4M12 17h.01"/>',
  inbox: '<path d="M3 13h5l1.5 2.5h5L16 13h5"/><path d="M5.5 5.5h13L21 13v5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-5z"/>',
  raio: '<path d="M13 2.5 4.5 13.5H11l-1 8 8.5-11H12z"/>',
  'raio-off': '<path d="M13 2.5 4.5 13.5H11l-1 8 8.5-11H12z"/><path d="m3.5 3.5 17 17"/>',
  check: '<circle cx="12" cy="12" r="9"/><path d="m8 12.5 2.8 2.8L16.5 9"/>',
  relogio: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
  sol: '<circle cx="12" cy="12" r="4"/><path d="M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M5.3 18.7l1.4-1.4M17.3 6.7l1.4-1.4"/>',
  menos: '<circle cx="12" cy="12" r="9"/><path d="M8 12h8"/>',
  banco: '<ellipse cx="12" cy="5.5" rx="7.5" ry="2.5"/><path d="M4.5 5.5v13c0 1.4 3.4 2.5 7.5 2.5s7.5-1.1 7.5-2.5v-13"/><path d="M4.5 12c0 1.4 3.4 2.5 7.5 2.5s7.5-1.1 7.5-2.5"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5.5M12 7.5h.01"/>',
  grade: '<rect x="3.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.5"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.5"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.5"/>',
  tabela: '<rect x="3.5" y="4" width="17" height="16" rx="2"/><path d="M3.5 9.5h17M3.5 14.5h17M9.5 9.5V20"/>',
  parceiro: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20v-1a5 5 0 0 1 5-5h3a5 5 0 0 1 5 5v1"/><path d="M16 4.6a3.5 3.5 0 0 1 0 6.8M18.5 14a5 5 0 0 1 3 4.6V20"/>',
  historico: '<path d="M3.5 12a8.5 8.5 0 1 0 2.6-6.1L3.5 8.5"/><path d="M3.5 3.5v5h5"/><path d="M12 7.5V12l3 2"/>',
  atualizar: '<path d="M20.5 12a8.5 8.5 0 1 1-2.6-6.1l2.6 2.6"/><path d="M20.5 3.5v5h-5"/>',
  baixar: '<path d="M12 3.5v11M7.5 10l4.5 4.5 4.5-4.5M4.5 20.5h15"/>',
  copiar: '<rect x="8.5" y="8.5" width="12" height="12" rx="2"/><path d="M15.5 8.5v-3a2 2 0 0 0-2-2h-8a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h3"/>',
  busca: '<circle cx="11" cy="11" r="6.5"/><path d="m20.5 20.5-4.9-4.9"/>',
  enviar: '<path d="M21 3 10.5 13.5"/><path d="M21 3 14.5 21l-4-7.5L3 9.5z"/>',
  salvar: '<path d="M5 3.5h11l3.5 3.5v12a1.5 1.5 0 0 1-1.5 1.5H5A1.5 1.5 0 0 1 3.5 19V5A1.5 1.5 0 0 1 5 3.5z"/><path d="M7.5 3.5v5h8v-5M7.5 20.5v-6h9v6"/>',
  pasta: '<path d="M3.5 7V5.5A1.5 1.5 0 0 1 5 4h4.5l2 2.5H19a1.5 1.5 0 0 1 1.5 1.5v10.5A1.5 1.5 0 0 1 19 20H5a1.5 1.5 0 0 1-1.5-1.5z"/>',
  play: '<path d="M7 4.5v15l12-7.5z"/>',
  anotacao: '<path d="M12 20.5h8.5"/><path d="M16.5 4a2.1 2.1 0 0 1 3 3L7.5 19l-4 1 1-4z"/>',
};
function icone(nome) {
  return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" ` +
         `stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONES[nome] || ''}</svg>`;
}
// ícone dentro de texto/célula (`cls`: ico-sm, ico-copiar)
const ico = (nome, cls = 'ico-sm') => `<span class="ico ${cls}">${icone(nome)}</span>`;

// --- cards (stat tiles) ---
// O número fica na cor do texto; o status vai no ícone tingido + rótulo, nunca só na cor (o vermelho
// antigo no número reprovava em contraste). O tom só acende com valor > 0: card zerado não chama
// atenção. `attrs` são os data-* que o clique lê; `ajuda` é o texto do ⓘ (a regra do número);
// `medidor` (0–100) desenha a barra; `serie` (ver serieDe) liga o rodapé com variação + minilinha.
function tileHTML(c) {
  const tom = c.tom && c.value > 0 ? c.tom : 'neutro';
  const medidor = c.medidor == null ? '' :
    `<div class="medidor" role="meter" aria-label="${esc(c.medidorRotulo || c.label)}" aria-valuemin="0" ` +
    `aria-valuemax="100" aria-valuenow="${Math.round(c.medidor)}"><span style="width:${Math.max(0, Math.min(100, c.medidor))}%"></span></div>`;
  const rodape = c.serie ? `<div class="tile-rodape">${deltaHTML(c.serie)}${sparkSVG(c.serie)}</div>` : '';
  return `<div class="tile" role="button" tabindex="0" ${c.attrs || ''} title="${esc(c.dica || 'Ver estas faturas na lista')}">` +
    `<div class="tile-topo"><span class="tile-icone tom-${tom}">${icone(c.icone)}</span>` +
    `<span class="tile-rotulo">${esc(c.label)}</span>` +
    (c.ajuda ? `<span class="tile-info" title="${esc(c.ajuda)}">${icone('info')}</span>` : '') + `</div>` +
    `<div class="tile-valor">${Number(c.value ?? 0).toLocaleString('pt-BR')}</div>${medidor}` +
    `<div class="tile-sub">${c.sub ? esc(c.sub) : ''}</div>${rodape}</div>`;
}
const pctDe = (parte, todo) => todo ? Math.round(100 * parte / todo) : null;

// --- série dos cards: variação contra o mês anterior + minilinha (api.serie_dashboard) ---
const MESES_ABREV = ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'];
const rotuloCurto = m => `${MESES_ABREV[m.mes - 1]}/${String(m.ano).slice(2)}`;

// Uma coluna de resumo.contar_mes ao longo dos meses: { valores, rotulos, situacao }. O último ponto é
// o mês escolhido (o mesmo número do card). Mês fora da base = null: buraco, não zero.
function serieDe(serie, col) {
  if (!serie) return null;
  return {
    valores: serie.contagens.map(c => (c ? c[col] : null)),
    rotulos: serie.meses.map(rotuloCurto),
    situacao: serie.situacao,
  };
}

// Variação contra o mês anterior: seta + diferença absoluta (contagem pequena: 3 -> 6 em % é ruído).
// Sem verde/vermelho de propósito: os status são medidos contra hoje, então o mês mais velho sempre
// teve mais tempo para a fatura chegar e ser paga — "melhorou/piorou" seria o efeito do tempo.
function deltaHTML(s) {
  const n = s.valores.length;
  const atual = s.valores[n - 1], ant = n > 1 ? s.valores[n - 2] : null;
  const rotAtual = s.rotulos[n - 1], rotAnt = s.rotulos[n - 2] || 'mês anterior';
  const antCurto = rotAnt.split('/')[0];
  if (atual == null || ant == null) {
    return `<span class="delta sem" title="Sem ${esc(rotAnt)} na base para comparar">sem comparação</span>`;
  }
  const aviso = s.situacao === 'passado' ? '' : ` · ${rotAtual} ainda não fechou: o número ainda muda`;
  const titulo = `${rotAtual}: ${atual} · ${rotAnt}: ${ant}${aviso}`;
  const dif = atual - ant;
  if (dif === 0) return `<span class="delta" title="${esc(titulo)}">= <span class="vs">igual a ${esc(antCurto)}</span></span>`;
  return `<span class="delta" title="${esc(titulo)}">${dif > 0 ? '▲' : '▼'} ${Math.abs(dif).toLocaleString('pt-BR')} ` +
         `<span class="vs">vs ${esc(antCurto)}</span></span>`;
}

// Minilinha: linha no cinza de apoio, o mês escolhido em destaque (o desenho do monitor de faturas,
// mais estreito: o card aqui tem 190px). Hover em cada mês mostra o valor dele.
function sparkSVG(s) {
  const W = 84, H = 30, P = 4, n = s.valores.length;
  const nums = s.valores.filter(v => v != null);
  if (nums.length < 2) return `<svg class="spark" width="${W}" height="${H}" aria-hidden="true"></svg>`;
  let lo = Math.min(...nums), hi = Math.max(...nums);
  if (lo === hi) { lo -= 1; hi += 1; }
  const x = i => P + i * (W - 2 * P) / (n - 1);
  const y = v => H - P - (v - lo) * (H - 2 * P) / (hi - lo);
  let d = '', caneta = false;
  s.valores.forEach((v, i) => {
    if (v == null) { caneta = false; return; }
    d += `${caneta ? 'L' : 'M'}${x(i).toFixed(1)} ${y(v).toFixed(1)}`;
    caneta = true;
  });
  const ult = s.valores[n - 1];
  const ponto = ult != null
    ? `<circle cx="${x(n - 1).toFixed(1)}" cy="${y(ult).toFixed(1)}" r="3.5" fill="var(--serie-destaque)" stroke="var(--panel)" stroke-width="2"/>`
    : '';
  const passo = (W - 2 * P) / (n - 1);
  const alvos = s.valores.map((v, i) =>
    `<rect x="${(x(i) - passo / 2).toFixed(1)}" y="0" width="${passo.toFixed(1)}" height="${H}" fill="transparent">` +
    `<title>${esc(s.rotulos[i])}: ${v == null ? 'sem dado' : v.toLocaleString('pt-BR')}</title></rect>`).join('');
  return `<svg class="spark" width="${W}" height="${H}" viewBox="0 0 ${W} ${H}" role="img" aria-label="Últimos ${n} meses">` +
    `<path d="${d}" fill="none" stroke="var(--serie-referencia)" stroke-width="1.5" stroke-linejoin="round" stroke-linecap="round"/>` +
    `${ponto}${alvos}</svg>`;
}

function mesLabel(m) { return `${MESES_NOMES[m.mes - 1]}/${m.ano}`; }
function mesKey(m) { return `${m.ano}-${m.mes}`; }

function mesAtualValor() {
  const d = new Date();
  return { ano: d.getFullYear(), mes: d.getMonth() + 1 };
}

// mês efetivo pras chamadas da API (default = corrente)
function mesArgs() { return state.mesSelecionado || mesAtualValor(); }

// Filtros rápidos das faturas. Cada `pred` é a MESMA regra do card homônimo do
// dashboard (ver resumo_dashboard em api.py) — os cards são atalhos pra cá, então
// card e chip têm que contar igual. Ao mexer num, mexa no outro.
const FATURA_CHIPS = [
  { key: 'all',       label: 'Todas',      pred: () => true },
  { key: 'chegou',    label: 'Chegou',     pred: f => f.Status === 'Chegou' },
  { key: 'chegou_atr',label: 'Chegou atrasada', pred: f => f.Status === 'Chegou atrasada' },
  { key: 'atrasadas', label: 'Atrasadas',  pred: f => f.Status === 'Atrasada' },
  { key: 'vence3',    label: 'Chega ≤3d',  pred: f => f.Status === 'Pendente' && f['Dias Restantes'] != null && f['Dias Restantes'] <= 3 },
  { key: 'pagas',     label: 'Pagas',      pred: f => (f.Status === 'Chegou' || f.Status === 'Chegou atrasada') && !!f.Pago },
  { key: 'pagar',     label: 'A pagar',    pred: f => (f.Status === 'Chegou' || f.Status === 'Chegou atrasada') && !f.Pago && !f['Fatura Zerada'] && !f['NFF Cancelada'] },
  { key: 'zeradas',   label: 'Zeradas',    pred: f => (f.Status === 'Chegou' || f.Status === 'Chegou atrasada') && !f.Pago && !!f['Fatura Zerada'] },
  // Vencimento da fatura (prazo da distribuidora) já passou e ela não foi paga. Não confundir com
  // 'Atrasadas' (fatura que nem CHEGOU na Data Esperada) nem com 'Chega ≤3d' (também pela chegada).
  { key: 'vencidas',  label: 'Vencidas',   pred: f => f['Situação Prazo'] === 'Vencida' },
  // Não paga e vence em até 2 dias (monitor.DIAS_ALERTA_PRAZO) — o selo âmbar da coluna Prazo.
  { key: 'vence_logo',label: 'Vence ≤2d',  pred: f => !!f['Vence Logo'] },
  { key: 'canceladas',label: 'NFF cancelada', pred: f => (f.Status === 'Chegou' || f.Status === 'Chegou atrasada') && !f.Pago && !f['Fatura Zerada'] && !!f['NFF Cancelada'] },
  // Faturas que já têm anotação (sem card correspondente no dashboard)
  { key: 'obs',       label: 'Com obs',    pred: f => notasDe(f).length > 0 }
];

// --- anotações: chave e texto ---
// Texto de anotação é digitado por pessoas: vai SEMPRE por `esc` (definido mais abaixo, junto do
// Quick Invoices) antes de entrar em innerHTML.
const pad2 = n => String(n).padStart(2, '0');
// Mês do painel ('AAAA-MM') de uma linha: Em aberto traz `Mês Painel`; a aba Faturas é o mês do seletor.
function mesPainelDe(row) {
  if (row['Mês Painel']) return row['Mês Painel'];
  const m = mesArgs();
  return `${m.ano}-${pad2(m.mes)}`;
}
const obsKey = (acr, mes) => `${acr}|${mes}`;
function notasDe(row) { return state.anotacoes[obsKey(row.ACRONIMO, mesPainelDe(row))] || []; }
const truncar = (t, n) => { const s = String(t).replace(/\s+/g, ' ').trim(); return s.length > n ? s.slice(0, n - 1) + '…' : s; };
// 'AAAA-MM-DDTHH:MM:SS...' -> 'dd/mm hh:mm'
function dataHoraCurta(iso) {
  const d = new Date(iso);
  return isNaN(d) ? '' : `${pad2(d.getDate())}/${pad2(d.getMonth() + 1)} ${pad2(d.getHours())}:${pad2(d.getMinutes())}`;
}
// Todas as anotações da linha numa célula só, para o Excel
function obsParaExcel(row) {
  return notasDe(row).map(n => `${n.autor} (${dataHoraCurta(n.criado_em)}): ${n.texto}`).join(' | ');
}

// Coluna Obs: "＋" quando não há anotação; senão contagem + prévia da última (relógio = ainda só neste PC)
const OBS_COL = {
  key: 'Obs', label: 'Obs',
  sortValue: row => notasDe(row).length,
  render: (v, row) => {
    const notas = notasDe(row);
    const attrs = `data-obs-acr="${esc(row.ACRONIMO)}" data-obs-mes="${esc(mesPainelDe(row))}"`;
    if (!notas.length) return `<span class="obs-add" ${attrs} title="Anotar">＋</span>`;
    const ult = notas[notas.length - 1];
    const pend = notas.some(n => n.pendente)
      ? ` <span title="Ainda só neste PC: sobe ao SharePoint no próximo sincronismo">${ico('relogio')}</span>` : '';
    return `<span class="obs-nota" ${attrs} title="${esc(ult.autor + ': ' + ult.texto)}">` +
           `${ico('anotacao')} ${notas.length} · ${esc(truncar(ult.texto, 28))}${pend}</span>`;
  }
};

// --- helpers ---
function toast(msg, type = '') {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.className = 'show ' + type;
  setTimeout(() => t.className = '', 5000);
}

function showFatalError(where, err) {
  console.error('[fatal]', where, err);
  const main = document.querySelector('main');
  if (!main) return;
  const box = document.createElement('div');
  box.style.cssText = 'background:var(--panel);color:var(--text-2);border:1px solid var(--border);border-left:4px solid var(--danger);' +
    'padding:16px;border-radius:8px;margin:16px 0;font-family:Consolas,monospace;white-space:pre-wrap;font-size:12px;';
  box.textContent = `[${where}] ${err && err.stack ? err.stack : err}`;
  main.prepend(box);
}

function showLoading(show) {
  document.getElementById('loading').classList.toggle('hidden', !show);
}

// Copia texto pro clipboard com fallback (execCommand) caso a Clipboard API
// não esteja disponível no webview.
async function copyText(txt) {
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
    document.body.removeChild(ta);
    return ok;
  } catch (e) {
    return false;
  }
}

// célula clicável que copia seu valor
function copyCell(v) {
  if (v == null || v === '') return '—';
  const safe = String(v).replace(/"/g, '&quot;');
  return `<span class="copyable" data-copy="${safe}" title="Clique para copiar">${v}${ico('copiar', 'ico-copiar')}</span>`;
}

async function call(fn) {
  showLoading(true);
  try {
    const r = await fn();
    if (!r) {
      console.error('Retorno null/undefined da API');
      toast('Erro: sem resposta da API', 'error');
      return null;
    }
    if (!r.ok) {
      console.error('Erro API:', r.error);
      toast('Erro: ' + r.error, 'error');
      return null;
    }
    return r.data;
  } catch (e) {
    console.error('Exception:', e);
    toast('Exception: ' + e.message, 'error');
    return null;
  } finally {
    showLoading(false);
  }
}

function renderTable(elId, data, columns, rowClassFn) {
  const tbl = document.getElementById(elId);
  if (!data || data.length === 0) {
    tbl.innerHTML = '<tbody><tr><td style="padding:32px;text-align:center;color:var(--muted)">Sem dados</td></tr></tbody>';
    return;
  }
  const thead = '<thead><tr>' + columns.map(c =>
    `<th data-key="${c.key}">${c.label}${state.sortKey === c.key ? (state.sortAsc ? ' ▲' : ' ▼') : ''}</th>`
  ).join('') + '</tr></thead>';

  const tbody = '<tbody>' + data.map(row => {
    const cls = rowClassFn ? rowClassFn(row) : '';
    return `<tr class="${cls}">` + columns.map(c => {
      const v = row[c.key];
      if (c.render) return `<td>${c.render(v, row)}</td>`;
      return `<td>${v == null ? '—' : v}</td>`;
    }).join('') + '</tr>';
  }).join('') + '</tbody>';

  tbl.innerHTML = thead + tbody;

  tbl.querySelectorAll('th').forEach((th, i) => {
    th.onclick = () => {
      const k = th.dataset.key;
      if (state.sortKey === k) state.sortAsc = !state.sortAsc;
      else { state.sortKey = k; state.sortAsc = true; }
      // sortValue: p/ colunas onde o texto exibido distingue mais estados que o valor
      // bruto do campo (ex.: "Pago" é sempre false p/ "A pagar" e "—", mas a UI mostra
      // dois textos diferentes) — sem isso ordenar não separa esses grupos.
      const col = columns[i];
      const getVal = col.sortValue ? (row => col.sortValue(row)) : (row => row[k]);
      const sorted = [...data].sort((a, b) => {
        const va = getVal(a), vb = getVal(b);
        if (va == null) return 1;
        if (vb == null) return -1;
        if (va < vb) return state.sortAsc ? -1 : 1;
        if (va > vb) return state.sortAsc ? 1 : -1;
        return 0;
      });
      renderTable(elId, sorted, columns, rowClassFn);
    };
  });
}

// --- views ---
function faturaCols() {
  return [
    { key: 'Projeto', label: 'Projeto' },
    { key: 'ACRONIMO', label: 'Acrônimo' },
    { key: 'Distribuidora', label: 'Distribuidora' },
    { key: 'Forma Recebimento', label: 'Forma' },
    { key: 'Data Esperada', label: 'Data Esperada' },
    { key: 'Data Chegada', label: 'Data Chegada' },
    // A aba é por mês de CHEGADA, então a competência é o que identifica QUAL fatura é
    // esta linha — e é comparando competência entre meses que se enxerga uma pulada.
    { key: 'Competência', label: 'Compet.', render: v => v || '—' },
    { key: 'Dias Restantes', label: 'Dias Rest.' },
    { key: 'Fatura ID', label: 'Fatura ID', render: v => copyCell(v) },
    // Código de barras da NOTA, só dígitos (47 boleto / 48 arrecadação), pronto pra colar no banco.
    // A view já resolve a via: o da exibida ou, se ela não traz, o da via mais recente da mesma nota.
    // Fica vazio quando nenhuma via da nota tem (~1,4% das notas do painel).
    { key: 'Código de Barras', label: 'Código de Barras', render: v => copyCell(v) },
    { key: 'Total Fatura', label: 'Total Fatura', render: v => v == null ? '—' : v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' }) },
    // Valor que o Oracle tem pra MESMA nota. "Pago" vem do Oracle e "Total Fatura" do
    // FattureWeb, então quando os dois não batem o painel dava a entender que o total do FW
    // foi quitado (NFF 047744547: 19.142,04 no FW, 7.525,59 no Oracle). Divergência
    // marcada em vermelho com a diferença no tooltip.
    { key: 'Valor Oracle', label: 'Valor Oracle', render: (v, row) => {
        if (v == null) return '—';
        const fmt = v.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
        const dif = row['Divergência Valor'];
        // tolerância de 1 centavo: arredondamento das duas pontas não é divergência
        if (dif == null || Math.abs(dif) < 0.01) return fmt;
        const difFmt = dif.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
        return `<span class="valor-divergente" title="FattureWeb e Oracle não batem — diferença de ${difFmt} (FW menos Oracle)">${fmt} ⚠</span>`;
      }
    },
    { key: 'NFF', label: 'NFF', render: (v, row) => {
        // Chegou mais de uma fatura no mês pra esta usina. O painel é uma linha por
        // projeto, então a marca aqui é o que impede a 2ª de ficar invisível.
        const extras = row['NFF Adicionais'];
        if (!extras) return copyCell(v);
        const total = row['Faturas no Mês'];
        const safe = String(extras).replace(/"/g, '&quot;');
        return `${copyCell(v)} <span class="badge" title="${total} faturas chegaram neste mês para esta usina. Também: ${safe}">+${total - 1}</span>`;
      }
    },
    { key: 'UC', label: 'UC', render: v => copyCell(v) },
    { key: 'Status', label: 'Status', render: v => `<span class="status status-${(v||'').toLowerCase().replace(/\s+/g,'-')}">${v}</span>` },
    // Vencimento impresso na fatura (FattureWeb). Vermelho só quando JÁ passou e não foi paga;
    // pago ou dentro do prazo fica na cor normal. Vencimento em sáb/dom vale até a segunda.
    { key: 'Vencimento', label: 'Vencimento',
      sortValue: row => dataISO(row.Vencimento),
      render: (v, row) => {
        if (!v) return '—';
        const dica = row['Prazo Pagamento'] && row['Prazo Pagamento'] !== v
          ? ` title="Vencimento em fim de semana: vale até ${row['Prazo Pagamento']}"` : '';
        return row['Situação Prazo'] === 'Vencida'
          ? `<span class="venc-vencida"${dica}>${v}</span>` : `<span${dica}>${v}</span>`;
      }
    },
    { key: 'Situação Prazo', label: 'Prazo',
      sortValue: row => SITUACAO_ORDEM[row['Situação Prazo']] ?? 9,
      render: (v, row) => {
        if (!v) return `<span class="status status-neutro">—</span>`;
        const d = row['Dias Prazo'];
        const dias = n => `${Math.abs(n)} dia${Math.abs(n) === 1 ? '' : 's'}`;
        const dica = {
          'Vencida': d == null ? 'Prazo vencido e sem pagamento' : `Vencida há ${dias(d)} sem pagamento`,
          'Em dia': d == null ? 'Dentro do prazo' : (d === 0 ? 'Vence hoje' : `Vence em ${dias(d)}`),
          'Paga no prazo': d == null ? 'Paga dentro do prazo' : `Paga ${dias(d)} antes do prazo`,
          'Paga com atraso': d == null ? 'Paga depois do prazo' : `Paga ${dias(d)} depois do prazo`,
          'Paga': 'Paga, mas sem data de pagamento para comparar com o prazo',
        }[v] || '';
        // "Em dia" que vence em até 2 dias: âmbar, pra dar tempo de pagar antes de virar vermelho
        const cls = row['Vence Logo'] ? 'nao-pago' : v.toLowerCase().replace(/\s+/g, '-');
        return `<span class="status status-${cls}" title="${dica}">${v}</span>`;
      }
    },
    { key: 'Pago', label: 'Pago',
      // valor bruto é sempre false p/ "A pagar", "Zerada" e "—" (só distingue quem chegou);
      // o texto exibido é que separa os quatro estados, então o sort usa essa mesma régua.
      sortValue: row => {
        if (row.Pago) return 3;
        if (row['Fatura Zerada'] || row['NFF Cancelada']) return 2;
        const chegou = row.Status === 'Chegou' || row.Status === 'Chegou atrasada';
        return chegou ? 1 : 0;
      },
      render: (v, row) => {
        if (v) {
          // 3ª fonte de pagamento (status da parcela no Oracle): não há data real de
          // pagamento, só o instante em que o Oracle virou o status — sinaliza com ≈ pra
          // ninguém tratar isso como data de liquidação.
          const aprox = row['Fonte Pagamento'] === 'ORACLE_INSTALLMENT';
          const data = row['Data Pagamento'] || '';
          const title = aprox
            ? 'Pago confirmado pela parcela do Oracle (sem registro em AP_PAYMENTS) — data aproximada'
            : 'Pago';
          return `<span class="status status-pago" title="${title}">✓ ${aprox ? '≈ ' : ''}${data}</span>`;
        }
        // Total Fatura = 0 no FattureWeb: não há o que pagar, não é pendência
        if (row['Fatura Zerada']) {
          return `<span class="status status-zerada" title="Fatura de valor zero — não há pagamento">Zerada</span>`;
        }
        // NFF cancelada no Oracle e sem versão válida da mesma competência (com versão válida,
        // o monitor já exibe a válida — ver marcar_substituidas em monitor.py)
        if (row['NFF Cancelada']) {
          return `<span class="status status-zerada" title="NFF cancelada no Oracle — não há pagamento a fazer por esta nota">Cancelada</span>`;
        }
        // só mostra "a pagar" pra faturas que já chegaram; senão fica neutro
        const chegou = row.Status === 'Chegou' || row.Status === 'Chegou atrasada';
        return chegou
          ? `<span class="status status-nao-pago">A pagar</span>`
          : `<span class="status status-neutro">—</span>`;
      }
    },
    // Geração da USINA no mês (usinas_geracao), a pedido da Neiva. Não é da nota: vem na nota que a
    // usinas_geracao escolheu para o par usina/mês e fica vazia em nota do suplemento. 'Mês Geração'
    // diz de que mês são os kWh (quase nunca é o mês de chegada desta aba).
    { key: 'Mês Geração', label: 'Mês Geração', sortValue: row => mesAnoISO(row['Mês Geração']),
      render: v => v || '—' },
    ...KWH_COLS.map(([key, label]) => ({ key, label, render: v => kwh(v) })),
    { key: 'Crédito Disponível (kWh)', label: 'Crédito Disponível (kWh)', render: (v, row) => {
        if (v == null) return '—';
        // Saldo da fonte que não se comporta como saldo corrente: o crédito foi calculado, mas
        // não é confiável. Marca com aviso (mesmo padrão do Valor Oracle divergente) em vez de
        // esconder o número.
        if (row['Saldo Inconsistente'] === true) {
          return `<span class="valor-divergente" title="O saldo acumulado da fonte não se comporta como saldo corrente neste mês (a variação do saldo supera a injeção): o crédito disponível pode não ser confiável">${kwh(v)} ⚠</span>`;
        }
        return kwh(v);
      }
    },
    OBS_COL
  ];
}

// kWh com separador BR e até 2 casas ('—' quando não há valor; zero é valor e aparece)
const kwh = v => v == null ? '—' : v.toLocaleString('pt-BR', { maximumFractionDigits: 2 });
// 'MM/AAAA' -> 'AAAA-MM' pra ordenar como data
const mesAnoISO = s => s ? s.split('/').reverse().join('-') : null;
// colunas de kWh da geração, na ordem da tela (o crédito é separado: leva o aviso de saldo)
const KWH_COLS = [
  ['Injetado Fatura (kWh)', 'Injetado Fatura (kWh)'],
  ['Consumo Usina Fatura (kWh)', 'Consumo Usina Fatura (kWh)'],
  ['Saldo Acumulado Fatura (kWh)', 'Saldo Acum. Fatura (kWh)'],
  ['Injetado Manual (kWh)', 'Injetado Manual (kWh)'],
  ['Consumo Usina Manual (kWh)', 'Consumo Usina Manual (kWh)'],
  ['Saldo Acumulado Manual (kWh)', 'Saldo Acum. Manual (kWh)'],
];

const brl = v => (v ?? 0).toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
// 'dd/mm/aaaa' -> 'aaaa-mm-dd' pra ordenar como data (a string BR ordena por dia, não por data)
const dataISO = s => s ? s.split('/').reverse().join('-') : null;
// Vencida primeiro: é o que o usuário quer ver ao ordenar por Prazo
const SITUACAO_ORDEM = { 'Vencida': 0, 'Em dia': 1, 'Paga com atraso': 2, 'Paga no prazo': 3, 'Paga': 4 };

function faturaRowClass(row) {
  if (row.Status === 'Atrasada' || row['Situação Prazo'] === 'Vencida') return 'row-danger';
  if (row.Status === 'Chegou atrasada') return 'row-warn';
  if (row.Status === 'Pendente' && row['Dias Restantes'] != null && row['Dias Restantes'] <= 3) return 'row-warn';
  return '';
}

// --- Faturas Parceiro ---
const PARCEIRO_CHIPS = [
  { key: 'all',     label: 'Todas',        pred: () => true },
  { key: 'chegou',  label: 'Chegou',       pred: p => !!p.Chegou },
  { key: 'pendente',label: 'Não chegou',   pred: p => !p.Chegou }
];

function parceiroCols() {
  return [
    { key: 'Parceiro', label: 'Parceiro' },
    { key: 'FORNECEDOR', label: 'FORNECEDOR' },
    { key: 'PAGADOR', label: 'PAGADOR' },
    { key: 'Mês Fechamento', label: 'Mês Fechamento', render: v => dataBR(v) },
    { key: 'Data Emissão', label: 'Data Emissão', render: v => dataBR(v) },
    { key: 'Tipo de Nota', label: 'Tipo de Nota' },
    { key: 'Arrendamento', label: 'Arrendamento' },
    { key: 'Projeto', label: 'Projeto' },
    { key: 'Chegou', label: 'Chegou?',
      render: (v, row) => {
        // checkbox clicável — o clique é tratado por delegação (ver init), que
        // persiste via API e só então re-renderiza.
        const quem = row['Marcado Por'] ? ` por ${row['Marcado Por']}` : '';
        const title = v ? `Marcado em ${row['Marcado Em'] || '—'}${quem}` : 'Clique para marcar como recebida';
        return `<label class="chk-chegou" title="${String(title).replace(/"/g, '&quot;')}">` +
               `<input type="checkbox" data-chegou="${row._chave}"${v ? ' checked' : ''}></label>`;
      }
    }
  ];
}

// Datas vêm do backend em ISO (estável p/ ordenação); exibe no formato BR.
function dataBR(v) {
  if (!v) return '—';
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(v);
  return m ? `${m[3]}/${m[2]}/${m[1]}` : v;
}

function parceiroRowClass(row) {
  return row.Chegou ? 'row-ok' : '';
}

function renderMesParceiroSelector() {
  const sel = state.mesParceiroSelecionado;
  const opts = state.mesesParceiro.map(m => {
    const ativo = sel && m.ano === sel.ano && m.mes === sel.mes ? ' selected' : '';
    return `<option value="${mesKey(m)}"${ativo}>${mesLabel(m)}</option>`;
  }).join('');
  document.querySelectorAll('.sel-mes-parc').forEach(el => { el.innerHTML = opts; });
}

async function loadParceiros(forceRefresh = false) {
  // meses vêm da própria planilha; sem fechamento disponível não há o que filtrar
  if (!state.mesesParceiro.length || forceRefresh) {
    const meses = await call(() => api().meses_parceiros());
    if (!meses) return;
    state.mesesParceiro = meses;
    const cur = state.mesParceiroSelecionado;
    const existe = cur && meses.some(m => m.ano === cur.ano && m.mes === cur.mes);
    if (!existe) state.mesParceiroSelecionado = meses[0] || null;
    renderMesParceiroSelector();
  }
  const m = state.mesParceiroSelecionado;
  const data = await call(() => api().carregar_parceiros(m ? m.ano : null, m ? m.mes : null, forceRefresh));
  if (!data) return;
  state.parceiros = data;
  applyParceiroFilters();
}

function renderParceiroChips() {
  const el = document.getElementById('parceiros-chips');
  if (!el) return;
  el.innerHTML = PARCEIRO_CHIPS.map(c => {
    const n = state.parceiros.filter(c.pred).length;
    const active = state.parceirosQuickFilter === c.key ? ' active' : '';
    return `<button class="chip${active}" data-chip-parc="${c.key}">${c.label}<span class="chip-count">${n}</span></button>`;
  }).join('');
  el.querySelectorAll('.chip').forEach(btn => {
    btn.onclick = () => { state.parceirosQuickFilter = btn.dataset.chipParc; applyParceiroFilters(); };
  });
}

function applyParceiroFilters() {
  const txt = document.getElementById('filter-parceiros').value.toLowerCase();
  const chip = PARCEIRO_CHIPS.find(c => c.key === state.parceirosQuickFilter) || PARCEIRO_CHIPS[0];

  const filtered = state.parceiros.filter(p => {
    if (!chip.pred(p)) return false;
    if (txt) {
      const blob = `${p.Parceiro} ${p.FORNECEDOR} ${p.PAGADOR} ${p.Projeto} ${p['Tipo de Nota']} ${p.Arrendamento}`.toLowerCase();
      if (!blob.includes(txt)) return false;
    }
    return true;
  });
  state.parceirosFiltrados = filtered;
  renderParceiroChips();
  renderTable('tbl-parceiros', filtered, parceiroCols(), parceiroRowClass);
}

// Persiste o check e só reflete na UI depois do OK do backend — assim o que a
// tela mostra é sempre o que está salvo.
async function marcarChegou(chave, chegou) {
  const r = await call(() => api().marcar_chegou(chave, chegou));
  if (!r) { applyParceiroFilters(); return; }
  const linha = state.parceiros.find(p => p._chave === chave);
  if (linha) {
    linha.Chegou = r.chegou;
    if (!r.chegou) { linha['Marcado Em'] = null; linha['Marcado Por'] = null; }
  }
  applyParceiroFilters();
  toast(r.chegou ? 'Marcada como chegou' : 'Marcação removida', 'success');
}

function exportarParceiros() {
  const linhas = state.parceirosFiltrados.map(p => ({
    'Parceiro': p.Parceiro,
    'FORNECEDOR': p.FORNECEDOR,
    'PAGADOR': p.PAGADOR,
    'Mês Fechamento': dataBR(p['Mês Fechamento']),
    'Data Emissão': dataBR(p['Data Emissão']),
    'Tipo de Nota': p['Tipo de Nota'],
    'Arrendamento': p.Arrendamento,
    'Projeto': p.Projeto,
    'Chegou?': p.Chegou ? 'Sim' : 'Não',
    'Marcado Em': p['Marcado Em'] || '',
    'Marcado Por': p['Marcado Por'] || ''
  }));
  exportar(linhas, `faturas_parceiro_${hojeStr()}.xlsx`, 'faturas de parceiro');
}

// --- Histórico ---
// Rótulos dos estados de Pago no banco ('sim'/'nao', ver db._txt) — a tabela
// mostra a mesma palavra que o painel usa, não o valor cru.
const HIST_PAGO = { sim: 'Pago', nao: 'A pagar' };

// Campos de dinheiro — o backend grava sempre '1234.56' (ver db.CAMPOS_VALOR),
// independente de a fonte ter mandado float ou texto em formato BR.
const HIST_CAMPOS_VALOR = new Set(['Total Fatura', 'Valor Oracle']);

// 'AAAA-MM' (como o backend guarda, ordenável) -> 'MM/AAAA' (como o painel mostra)
function mesPainelBR(v) {
  const m = /^(\d{4})-(\d{2})$/.exec(v || '');
  return m ? `${m[2]}/${m[1]}` : (v || '—');
}

function histValor(campo, v) {
  if (v == null || v === '') return '<span class="muted">—</span>';
  if (campo === 'Pago') return HIST_PAGO[v] || v;
  if (HIST_CAMPOS_VALOR.has(campo)) {
    const n = Number(v);
    return isNaN(n) ? v : n.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
  }
  return v;
}

function historicoCols() {
  return [
    { key: 'observado_em', label: 'Quando',
      render: v => v ? new Date(v).toLocaleString('pt-BR') : '—' },
    { key: 'acronimo', label: 'Acrônimo', render: (v, row) => v || row.projeto || '—' },
    // Mês do painel (recorte por data de chegada) e competência da fatura são
    // coisas diferentes e podem divergir — a fatura que ainda não chegou tem
    // mês e não tem competência.
    { key: 'mes_painel', label: 'Mês', render: v => mesPainelBR(v) },
    { key: 'competencia', label: 'Compet.', render: v => v || '—' },
    { key: 'nff', label: 'NFF', render: v => v ? copyCell(v) : '—' },
    { key: 'campo', label: 'Campo' },
    { key: 'valor_de', label: 'De', render: (v, row) => histValor(row.campo, v) },
    { key: 'valor_para', label: 'Para',
      render: (v, row) => `<strong>${histValor(row.campo, v)}</strong>` }
  ];
}

// Linha em que o campo saiu do nada (primeira vez que a fatura apareceu com
// aquele valor) tem leitura diferente de uma troca de valor — marca as duas.
function historicoRowClass(row) {
  if (row.valor_de == null || row.valor_de === '') return 'row-ok';
  return '';
}

// 0 na caixa de limite = sem teto. O backend espera um número, então manda um
// valor alto o bastante pra cobrir o log inteiro em vez de um caso especial.
const HIST_SEM_LIMITE = 1000000;

function histLimite() {
  const v = parseInt(document.getElementById('filter-hist-limite').value, 10);
  return v > 0 ? v : HIST_SEM_LIMITE;
}

async function loadHistorico() {
  await ensureMesesHistorico();
  const termo = document.getElementById('filter-historico').value;
  const inicial = document.getElementById('chk-carga-inicial').checked;
  const mes = document.getElementById('filter-hist-mes').value || null;
  const desde = state.historicoDesde || null;
  mostrarDesdeHistorico();
  const data = await call(
    () => api().buscar_historico(termo, histLimite(), inicial, mes, desde));
  if (!data) return;
  state.historico = data;
  applyHistoricoFilter();
  mostrarOrigemHistorico();
}

// Meses vêm do próprio log (uma vez por abertura da aba). Sem este filtro, o
// corte em 500 linhas alcança só os dois meses mais recentes e o resto do
// histórico fica invisível pela tela.
async function ensureMesesHistorico() {
  const sel = document.getElementById('filter-hist-mes');
  if (sel.options.length > 1) return;
  const meses = await call(() => api().meses_historico());
  if (!meses || !meses.length) return;
  sel.innerHTML = '<option value="">Todos os meses</option>' +
    meses.map(m => `<option value="${m}">${mesPainelBR(m)}</option>`).join('');
}

// Onde o log mora e desde quando — "onde isso fica salvo?" é a primeira
// pergunta de quem abre a aba, e o caminho não está em lugar nenhum da UI.
async function mostrarOrigemHistorico() {
  const el = document.getElementById('hist-origem');
  try {
    const r = await api().resumo_historico();
    if (!r || !r.ok) return;
    const d = r.data;
    const desde = d.carga_inicial_em
      ? ` · registrando desde ${new Date(d.carga_inicial_em).toLocaleString('pt-BR')}`
      : '';
    state.historicoTotal = d.total;
    el.textContent = `${d.total} linhas em ${d.caminho}${desde}`;
    applyHistoricoFilter();
  } catch (e) { /* rodapé informativo não bloqueia a aba */ }
}

// Aviso de que o Histórico está recortado a partir da última abertura (link da faixa do Dashboard)
function mostrarDesdeHistorico() {
  const el = document.getElementById('hist-desde');
  if (!state.historicoDesde) { el.classList.add('hidden'); return; }
  document.getElementById('hist-desde-txt').textContent =
    `Mostrando só o que mudou desde sua última abertura (${fmtQuando(state.historicoDesde)}).`;
  el.classList.remove('hidden');
}

function applyHistoricoFilter() {
  const campo = document.getElementById('filter-hist-campo').value;
  // '__valores' = Total Fatura e Valor Oracle juntos (a faixa do Dashboard conta os dois como um só)
  const filtered = !campo ? state.historico
    : campo === '__valores' ? state.historico.filter(h => HIST_CAMPOS_VALOR.has(h.campo))
    : state.historico.filter(h => h.campo === campo);
  state.historicoFiltrado = filtered;
  // A consulta corta no limite escolhido; diz sempre o tamanho do log inteiro,
  // senão "500 mudanças" se lê como se o histórico todo fosse esse.
  const limite = histLimite();
  const bateuTeto = state.historico.length >= limite;
  const total = state.historicoTotal;
  const deTotal = total ? ` de ${total} no log` : '';
  const el = document.getElementById('hist-count');
  el.textContent = `${filtered.length} mudanças${deTotal}` +
    (bateuTeto ? ` (${limite} mais recentes)` : '');
  el.title = bateuTeto
    ? 'A consulta bateu no limite escolhido — aumente o limite, filtre por mês ou busque uma usina para alcançar o resto.'
    : '';
  renderTable('tbl-historico', filtered, historicoCols(), historicoRowClass);

  // Tela vazia aqui é o estado NORMAL logo após a primeira carga, não falha —
  // sem esta explicação ela parece uma aba quebrada.
  if (!filtered.length && !state.historicoDesde && !document.getElementById('chk-carga-inicial').checked) {
    document.getElementById('tbl-historico').innerHTML =
      '<tbody><tr><td style="padding:32px;text-align:center;color:var(--muted)">' +
      'Nenhuma mudança ainda.<br>A partir daqui, só o que mudar no painel aparece aqui.<br>' +
      '<small>Marque "incluir carga inicial" para ver o retrato de quando o log começou.</small>' +
      '</td></tr></tbody>';
  }
}

function exportarHistorico() {
  const linhas = state.historicoFiltrado.map(h => ({
    'Quando': h.observado_em ? new Date(h.observado_em).toLocaleString('pt-BR') : '',
    'Projeto': h.projeto,
    'Acrônimo': h.acronimo,
    'Mês': mesPainelBR(h.mes_painel),
    'Competência': h.competencia,
    'NFF': h.nff,
    'Campo': h.campo,
    'De': h.valor_de,
    'Para': h.valor_para
  }));
  exportar(linhas, `historico_${hojeStr()}.xlsx`, 'mudanças');
}

// --- Quick Invoices Usinas ---
// Dois passos de propósito: Buscar só consulta (nada vai pra planilha); Enviar escreve as
// linhas MARCADAS. O backend guarda a última busca e o envio usa os `_id` dela — o que a
// pessoa viu e marcou é exatamente o que vai.
const QI_PRESETS = [7, 15, 30, 60, 90];

const QI_STATUS_CLASS = {
  'Nova': 'status-qi-nova',
  'Já no Oracle': 'status-qi-oracle',
  'Processada': 'status-qi-processada'
};

const QI_CHIPS = [
  { key: 'all',          label: 'Todas',               pred: () => true },
  { key: 'novas',        label: 'Novas',               pred: l => l.Status === 'Nova' },
  { key: 'oracle',       label: 'Já no Oracle',        pred: l => l.Status === 'Já no Oracle' },
  { key: 'processadas',  label: 'Processadas',         pred: l => l.Status === 'Processada' },
  { key: 'alerta',       label: 'Com alerta',          pred: l => l.Alertas.length > 0 },
  { key: 'selecionadas', label: 'Selecionadas',        pred: l => l.Selecionada }
];

state.qi = {
  linhas: [], filtradas: [], resumo: null, barradas: [], incompletas: [], avisos: [],
  janela: null, buscadoEm: null, filtroRapido: 'all', status: null
};

// Os valores vêm do Snowflake; escapa antes de virar HTML.
const esc = s => String(s ?? '').replace(/[&<>"']/g,
  c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

function qiCols() {
  return [
    { key: '_sel', label: '✔', sortValue: l => l.Selecionada ? 0 : 1,
      render: (v, l) => `<label class="chk-chegou"><input type="checkbox" data-qi-sel="${l._id}"` +
        `${l.Selecionada ? ' checked' : ''}></label>` },
    { key: 'NFF', label: 'NFF', render: v => copyCell(v) },
    { key: 'Acrônimo', label: 'Acrônimo', render: v => esc(v) || '—' },
    { key: 'Unidade de Negócio', label: 'Unidade de Negócio', render: v => esc(v) || '<span class="qi-alerta">vazio</span>' },
    { key: 'Fornecedor', label: 'Fornecedor', render: v => esc(v) || '<span class="qi-alerta">vazio</span>' },
    { key: 'Valor', label: 'Valor', render: v => v == null ? '—' : brl(v) },
    { key: 'Emissão', label: 'Emissão', render: v => dataBR(v) },
    { key: 'Vencimento', label: 'Vencimento', render: v => dataBR(v) },
    // Processada traz quando foi enviada — é a informação que a pessoa procura ali.
    { key: 'Status', label: 'Status', render: (v, l) =>
        `<span class="status ${QI_STATUS_CLASS[v] || 'status-neutro'}" title="${esc(l.Detalhe)}">${esc(v)}</span>` +
        (l['Processada Em'] ? ` <span class="qi-quando">${qiDataHora(l['Processada Em'])}</span>` : '') },
    { key: 'Alertas', label: 'Alertas', sortValue: l => l.Alertas.length,
      render: v => v.length ? `<span class="qi-alerta" title="${esc(v.join(', '))}">⚠ ${esc(v.join(', '))}</span>` : '—' }
  ];
}

// '2026-11-24T09:30:00-03:00' -> '24/11/2026 09:30'
function qiDataHora(iso) {
  const d = new Date(iso);
  return isNaN(d) ? '' : d.toLocaleString('pt-BR', {
    day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit'
  }).replace(',', '');
}

function qiRowClass(l) {
  if (l.Alertas.length) return 'row-warn';
  if (l.Status === 'Processada') return 'row-ok';
  return '';
}

const qiSelecionadas = () => state.qi.linhas.filter(l => l.Selecionada);

function qiRenderPresets() {
  const dias = parseInt(document.getElementById('qi-dias').value, 10);
  const el = document.getElementById('qi-presets');
  el.innerHTML = QI_PRESETS.map(d =>
    `<button class="chip${d === dias ? ' active' : ''}" data-qi-preset="${d}">${d}d</button>`).join('');
  el.querySelectorAll('.chip').forEach(btn => {
    btn.onclick = () => {
      document.getElementById('qi-dias').value = btn.dataset.qiPreset;
      qiRenderPresets();
    };
  });
}

function qiRenderInfo() {
  const st = state.qi.status;
  const el = document.getElementById('qi-info');
  if (!st) { el.textContent = '—'; return; }
  let html = `Planilha de destino: <code>${esc(st.planilha || '—')}</code>. ` +
    `Buscar só consulta — nada é gravado até você clicar em <strong>Enviar</strong>.`;
  if (!st.xlwings_ok) html += ' <span class="qi-alerta">⚠ xlwings não instalado: o envio não vai funcionar (pip install -r requirements.txt).</span>';
  else if (!st.planilha_existe) html += ' <span class="qi-alerta">⚠ planilha não encontrada nesse caminho.</span>';
  el.innerHTML = html;
}

function qiMostrar(el, html) { document.getElementById(el).innerHTML = html; }

function qiRenderAvisos() {
  qiMostrar('qi-avisos', state.qi.avisos.map(a => `<div class="qi-aviso">⚠ ${esc(a)}</div>`).join(''));
}

function qiRenderCards() {
  const r = state.qi.resumo;
  const el = document.getElementById('qi-cards');
  if (!r) { el.innerHTML = ''; return; }
  const n = s => r.por_status[s] || 0;
  const cards = [
    { label: 'Encontradas', icone: 'doc', value: r.total, sub: brl(r.valor_total), chip: 'all',
      ajuda: 'NFFs da busca, pela data de emissão da fatura na janela escolhida.' },
    { label: 'Novas', icone: 'inbox', tom: 'bom', value: n('Nova'), chip: 'novas',
      ajuda: 'Não estão no Oracle nem em log de envio. Só as novas sem alerta vêm marcadas.' },
    { label: 'Já no Oracle', icone: 'banco', value: n('Já no Oracle'), chip: 'oracle',
      ajuda: 'A NFF já existe no Oracle (mesma chave normalizada). O Oracle manda sobre o log.' },
    { label: 'Processadas', icone: 'doc-check', value: n('Processada'), chip: 'processadas',
      ajuda: 'Já passaram pela automação (log de envio de qualquer usuário). Não quer dizer que estão no Oracle: o Upload pode não ter sido feito.' },
    { label: 'Com alerta', icone: 'alerta', tom: 'aviso', value: r.com_alerta, chip: 'alerta',
      ajuda: 'Campo obrigatório vazio (unidade de negócio, fornecedor, nº do fornecedor, CNPJ) ou valor zerado. Não vêm marcadas.' },
    { label: 'Usinas barradas', icone: 'raio-off', value: state.qi.barradas.length, det: 'qi-det-barradas',
      ajuda: 'Ficam de fora de propósito (nff_bloqueados no conf): não podem gerar NFF.', dica: 'Ver a lista' },
    { label: 'Incompletas', icone: 'doc-x', tom: 'aviso', value: state.qi.incompletas.length, det: 'qi-det-incompletas',
      ajuda: 'Descartadas por falta de dado na fonte: não chegam à planilha.', dica: 'Ver a lista' }
  ];
  el.innerHTML = cards.map(c => tileHTML({
    ...c, attrs: c.chip ? `data-qi-chip="${c.chip}"` : `data-qi-det="${c.det}"`,
    dica: c.dica || 'Filtrar a lista'
  })).join('');
  el.querySelectorAll('.tile').forEach(card => {
    card.onclick = () => {
      if (card.dataset.qiChip) { state.qi.filtroRapido = card.dataset.qiChip; qiAplicarFiltros(); return; }
      const det = document.getElementById(card.dataset.qiDet);
      det.open = true;
      det.scrollIntoView({ behavior: 'smooth' });
    };
  });
}

function qiRenderChips() {
  const el = document.getElementById('qi-chips');
  el.innerHTML = QI_CHIPS.map(c => {
    const n = state.qi.linhas.filter(c.pred).length;
    return `<button class="chip${state.qi.filtroRapido === c.key ? ' active' : ''}" data-qi-chip="${c.key}">` +
      `${c.label}<span class="chip-count">${n}</span></button>`;
  }).join('');
  el.querySelectorAll('.chip').forEach(btn => {
    btn.onclick = () => { state.qi.filtroRapido = btn.dataset.qiChip; qiAplicarFiltros(); };
  });
}

function qiAplicarFiltros() {
  const txt = document.getElementById('qi-filter-text').value.toLowerCase();
  const chip = QI_CHIPS.find(c => c.key === state.qi.filtroRapido) || QI_CHIPS[0];
  state.qi.filtradas = state.qi.linhas.filter(l => {
    if (!chip.pred(l)) return false;
    if (!txt) return true;
    return `${l.NFF ?? ''} ${l['Acrônimo'] ?? ''} ${l['Unidade de Negócio'] ?? ''} ${l.Fornecedor ?? ''}`
      .toLowerCase().includes(txt);
  });
  qiRenderChips();
  renderTable('tbl-qi', state.qi.filtradas, qiCols(), qiRowClass);
  qiAtualizarSelecao();
}

// Resumo da seleção + estado do botão Enviar. Não re-renderiza a tabela (perderia o scroll).
function qiAtualizarSelecao() {
  const sel = qiSelecionadas();
  const limite = state.qi.status ? state.qi.status.limite_linhas : 100;
  const valor = sel.reduce((s, l) => s + (l.Valor || 0), 0);
  const badge = document.getElementById('qi-sel-info');
  const btn = document.getElementById('btn-qi-enviar');
  badge.textContent = `${sel.length} selecionada${sel.length === 1 ? '' : 's'} · ${brl(valor)}`;
  const st = state.qi.status;
  const excel = st && st.xlwings_ok && st.planilha_existe;
  const acima = sel.length > limite;
  btn.disabled = !sel.length || acima || !excel;
  btn.title = !excel ? 'Planilha ou xlwings indisponível (veja o aviso acima)'
    : acima ? `A planilha comporta ${limite} NFFs por vez — desmarque ${sel.length - limite}`
    : 'Escreve as NFFs marcadas na planilha';
  badge.style.color = acima ? 'var(--warn)' : '';
}

function qiRenderTudo() {
  qiRenderAvisos();
  qiRenderCards();
  qiAplicarFiltros();
  const b = state.qi.barradas, i = state.qi.incompletas;
  qiMostrar('qi-sum-barradas', `Usinas barradas (${b.length})`);
  qiMostrar('qi-sum-incompletas', `Linhas incompletas (${i.length})`);
  const cols = [
    { key: 'NFF', label: 'NFF', render: v => copyCell(v) },
    { key: 'Acrônimo', label: 'Acrônimo', render: v => esc(v) || '—' },
    { key: 'Unidade de Negócio', label: 'Unidade de Negócio', render: v => esc(v) || '—' },
    { key: 'Valor', label: 'Valor', render: v => v == null ? '—' : brl(v) },
    { key: 'Emissão', label: 'Emissão', render: v => dataBR(v) },
    { key: 'Motivo', label: 'Motivo', render: v => esc(v) }
  ];
  renderTable('tbl-qi-barradas', b, cols);
  renderTable('tbl-qi-incompletas', i, cols);
}

async function qiOnOpen() {
  const ate = document.getElementById('qi-ate');
  if (!ate.value) ate.value = hojeStr();
  qiRenderPresets();
  if (!state.qi.status) {
    state.qi.status = await call(() => api().qi_status());
  }
  qiRenderInfo();
  qiAtualizarSelecao();
}

async function qiBuscar() {
  const dias = document.getElementById('qi-dias').value;
  const ate = document.getElementById('qi-ate').value || null;
  qiMostrar('qi-resultado', '');
  const r = await call(() => api().qi_buscar(dias, ate));
  if (!r) return;
  Object.assign(state.qi, {
    linhas: r.linhas, resumo: r.resumo, barradas: r.barradas, incompletas: r.incompletas,
    avisos: r.avisos, janela: r.janela, buscadoEm: r.buscado_em, filtroRapido: 'all'
  });
  qiRenderTudo();
  const j = r.janela;
  toast(`${r.resumo.total} NFFs entre ${dataBR(j.de)} e ${dataBR(j.ate)}`, 'success');
}

// "Padrão" vem do backend: a mesma regra da seleção inicial (Nova, sem alerta, sem versão
// cancelada no Oracle). O que já foi processada fica de fora.
function qiSelecionarNovas() {
  const limite = state.qi.status ? state.qi.status.limite_linhas : 100;
  let marcadas = 0;
  state.qi.linhas.forEach(l => {
    l.Selecionada = !!l['Padrão'] && l.Status === 'Nova' && marcadas < limite;
    if (l.Selecionada) marcadas++;
  });
  qiAplicarFiltros();
  const total = state.qi.linhas.filter(l => l['Padrão'] && l.Status === 'Nova').length;
  if (total > limite) toast(`Há ${total} novas; marquei as primeiras ${limite} (limite da planilha). Envie, faça o upload e busque de novo.`);
}

function qiLimparSelecao() {
  state.qi.linhas.forEach(l => { l.Selecionada = false; });
  qiAplicarFiltros();
}

// Confirmação antes de escrever: o envio SUBSTITUI o conteúdo das colunas da aba NFFs, e não
// há como desfazer pelo app. O texto diz o que vai acontecer e destaca o que merece atenção.
function qiPedirEnvio() {
  const sel = qiSelecionadas();
  if (!sel.length) return;
  const valor = sel.reduce((s, l) => s + (l.Valor || 0), 0);
  const noOracle = sel.filter(l => l.Status === 'Já no Oracle');
  const processadas = sel.filter(l => l.Status === 'Processada');
  const comAlerta = sel.filter(l => l.Alertas.length);
  let html = `<p><strong>${sel.length}</strong> NFF${sel.length === 1 ? '' : 's'} · <strong>${brl(valor)}</strong> ` +
    `para <code>${esc(state.qi.status.planilha)}</code>.</p>` +
    `<p>Isto <strong>substitui</strong> o que estiver hoje nas colunas preenchidas da aba NFFs. ` +
    `Se a planilha estiver fechada, o Excel abre sozinho. Depois é só revisar e fazer o Upload no Oracle.</p>`;
  const s = n => n === 1 ? '' : 's';
  if (noOracle.length) html += `<p class="atencao">⚠ ${noOracle.length} marcada${s(noOracle.length)} ` +
    `já ${noOracle.length === 1 ? 'consta' : 'constam'} no Oracle. Enviar de novo pode duplicar a nota.</p>`;
  if (processadas.length) html += `<p class="atencao">⚠ ${processadas.length} marcada${s(processadas.length)} ` +
    `já ${processadas.length === 1 ? 'foi processada' : 'foram processadas'} antes (veja a data na coluna Status). ` +
    `Reenvie só se o Upload no Oracle não foi feito.</p>`;
  if (comAlerta.length) html += `<p class="atencao">⚠ ${comAlerta.length} NFF${comAlerta.length === 1 ? '' : 's'} com alerta ` +
    `(campo vazio ou valor zerado) ${comAlerta.length === 1 ? 'vai' : 'vão'} assim para a planilha.</p>`;
  qiMostrar('qi-modal-corpo', html);
  document.getElementById('qi-modal').classList.remove('hidden');
}

function qiFecharModal() { document.getElementById('qi-modal').classList.add('hidden'); }

async function qiConfirmarEnvio() {
  qiFecharModal();
  const ids = qiSelecionadas().map(l => l._id);
  const r = await call(() => api().qi_enviar(ids));
  if (!r) return;
  // Reflete o que o backend já marcou: enviadas agora, fora da seleção.
  const idsEnviados = new Set(r.ids);
  state.qi.linhas.forEach(l => {
    if (idsEnviados.has(l._id)) {
      l.Status = 'Processada'; l.Selecionada = false;
      l['Processada Em'] = r.processada_em; l['Processada Por'] = r.processada_por;
      l.Detalhe = `Processada por ${r.processada_por} em ${qiDataHora(r.processada_em)}.`;
    }
  });
  state.qi.resumo = {
    ...state.qi.resumo,
    por_status: state.qi.linhas.reduce((m, l) => { m[l.Status] = (m[l.Status] || 0) + 1; return m; }, {})
  };
  const logTxt = {
    ok: 'Log do KPI registrado.',
    pendente: 'Log do KPI gravado localmente; o envio ao SharePoint fica pendente e sobe no próximo envio.',
    falhou: 'ATENÇÃO: o log do KPI não foi gravado — estas NFFs vão contar como manuais.'
  }[r.log] || '';
  const hora = new Date().toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
  qiMostrar('qi-resultado',
    `<div class="qi-aviso ${r.log === 'falhou' ? 'erro' : 'sucesso'}">✔ ${r.enviadas} NFFs (${brl(r.valor_total)}) ` +
    `escritas na planilha às ${hora}. ${esc(logTxt)} Próximo passo: revise a aba NFFs e faça o Upload no Oracle.</div>`);
  qiRenderCards();
  qiAplicarFiltros();
  toast(`${r.enviadas} NFFs enviadas para a planilha`, 'success');
}

function exportarQi() {
  const linhas = state.qi.filtradas.map(l => ({
    'NFF': l.NFF,
    'Acrônimo': l['Acrônimo'],
    'Unidade de Negócio': l['Unidade de Negócio'],
    'Fornecedor': l.Fornecedor,
    'Valor': l.Valor,
    'Emissão': dataBR(l['Emissão']),
    'Vencimento': dataBR(l.Vencimento),
    'Status': l.Status,
    'Processada Em': l['Processada Em'] ? qiDataHora(l['Processada Em']) : '',
    'Processada Por': l['Processada Por'] || '',
    'Detalhe': l.Detalhe,
    'Alertas': l.Alertas.join(', '),
    'Selecionada': l.Selecionada ? 'Sim' : 'Não'
  }));
  const j = state.qi.janela;
  const info = [
    ['Exportado em', new Date().toLocaleString('pt-BR')],
    ['Busca feita em', state.qi.buscadoEm ? new Date(state.qi.buscadoEm).toLocaleString('pt-BR') : '—'],
    ['Janela (data de emissão)', j ? `${dataBR(j.de)} a ${dataBR(j.ate)} (${j.dias} dias)` : '—'],
    ['Linhas exportadas', linhas.length],
    ['Linhas encontradas (sem filtro)', state.qi.linhas.length],
    ['Usinas barradas no período', state.qi.barradas.length],
    ['Linhas incompletas no período', state.qi.incompletas.length]
  ];
  exportar(linhas, `quickinvoices_usinas_${hojeStr()}.xlsx`, 'NFFs', info);
}

// --- Contratos: o aluguel pago bate com a fórmula do contrato? (api.contratos_validar) ---
// O app NÃO calcula nada: a conta vem pronta da view V_VALIDACAO_CONTRATO (regra de cada coluna no
// v_validacao_contrato.yml do dbt). Aqui só se mostra, filtra e exporta. Cada linha é um mês de geração.
const CT_STATUS = {
  OK:                     { rotulo: 'OK',                     cls: 'status-ct-ok',         linha: 'row-ok' },
  ATENCAO:                { rotulo: 'Atenção',                cls: 'status-ct-atencao',    linha: 'row-warn' },
  DIVERGENTE:             { rotulo: 'Divergente',             cls: 'status-ct-divergente', linha: 'row-bad' },
  AGUARDANDO_COMPENSACAO: { rotulo: 'Aguardando compensação', cls: 'status-ct-espera',     linha: '' },
  AGUARDANDO_PAGAMENTO:   { rotulo: 'Aguardando pagamento',   cls: 'status-ct-espera',     linha: '' },
  SEM_FATURA_AP:          { rotulo: 'Sem fatura no AP',       cls: 'status-ct-atencao',    linha: 'row-warn' },
  SEM_DADO:               { rotulo: 'Sem dado',               cls: 'status-ct-neutro',     linha: '' },
  ANTECIPACAO:            { rotulo: 'Antecipação',            cls: 'status-ct-neutro',     linha: '' }
};
const ctStatus = s => CT_STATUS[s] || { rotulo: s || '—', cls: 'status-ct-neutro', linha: '' };

const CT_OBS = {
  MAIS_DE_UMA_FATURA_AP: 'mais de uma fatura no AP',
  MES_AP_PELA_DATA_DE_CRIACAO: 'mês do AP pela data de criação',
  MES_AP_AJUSTADO_A_MAO: 'fatura do AP lançada fora do mês esperado (mês fixado à mão)',
  INJETADA_ABAIXO_DE_50PCT_DA_META: 'injetada abaixo de 50% da meta',
  SEM_COMPENSACAO_NO_PNL: 'sem compensação no PNL',
  SALDO_DA_USINA_INCONSISTENTE: 'saldo da usina inconsistente'
};
const ctObsTexto = v => String(v || '').split('; ').filter(Boolean).map(c => CT_OBS[c] || c).join('; ');

const CT_AVALIADOS = ['OK', 'ATENCAO', 'DIVERGENTE'];
const CT_PENDENTES = ['AGUARDANDO_COMPENSACAO', 'AGUARDANDO_PAGAMENTO', 'SEM_FATURA_AP', 'SEM_DADO'];
const CT_FILTROS = [
  { key: 'all',         label: 'Todos',                  pred: () => true },
  { key: 'avaliados',   label: 'Avaliados',              pred: l => CT_AVALIADOS.includes(l.STATUS_VALIDACAO) },
  { key: 'ok',          label: 'OK',                     pred: l => l.STATUS_VALIDACAO === 'OK' },
  { key: 'atencao',     label: 'Atenção',                pred: l => l.STATUS_VALIDACAO === 'ATENCAO' },
  { key: 'divergentes', label: 'Divergentes',            pred: l => l.STATUS_VALIDACAO === 'DIVERGENTE' },
  { key: 'pendentes',   label: 'Aguardando / sem fatura', pred: l => CT_PENDENTES.includes(l.STATUS_VALIDACAO) },
  { key: 'obs',         label: 'Com observação',         pred: l => !!l.OBSERVACOES }
];

// lista/parametros: os contratos do seletor, vindos de api.contratos_listar (sem banco);
// dados: o resultado do Validar, só do contrato selecionado.
state.ct = { lista: [], parametros: {}, dados: null, contrato: null, filtro: 'all', filtradas: [], mesSel: null, job: null, tempos: null };

const ctNum = (v, casas = 1) => v == null ? '—' :
  Number(v).toLocaleString('pt-BR', { minimumFractionDigits: casas, maximumFractionDigits: casas });
const ctMWh = kwh => kwh == null ? '—' : ctNum(kwh / 1000, 1);
const ctBrl = v => v == null ? '—' : brl(v);
const ctPct = v => v == null ? '—' :
  (v >= 0 ? '+' : '') + (v * 100).toLocaleString('pt-BR', { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + '%';
// '2026-09-01' -> 'set/26'
function ctMes(iso) {
  if (!iso) return '—';
  const [a, m] = String(iso).split('-');
  return `${MESES_ABREV[Number(m) - 1]}/${a.slice(2)}`;
}

// o contrato selecionado ({id, acronimo, nome, locador}); nome é o que a pessoa reconhece ("SUNO · UFV Itabira")
const ctContratoAtual = () => state.ct.lista.find(c => c.id === state.ct.contrato) || null;
const ctLocador = () => { const c = ctContratoAtual(); return c && c.locador ? c.locador : 'locador'; };

// Por que um mês fica fora da comparação pago x devido (o número existe, mas induz a erro se lido solto).
const CT_SEM_COMPARACAO = {
  ANTECIPACAO: 'Antecipação (cláusula 2.13): o pago não segue a fórmula, o mês fica fora da comparação.',
  AGUARDANDO_COMPENSACAO: 'As faturas dos consorciados ainda estão chegando: a energia compensada está incompleta.',
  AGUARDANDO_PAGAMENTO: 'O aluguel do mês ainda não foi lançado no contas a pagar.',
  SEM_FATURA_AP: 'Não há fatura do locador no contas a pagar para este mês.',
  SEM_DADO: 'Falta dado de origem para calcular o mês.'
};
const ctComparado = l => CT_AVALIADOS.includes(l.STATUS_VALIDACAO);
// só a compensada incompleta (ou a falta de dado) invalida o próprio devido; nos demais ele é a fórmula valendo
const ctDevidoValido = l => !['AGUARDANDO_COMPENSACAO', 'SEM_DADO'].includes(l.STATUS_VALIDACAO);
const ctTraco = l => `<span class="muted" title="${esc(CT_SEM_COMPARACAO[l.STATUS_VALIDACAO] || '')}">—</span>`;

function ctCols() {
  return [
    { key: 'MES_GERACAO', label: 'Mês', render: v => ctMes(v) },
    { key: 'INJETADA_KWH', label: 'Injetada (MWh, só referência)', render: v => ctMWh(v) },
    { key: 'COMPENSADA_KWH', label: 'Compensada (MWh, base da conta)', render: v => ctMWh(v) },
    { key: 'ALUGUEL_DEVIDO_COMPENSADA', label: 'Devido pela fórmula (R$)',
      render: (v, l) => ctDevidoValido(l) ? ctBrl(v) : ctTraco(l) },
    { key: 'PAGO_SUNO', label: `Pago ao ${esc(ctLocador())} (R$)`,
      render: (v, l) => ctBrl(v) + (l.N_FATURAS_AP > 1
        ? ` <span class="qi-alerta" title="${l.N_FATURAS_AP} faturas no AP para o mês">×${l.N_FATURAS_AP}</span>` : '') },
    { key: 'DIFERENCA_RS', label: 'Pago − devido (R$)', render: (v, l) => ctComparado(l) ? ctBrl(v) : ctTraco(l) },
    { key: 'DIFERENCA_PCT', label: 'Dif. %', render: (v, l) => ctComparado(l) ? ctPct(v) : ctTraco(l) },
    { key: 'ENERGIA_IMPLICITA_MWH', label: 'Energia que o pago pressupõe (MWh)',
      render: (v, l) => ctComparado(l) ? ctNum(v, 1) : ctTraco(l) },
    { key: 'STATUS_VALIDACAO', label: 'Status',
      render: v => `<span class="status ${ctStatus(v).cls}">${esc(ctStatus(v).rotulo)}</span>` },
    { key: 'OBSERVACOES', label: 'Observações',
      render: v => v ? `<span class="qi-alerta" title="${esc(ctObsTexto(v))}">⚠ ${esc(ctObsTexto(v))}</span>` : '—' }
  ];
}

// a classe ct-m-<mês> é como o clique na linha descobre qual mês foi (renderTable só repassa classes)
function ctRowClass(l) {
  return `${ctStatus(l.STATUS_VALIDACAO).linha} ct-m-${l.MES_GERACAO}` + (l.MES_GERACAO === state.ct.mesSel ? ' row-sel' : '');
}

const ctLinhasDoContrato = () => state.ct.dados
  ? state.ct.dados.linhas.filter(l => l.CONTRATO_ID === state.ct.contrato) : [];

function ctRenderCards() {
  const el = document.getElementById('ct-cards');
  const r = state.ct.dados && state.ct.dados.resumos[state.ct.contrato];
  if (!r) { el.innerHTML = ''; return; }
  const n = s => r.por_status[s] || 0;
  const pend = CT_PENDENTES.reduce((a, s) => a + n(s), 0);
  const cards = [
    { label: 'Avaliados', icone: 'doc', value: r.avaliados, chip: 'avaliados',
      sub: `Pago ${ctBrl(r.pago)} · devido ${ctBrl(r.devido)} · dif. ${ctBrl(r.diferenca_rs)} (${ctPct(r.diferenca_pct)})`,
      ajuda: 'Meses em que o pago ao locador foi comparado com a fórmula do contrato (OK, atenção ou divergente). Os totais somam só esses meses.' },
    { label: 'OK', icone: 'check', tom: 'bom', value: n('OK'), chip: 'ok',
      ajuda: 'O pago ficou dentro da tolerância da fórmula (até 5%).' },
    { label: 'Atenção', icone: 'alerta', tom: 'aviso', value: n('ATENCAO'), chip: 'atencao',
      ajuda: 'Diferença entre 5% e 15% do devido.' },
    { label: 'Divergentes', icone: 'alerta', tom: 'ruim', value: n('DIVERGENTE'), chip: 'divergentes',
      ajuda: 'Diferença acima de 15% do devido, para mais ou para menos. Veja a conta do mês e as observações.' },
    { label: 'Aguardando / sem fatura', icone: 'ampulheta', tom: 'aviso', value: pend, chip: 'pendentes',
      sub: `${n('AGUARDANDO_COMPENSACAO')} compensação · ${n('AGUARDANDO_PAGAMENTO')} pagamento · ${n('SEM_FATURA_AP')} sem fatura · ${n('SEM_DADO')} sem dado`,
      ajuda: 'Meses que ainda não dá para comparar: faturas dos consorciados ainda chegando, aluguel ainda não lançado, mês sem fatura no AP ou sem dado de origem.' }
  ];
  el.innerHTML = cards.map(c => tileHTML({ ...c, attrs: `data-ct-chip="${c.chip}"`, dica: 'Filtrar a lista' })).join('');
  el.querySelectorAll('.tile').forEach(card => {
    card.onclick = () => { state.ct.filtro = card.dataset.ctChip; ctAplicarFiltros(); };
  });
}

function ctRenderChips() {
  const linhas = ctLinhasDoContrato();
  const el = document.getElementById('ct-chips');
  el.innerHTML = CT_FILTROS.map(c => {
    const n = linhas.filter(c.pred).length;
    return `<button class="chip${state.ct.filtro === c.key ? ' active' : ''}" data-ct-chip="${c.key}">${esc(c.label)} (${n})</button>`;
  }).join('');
  el.querySelectorAll('button').forEach(btn => {
    btn.onclick = () => { state.ct.filtro = btn.dataset.ctChip; ctAplicarFiltros(); };
  });
}

function ctAplicarFiltros() {
  const f = CT_FILTROS.find(c => c.key === state.ct.filtro) || CT_FILTROS[0];
  // mais recente primeiro: é o mês que a pessoa quer conferir
  state.ct.filtradas = ctLinhasDoContrato().filter(f.pred).slice().reverse();
  ctRenderChips();
  renderTable('tbl-ct', state.ct.filtradas, ctCols(), ctRowClass);
}

// Faturas do contas a pagar do mês, das três listas alinhadas da view ("a; b" em cada uma) -> [{numero, criada, valor}]
function ctFaturasAp(l) {
  const lista = v => (v ? String(v).split('; ') : []);
  const nums = lista(l.FATURAS_AP_NUMEROS), datas = lista(l.FATURAS_AP_CRIACAO), vals = lista(l.FATURAS_AP_VALORES);
  return nums.map((n, i) => ({
    numero: n,
    criada: datas[i] ? datas[i].split('-').reverse().join('/') : '—',
    valor: vals[i] == null ? null : Number(vals[i])
  }));
}

// A conta do mês passo a passo, só com os números que a view devolveu (o app não refaz a conta).
// A 3ª coluna diz de onde cada número vem, para quem for conferir fora da tela ("prova real").
function ctRenderConta() {
  const el = document.getElementById('ct-conta');
  const l = ctLinhasDoContrato().find(x => x.MES_GERACAO === state.ct.mesSel);
  if (!l) { el.innerHTML = ''; return; }
  const st = ctStatus(l.STATUS_VALIDACAO);
  const c = ctContratoAtual();
  const usina = c && c.acronimo ? c.acronimo : 'da usina';
  const loc = esc(ctLocador());
  const mes = esc(ctMes(l.MES_GERACAO));
  const mesFat = esc(ctMes(l.MES_FATURA_DISTRIBUIDORA || l.MES_GERACAO));
  const temPiso = l.ALUGUEL_FORMULA != null && l.PAGAMENTO_MINIMO != null;
  const lin = (rotulo, valor, fonte = '', cls = '') =>
    `<tr class="${cls}"><td>${rotulo}</td><td class="ct-num">${valor}</td><td class="ct-fonte">${fonte}</td></tr>`;
  const compMwh = ctMWh(l.COMPENSADA_KWH);
  const faturas = l.N_FATURAS_AP ? ` (${l.N_FATURAS_AP} fatura${l.N_FATURAS_AP > 1 ? 's' : ''})` : '';
  const fora = !ctComparado(l) && CT_SEM_COMPARACAO[l.STATUS_VALIDACAO]
    ? `<p class="ct-nota">Este mês não entra na comparação: ${esc(CT_SEM_COMPARACAO[l.STATUS_VALIDACAO])}</p>` : '';
  const fat = ctFaturasAp(l);
  const fonteAp = fat.length
    ? `Contas a pagar (Oracle), fatura${fat.length > 1 ? 's' : ''} do aluguel de ${mes} (lançada${fat.length > 1 ? 's' : ''} no mês seguinte), menos o cancelado. ` +
      `Para conferir, busque o número no Oracle:<br>` +
      fat.map(f => `<strong>${esc(f.numero)}</strong> · criada em ${esc(f.criada)} · ${ctBrl(f.valor)}`).join('<br>')
    : `Contas a pagar (Oracle): faturas do ${loc} do aluguel de ${mes} (lançadas no mês seguinte, pela data de criação), menos o cancelado`;
  const prova = ctDevidoValido(l)
    ? `<div class="ct-prova"><strong>Prova real, só com soma e subtração:</strong><br>` +
      (temPiso
        ? `fórmula = fixo + parcela − CUSD − O&amp;M = ${ctBrl(l.ALUGUEL_FIXO)} + (${ctBrl(l.PARCELA_PERFORMANCE)}) − ` +
          `${ctBrl(l.CUSD_FATURA_USINA)} − ${ctBrl(l.OEM_MENSAL)} = <strong>${ctBrl(l.ALUGUEL_FORMULA)}</strong><br>` +
          `piso = fixo × 30% − CUSD − O&amp;M = ${ctBrl(l.ALUGUEL_FIXO)} × 30% − ${ctBrl(l.CUSD_FATURA_USINA)} − ` +
          `${ctBrl(l.OEM_MENSAL)} = <strong>${ctBrl(l.PAGAMENTO_MINIMO)}</strong><br>` +
          `devido = o maior dos dois = <strong>${ctBrl(l.ALUGUEL_DEVIDO_COMPENSADA)}</strong>`
        : `devido = fixo + parcela − CUSD − O&amp;M = ${ctBrl(l.ALUGUEL_FIXO)} + (${ctBrl(l.PARCELA_PERFORMANCE)}) − ` +
          `${ctBrl(l.CUSD_FATURA_USINA)} − ${ctBrl(l.OEM_MENSAL)} = <strong>${ctBrl(l.ALUGUEL_DEVIDO_COMPENSADA)}</strong>`) +
      (ctComparado(l)
        ? `<br>diferença = pago − devido = ${ctBrl(l.PAGO_SUNO)} − ${ctBrl(l.ALUGUEL_DEVIDO_COMPENSADA)} = ` +
          `<strong>${ctBrl(l.DIFERENCA_RS)}</strong> (${ctPct(l.DIFERENCA_PCT)})`
        : '') + `</div>`
    : '';
  el.innerHTML = `<div class="ct-conta"><h3>Conta de ${mes} · ` +
    `<span class="status ${st.cls}">${esc(st.rotulo)}</span></h3>` +
    `<p class="muted">Energia compensada nas faturas dos consorciados: ${compMwh} MWh ` +
    `(${l.N_UCS_COMPENSANDO ?? 0} de ${l.N_UCS_RATEIO ?? 0} UCs do rateio). ` +
    `A injetada (${ctMWh(l.INJETADA_KWH)} MWh) é só referência: não entra na conta.</p>` +
    `<table><thead><tr><th>Item</th><th class="ct-num">Valor</th><th>De onde vem / como se chega</th></tr></thead><tbody>` +
    lin('Reajuste do aluguel fixo (fator)', ctNum(l.FATOR_REAJUSTE, 4),
        'Como na planilha de conferência do backoffice: 1 = sem reajuste; 1,0522 (+5,22%) a partir de ago/2026. Não é a tarifa do mês') +
    lin('Aluguel fixo do mês', ctBrl(l.ALUGUEL_FIXO), 'Aluguel fixo base do contrato × reajuste') +
    lin('(+) Parcela de performance', ctBrl(l.PARCELA_PERFORMANCE),
        `Aluguel fixo × (compensada ÷ meta do contrato − 100%). Compensada = ${compMwh} MWh; negativa quando fica abaixo da meta`) +
    lin('(−) CUSD', ctBrl(l.CUSD_FATURA_USINA),
        `Fatura da distribuidora da usina ${esc(usina)}: é o "Total Fatura" da aba Faturas - Usinas, na linha cujo "Mês Geração" é ${mesFat} (o mês anterior ao de referência)`) +
    lin('(−) O&M', ctBrl(l.OEM_MENSAL), 'Entra como R$ 0: o contrato não traz o valor e não há fonte de dados') +
    (temPiso
      ? lin('Aluguel pela fórmula', ctBrl(l.ALUGUEL_FORMULA), 'Fixo + parcela − CUSD − O&M (Anexo II do contrato)') +
        lin('Piso do aluguel', ctBrl(l.PAGAMENTO_MINIMO),
            '30% do aluguel fixo − CUSD − O&M: o mínimo que a planilha de conferência do backoffice paga, mesmo com a fórmula baixa') +
        lin('= Aluguel devido', ctBrl(l.ALUGUEL_DEVIDO_COMPENSADA),
            'O maior entre a fórmula e o piso' + (l.PAGAMENTO_MINIMO > l.ALUGUEL_FORMULA ? ' (neste mês vale o piso)' : ''), 'ct-total')
      : lin('= Aluguel devido pela fórmula', ctBrl(l.ALUGUEL_DEVIDO_COMPENSADA),
            'Fixo + parcela − CUSD − O&M (Anexo II do contrato)', 'ct-total')) +
    lin(`Pago ao ${loc}${faturas}`, ctBrl(l.PAGO_SUNO),
        fonteAp) +
    lin('Diferença (pago − devido)', `${ctBrl(l.DIFERENCA_RS)} (${ctPct(l.DIFERENCA_PCT)})`,
        'Positivo = pagou a mais que o devido; negativo = pagou a menos', 'ct-total') +
    lin('Energia que o valor pago pressupõe (MWh)', ctNum(l.ENERGIA_IMPLICITA_MWH, 1),
        'Quantos MWh compensados a fórmula precisaria para chegar ao valor pago; compare com a compensada acima') +
    lin('Referência: devido se a base fosse a energia injetada', ctBrl(l.ALUGUEL_DEVIDO_INJETADA),
        'Não é a regra do contrato; serve só para ver o efeito de usar a injetada em vez da compensada') +
    lin('Referência: tarifa compensável do mês (R$/MWh)', ctNum(l.TARIFA_COMPENSAVEL_MWH, 2),
        '(TE + TUSD) ÷ (1 − ICMS), sem PIS/COFINS. Não entra no aluguel: a planilha de conferência não a usa') +
    lin('Referência: receita faturada aos consorciados com compensação', ctBrl(l.FATURADO_COM_COMPENSACAO),
        'Informativo, não entra na conta') +
    `</tbody></table>` + fora + prova +
    (l.OBSERVACOES ? `<p class="ct-nota">⚠ ${esc(ctObsTexto(l.OBSERVACOES))}</p>` : '') +
    `<p class="ct-nota">Os números do contrato (aluguel fixo base, piso, meta) estão no painel ` +
    `"Parâmetros e limites do contrato", logo acima da tabela.</p></div>`;
}

// Complemento da tela, recolhido: parâmetros do contrato que a conta usou (espelho do dbt, ver PARAMETROS em
// contratos.py) e o que entra / não entra na conta DESTE contrato, para o status não ser lido como mais do que é.
function ctRenderParams() {
  const el = document.getElementById('ct-params');
  const p = state.ct.parametros[state.ct.contrato];
  if (!p) { el.innerHTML = ''; return; }
  const origem = { contrato: 'do contrato', 'validação': 'premissa da validação' };
  // os avisos de deriva só existem depois do Validar (comparam o espelho com o que a view usou)
  const val = state.ct.dados && state.ct.dados.parametros[state.ct.contrato];
  const avisosLista = val ? val.avisos : [];
  const avisos = avisosLista.map(a => `<p class="ct-aviso">⚠ ${esc(a)}</p>`).join('');
  const tabela = p.itens.length
    ? `<table><tbody>${p.itens.map(i =>
        `<tr><td>${esc(i.rotulo)}</td><td>${esc(i.valor)}</td><td class="ct-origem">${esc(origem[i.de] || i.de)}</td></tr>`
      ).join('')}</tbody></table>` +
      `<p class="ct-nota">Digitados à mão a partir do contrato (não há cadastro no Snowflake) no dbt, em ` +
      `stg_02_contrato_parametros. Esta lista é um espelho: se o contrato mudar, atualize os dois.</p>`
    : '';
  const lista = (titulo, itens) => itens.length
    ? `<div><h3>${titulo}</h3><ul>${itens.map(i =>
        `<li><strong>${esc(i.destaque)}</strong> ${esc(i.texto)}</li>`).join('')}</ul></div>` : '';
  const escopo = p.entra.length || p.nao_entra.length
    ? `<div class="ct-escopo">${lista('O que entra na conta', p.entra)}${lista('O que NÃO entra (e o efeito)', p.nao_entra)}` +
      (p.nota ? `<p class="ct-escopo-nota">${esc(p.nota)}</p>` : '') + `</div>`
    : '';
  const c = ctContratoAtual();
  const titulo = c ? `Parâmetros e limites do contrato ${esc(c.nome)}` : 'Parâmetros e limites do contrato';
  // recolhido por padrão; mantém aberto se a pessoa abriu, e abre sozinho se há aviso de parâmetros desatualizados
  const aberto = !!el.querySelector('details[open]') || avisosLista.length > 0;
  el.innerHTML = `<details class="ct-params"${aberto ? ' open' : ''}><summary>${titulo}</summary>${avisos}${tabela}${escopo}</details>`;
}

function ctRenderTudo() {
  const d = state.ct.dados;
  const info = document.getElementById('ct-info');
  const linhas = ctLinhasDoContrato();
  ctRenderParams();
  if (!d || !linhas.length) {
    const c = ctContratoAtual();
    info.textContent = d ? 'A view não devolveu meses para este contrato.' :
      (c ? `Contrato selecionado: ${c.nome}. ` : '') +
      'Clique em Validar para refazer a conta e comparar com o que foi pago. A leitura leva alguns segundos.';
    document.getElementById('ct-cards').innerHTML = '';
    document.getElementById('ct-chips').innerHTML = '';
    document.getElementById('tbl-ct').innerHTML = '';
    document.getElementById('ct-conta').innerHTML = '';
    document.getElementById('ct-leitura').innerHTML = '';
    return;
  }
  const quando = new Date(d.validado_em).toLocaleString('pt-BR', {
    day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }).replace(',', '');
  const contrato = ctContratoAtual();
  const nome = contrato ? `${contrato.nome} (contrato ${contrato.id}) · ` : '';
  document.getElementById('ct-leitura').innerHTML = `<div class="ct-leitura">` +
    `<p><strong>Como ler.</strong> <strong>Devido</strong> é o que a fórmula do contrato manda pagar, respeitado o piso de 30% do aluguel fixo; ` +
    `<strong>Pago</strong> é o que saiu no contas a pagar; <strong>Pago − devido</strong> positivo quer dizer que ` +
    `se pagou a mais que o devido.</p>` +
    `<p><strong>Mês</strong> é o "mês referência" da planilha de conferência do backoffice, um mês depois da fatura da ` +
    `distribuidora da usina. O CUSD é o da fatura do mês anterior (aba Faturas - Usinas, coluna "Mês Geração").</p>` +
    `<p>Só a energia <strong>compensada</strong> entra na conta; a injetada é referência. Mês com traço (—) está fora ` +
    `da comparação (ainda aguardando faturas ou sem dado): passe o mouse para ver o motivo. ` +
    `Clique numa linha para ver a conta e de onde vem cada número.</p></div>`;
  info.textContent = `${nome}Validado em ${quando} · ${linhas.length} meses, de ${ctMes(linhas[0].MES_GERACAO)} a ` +
    `${ctMes(linhas[linhas.length - 1].MES_GERACAO)}. Clique numa linha para ver a conta do mês.` +
    (state.ct.tempos ? ` Leitura em ${Math.round(state.ct.tempos.segundos)} s (fila do warehouse ${Math.round(state.ct.tempos.fila_s)} s · execução ${Math.round(state.ct.tempos.exec_s)} s).` : '');
  ctRenderCards();
  ctAplicarFiltros();
  ctRenderConta();
}

// Abrir a aba: monta o seletor com os contratos conhecidos (api.contratos_listar, sem Snowflake). O
// Validar lê só o contrato escolhido aqui.
async function ctOnOpen() {
  if (!state.ct.lista.length) {
    const r = await call(() => api().contratos_listar());
    if (!r) return;
    state.ct.lista = r.contratos;
    state.ct.parametros = r.parametros;
    const sel = document.getElementById('ct-contrato');
    sel.innerHTML = r.contratos.length
      ? r.contratos.map(c => `<option value="${esc(c.id)}">${esc(c.nome)} (${esc(c.id)})</option>`).join('')
      : '<option value="">Nenhum contrato cadastrado</option>';
    sel.disabled = !r.contratos.length;
    document.getElementById('btn-ct-validar').disabled = !r.contratos.length;
    state.ct.contrato = r.contratos.length ? r.contratos[0].id : null;
  }
  ctRenderTudo();
}

// Andamento do Validar. A consulta roda em segundo plano no app e a tela pergunta como está a cada segundo, em vez
// de ficar numa bolinha girando: dá para ver se é conexão, fila do warehouse (do Snowflake, não do app) ou o cálculo.
const CT_ESTADOS_FILA = ['QUEUED', 'QUEUED_REPARING_WAREHOUSE', 'QUEUED_REPAIRING_WAREHOUSE', 'BLOCKED', 'RESUMING_WAREHOUSE'];
const CT_ETAPAS = ['Conexão', 'Fila do warehouse', 'Cálculo no Snowflake', 'Resultado'];
const CT_LIMITE_S = 300;  // o mesmo TIMEOUT_S do contratos.py

// em qual das 4 etapas a leitura está agora
function ctEtapaAtiva(st) {
  if (st.etapa === 'conectando') return 0;
  if (st.etapa === 'lendo' || st.etapa === 'montando' || st.etapa === 'fim') return 3;
  return st.estado === 'RUNNING' ? 2 : 1;
}

// a frase que diz o que está acontecendo, com o motivo da espera
function ctFrase(st) {
  const fila = Math.round(st.fila_s), exe = Math.round(st.exec_s);
  if (st.etapa === 'conectando') return 'Conectando ao Snowflake. A primeira leitura da sessão é a mais lenta, porque abre a conexão.';
  if (st.etapa === 'lendo' || st.etapa === 'montando') return 'Cálculo pronto. Trazendo o resultado e montando o resumo.';
  if (st.estado === 'RESUMING_WAREHOUSE') return 'Acordando o warehouse, que estava parado. Costuma levar alguns segundos.';
  if (CT_ESTADOS_FILA.includes(st.estado))
    return `Na fila do warehouse há ${fila} s. O Snowflake está sem capacidade livre: a consulta começa sozinha quando abrir vaga. ` +
      'O app não travou, e esta espera não depende dele.';
  if (st.estado === 'RUNNING')
    return `Calculando no Snowflake há ${exe} s. A view refaz a conta de todos os meses a cada leitura e costuma levar de 15 a 20 s.` +
      (exe > 45 ? ' Está demorando mais que o normal.' : '');
  return 'Enviando a consulta ao Snowflake.';
}

function ctRenderProgresso(st, erro) {
  const el = document.getElementById('ct-progresso');
  if (!st) { el.hidden = true; el.innerHTML = ''; return; }
  const ativa = erro ? -1 : ctEtapaAtiva(st);
  const sufixo = i => {
    if (i === 1) return st.fila_s >= 1 ? ` · ${Math.round(st.fila_s)} s` : (i < ativa ? ' · sem espera' : '');
    if (i === 2 && st.exec_s >= 1) return ` · ${Math.round(st.exec_s)} s`;
    return '';
  };
  const etapas = CT_ETAPAS.map((rotulo, i) =>
    `<span class="ct-etapa${i < ativa ? ' feita' : (i === ativa ? ' ativa' : '')}"><span class="ct-ponto"></span>${esc(rotulo)}${sufixo(i)}</span>`
  ).join('');
  const frase = erro ? esc(erro) : esc(ctFrase(st));
  const rodape = erro
    ? `<span>Tempo até aqui: ${Math.round(st.segundos)} s (fila ${Math.round(st.fila_s)} s · execução ${Math.round(st.exec_s)} s)</span>`
    : `<span>Tempo total: ${Math.round(st.segundos)} s (limite ${CT_LIMITE_S} s)</span>` +
      '<button id="btn-ct-cancelar" class="secondary">Cancelar</button>';
  el.className = 'ct-progresso' + (erro ? ' erro' : '');
  el.innerHTML = `<div class="ct-etapas">${etapas}</div><p class="ct-frase">${frase}</p><p class="ct-rodape">${rodape}</p>`;
  el.hidden = false;
  const cancelar = document.getElementById('btn-ct-cancelar');
  if (cancelar) cancelar.onclick = ctCancelar;
}

async function ctCancelar() {
  if (!state.ct.job) return;
  const b = document.getElementById('btn-ct-cancelar');
  if (b) { b.disabled = true; b.textContent = 'Cancelando…'; }
  try { await api().contratos_validar_cancelar(state.ct.job); } catch (e) { console.error('cancelar', e); }
}

// enquanto lê, o contrato não pode mudar e o Validar não pode ser clicado de novo
function ctTravar(travado) {
  document.getElementById('btn-ct-validar').disabled = travado;
  document.getElementById('ct-contrato').disabled = travado;
}

async function ctValidar() {
  if (!state.ct.contrato) { toast('Escolha um contrato', 'error'); return; }
  if (state.ct.job) return;
  const cid = state.ct.contrato;
  ctTravar(true);
  let st = { etapa: 'conectando', estado: '', segundos: 0, fila_s: 0, exec_s: 0 };
  ctRenderProgresso(st);
  let falha = null;
  try {
    const ini = await api().contratos_validar_iniciar(cid);
    if (!ini || !ini.ok) throw new Error(ini ? ini.error : 'sem resposta da API');
    state.ct.job = ini.data.job_id;
    for (;;) {
      await new Promise(res => setTimeout(res, 1000));
      const r = await api().contratos_validar_status(state.ct.job);
      if (!r || !r.ok) throw new Error(r ? r.error : 'sem resposta da API');
      st = r.data;
      if (st.concluido) break;
      ctRenderProgresso(st);
    }
  } catch (e) {
    console.error('Validar', e);
    falha = e.message;
  } finally {
    state.ct.job = null;
    ctTravar(false);
  }
  if (falha || st.erro) {
    if (st.cancelado) { ctRenderProgresso(null); toast('Validação cancelada', 'info'); return; }
    const msg = falha || st.erro;
    ctRenderProgresso(st, msg);
    toast('Erro: ' + msg, 'error');
    return;
  }
  ctRenderProgresso(null);
  const r = st.data;
  state.ct.dados = r;
  state.ct.tempos = { segundos: st.segundos, fila_s: st.fila_s, exec_s: st.exec_s };
  state.ct.filtro = 'all';
  state.ct.mesSel = null;
  document.getElementById('btn-export-ct').disabled = !r.linhas.length;
  ctRenderTudo();
  toast(`${r.linhas.length} meses validados`, 'success');
}

// trocar o contrato descarta o resultado anterior (era de outro contrato): só mostra de novo após Validar
function ctOnContrato() {
  state.ct.contrato = document.getElementById('ct-contrato').value || null;
  state.ct.dados = null;
  state.ct.tempos = null;
  ctRenderProgresso(null);
  state.ct.filtro = 'all';
  state.ct.mesSel = null;
  document.getElementById('btn-export-ct').disabled = true;
  ctRenderTudo();
}

// clique numa linha da tabela: abre a conta daquele mês (a classe ct-m-<mês> identifica a linha)
function ctOnLinha(ev) {
  const tr = ev.target.closest('tbody tr');
  if (!tr) return;
  const cls = [...tr.classList].find(c => c.startsWith('ct-m-'));
  if (!cls) return;
  state.ct.mesSel = cls.slice(5);
  document.querySelectorAll('#tbl-ct tr.row-sel').forEach(x => x.classList.remove('row-sel'));
  tr.classList.add('row-sel');
  ctRenderConta();
  document.getElementById('ct-conta').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function exportarContratos() {
  const linhas = state.ct.filtradas.map(l => ({
    'Contrato': (ctContratoAtual() || {}).nome || l.ACRONIMO,
    'Nº do contrato': l.CONTRATO_ID,
    'Usina': l.ACRONIMO,
    'Mês do contrato (competência)': ctMes(l.MES_GERACAO),
    'Injetada (kWh)': l.INJETADA_KWH,
    'Compensada (kWh)': l.COMPENSADA_KWH,
    'UCs no rateio': l.N_UCS_RATEIO,
    'UCs compensando': l.N_UCS_COMPENSANDO,
    'Tarifa compensável (R$/MWh)': l.TARIFA_COMPENSAVEL_MWH,
    'Reajuste do aluguel fixo (fator)': l.FATOR_REAJUSTE,
    'Aluguel fixo (R$)': l.ALUGUEL_FIXO,
    'Parcela de performance (R$)': l.PARCELA_PERFORMANCE,
    'CUSD (R$)': l.CUSD_FATURA_USINA,
    'O&M (R$)': l.OEM_MENSAL,
    'Aluguel pela fórmula (R$)': l.ALUGUEL_FORMULA,
    'Piso do aluguel (R$)': l.PAGAMENTO_MINIMO,
    'Aluguel devido (R$)': l.ALUGUEL_DEVIDO_COMPENSADA,
    'Aluguel devido sobre a injetada (R$)': l.ALUGUEL_DEVIDO_INJETADA,
    [`Pago ao ${ctLocador()} (R$)`]: l.PAGO_SUNO,
    'Faturas no AP': l.N_FATURAS_AP,
    'Nº das faturas no AP': l.FATURAS_AP_NUMEROS,
    'Diferença (R$)': l.DIFERENCA_RS,
    'Diferença (%)': l.DIFERENCA_PCT == null ? null : Math.round(l.DIFERENCA_PCT * 1000) / 10,
    'Energia implícita (MWh)': l.ENERGIA_IMPLICITA_MWH,
    'Status': ctStatus(l.STATUS_VALIDACAO).rotulo,
    'Observações': ctObsTexto(l.OBSERVACOES)
  }));
  const d = state.ct.dados;
  const info = [
    ['Exportado em', new Date().toLocaleString('pt-BR')],
    ['Validado em', d ? new Date(d.validado_em).toLocaleString('pt-BR') : '—'],
    ['Contrato', ctContratoAtual() ? `${ctContratoAtual().nome} (${state.ct.contrato})` : '—'],
    ['Linhas exportadas', linhas.length],
    ['Linhas do contrato (sem filtro)', ctLinhasDoContrato().length],
    ['Base da conta', 'Energia compensada nas faturas dos consorciados (não desconta inadimplência); O&M zerado']
  ];
  exportar(linhas, `validacao_contrato_${hojeStr()}.xlsx`, 'meses', info);
}

// --- Documentações: como cada contrato funciona e como a conta é feita (api.documentacao_*; sem Snowflake) ---
// Conteúdo estático montado em documentacao.py. A tela filtra por contrato e por texto; nada é calculado aqui.
state.dc = { lista: [], contrato: null, doc: null };

const dcNorm = s => String(s || '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

// item de lista: texto puro ou [destaque, texto]
const dcItem = i => Array.isArray(i) ? `<strong>${esc(i[0])}</strong> ${esc(i[1])}` : esc(i);

function dcBloco(b) {
  switch (b.t) {
    case 'p': return `<p>${esc(b.texto)}</p>`;
    case 'nota': return b.texto ? `<p class="dc-nota">${esc(b.texto)}</p>` : '';
    case 'ul': return `<ul>${b.itens.map(i => `<li>${dcItem(i)}</li>`).join('')}</ul>`;
    case 'ol': return `<ol>${b.itens.map(i => `<li>${dcItem(i)}</li>`).join('')}</ol>`;
    case 'formula':
      return `<table class="dc-formula"><tbody>${b.linhas.map(l =>
        `<tr><td>${esc(l[0])}</td><td>${esc(l[1])}</td></tr>`).join('')}</tbody></table>`;
    case 'tabela':
      return `<table class="dc-tabela"><thead><tr>${b.colunas.map(c => `<th>${esc(c)}</th>`).join('')}</tr></thead>` +
        `<tbody>${b.linhas.map(l => `<tr>${l.map(c => `<td>${esc(c)}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
    default: return '';
  }
}

// o mesmo conteúdo em texto puro: serve à busca e ao botão Copiar texto
function dcTexto(secoes) {
  const item = i => Array.isArray(i) ? `${i[0]} ${i[1]}` : i;
  return secoes.map(s => [s.titulo.toUpperCase()].concat(s.blocos.map(b => {
    switch (b.t) {
      case 'p': return b.texto;
      case 'nota': return b.texto ? `Obs.: ${b.texto}` : '';
      case 'ul': return b.itens.map(i => `- ${item(i)}`).join('\n');
      case 'ol': return b.itens.map((i, n) => `${n + 1}. ${item(i)}`).join('\n');
      case 'formula': return b.linhas.map(l => `${l[0]}: ${l[1]}`).join('\n');
      case 'tabela': return [b.colunas.join(' | ')].concat(b.linhas.map(l => l.join(' | '))).join('\n');
      default: return '';
    }
  })).filter(Boolean).join('\n\n')).join('\n\n\n');
}

function dcRender() {
  const doc = state.dc.doc;
  const corpo = document.getElementById('dc-corpo');
  const info = document.getElementById('dc-info');
  const busca = document.getElementById('dc-busca').value.trim();
  if (!doc) { corpo.innerHTML = ''; info.textContent = ''; return; }
  const termo = dcNorm(busca);
  const vis = doc.secoes.filter(s => !termo || dcNorm(dcTexto([s])).includes(termo));
  state.dc.visiveis = vis;
  corpo.innerHTML = vis.length
    ? vis.map(s => `<details class="dc-sec"${(termo || s.aberta) ? ' open' : ''}><summary>${esc(s.titulo)}</summary>` +
        `${s.blocos.map(dcBloco).join('')}</details>`).join('')
    : '<p class="muted">Nada na documentação bate com essa busca.</p>';
  info.textContent = `${doc.titulo} · ${doc.fonte}` +
    (termo ? ` · ${vis.length} de ${doc.secoes.length} seções com "${busca}"` : '');
  document.getElementById('btn-dc-copiar').disabled = !vis.length;
}

async function dcCarregar() {
  if (!state.dc.contrato) return;
  const cid = state.dc.contrato;
  const doc = await call(() => api().documentacao_obter(cid));
  if (!doc) return;
  state.dc.doc = doc;
  dcRender();
}

// Abrir a aba: monta o filtro de contrato (uma vez) e carrega a documentação do selecionado
async function dcOnOpen() {
  if (!state.dc.lista.length) {
    const r = await call(() => api().documentacao_listar());
    if (!r) return;
    state.dc.lista = r.contratos;
    const sel = document.getElementById('dc-contrato');
    sel.innerHTML = r.contratos.length
      ? r.contratos.map(c => `<option value="${esc(c.id)}">${esc(c.nome)} (${esc(c.id)})</option>`).join('')
      : '<option value="">Nenhum contrato documentado</option>';
    sel.disabled = !r.contratos.length;
    state.dc.contrato = r.contratos.length ? r.contratos[0].id : null;
  }
  if (!state.dc.doc) await dcCarregar();
}

function dcOnContrato() {
  state.dc.contrato = document.getElementById('dc-contrato').value || null;
  state.dc.doc = null;
  dcCarregar();
}

async function dcCopiar() {
  const ok = await copyText(dcTexto(state.dc.visiveis || []));
  toast(ok ? 'Documentação copiada' : 'Falha ao copiar', ok ? 'success' : 'error');
}

// --- seletor de mês ---
// Popula todos os <select class="sel-mes"> (dashboard + faturas) a partir de
// state.mesesDisponiveis, marcando o mês selecionado.
function renderMesSelectors() {
  const sel = state.mesSelecionado;
  const opts = state.mesesDisponiveis.map(m => {
    const ativo = sel && m.ano === sel.ano && m.mes === sel.mes ? ' selected' : '';
    return `<option value="${mesKey(m)}"${ativo}>${mesLabel(m)}</option>`;
  }).join('');
  document.querySelectorAll('.sel-mes').forEach(el => { el.innerHTML = opts; });
}

// Garante que a lista de meses foi carregada (uma vez). A base do backend é
// cacheada, então isso só bate no Snowflake na primeira chamada.
async function ensureMeses() {
  if (state.mesesDisponiveis.length) return;
  const meses = await call(() => api().meses_disponiveis());
  if (!meses) return;
  state.mesesDisponiveis = meses;
  // se o mês selecionado sumiu da base (ou ainda não há um), cai no corrente
  const cur = state.mesSelecionado;
  const existe = cur && meses.some(m => m.ano === cur.ano && m.mes === cur.mes);
  if (!existe) state.mesSelecionado = mesAtualValor();
  renderMesSelectors();
}

function reloadActiveView() {
  const active = document.querySelector('.nav-btn.active').dataset.view;
  if (active === 'dashboard') loadDashboard();
  else if (active === 'faturas') loadFaturas();
  else if (active === 'emaberto') loadEmAberto();
}

// troca de mês em qualquer um dos seletores → sincroniza os demais e recarrega
function onMesChange(e) {
  const [ano, mes] = e.target.value.split('-').map(Number);
  state.mesSelecionado = { ano, mes };
  document.querySelectorAll('.sel-mes').forEach(el => { el.value = e.target.value; });
  reloadActiveView();
}

async function loadDashboard() {
  console.log('[loadDashboard] carregando faturas...');
  await ensureMeses();
  const m = mesArgs();
  const fat = await call(() => api().carregar_faturas(m.ano, m.mes, false));
  console.log('[loadDashboard] faturas retornou:', fat ? fat.length + ' registros' : 'null');
  if (!fat) return;
  state.faturas = fat;

  console.log('[loadDashboard] chamando resumo_dashboard...');
  const resumo = await call(() => api().resumo_dashboard(m.ano, m.mes));
  console.log('[loadDashboard] resumo retornou:', resumo);
  if (!resumo) return;

  // Série dos 12 meses até o escolhido (rodapé dos cards). Falha aqui não derruba o Dashboard: os
  // cards saem sem rodapé, como antes.
  let serie = null;
  try {
    const r = await api().serie_dashboard(m.ano, m.mes, 12);
    if (r && r.ok) serie = r.data;
    else console.warn('[loadDashboard] série dos cards indisponível:', r && r.error);
  } catch (e) { console.warn('[loadDashboard] série dos cards falhou:', e); }

  // `chip` é o filtro que a lista de Faturas assume ao clicar no card. O dashboard
  // é só o placar; a lista de qualquer número mora em Faturas.
  // Vencidas e "vence ≤2d" olham a janela inteira de "Em aberto", não só o mês do seletor: a
  // fatura de outubro vencida não pode sumir do placar em novembro. Esses dois cards levam para
  // a página Em aberto; se a busca da janela falhar, caem nos números do mês (comportamento antigo).
  const ea = await fetchEmAberto();
  const doMes = { vencidas: resumo.vencidas, vencidasValor: resumo.vencidas_valor,
                  venceLogo: resumo.vence_logo, venceLogoValor: resumo.vence_logo_valor };
  const nVenc = ea ? ea.filter(emAbertoPred('vencidas')) : null;
  const nLogo = ea ? ea.filter(emAbertoPred('vence_logo')) : null;
  const somaValor = xs => xs.reduce((s, x) => s + (x['Valor Fatura'] ?? 0), 0);
  const janela = `últimos ${state.emAbertoMeses} meses`;
  const fimDeSemana = 'Vencimento em sábado ou domingo vale até a segunda.';
  const cardVencidas = ea
    ? { label: 'Vencidas', icone: 'cal-x', tom: 'ruim', value: nVenc.length, sub: `${brl(somaValor(nVenc))} · ${janela}`,
        view: 'emaberto', chip: 'vencidas', dica: 'Ver na página Em aberto (todos os meses da janela)',
        ajuda: `O prazo de pagar (vencimento da fatura) passou e não há pagamento, em qualquer mês de chegada dos ${janela}. ${fimDeSemana}` }
    : { label: 'Vencidas', icone: 'cal-x', tom: 'ruim', value: doMes.vencidas, sub: brl(doMes.vencidasValor), chip: 'vencidas',
        ajuda: `O prazo de pagar (vencimento da fatura) passou e não há pagamento. Só o mês escolhido: a janela do Em aberto não carregou. ${fimDeSemana}` };
  const cardVenceLogo = ea
    ? { label: 'Vence em até 2 dias', icone: 'cal-alerta', tom: 'aviso', value: nLogo.length, sub: `${brl(somaValor(nLogo))} · ${janela}`,
        view: 'emaberto', chip: 'vence_logo', dica: 'Ver na página Em aberto (todos os meses da janela)',
        ajuda: `Não paga e o prazo de pagar termina em até 2 dias (vencer hoje conta), em qualquer mês de chegada dos ${janela}. ${fimDeSemana}` }
    : { label: 'Vence em até 2 dias', icone: 'cal-alerta', tom: 'aviso', value: doMes.venceLogo, sub: brl(doMes.venceLogoValor), chip: 'vence_logo',
        ajuda: `Não paga e o prazo de pagar termina em até 2 dias (vencer hoje conta). Só o mês escolhido. ${fimDeSemana}` };

  // Dois grupos: a pergunta "chegou?" (contra a Data Esperada) e a pergunta "pagou?" (contra o
  // vencimento). Mesmos números e cliques de antes; o medidor é a fração já resolvida de cada grupo.
  // Rodapé (variação + minilinha) só nos cards que são contagem do mês: "Chega em até 3 dias" só
  // existe no mês aberto (mês fechado não tem pendente), e Vencidas / Vence em até 2 dias são da
  // janela do Em aberto, sem série mensal.
  const daSerie = col => serieDe(serie, col);
  const chegaram = resumo.chegou + resumo.chegou_atrasada;
  const pctChegou = pctDe(chegaram, resumo.total_projetos);
  const aPagarTotal = resumo.pagas + resumo.nao_pagas;   // sem zeradas e canceladas: não há o que pagar
  const pctPago = pctDe(resumo.pagas, aPagarTotal);
  const grupos = [
    { titulo: 'Chegada das faturas', cards: [
      { label: 'Projetos no mês', icone: 'sol', value: resumo.total_projetos, chip: 'all',
        sub: pctChegou == null ? '' : `${chegaram} já chegaram (${pctChegou}%)`, medidor: pctChegou,
        medidorRotulo: 'Faturas que já chegaram', serie: daSerie('total_projetos'),
        ajuda: 'Uma linha por usina no mês escolhido. O medidor é a parte cuja fatura já chegou, no prazo ou atrasada.' },
      { label: 'Chegou', icone: 'inbox', tom: 'bom', value: resumo.chegou, chip: 'chegou', serie: daSerie('chegou'),
        ajuda: 'A fatura chegou até a Data Esperada (o dia do projeto em PROJETOS).' },
      { label: 'Chegou atrasada', icone: 'relogio', tom: 'aviso', value: resumo.chegou_atrasada, chip: 'chegou_atr',
        serie: daSerie('chegou_atrasada'), ajuda: 'A fatura chegou depois da Data Esperada.' },
      { label: 'Atrasadas', icone: 'alerta', tom: 'ruim', value: resumo.atrasadas, chip: 'atrasadas', serie: daSerie('atrasadas'),
        ajuda: 'A fatura ainda não chegou e a Data Esperada já passou.' },
      { label: 'Chega em até 3 dias', icone: 'ampulheta', tom: 'aviso', value: resumo.proximas_vencimento, chip: 'vence3',
        sub: `de ${resumo.pendentes} pendente${resumo.pendentes === 1 ? '' : 's'}`,
        ajuda: 'A fatura ainda não chegou e a Data Esperada é daqui a no máximo 3 dias.' },
    ] },
    { titulo: 'Pagamento', cards: [
      { label: 'Pagas', icone: 'nota', tom: 'bom', value: resumo.pagas, chip: 'pagas',
        sub: pctPago == null ? '' : `${pctPago}% do que há para pagar`, medidor: pctPago,
        medidorRotulo: 'Faturas pagas', serie: daSerie('pagas'),
        ajuda: 'Chegaram e já constam como pagas: data de pagamento no Oracle, PAGAMENTO da usinas_geracao ou parcela "Totalmente paga". O medidor é a parte paga do que precisa ser pago: zeradas e NFFs canceladas ficam fora da conta.' },
      { label: 'A pagar', icone: 'ticket', tom: 'aviso', value: resumo.nao_pagas, chip: 'pagar', serie: daSerie('nao_pagas'),
        ajuda: 'Chegaram e ainda não foram pagas. Fatura zerada e NFF cancelada no Oracle ficam de fora: não há o que pagar.' },
      cardVencidas,
      cardVenceLogo,
      { label: 'Zeradas', icone: 'menos', value: resumo.zeradas, chip: 'zeradas', serie: daSerie('zeradas'),
        ajuda: 'Chegaram com Total Fatura zero no FattureWeb e não foram pagas: não precisam ser pagas.' },
    ] },
  ];
  const el = document.getElementById('cards-dashboard');
  el.innerHTML = grupos.map(g => `<h2>${esc(g.titulo)}</h2><div class="tiles">` +
    g.cards.map(c => tileHTML({
      ...c, attrs: `data-chip="${c.chip}"${c.view ? ` data-view="${c.view}"` : ''}`
    })).join('') + `</div>`).join('');
  el.querySelectorAll('.tile').forEach(card => {
    card.onclick = () => {
      // card de janela (vencidas / vence ≤2d) abre a página Em aberto, não a lista do mês
      if (card.dataset.view === 'emaberto') {
        state.emAbertoChip = card.dataset.chip;
        switchView('emaberto');
        return;
      }
      state.quickFilter = card.dataset.chip;
      // zera os selects pra não cruzar com o filtro do card e devolver menos linhas
      // do que o número clicado
      document.getElementById('filter-text').value = '';
      document.getElementById('filter-status').value = '';
      document.getElementById('filter-pago').value = '';
      document.getElementById('filter-prazo').value = '';
      switchView('faturas');
    };
  });

  renderMudancas();
  fetchLastUpdate();
}

// A aba está no menu? (abas desligadas temporariamente têm o botão comentado no index.html)
const abaLigada = view => !!document.querySelector(`.nav-btn[data-view="${view}"]`);

// --- faixa "o que mudou desde a última abertura" (Dashboard) ---
// 'dd/mm hh:mm' a partir de um ISO local
function fmtQuando(iso) {
  const d = new Date(iso);
  if (isNaN(d)) return iso;
  const p = n => String(n).padStart(2, '0');
  return `${p(d.getDate())}/${p(d.getMonth() + 1)} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

async function renderMudancas() {
  const el = document.getElementById('mudancas-banner');
  let d = null;
  try {
    const r = await api().resumo_mudancas();
    if (r && r.ok) d = r.data;
  } catch (e) { /* aviso informativo: não bloqueia o Dashboard */ }
  state.mudancas = d;
  if (!d) { el.classList.add('hidden'); return; }
  el.classList.remove('hidden', 'quieta');

  if (!d.desde) {  // primeira abertura com o recurso: ainda não há com o que comparar
    el.classList.add('quieta');
    el.textContent = 'A partir da próxima abertura, aqui aparece o que mudou desde a última vez que você abriu o app.';
    return;
  }
  const quando = fmtQuando(d.desde);
  const plural = (q, um, varios) => `${q} ${q === 1 ? um : varios}`;
  const itens = [];
  // Chegaram/pagas/valor abrem o Histórico. Com a aba fora do menu (ver index.html) o item vira texto:
  // um link para uma tela sem botão quebraria o switchView.
  const linkHist = (tipo, texto) => abaLigada('historico') ? `<a data-mud="${tipo}">${texto}</a>` : texto;
  if (d.chegaram) itens.push(linkHist('status', plural(d.chegaram, 'fatura chegou', 'faturas chegaram')));
  if (d.pagas) itens.push(linkHist('pago', plural(d.pagas, 'fatura paga', 'faturas pagas')));
  const venc = d.novas_vencidas || [];
  if (venc.length) {
    const acr = [...new Set(venc.map(v => v.ACRONIMO))];
    const lista = acr.slice(0, 4).join(', ') + (acr.length > 4 ? ` +${acr.length - 4}` : '');
    itens.push(`<a data-mud="vencidas">${plural(venc.length, 'ficou vencida', 'ficaram vencidas')}</a> (${lista})`);
  }
  if (d.valor_mudou) itens.push(linkHist('valor', plural(d.valor_mudou, 'valor alterado', 'valores alterados')));

  if (!itens.length) {
    el.classList.add('quieta');
    el.textContent = `Nada mudou desde sua última abertura (${quando}).`;
    return;
  }
  el.innerHTML = `<strong>Desde sua última abertura (${quando}):</strong> ` + itens.join('<span class="sep">·</span>');
}

// "Copiar resumo do dia": o texto é montado no backend (resumo.texto_resumo) com o mês do seletor e a
// janela de Em aberto da tela, e vai para o clipboard — a pessoa cola no Teams.
async function copiarResumoDia() {
  const m = mesArgs();
  const texto = await call(() => api().gerar_resumo_dia(m.ano, m.mes, state.emAbertoMeses));
  if (!texto) return;
  const ok = await copyText(texto);
  toast(ok ? 'Resumo copiado — é só colar no Teams' : 'Falha ao copiar o resumo', ok ? 'success' : 'error');
}

// Clique num item da faixa. Vencidas vai para Em aberto (a lista de trabalho); os demais abrem
// o Histórico já recortado a partir da última abertura e no campo certo.
function abrirMudanca(tipo) {
  const d = state.mudancas;
  if (!d || !d.desde) return;
  if (tipo !== 'vencidas' && !abaLigada('historico')) return;
  if (tipo === 'vencidas') {
    state.emAbertoChip = 'vencidas';
    switchView('emaberto');
    return;
  }
  state.historicoDesde = d.desde;
  state.histPreservarDesde = true;
  // zera os outros filtros para não cruzar com o recorte e devolver menos linhas que o número clicado
  document.getElementById('filter-historico').value = '';
  document.getElementById('filter-hist-mes').value = '';
  document.getElementById('filter-hist-campo').value = { status: 'Status', pago: 'Pago', valor: '__valores' }[tipo] || '';
  switchView('historico');
}

async function loadFaturas() {
  console.log('[loadFaturas] carregando...');
  await ensureMeses();
  const m = mesArgs();
  const fat = await call(() => api().carregar_faturas(m.ano, m.mes, false));
  if (!fat) return;
  state.faturas = fat;
  applyFilters();
  fetchLastUpdate();
  ensureAnotacoes();
}

function renderChips() {
  const el = document.getElementById('faturas-chips');
  if (!el) return;
  el.innerHTML = FATURA_CHIPS.map(c => {
    const n = state.faturas.filter(c.pred).length;
    const active = state.quickFilter === c.key ? ' active' : '';
    return `<button class="chip${active}" data-chip="${c.key}">${c.label}<span class="chip-count">${n}</span></button>`;
  }).join('');
  el.querySelectorAll('.chip').forEach(btn => {
    btn.onclick = () => { state.quickFilter = btn.dataset.chip; applyFilters(); };
  });
}

function applyFilters() {
  const txt = document.getElementById('filter-text').value.toLowerCase();
  const status = document.getElementById('filter-status').value;
  const pago = document.getElementById('filter-pago').value;
  const prazo = document.getElementById('filter-prazo').value;
  const chip = FATURA_CHIPS.find(c => c.key === state.quickFilter) || FATURA_CHIPS[0];

  const filtered = state.faturas.filter(f => {
    if (!chip.pred(f)) return false;
    if (status && f.Status !== status) return false;
    if (pago === 'pago' && !f.Pago) return false;
    if (pago === 'nao-pago' && (f.Pago || f['Fatura Zerada'] || f['NFF Cancelada'])) return false;
    if (pago === 'zerada' && (f.Pago || !f['Fatura Zerada'])) return false;
    if (prazo === 'vence-logo' ? !f['Vence Logo'] : (prazo && f['Situação Prazo'] !== prazo)) return false;
    if (txt) {
      // o código de barras entra na busca: colar o do boleto acha a nota
      const blob = `${f.Projeto} ${f.ACRONIMO} ${f.Distribuidora} ${f.NFF ?? ''} ${f.UC ?? ''} ${f['Código de Barras'] ?? ''}`.toLowerCase();
      if (!blob.includes(txt)) return false;
    }
    return true;
  });
  state.faturasFiltradas = filtered;
  renderChips();
  renderTable('tbl-faturas', filtered, faturaCols(), faturaRowClass);
}

// --- Anotações por fatura (compartilhadas pelo SharePoint) ---
// A tela abre com o que já está no disco deste PC (instantâneo) e sincroniza com o SharePoint em
// seguida, sem travar: a rede pode demorar ou cair, e a coluna Obs não pode esperar por isso.
// Quem escreveu vê a anotação na hora; as outras pessoas, depois do próximo sincronismo
// (abrir o app, botão Atualizar ou auto-atualizar) — não é ao vivo.
function aplicarAnotacoes(d) {
  const mapa = {};
  for (const n of d.notas || []) {
    const k = obsKey(n.acronimo, n.mes_painel);
    if (!mapa[k]) mapa[k] = [];
    mapa[k].push(n);
  }
  state.anotacoes = mapa;
  state.anotStatus = { pendentes: d.pendentes || 0, avisos: d.avisos || [], sincronizado_em: d.sincronizado_em || null };
  rerenderObs();
}

// redesenha a tabela visível e o modal (se aberto) com as anotações atuais
function rerenderObs() {
  const v = (document.querySelector('.nav-btn.active') || {}).dataset;
  if (v && v.view === 'faturas') applyFilters();
  else if (v && v.view === 'emaberto') applyEmAbertoFilters();
  if (state.obsAberta && !document.getElementById('obs-modal').classList.contains('hidden')) renderObs();
}

async function sincronizarAnotacoes() {
  if (state.anotSincronizando) return;
  state.anotSincronizando = true;
  try {
    const r = await api().anotacoes_sincronizar();
    if (r && r.ok) aplicarAnotacoes(r.data);
  } catch (e) { /* sem rede não bloqueia: o que está no disco continua valendo */ }
  finally { state.anotSincronizando = false; }
}

// 1ª vez que uma tela com a coluna Obs abre na sessão: disco agora, SharePoint em seguida
async function ensureAnotacoes() {
  if (state.anotCarregadas) return;
  state.anotCarregadas = true;
  try {
    const r = await api().anotacoes_listar();
    if (r && r.ok) aplicarAnotacoes(r.data);
  } catch (e) { /* idem */ }
  sincronizarAnotacoes();   // de propósito sem await
}

function abrirObs(acr, mes) {
  state.obsAberta = { acr, mes };
  state.obsConfirmar = null;
  document.getElementById('obs-texto').value = '';
  document.getElementById('obs-modal').classList.remove('hidden');
  renderObs();
  document.getElementById('obs-texto').focus();
}

function fecharObs() {
  document.getElementById('obs-modal').classList.add('hidden');
  state.obsAberta = null;
  state.obsConfirmar = null;
}

function renderObs() {
  const { acr, mes } = state.obsAberta;
  document.getElementById('obs-titulo').textContent = `Anotações — ${acr} · ${mesPainelBR(mes)}`;
  const notas = state.anotacoes[obsKey(acr, mes)] || [];
  document.getElementById('obs-lista').innerHTML = notas.length
    ? notas.map(n => {
        const excluir = state.obsConfirmar === n.evento_id
          ? `<span>Excluir mesmo? <button class="obs-excluir" data-obs-del-sim="${esc(n.evento_id)}">Sim</button>` +
            `<button class="obs-excluir" data-obs-del-nao="1">Não</button></span>`
          : `<button class="obs-excluir" data-obs-del="${esc(n.evento_id)}" title="Esconde a anotação para todos">Excluir</button>`;
        const pend = n.pendente ? ` · ${ico('relogio')} só neste PC, ainda não subiu ao SharePoint` : '';
        return `<div class="obs-item${n.pendente ? ' pendente' : ''}">` +
               `<div class="obs-meta"><span>${esc(n.autor || '—')} · ${esc(dataHoraCurta(n.criado_em))}${pend}</span>${excluir}</div>` +
               `<div class="obs-texto">${esc(n.texto)}</div></div>`;
      }).join('')
    : '<p class="muted">Nenhuma anotação ainda para esta fatura neste mês.</p>';

  const st = state.anotStatus;
  const el = document.getElementById('obs-status');
  if (st.avisos && st.avisos.length) {
    el.className = 'muted obs-status aviso';
    el.textContent = '⚠ ' + st.avisos[0];
  } else {
    el.className = 'muted obs-status';
    el.textContent = st.sincronizado_em
      ? `Sincronizado com o SharePoint às ${dataHoraCurta(st.sincronizado_em).slice(-5)}. As anotações de outras pessoas aparecem depois do próximo sincronismo (botão Atualizar).`
      : 'Ainda não sincronizado com o SharePoint nesta sessão.';
  }
}

function avisoGravacao(r) {
  if (r.status === 'ok') return ['Anotação enviada ao SharePoint', 'success'];
  return ['Anotação salva neste PC — sobe ao SharePoint no próximo sincronismo', ''];
}

async function salvarObs() {
  if (!state.obsAberta) return;
  const campo = document.getElementById('obs-texto');
  const texto = campo.value.trim();
  if (!texto) { toast('Escreva a anotação antes de salvar', 'error'); return; }
  const { acr, mes } = state.obsAberta;
  const r = await call(() => api().anotacao_salvar(acr, mes, texto));
  if (!r) return;               // o erro já virou toast; o texto digitado continua no campo
  campo.value = '';
  aplicarAnotacoes(r);
  toast(...avisoGravacao(r));
}

async function excluirObs(eventoId) {
  state.obsConfirmar = null;
  const r = await call(() => api().anotacao_excluir(eventoId));
  if (!r) { renderObs(); return; }
  aplicarAnotacoes(r);
  toast(...avisoGravacao(r));
}

// --- Em aberto - Usinas ---
// Vencidas e "vence ≤2d" de todos os meses da janela. Mesmas regras dos chips homônimos de
// Faturas (FATURA_CHIPS): a diferença é só o recorte — aqui não é por mês de chegada.
const EM_ABERTO_CHIPS = [
  { key: 'all',        label: 'Todas',     pred: () => true },
  { key: 'vencidas',   label: 'Vencidas',  pred: f => f['Situação Prazo'] === 'Vencida' },
  { key: 'vence_logo', label: 'Vence ≤2d', pred: f => !!f['Vence Logo'] },
  { key: 'obs',        label: 'Com obs',   pred: f => notasDe(f).length > 0 }
];
const emAbertoPred = key => EM_ABERTO_CHIPS.find(c => c.key === key).pred;

// busca a lista da janela atual e guarda em state; devolve a lista, ou null se falhou
async function fetchEmAberto() {
  const lista = await call(() => api().carregar_em_aberto(state.emAbertoMeses));
  if (!lista) return null;
  state.emAberto = lista;
  return lista;
}

// 'AAAA-MM' -> 'MM/AAAA'
const mesPainelCurto = v => v ? `${v.slice(5, 7)}/${v.slice(0, 4)}` : '—';

function emAbertoCols() {
  // reaproveita a renderização das colunas de Faturas (NFF com cópia, Vencimento em vermelho,
  // Valor Oracle com ⚠ de divergência) em vez de duplicá-la
  const f = Object.fromEntries(faturaCols().map(c => [c.key, c]));
  return [
    { key: 'Mês Painel', label: 'Mês', render: v => mesPainelCurto(v) },
    f['Projeto'], f['ACRONIMO'], f['Distribuidora'],
    f['Competência'],
    f['NFF'], f['UC'],
    f['Vencimento'],
    { key: 'Dias Prazo', label: 'Prazo em dias',
      sortValue: row => row['Dias Prazo'] ?? 0,
      render: (v, row) => {
        if (v == null) return '—';
        if (row['Situação Prazo'] === 'Vencida') {
          return `<span class="status status-vencida">${Math.abs(v)} d de atraso</span>`;
        }
        return v === 0
          ? `<span class="status status-nao-pago">vence hoje</span>`
          : `<span class="status status-nao-pago">vence em ${v} d</span>`;
      }
    },
    { key: 'Valor Fatura', label: 'Valor Fatura', render: v => v == null ? '—' : brl(v) },
    f['Valor Oracle'],
    f['Fatura ID'],
    f['Obs']
  ];
}

function renderEmAbertoCards() {
  const venc = state.emAberto.filter(emAbertoPred('vencidas'));
  const logo = state.emAberto.filter(emAbertoPred('vence_logo'));
  const soma = xs => xs.reduce((s, x) => s + (x['Valor Fatura'] ?? 0), 0);
  const cards = [
    { label: 'Vencidas', icone: 'cal-x', tom: 'ruim', value: venc.length, sub: brl(soma(venc)), chip: 'vencidas',
      ajuda: 'O prazo de pagar (vencimento da fatura) passou e não há pagamento. Vencimento em sábado ou domingo vale até a segunda.' },
    { label: 'Vence em até 2 dias', icone: 'cal-alerta', tom: 'aviso', value: logo.length, sub: brl(soma(logo)), chip: 'vence_logo',
      ajuda: 'Não paga e o prazo de pagar termina em até 2 dias (vencer hoje conta).' },
    { label: 'Total em aberto', icone: 'ticket', value: state.emAberto.length, sub: brl(soma(state.emAberto)), chip: 'all',
      ajuda: 'Vencidas mais as que vencem em até 2 dias, de todos os meses de chegada da janela.' }
  ];
  const el = document.getElementById('cards-em-aberto');
  // clique = o chip homônimo (mesma regra), como os cards do Dashboard fazem com a lista de Faturas
  el.innerHTML = cards.map(c => tileHTML({ ...c, attrs: `data-chip="${c.chip}"`, dica: 'Filtrar a lista' })).join('');
  el.querySelectorAll('.tile').forEach(card => {
    card.onclick = () => { state.emAbertoChip = card.dataset.chip; applyEmAbertoFilters(); };
  });
}

function renderEmAbertoChips() {
  const el = document.getElementById('em-aberto-chips');
  el.innerHTML = EM_ABERTO_CHIPS.map(c => {
    const n = state.emAberto.filter(c.pred).length;
    const active = state.emAbertoChip === c.key ? ' active' : '';
    return `<button class="chip${active}" data-chip="${c.key}">${c.label}<span class="chip-count">${n}</span></button>`;
  }).join('');
  el.querySelectorAll('.chip').forEach(btn => {
    btn.onclick = () => { state.emAbertoChip = btn.dataset.chip; applyEmAbertoFilters(); };
  });
}

function applyEmAbertoFilters() {
  const txt = document.getElementById('filter-em-aberto').value.toLowerCase();
  const pred = emAbertoPred(state.emAbertoChip);
  state.emAbertoFiltradas = state.emAberto.filter(f => {
    if (!pred(f)) return false;
    if (txt) {
      const blob = `${f.Projeto} ${f.ACRONIMO} ${f.Distribuidora} ${f.NFF ?? ''} ${f.UC ?? ''}`.toLowerCase();
      if (!blob.includes(txt)) return false;
    }
    return true;
  });
  renderEmAbertoCards();
  renderEmAbertoChips();
  renderTable('tbl-em-aberto', state.emAbertoFiltradas, emAbertoCols(), faturaRowClass);
}

async function loadEmAberto() {
  document.getElementById('sel-em-aberto-meses').value = String(state.emAbertoMeses);
  if (!await fetchEmAberto()) return;
  applyEmAbertoFilters();
  fetchLastUpdate();
  ensureAnotacoes();
}

function exportarEmAberto() {
  const linhas = state.emAbertoFiltradas.map(f => ({
    'Mês (chegada)': mesPainelCurto(f['Mês Painel']),
    'Projeto': f.Projeto,
    'Acrônimo': f.ACRONIMO,
    'Distribuidora': f.Distribuidora,
    'Competência': f['Competência'],
    'NFF': f.NFF,
    'UC': f.UC,
    'Vencimento': f.Vencimento,
    'Prazo Pagamento': f['Prazo Pagamento'],
    'Situação Prazo': f['Situação Prazo'],
    'Dias Prazo': f['Dias Prazo'],
    'Valor Fatura': f['Valor Fatura'],
    'Total Fatura': f['Total Fatura'],
    'Valor Oracle': f['Valor Oracle'],
    'Divergência Valor': f['Divergência Valor'],
    'Fatura ID': f['Fatura ID'],
    'Observações': obsParaExcel(f)
  }));
  const fmt = iso => iso ? new Date(iso).toLocaleString('pt-BR') : 'sem carga';
  const chip = EM_ABERTO_CHIPS.find(c => c.key === state.emAbertoChip) || EM_ABERTO_CHIPS[0];
  const busca = document.getElementById('filter-em-aberto').value.trim();
  const info = [
    ['Exportado em', new Date().toLocaleString('pt-BR')],
    ['Base consultada no Snowflake em', fmt(state.lastUpdateTs)],
    ['FattureWeb no Snowflake até (última carga)', state.lastLoadFw ? fmt(state.lastLoadFw) : 'indisponível'],
    ['Janela (meses de chegada, contando o corrente)', state.emAbertoMeses],
    ['Linhas exportadas', state.emAbertoFiltradas.length],
    ['Linhas da janela (sem filtro)', state.emAberto.length],
    ['Filtro rápido (chip)', chip.label],
    ['Busca', busca || '(vazia)'],
    ['Anotações sincronizadas com o SharePoint em', state.anotStatus.sincronizado_em ? fmt(state.anotStatus.sincronizado_em) : 'não sincronizadas'],
  ];
  exportar(linhas, `em_aberto_${hojeStr()}.xlsx`, 'faturas em aberto', info);
}

async function loadNffs() {
  console.log('[loadNffs] carregando...');
  const data = await call(() => api().listar_nffs());
  if (!data) return;
  state.nffs = data;
  document.getElementById('nff-count').textContent = `${data.length} registros`;
  applyNffFilter();
}

function applyNffFilter() {
  const q = document.getElementById('search-nff').value.toLowerCase();
  const filtered = q ? state.nffs.filter(n => n.numero_nff.toLowerCase().includes(q)) : state.nffs;
  state.nffsFiltradas = filtered;
  renderTable('tbl-nffs', filtered, [
    { key: 'numero_nff', label: 'Número NFF', render: v => copyCell(v) },
    { key: 'data_envio', label: 'Data Registro', render: v => v ? new Date(v).toLocaleString('pt-BR') : '—' }
  ]);
}

async function processarExcel() {
  const log = document.getElementById('excel-log');
  log.textContent = 'Processando...';
  const r = await call(() => api().processar_excel());
  if (!r) { log.textContent = 'Falha.'; return; }
  log.textContent = [
    `Total NFFs na planilha: ${r.total_planilha}`,
    `Já registradas: ${r.ja_registradas}`,
    `Novas detectadas: ${r.novas}`,
    `Inseridas no banco: ${r.inseridas.length}`,
    '',
    r.inseridas.length ? 'Inseridas:' : '',
    ...r.inseridas.map(n => `  ✔ ${n}`)
  ].join('\n');
  toast(`${r.inseridas.length} NFFs inseridas`, 'success');
}

// --- exportação Excel ---
function hojeStr() {
  const d = new Date();
  const p = n => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

async function exportar(linhas, nomeSugerido, label, info) {
  if (!linhas || !linhas.length) { toast(`Sem ${label} para exportar`, 'error'); return; }
  const r = await call(() => api().exportar_excel(linhas, nomeSugerido, info || null));
  if (!r) return;
  if (r.cancelado) return;
  toast(`${r.linhas} ${label} exportadas`, 'success');
}

function exportarFaturas() {
  const linhas = state.faturasFiltradas.map(f => ({
    'Projeto': f.Projeto,
    'Acrônimo': f.ACRONIMO,
    'Distribuidora': f.Distribuidora,
    'Forma Recebimento': f['Forma Recebimento'],
    'Data Esperada': f['Data Esperada'],
    'Data Chegada': f['Data Chegada'],
    'Competência': f['Competência'],
    'Dias Restantes': f['Dias Restantes'],
    'Status': f.Status,
    'NFF': f.NFF,
    'UC': f.UC,
    'Pago': f.Pago ? 'Sim' : (f['Fatura Zerada'] ? 'Zerada' : (f['NFF Cancelada'] ? 'Cancelada' : 'Não')),
    'Data Pagamento': f['Data Pagamento'],
    // vencimento impresso na fatura e o prazo efetivo (fim de semana vale até segunda)
    'Vencimento': f.Vencimento,
    'Prazo Pagamento': f['Prazo Pagamento'],
    'Situação Prazo': f['Situação Prazo'],
    'Dias Prazo': f['Dias Prazo'],
    'Valor Fatura': f['Valor Fatura'],
    // rastro de qual fonte confirmou o pagamento — ORACLE_INSTALLMENT = data aproximada
    'Fonte Pagamento': f['Fonte Pagamento'],
    // faturas que chegaram no mesmo mês e não são a exibida (o painel é 1 linha/projeto)
    'Faturas no Mês': f['Faturas no Mês'],
    'NFF Adicionais': f['NFF Adicionais'],
    'Fatura ID': f['Fatura ID'],
    'Total Fatura': f['Total Fatura'],
    // valor da MESMA nota no Oracle + a diferença contra o FattureWeb
    'Valor Oracle': f['Valor Oracle'],
    'Divergência Valor': f['Divergência Valor'],
    // geração da USINA no mês (usinas_geracao); vazia em nota do suplemento. Números como número
    // no Excel (nada de texto BR), e o flag de saldo por extenso porque o crédito sai sem o ⚠
    'Mês Geração': f['Mês Geração'],
    'Injetado Fatura (kWh)': f['Injetado Fatura (kWh)'],
    'Consumo Usina Fatura (kWh)': f['Consumo Usina Fatura (kWh)'],
    'Saldo Acumulado Fatura (kWh)': f['Saldo Acumulado Fatura (kWh)'],
    'Injetado Manual (kWh)': f['Injetado Manual (kWh)'],
    'Consumo Usina Manual (kWh)': f['Consumo Usina Manual (kWh)'],
    'Saldo Acumulado Manual (kWh)': f['Saldo Acumulado Manual (kWh)'],
    'Crédito Disponível (kWh)': f['Crédito Disponível (kWh)'],
    'Saldo Inconsistente': f['Saldo Inconsistente'] == null ? null : (f['Saldo Inconsistente'] ? 'Sim' : 'Não'),
    // 47/48 dígitos como TEXTO (o Excel arredondaria um número de 47 dígitos); coluna nova entra no fim
    'Código de Barras': f['Código de Barras'],
    // anotações da equipe (compartilhadas pelo SharePoint) — coluna nova entra no fim
    'Observações': obsParaExcel(f)
  }));
  exportar(linhas, `faturas_${hojeStr()}.xlsx`, 'faturas', infoExportFaturas());
}

// Aba "Info" do export de Faturas: de que momento é a base e o que estava filtrado.
// O export é o retrato da TELA (base cacheada + filtros), então sem isso o arquivo não
// responde "por que essa NFF não aparece?" — base antiga ou filtro ativo.
function infoExportFaturas() {
  const fmt = iso => iso ? new Date(iso).toLocaleString('pt-BR') : 'sem carga';
  const sel = id => {
    const el = document.getElementById(id);
    return el && el.value ? el.options[el.selectedIndex].text : '(todos)';
  };
  const m = mesArgs();
  const chip = FATURA_CHIPS.find(c => c.key === state.quickFilter) || FATURA_CHIPS[0];
  const busca = document.getElementById('filter-text').value.trim();
  return [
    ['Exportado em', new Date().toLocaleString('pt-BR')],
    ['Base consultada no Snowflake em', fmt(state.lastUpdateTs)],
    ['FattureWeb no Snowflake até (última carga)', state.lastLoadFw ? fmt(state.lastLoadFw) : 'indisponível'],
    ['Mês do painel (por chegada)', `${String(m.mes).padStart(2, '0')}/${m.ano}`],
    ['Linhas exportadas', state.faturasFiltradas.length],
    ['Linhas do mês (sem filtro)', state.faturas.length],
    ['Filtro rápido (chip)', chip.label],
    ['Busca', busca || '(vazia)'],
    ['Filtro Status', sel('filter-status')],
    ['Filtro Pago', sel('filter-pago')],
    ['Filtro Prazo', sel('filter-prazo')],
    // "por que a anotação X não aparece?" — anotação de outra pessoa só entra depois do sincronismo
    ['Anotações sincronizadas com o SharePoint em', state.anotStatus.sincronizado_em ? fmt(state.anotStatus.sincronizado_em) : 'não sincronizadas'],
  ];
}

function exportarNffs() {
  const linhas = state.nffsFiltradas.map(n => ({
    'Número NFF': n.numero_nff,
    'Data Registro': n.data_envio ? new Date(n.data_envio).toLocaleString('pt-BR') : ''
  }));
  exportar(linhas, `nffs_${hojeStr()}.xlsx`, 'NFFs');
}

async function copiarNffsLista() {
  const linhas = state.nffsFiltradas.map(n => n.numero_nff);
  if (!linhas.length) { toast('Nenhuma NFF para copiar', 'error'); return; }
  const ok = await copyText(linhas.join('\n'));
  toast(ok ? `${linhas.length} NFFs copiadas` : 'Falha ao copiar', ok ? 'success' : 'error');
}

// --- atualização / auto-refresh ---
let autoRefreshTimer = null;

function relTime(iso) {
  if (!iso) return 'Sem dados carregados';
  const min = Math.floor((Date.now() - new Date(iso).getTime()) / 60000);
  if (min < 1) return 'Atualizado agora';
  if (min < 60) return `Atualizado há ${min} min`;
  const h = Math.floor(min / 60);
  return `Atualizado há ${h}h${String(min % 60).padStart(2, '0')}`;
}

// "FW no Snowflake: hoje 13:12" / "FW no Snowflake: 24/11 17:12". O horário já vem em BRT.
function fmtCargaFw(iso) {
  if (!iso) return 'FW no Snowflake: indisponível';
  const d = new Date(iso);
  if (isNaN(d)) return 'FW no Snowflake: indisponível';
  const hm = d.toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
  const hoje = d.toDateString() === new Date().toDateString();
  const dia = hoje ? 'hoje' : d.toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' });
  return `FW no Snowflake: ${dia} ${hm}`;
}

function renderLastUpdate() {
  document.getElementById('last-update').textContent = relTime(state.lastUpdateTs);
  document.getElementById('last-load-fw').textContent = fmtCargaFw(state.lastLoadFw);
}

async function fetchLastUpdate() {
  try {
    const r = await api().ultima_atualizacao();
    if (r && r.ok) {
      state.lastUpdateTs = r.data.ts;
      state.lastLoadFw = r.data.carga_fw || null;
      renderLastUpdate();
    }
  } catch (e) { /* não bloqueia a UI */ }
}

async function refreshData() {
  const active = document.querySelector('.nav-btn.active').dataset.view;
  // Faturas Parceiro lê a planilha de contratos, não o Snowflake — recarregar a
  // base aqui seria uma consulta cara que não alimenta nada desta aba.
  if (active === 'parceiros') {
    state.mesesParceiro = [];
    await loadParceiros(true);
    toast('Planilha recarregada', 'success');
    return;
  }
  // Quick Invoices tem busca própria e a pessoa trabalha em cima de uma SELEÇÃO. Refazer a
  // busca aqui (e o auto-atualizar de 15 min cai neste caminho) apagaria as marcações sem
  // aviso — a busca é sempre um clique em "Buscar".
  if (active === 'quickinvoices') {
    toast('Nesta tela a busca é pelo botão Buscar — a seleção foi mantida.');
    return;
  }
  // Contratos tem o próprio botão Validar (lê outra view, pesada); recarregar a base das NFFs aqui
  // não atualizaria nada desta tela, e o auto-atualizar não deve disparar a validação sozinho.
  if (active === 'contratos') {
    toast('Nesta tela a leitura é pelo botão Validar.');
    return;
  }
  if (active === 'documentacoes') {
    toast('Esta tela é conteúdo fixo: não há o que atualizar.');
    return;
  }
  // O histórico lê o SQLite local, que só ganha linha quando a base recarrega.
  // Reconsultar o banco aqui é barato e é o que o usuário espera; puxar o
  // Snowflake de novo não traria nada que ele já não tenha escrito.
  if (active === 'historico') {
    await loadHistorico();
    toast('Histórico recarregado', 'success');
    return;
  }
  const m = mesArgs();
  // force_refresh recarrega a base (Snowflake); demais chamadas reusam o cache
  await call(() => api().carregar_faturas(m.ano, m.mes, true));
  state.mesesDisponiveis = [];  // base pode ter meses novos → recomputa o seletor
  await fetchLastUpdate();
  // As anotações são compartilhadas pelo SharePoint: Atualizar também traz as que outras pessoas
  // escreveram (e sobe as pendentes deste PC). Antes do switchView, para a tabela já sair com elas.
  showLoading(true);
  try { await sincronizarAnotacoes(); } finally { showLoading(false); }
  switchView(active);
  const semSync = state.anotStatus.avisos.length > 0;
  toast(semSync ? 'Dados atualizados — as anotações não sincronizaram (abra uma anotação para ver o aviso)'
                : 'Dados e anotações atualizados', semSync ? 'error' : 'success');
}

function setAutoRefresh(on) {
  if (autoRefreshTimer) { clearInterval(autoRefreshTimer); autoRefreshTimer = null; }
  if (on) autoRefreshTimer = setInterval(refreshData, 15 * 60 * 1000);
}

// --- configuração / arquivo ---
async function carregarConfig() {
  const cfg = await call(() => api().obter_config());
  if (!cfg) return;
  document.getElementById('excel-path').textContent = cfg.arquivo_excel || '—';
}

async function escolherArquivo() {
  const r = await call(() => api().selecionar_arquivo_excel());
  if (!r || r.cancelado) return;
  document.getElementById('excel-path').textContent = r.arquivo_excel;
  toast('Arquivo selecionado', 'success');
}

// --- navegação ---
function switchView(view) {
  document.querySelectorAll('.view').forEach(v => v.classList.remove('active'));
  document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
  document.getElementById('view-' + view).classList.add('active');
  document.querySelector(`.nav-btn[data-view="${view}"]`).classList.add('active');

  if (view === 'dashboard') loadDashboard();
  if (view === 'faturas') loadFaturas();
  if (view === 'emaberto') loadEmAberto();
  if (view === 'parceiros') loadParceiros();
  if (view === 'quickinvoices') qiOnOpen();
  if (view === 'contratos') ctOnOpen(); // monta o seletor (sem Snowflake); a leitura só no Validar
  if (view === 'documentacoes') dcOnOpen(); // conteúdo estático, sem banco
  if (view === 'historico') {
    // o recorte "desde a última abertura" só vale quando se chega por um link da faixa do Dashboard
    if (!state.histPreservarDesde) state.historicoDesde = null;
    state.histPreservarDesde = false;
    loadHistorico();
  }
  if (view === 'nffs') loadNffs();
  if (view === 'excel') carregarConfig();
}

// --- init ---
function init() {
  console.log('[init] iniciando UI');
  try {
    document.querySelectorAll('.nav-btn').forEach(btn => {
      btn.onclick = () => switchView(btn.dataset.view);
    });
    // ícones do HTML (menu, botões): <span data-icone="nome">
    document.querySelectorAll('[data-icone]').forEach(s => { s.innerHTML = icone(s.dataset.icone); });
    // card é role=button: Enter/Espaço fazem o mesmo que o clique
    document.addEventListener('keydown', e => {
      if ((e.key === 'Enter' || e.key === ' ') && e.target.classList && e.target.classList.contains('tile')) {
        e.preventDefault();
        e.target.click();
      }
    });
    document.getElementById('btn-refresh').onclick = refreshData;
    document.getElementById('chk-auto').onchange = e => setAutoRefresh(e.target.checked);
    // mantém o "atualizado há X min" vivo sem rebater na API
    setInterval(renderLastUpdate, 30000);
    document.getElementById('filter-text').oninput = applyFilters;
    document.getElementById('filter-status').onchange = applyFilters;
    document.getElementById('filter-pago').onchange = applyFilters;
    document.getElementById('filter-prazo').onchange = applyFilters;
    document.querySelectorAll('.sel-mes').forEach(el => { el.onchange = onMesChange; });
    // Em aberto: a janela de meses é consultada de novo (barato, sobre a base cacheada)
    document.getElementById('sel-em-aberto-meses').onchange = e => {
      state.emAbertoMeses = Number(e.target.value);
      loadEmAberto();
    };
    document.getElementById('filter-em-aberto').oninput = applyEmAbertoFilters;
    document.getElementById('btn-export-em-aberto').onclick = exportarEmAberto;
    document.getElementById('filter-parceiros').oninput = applyParceiroFilters;
    document.getElementById('btn-export-parceiros').onclick = exportarParceiros;
    document.querySelectorAll('.sel-mes-parc').forEach(el => {
      el.onchange = e => {
        const [ano, mes] = e.target.value.split('-').map(Number);
        state.mesParceiroSelecionado = { ano, mes };
        renderMesParceiroSelector();
        loadParceiros();
      };
    });
    // Diferente dos outros filtros (locais), este consulta o banco — debounce
    // pra não disparar uma query por tecla digitada.
    let histTimer = null;
    document.getElementById('filter-historico').oninput = () => {
      clearTimeout(histTimer);
      histTimer = setTimeout(loadHistorico, 300);
    };
    document.getElementById('filter-hist-campo').onchange = applyHistoricoFilter;
    // Reconsulta o banco (o corte do mês é no SQL), como o check de carga inicial.
    document.getElementById('filter-hist-mes').onchange = loadHistorico;
    document.getElementById('filter-hist-limite').onchange = loadHistorico;
    // Este reconsulta o banco (o corte é no SQL), diferente do filtro de campo.
    document.getElementById('chk-carga-inicial').onchange = loadHistorico;
    document.getElementById('btn-export-historico').onclick = exportarHistorico;
    document.getElementById('btn-hist-desde-limpar').onclick = () => {
      state.historicoDesde = null;
      document.getElementById('filter-hist-campo').value = '';
      loadHistorico();
    };
    document.getElementById('btn-copiar-resumo').onclick = copiarResumoDia;
    // faixa "o que mudou" do Dashboard (os itens são re-renderizados, então delegação)
    document.getElementById('mudancas-banner').onclick = e => {
      const a = e.target.closest('[data-mud]');
      if (a) abrirMudanca(a.dataset.mud);
    };

    // Quick Invoices Usinas
    document.getElementById('btn-qi-buscar').onclick = qiBuscar;
    ['qi-dias', 'qi-ate'].forEach(id => {
      document.getElementById(id).onkeydown = e => { if (e.key === 'Enter') qiBuscar(); };
    });
    document.getElementById('qi-dias').oninput = qiRenderPresets;
    document.getElementById('qi-filter-text').oninput = qiAplicarFiltros;
    document.getElementById('btn-qi-sel-novas').onclick = qiSelecionarNovas;
    document.getElementById('btn-qi-sel-limpar').onclick = qiLimparSelecao;
    document.getElementById('btn-export-qi').onclick = exportarQi;

    // Contratos (a leitura no Snowflake só acontece no clique em Validar)
    document.getElementById('btn-ct-validar').onclick = ctValidar;
    document.getElementById('btn-export-ct').onclick = exportarContratos;
    document.getElementById('ct-contrato').onchange = ctOnContrato;
    document.getElementById('tbl-ct').onclick = ctOnLinha;

    // Documentações (conteúdo estático: nenhuma leitura no Snowflake)
    document.getElementById('dc-contrato').onchange = dcOnContrato;
    document.getElementById('dc-busca').oninput = dcRender;
    document.getElementById('btn-dc-copiar').onclick = dcCopiar;
    document.getElementById('btn-qi-enviar').onclick = qiPedirEnvio;
    document.getElementById('qi-modal-cancelar').onclick = qiFecharModal;
    document.getElementById('qi-modal-ok').onclick = qiConfirmarEnvio;
    document.addEventListener('keydown', e => {
      if (e.key !== 'Escape') return;
      qiFecharModal();
      // Esc não descarta uma anotação que a pessoa está digitando
      if (!document.getElementById('obs-texto').value.trim()) fecharObs();
    });

    // Anotações por fatura: a tabela é re-renderizada a cada filtro/sync, então delegação
    document.addEventListener('click', e => {
      const c = e.target.closest('[data-obs-acr]');
      if (c) { abrirObs(c.dataset.obsAcr, c.dataset.obsMes); return; }
      const del = e.target.closest('[data-obs-del]');
      if (del) { state.obsConfirmar = del.dataset.obsDel; renderObs(); return; }
      if (e.target.closest('[data-obs-del-nao]')) { state.obsConfirmar = null; renderObs(); return; }
      const sim = e.target.closest('[data-obs-del-sim]');
      if (sim) excluirObs(sim.dataset.obsDelSim);
    });
    document.getElementById('obs-fechar').onclick = fecharObs;
    document.getElementById('obs-salvar').onclick = salvarObs;
    // Ctrl+Enter salva (a anotação pode ter várias linhas, então Enter sozinho quebra linha)
    document.getElementById('obs-texto').onkeydown = e => { if (e.key === 'Enter' && e.ctrlKey) salvarObs(); };
    // checkbox da tabela: a tabela é re-renderizada a cada filtro, então delegação
    document.addEventListener('change', e => {
      const chk = e.target.closest('input[data-qi-sel]');
      if (!chk) return;
      const linha = state.qi.linhas.find(l => l._id === Number(chk.dataset.qiSel));
      if (linha) linha.Selecionada = chk.checked;
      qiAtualizarSelecao();
      // chip "Selecionadas" e o contador dependem da marcação
      qiRenderChips();
    });

    document.getElementById('search-nff').oninput = applyNffFilter;
    document.getElementById('btn-processar').onclick = processarExcel;
    document.getElementById('btn-export-faturas').onclick = exportarFaturas;
    document.getElementById('btn-export-nffs').onclick = exportarNffs;
    document.getElementById('btn-escolher-arquivo').onclick = escolherArquivo;
    document.getElementById('btn-copiar-nffs').onclick = copiarNffsLista;

    // check "Chegou?" — a tabela é re-renderizada a cada filtro, então o handler
    // vive no document em vez de ser religado em cada checkbox.
    document.addEventListener('change', e => {
      const chk = e.target.closest('input[data-chegou]');
      if (!chk) return;
      marcarChegou(chk.dataset.chegou, chk.checked);
    });

    // clique em qualquer célula .copyable copia o valor (delegação de evento)
    document.addEventListener('click', e => {
      const el = e.target.closest('.copyable');
      if (!el || !el.dataset.copy) return;
      copyText(el.dataset.copy).then(ok =>
        toast(ok ? `Copiado: ${el.dataset.copy}` : 'Falha ao copiar', ok ? 'success' : 'error')
      );
    });
  } catch (e) {
    showFatalError('init/wire', e);
    return;
  }

  loadDashboard().catch(e => showFatalError('loadDashboard', e));
}

// Captura erros globais que de outra forma sumiriam
window.addEventListener('error', e => showFatalError('window.error', e.error || e.message));
window.addEventListener('unhandledrejection', e => showFatalError('unhandledrejection', e.reason));

// pywebview pode disparar 'pywebviewready' ANTES deste script registrar o listener.
// Por isso checamos se a API já está disponível e, se sim, iniciamos direto.
// Fallback: se em 8s nada disparou, mostra erro visível em vez de ficar em branco.
let initialized = false;
function tryInit(source) {
  if (initialized) return;
  if (window.pywebview && window.pywebview.api) {
    initialized = true;
    console.log('[init] disparado por:', source);
    init();
  }
}
window.addEventListener('pywebviewready', () => tryInit('pywebviewready'));
document.addEventListener('DOMContentLoaded', () => tryInit('DOMContentLoaded'));
tryInit('inline');
setTimeout(() => {
  if (!initialized) {
    showFatalError('init/timeout', 'window.pywebview.api não ficou disponível em 8s. O backend Python provavelmente não está injetando a API — verifique o terminal onde rodou `python main.py`.');
  }
}, 8000);