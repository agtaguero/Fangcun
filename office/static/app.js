'use strict';
const $ = id => document.getElementById(id);
const localHeaders = {'X-Fangcun': '1'};
const maxPreview = 20 * 1024 * 1024;
const safe = s => String(s ?? '').replace(/[&<>"']/g, c => ({
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;'
} [c]));
const icons = {
  all: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  star: 'M12 2.8l2.95 6 6.6.95-4.78 4.66 1.13 6.57L12 17.88l-5.9 3.1 1.13-6.57-4.78-4.66 6.6-.95z',
  clock: 'M4 10a8.5 8.5 0 1 1 1.3 7M3 5v6h5M12 7v5l3 2',
  flow: 'M3 3h6v6H3zM15 15h6v6h-6zM6 9v6q0 3 3 3h6M14 6h6m-3-3v6',
  sheet: 'M5 3h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2V5q0-2 2-2zM3 9h18M3 15h18M10 9v12',
  doc: 'M6 2h8l5 5v15H5V2h1M13 2v6h6M9 12h6M9 16h4',
  img: 'M5 3h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2V5q0-2 2-2zM3 18l5-5 4 4 4-6 5 6M10 8.5a1.5 1.5 0 1 1-3 0 1.5 1.5 0 1 1 3 0',
  file: 'M2 7V5q0-1 2-1h5l3 3h8q2 0 2 2v10q0 1-2 1H4q-2 0-2-2zM2 10h20',
  media: 'M4 5h10q2 0 2 2v10q0 2-2 2H4q-2 0-2-2V7q0-2 2-2zM16 10l6-3v10l-6-3',
  search: 'M17.5 10.5a7 7 0 1 1-14 0 7 7 0 1 1 14 0zM16 16l5 5',
  add: 'M12 4v16M4 12h16',
  menu: 'M3 5h18M3 12h18M3 19h18',
  close: 'M6 6l12 12M6 18L18 6',
  up: 'M6 15l6-6 6 6',
  down: 'M6 9l6 6 6-6',
  go: 'M9 6l6 6-6 6',
  check: 'M4 13l5 5L20 6',
  help: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 4 3q-1 .5-1 2M12 17h.01',
  info: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 16v-5h-1M12 7.5h.01',
  quit: 'M12 2v9M7 5a9 9 0 1 0 10 0',
  external: 'M13 4h7v7m0-7L10 14m-1-9H4v15h15v-5',
  copy: 'M9 9h12v12H9zM5 15H3V3h12v2',
  upload: 'M3 15v4q0 2 2 2h14q2 0 2-2v-4M12 16V3M6 9l6-6 6 6',
  download: 'M3 15v4q0 2 2 2h14q2 0 2-2v-4M12 3v13M6 10l6 6 6-6',
  merge: 'M5 4v3c0 6 7 3 7 9m7-12v3c0 6-7 3-7 9v5M7 16l5 5 5-5',
  split: 'M12 21v-4c0-6 7-3 7-9V3m-7 14c0-6-7-3-7-9V3M2 6l3-3 3 3m8 0 3-3 3 3',
  reconcile: 'M3 7h17l-4-4m4 4-4 4M21 17H4l4 4m-4-4 4-4',
  dedupe: 'M9 7h11v14H9zM5 17H3V3h12v1M12 14l2 2 3-4',
  filter: 'M2 4h20l-8 9v6l-4 2v-8z',
  summary: 'M3 3v18h18M8 16v-5m5 5V6m5 10V8',
  rename: 'M4 17L17 4q1-1 2 0l2 2q1 1 0 2L8 21H4zM14 7l4 4M13 21h8',
  ocr: 'M3 9V4h5m8 0h5v5m0 6v5h-5m-8 0H3v-5M8 9h8m-4 0v7m-2 0h4',
  resize: 'M4 10V4h6M4 4l6 6m4 4 6 6m0-6v6h-6M20 9V4h-5M4 15v5h5',
  compress: 'M4 4l6 6H4m6 0V4m4 16v-6h6m-6 0 6 6M4 20l4-4m8-8 4-4',
  audio: 'M9 17V5l11-2v12M9 9l11-2M9 17a3 3 0 1 1-6 0 3 3 0 1 1 6 0m11-2a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
  crop: 'M6 3v13q0 2 2 2h13M3 6h13q2 0 2 2v13',
  rotate: 'M4 10a8.5 8.5 0 1 1 1.3 7M3 5v6h5',
  inventory: 'M5 4h14v17H5zM9 2h6v5H9zM9 11h6M9 15h6',
  convert: 'M3 7h17l-4-4m4 4-4 4M21 17H4l4 4m-4-4 4-4',
};
const icon = id => `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${icons[id]||icons.all}"/></svg>`;
const groups = {
  sheet: 'Excel 与表格',
  doc: 'PDF 与文档',
  img: '图片与 OCR',
  file: '文件与文本',
  media: '音频与视频'
};
const menus = {
  all: '全部工具',
  star: '我的收藏',
  clock: '最近使用',
  flow: '工作流',
  ...groups
};
const group = id => id === 'receipt_ledger' ? 'img' : id.split('_')[0];
const badge = id => {
  const [category, key] = id === 'receipt_ledger' ? ['img','inventory'] : id.split('_');
  return `<span class="badge ${category}">${icon(icons[key]?key:category)}</span>`;
};
const size = n => n < 1024 ? n + ' B' : n < 1048576 ? (n / 1024).toFixed(1) + ' KiB' : (n / 1048576).toFixed(1) + ' MiB';

function read(key) {
  try {
    const list = JSON.parse(localStorage.getItem('fc1.' + key));
    return Array.isArray(list) ? list : []
  } catch {
    return []
  }
}

function store(key, value) {
  try {
    localStorage.setItem('fc1.' + key, JSON.stringify(value));
    return true
  } catch {
    message('浏览器无法保存设置，请允许本地存储。');
    return false
  }
}
let favorites = read('star'),
  recent = read('clock'),
  saved = read('flows');
let timer, tab = 'all',
  catalog, tools, byId, samples, demos;

function message(s) {
  clearTimeout(timer);
  $('toast').textContent = s;
  $('toast').hidden = false;
  timer = setTimeout(() => $('toast').hidden = true, 2800);
}

function navigate(key) {
  tab = key;
  $('q').value = '';
  document.body.classList.remove('open');
  render();
  window.scrollTo(0, 0);
}

function card(id) {
  const t = byId[id],
    on = favorites.includes(id);
  return `<article class="card"><button class="tool" data-id="${id}">${badge(id)}<span><b>${safe(t.name)}</b><small>${safe(t.desc)}</small></span></button>
 <button data-star="${id}" class="icon star ${on?'on':''}" aria-label="${on?'取消收藏':'收藏'}${t.name}" aria-pressed="${on}">${icon('star')}</button></article>`;
}
const heading = (s, count, extra = '') => `<div class="section"><h2>${safe(s)}${typeof count==='number'?`<small>${count}</small>`:''}</h2>${extra}</div>`;
const grid = ids => `<div class="grid">${ids.filter(id=>byId[id]).map(card).join('')}</div>`;
const empty = text => `<div class="empty">${safe(text)}</div>`;

function flowCard(f, i, isSaved) {
  const labels = f.steps.map(s => byId[s.id]?.name || '未知工具').join('　→　');
  return `<div class="flowcard">${badge('flow')}<div><h3>${safe(f.name)}</h3><small>${safe(labels)}</small></div>
 ${isSaved?`<button class="icon" data-delete="${i}">删除</button>`:''}<button class="secondary" data-export="${i}" data-saved="${isSaved}">导出</button><button class="primary" data-open="${i}" data-saved="${isSaved}">打开</button></div>`;
}

function render() {
  const query = $('q').value.trim().toLowerCase();
  const ids = tools.map(t => t.id);
  const buckets = {
    all: ids,
    star: favorites,
    clock: recent,
    flow: saved
  };
  for (const k in groups) buckets[k] = ids.filter(id => group(id) === k);
  $('nav').innerHTML = Object.entries(menus).map(([k, v]) => `${k==='sheet'?'<h3>工具分类</h3>':''}<button data-tab="${k}" class="${k===tab&&!query?'active':''}">${icon(k)}${v}<small>${buckets[k].length||''}</small></button>`).join('');
  $('hero').hidden = tab !== 'all' || !!query;
  let html = '';
  if (query) {
    const hits = ids.filter(id => [id, groups[group(id)], byId[id].name, byId[id].desc, byId[id].accept].join(' ').toLowerCase().includes(query));
    html = heading('搜索结果', hits.length, '<button class="link" data-tab="all">清除搜索</button>') + (hits.length ? grid(hits) : empty('没有匹配项，试试 PDF、合并或图片。'));
  } else if (tab === 'all') {
    const shortcuts = [...new Set([...recent, 'sheet_reconcile', 'receipt_ledger', 'doc_merge', 'img_ocr', 'file_rename', 'media_audio'])].slice(0, 6);
    html = heading(recent.length ? '最近与常用' : '常用工具', null, '<button class="link" data-tab="star">我的收藏 ' + icon('go') + '</button>') + grid(shortcuts);
    for (const k in groups) html += heading(groups[k], buckets[k].length, `<button class="link" data-tab="${k}">查看全部 ${icon('go')}</button>`) + grid(buckets[k].slice(0, 6));
  } else if (tab === 'flow') {
    html = heading('我的工作流', saved.length, '<button class="secondary" id="import">导入 JSON</button><input hidden id="config" type="file" accept=".json">') +
      (saved.length ? saved.map((f, i) => flowCard(f, i, true)).join('') : empty('打开任意工具，添加下一步并保存，即可在这里一键复用。')) +
      heading('内置工作流', demos.length) + demos.map((f, i) => flowCard(f, i, false)).join('');
  } else {
    html = heading(menus[tab], buckets[tab].length, tab === 'clock' && recent.length ? '<button class="link" id="reset">清空记录</button>' : '') +
      (buckets[tab].length ? grid(buckets[tab]) : empty(tab === 'star' ? '点击工具右上角的星标，把常用工具收藏到这里。' : '成功处理过文件的工具会出现在这里。'));
  }
  $('content').innerHTML = html;
}
const box = $('box'),
  panel = $('panel'),
  actions = $('actions');
let steps = [],
  inputs = [],
  flowName = '',
  flowIndex = -1,
  saveMode = false,
  resultURL, running = false,
  version = 0;
let pendingPreview, imageURL;
const previews = new WeakMap();
let activeInput = 0, sourceData = [], autoFields = new Set(), fixedFields = new Set();

function alertUser(s = '') {
  $('alert').textContent = s;
  $('alert').hidden = !s
}

function popup(title, body, footer = '', layout = '') {
  cancelPreview();
  box.className = layout;
  $('modalTitle').innerHTML = title;
  panel.innerHTML = body;
  actions.innerHTML = footer;
  alertUser();
  if (!box.open) box.showModal();
  panel.scrollTop = 0;
}

function stepOptions(selected) {
  return Object.keys(groups).map(g => `<optgroup label="${groups[g]}">${tools.filter(t=>group(t.id)===g).map(t=>`<option value="${t.id}" ${t.id===selected?'selected':''}>${t.name}</option>`).join('')}</optgroup>`).join('');
}

function normalize(step) {
  const t = step && byId[step.id];
  if (!t || !Array.isArray(t.fields)) throw Error('未识别的工具');
  const options = {};
  for (const f of t.fields) {
    const v = step.options?.[f.key] ?? f.default;
    if (typeof v !== typeof f.default || f.type === 'select' && !f.options.some(pair => pair[0] === v)) throw Error('参数格式有误');
    options[f.key] = v;
  }
  return {
    id: t.id,
    options
  };
}

function openFlow(flow, index = -1) {
  if (!Array.isArray(flow?.steps) || flow.steps.length < 1 || flow.steps.length > 6) throw Error('工作流需包含 1 至 6 步');
  steps = flow.steps.map(normalize);
  flowName = String(flow.name || '').slice(0, 48);
  flowIndex = index;
  inputs = [];
  resetSources(flow.steps[0].options);
  saveMode = false;
  version++;
  edit();
}

function start(id) {
  openFlow({
    steps: [{
      id
    }]
  })
}

function field(f, v, i) {
  const key = `option-${i}-${f.key}`;
  const attr = `id="${key}" data-index="${i}" data-key="${f.key}"`;
  let html = '';
  if (f.type === 'select') {
    html = `<select ${attr}>${f.options.map(([key,label])=>`<option value="${safe(key)}" ${key===v?'selected':''}>${safe(label)}</option>`).join('')}</select>`;
  } else if (f.type === 'checkbox') {
    html = `<input ${attr} type="checkbox" ${v?'checked':''}>`;
  } else if (f.type === 'textarea') {
    html = `<textarea ${attr}>${safe(v)}</textarea>`;
  } else {
    html = `<input ${attr} type="${f.type}" value="${safe(v)}" placeholder="${safe(f.placeholder)}" ${f.type==='number'?`required min="${f.min}" max="${f.max}" step="${f.step||1}"`:'maxlength="8192"'}>`;
  }
  const label = `<label for="${key}">${safe(f.label)}</label>`;
  return `<div class="field" data-field="${f.key}">${f.type==='checkbox'?html+label:label+'<div class="control">'+html+'</div>'}${f.help?`<small>${safe(f.help)}</small>`:''}</div>`;
}

function edit(end = false) {
  const first = byId[steps[0].id],
    multi = steps.length > 1;
  const sheet = group(first.id) === 'sheet';
  const count = first.min === first.max ? first.min : first.min + '–' + first.max;
  const info = steps.map(({
    id,
    options
  }, i) => {
    const t = byId[id];
    let warning = '';
    if (id === 'img_ocr' || id === 'receipt_ledger') warning = `<p class="note">已检测语言包：${safe(catalog.ocr.join('、')||'无')}。金额和编号请对照原件复核。</p>`;
    if (group(id) === 'media' && !catalog.media) warning = '<p>请先安装 FFmpeg 和 ffprobe。</p>';
    return `${multi?`<div class="stephead"><b>${i+1}. ${t.name}</b><button data-remove="${i}" class="link">移除</button></div><p class="note">${safe(t.desc)}${i?' 输入：'+(t.accept||'任意文件')+'，'+t.min+'–'+t.max+' 个。':''}</p>`:''}
   ${warning}${sheet&&!i?'<div id="columnGuide" aria-live="polite"></div>':''}${t.fields.length?`<div class="fields">${t.fields.map(f=>field(f,options[f.key],i)).join('')}</div>`:''}`;
  }).join('');
  popup(badge(multi ? 'flow' : first.id) + safe(multi ? flowName || '自定义工作流' : first.name),
    `<div id="savebox" ${saveMode?'':'hidden'}><label class="field">工作流名称<input id="flowName" maxlength="48" placeholder="例如：每周账单核对" value="${safe(flowName)}"></label><div class="row"><span class="note">仅保存步骤和参数，请勿填写敏感信息。</span><button id="saveNow" class="primary">${flowIndex>=0?'更新工作流':'确认保存'}</button></div></div>
 <p>${multi?'前一步的输出会自动交给下一步，最后只下载最终结果。':safe(first.desc)}</p>
 <div class="editor"><div id="sources">
 <div class="row"><b>输入文件</b><button id="sample" class="link">载入示例文件</button></div>
 <input type="file" id="picker" hidden ${first.max>1?'multiple':''} accept="${first.accept}">
 <button class="drop" id="drop">${icon('upload')}点击选择，或将文件拖到这里
 <small>${first.accept?first.accept.replaceAll(',',' · '):'任意格式'}　/　${count} 个文件　/　共 200 MiB 以内</small></button>
 <div id="files"></div>${sheet?'<div id="inputPreview"></div>':''}</div>
 <div class="config">${info}
 ${steps.length<6?`<select id="more" aria-label="添加下一步"><option value="">＋ 添加下一步</option>${stepOptions()}</select>`:''}</div></div>`,
    `<button class="link" id="save">${icon('flow')}保存工作流</button><button class="primary" id="run">开始处理 ${icon('go')}</button>`, sheet?'sheet-editor':'');
  fileList();
  if (end) panel.scrollTop = panel.scrollHeight;
}

function isPair() {
  return ['sheet_reconcile', 'sheet_lookup'].includes(steps[0]?.id);
}

function fileList() {
  const sheet = !!$('inputPreview');
  if (activeInput >= inputs.length) activeInput = Math.max(0, inputs.length - 1);
  $('drop').classList.toggle('compact', !!inputs.length && sheet);
  $('files').innerHTML = '<div class="file-rows">' + inputs.map((f, i) => `<div class="fileline">
 <small>${isPair() ? (i ? '右表' : '左表') : i+1}</small>
 ${sheet ? `<button class="file-name" data-source="${i}" title="${safe(f.name)}" aria-label="预览 ${safe(f.name)}">${safe(f.name)}</button>` : `<span title="${safe(f.name)}">${safe(f.name)}</span>`}
 <small>${size(f.size)}</small>
 <button class="icon" data-move="-1" data-n="${i}" aria-label="上移" ${i?'':'disabled'}>${icon('up')}</button>
 <button class="icon" data-move="1" data-n="${i}" aria-label="下移" ${i===inputs.length-1?'disabled':''}>${icon('down')}</button>
 <button class="icon" data-n="${i}" aria-label="移除文件">${icon('close')}</button></div>`).join('') + '</div>' + (inputs.length ? `<div class="row"><small>${inputs.length} 个文件，共 ${size(inputs.reduce((s,f)=>s+f.size,0))}</small><button class="link" id="clear">清空</button></div>` : '');
  if (sheet) previewInputs();
}

function resetSources(options = {}) {
  activeInput = 0;
  autoFields = new Set();
  fixedFields = new Set(Object.keys(options || {}));
  sourceData = [];
}

function cancelPreview() {
  pendingPreview?.abort();
  pendingPreview = null;
}

function beginPreview() {
  cancelPreview();
  pendingPreview = new AbortController();
  return pendingPreview.signal;
}

// Only keep a few sheets per file. Files and previews are released together.
async function readSheet(file, sheet, signal) {
  if (file.size > maxPreview) throw Error('超过 20 MiB，暂不预览。仍可手动填写列名。');
  if (!previews.has(file)) previews.set(file, new Map());
  const cache = previews.get(file);
  if (cache.has(sheet)) return cache.get(sheet);
  const body = new FormData();
  body.append('file', file, file.name);
  if (sheet) body.append('sheet', sheet);
  // A previous preview may still be finishing after a file or sheet switch.
  let res;
  for (const pause of [0, 550, 1100]) {
    if (pause) await new Promise(resolve => setTimeout(resolve, pause));
    if (signal.aborted) return;
    res = await fetch('/api/preview', {method: 'POST', headers: localHeaders, body, signal});
    if (res.status !== 429) break;
  }
  const data = await res.json().catch(() => ({}));
  if (!res.ok || !Array.isArray(data.headers) || !Array.isArray(data.rows) || !Array.isArray(data.sheets))
    throw Error(data.error || '无法读取预览，请检查格式和工作表名。');
  if (signal.aborted) return;
  if (cache.size >= 4) cache.delete(cache.keys().next().value);
  cache.set(sheet, data);
  return data;
}

function moneyText(value) {
  // Keep exact decimal values, including long numbers written as text by Excel.
  const text = String(value);
  if (!/^-?\d+(?:\.\d+)?$/.test(text)) return text;
  const [integer, decimals = ''] = text.split('.');
  return integer + '.' + decimals.padEnd(2, '0');
}

function tableView(data, limit = 6, label = '数据预览', highlights = [], ledger = false) {
  const rows = data.rows.slice(0, limit);
  const amount = data.headers.map(h => ledger && /^(左表金额|右表金额|差额（.*）|左表手续费|左表扣费后)(_\d+)?$/.test(h));
  const cell = (value, i) => {
    const status = /^(核对结果|匹配结果)(_\d+)?$/.test(data.headers[i]);
    const state = status ? (['一致','已匹配'].includes(value) ? 'match' : 'mismatch') : '';
    return `<td class="${amount[i]?'number':state}" title="${safe(value)}">${safe(amount[i] ? moneyText(value) : value)}</td>`;
  };
  return `<div class="table-wrap" tabindex="0" role="region" aria-label="${safe(label)}"><table>
    <thead><tr>${data.headers.map((h,i)=>`<th scope="col" class="${amount[i]?'number':highlights.includes(h)?'mark':''}" title="${safe(h)}">${safe(h)}</th>`).join('')}</tr></thead>
    <tbody>${rows.map(row=>`<tr>${row.map(cell).join('')}</tr>`).join('')}</tbody>
  </table>${rows.length ? '' : '<div class="no-rows">此表没有数据行</div>'}</div>`;
}

function updateInputTable() {
  const root = $('inputPreview');
  if (!root) return;
  if (!inputs.length) {
    root.replaceChildren();
    return;
  }
  for (const b of document.querySelectorAll('[data-source]')) {
    b.setAttribute('aria-pressed', Number(b.dataset.source) === activeInput);
  }
  const data = sourceData[activeInput];
  const label = isPair() ? (activeInput ? '右表' : '左表') : inputs.length > 1 ? `文件 ${activeInput+1}` : '数据';
  const amount = data?.rows ? `${Math.min(data.rows.length, 6)} 行 · ${data.headers.length} 列` : '';
  const tabs = inputs.length > 1
    ? `<select id="showSource" aria-label="切换预览文件">${inputs.map((f,i)=>`<option value="${i}" ${i===activeInput?'selected':''}>${isPair()?(i?'右表':'左表'):i+1} · ${safe(f.name)}</option>`).join('')}</select>`
    : '';
  const scroll = root.querySelector('.table-wrap')?.scrollLeft || 0;
  const summary = `<div class="preview-head"><b>${label}预览</b>${tabs}<small>${amount}</small></div>`;
  if (!data) {
    root.innerHTML = summary + '<div class="preview-pending" role="status">正在本机读取前 6 行…</div>';
    return;
  }
  if (data.error) {
    root.innerHTML = summary + `<div class="preview-warning">${safe(data.error)}</div>`;
    return;
  }
  const o = steps[0].options;
  const selected = isPair() ? [activeInput ? o.right_key : o.left_key,
    activeInput ? o.right_amount || o.left_amount : o.left_amount || o.right_amount]
    : [o.columns, o.column, o.amount];
  const highlights = selected.filter(Boolean).flatMap(v => splitColumns(v, data.headers));
  root.innerHTML = summary + tableView(data, 6, label + '预览', highlights) +
    '<small class="preview-note">仅显示前 6 行，处理时会读取完整数据。</small>';
  root.querySelector('.table-wrap').scrollLeft = scroll;
}

function splitColumns(value, headers) {
  return headers.includes(value.trim()) ? [value.trim()] : value.split(/[,，\n]/).map(v=>v.trim()).filter(Boolean);
}

function inputFor(key) {
  return $('option-0-' + key);
}

function suggestPair() {
  const a = sourceData[0]?.headers, b = sourceData[1]?.headers;
  if (!a || !b || !isPair()) return {};
  const normalize = s => s.toLowerCase().replace(/[\s_-]/g, '');
  const identifier = /^(?:商户|平台|原始|客户|内部)?(?:订单|交易|支付|流水|发票|凭证|合同|单据|客户)(?:单号|编号|号码|号|id|编码)$|^(?:(?:order|transaction|invoice)(?:id|no|number)|id|单号|流水号)$/;
  const money = /^(?:(?:支付|实付|实收|含税|结算|到账|应收|收款|销售|订单|交易|合计|总|实际|货款)?金额|实收|实付|总价|价款|合计金额|(?:total|paid|net|order)?amount|total)(?:[（(]元[）)])?$/;
  function match(pattern) {
    const left = a.filter(k => pattern.test(normalize(k)));
    const right = b.filter(k => pattern.test(normalize(k)));
    const common = left.filter(k => right.includes(k));
    if (common.length === 1) return [common[0],common[0]];
    if (left.length === 1 && right.length === 1) return [left[0],right[0]];
    return [];
  }
  const [left_key,right_key] = match(identifier);
  const [left_amount,right_amount] = match(money);
  return {left_key,right_key,left_amount,right_amount};
}

function setColumn(key, value, automatic = false) {
  const input = inputFor(key);
  if (!input) return;
  input.value = value;
  steps[0].options[key] = value;
  if (automatic) autoFields.add(key);
  else {
    fixedFields.add(key);
    autoFields.delete(key);
  }
}

function applySuggestions() {
  const suggestion = suggestPair();
  for (const pair of [['left_key','right_key'],['left_amount','right_amount']]) {
    if (!pair.every(k => suggestion[k] && (!fixedFields.has(k) || steps[0].options[k] === suggestion[k]))) continue;
    for (const key of pair) if (!fixedFields.has(key)) setColumn(key, suggestion[key], true);
  }
}

function updateGuide() {
  const guide = $('columnGuide');
  if (!guide) return;
  if (!isPair()) {
    guide.innerHTML = '<b>处理选项</b>';
    return;
  }
  const o = steps[0].options;
  const withAmount = o.left_amount || o.right_amount;
  const reconcile = steps[0].id === 'sheet_reconcile';
  const suggestion = suggestPair();
  const hasBoth = sourceData[0]?.headers && sourceData[1]?.headers;
  let detail = '左表放订单，右表放结算单。两边的匹配列须按相同顺序填写。';
  if (!reconcile) detail = '右表匹配值须唯一。多列匹配时，两边用逗号按相同顺序填写。';
  if (reconcile && hasBoth) {
    const left = o.left_key.trim() || sourceData[0].headers[0];
    const right = o.right_key.trim() || sourceData[1].headers[0];
    const fee = parseFloat(o.fee_rate) > 0;
    const mode = withAmount
      ? (fee ? '差额取左表扣费后的合计减去右表合计。' : '按组汇总金额，差额取左表合计减去右表合计。')
      : (fee ? '填写金额列后才能扣费。' : '两边金额列均留空，只核对笔数。');
    detail = (left === right ? `按「${left}」匹配。` : `按「${left}」与「${right}」匹配。`) + mode;
  }
  if (sourceData[0]?.error || sourceData[1]?.error) {
    detail = '未能读取' + (sourceData[0]?.error ? '左表' : '右表') + '。请切换预览查看原因，或手动指定列名。';
  }
  if (autoFields.size) detail += ' 请核实自动填入的列名。';
  const mode = withAmount ? '<button id="countOnly" class="link">只核笔数</button>' :
    suggestion.left_amount ? '<button id="useAmounts" class="link">填入金额列</button>' : '';
  guide.innerHTML = `<div class="mode-title"><b>${reconcile ? (withAmount ? '核对笔数和金额' : hasBoth ? '仅核对笔数' : '按列匹配') : '匹配设置'}</b>${reconcile ? mode : ''}</div>
    <span class="guide-detail">${safe(detail)}</span>`;
}

// Keep the text inputs available for workflows and unusual column names.
function updateChoices() {
  if (!$('inputPreview')) return;
  for (const key of ['left_key','right_key','left_amount','right_amount','column','columns','amount','sheet','right_sheet']) {
    const input = inputFor(key);
    if (!input) continue;
    const control = input.parentElement;
    control.querySelector('.picker-slot')?.remove();
    const sheet = key === 'sheet' || key === 'right_sheet';
    const index = key.startsWith('right_') || (key === 'columns' && isPair()) ? 1 : 0;
    const file = inputs[index];
    const csvOnly = isPair() ? file && /\.csv$/i.test(file.name)
      : inputs.length && inputs.every(f => /\.csv$/i.test(f.name));
    if (sheet) input.closest('.field').hidden = !!csvOnly;
    const sourceIndex = sheet && !isPair() ? activeInput : index;
    const data = sourceData[sourceIndex];
    const values = sheet ? (data?.sheets || []) : (data?.headers || []);
    if (!values.length) continue;
    const multi = key === 'columns';
    const label = sheet ? '选择工作表' : multi ? '勾选或移除列' : '选择列名';
    const current = multi ? splitColumns(input.value, values) : [input.value];
    const choices = values.map(v => `<option value="${safe(v)}">${current.includes(v)?'✓ ':''}${safe(v)}</option>`).join('');
    control.insertAdjacentHTML('beforeend', `<span class="picker-slot">${icon('down')}<select data-choose="${key}" aria-label="${safe(input.labels[0].textContent)} · ${label}" title="${label}">
      <option disabled selected>${label}</option>${choices}<option value="">清空选择</option></select></span>`);
  }
  updateGuide();
}

function chooseColumn(select) {
  const key = select.dataset.choose;
  let value = select.value;
  if (key === 'columns' && value) {
    const data = sourceData[isPair()?1:0];
    const picked = splitColumns(inputFor(key).value, data.headers);
    value = (picked.includes(value) ? picked.filter(k=>k!==value) : [...picked,value]).join(',');
  }
  setColumn(key, value);
  alertUser();
  if (key === 'sheet' || key === 'right_sheet') return previewInputs();
  updateChoices();
  updateInputTable();
  inputFor(key).focus();
}

async function previewInputs() {
  const signal = beginPreview();
  const o = steps[0].options;
  for (const key of autoFields) {
    if (inputFor(key)) inputFor(key).value = o[key] = '';
  }
  autoFields.clear();
  sourceData = [];
  updateChoices();
  updateInputTable();
  const indices = isPair() ? inputs.map((_,i)=>i) : inputs.length ? [activeInput] : [];
  const button = $('run');
  if (!indices.length) {
    button.disabled = false;
    return;
  }
  button.disabled = true;
  try {
    // One request at a time keeps the other local worker available.
    for (const i of indices) {
      const file = inputs[i];
      const sheet = /\.csv$/i.test(file.name) ? '' :
        (i === 1 && o.right_sheet?.trim()) || o.sheet?.trim() || '';
      try {
        const data = await readSheet(file, sheet, signal);
        if (signal.aborted) return;
        sourceData[i] = data;
      } catch (e) {
        if (signal.aborted) return;
        const previous = previews.get(file)?.values().next().value;
        sourceData[i] = {error: e.message, sheets: previous?.sheets || []};
      }
      if (signal.aborted) return;
      updateInputTable();
    }
    applySuggestions();
    updateChoices();
    updateInputTable();
  } finally {
    if (!signal.aborted) button.disabled = false;
  }
}

function loadFiles(files) {
  const t = byId[steps[0].id],
    newFiles = t.max === 1 ? [...files] : inputs.concat([...files]);
  if (newFiles.length > t.max) return alertUser('最多选择 ' + t.max + ' 个文件。');
  if (newFiles.reduce((s, f) => s + f.size, 0) > 200 * 1024 * 1024) return alertUser('文件总量超过 200 MiB。');
  if (t.accept && newFiles.some(f => !t.accept.split(',').some(ext => f.name.toLowerCase().endsWith(ext)))) return alertUser('格式不支持，请选择 ' + t.accept + '。');
  inputs = newFiles;
  fileList();
  alertUser();
}
async function loadSample() {
  if (inputs.length && !confirm('使用示例替换当前输入和首步示例参数？')) return;
  const id = steps[0].id,
    ver = version;
  const [paths, opts] = samples[id] || samples[group(id)];
  try {
    const files = await Promise.all(paths.map(async name => {
      const res = await fetch('/static/examples/' + name);
      if (!res.ok) throw Error('无法载入示例');
      return new File([await res.blob()], name);
    }));
    if (ver !== version || running || !$('files')) return;
    inputs = files;
    steps[0] = normalize({id,options:opts});
    resetSources(opts);
    edit();
  } catch (e) {
    alertUser(e.message)
  }
}

function revoke() {
  cancelPreview();
  if (resultURL) URL.revokeObjectURL(resultURL);
  if (imageURL) URL.revokeObjectURL(imageURL);
  resultURL = imageURL = null;
}

function reconciliationMetrics(rows) {
  const info = new Map(rows);
  const total = '匹配值总组数', net = '总差额（扣费后减右）', gross = '总差额（左减右）';
  if (!info.has(total)) return '';
  const stats = [['核对组数',total],['一致组数','一致组数'],['差异组数','差异组数']];
  if (info.has(gross)) stats.push(info.has(net) ? ['扣费后差额',net] : ['总差额',gross]);
  return stats.map(([label,key],i)=>`<div><small>${label}</small><b class="${i===2&&info.get(key)!=='0'?'warn':''}">${safe(i===3 ? moneyText(info.get(key)) : info.get(key))}</b></div>`).join('');
}

async function sheetResult(root, file, signal) {
  const first = await readSheet(file, '', signal);
  if (signal.aborted) return;
  const sheets = first.sheets;
  const ledger = steps.at(-1).id === 'sheet_reconcile';
  root.innerHTML = `<div id="rollup"></div><div class="preview-head"><b>结果预览</b>
    ${sheets.length>1?`<select id="resultSheet" aria-label="预览结果工作表">${sheets.map(s=>`<option>${safe(s)}</option>`).join('')}</select>`:''}
    <small id="sampleSize"></small></div><div id="resultTable"></div>`;
  const select = $('resultSheet'), table = $('resultTable'), metrics = $('rollup'), caption = $('sampleSize');
  const show = (data, name) => {
    const limit = name === '对账概览' ? 20 : 6;
    table.innerHTML = tableView(data, limit, name || '结果预览', [], ledger);
    caption.textContent = `${data.rows.length < limit ? data.rows.length : '前 '+limit} 行 · ${data.headers.length} 列`;
    if (name === '对账概览') metrics.innerHTML = reconciliationMetrics(data.rows);
  };
  show(first, sheets[0]);
  if (!select) return;
  select.onchange = async () => {
    const name = select.value;
    table.innerHTML = '<div class="preview-pending" role="status">正在读取工作表…</div>';
    caption.textContent = '';
    try {
      const data = name === sheets[0] ? first : await readSheet(file, name, signal);
      if (!signal.aborted && select.value === name) show(data, name);
    } catch (e) {
      if (!signal.aborted && select.value === name) table.textContent = e.message;
    }
  };
  if (sheets.includes('对账概览') && ledger) {
    try {
      const overview = await readSheet(file, '对账概览', signal);
      if (!signal.aborted) metrics.innerHTML = reconciliationMetrics(overview.rows);
    } catch { /* The first sheet remains usable. */ }
  }
}

// Do not load HTML, SVG, scripts, or documents in the local app origin.
async function resultPreview(file) {
  const root = $('resultPreview');
  const signal = beginPreview();
  const ext = file.name.split('.').pop().toLowerCase();
  const table = ['csv','xlsx'].includes(ext);
  const text = ['txt','md','log','json','srt','vtt'].includes(ext);
  const image = ['png','jpg','jpeg','gif','webp','bmp'].includes(ext);
  if (!text && !image && !table) return;
  if ((table || image) && file.size > maxPreview) {
    root.textContent = '文件超过 20 MiB，请下载查看。';
    return;
  }
  root.innerHTML = '<div class="preview-pending" role="status">正在生成预览…</div>';
  try {
    if (table) return await sheetResult(root, file, signal);
    if (text) {
      const limit = 16384;
      const content = await file.slice(0, limit).text();
      if (signal.aborted) return;
      root.innerHTML = `<div class="preview-head"><b>文字预览</b>
        ${file.size>limit ? '<small>仅显示开头部分</small>' : ''}
        ${file.size<=1048576 ? `<button id="copyText" class="link">${icon('copy')}复制全文</button>`:''}</div><pre tabindex="0"></pre>`;
      root.querySelector('pre').textContent = content || '结果为空';
      const copy = $('copyText');
      if (copy) copy.onclick = async () => {
        try {
          await navigator.clipboard.writeText(await file.text());
          copy.textContent = '已复制';
        } catch {
          copy.textContent = '请手动复制';
        }
      };
      return;
    }
    const bytes = new Uint8Array(await file.slice(0,12).arrayBuffer());
    if (signal.aborted) return;
    const signature = String.fromCharCode(...bytes);
    const mime = signature.startsWith('\x89PNG\r\n\x1a\n') ? 'png' :
      signature.startsWith('\xff\xd8\xff') ? 'jpeg' :
      /^GIF8[79]a/.test(signature) ? 'gif' :
      signature.startsWith('RIFF') && signature.endsWith('WEBP') ? 'webp' :
      signature.startsWith('BM') ? 'bmp' : null;
    if (!mime) throw Error();
    imageURL = URL.createObjectURL(file.slice(0,file.size,'image/'+mime));
    root.innerHTML = '<div class="preview-head"><b>图片预览</b><small></small></div><div class="image-stage"><img alt="输出图片"></div>';
    const picture = root.querySelector('img');
    picture.onload = () => root.querySelector('small').textContent = `${picture.naturalWidth} × ${picture.naturalHeight} px`;
    picture.onerror = () => root.textContent = '图片无法预览，请下载查看。';
    picture.src = imageURL;
  } catch (e) {
    if (!signal.aborted) root.textContent = '暂时无法预览，请下载查看完整结果。';
  }
}

function showResult(file, started) {
  const original = inputs.reduce((sum, f)=>sum+f.size, 0);
  const saved = original ? Math.floor((1-file.size/original)*100) : 0;
  const elapsed = ((performance.now()-started)/1000).toFixed(1);
  const zip = /\.zip$/i.test(file.name);
  const savings = saved > 0 && steps.at(-1).id.endsWith('_compress') ? ` · 体积减小 ${saved}%` : '';
  const table = /\.(csv|xlsx)$/i.test(file.name);
  popup(`<span class="badge sheet">${icon('check')}</span>处理完成`,
    `<div class="result-head"><div><h3>${safe(file.name)}</h3>
    <small>${size(file.size)}${savings} · 用时 ${elapsed} 秒</small></div>
    <a class="primary button" href="${resultURL}" download="${safe(file.name)}" id="download">${icon('download')}下载结果</a></div>
    <div id="resultPreview"></div>
    <p class="save-hint">${zip?'多份文件已打包，下载后解压查看。':''}请在关闭窗口前保存结果，原文件保持不变。</p>`,
    '<button class="link" id="back">返回设置</button><button class="secondary" id="another">换一批文件</button>',
    table ? 'table-result' : 'file-result');
  resultPreview(file);
}
async function run() {
  if (running) return;
  const started = performance.now();
  const first = byId[steps[0].id];
  if (inputs.length < first.min || inputs.length > first.max) return alertUser('输入文件数量不符，请选择 ' + first.min + ' 至 ' + first.max + ' 个文件。');
  for (const field of panel.querySelectorAll('input[type=number]'))
    if (!field.reportValidity()) return;
  const body = new FormData();
  for (const f of inputs) body.append('files', f, f.name);
  body.append('steps', JSON.stringify(steps));
  running = true;
  $('close').disabled = true;
  popup('正在处理', `<div class="done"><div class="spin"></div><h3>本机正在处理 ${inputs.length} 个文件</h3><p>${steps.map(s=>byId[s.id].name).join(' → ')}</p></div>`);
  try {
    const res = await fetch('/api/run', {
      method: 'POST',
      headers: localHeaders,
      body
    });
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      throw Error(data.error || data.detail || '处理未完成，请检查文件或服务状态。');
    }
    const blob = await res.blob();
    const disposition = res.headers.get('content-disposition') || '';
    const name = decodeURIComponent(disposition.match(/filename\*=utf-8''([^;]+)/i)?.[1] || disposition.match(/filename="([^"]+)"/)?.[1] || '处理结果');
    revoke();
    resultURL = URL.createObjectURL(blob);
    recent = [...new Set([...steps.map(s => s.id), ...recent])].slice(0, 12);
    store('clock', recent);
    render();
    showResult(new File([blob],name), started);
  } catch (e) {
    edit();
    alertUser(e.message);
  } finally {
    running = false;
    $('close').disabled = false
  }
}

function saveFlow() {
  const name = $('flowName').value.trim();
  if (!name) return alertUser('请填写工作流名称。');
  const list = saved.slice();
  const flow = {
    name,
    steps: structuredClone(steps)
  };
  if (flowIndex >= 0) list[flowIndex] = flow;
  else list.unshift(flow);
  if (!store('flows', list)) return alertUser('保存失败，请检查浏览器存储空间。');
  saved = list;
  flowIndex = Math.max(flowIndex, 0);
  flowName = name;
  saveMode = false;
  edit();
  render();
  $('save').textContent = '已保存 ✓';
}

function exportFlow(flow) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(new Blob([JSON.stringify(flow, null, 2)], {
    type: 'application/json'
  }));
  a.download = flow.name + '.json';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}

function guide() {
  popup('使用指南', `<h3>让方寸按规则处理文件</h3><p>进入自动化工作站，先试跑一套模拟账单。创建规则后，将文件放进专属收件目录。方寸运行期间能自动扫描、重试并保存结果。退出程序即停止监控，关闭网页后本机服务仍运行。</p><h3>分享前检查隐私</h3><p>在隐私脱敏页处理文字、表格、图片和 PDF。导出后逐页核对，自动识别可能遗漏内容。</p><h3>先用示例试一遍</h3><p>选择工具，点击「载入示例文件」，检查参数后开始处理。多份结果会自动打包为 ZIP。</p>
 <h3>怎样核对两份账单？</h3><p>先选择订单表，再选择结算表。方寸会预览前 6 行并建议匹配列，请核实两边的订单号和金额列。两边金额列均留空时，只比较笔数。多列匹配时，用逗号按相同顺序填写。</p>
 <p>如果平台从每笔订单扣费，例如每 100 元扣 0.60 元，请在左表手续费率中填写 0.6。勾选异常定位后，可以在结果中查找差异对应的原始行号。</p>
 <h3>怎样串联工具？</h3><p>在设置底部选择下一步，最多支持 6 步。每一步接收上一步的全部输出文件，请核对文件格式和数量。保存后可在工作流页面导出 JSON。</p>
 <h3>文件和预览限制</h3><p>单次可处理共 200 MiB 的文件，限时 5 分钟。表格和图片预览限单个文件 20 MiB。表格默认读取首张工作表，导出数据时不保留原排版。PDF 转 Word 只提取文字。识别票据后请人工复核数字。</p>`);
}

function about() {
  const lang = {chi_sim:'简体中文',chi_tra:'繁体中文',eng:'英语'};
  const packages = catalog.ocr.filter(x => x !== 'osd').map(x=>lang[x] || x);
  popup('关于方寸',
    `<div class="app-info"><img src="/static/logo.svg" width="50" height="50" alt=""><div>
      <b>方寸 · 办公工具箱</b><small>版本 ${safe(catalog.version || '2.0.0')} · ${catalog.desktop?'Linux 桌面版':'本机服务版'}</small>
    </div></div>
    <h3>本机处理与隐私</h3>
    <p>文件和预览仅在本机处理，不会自动上传到云端。结果需手动下载。收藏、最近使用的工具和保存的工作流参数保存在当前浏览器。</p>
    <div class="environment">
     <div><b>文字识别 OCR</b><span class="${packages.length?'ready':''}">${safe(packages.join(' · ')||'未检测到语言包')}</span></div>
     <div><b>音视频 FFmpeg</b><span class="${catalog.media?'ready':''}">${catalog.media?'可用':'未检测到完整组件'}</span></div>
    </div>
    <p>${catalog.desktop?'关闭网页后，已启用的规则仍会继续处理文件。保存结果后点击「退出方寸」，确认即可停止服务。':'如需停止本机服务，请在启动它的终端中按 Ctrl+C。'}</p>`,
    `<a href="/licenses" class="link button" target="_blank" rel="noopener noreferrer">第三方许可 ${icon('external')}</a>
    ${catalog.desktop ? `<button class="secondary" id="quit">${icon('quit')}退出方寸</button>`:''}`);
}

async function quitDesktop() {
  if (catalog.desktop !== true || running || !confirm('确认退出方寸？自动监控和定时处理将停止，请先保存其他窗口的处理结果。')) return;
  const button = $('quit');
  running = button.disabled = $('close').disabled = true;
  try {
    const res = await fetch('/api/quit', {method:'POST', headers:localHeaders});
    const data = await res.json();
    if (!res.ok || data.ok !== true) throw Error(data.error || '退出失败，请稍后重试。');
    popup('方寸已退出', '<div class="done"><span class="badge sheet">'+icon('check')+'</span><h3>可以关闭这个页面了</h3><p>要再次使用，请重新启动方寸。</p></div>');
    $('close').hidden = true;
  } catch (e) {
    running = button.disabled = $('close').disabled = false;
    alertUser(e.message);
  }
}

function chooseSource(index) {
  activeInput = index;
  if (isPair() || sourceData[index]) updateInputTable();
  else previewInputs();
}
document.addEventListener('click', e => {
  const btn = e.target.closest('button');
  if (!btn || btn.disabled) return;
  const d = btn.dataset;
  if ('source' in d) return chooseSource(Number(d.source));
  if (d.tab) return navigate(d.tab);
  if (d.id) return start(d.id);
  if (d.star) {
    favorites = favorites.includes(d.star) ? favorites.filter(id => id !== d.star) : [d.star, ...favorites];
    store('star', favorites);
    render();
    return;
  }
  if ('open' in d || 'export' in d) {
    const i = Number(d.open ?? d.export),
      local = d.saved === 'true';
    const flow = (local ? saved : demos)[i];
    if ('export' in d) exportFlow(flow);
    else openFlow(flow, local ? i : -1);
    return;
  }
  if ('delete' in d) {
    if (confirm('删除该工作流？')) {
      saved.splice(Number(d.delete), 1);
      store('flows', saved);
      render()
    }
    return;
  }
  if ('remove' in d) {
    if (d.remove === '0') {
      inputs = [];
      resetSources(steps[1].options);
    }
    steps.splice(Number(d.remove), 1);
    edit();
    return;
  }
  if ('n' in d) {
    const i = Number(d.n);
    if (d.move) {
      const j = i + Number(d.move);
      [inputs[i], inputs[j]] = [inputs[j], inputs[i]]
    } else inputs.splice(i, 1);
    fileList();
    alertUser();
    return;
  }
  switch (btn.id) {
    case 'about':
      document.body.classList.remove('open');
      about();
      break;
    case 'quit':
      quitDesktop();
      break;
    case 'countOnly':
    case 'useAmounts': {
      const selected = btn.id === 'useAmounts' ? suggestPair() : {};
      for (const k of ['left_amount','right_amount']) setColumn(k, selected[k] || '');
      if (btn.id === 'countOnly' && inputFor('fee_rate')) setColumn('fee_rate','0');
      updateChoices();
      updateInputTable();
      alertUser();
      break;
    }
    case 'guide':
      document.body.classList.remove('open');
      guide();
      break;
    case 'menu':
    case 'veil':
      document.body.classList.toggle('open');
      break;
    case 'try':
      openFlow(demos.find(item => item.name === "扫描件装订成册"));
      loadSample();
      break;
    case 'create':
      popup('选择工作流的第一步', '<p>选择起始工具，再添加下一步。你可以保存参数，换一批文件重复使用。</p>' + Object.entries(groups).map(([k, label]) => '<h3>' + label + '</h3>' + tools.filter(t => group(t.id) === k).map(t => `<button data-id="${t.id}">${t.name}</button>`).join('')).join(''));
      break;
    case 'reset':
      recent = [];
      store('clock', recent);
      render();
      break;
    case 'import':
      $('config').click();
      break;
    case 'drop':
      $('picker').click();
      break;
    case 'clear':
      inputs = [];
      alertUser();
      fileList();
      break;
    case 'sample':
      loadSample();
      break;
    case 'close':
      box.close();
      break;
    case 'save':
      saveMode = !saveMode;
      $('savebox').hidden = !saveMode;
      if (saveMode) {
        panel.scrollTop = 0;
        $('flowName').focus()
      }
      break;
    case 'saveNow':
      saveFlow();
      break;
    case 'run':
      run();
      break;
    case 'another':
      inputs = [];
      revoke();
      edit();
      break;
    case 'back':
      revoke();
      edit();
      break;
  }
});
panel.addEventListener('input', e => {
  const el = e.target,
    d = el.dataset;
  if (el.id === 'flowName') flowName = el.value;
  if (d.key) {
    steps[Number(d.index)].options[d.key] = el.type === 'checkbox' ? el.checked : el.type === 'number' ? el.valueAsNumber : el.value;
    if (d.index === '0' && $('inputPreview')) {
      fixedFields.add(d.key);
      autoFields.delete(d.key);
      updateGuide();
    }
    alertUser();
  }
});
document.addEventListener('change', async e => {
  const el = e.target;
  if (el.dataset.choose) return chooseColumn(el);
  if (el.id === 'showSource') return chooseSource(Number(el.value));
  if (el.dataset.index === '0' && $('inputPreview')) {
    if (['sheet','right_sheet'].includes(el.dataset.key)) return previewInputs();
    updateInputTable();
  }
  if (el.id === 'more' && el.value) {
    steps.push(normalize({
      id: el.value
    }));
    edit(true)
  }
  if (el.id === 'picker') {
    loadFiles(el.files);
    el.value = ''
  }
  if (el.id === 'config' && el.files.length) {
    try {
      if (el.files[0].size > 65536) throw Error('配置文件不能超过 64 KiB');
      openFlow(JSON.parse(await el.files[0].text()));
      $('save').click();
    } catch {
      message('请导入有效的工作流 JSON 文件（64 KiB 以内）。')
    }
    el.value = '';
  }
});
for (const ev of ['dragover', 'dragleave', 'drop']) document.addEventListener(ev, e => {
  if (!e.dataTransfer?.types.includes('Files')) return;
  e.preventDefault();
  const area = $('drop');
  if (!area) return;
  area.classList.toggle('over', ev === 'dragover');
  if (ev === 'drop') loadFiles(e.dataTransfer.files);
});
box.addEventListener('cancel', e => {
  if (running) e.preventDefault()
});
box.addEventListener('close', () => {
  version++;
  revoke();
  inputs = [];
  steps = [];
  resetSources();
  panel.replaceChildren();
  actions.replaceChildren();
});
$('q').oninput = () => {
  if (tools) {
    render();
    window.scrollTo(0, 0)
  }
};
document.addEventListener('keydown', e => {
  if (box.open) return;
  if (e.key === 'Escape') document.body.classList.remove('open');
  if (e.key === '/' && document.activeElement !== $('q')) {
    e.preventDefault();
    $('q').focus()
  }
  if (e.key === 'Enter' && document.activeElement === $('q')) document.querySelector('.tool')?.click();
});
async function init() {
  $('create').innerHTML = icon('add') + '新建工作流';
  $('lens').innerHTML = icon('search');
  $('close').innerHTML = icon('close');
  $('guide').innerHTML = icon('help') + '使用指南';
  $('menu').innerHTML = icon('menu');
  [catalog, samples, demos] = await Promise.all(['/api/tools', '/static/samples.json', '/static/flows.json'].map(async url => {
    const res = await fetch(url);
    if (!res.ok) throw Error('服务无法连接');
    return res.json();
  }));
  tools = catalog.tools;
  $('about').innerHTML = icon('info') + (catalog.desktop === true ? '关于与退出' : '关于方寸');
  $('create').disabled = $('guide').disabled = $('about').disabled = false;
  byId = Object.fromEntries(tools.map(t => [t.id, t]));
  recent = recent.filter(id => Object.hasOwn(byId, id));
  favorites = favorites.filter(id => Object.hasOwn(byId, id));
  $('env').textContent = '本机处理 · ' + tools.length + ' 个工具';
  render();
}
init().catch(e => {
  $('content').innerHTML = empty('无法加载工具，请检查本机服务并刷新。');
  console.error(e)
});
