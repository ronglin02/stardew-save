/* Shared file selection and bounded, browser-only save decoding. */
(() => {
  'use strict';
  const MAX_BYTES = 64 * 1024 * 1024;

  function validate(file) {
    if (!file || file.size === 0) throw new Error('请选择非空的完整存档文件。');
    if (file.size > MAX_BYTES) throw new Error('存档超过 64 MiB 上限。');
    if (/^SaveGameInfo(?:_old)?$/i.test(file.name)) throw new Error('SaveGameInfo 只是摘要，请选择与存档目录同名的完整存档。');
  }

  function bind({input, zone, onFile, onError}) {
    let busy = false;
    let depth = 0;
    const choose = async files => {
      if (busy || input.disabled || !files?.length) return;
      try {
        if (files.length !== 1) throw new Error('请一次选择一份存档。');
        validate(files[0]);
        busy = true;
        input.disabled = true;
        zone.setAttribute('aria-busy', 'true');
        await onFile(files[0]);
      } catch (error) {
        onError(error);
      } finally {
        input.value = '';
        input.disabled = false;
        zone.removeAttribute('aria-busy');
        busy = false;
      }
    };
    input.addEventListener('change', () => choose(input.files));
    zone.addEventListener('dragenter', event => {
      event.preventDefault();
      depth++;
      zone.classList.add('dragging');
    });
    zone.addEventListener('dragover', event => {
      event.preventDefault();
      event.dataTransfer.dropEffect = busy ? 'none' : 'copy';
    });
    zone.addEventListener('dragleave', () => {
      if (--depth <= 0) { depth = 0; zone.classList.remove('dragging'); }
    });
    zone.addEventListener('drop', event => {
      event.preventDefault();
      depth = 0;
      zone.classList.remove('dragging');
      choose(event.dataTransfer.files);
    });
    // A missed drop must not navigate away from the current report.
    for (const name of ['dragover', 'drop']) document.addEventListener(name, event => {
      if (Array.from(event.dataTransfer?.types || []).includes('Files')) event.preventDefault();
    });
  }

  function inflateLimited(bytes, raw, maxBytes) {
    const chunks = [];
    let total = 0;
    const inflator = new pako.Inflate({raw, chunkSize: 64 * 1024});
    inflator.onData = chunk => {
      total += chunk.byteLength;
      if (total > maxBytes) {
        const error = new Error('解压后的存档超过 64 MiB 上限。');
        error.tooLarge = true;
        throw error;
      }
      chunks.push(chunk);
    };
    inflator.push(bytes, true);
    if (inflator.err || !inflator.ended) throw new Error('无法解压存档，文件可能不完整。');
    const output = new Uint8Array(total);
    let offset = 0;
    for (const chunk of chunks) { output.set(chunk, offset); offset += chunk.length; }
    return output;
  }

  function decode(bytes) {
    const encoding = bytes[0] === 0xff && bytes[1] === 0xfe ? 'utf-16le'
      : bytes[0] === 0xfe && bytes[1] === 0xff ? 'utf-16be' : 'utf-8';
    return new TextDecoder(encoding, {fatal: true}).decode(bytes);
  }

  async function readXML(file) {
    validate(file);
    const bytes = new Uint8Array(await file.arrayBuffer());
    let expanded = bytes;
    
    const header = bytes.subarray(0, Math.min(bytes.length, 256));
    const encoding = bytes[0] === 0xff && bytes[1] === 0xfe ? 'utf-16le' : bytes[0] === 0xfe && bytes[1] === 0xff ? 'utf-16be' : 'utf-8';
    const isXML = /^\s*(?:<|$)/.test(new TextDecoder(encoding).decode(header));
    if (!isXML) {
      try { expanded = inflateLimited(bytes, false, MAX_BYTES); }
      catch (error) {
        if (error.tooLarge) throw error;
        expanded = inflateLimited(bytes, true, MAX_BYTES);
      }
    }
    const text = decode(expanded);
    if (/<!\s*(DOCTYPE|ENTITY)\b/i.test(text)) throw new Error('存档包含不支持的 XML 声明。');
    const xml = new DOMParser().parseFromString(text, 'application/xml');
    if (xml.getElementsByTagName('parsererror').length) throw new Error('存档 XML 无效或不完整。');
    if (xml.documentElement.localName !== 'SaveGame') throw new Error('请选择完整 SaveGame 存档，不要选择 SaveGameInfo。');
    return xml;
  }

  window.SaveFile = {bind, readXML};
})();
