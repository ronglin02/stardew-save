(() => {
  'use strict';

  const MAX_BLOCK_DEPTH = 12;
  const MAX_INLINE_DEPTH = 16;

  const appendText = (parent, value, documentRef) => {
    if (value) parent.append(documentRef.createTextNode(value));
  };

  const isEscaped = (text, index) => {
    let slashes = 0;
    for (let cursor = index - 1; cursor >= 0 && text[cursor] === '\\'; cursor -= 1) slashes += 1;
    return slashes % 2 === 1;
  };

  const findMatching = (text, start, opening, closing) => {
    let depth = 0;
    for (let cursor = start; cursor < text.length; cursor += 1) {
      if (isEscaped(text, cursor)) continue;
      if (text[cursor] === opening) depth += 1;
      else if (text[cursor] === closing) {
        depth -= 1;
        if (depth === 0) return cursor;
      }
    }
    return -1;
  };

  const findDelimiter = (text, marker, start) => {
    let cursor = start;
    while (cursor < text.length) {
      const found = text.indexOf(marker, cursor);
      if (found < 0) return -1;
      if (!isEscaped(text, found) && found > start && !/^\s*$/.test(text.slice(start, found))) return found;
      cursor = found + marker.length;
    }
    return -1;
  };

  const safeHttpUrl = rawValue => {
    let value = rawValue.trim();
    if (value.startsWith('<') && value.endsWith('>')) value = value.slice(1, -1).trim();
    if (!/^https?:\/\//i.test(value) || /[\u0000-\u0020\u007f]/.test(value)) return null;
    try {
      const url = new URL(value);
      if (url.protocol !== 'http:' && url.protocol !== 'https:') return null;
      return url.href;
    } catch (_) {
      return null;
    }
  };

  const readLink = (text, start) => {
    const image = text[start] === '!' && text[start + 1] === '[';
    const labelStart = image ? start + 1 : start;
    if (text[labelStart] !== '[') return null;
    const labelEnd = findMatching(text, labelStart, '[', ']');
    if (labelEnd < 0 || text[labelEnd + 1] !== '(') return null;
    const destinationEnd = findMatching(text, labelEnd + 1, '(', ')');
    if (destinationEnd < 0) return null;
    return {
      end: destinationEnd + 1,
      image,
      label: text.slice(labelStart + 1, labelEnd),
      destination: text.slice(labelEnd + 2, destinationEnd),
      source: text.slice(start, destinationEnd + 1)
    };
  };

  const appendInline = (parent, source, documentRef, depth = 0) => {
    const text = String(source || '');
    if (!text || depth > MAX_INLINE_DEPTH) {
      appendText(parent, text, documentRef);
      return;
    }

    let cursor = 0;
    let plain = '';
    const flush = () => {
      appendText(parent, plain, documentRef);
      plain = '';
    };

    while (cursor < text.length) {
      const character = text[cursor];

      if (character === '\\' && cursor + 1 < text.length && /[\\`*_[\]{}()#+\-.!|>~]/.test(text[cursor + 1])) {
        plain += text[cursor + 1];
        cursor += 2;
        continue;
      }

      if (character === '\n') {
        flush();
        parent.append(documentRef.createElement('br'));
        cursor += 1;
        continue;
      }

      if (character === '!' && text[cursor + 1] === '[') {
        const image = readLink(text, cursor);
        if (image) {
          plain += image.source;
          cursor = image.end;
          continue;
        }
      }

      if (character === '[') {
        const link = readLink(text, cursor);
        if (link) {
          const href = safeHttpUrl(link.destination);
          if (href) {
            flush();
            const anchor = documentRef.createElement('a');
            anchor.setAttribute('href', href);
            anchor.setAttribute('target', '_blank');
            anchor.setAttribute('rel', 'noreferrer');
            appendInline(anchor, link.label, documentRef, depth + 1);
            parent.append(anchor);
          } else {
            plain += link.source;
          }
          cursor = link.end;
          continue;
        }
      }

      if (character === '`') {
        let runLength = 1;
        while (text[cursor + runLength] === '`') runLength += 1;
        const marker = '`'.repeat(runLength);
        const closing = text.indexOf(marker, cursor + runLength);
        if (closing >= 0) {
          flush();
          let codeText = text.slice(cursor + runLength, closing).replace(/\n/g, ' ');
          if (/^\s[\s\S]*\s$/.test(codeText) && /\S/.test(codeText)) codeText = codeText.slice(1, -1);
          const code = documentRef.createElement('code');
          code.textContent = codeText;
          parent.append(code);
          cursor = closing + runLength;
          continue;
        }
      }

      const strongMarker = text.startsWith('**', cursor) ? '**' : (text.startsWith('__', cursor) ? '__' : null);
      if (strongMarker && !/^\s/.test(text.slice(cursor + 2))) {
        const closing = findDelimiter(text, strongMarker, cursor + 2);
        if (closing >= 0) {
          flush();
          const strong = documentRef.createElement('strong');
          appendInline(strong, text.slice(cursor + 2, closing), documentRef, depth + 1);
          parent.append(strong);
          cursor = closing + 2;
          continue;
        }
      }

      if (text.startsWith('~~', cursor) && !/^\s/.test(text.slice(cursor + 2))) {
        const closing = findDelimiter(text, '~~', cursor + 2);
        if (closing >= 0) {
          flush();
          const deleted = documentRef.createElement('del');
          appendInline(deleted, text.slice(cursor + 2, closing), documentRef, depth + 1);
          parent.append(deleted);
          cursor = closing + 2;
          continue;
        }
      }

      if ((character === '*' || character === '_') && !/^\s/.test(text.slice(cursor + 1))) {
        const previous = cursor > 0 ? text[cursor - 1] : '';
        const next = text[cursor + 1] || '';
        const insideWord = character === '_' && /[\p{L}\p{N}]/u.test(previous) && /[\p{L}\p{N}]/u.test(next);
        const closing = insideWord ? -1 : findDelimiter(text, character, cursor + 1);
        if (closing >= 0 && !/\s$/.test(text.slice(cursor + 1, closing))) {
          flush();
          const emphasis = documentRef.createElement('em');
          appendInline(emphasis, text.slice(cursor + 1, closing), documentRef, depth + 1);
          parent.append(emphasis);
          cursor = closing + 1;
          continue;
        }
      }

      plain += character;
      cursor += 1;
    }
    flush();
  };

  const fenceAt = line => {
    const match = /^( {0,3})(`{3,}|~{3,})(.*)$/.exec(line);
    if (!match) return null;
    return {character: match[2][0], length: match[2].length, info: match[3].trim()};
  };

  const closesFence = (line, fence) => {
    const value = line.replace(/^ {0,3}/, '');
    let count = 0;
    while (value[count] === fence.character) count += 1;
    return count >= fence.length && /^\s*$/.test(value.slice(count));
  };

  const headingAt = line => {
    const match = /^ {0,3}(#{1,4})(?:[ \t]+|$)(.*)$/.exec(line);
    if (!match) return null;
    return {level: match[1].length, text: match[2].replace(/[ \t]+#+[ \t]*$/, '')};
  };

  const quoteAt = line => {
    const match = /^ {0,3}>[ \t]?(.*)$/.exec(line);
    return match ? match[1] : null;
  };

  const listAt = line => {
    const match = /^( *)([-+*]|\d{1,9}[.)])(?:[ \t]+(.*)|[ \t]*)$/.exec(line);
    if (!match) return null;
    const ordered = /^\d/.test(match[2]);
    return {
      indent: match[1].length,
      ordered,
      start: ordered ? Number.parseInt(match[2], 10) : 1,
      content: match[3] || ''
    };
  };

  const isHorizontalRule = line => {
    const compact = line.trim().replace(/[ \t]/g, '');
    return compact.length >= 3 && (/^\*+$/.test(compact) || /^-+$/.test(compact) || /^_+$/.test(compact));
  };

  const splitTableRow = line => {
    let value = line.trim();
    let outerPipe = false;
    if (value.startsWith('|')) {
      value = value.slice(1);
      outerPipe = true;
    }
    if (value.endsWith('|') && !isEscaped(value, value.length - 1)) {
      value = value.slice(0, -1);
      outerPipe = true;
    }

    const cells = [];
    let cell = '';
    let sawPipe = false;
    let codeRun = 0;
    for (let cursor = 0; cursor < value.length; cursor += 1) {
      const character = value[cursor];
      if (character === '\\' && cursor + 1 < value.length) {
        cell += character + value[cursor + 1];
        cursor += 1;
        continue;
      }
      if (character === '`') {
        let length = 1;
        while (value[cursor + length] === '`') length += 1;
        if (codeRun === 0) codeRun = length;
        else if (codeRun === length) codeRun = 0;
        cell += '`'.repeat(length);
        cursor += length - 1;
        continue;
      }
      if (character === '|' && codeRun === 0) {
        cells.push(cell.trim());
        cell = '';
        sawPipe = true;
      } else {
        cell += character;
      }
    }
    cells.push(cell.trim());
    return {cells, hasPipe: sawPipe || outerPipe};
  };

  const tableAt = (lines, index) => {
    if (index + 1 >= lines.length) return null;
    const header = splitTableRow(lines[index]);
    const divider = splitTableRow(lines[index + 1]);
    if (!header.hasPipe || header.cells.length !== divider.cells.length || !divider.cells.length) return null;
    if (!divider.cells.every(cell => /^:?-{3,}:?$/.test(cell.trim()))) return null;
    const alignments = divider.cells.map(cell => {
      const value = cell.trim();
      if (value.startsWith(':') && value.endsWith(':')) return 'center';
      if (value.endsWith(':')) return 'right';
      if (value.startsWith(':')) return 'left';
      return '';
    });
    return {header: header.cells, alignments};
  };

  const paragraphText = lines => lines.map((line, index) => {
    if (index === lines.length - 1) return line;
    if (/[ \t]{2,}$/.test(line)) return `${line.replace(/[ \t]{2,}$/, '')}\n`;
    if (/\\$/.test(line) && !/\\\\$/.test(line)) return `${line.slice(0, -1)}\n`;
    return `${line.trimEnd()} `;
  }).join('');

  const startsBlockAt = (lines, index) => {
    const line = lines[index] || '';
    const list = listAt(line);
    return !line.trim() || Boolean(
      fenceAt(line) || headingAt(line) || quoteAt(line) !== null ||
      isHorizontalRule(line) || (list && list.indent <= 3) || tableAt(lines, index)
    );
  };

  const renderBlocks = (parent, lines, documentRef, depth = 0) => {
    let index = 0;
    while (index < lines.length) {
      const line = lines[index];
      if (!line.trim()) {
        index += 1;
        continue;
      }

      const fence = fenceAt(line);
      if (fence) {
        const codeLines = [];
        index += 1;
        while (index < lines.length && !closesFence(lines[index], fence)) {
          codeLines.push(lines[index]);
          index += 1;
        }
        if (index < lines.length) index += 1;
        const pre = documentRef.createElement('pre');
        const code = documentRef.createElement('code');
        const language = (fence.info.split(/[ \t]/)[0] || '').slice(0, 40);
        if (/^[A-Za-z0-9_+-]+$/.test(language)) code.className = `language-${language}`;
        code.textContent = codeLines.join('\n');
        pre.append(code);
        parent.append(pre);
        continue;
      }

      const table = tableAt(lines, index);
      if (table) {
        const tableElement = documentRef.createElement('table');
        const head = documentRef.createElement('thead');
        const headRow = documentRef.createElement('tr');
        table.header.forEach((cell, column) => {
          const heading = documentRef.createElement('th');
          heading.setAttribute('scope', 'col');
          if (table.alignments[column]) heading.style.textAlign = table.alignments[column];
          appendInline(heading, cell, documentRef);
          headRow.append(heading);
        });
        head.append(headRow);
        tableElement.append(head);
        index += 2;

        const body = documentRef.createElement('tbody');
        while (index < lines.length && lines[index].trim()) {
          const row = splitTableRow(lines[index]);
          if (!row.hasPipe) break;
          const rowElement = documentRef.createElement('tr');
          row.cells.forEach((cell, column) => {
            const data = documentRef.createElement('td');
            if (table.alignments[column]) data.style.textAlign = table.alignments[column];
            appendInline(data, cell, documentRef);
            rowElement.append(data);
          });
          body.append(rowElement);
          index += 1;
        }
        tableElement.append(body);
        parent.append(tableElement);
        continue;
      }

      const heading = headingAt(line);
      if (heading) {
        const element = documentRef.createElement(`h${heading.level}`);
        appendInline(element, heading.text, documentRef);
        parent.append(element);
        index += 1;
        continue;
      }

      if (isHorizontalRule(line)) {
        parent.append(documentRef.createElement('hr'));
        index += 1;
        continue;
      }

      if (quoteAt(line) !== null) {
        const quoteLines = [];
        while (index < lines.length && quoteAt(lines[index]) !== null) {
          quoteLines.push(quoteAt(lines[index]));
          index += 1;
        }
        const quote = documentRef.createElement('blockquote');
        if (depth < MAX_BLOCK_DEPTH) renderBlocks(quote, quoteLines, documentRef, depth + 1);
        else appendInline(quote, quoteLines.join('\n'), documentRef);
        parent.append(quote);
        continue;
      }

      const firstItem = listAt(line);
      if (firstItem && firstItem.indent <= 3) {
        const list = documentRef.createElement(firstItem.ordered ? 'ol' : 'ul');
        if (firstItem.ordered && firstItem.start !== 1) list.setAttribute('start', String(firstItem.start));
        const baseIndent = firstItem.indent;

        while (index < lines.length) {
          const item = listAt(lines[index]);
          if (!item || item.indent !== baseIndent || item.ordered !== firstItem.ordered) break;
          const itemLines = [item.content];
          index += 1;
          while (index < lines.length && lines[index].trim()) {
            const nextItem = listAt(lines[index]);
            if (nextItem && nextItem.indent === baseIndent) break;
            const leading = /^( *)/.exec(lines[index])[1].length;
            if (leading <= baseIndent) break;
            const remove = Math.min(lines[index].length, baseIndent + 2);
            itemLines.push(lines[index].slice(remove));
            index += 1;
          }

          const listItem = documentRef.createElement('li');
          if (itemLines.length === 1) appendInline(listItem, itemLines[0], documentRef);
          else if (depth < MAX_BLOCK_DEPTH) renderBlocks(listItem, itemLines, documentRef, depth + 1);
          else appendInline(listItem, itemLines.join(' '), documentRef);
          list.append(listItem);
        }
        parent.append(list);
        continue;
      }

      const paragraphLines = [line];
      index += 1;
      while (index < lines.length && !startsBlockAt(lines, index)) {
        paragraphLines.push(lines[index]);
        index += 1;
      }
      const paragraph = documentRef.createElement('p');
      appendInline(paragraph, paragraphText(paragraphLines), documentRef);
      parent.append(paragraph);
    }
  };

  const render = (container, markdown) => {
    let source = '';
    try {
      source = markdown == null ? '' : String(markdown);
    } catch (_) {
      source = '';
    }
    source = source.replace(/\r\n?/g, '\n').replace(/\u0000/g, '\uFFFD');
    const documentRef = container.ownerDocument || window.document;
    try {
      const fragment = documentRef.createDocumentFragment();
      renderBlocks(fragment, source.split('\n'), documentRef);
      container.replaceChildren(fragment);
    } catch (_) {
      const fallback = documentRef.createElement('p');
      fallback.textContent = source;
      container.replaceChildren(fallback);
    }
    return container;
  };

  window.ValleyMarkdown = Object.freeze({render});
})();
