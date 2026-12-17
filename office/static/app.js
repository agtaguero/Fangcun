'use strict';
const $ = id => document.getElementById(id);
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
const group = id => id.split('_')[0];
const badge = id => {
  const [category, key] = id.split('_');
  return `<span class="badge ${category}">${icon(icons[key]?key:category)}</span>`;
};
const size = n => n < 1024 ? n + ' B' : n < 1048576 ? (n / 1024).toFixed(1) + ' KB' : (n / 1048576).toFixed(1) + ' MB';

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
    const shortcuts = [...new Set([...recent, 'sheet_reconcile', 'doc_merge', 'img_ocr', 'file_rename', 'img_compress', 'media_audio'])].slice(0, 6);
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

function alertUser(s = '') {
  $('alert').textContent = s;
  $('alert').hidden = !s
}

function popup(title, body, footer = '') {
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
  const attr = `data-index="${i}" data-key="${f.key}"`;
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
  return `<label class="field">${f.type==='checkbox'?html+safe(f.label):safe(f.label)+html}${f.help?`<small>${safe(f.help)}</small>`:''}</label>`;
}

function edit(end = false) {
  const first = byId[steps[0].id],
    multi = steps.length > 1;
  const count = first.min === first.max ? first.min : first.min + '–' + first.max;
  const info = steps.map(({
    id,
    options
  }, i) => {
    const t = byId[id];
    let warning = '';
    if (id === 'img_ocr') warning = `<p class="note">已检测语言包：${safe(catalog.ocr.join('、')||'无')}。金额和编号请对照原件复核。</p>`;
    if (group(id) === 'media' && !catalog.media) warning = '<p>请先安装 FFmpeg 和 ffprobe。</p>';
    return `${multi?`<div class="stephead"><b>${i+1}. ${t.name}</b><button data-remove="${i}" class="link">移除</button></div><p class="note">${safe(t.desc)}${i?' 输入：'+(t.accept||'任意文件')+'，'+t.min+'–'+t.max+' 个。':''}</p>`:''}
   ${warning}${t.fields.length?`<div class="fields">${t.fields.map(f=>field(f,options[f.key],i)).join('')}</div>`:''}`;
  }).join('');
  popup(badge(multi ? 'flow' : first.id) + safe(multi ? flowName || '自定义工作流' : first.name),
    `<div id="savebox" ${saveMode?'':'hidden'}><label class="field">工作流名称<input id="flowName" maxlength="48" placeholder="例如：每周账单核对" value="${safe(flowName)}"></label><div class="row"><span class="note">仅保存步骤和参数，请勿填写敏感信息。</span><button id="saveNow" class="primary">${flowIndex>=0?'更新工作流':'确认保存'}</button></div></div>
 <p>${multi?'前一步的输出会自动交给下一步，最后只下载最终结果。':safe(first.desc)}</p>
 <div class="row"><b>输入文件</b><button id="sample" class="link">载入示例文件</button></div>
 <input type="file" id="picker" hidden ${first.max>1?'multiple':''} accept="${first.accept}">
 <button class="drop" id="drop">${icon('upload')}点击选择，或将文件拖到这里
 <small>${first.accept?first.accept.replaceAll(',',' · '):'任意格式'}　/　${count} 个文件　/　共 200 MiB 以内</small></button>
 <div id="files"></div>${info}
 ${steps.length<6?`<select id="more" aria-label="添加下一步"><option value="">＋ 添加下一步</option>${stepOptions()}</select>`:''}`,
    `<button class="link" id="save">${icon('flow')}保存工作流</button><button class="primary" id="run">开始处理 ${icon('go')}</button>`);
  fileList();
  if (end) panel.scrollTop = panel.scrollHeight;
}

function fileList() {
  $('files').innerHTML = inputs.map((f, i) => `<div class="fileline"><small>${i+1}</small><span title="${safe(f.name)}">${safe(f.name)}</span><small>${size(f.size)}</small>
 <button class="icon" data-move="-1" data-n="${i}" aria-label="上移" ${i?'':'disabled'}>${icon('up')}</button>
 <button class="icon" data-move="1" data-n="${i}" aria-label="下移" ${i===inputs.length-1?'disabled':''}>${icon('down')}</button>
 <button class="icon" data-n="${i}" aria-label="移除文件">${icon('close')}</button></div>`).join('') + (inputs.length ? `<div class="row"><small>${inputs.length} 个文件，共 ${size(inputs.reduce((s,f)=>s+f.size,0))}</small><button class="link" id="clear">清空</button></div>` : '');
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
    if (opts) Object.assign(steps[0].options, opts);
    edit();
  } catch (e) {
    alertUser(e.message)
  }
}

function revoke() {
  if (resultURL) URL.revokeObjectURL(resultURL);
  resultURL = null;
}
async function run() {
  if (running) return;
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
      headers: {
        'X-Fangcun': '1'
      },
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
    popup('处理完成', `<div class="done"><span class="badge sheet">${icon('check')}</span><h3>${safe(name)}</h3>
    <p>${size(blob.size)}　·　关闭窗口前请保存文件</p>
    <a class="primary button" href="${resultURL}" download="${safe(name)}" id="download">${icon('download')}下载结果</a></div>`,
      '<button class="link" id="back">返回设置</button><button class="secondary" id="another">换一批文件</button>');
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
  popup('使用指南', `<h3>先用示例试一遍</h3><p>每个工具均提供本机示例。选择工具，点击「载入示例文件」，检查参数后开始处理。多份结果将自动打包为 ZIP。</p>
 <h3>工作流如何串联？</h3><p>在设置底部选择下一步，最多支持 6 步。每一步接收上一步的全部输出文件，请核对文件格式和数量。保存后可在工作流页面导出 JSON，也能在命令行运行。</p>
 <h3>隐私与限制</h3><p>文件交给运行此服务的计算机处理，原件保持不变。单次共 200 MiB，限时 5 分钟。请只在自己的电脑上处理可信来源的文件。收藏、最近使用的工具和保存的工作流参数保存在当前浏览器。</p>
 <h3>本机环境</h3><p>FFmpeg：${catalog.media?'已检测到':'未安装'}<br>OCR 语言包：${safe(catalog.ocr.join('、')||'未安装')}<br>中文识别需要 chi_sim 或 chi_tra，详细安装步骤见 README。</p>
 <h3>表格和文档</h3><p>表格默认读取首张工作表，结果以数据为主。PDF 转 Word 仅提取文字。OCR 可能误读数字，涉及金额时请人工核对。</p>`);
}
document.addEventListener('click', e => {
  const btn = e.target.closest('button');
  if (!btn || btn.disabled) return;
  const d = btn.dataset;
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
    if (d.remove === '0') inputs = [];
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
    case 'guide':
      guide();
      break;
    case 'menu':
    case 'veil':
      document.body.classList.toggle('open');
      break;
    case 'try':
      openFlow(demos[0]);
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
    alertUser();
  }
});
document.addEventListener('change', async e => {
  const el = e.target;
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
