'use strict';
const $ = id => document.getElementById(id);
const glyphs = {
  dashboard:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  flow:'M3 3h7v7H3zM14 14h7v7h-7zM6 10v5q0 3 3 3h5M16 6h5m-2.5-2.5v5',
  queue:'M3 3h18v6H3zM3 13h18M3 18h11M17 19l2 2 3-4',
  clock:'M3 12a9 9 0 1 0 18 0 9 9 0 1 0-18 0M12 7v5l3 2',
  templates:'M3 5q0-2 2-2h14q2 0 2 2v14q0 2-2 2H5q-2 0-2-2zM3 9h18M10 9v12',
  help:'M2 12a10 10 0 1 0 20 0 10 10 0 1 0-20 0M9 9a3 3 0 1 1 4 3q-1 1-1 2m0 3h.01',
  monitor:'M2 5q0-2 2-2h16q2 0 2 2v10q0 2-2 2H4q-2 0-2-2zM12 17v4M7 21h10',
  back:'M20 12H4m7-7-7 7 7 7', menu:'M3 6h18M3 12h18M3 18h18',
  refresh:'M21 10a9 9 0 0 0-16-4L3 9m0-5v5h5m-5 5a9 9 0 0 0 16 4l2-3m0 5v-5h-5',
  plus:'M12 4v16M4 12h16', bolt:'m14 2-11 12h8l-1 8 11-13h-8l1-7Z',
  play:'M6 4v16l14-8L6 4z', next:'m9 6 6 6-6 6', prev:'m15 6-6 6 6 6',
  search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0zm-2 5 6 6',
  copy:'M9 9h12v12H9zM5 15H3V3h12v2',
  upload:'M3 15v4q0 2 2 2h14q2 0 2-2v-4M12 16V3M6 9l6-6 6 6',
  download:'M3 15v4q0 2 2 2h14q2 0 2-2v-4M12 3v13M6 10l6 6 6-6',
  close:'m6 6 12 12M6 18 18 6', folder:'M2 8V5q0-1 2-1h5l3 3h8q2 0 2 2v9q0 2-2 2H4q-2 0-2-2zM2 10h20',
  check:'m4 12 5 5L20 6', edit:'m3 21 2-6L17 3q1-1 2 0l2 2q1 1 0 2L9 19zM14 6l4 4',
  scan:'M3 8V4h5m8 0h5v4M3 16v4h5m8 0h5v-4M2 12h20',
  archive:'M3 4h18v5H3zM5 9v11h14V9m-9 5h4',
  success:'M2 12a10 10 0 1 0 20 0 10 10 0 1 0-20 0m6 0 3 3 5-6',
  alert:'M2 12a10 10 0 1 0 20 0 10 10 0 1 0-20 0m10-5v6m0 4h.01',
  doc:'M5 2h9l5 5v15H5zM14 2v6h5M9 12h6M9 16h6',
  sheet:'M3 4h18v16H3zM3 10h18M3 15h18M10 10v10',
  img:'M3 4h18v16H3zM3 17l5-5 4 4 4-6 5 6M8 8h.1',
  file:'M3 6h8l2 3h8v11H3zM3 6V4h7l1 2',
  receipt:'M5 2h14v20l-3-2-4 2-4-2-3 2zM9 7h6M9 11h6M9 15h3',
  media:'M4 4h16v16H4zM10 9v6l5-3z',
  up:'m6 15 6-6 6 6', down:'m6 9 6 6 6-6',
  grip:'M9 5h.1M15 5h.1M9 12h.1M15 12h.1M9 19h.1M15 19h.1',
  trash:'M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7',
  arrow:'M4 12h16m-6-6 6 6-6 6'
};
function ico(name) {
  const ns = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(ns, 'svg');
  const path = document.createElementNS(ns, 'path');
  svg.setAttribute('viewBox', '0 0 24 24');
  svg.setAttribute('aria-hidden', 'true');
  path.setAttribute('d', glyphs[name] || glyphs.flow);
  svg.append(path);
  return svg;
}
for (const item of document.querySelectorAll('[data-icon]')) item.replaceWith(ico(item.dataset.icon));

// Keep all names, directory paths, logs and imported parameters as text.
function el(tag, css = '', ...children) {
  const node = document.createElement(tag);
  if (css) node.className = css;
  node.append(...children.filter(child=>child !== null && child !== undefined));
  return node;
}
function button(text, symbol, onClick, css = 'secondary') {
  const node = el('button', css, symbol && ico(symbol), text);
  node.type = 'button';
  node.addEventListener('click', onClick);
  return node;
}
function iconButton(label, symbol, fn) {
  const btn = button('',symbol,fn,'icon-btn');
  btn.title = label;
  btn.setAttribute('aria-label',label);
  return btn;
}
function badge(kind) {
  return el('span','badge '+kind,ico(kind));
}
function anchor(label, dest) {
  const node = el('a','link',label,ico('next'));
  node.href = dest;
  return node;
}
const categories = {sheet:'Excel 与表格',receipt:'票据',doc:'PDF 与文档',img:'图片与 OCR',file:'文件与文本',media:'音频与视频'};
const statuses = {queued:'排队中',running:'处理中',succeeded:'已完成',failed:'失败',skipped:'已跳过'};
const modes = {single:'逐个处理',pair:'成对处理',batch:'整批处理'};
const weekdays = ['周一','周二','周三','周四','周五','周六','周日'];
const pages = ['overview','rules','queue','logs','templates'];
const group = id => id.split('_')[0];
const stamp = date => date ? date.replace('T',' ').slice(0,19) : '—';
const compactTime = date => stamp(date).slice(5,16) || '—';
const tool = id => byId.get(id);
const toolLabel = id => tool(id)?.name || '未安装工具';
const inProgress = job => ['queued','running'].includes(job.status);
const allChoice = (label) => new Option(label,'all');
const pageSize = 12;
let byId, templates, page = 'overview', station, editing, detailState;
let queuedPage = 0, busy = false, syncing = false, generation = 0, toastTimer;
const displayError = (message = '') => {
  const node = $('editor').open ? $('editorError') : $('notice');
  node.hidden = !message;
  node.textContent = message;
};
function toast(message) {
  clearTimeout(toastTimer);
  const parent = document.querySelector('dialog[open]') || document.body;
  parent.append($('toast'));
  $('toast').textContent = message;
  $('toast').hidden = false;
  toastTimer = setTimeout(()=>$('toast').hidden = true, 3600);
}
async function api(action, body = {}) {
  const response = await fetch('/api/station/'+action, {
    method:'POST', headers:{'Content-Type':'application/json','X-Fangcun':'1'}, body:JSON.stringify(body)
  });
  const data = await response.json().catch(()=>null);
  if (!response.ok || !data || data.error) throw Error(data?.error || '无法连接工作站，请检查本机服务。');
  return data;
}
function receive(data, force = false) {
  const next = {root:data.root,rules:data.rules,jobs:data.jobs,logs:data.logs};
  if (!next.root || ![next.rules,next.jobs,next.logs].every(Array.isArray)) throw Error('工作站数据不完整，请刷新重试。');
  const changed = force || JSON.stringify(station) !== JSON.stringify(next);
  station = next;
  $('newRule').disabled = false;
  $('loading').hidden = true;
  $('connection').textContent = '服务在线';
  $('connection').className = 'status online';
  $('notice').hidden = true;
  if (changed) {
    $('ruleCount').textContent = station.rules.length;
    $('queueCount').textContent = station.jobs.filter(inProgress).length || '';
    refreshJobRules();
    render();
    if ($('detail').open && detailState?.job) showJob(detailState.job, true);
  }
}
async function sync(manual = false) {
  if (busy || syncing) return;
  const current = generation;
  syncing = true;
  if (manual) $('refresh').classList.add('rotating');
  try {
    const data = await api('state');
    if (current === generation) {
      receive(data, manual);
      if (manual) toast('已刷新工作站');
    }
  } catch (error) {
    if (current === generation) {
      $('connection').className = 'status failed';
      $('connection').textContent = '连接中断';
      $('loading').hidden = true;
      $('notice').hidden = false;
      $('notice').textContent = '无法同步本机状态。'+error.message;
    }
  } finally {
    syncing = false;
    $('refresh').classList.remove('rotating');
  }
}
async function perform(action, body, message, done) {
  if (busy) return toast('正在提交，请稍候。');
  busy = true;
  generation++;
  displayError();
  $('saveRule').disabled = true;
  document.body.classList.add('submitting');
  try {
    const data = await api(action, body);
    receive(data, true);
    if (done) done(data);
    if (data.notice || message) toast(data.notice || message);
  } catch (err) {
    if ($('detail').open) toast(err.message);
    else {
      displayError(err.message);
      if (!$('editor').open) $('notice').scrollIntoView({block:'nearest'});
    }
  } finally {
    busy = false;
    document.body.classList.remove('submitting');
    $('saveRule').disabled = false;
  }
}

function showPage(name) {
  page = pages.includes(name) ? name : 'overview';
  document.body.classList.remove('nav-open');
  $('menu').setAttribute('aria-expanded','false');
  for (const item of document.querySelectorAll('[data-page]')) {
    if (page === item.dataset.page) {
      item.setAttribute('aria-current','page');
      $('title').textContent = item.querySelector('svg').nextSibling.textContent;
    } else item.removeAttribute('aria-current');
  }
  if (station) render();
  window.scrollTo(0,0);
}
function jumpTo(name) {
  if (location.hash === '#'+name) showPage(name);
  else location.hash = name;
}
function goQueue(status='all', rule='all') {
  $('jobSearch').value = '';
  $('jobState').value = status;
  $('jobRule').value = rule;
  queuedPage = 0;
  jumpTo('queue');
}
function empty(title, body, action = null) {
  return el('div','empty',el('b','',title),el('p','',body),action);
}
function render() {
  for (const name of pages) $(name).hidden = page !== name;
  if (page === 'overview') overview();
  if (page === 'queue') queue();
  if (page === 'logs') logs();
  if (page === 'rules') rules();
  if (page === 'templates') $('templatesList').replaceChildren(...templates.map(templateCard));
}
function metric(label, value, glyph, tone, click) {
  const control = button('',null,click,'metric');
  control.replaceChildren(badge(glyph),el('span','',el('small','',label),el('b','',value)),ico('next'));
  control.classList.add(tone);
  return control;
}
function overview() {
  const {rules,jobs} = station;
  $('metrics').replaceChildren(
    metric('已启用规则',rules.filter(r=>r.enabled).length,'flow','purple',()=>{
      $('ruleSearch').value = '';
      $('ruleState').value = 'active';
      jumpTo('rules');
    }),
    metric('待处理和运行中',jobs.filter(inProgress).length,'queue','blue',()=>goQueue('pending')),
    metric('近期完成',jobs.filter(j=>j.status==='succeeded').length,'success','green',()=>goQueue('succeeded')),
    metric('近期失败',jobs.filter(j=>j.status==='failed').length,'alert','amber',()=>goQueue('failed'))
  );
  const heading = el('div','section-head',
    el('h2','',rules.length ? '自动化规则' : '从模板开始'),
    rules.length ? anchor('全部规则','#rules') : anchor('所有模板','#templates'));
  const list = rules.length ? el('div','',...rules.slice(0,3).map(r=>ruleCard(r,true))) :
    el('div','template-grid',...templates.slice(0,3).map(templateCard));
  $('quickRules').replaceChildren(heading,list);
  $('latest').replaceChildren(...jobRows(jobs.slice(0,4)));
}
function sequence(steps) {
  const trail = el('div','trail');
  steps.forEach(({id},i)=>{
    if (i) trail.append(ico('arrow'));
    trail.append(el('span','',toolLabel(id)));
  });
  return trail;
}
function templateCard(flow,index) {
  const btn = button('',null,()=>openEditor(null,flow),'template');
  btn.dataset.template = index;
  btn.replaceChildren(el('div','template-top',badge(group(flow.steps[0].id)),el('small','',flow.steps.length + ' 步')),
    el('b','',flow.name), flow.steps.length>1 ? sequence(flow.steps) :
      el('span','trail',flow.steps[0].id==='receipt_ledger' ? '按页识别票据，标记疑似重复项' :
       flow.steps[0].id==='sheet_reconcile' ? '成对核对订单号、金额和笔数' : toolLabel(flow.steps[0].id)),
    el('span','link','使用模板',ico('next')));
  return btn;
}
function schedule(rule) {
  return {watch:'自动监测',daily:'每天 '+rule.time,weekly:(weekdays[rule.weekday] || '')+' '+rule.time,manual:'手动扫描'}[rule.trigger];
}
function patterns(rule) {
  return [rule.pattern,rule.mode === 'pair' && rule.right_pattern].filter(Boolean).join(' ↔ ');
}
async function copy(text) {
  try {
    await navigator.clipboard.writeText(text);
    toast('已复制');
  } catch { toast('当前浏览器未允许复制，请选中文字手动复制。'); }
}
function pathRow(label, path, rule, kind) {
  const row = el('div','path-row',el('span','path-label',label),el('code','',path),
    iconButton('复制'+label,'copy',()=>copy(path)));
  if (rule) {
    const open = button('打开','folder',()=>perform('open',{id:rule.id,kind},'已请求打开目录'),'link');
    open.dataset.openDir = kind;
    row.append(open);
  }
  return row;
}
function scan(rule) {
  if (rule.mode==='pair' && rule.trigger!=='manual' &&
      !confirm('手动扫描将按当前两份文件配对，即使同一批号只有一侧更新，也不会等待另一侧变化。确认两边版本正确并立即扫描？')) return;
  perform('scan',{id:rule.id},'已请求扫描，文件稳定后会排入任务队列。');
}
function ruleCard(rule, compact = false) {
  const heading = el('div','rule-title',el('b','',rule.name),el('span','chip '+(rule.enabled?'succeeded':'paused'),rule.enabled?'已启用':'已暂停'));
  const sub = el('p','small',schedule(rule)+' · '+modes[rule.mode]+' · ',el('code','',patterns(rule)));
  const toggle = button('',null,()=>perform('toggle',{id:rule.id,enabled:!rule.enabled},rule.enabled?'已暂停自动触发':'规则已启用'),'switch');
  toggle.setAttribute('role','switch');
  toggle.setAttribute('aria-checked',String(rule.enabled));
  toggle.setAttribute('aria-label',(rule.enabled?'暂停':'启用') + rule.name);
  toggle.title = rule.enabled ? '暂停规则' : '启用规则';
  toggle.dataset.toggle = rule.id;
  const edit = iconButton('编辑规则','edit',()=>openEditor(rule));
  edit.dataset.edit = rule.id;
  const run = button('立即扫描','scan',()=>scan(rule));
  run.dataset.scan = rule.id;
  run.title = '手动扫描一次，已暂停的规则也可使用';
  const top = el('div','rule-top',badge(group(rule.steps[0].id)),el('div','grow',heading,sub),
    el('div','actions',run,edit,toggle));
  const article = el('article','paper rule',top);
  if (compact) {
    article.append(el('div','rule-foot',sequence(rule.steps),
      button('查看目录','folder',()=>showSaved(rule),'link')));
  } else {
    const paths = el('div','rule-paths',pathRow('收件目录',rule.inbox,rule,'inbox'),pathRow('结果目录',rule.outbox,rule,'outbox'));
    article.append(paths,sequence(rule.steps));
    const view = button('查看任务','queue',()=>goQueue('all',rule.id),'link');
    const download = iconButton('导出工作流','download',()=>exportWorkflow(rule));
    const archive = iconButton('归档规则','archive',()=>archiveRule(rule));
    archive.dataset.archive = rule.id;
    article.append(el('div','rule-foot',el('span','small','待匹配文件 '+(rule.pending ?? '—')+' 个'),view,download,archive));
  }
  article.dataset.rule = rule.id;
  return article;
}
function archiveRule(rule) {
  if (confirm('归档「'+rule.name+'」？归档后无法扫描或重试，原文件、结果和历史记录会保留。'))
    perform('archive',{id:rule.id},'已归档规则。');
}
function includes(text, query) {
  return String(text).toLocaleLowerCase().includes(query.trim().toLocaleLowerCase());
}
function rules() {
  const query = $('ruleSearch').value, filter = $('ruleState').value;
  const rows = station.rules.filter(r=>(filter==='all'||r.enabled===(filter==='active')) &&
    includes([r.name,r.inbox,r.outbox,patterns(r)].join(' '),query));
  $('rulesList').replaceChildren(...(rows.length ? rows.map(r=>ruleCard(r)) :
    [empty(station.rules.length?'没有符合条件的规则':'还没有自动化规则',
      station.rules.length?'调整关键词或状态后再试。':'从模板开始，或新建一条适合你的规则。',
      station.rules.length?null:button('新建规则','plus',()=>openEditor(),'primary'))]));
}
function refreshJobRules() {
  const chosen = $('jobRule').value;
  const names = new Map(station.rules.map(r=>[r.id,r.name]));
  for (const job of station.jobs) if (!names.has(job.rule_id)) names.set(job.rule_id,job.rule_name);
  $('jobRule').replaceChildren(allChoice('全部规则'),...Array.from(names,([id,name])=>new Option(name,id)));
  if (names.has(chosen)) $('jobRule').value = chosen;
}
function downloadLink(job) {
  const link = el('a','link',ico('download'),'下载');
  link.href = '/api/station/result/'+encodeURIComponent(job.id);
  link.download = job.result;
  link.dataset.result = job.id;
  link.onclick = async event=>{
    event.preventDefault();
    if (link.getAttribute('aria-busy')==='true') return;
    link.setAttribute('aria-busy','true');
    try {
      const response = await fetch(link.href);
      if (!response.ok) throw Error((await response.json()).error || '结果不可用，请检查结果目录。');
      const save = document.createElement('a');
      save.href = URL.createObjectURL(await response.blob());
      save.download = job.result;
      save.click();
      setTimeout(()=>URL.revokeObjectURL(save.href),15000);
    } catch (err) { toast(err.message); }
    finally { link.removeAttribute('aria-busy'); }
  };
  return link;
}
function retryButton(job) {
  const btn = button('重试','refresh',()=>perform('retry',{id:job.id},'已提交重试。'),'link');
  btn.dataset.retry = job.id;
  return btn;
}
function jobAction(job) {
  if (job.status==='succeeded' && job.result) return downloadLink(job);
  if (job.status==='failed' && station.rules.some(r=>r.id===job.rule_id)) return retryButton(job);
  return null;
}
function statusChip(job) {
  return el('span','chip '+job.status,statuses[job.status] || '未知状态');
}
function jobRows(jobs) {
  if (!jobs.length) return [empty('暂无任务',station.jobs.length ? '调整筛选条件后再试。':'试跑示例，或在收件目录放入符合规则的文件。')];
  const header = el('div','job table-head',...['规则与输入文件','任务状态','更新时间','操作'].map(label=>el('span','',label)));
  return [header,...jobs.map(job=>{
    const title = button('',null,()=>showJob(job.id),'job-name');
    title.dataset.job = job.id;
    title.replaceChildren(el('b','',job.rule_name),el('small','',job.files.join('、') || '等待文件'));
    const detail = button('详情',null,()=>showJob(job.id),'link');
    detail.dataset.details = job.id;
    return el('div','job',title,statusChip(job),el('time','',compactTime(job.updated||job.created)),
      el('div','actions',jobAction(job),detail));
  })];
}
function queue() {
  const q = $('jobSearch').value, st = $('jobState').value, selected = $('jobRule').value;
  const jobs = station.jobs.filter(j=>(st==='all'||(st==='pending'?inProgress(j):st===j.status)) &&
    (selected==='all'||selected===j.rule_id) && includes([j.rule_name,...j.files,j.result,j.id].join(' '),q));
  const max = Math.max(0,Math.ceil(jobs.length/pageSize)-1);
  queuedPage = Math.min(queuedPage,max);
  $('jobList').replaceChildren(...jobRows(jobs.slice(queuedPage*pageSize,(queuedPage+1)*pageSize)));
  const prev = iconButton('上一页','prev',()=>{queuedPage--; queue();});
  const next = iconButton('下一页','next',()=>{queuedPage++; queue();});
  prev.disabled = !queuedPage;
  next.disabled = queuedPage === max;
  $('jobPages').replaceChildren(el('small','','共 '+jobs.length+' 条 · 仅列出最近 100 条任务'),
    prev,el('span','',(queuedPage+1)+' / '+(max+1)),next);
}
function visibleLogs() {
  return station.logs.filter(l=>includes(l.time+' '+l.message,$('logSearch').value));
}
function logs() {
  const items = visibleLogs();
  $('copyLogs').disabled = !items.length;
  $('logList').replaceChildren(...(items.length ? items.map(line=>
    el('div','log',el('time','',stamp(line.time)),el('span','',line.message))) :
    [empty('暂无日志','运行规则后，这里会显示最近的工作站记录。')]));
}
function modal(title, body, buttons, state) {
  detailState = state;
  $('detailTitle').textContent = title;
  $('detailBody').replaceChildren(...body);
  $('detailActions').replaceChildren(...buttons);
  if (!$('detail').open) $('detail').showModal();
}
function showSaved(rule, demo = false) {
  const intro = demo ? '示例文件已经放入收件目录，已请求一次手动扫描。想持续监测新文件，请编辑此规则并改成“自动监测”。' :
    '请将符合下方文件名的资料复制到收件目录。原文件会保留，处理结果会另存。';
  const later = fn=>()=>{$('detail').close(); fn();};
  modal(demo?'示例规则已创建':'规则与目录',[
    el('h3','',rule.name),el('p','',intro),el('div','info',schedule(rule)+' · '+modes[rule.mode],
      el('code','',patterns(rule)),sequence(rule.steps)),
    pathRow('收件目录',rule.inbox,rule,'inbox'),pathRow('结果目录',rule.outbox,rule,'outbox')
  ],[button('编辑规则','edit',later(()=>openEditor(rule)),'link'),
    button('查看任务','queue',later(()=>goQueue('all',rule.id)),'primary')],{rule:rule.id});
}
function showJob(id, refresh = false) {
  const job = station.jobs.find(item=>item.id===id);
  if (!job) return;
  if (refresh && detailState.version === JSON.stringify(job)) return;
  const rule = station.rules.find(r=>r.id===job.rule_id);
  const fileList = el('ul','file-list',...job.files.map(name=>el('li','',ico('doc'),name)));
  const body = [el('div','detail-head',el('h3','',job.rule_name),statusChip(job)),
    el('div','detail-times',el('span','','创建于 '+stamp(job.created)),el('span','','更新于 '+stamp(job.updated)),
      el('span','','已尝试 '+job.attempts+' 次')),
    el('h4','','输入文件 · '+job.files.length),fileList];
  if (job.error) body.push(el('div','warning',job.error));
  if (job.result) body.push(el('h4','','结果文件'),el('p','',job.result));
  if (rule) body.push(pathRow('结果目录',rule.outbox,rule,'outbox'));
  if (job.status==='failed') body.push(el('p','',rule?'重试使用原任务的输入副本。如果更改了文件或步骤，请重新扫描。':'所属规则已归档。'));
  body.push(el('small','','任务编号 '+job.id));
  const actions = [button('关闭',null,()=>$('detail').close(),'secondary')];
  const act = jobAction(job);
  if (act && (rule || job.status==='succeeded')) {
    act.className = 'primary action-link';
    actions.push(act);
  }
  modal('任务详情',body,actions,{job:id,version:JSON.stringify(job)});
}
function guide() {
  modal('收件与运行说明',[
    el('h3','','一条规则，两份独立目录'),
    el('p','','保存规则时，方寸会在工作站目录下分配收件目录和结果目录。在“自动化规则”中可以打开或复制路径。修改名称不会移动目录。'),
    pathRow('工作站目录',station.root),
    el('h3','','文件名怎样匹配？'),
    el('p','','每个模式使用一个星号。例如 *.pdf 匹配 PDF 文件。逐个处理为每个文件建立独立任务。整批处理会包含目录中所有匹配文件，包括以前处理过的文件。'),
    el('p','','成对处理时，例如“订单-周一.csv”和“结算-周一.csv”，两边星号对应的批号要非空且完全一致。批号不同，即便内容相同也分别处理。缺少配对或匹配不唯一时先等待。'),
    el('p','','同一批号已处理过，只有一侧内容更新时，自动扫描会等另一侧也更新。确认两边版本无误后，点击“立即扫描”可使用当前两份文件，无需等待另一侧更新。'),
    el('h3','','何时开始处理？'),
    el('p','','请保持方寸应用运行。自动监测会等待文件写入稳定后再处理。定时规则按本机时间运行。手动扫描也可以用于已暂停的规则，不会改变启用状态。'),
    el('p','','同一规则和工作流会跳过已处理的相同内容，配对时也会区分批号。失败后系统最多尝试 3 次，之后可在任务详情中手动重试。'),
    el('h3','','文件会去哪里？'),
    el('p','','工作站在本机运行，原件保留。下载链接指向本机结果文件。归档会停止规则，仍保留目录和历史结果。请定期整理文件，仅处理可信来源的资料。')
  ],[button('知道了','check',()=>$('detail').close(),'primary')],{help:true});
}

function normalizedSteps(flow) {
  const steps = flow?.steps;
  if (!Array.isArray(steps) || steps.length < 1 || steps.length > 6) throw Error('工作流需要 1 到 6 步。');
  return steps.map((step, index)=>{
    const meta = tool(step?.id);
    if (!meta) throw Error(`第 ${index+1} 步包含未安装的工具。`);
    const opts = step.options ?? {};
    if (typeof opts !== 'object' || Array.isArray(opts)) throw Error(`请检查第 ${index+1} 步的参数。`);
    const options = {};
    for (const f of meta.fields) {
      const v = Object.hasOwn(opts, f.key) ? opts[f.key] : f.default;
      const invalid = typeof v !== typeof f.default ||
        (typeof v === 'string' && (v.length>8192 || v.includes('\0'))) ||
        (f.type === 'select' && !f.options.some(([key])=>key===v)) ||
        (f.type === 'number' && (!Number.isFinite(v) || v<f.min || v>f.max || ((f.step||1)===1 && !Number.isInteger(v))));
      if (invalid) throw Error(`请检查第 ${index+1} 步的「${f.label}」。`);
      options[f.key] = v;
    }
    return {id:meta.id,options};
  });
}
function exportWorkflow(rule) {
  try {
    const data = JSON.stringify({name:(rule.name || '自动化工作流').slice(0,48),steps:normalizedSteps(rule)},null,2);
    const blob = new Blob([data],{type:'application/json'});
    if (blob.size>65536) throw Error('参数过长，请将配置缩小至 64 KiB 以内。');
    const link = document.createElement('a');
    link.download = '方寸工作流.json';
    link.href = URL.createObjectURL(blob);
    link.click();
    setTimeout(()=>URL.revokeObjectURL(link.href),15000);
  } catch (e) {
    displayError(e.message);
  }
}
async function importFlow(file) {
  try {
    if (!file) return;
    if (file.size > 65536) throw Error('配置文件不能超过 64 KiB。');
    let obj;
    try { obj = JSON.parse(await file.text()); }
    catch { throw Error('无法读取工作流，请选择有效的 JSON 配置。'); }
    if (Array.isArray(obj)) obj = {steps:obj};
    const flow = {name:typeof obj?.name==='string'?obj.name:'导入的工作流',steps:normalizedSteps(obj)};
    if ($('editor').open) applyFlow(flow);
    else openEditor(null, flow);
  } catch (error) {
    displayError(error.message);
  } finally {
    $('flowFile').value = '';
  }
}
function defaultMode(id, steps = []) {
  if (['sheet_reconcile','sheet_lookup'].includes(id)) return 'pair';
  if (id==='receipt_ledger'||tool(id)?.min>1||steps.some(s=>s.id==='img_pdf')) return 'batch';
  return 'single';
}
function presetPatterns() {
  const first = editing.steps[0]?.id;
  const ext = tool(first)?.accept.split(',')[0] || '';
  const paired = $('mode').value==='pair';
  const type = ['sheet_reconcile','sheet_lookup'].includes(first) ? '.csv' : ext;
  $('pattern').value = paired ? '订单-*'+type : first==='receipt_ledger' ? '*' : '*'+type;
  $('rightPattern').value = paired ? '结算-*'+type : '';
}
function showTrigger() {
  const trigger = $('triggerType').value;
  const pair = $('mode').value==='pair', timed = ['weekly','daily'].includes(trigger);
  $('patternLabel').textContent = pair ? '左表文件名' : '匹配文件名';
  $('secondPattern').hidden = !pair;
  $('rightPattern').required = pair;
  $('weekdayField').hidden = trigger !== 'weekly';
  $('timeField').hidden = !timed;
  $('triggerTime').required = timed;
  const sample = [$('pattern').value,$('rightPattern').value].map(v=>v.replace('*','周一'));
  const hint = pair ? '两侧 * 对应同一个非空批号。例如 '+sample[0]+' 和 '+sample[1]+'。不同批号分别处理。同批号仅一侧更新时，自动扫描会等待另一侧更新。手动扫描直接使用当前两份文件。' :
    $('mode').value==='batch' ? '每次会处理目录中所有匹配文件，包括之前的文件。' : '每个文件独立处理。例如 *.pdf 匹配 PDF 文件。';
  $('patternHint').textContent = hint;
}
function openEditor(rule=null, flow=null) {
  try {
    const seed = rule || flow;
    const steps = seed ? normalizedSteps(seed) : [];
    editing = {id:rule?.id,steps,active:0,dirty:false};
    $('ruleForm').reset();
    $('editTitle').textContent = rule ? '编辑规则' : '新建规则';
    $('ruleName').value = (seed?.name || '').slice(0,80);
    $('enabled').checked = rule?.enabled ?? true;
    $('mode').value = rule?.mode || defaultMode(steps[0]?.id, steps);
    $('triggerType').value = rule?.trigger || 'watch';
    $('triggerTime').value = rule?.time || '09:00';
    $('weekday').value = String(rule?.weekday ?? 0);
    if (rule) {
      $('pattern').value = rule.pattern;
      $('rightPattern').value = rule.right_pattern;
    } else presetPatterns();
    $('inboxHint').replaceChildren(el('b','',rule ? '收件目录' : '保存后自动分配收件目录'),
      el('code','',rule?.inbox || station.root),
      el('span','',rule ? '更改名称不会移动目录。' : '每条规则的收件与结果目录均独立。请保持方寸运行。'));
    $('chooseTemplate').value = '';
    showTrigger();
    renderSteps();
    $('editorError').hidden = true;
    $('editor').showModal();
    $('ruleName').focus();
  } catch (error) { displayError(error.message); }
}
function applyFlow(flow) {
  try {
    const next = normalizedSteps(flow);
    if (editing.steps.length && !confirm('用所选工作流替换现有步骤和参数？')) return;
    editing.steps = next;
    editing.active = 0;
    editing.dirty = true;
    if (!$('ruleName').value.trim()) $('ruleName').value = flow.name.slice(0,80);
    if (!editing.id) {
      $('mode').value = defaultMode(next[0].id,next);
      presetPatterns();
    }
    showTrigger();
    renderSteps();
    displayError();
  } catch (e) { displayError(e.message); }
}
function field(f,step,index) {
  const val = step.options[f.key];
  const control = document.createElement(f.type === 'select' || f.type === 'textarea' ? f.type : 'input');
  if (f.type === 'select') {
    for (const [key,name] of f.options) control.add(new Option(name,key));
    control.value = val;
  } else if (f.type === 'checkbox') {
    control.type='checkbox';
    control.checked = val;
  } else if (f.type === 'number') {
    control.type = 'number';
    control.min = f.min;
    control.max = f.max;
    control.step = f.step ?? 1;
    control.required = true;
    control.value = val ?? '';
  } else {
    control.maxLength = 8192;
    control.value = val;
    control.placeholder = f.placeholder || '';
  }
  control.dataset.key = f.key;
  control.dataset.index = index;
  control.addEventListener('input',()=>{
    step.options[f.key] = f.type==='checkbox'? control.checked : f.type==='number' ? control.valueAsNumber : control.value;
  });
  const check = f.type==='checkbox';
  const label = el('label',check?'check':'field',...(check ? [control,f.label] : [f.label,control]));
  const hint = f.help ? el('small','',f.help) : null;
  return el('div',f.type==='textarea' || check?'wide':'',label,hint);
}
function moveStep(from,to) {
  if (from===to || from<0 || to<0 || to>=editing.steps.length) return;
  const [step] = editing.steps.splice(from,1);
  editing.steps.splice(to,0,step);
  editing.active = to;
  editing.dirty = true;
  renderSteps(true);
}
function buildStep(step,index) {
  const open = editing.active === index, meta = tool(step.id);
  const container = el('article','step'+(open?' expanded':''));
  container.dataset.step = index;
  container.dataset.tool = step.id;
  const handle = el('span','handle',ico('grip'));
  handle.draggable = true;
  handle.title = '拖动排序';
  handle.addEventListener('dragstart',event=>{
    event.dataTransfer.effectAllowed='move';
    event.dataTransfer.setData('text/plain',String(index));
    editing.drag = index;
    container.classList.add('dragging');
  });
  handle.addEventListener('dragend',()=>{
    delete editing.drag;
    for (const target of $('stepsList').children) target.classList.remove('dragging','over');
  });
  container.addEventListener('dragover',event=>{
    if (editing.drag===undefined) return;
    event.preventDefault();
    event.dataTransfer.dropEffect='move';
    if (editing.drag!==index) container.classList.add('over');
  });
  container.addEventListener('dragleave',event=>{
    if (!container.contains(event.relatedTarget)) container.classList.remove('over');
  });
  container.addEventListener('drop',event=>{
    if (editing.drag===undefined) return;
    event.preventDefault();
    const from = editing.drag;
    delete editing.drag;
    moveStep(from,index);
  });
  const toggle = button('',null,()=>{
    editing.active = open ? -1 : index;
    renderSteps(true);
  },'step-title');
  toggle.setAttribute('aria-expanded',String(open));
  toggle.replaceChildren(el('span','number',index+1),el('b','',meta.name),ico(open?'up':'down'));
  const up = iconButton('上移步骤','up',()=>moveStep(index,index-1));
  const down = iconButton('下移步骤','down',()=>moveStep(index,index+1));
  up.disabled = index===0;
  down.disabled = index===editing.steps.length-1;
  const remove = iconButton('移除步骤','trash',()=>{
    editing.steps.splice(index,1);
    editing.dirty=true;
    editing.active = Math.min(index,editing.steps.length-1);
    renderSteps();
  });
  container.append(el('div','step-head',handle,toggle,up,down,remove));
  if (open) {
    const count = meta.min===meta.max ? meta.min : meta.min+'–'+meta.max;
    const details = el('div','step-details',
      el('p','',meta.desc),el('small','',`输入 ${count} 个文件 · ${meta.accept || '任意格式'}`));
    if (meta.fields.length) details.append(el('div','params',...meta.fields.map(f=>field(f,step,index))));
    container.append(details);
  }
  return container;
}
function renderSteps(reveal = false) {
  const {steps,active} = editing;
  $('stepCount').textContent = steps.length+' / 6';
  $('stepsList').replaceChildren(...steps.map(buildStep));
  if (!steps.length) $('stepsList').append(empty('选择第一步','从上方选用模板，或从下方逐步添加工具。'));
  $('addStep').value = '';
  $('addStep').hidden = steps.length>=6;
  if (reveal && active>=0) {
    const row = $('stepsList').children[active];
    row.querySelector('.step-title').focus({preventScroll:true});
    row.scrollIntoView({block:'nearest'});
  }
}
function addStep(id) {
  if (!id || editing.steps.length>=6) return;
  editing.steps.push(...normalizedSteps({steps:[{id}]}));
  editing.active = editing.steps.length-1;
  editing.dirty = true;
  if (editing.steps.length===1 && !editing.id && $('pattern').value==='*') {
    $('mode').value=defaultMode(id);
    presetPatterns();
    showTrigger();
  }
  renderSteps(true);
  displayError();
}
function checkPattern(pattern) {
  if (pattern.length>160 || pattern.startsWith('.') || pattern.split('*').length!==2 || /[/\\?[\]]|\.\./.test(pattern))
    throw Error('每个文件名模式须含一个 *，限 160 字。不能使用路径、问号、方括号或连续两个点。');
}
function payload() {
  const steps = normalizedSteps(editing);
  const rule = {
    name:$('ruleName').value.trim(),enabled:$('enabled').checked,
    mode:$('mode').value,pattern:$('pattern').value.trim(),
    right_pattern:$('mode').value==='pair' ? $('rightPattern').value.trim() : '',
    trigger:$('triggerType').value,time:$('triggerTime').value || '09:00',
    weekday:Number($('weekday').value),steps
  };
  if (editing.id) rule.id=editing.id;
  if (!rule.name) throw Error('请填写规则名称。');
  checkPattern(rule.pattern);
  const meta=tool(steps[0].id);
  if (['sheet_reconcile','sheet_lookup'].includes(meta.id) && rule.mode!=='pair')
    throw Error('此工具须按左右顺序接收文件，请使用成对处理。');
  if (rule.mode==='pair') {
    checkPattern(rule.right_pattern);
    if (rule.pattern===rule.right_pattern) throw Error('左右文件名模式必须不同。');
    if (meta.min>2 || meta.max<2) throw Error('第一步无法一次处理两个文件，请修改收件方式。');
  }
  if (rule.mode==='single' && meta.min>1) throw Error('第一步至少需要 '+meta.min+' 份文件，请改用成对或整批处理。');
  return rule;
}
function submit(event) {
  event.preventDefault();
  try {
    const rule = payload();
    perform('save',{rule},'规则已保存',data=>{
      $('editor').close();
      $('ruleSearch').value='';
      $('ruleState').value='all';
      jumpTo('rules');
      if (data.saved) showSaved(data.saved);
    });
  } catch (error) { displayError(error.message); }
}
function setupTemplates(flows) {
  const featured = [
    {name:'订单与结算对账',steps:[{id:'sheet_reconcile',options:{
      left_key:'订单号',right_key:'订单号',left_amount:'金额',right_amount:'金额',trace:true
    }}]},
    {name:'票据识别与去重台账',steps:[{id:'receipt_ledger'}]}
  ];
  const available = flow => Array.isArray(flow?.steps) && flow.steps.length && flow.steps.every(s=>byId.has(s.id));
  const existing = new Set(flows.filter(f=>f.steps.length===1).map(f=>f.steps[0].id));
  templates = [...featured.filter(f=>!existing.has(f.steps[0].id)),...flows].filter(available);
  let saved = [];
  try {
    const entries = JSON.parse(localStorage.getItem('fc1.flows'));
    if (Array.isArray(entries)) saved=entries.filter(flow=>{
      try { normalizedSteps(flow); return typeof flow.name==='string'; }
      catch { return false; }
    });
  } catch { /* Local storage may be unavailable. */ }
  $('chooseTemplate').replaceChildren(new Option('从模板或已保存的工作流开始…',''));
  for (const [name,items] of [['内置模板',templates],['工具箱中保存的工作流',saved]]) {
    if (!items.length) continue;
    const layer=document.createElement('optgroup');
    layer.label=name;
    items.forEach((flow,i)=>layer.append(new Option(flow.name,i+(items===saved?templates.length:0))));
    $('chooseTemplate').append(layer);
  }
  templates = templates.concat(saved);
  $('addStep').replaceChildren(new Option('＋ 添加处理步骤',''));
  for (const [category,name] of Object.entries(categories)) {
    const layer=document.createElement('optgroup');
    layer.label=name;
    for (const meta of byId.values()) {
      if (group(meta.id)===category) layer.append(new Option(meta.name,meta.id));
    }
    if (layer.childElementCount) $('addStep').append(layer);
  }
  $('demoType').querySelector('[value=receipt]').disabled = !byId.has('receipt_ledger');
}
function allowClose() {
  return !busy && (!editing?.dirty || confirm('关闭后，本次未保存的规则修改将丢失。确认关闭？'));
}
function setupEvents() {
  window.addEventListener('hashchange',()=>showPage(location.hash.slice(1)));
  document.addEventListener('visibilitychange',()=>{if (!document.hidden && byId) sync();});
  $('menu').onclick=()=>{
    const open = document.body.classList.toggle('nav-open');
    $('menu').setAttribute('aria-expanded',String(open));
  };
  $('shade').onclick=()=>$('menu').click();
  document.addEventListener('keydown',e=>{
    if (e.key==='Escape' && document.body.classList.contains('nav-open') && !document.querySelector('dialog[open]'))
      $('menu').click();
  });
  for (const node of document.querySelectorAll('[data-page]')) node.addEventListener('click',()=>{
    document.body.classList.remove('nav-open');
    $('menu').setAttribute('aria-expanded','false');
  });
  for (const node of document.querySelectorAll('[data-help]')) node.onclick=()=>{
    if (!station) return;
    document.body.classList.remove('nav-open');
    $('menu').setAttribute('aria-expanded','false');
    guide();
  };
  for (const node of document.querySelectorAll('[data-import]')) node.onclick=()=>$('flowFile').click();
  for (const node of document.querySelectorAll('[data-close]')) node.onclick=()=>{
    const dialog = node.closest('dialog');
    if (dialog!==$('editor') || allowClose()) dialog.close();
  };
  $('editor').addEventListener('cancel',e=>{if (!allowClose()) e.preventDefault();});
  $('detail').addEventListener('close',()=>{detailState=null;});
  $('refresh').onclick=()=>byId?sync(true):location.reload();
  $('newRule').onclick=()=>openEditor();
  $('demo').onclick=()=>perform('demo',{template:$('demoType').value},'已创建手动示例规则。',data=>{
    if (data.saved) showSaved(data.saved,true);
    else goQueue();
  });
  $('flowFile').onchange=()=>importFlow($('flowFile').files[0]);
  $('chooseTemplate').onchange=e=>{
    if (e.target.value!=='') applyFlow(templates[Number(e.target.value)]);
    e.target.value='';
  };
  $('addStep').onchange=()=>addStep($('addStep').value);
  $('ruleForm').oninput=()=>{
    editing.dirty = true;
    displayError();
  };
  $('ruleForm').onsubmit=submit;
  $('mode').onchange=()=>{
    if ($('mode').value==='pair' && !$('rightPattern').value) {
      const ext = tool(editing.steps[0]?.id)?.accept.split(',')[0] || '.csv';
      if ($('pattern').value==='*' || $('pattern').value==='*'+ext) presetPatterns();
      else $('rightPattern').value='结算-*'+ext;
    }
    showTrigger();
  };
  for (const id of ['pattern','rightPattern']) $(id).addEventListener('input',showTrigger);
  $('triggerType').onchange=showTrigger;
  $('exportFlow').onclick=()=>exportWorkflow({name:$('ruleName').value,steps:editing.steps});
  $('ruleSearch').oninput=rules;
  $('ruleState').onchange=rules;
  $('jobState').replaceChildren(allChoice('全部状态'),new Option('待处理和运行中','pending'),
    ...Object.entries(statuses).map(([key,label])=>new Option(label,key)));
  for (const id of ['jobSearch','jobState','jobRule']) $(id).oninput=()=>{queuedPage=0;queue();};
  $('logSearch').oninput=logs;
  $('copyLogs').onclick=()=>copy(visibleLogs().map(line=>stamp(line.time)+'  '+line.message).join('\n'));
}
async function init() {
  setupEvents();
  showPage(location.hash.slice(1));
  const [catalog,flows] = await Promise.all(['/api/tools','/static/flows.json'].map(async url=>{
    const response = await fetch(url);
    if (!response.ok) throw Error('工具或规则模板加载失败，请刷新。');
    return response.json();
  }));
  byId = new Map(catalog.tools.map(meta=>[meta.id,meta]));
  $('version').textContent = '方寸办公 '+(catalog.version || '2.0');
  setupTemplates(flows);
  await sync();
  setInterval(()=>{if (!document.hidden) sync();},5000);
}
init().catch(error=>{
  $('loading').hidden = true;
  displayError('工作站未能加载，请刷新重试。'+error.message);
  $('refresh').onclick=()=>location.reload();
});
