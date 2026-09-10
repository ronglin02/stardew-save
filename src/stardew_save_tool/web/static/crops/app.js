import {calculate, FERTILIZERS} from './engine.js';
const $ = id => document.getElementById(id);
const form = $('crop-form');
const format = value => value === null ? '—' : value.toLocaleString('zh-CN', {maximumFractionDigits: 2});
const numbers = ['season', 'startDay', 'days', 'planted', 'budget', 'level', 'fertilizerCost', 'aging'];
const checks = ['crossSeason', 'buySeed', 'paddy', 'extra', 'rawFallback'];
const selects = ['processing', 'profession', 'quality', 'fertilizer'];
let rows = [];
function node(tag, text, className) {
  const element = document.createElement(tag);
  if (text !== undefined) element.textContent = text;
  if (className) element.className = className;
  return element;
}
function options() {
  return Object.fromEntries([
    ...numbers.map(key => [key, Number($(key).value)]),
    ...checks.map(key => [key, $(key).checked]),
    ...selects.map(key => [key, $(key).value]),
    ['sources', Array.from(document.querySelectorAll('input[name="source"]:checked'), field => field.value)]
  ]);
}
function visibleRows() {
  const query = $('crop-filter').value.trim().toLowerCase();
  const metric = $('metric').value;
  return rows.filter(row => row.name.includes(query) || row.id.includes(query))
    .sort((a, b) => (b[metric] ?? -Infinity) - (a[metric] ?? -Infinity) || a.name.localeCompare(b.name, 'zh-CN'));
}
function render() {
  const visible = visibleRows();
  const metric = $('metric').value;
  const unit = metric.toLowerCase().includes('roi') ? '%' : ' g';
  $('crop-subtitle').textContent = `${visible.length} 种作物 · 按${$('metric').selectedOptions[0].textContent}排序 · 收入为期望值`;
  $('crop-rows').replaceChildren();
  $('crop-empty').hidden = visible.length > 0;
  $('export-csv').disabled = visible.length === 0;
  for (const row of visible) {
    const tr = node('tr');
    const name = node('td', row.name);
    name.append(node('small', row.processing));
    tr.append(name);
    const values = [row.planted, `${row.growthDays} / ${row.regrow || '—'} 天`, row.harvests, row.quantity,
      row.revenue, row.seedCost, row.fertilizerCost, row.profit, row.daily, row.roi === null ? '—' : `${format(row.roi)}%`];
    values.forEach((value, i) => {
      const td = node('td', typeof value === 'number' ? format(value) : value);
      if (i === 6 || i === 7 || i === 8) td.className = i >= 7 ? (value >= 0 ? 'positive' : 'negative') : '';
      if (i === 2) td.title = `收获日（从所选季节起计）：${row.dates.join('、') || '无'}`;
      tr.append(td);
    });
    $('crop-rows').append(tr);
  }
  const best = visible[0];
  $('profit-summary').replaceChildren();
  if (best) for (const [label, value] of [
    ['当前排序首位', best.name], ['预计净利润', `${format(best.profit)} g`], ['种子与肥料成本', `${format(best.cost)} g`]
  ]) {
    const card = node('div');card.append(node('small', label), node('strong', value));$('profit-summary').append(card);
  }
  const chart = $('profit-chart');chart.replaceChildren();
  const top = visible.slice(0, 10);
  const scale = Math.max(1, ...top.map(row => Math.abs(row[metric] || 0)));
  chart.setAttribute('aria-label', `前十种作物${$('metric').selectedOptions[0].textContent}：${top.map(row => `${row.name} ${format(row[metric])}${row[metric] === null ? '' : unit}`).join('，')}`);
  for (const row of top) {
    const bar = node('div', undefined, 'profit-bar');
    const track = node('div', undefined, 'profit-bar-track');
    const fill = node('div', undefined, `profit-bar-fill ${row[metric] < 0 ? 'negative' : ''}`);
    fill.style.width = `${Math.abs(row[metric] || 0) / scale * 100}%`;
    track.append(fill);bar.append(node('span', row.name), track, node('span', `${format(row[metric])}${row[metric] === null ? '' : unit}`));chart.append(bar);
  }
}
function update() {
  if (!form.reportValidity()) return;
  try {
    rows = calculate(options());
    render();
    $('crop-status').className = 'status';
    $('crop-results').hidden = false;
  } catch (error) {
    $('crop-results').hidden = true;
    $('crop-status').className = 'status show error';
    $('crop-status').textContent = error.message;
  }
}
form.addEventListener('submit', event => { event.preventDefault(); update(); });
form.addEventListener('change', event => {
  if (event.target.id === 'fertilizer') $('fertilizerCost').value = FERTILIZERS[$('fertilizer').value].cost;
  $('duration-field').hidden = $('season').value !== '4';
  $('cross-field').hidden = $('season').value === '4';
  $('aging-field').hidden = $('processing').value !== 'keg';
  $('budget').disabled = !$('buySeed').checked;
  $('fertilizerCost').disabled = $('fertilizer').value === 'none';
  update();
});
form.addEventListener('input', () => { $('crop-results').hidden = true; });
$('crop-filter').addEventListener('input', render);
$('export-csv').addEventListener('click', () => {
  const content = [['作物', '加工', '数量', '收获次数', '预计产量', '收入', '种子成本', '肥料成本', '净利润', '每日利润', '回报率(%)'],
    ...visibleRows().map(row => [row.name, row.processing, row.planted, row.harvests, row.quantity, row.revenue,
      row.seedCost, row.fertilizerCost, row.profit, row.daily, row.roi])]
    .map(row => row.map(value => `"${String(value ?? '').replaceAll('"', '""')}"`).join(',')).join('\r\n');
  const url = URL.createObjectURL(new Blob(['\uFEFF' + content], {type: 'text/csv;charset=utf-8'}));
  const link = node('a');link.href = url;link.download = '星露谷_作物利润.csv';document.body.append(link);link.click();link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
});
$('fertilizerCost').disabled = true;
update();
