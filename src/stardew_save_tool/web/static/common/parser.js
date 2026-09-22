(() => {
  'use strict';
  const input = document.querySelector('#save-file');
  const dropzone = document.querySelector('#dropzone');
  const fileName = document.querySelector('#file-name');
  const parseButton = document.querySelector('#parse-button');
  const status = document.querySelector('#parse-status');
  const results = document.querySelector('#results');
  const preview = document.querySelector('#preview');
  const chips = document.querySelector('#summary-chips');
  const subtitle = document.querySelector('#result-subtitle');
  let selectedFile = null;
  let report = null;

  const setStatus = (kind, message, spinning = false) => {
    status.className = `status show ${kind}`;
    status.replaceChildren();
    if (spinning) {
      const spinner = document.createElement('span');
      spinner.className = 'spinner';
      spinner.setAttribute('aria-hidden', 'true');
      status.append(spinner);
    }
    const text = document.createElement('span');
    text.textContent = message;
    status.append(text);
  };

  const choose = (file) => {
    if (!file) return;
    selectedFile = file;
    fileName.hidden = false;
    fileName.textContent = `${file.name} · ${(file.size / 1024 / 1024).toFixed(2)} MiB`;
    parseButton.disabled = false;
    status.className = 'status';
  };

  SaveFile.bind({input, zone: dropzone, onFile: choose,
    onError: error => { selectedFile = null; parseButton.disabled = true; fileName.hidden = true; setStatus('error', error.message); }});

  const errorMessage = async (response) => {
    try {
      const payload = await response.json();
      return payload.detail || payload.message || `请求失败（HTTP ${response.status}）`;
    } catch (_) {
      return `请求失败（HTTP ${response.status}）`;
    }
  };

  parseButton.addEventListener('click', async () => {
    if (!selectedFile) return;
    const file = selectedFile;
    const detail = document.querySelector('input[name="detail"]:checked').value;
    const redact = document.querySelector('#redact').checked;
    parseButton.disabled = true;
    input.disabled = true;
    setStatus('loading', '正在读取、校验并整理存档……', true);
    try {
      const response = await fetch(`/api/reports?detail=${encodeURIComponent(detail)}&redact=${redact}`, {
        method: 'POST',
        headers: {'Content-Type': 'application/octet-stream', 'X-Save-Filename': encodeURIComponent(file.name)},
        body: file,
        cache: 'no-store'
      });
      if (!response.ok) throw new Error(await errorMessage(response));
      report = await response.json();
      const parsed = new DOMParser().parseFromString(report.html, 'text/html');
      const article = parsed.querySelector('article');
      // Only copy the report renderer's inert formatting vocabulary. Save names
      // and mod strings must never introduce executable markup into the page.
      const allowed = new Set(['ARTICLE', 'DIV', 'H1', 'H2', 'H3', 'H4', 'H5', 'P',
        'UL', 'LI', 'TABLE', 'THEAD', 'TBODY', 'TR', 'TH', 'TD', 'STRONG', 'CODE', 'A', 'BLOCKQUOTE', 'BR']);
      const copy = node => {
        if (node.nodeType === Node.TEXT_NODE) return document.createTextNode(node.textContent);
        if (node.nodeType !== Node.ELEMENT_NODE || !allowed.has(node.tagName)) return document.createTextNode('');
        const element = document.createElement(node.tagName.toLowerCase());
        if (node.id) element.id = `report-${node.id}`;
        if (node.tagName === 'A' && node.getAttribute('href')?.startsWith('#'))
          element.setAttribute('href', `#report-${node.getAttribute('href').slice(1)}`);
        if (node.classList.contains('table-wrap')) element.className = 'table-wrap';
        node.childNodes.forEach(child => element.append(copy(child)));
        return element;
      };
      if (!article) throw new Error('报告内容缺失，请重新解析。');
      preview.replaceChildren(copy(article));
      subtitle.textContent = `${report.summary.farm_name} · ${detail === 'full' ? '复杂详细版' : '精简规划版'}`;
      chips.replaceChildren();
      const labels = [
        `第 ${report.summary.year} 年 ${report.summary.season} ${report.summary.day} 日`,
        `${report.summary.players} 位玩家`,
        `游戏 ${report.summary.game_version}`,
        report.summary.compression === 'none' ? '原始 XML' : report.summary.compression.toUpperCase()
      ];
      labels.forEach(label => {
        const chip = document.createElement('span'); chip.className = 'chip'; chip.textContent = label; chips.append(chip);
      });
      results.classList.add('show');
      setStatus('success', '解析完成。原始上传数据已经释放，服务器未写入存档文件。');
      results.scrollIntoView({behavior: 'smooth', block: 'start'});
      selectedFile = null;
      input.value = '';
    } catch (error) {
      setStatus('error', error.message || '解析失败，请确认选择的是完整存档。');
      parseButton.disabled = false;
    } finally {
      input.disabled = false;
    }
  });

  const cleanName = value => (value || 'stardew_save').replace(/[\\/:*?"<>|]+/g, '_').slice(0, 80);
  document.querySelectorAll('[data-format]').forEach(button => button.addEventListener('click', () => {
    if (!report) return;
    const format = button.dataset.format;
    const types = {html: 'text/html;charset=utf-8', md: 'text/markdown;charset=utf-8', json: 'application/json;charset=utf-8'};
    const content = report[format];
    const blob = new Blob([content], {type: types[format]});
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url; anchor.download = `${cleanName(report.summary.farm_name)}_${report.detail === 'full' ? '详细报告' : '报告'}.${format}`;
    document.body.append(anchor); anchor.click(); anchor.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }));

  document.querySelector('#new-file').addEventListener('click', () => {
    report = null; preview.replaceChildren(); results.classList.remove('show');
    fileName.hidden = true; fileName.textContent = ''; parseButton.disabled = true;
    status.className = 'status'; window.scrollTo({top: 0, behavior: 'smooth'}); input.click();
  });
})();
