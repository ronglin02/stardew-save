(() => {
  'use strict';
  const loginView = document.querySelector('#login-view');
  const chatView = document.querySelector('#chat-view');
  const loginForm = document.querySelector('#login-form');
  const loginError = document.querySelector('#login-error');
  const messagesEl = document.querySelector('#messages');
  const welcome = document.querySelector('#welcome');
  const composer = document.querySelector('#composer');
  const input = document.querySelector('#message-input');
  const send = document.querySelector('#send');
  const includeContext = document.querySelector('#include-context');
  const contextFile = document.querySelector('#context-file');
  const contextStatus = document.querySelector('#context-status');
  const modelLabel = document.querySelector('#model-label');
  const sidebar = document.querySelector('#sidebar');
  const mobileContext = document.querySelector('#mobile-context');
  const sidebarBackdrop = document.querySelector('#sidebar-backdrop');
  let csrf = '';
  let contextId = null;
  let history = [];
  let busy = false;
  let followOutput = true;
  let scrollFrame = 0;
  let touchY = null;

  const isNearBottom = () => (
    messagesEl.scrollHeight - messagesEl.scrollTop - messagesEl.clientHeight <= 1
  );

  const pauseFollowing = () => {
    followOutput = false;
    if (scrollFrame) cancelAnimationFrame(scrollFrame);
    scrollFrame = 0;
  };

  const scrollToLatest = (force = false) => {
    if (force) followOutput = true;
    if (!followOutput || scrollFrame) return;
    scrollFrame = requestAnimationFrame(() => {
      scrollFrame = 0;
      if (followOutput) messagesEl.scrollTop = messagesEl.scrollHeight;
    });
  };

  messagesEl.addEventListener('scroll', () => {
    if (isNearBottom()) followOutput = true;
    else pauseFollowing();
  }, {passive: true});
  messagesEl.addEventListener('wheel', event => {
    if (event.deltaY < 0) pauseFollowing();
  }, {passive: true});
  messagesEl.addEventListener('touchstart', event => {
    touchY = event.touches[0]?.clientY ?? null;
  }, {passive: true});
  messagesEl.addEventListener('touchmove', event => {
    const current = event.touches[0]?.clientY;
    if (touchY !== null && current !== undefined && current > touchY + 4) pauseFollowing();
    if (current !== undefined) touchY = current;
  }, {passive: true});
  messagesEl.addEventListener('touchend', () => {
    touchY = null;
    if (isNearBottom()) followOutput = true;
  }, {passive: true});
  if ('ResizeObserver' in window) {
    new ResizeObserver(() => scrollToLatest()).observe(messagesEl);
  }
  window.visualViewport?.addEventListener('resize', () => scrollToLatest(), {passive: true});

  const compactHistory = () => history.slice(-6).map(row => ({
    role: row.role,
    content: String(row.content || '').slice(0, 4000)
  }));

  const resetSessionView = () => {
    csrf = ''; contextId = null; history = [];
    includeContext.checked = false; includeContext.disabled = true;
    contextStatus.textContent = '尚未载入';
    chatView.classList.add('hidden'); loginView.classList.remove('hidden');
  };

  const api = async (url, options = {}) => {
    options.credentials = 'same-origin';
    options.cache = 'no-store';
    options.headers = {...(options.headers || {})};
    if (csrf && !['GET', 'HEAD'].includes((options.method || 'GET').toUpperCase())) options.headers['X-CSRF-Token'] = csrf;
    const response = await fetch(url, options);
    let data = {};
    try { data = await response.json(); } catch (_) { data = {}; }
    if (!response.ok) {
      if ([401, 403].includes(response.status) && url !== '/api/_agent/auth') resetSessionView();
      const error = new Error(data.detail || data.message || `请求失败（HTTP ${response.status}）`);
      error.status = response.status;
      throw error;
    }
    return data;
  };

  const showChat = data => {
    csrf = data.csrf_token || csrf;
    loginView.classList.add('hidden'); chatView.classList.remove('hidden');
    modelLabel.textContent = data.model ? `模型 ${data.model}` : '请先在管理页配置模型';
    input.focus();
  };

  const checkSession = async () => {
    try { showChat(await api('/api/_agent/session')); } catch (_) { loginView.classList.remove('hidden'); }
  };

  loginForm.addEventListener('submit', async event => {
    event.preventDefault(); loginError.textContent = '';
    const button = loginForm.querySelector('button'); button.disabled = true; button.textContent = '正在验证…';
    try {
      const data = await api('/api/_agent/auth', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({secret: document.querySelector('#access-secret').value})});
      document.querySelector('#access-secret').value = ''; showChat(data);
    } catch (error) { loginError.textContent = error.message; }
    finally { button.disabled = false; button.textContent = '验证并进入'; }
  });

  const retentionLabel = seconds => {
    const duration = Number(seconds) || 86400;
    return duration >= 3600 ? `${Math.round(duration / 3600)} 小时` : `${Math.round(duration / 60)} 分钟`;
  };

  contextFile.addEventListener('change', async () => {
    const file = contextFile.files[0]; if (!file) return;
    const previousContextId = contextId;
    const previousChecked = includeContext.checked;
    const previousDisabled = includeContext.disabled;
    contextFile.disabled = true;
    contextStatus.textContent = '正在提取精简上下文…';
    try {
      const data = await api('/api/_agent/context', {method: 'POST', headers: {'Content-Type': 'application/octet-stream', 'X-Save-Filename': encodeURIComponent(file.name)}, body: file});
      contextId = data.context_id; includeContext.disabled = false;
      includeContext.checked = previousChecked;
      contextStatus.textContent = `${data.label} · ${(data.characters || 0).toLocaleString()} 字符 · 离开页面即删除（${retentionLabel(data.expires_in)}兜底）`;
    } catch (error) {
      contextId = previousContextId;
      includeContext.checked = previousChecked;
      includeContext.disabled = previousDisabled;
      contextStatus.textContent = previousContextId
        ? `新文件载入失败：${error.message}；原上下文仍可使用`
        : `载入失败：${error.message}`;
    } finally {
      contextFile.disabled = false;
      contextFile.value = '';
    }
  });

  const renderSources = (item, sources = []) => {
    item.querySelector('.source-row')?.remove();
    if (!sources.length) return;
    const body = item.querySelector('.message-body');
    const row = document.createElement('div'); row.className = 'source-row';
    sources.forEach((source, index) => {
      const link = document.createElement('a'); link.className = 'source-chip'; link.href = source.url; link.target = '_blank'; link.rel = 'noreferrer'; link.textContent = `[${index + 1}] ${source.title}`; row.append(link);
    });
    body.append(row);
    scrollToLatest();
  };

  const renderAssistant = (container, markdown) => {
    try {
      if (window.ValleyMarkdown?.render) {
        window.ValleyMarkdown.render(container, markdown);
        container.classList.add('markdown-rendered');
        return;
      }
    } catch (_) {
      // A malformed partial Markdown construct should never interrupt a chat.
    }
    container.classList.remove('markdown-rendered');
    container.textContent = markdown;
  };

  const addMessage = (role, text, sources = [], meta = '', forceScroll = false) => {
    welcome?.classList.add('hidden');
    const item = document.createElement('article'); item.className = `message ${role}`;
    const avatar = document.createElement('div'); avatar.className = 'message-avatar'; avatar.textContent = role === 'user' ? '🧑' : '🌿';
    const body = document.createElement('div'); body.className = 'message-body';
    const info = document.createElement('div'); info.className = 'message-meta'; info.textContent = role === 'user' ? '你' : (meta || '山谷助手');
    const content = document.createElement('div'); content.className = 'message-content';
    if (role === 'assistant') renderAssistant(content, text);
    else content.textContent = text;
    body.append(info, content);
    item.append(avatar, body); renderSources(item, sources); messagesEl.append(item); scrollToLatest(forceScroll);
    return item;
  };

  const addTyping = () => {
    const item = addMessage('assistant', '', [], '正在检索 Wiki 并思考');
    const content = item.querySelector('.message-content');
    content.classList.add('typing'); content.replaceChildren(...[1,2,3].map(() => document.createElement('i')));
    return item;
  };

  const responseError = async (response, url) => {
    let data = {};
    try { data = await response.json(); } catch (_) { data = {}; }
    if ([401, 403].includes(response.status) && url !== '/api/_agent/auth') resetSessionView();
    const error = new Error(data.detail || data.message || `请求失败（HTTP ${response.status}）`);
    error.status = response.status;
    return error;
  };

  const streamChat = async (payload, handlers) => {
    const url = '/api/_agent/chat';
    const response = await fetch(url, {
      method: 'POST',
      credentials: 'same-origin',
      cache: 'no-store',
      headers: {'Content-Type': 'application/json', 'Accept': 'text/event-stream', 'X-CSRF-Token': csrf},
      body: JSON.stringify(payload)
    });
    if (!response.ok) throw await responseError(response, url);

    // Keep a small compatibility path for an older server during a rolling
    // container restart; the current endpoint responds with SSE.
    if (!(response.headers.get('content-type') || '').includes('text/event-stream')) {
      const data = await response.json();
      handlers.meta(data);
      handlers.delta({text: data.answer || ''});
      handlers.done(data);
      return;
    }
    if (!response.body) throw new Error('浏览器未收到可读取的流式响应');

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    let finished = false;
    let streamError = null;

    const dispatch = block => {
      let eventName = 'message';
      const dataLines = [];
      block.split(/\r?\n/).forEach(line => {
        if (!line || line.startsWith(':')) return;
        const colon = line.indexOf(':');
        const field = colon < 0 ? line : line.slice(0, colon);
        let value = colon < 0 ? '' : line.slice(colon + 1);
        if (value.startsWith(' ')) value = value.slice(1);
        if (field === 'event') eventName = value;
        if (field === 'data') dataLines.push(value);
      });
      if (!dataLines.length) return;
      let data;
      try { data = JSON.parse(dataLines.join('\n')); }
      catch (_) { streamError = new Error('模型服务返回了无效的流式数据'); return; }
      if (eventName === 'meta') handlers.meta(data);
      else if (eventName === 'delta') handlers.delta(data);
      else if (eventName === 'done') { finished = true; handlers.done(data); }
      else if (eventName === 'error') {
        streamError = new Error(data.message || data.detail || '模型流式请求失败');
        streamError.status = Number(data.status) || 502;
      }
    };

    while (!finished) {
      const {value, done} = await reader.read();
      buffer += decoder.decode(value || new Uint8Array(), {stream: !done});
      let boundary = buffer.match(/\r?\n\r?\n/);
      while (boundary) {
        const index = boundary.index;
        dispatch(buffer.slice(0, index));
        buffer = buffer.slice(index + boundary[0].length);
        if (streamError || finished) break;
        boundary = buffer.match(/\r?\n\r?\n/);
      }
      if (streamError) throw streamError;
      if (done) break;
    }
    if (!finished && buffer.trim()) dispatch(buffer.trim());
    if (streamError) throw streamError;
    if (!finished) throw new Error('模型响应流意外中断，请重试');
  };

  const submitMessage = async text => {
    if (busy || !text.trim()) return;
    busy = true; send.disabled = true; input.disabled = true;
    const message = text.trim(); input.value = ''; input.style.height = 'auto'; addMessage('user', message, [], '', true);
    const typing = addTyping();
    const content = typing.querySelector('.message-content');
    const info = typing.querySelector('.message-meta');
    let answer = '';
    let sources = [];
    let returnedModel = '';
    let started = false;
    let renderFrame = 0;
    const paintAnswer = (immediate = false) => {
      const paint = () => {
        renderFrame = 0;
        renderAssistant(content, answer);
        scrollToLatest();
      };
      if (immediate) {
        if (renderFrame) cancelAnimationFrame(renderFrame);
        paint();
      } else if (!renderFrame) {
        renderFrame = requestAnimationFrame(paint);
      }
    };
    const beginText = () => {
      if (started) return;
      started = true;
      content.classList.remove('typing');
      content.classList.add('streaming');
      content.replaceChildren();
    };
    try {
      await streamChat(
        {message, history: compactHistory(), include_context: includeContext.checked, context_id: contextId},
        {
          meta: data => {
            returnedModel = data.model || returnedModel;
            sources = data.sources || sources;
            info.textContent = returnedModel ? `山谷助手 · ${returnedModel}` : '山谷助手';
            renderSources(typing, sources);
          },
          delta: data => {
            const piece = typeof data.text === 'string' ? data.text : '';
            if (!piece) return;
            beginText();
            answer += piece;
            paintAnswer();
          },
          done: data => {
            if (typeof data.answer === 'string' && data.answer) answer = data.answer;
            returnedModel = data.model || returnedModel;
            sources = data.sources || sources;
            beginText();
            paintAnswer(true);
            content.classList.remove('streaming');
            info.textContent = returnedModel ? `山谷助手 · ${returnedModel}` : '山谷助手';
            renderSources(typing, sources);
            scrollToLatest();
          }
        }
      );
      if (!answer.trim()) throw new Error('模型返回了空响应');
      history.push({role: 'user', content: message}, {role: 'assistant', content: answer.trim()});
      history = compactHistory();
    } catch (error) {
      content.classList.remove('streaming', 'typing');
      if (error.status === 410) {
        contextId = null; includeContext.checked = false; includeContext.disabled = true;
        contextStatus.textContent = '上下文已过期，请重新载入';
      }
      if (answer) {
        if (renderFrame) cancelAnimationFrame(renderFrame);
        renderFrame = 0;
        renderAssistant(content, answer);
        const notice = document.createElement('div');
        notice.className = 'stream-error-note';
        notice.textContent = `回答中断：${error.message}`;
        content.append(notice);
        scrollToLatest();
      } else {
        typing.remove();
        addMessage(
          'assistant',
          `请求出现问题：${error.message}`,
          sources,
          returnedModel ? `山谷助手 · ${returnedModel}` : '山谷助手'
        );
      }
    }
    finally { busy = false; send.disabled = false; input.disabled = false; input.focus(); }
  };

  composer.addEventListener('submit', event => { event.preventDefault(); submitMessage(input.value); });
  input.addEventListener('keydown', event => { if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) { event.preventDefault(); composer.requestSubmit(); } });
  input.addEventListener('input', () => { input.style.height = 'auto'; input.style.height = `${Math.min(input.scrollHeight, 150)}px`; });
  document.querySelectorAll('.suggestion').forEach(button => button.addEventListener('click', () => submitMessage(button.textContent)));
  const setSidebar = open => {
    sidebar.classList.toggle('open', open);
    sidebarBackdrop.hidden = !open;
    mobileContext.setAttribute('aria-expanded', String(open));
    if (!open) mobileContext.focus();
  };
  mobileContext.addEventListener('click', () => setSidebar(!sidebar.classList.contains('open')));
  document.querySelector('#close-sidebar').addEventListener('click', () => setSidebar(false));
  sidebarBackdrop.addEventListener('click', () => setSidebar(false));
  document.addEventListener('keydown', event => { if (event.key === 'Escape' && sidebar.classList.contains('open')) setSidebar(false); });
  document.querySelector('#logout').addEventListener('click', async () => { try { await api('/api/_agent/session', {method: 'DELETE'}); } finally { location.reload(); } });
  window.addEventListener('pagehide', () => {
    if (!contextId || !csrf) return;
    fetch('/api/_agent/context', {
      method: 'DELETE',
      credentials: 'same-origin',
      cache: 'no-store',
      keepalive: true,
      headers: {'X-CSRF-Token': csrf}
    }).catch(() => {});
    contextId = null;
    includeContext.checked = false;
    includeContext.disabled = true;
    contextStatus.textContent = '已在离开页面时删除';
  });
  checkSession();
})();
