// Small helpers shared by every section. Text is always set as text, never as HTML.

export async function api(path, body) {
  const opts = { credentials: 'same-origin', headers: {} };
  if (body !== undefined) {
    opts.method = 'POST';
    opts.headers['Content-Type'] = 'application/json';
    opts.body = JSON.stringify(body);
  }
  const r = await fetch(path, opts);
  let data = null;
  try { data = await r.json(); } catch (e) { data = null; }
  if (r.status === 401 && !path.startsWith('/api/auth/')) {
    window.dispatchEvent(new Event('mwd:signed-out'));
  }
  if (!r.ok) throw new Error((data && data.error) || ('Error ' + r.status));
  return data;
}

export function el(tag, attrs, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === 'class') n.className = v;
    else if (k.startsWith('on') && typeof v === 'function') n.addEventListener(k.slice(2), v);
    else n.setAttribute(k, v === true ? '' : v);
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined || kid === false) continue;
    n.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return n;
}

let toastTimer = null;
export function toast(text, bad) {
  document.querySelector('.toast')?.remove();
  const t = el('div', { class: 'toast' + (bad ? ' bad' : ''), role: 'status' }, text);
  document.body.append(t);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => t.remove(), 3200);
}

// Run an action from a button: disable it while busy, show what went wrong.
export async function act(button, fn) {
  if (button) button.disabled = true;
  try { return await fn(); } catch (e) { toast(e.message, true); return null; } finally { if (button && button.isConnected) button.disabled = false; }
}

export function fmtDate(iso, opts) {
  if (!iso) return '';
  const d = new Date(iso + 'T12:00:00');
  return d.toLocaleDateString(undefined, opts || { weekday: 'long', month: 'long', day: 'numeric' });
}

export const reducedMotion = () => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

export const AGENT_HUES = { demo: '#8d98ab', ollama: '#8fd6a8', claude: '#f3c77a', codex: '#b9a7f5', hermes: '#6ee7f0', you: '#f29bb8' };
