// Notes: the vault, read-only here. Edit in Obsidian or any text editor.
import { api, el, act } from '../lib.js';

// A small Markdown reader: headings, lists, paragraphs, **bold**, `code` and [[wiki links]]. Text only, never HTML.
function inline(text, open) {
  const out = [];
  const re = /(\*\*[^*]+\*\*|`[^`]+`|\[\[[^\]]+\]\])/g;
  let last = 0, m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(text.slice(last, m.index));
    const t = m[0];
    if (t.startsWith('**')) out.push(el('strong', {}, t.slice(2, -2)));
    else if (t.startsWith('`')) out.push(el('code', {}, t.slice(1, -1)));
    else {
      const name = t.slice(2, -2).split('|')[0];
      const b = el('button', { type: 'button', class: 'wiki' }, name);
      b.addEventListener('click', () => open(name));
      out.push(b);
    }
    last = m.index + t.length;
  }
  if (last < text.length) out.push(text.slice(last));
  return out;
}

export function renderMarkdown(src, open) {
  const box = el('div', { class: 'note-body' });
  let body = src;
  if (body.startsWith('---')) { const end = body.indexOf('\n---', 3); if (end !== -1) body = body.slice(end + 4); }
  let list = null;
  for (const raw of body.split('\n')) {
    const line = raw.trimEnd();
    const li = /^\s*(?:[-*]|\d+\.)\s+(.*)$/.exec(line);
    if (li) {
      const ordered = /^\s*\d+\./.test(line);
      if (!list || list.tagName !== (ordered ? 'OL' : 'UL')) { list = el(ordered ? 'ol' : 'ul'); box.append(list); }
      list.append(el('li', {}, inline(li[1], open)));
      continue;
    }
    list = null;
    if (!line.trim()) continue;
    const h = /^(#{1,3})\s+(.*)$/.exec(line);
    if (h) box.append(el('h' + h[1].length, {}, inline(h[2], open)));
    else box.append(el('p', {}, inline(line, open)));
  }
  return box;
}

export default {
  id: 'notes', title: 'Notes',
  async mount(stage, ctx) {
    const data = await api('/api/notes');
    const listBox = el('nav', { class: 'note-list', 'aria-label': 'Notes' });
    const view = el('section', { class: 'card', 'aria-live': 'polite' });
    const search = el('input', { type: 'search', class: 'search', placeholder: 'Search the notes…', 'aria-label': 'Search the notes' });
    let currentPath = ctx.opts.path || 'CURRENT.md';

    const byName = (name) => data.notes.find((n) => n.path === name + '.md' || n.path.endsWith('/' + name + '.md'));
    async function open(path) {
      currentPath = path;
      for (const a of listBox.querySelectorAll('.note-link')) a.setAttribute('aria-current', String(a.dataset.path === path));
      await act(null, async () => {
        const r = await api('/api/notes/read?path=' + encodeURIComponent(path));
        view.replaceChildren(el('p', { class: 'faint' }, r.path), renderMarkdown(r.text, (name) => { const n = byName(name); if (n) open(n.path); }));
      });
    }
    const link = (n, extra) => {
      const b = el('button', { type: 'button', class: 'note-link', 'data-path': n.path }, el('span', {}, n.kind === 'daily' ? n.heading : n.title), extra ? el('span', { class: 'faint' }, extra) : null);
      b.addEventListener('click', () => open(n.path));
      return b;
    };
    function drawList(notes) {
      const groups = [['special', 'Start here'], ['daily', 'Daily notes by agent'], ['note', 'Notes']];
      listBox.replaceChildren(...groups.flatMap(([kind, title]) => {
        const items = notes.filter((n) => n.kind === kind);
        return items.length ? [el('h3', {}, title), ...items.map((n) => link(n, (n.tags || [])[0] ? '#' + n.tags[0] : ''))] : [];
      }));
    }
    let timer = 0;
    search.addEventListener('input', () => {
      clearTimeout(timer);
      timer = setTimeout(async () => {
        const q = search.value.trim();
        if (!q) { drawList(data.notes); return; }
        const r = await api('/api/notes/search?q=' + encodeURIComponent(q));
        listBox.replaceChildren(el('h3', {}, r.results.length + ' found'), ...r.results.map((h) => {
          const b = link({ path: h.path, title: h.title, heading: h.title, kind: 'note' });
          b.append(el('span', { class: 'faint' }, h.snippet.slice(0, 70) + '…'));
          b.style.flexDirection = 'column';
          return b;
        }));
      }, 200);
    });
    const obsidian = el('a', { href: data.obsidian, class: 'pill' }, 'Open in Obsidian');

    drawList(data.notes);
    stage.append(el('div', { class: 'section-head' }, el('h1', {}, 'Notes'), el('div', { class: 'row-actions' }, el('span', { class: 'faint' }, 'Read-only here. Edit in Obsidian or any editor.'), obsidian)),
      el('div', { class: 'notes-wrap' }, el('div', {}, search, listBox), view));
    open(currentPath);
  },
};
