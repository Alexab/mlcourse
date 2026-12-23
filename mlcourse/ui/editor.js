// Self-contained offline Python editor enhancement over <textarea id="source">.
// Preserves #source as the real editable input surface for accessibility and Playwright compatibility.

const KEYWORDS = new Set([
  'False', 'None', 'True', 'and', 'as', 'assert', 'async', 'await',
  'break', 'class', 'continue', 'def', 'del', 'elif', 'else', 'except',
  'finally', 'for', 'from', 'global', 'if', 'import', 'in', 'is',
  'lambda', 'nonlocal', 'not', 'or', 'pass', 'raise', 'return', 'try',
  'while', 'with', 'yield', 'match', 'case'
]);

const BUILTINS = new Set([
  'abs', 'all', 'any', 'bin', 'bool', 'bytes', 'callable', 'chr',
  'dict', 'dir', 'divmod', 'enumerate', 'filter', 'float', 'format',
  'frozenset', 'getattr', 'hasattr', 'hash', 'hex', 'id', 'input', 'int',
  'isinstance', 'issubclass', 'iter', 'len', 'list', 'map', 'max', 'min',
  'next', 'object', 'oct', 'open', 'ord', 'pow', 'print', 'range',
  'repr', 'reversed', 'round', 'set', 'setattr', 'slice', 'sorted',
  'str', 'sum', 'super', 'tuple', 'type', 'vars', 'zip',
  'Exception', 'ValueError', 'TypeError', 'KeyError', 'IndexError',
  'ZeroDivisionError', 'RuntimeError', 'NotImplementedError', 'Path'
]);

const OPEN_BRACKETS = new Set(['(', '[', '{']);
const CLOSE_BRACKETS = new Set([')', ']', '}']);
const BRACKET_PAIR = { '(': ')', '[': ']', '{': '}', ')': '(', ']': '[', '}': '{' };

function escHtml(s) {
  return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
}

export function tokenizePython(src) {
  const tokens = [];
  const n = src.length;
  let i = 0;
  let lineStart = true;
  let prevWord = '';

  while (i < n) {
    const ch = src[i];

    if (ch === '\n') {
      tokens.push({ type: 'nl', start: i, end: i + 1, text: '\n' });
      i += 1;
      lineStart = true;
      prevWord = '';
      continue;
    }

    if (ch === ' ' || ch === '\t' || ch === '\r') {
      let j = i + 1;
      while (j < n && (src[j] === ' ' || src[j] === '\t' || src[j] === '\r')) j++;
      tokens.push({ type: 'ws', start: i, end: j, text: src.slice(i, j) });
      i = j;
      continue;
    }

    if (ch === '#') {
      let j = i + 1;
      while (j < n && src[j] !== '\n') j++;
      tokens.push({ type: 'comment', start: i, end: j, text: src.slice(i, j) });
      i = j;
      lineStart = false;
      continue;
    }

    // String prefix + quote (e.g. f"...", r'...', br"""...""")
    let strStart = i;
    let prefixLen = 0;
    if ((ch === 'f' || ch === 'F' || ch === 'r' || ch === 'R' || ch === 'b' || ch === 'B' || ch === 'u' || ch === 'U')) {
      if (i + 1 < n && (src[i + 1] === '"' || src[i + 1] === "'")) {
        prefixLen = 1;
      } else if (i + 2 < n && (src[i + 2] === '"' || src[i + 2] === "'") &&
                 /[frbuFRBU]/.test(src[i + 1])) {
        prefixLen = 2;
      }
    }
    const qPos = i + prefixLen;
    if (qPos < n && (src[qPos] === '"' || src[qPos] === "'")) {
      const q = src[qPos];
      const triple = src[qPos + 1] === q && src[qPos + 2] === q;
      let j = qPos + (triple ? 3 : 1);
      while (j < n) {
        if (src[j] === '\\') {
          j += 2;
          continue;
        }
        if (triple) {
          if (src[j] === q && src[j + 1] === q && src[j + 2] === q) {
            j += 3;
            break;
          }
          j++;
        } else {
          if (src[j] === q) {
            j++;
            break;
          }
          if (src[j] === '\n') break;
          j++;
        }
      }
      tokens.push({ type: 'string', start: strStart, end: j, text: src.slice(strStart, j) });
      i = j;
      lineStart = false;
      prevWord = '';
      continue;
    }

    if (lineStart && ch === '@') {
      const m = src.slice(i).match(/^@[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*/);
      if (m) {
        tokens.push({ type: 'decorator', start: i, end: i + m[0].length, text: m[0] });
        i += m[0].length;
        lineStart = false;
        prevWord = '';
        continue;
      }
    }

    if ((ch >= '0' && ch <= '9') || (ch === '.' && i + 1 < n && src[i + 1] >= '0' && src[i + 1] <= '9')) {
      const m = src.slice(i).match(/^(?:0[xX][0-9a-fA-F_]+|0[bB][01_]+|0[oO][0-7_]+|\d[\d_]*(?:\.[\d_]*)?(?:[eE][+-]?\d[\d_]*)?[jJ]?|\.[\d_]+(?:[eE][+-]?\d[\d_]*)?[jJ]?)/);
      if (m) {
        tokens.push({ type: 'number', start: i, end: i + m[0].length, text: m[0] });
        i += m[0].length;
        lineStart = false;
        prevWord = '';
        continue;
      }
    }

    if ((ch >= 'A' && ch <= 'Z') || (ch >= 'a' && ch <= 'z') || ch === '_' || ch.charCodeAt(0) > 127) {
      let j = i + 1;
      while (j < n) {
        const c = src[j];
        if ((c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c === '_' || c.charCodeAt(0) > 127) j++;
        else break;
      }
      const word = src.slice(i, j);
      let type = 'ident';
      if (KEYWORDS.has(word)) type = 'keyword';
      else if (prevWord === 'def' || prevWord === 'class') type = 'defname';
      else if (BUILTINS.has(word)) type = 'builtin';
      tokens.push({ type, start: i, end: j, text: word });
      prevWord = (word === 'def' || word === 'class') ? word : '';
      i = j;
      lineStart = false;
      continue;
    }

    if (OPEN_BRACKETS.has(ch) || CLOSE_BRACKETS.has(ch)) {
      tokens.push({ type: 'bracket', start: i, end: i + 1, text: ch });
      i += 1;
      lineStart = false;
      prevWord = '';
      continue;
    }

    const opMatch = src.slice(i).match(/^(?:\*\*=|\/\/=|<<=|>>=|:=|->|\*\*|\/\/|<<|>>|<=|>=|==|!=|\+=|-=|\*=|\/=|%=|&=|\|=|\^=|[@+\-*/%&|^~<>!=:,.;])/);
    if (opMatch) {
      tokens.push({ type: 'op', start: i, end: i + opMatch[0].length, text: opMatch[0] });
      i += opMatch[0].length;
      lineStart = false;
      prevWord = '';
      continue;
    }

    tokens.push({ type: 'other', start: i, end: i + 1, text: ch });
    i += 1;
    lineStart = false;
    prevWord = '';
  }

  return tokens;
}

export function findMatchingBracket(tokens, pos) {
  let idx = tokens.findIndex(t => t.type === 'bracket' && t.start === pos);
  if (idx < 0 && pos > 0) idx = tokens.findIndex(t => t.type === 'bracket' && t.end === pos);
  if (idx < 0) return null;

  const tok = tokens[idx];
  const target = BRACKET_PAIR[tok.text];
  const forward = OPEN_BRACKETS.has(tok.text);
  const stack = [tok.text];

  if (forward) {
    for (let k = idx + 1; k < tokens.length; k++) {
      const t = tokens[k];
      if (t.type !== 'bracket') continue;
      if (OPEN_BRACKETS.has(t.text)) stack.push(t.text);
      else if (CLOSE_BRACKETS.has(t.text)) {
        const top = stack.pop();
        if (BRACKET_PAIR[top] !== t.text) return { a: tok, b: null, matched: false };
        if (stack.length === 0) return { a: tok, b: t, matched: true };
      }
    }
    return { a: tok, b: null, matched: false };
  } else {
    for (let k = idx - 1; k >= 0; k--) {
      const t = tokens[k];
      if (t.type !== 'bracket') continue;
      if (CLOSE_BRACKETS.has(t.text)) stack.push(t.text);
      else if (OPEN_BRACKETS.has(t.text)) {
        const top = stack.pop();
        if (BRACKET_PAIR[top] !== t.text) return { a: tok, b: null, matched: false };
        if (stack.length === 0) return { a: tok, b: t, matched: true };
      }
    }
    return { a: tok, b: null, matched: false };
  }
}

function isStudentFrame(file) {
  const norm = file.replace(/\\/g, '/').toLowerCase();
  if (norm.endsWith('/solution.py') || norm === 'solution.py' ||
      norm.endsWith('/main.py') || norm === 'main.py' ||
      norm === '<string>') return true;
  if (norm.endsWith('/check.py') || norm === 'check.py' || norm.includes('/mlcourse/')) return false;
  return false;
}

export function parseTraceback(output) {
  const frames = [];
  const re = /File "([^"]+)", line (\d+)/g;
  let m;
  while ((m = re.exec(output)) !== null) {
    const file = m[1], line = Number(m[2]);
    if (Number.isFinite(line) && line >= 1) {
      frames.push({ file, line, isSolution: isStudentFrame(file), index: m.index, length: m[0].length });
    }
  }
  const studentFrames = frames.filter(f => f.isSolution);
  const primaryLine = studentFrames.length ? studentFrames[studentFrames.length - 1].line : null;
  return { frames, primaryLine };
}

function renderHighlightedLines(src, tokens, match, activeLine, errorLine) {
  const lines = [[]];
  for (const tok of tokens) {
    if (tok.type === 'nl') {
      lines.push([]);
      continue;
    }
    const isMatched = match && (tok === match.a || tok === match.b);
    const cls = isMatched
      ? (match.matched ? 'py-tok-bracket py-bracket-match' : 'py-tok-bracket py-bracket-mismatch')
      : tok.type !== 'ws' && tok.type !== 'ident' && tok.type !== 'other'
        ? 'py-tok-' + tok.type
        : '';

    // Multi-line tokens (triple-quoted strings) must be split across lines so line wrappers align 1:1.
    const parts = tok.text.split('\n');
    for (let p = 0; p < parts.length; p++) {
      if (p > 0) lines.push([]);
      const piece = escHtml(parts[p]);
      if (piece) lines[lines.length - 1].push(cls ? `<span class="${cls}">${piece}</span>` : piece);
    }
  }

  return lines.map((parts, idx) => {
    const ln = idx + 1;
    const classes = ['py-line'];
    if (ln === activeLine) classes.push('is-active');
    if (ln === errorLine) classes.push('is-error');
    return `<span class="${classes.join(' ')}" data-line="${ln}">${parts.join('') || ' '}</span>`;
  }).join('');
}

export function mountEditor(area, options = {}) {
  const readOnly = Boolean(options.readOnly || area.readOnly);
  const wrap = document.createElement('div');
  wrap.className = 'py-editor' + (readOnly ? ' is-readonly' : '');
  const gutter = document.createElement('div');
  gutter.className = 'py-gutter';
  gutter.setAttribute('aria-hidden', 'true');
  const stage = document.createElement('div');
  stage.className = 'py-stage';
  const pre = document.createElement('pre');
  pre.className = 'py-highlight';
  pre.setAttribute('aria-hidden', 'true');
  const codeEl = document.createElement('code');
  pre.append(codeEl);

  area.parentNode.insertBefore(wrap, area);
  stage.append(pre, area);
  wrap.append(gutter, stage);
  area.classList.add('py-input');

  let errorLine = null;
  let lastLineCount = 0;

  const syncScroll = () => {
    pre.scrollTop = area.scrollTop;
    pre.scrollLeft = area.scrollLeft;
    gutter.scrollTop = area.scrollTop;
  };
  // Follow the native editing viewport, including non-overlay scrollbars.
  const viewport = new ResizeObserver(() => {
    if (!area.clientHeight) return;
    pre.style.width = area.clientWidth + 'px';
    pre.style.height = gutter.style.height = area.clientHeight + 'px';
    syncScroll();
  });
  viewport.observe(area);

  const currentLine = () => {
    if (document.activeElement !== area) return null;
    return area.value.slice(0, area.selectionStart).split('\n').length;
  };

  const refresh = () => {
    const src = area.value;
    const tokens = tokenizePython(src);
    const active = currentLine();
    const match = (document.activeElement === area && area.selectionStart === area.selectionEnd)
      ? findMatchingBracket(tokens, area.selectionStart)
      : null;

    codeEl.innerHTML = renderHighlightedLines(src, tokens, match, active, errorLine);

    const lineCount = src.split('\n').length;
    if (lineCount !== lastLineCount || gutter.childElementCount !== lineCount) {
      lastLineCount = lineCount;
      const frag = document.createDocumentFragment();
      for (let ln = 1; ln <= lineCount; ln++) {
        const div = document.createElement('div');
        div.className = 'py-ln';
        div.dataset.line = String(ln);
        div.textContent = String(ln);
        frag.append(div);
      }
      gutter.replaceChildren(frag);
    }
    for (const el of gutter.children) {
      const ln = Number(el.dataset.line);
      el.classList.toggle('is-active', ln === active);
      el.classList.toggle('is-error', ln === errorLine);
    }
    syncScroll();
  };

  const jumpToLine = (lineNum, { highlightError = false, focus = true } = {}) => {
    const lines = area.value.split('\n');
    const clamped = Math.max(1, Math.min(lines.length, Number(lineNum) || 1));
    let offset = 0;
    for (let i = 0; i < clamped - 1; i++) offset += lines[i].length + 1;
    const lineText = lines[clamped - 1] || '';
    const leading = (lineText.match(/^[ \t]*/) || [''])[0].length;
    const selStart = offset + leading;
    const selEnd = offset + lineText.length;

    if (highlightError) errorLine = clamped;
    if (focus) area.focus({ preventScroll: true });
    area.setSelectionRange(selStart, selEnd);

    const cs = getComputedStyle(area);
    const lh = parseFloat(cs.lineHeight) || 22.4;
    const targetTop = Math.max(0, (clamped - 1) * lh - area.clientHeight / 3);
    area.scrollTop = targetTop;
    refresh();
  };

  const setErrorLine = (lineNum) => {
    errorLine = lineNum ? Number(lineNum) : null;
    refresh();
  };

  let releaseTab = false;
  const handleKeydown = (e) => {
    if (readOnly) return;
    if (e.key === 'Escape') {
      releaseTab = true;
      return;
    }
    const leave = releaseTab;
    releaseTab = false;
    if (leave && e.key === 'Tab') return;
    const val = area.value;
    const start = area.selectionStart;
    const end = area.selectionEnd;

    if (e.key === 'Tab') {
      e.preventDefault();
      if (!e.shiftKey) {
        if (!val.slice(start, end).includes('\n')) {
          area.setRangeText('    ', start, end, 'end');
        } else {
          const lineStart = val.lastIndexOf('\n', start - 1) + 1;
          const blockEnd = (end > start && val[end - 1] === '\n') ? end - 1 : end;
          let lineEnd = val.indexOf('\n', blockEnd);
          if (lineEnd < 0) lineEnd = val.length;
          const chunk = val.slice(lineStart, lineEnd);
          const indented = chunk.split('\n').map(l => '    ' + l).join('\n');
          area.setRangeText(indented, lineStart, lineEnd, 'select');
          area.setSelectionRange(start + 4, end + (indented.length - chunk.length));
        }
      } else {
        const lineStart = val.lastIndexOf('\n', start - 1) + 1;
        const blockEnd = (end > start && val[end - 1] === '\n') ? end - 1 : end;
        let lineEnd = val.indexOf('\n', blockEnd);
        if (lineEnd < 0) lineEnd = val.length;
        const chunk = val.slice(lineStart, lineEnd);
        let firstRemoved = 0;
        let totalRemoved = 0;
        const dedented = chunk.split('\n').map((l, idx) => {
          let rem = 0;
          if (l.startsWith('    ')) rem = 4;
          else if (l.startsWith('\t')) rem = 1;
          else {
            const m = l.match(/^ {1,4}/);
            if (m) rem = m[0].length;
          }
          if (idx === 0) firstRemoved = rem;
          totalRemoved += rem;
          return l.slice(rem);
        }).join('\n');
        area.setRangeText(dedented, lineStart, lineEnd, 'select');
        const newStart = Math.max(lineStart, start - firstRemoved);
        const newEnd = Math.max(newStart, end - totalRemoved);
        area.setSelectionRange(newStart, newEnd);
      }
      area.dispatchEvent(new Event('input', { bubbles: true }));
      return;
    }

    if (e.key === 'Enter' && !e.ctrlKey && !e.metaKey && !e.altKey) {
      e.preventDefault();
      const lineStart = val.lastIndexOf('\n', start - 1) + 1;
      const before = val.slice(lineStart, start);
      let indent = (before.match(/^[ \t]*/) || [''])[0];
      const lineToks = tokenizePython(before).filter(t => t.type !== 'ws' && t.type !== 'comment');
      if (lineToks.length && lineToks[lineToks.length - 1].text === ':') {
        indent += '    ';
      }
      area.setRangeText('\n' + indent, start, end, 'end');
      area.dispatchEvent(new Event('input', { bubbles: true }));
    }
  };

  const onInput = () => {
    if (errorLine !== null) errorLine = null;
    refresh();
  };
  const onCaret = () => refresh();
  const onSelectionChange = () => {
    if (document.activeElement === area) refresh();
  };
  const onGutterClick = (e) => {
    const row = e.target.closest('.py-ln');
    if (row) jumpToLine(Number(row.dataset.line), { highlightError: false, focus: true });
  };

  area.addEventListener('input', onInput);
  area.addEventListener('scroll', syncScroll);
  area.addEventListener('keydown', handleKeydown);
  area.addEventListener('click', onCaret);
  area.addEventListener('keyup', onCaret);
  area.addEventListener('focus', onCaret);
  area.addEventListener('blur', onCaret);
  document.addEventListener('selectionchange', onSelectionChange);
  gutter.addEventListener('click', onGutterClick);

  refresh();

  return {
    refresh,
    setErrorLine,
    jumpToLine,
    destroy() {
      viewport.disconnect();
      area.removeEventListener('input', onInput);
      area.removeEventListener('scroll', syncScroll);
      area.removeEventListener('keydown', handleKeydown);
      area.removeEventListener('click', onCaret);
      area.removeEventListener('keyup', onCaret);
      area.removeEventListener('focus', onCaret);
      area.removeEventListener('blur', onCaret);
      document.removeEventListener('selectionchange', onSelectionChange);
      gutter.removeEventListener('click', onGutterClick);
    }
  };
}
