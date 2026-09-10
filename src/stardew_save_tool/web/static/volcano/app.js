import init, {GameSettings, main_update, render_map} from '../vendor/volcano/sdv_volcano.js';
import {settingsFromSave} from './save-settings.js';
import {localize} from './translate.js';

const $ = id => document.getElementById(id);
const form = $('volcano-form');
const status = $('volcano-status');
const canvas = $('map-canvas');
const settingsKeys = ['seed', 'days_played', 'max_luck_lvl', 'legacy_rng', 'post_1_6_4', 'has_caldera', 'cracked_coconut', 'special_charm'];
let ready = false;

function showStatus(message, error = false) {
  status.textContent = message;
  status.className = `status show ${error ? 'error' : 'success'}`;
}
function settings() {
  const value = new GameSettings();
  for (const key of settingsKeys) {
    const field = $(key);
    value[key === 'cracked_coconut' ? 'cracked_golden_coconut' : key] = field.type === 'checkbox' ? field.checked : Number(field.value);
  }
  return value;
}
function resetMap() {
  canvas.hidden = true;
  $('map-placeholder').hidden = false;
  $('map-notes').replaceChildren();
}
function update() {
  if (!ready || !form.reportValidity()) return;
  try {
    main_update(settings());
    localize($('goodies'));
    localize($('map-sel'));
    const day = Number($('days_played').value) - 1;
    $('day_name').textContent = `第 ${Math.floor(day / 112) + 1} 年 ${['春', '夏', '秋', '冬'][Math.floor(day / 28) % 4]} ${day % 28 + 1} 日`;
    if (!$('goodies').textContent.trim()) $('goodies').textContent = '这一天没有预测到宝箱或龙牙。';
    // Make luck conditions readable on touchscreens as well as on hover.
    for (const span of $('map-sel').querySelectorAll('span[title]')) {
      const note = document.createElement('small'); note.textContent = span.title; span.append(note);
    }
    resetMap();
    $('volcano-results').hidden = false;
    showStatus('预测完成。点击楼层布局编号查看地图。');
  } catch (error) {
    $('volcano-results').hidden = true;
    showStatus(`预测失败：${error.message}`, true);
  }
}

const tiles = new Image();
tiles.src = '/static/vendor/volcano/icons/maptiles_8.png';
function drawMap(button) {
  try {
    canvas.width = canvas.height = 512;
    $('map-notes').innerHTML = render_map(settings(), Number(button.dataset.lvl), Number(button.dataset.layout), canvas.getContext('2d'), tiles, 8);
    localize($('map-notes'));
    canvas.hidden = false;
    canvas.setAttribute('aria-label', `第 ${button.dataset.lvl} 层，布局 ${button.dataset.layout} 示意地图`);
    $('map-placeholder').hidden = true;
    for (const item of $('map-sel').querySelectorAll('button')) item.setAttribute('aria-pressed', String(item === button));
  } catch (error) { showStatus(`地图加载失败：${error.message}`, true); }
}
$('map-sel').addEventListener('click', event => {
  const button = event.target.closest('.layout-btn');
  if (button) drawMap(button);
});
$('big-map').addEventListener('change', () => canvas.classList.toggle('large', $('big-map').checked));
form.addEventListener('submit', event => { event.preventDefault(); update(); });
form.addEventListener('input', () => {
  $('volcano-results').hidden = true;
  status.className = 'status';
  resetMap();
});
for (const step of [-1, 1]) $(step < 0 ? 'previous-day' : 'next-day').addEventListener('click', () => {
  const day = Number($('days_played').value) + step;
  if (day < 1 || day > 1000000) return;
  $('days_played').value = day;
  update();
});
for (const radio of document.querySelectorAll('input[name="volcano-mode"]')) radio.addEventListener('change', () => {
  $('volcano-upload').hidden = radio.value !== 'save';
});
SaveFile.bind({
  input: $('volcano-file'), zone: $('volcano-dropzone'),
  onFile: async file => {
    const data = settingsFromSave(await SaveFile.readXML(file));
    for (const key of settingsKeys) {
      const field = $(key);
      if (field.type === 'checkbox') field.checked = data[key]; else field.value = data[key];
    }
    $('save-label').textContent = data.label;
    update();
  },
  onError: error => { $('volcano-results').hidden = true; showStatus(error.message, true); }
});

try {
  await Promise.all([init(), tiles.decode()]);
  ready = true;
  $('predict-volcano').disabled = false;
  showStatus('工具已就绪。上传存档，或填写种子与游戏进度开始预测。');
} catch (error) { showStatus(`预测模块加载失败，请刷新页面重试：${error.message}`, true); }
