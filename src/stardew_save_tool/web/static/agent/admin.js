(() => {
  'use strict';

  const content = document.querySelector('#admin-content');
  const authRequired = document.querySelector('#auth-required');
  const form = document.querySelector('#settings-form');
  const proxyMode = document.querySelector('#proxy-mode');
  const proxyField = document.querySelector('#proxy-url-field');
  const proxyInput = document.querySelector('#proxy-url');
  const modelInput = document.querySelector('#model');
  const availableModels = document.querySelector('#available-models');
  const fetchModels = document.querySelector('#fetch-models');
  const modelsStatus = document.querySelector('#models-status');
  const message = document.querySelector('#admin-message');
  const logs = document.querySelector('#test-logs');
  let csrf = '';

  const api = async (url, options = {}) => {
    options.credentials = 'same-origin';
    options.cache = 'no-store';
    options.headers = {...(options.headers || {})};
    if (csrf && !['GET', 'HEAD'].includes((options.method || 'GET').toUpperCase())) {
      options.headers['X-CSRF-Token'] = csrf;
    }
    const response = await fetch(url, options);
    let data = {};
    try { data = await response.json(); } catch (_) {}
    if (!response.ok) {
      if ([401, 403].includes(response.status)) {
        csrf = '';
        content.classList.add('hidden');
        authRequired.classList.remove('hidden');
      }
      const error = new Error(data.detail || data.message || `请求失败（HTTP ${response.status}）`);
      error.status = response.status;
      throw error;
    }
    return data;
  };

  const setMessage = (text, kind = '') => {
    message.textContent = text;
    message.className = `admin-message${kind ? ` ${kind}` : ''}`;
  };

  const renderLogs = rows => {
    logs.replaceChildren();
    if (!rows || !rows.length) {
      logs.textContent = '请求已完成，没有附加日志。';
      return;
    }
    rows.forEach(row => {
      const line = document.createElement('div');
      line.className = `log-${row.level || 'info'}`;
      line.textContent = `[${row.time || '--:--:--'}] ${row.message || ''}`;
      logs.append(line);
    });
  };

  const toggleProxy = () => {
    const enabled = proxyMode.value === 'custom';
    proxyInput.disabled = !enabled;
    proxyField.classList.toggle('is-disabled', !enabled);
  };
  proxyMode.addEventListener('change', toggleProxy);

  availableModels.addEventListener('change', () => {
    if (!availableModels.value) return;
    modelInput.value = availableModels.value;
    setMessage(`已选择模型：${availableModels.value}`, 'success');
  });

  const populate = config => {
    document.querySelector('#base-mask').textContent = config.base_url_masked || '未配置';
    document.querySelector('#key-state').textContent = config.api_key_configured ? '已配置（内容不显示）' : '未配置';
    modelInput.value = config.model || '';
    proxyMode.value = config.proxy?.mode || 'off';
    document.querySelector('#proxy-mask').textContent = config.proxy?.url_masked || '未配置';
    toggleProxy();
  };

  const draft = () => {
    const payload = {model: modelInput.value.trim(), proxy_mode: proxyMode.value};
    const base = document.querySelector('#base-url').value.trim();
    const key = document.querySelector('#api-key').value;
    const proxy = proxyInput.value.trim();
    if (base) payload.base_url = base;
    if (key) payload.api_key = key;
    if (proxyMode.value === 'custom' && proxy) payload.proxy_url = proxy;
    return payload;
  };

  const init = async () => {
    try {
      const session = await api('/api/_agent/session');
      csrf = session.csrf_token;
      populate(await api('/api/_agent/admin/config'));
      content.classList.remove('hidden');
    } catch (_) {
      authRequired.classList.remove('hidden');
    }
  };

  form.addEventListener('submit', async event => {
    event.preventDefault();
    setMessage('正在保存…');
    try {
      const config = await api('/api/_agent/admin/config', {
        method: 'PATCH',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(draft())
      });
      populate(config);
      document.querySelector('#base-url').value = '';
      document.querySelector('#api-key').value = '';
      proxyInput.value = '';
      setMessage('配置已安全保存。', 'success');
    } catch (error) {
      setMessage(error.message, 'error');
    }
  });

  fetchModels.addEventListener('click', async () => {
    fetchModels.disabled = true;
    fetchModels.textContent = '获取中…';
    availableModels.disabled = true;
    const loadingOption = document.createElement('option');
    loadingOption.value = '';
    loadingOption.textContent = '正在获取模型…';
    availableModels.replaceChildren(loadingOption);
    modelsStatus.textContent = '正在读取 /models…';
    setMessage('正在获取可用模型…');
    try {
      const result = await api('/api/_agent/admin/models', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(draft())
      });
      const models = (result.models || [])
        .map(item => typeof item === 'string' ? item : item?.id)
        .filter(Boolean);
      if (result.logs) renderLogs(result.logs);
      const placeholder = document.createElement('option');
      placeholder.value = '';
      placeholder.textContent = models.length ? '请选择一个模型' : '服务未返回可用模型';
      placeholder.selected = true;
      availableModels.replaceChildren(placeholder);
      models.forEach(name => {
        const option = document.createElement('option');
        option.value = name;
        option.textContent = name;
        availableModels.append(option);
      });
      availableModels.disabled = !models.length;
      if (!result.ok) {
        const failure = [...(result.logs || [])].reverse().find(row => row.level === 'error');
        modelsStatus.textContent = '获取失败，请检查 Base URL、Key 和代理';
        setMessage(failure?.message || '模型列表获取失败，请查看日志。', 'error');
        return;
      }
      modelsStatus.textContent = models.length ? `已获取 ${models.length} 个模型；请选择后再写入 Model` : '服务未返回可用模型';
      setMessage(models.length ? '模型列表已更新。' : '请求成功，但模型列表为空。', models.length ? 'success' : 'error');
    } catch (error) {
      modelsStatus.textContent = '获取失败，请检查 Base URL、Key 和代理';
      setMessage(error.message, 'error');
    } finally {
      fetchModels.disabled = false;
      fetchModels.textContent = '获取模型';
    }
  });

  document.querySelector('#test-button').addEventListener('click', async event => {
    const button = event.currentTarget;
    button.disabled = true;
    button.textContent = '测试中…';
    logs.textContent = '开始测试连接…\n';
    try {
      const result = await api('/api/_agent/admin/test', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify(draft())
      });
      renderLogs(result.logs || []);
      setMessage(result.ok ? '连接测试通过。' : '部分测试未通过，请查看日志。', result.ok ? 'success' : 'error');
    } catch (error) {
      logs.textContent += `测试失败：${error.message}`;
      setMessage('连接测试失败。', 'error');
    } finally {
      button.disabled = false;
      button.textContent = '测试连接';
    }
  });

  init();
})();
