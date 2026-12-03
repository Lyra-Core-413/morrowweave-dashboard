// The shell: sign-in, the list of sections, and moving between them.
// A section is a module in sections/ that exports { id, title, mount(stage, ctx), unmount?() }.
import { api, el, toast } from './lib.js';
import home from './sections/home.js';
import today from './sections/today.js';
import board from './sections/board.js';
import agents from './sections/agents.js';
import ambient from './sections/ambient.js';
import memory from './sections/memory.js';
import notes from './sections/notes.js';
import brain from './sections/brain.js';

const SECTIONS = [home, today, board, agents, ambient, memory, notes, brain];
const gate = document.getElementById('gate');
const shell = document.getElementById('shell');
const stage = document.getElementById('stage');
const nav = document.getElementById('nav');
let current = null;

function go(id, opts) {
  const s = SECTIONS.find((x) => x.id === id) || home;
  if (location.hash !== '#' + s.id) history.replaceState(null, '', '#' + s.id);
  if (current && current.unmount) current.unmount();
  current = s;
  stage.replaceChildren();
  for (const a of nav.querySelectorAll('a')) {
    if (a.dataset.id === s.id) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
  }
  document.title = s.title + ' · MorrowWeave';
  s.mount(stage, { go, opts: opts || {}, refreshBadges });
  refreshBadges();
  stage.focus({ preventScroll: true });
}

function buildNav() {
  nav.replaceChildren(...SECTIONS.map((s) => {
    const a = el('a', { href: '#' + s.id, 'data-id': s.id }, el('span', {}, s.title));
    a.addEventListener('click', (e) => { e.preventDefault(); go(s.id); });
    return el('li', {}, a);
  }));
}

async function refreshBadges() {
  try {
    const m = await api('/api/memory');
    const a = nav.querySelector('a[data-id="memory"]');
    a.querySelector('.badge')?.remove();
    if (m.waiting.length) a.append(el('span', { class: 'badge', title: 'Memories waiting for you' }, String(m.waiting.length)));
  } catch (e) { /* signed out: the gate shows */ }
}

function showGate(state) {
  shell.hidden = true;
  gate.hidden = false;
  const first = !state.has_password;
  const pw = el('input', { type: 'password', autocomplete: first ? 'new-password' : 'current-password', required: true, minlength: first ? 8 : null, 'aria-label': 'Password', placeholder: first ? 'Pick a password (8 or more characters)' : 'Password' });
  const pw2 = first ? el('input', { type: 'password', autocomplete: 'new-password', required: true, 'aria-label': 'Password again', placeholder: 'Same password again' }) : null;
  const err = el('p', { class: 'error', role: 'alert' });
  const btn = el('button', { class: 'primary', type: 'submit' }, first ? 'Set password and open' : 'Sign in');
  const form = el('form', {}, pw, pw2, btn);
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    err.textContent = '';
    if (first && pw.value !== pw2.value) { err.textContent = 'The two passwords are not the same.'; return; }
    btn.disabled = true;
    try {
      await api(first ? '/api/auth/setup' : '/api/auth/signin', { password: pw.value });
      start();
    } catch (x) { err.textContent = x.message; btn.disabled = false; pw.select(); }
  });
  gate.replaceChildren(el('div', { class: 'gate-card' },
    el('div', { class: 'brand' }, el('img', { class: 'brand-mark', src: '/web/icon.svg', alt: '' }), el('span', { class: 'wordmark' }, el('b', {}, 'Morrow'), 'Weave')),
    el('h1', {}, first ? 'Welcome' : 'Welcome back'),
    el('p', { class: 'muted' }, first
      ? 'This dashboard runs on your PC only. Pick a password so only you can open it. Only a scrambled copy of it is kept.'
      : 'Sign in to your dashboard.'),
    form, err));
  pw.focus();
}

async function start() {
  let state;
  try { state = await api('/api/auth/state'); } catch (e) { gate.hidden = false; gate.textContent = 'The dashboard is not answering. Is serve.py running?'; return; }
  if (!state.signed_in) return showGate(state);
  gate.hidden = true;
  shell.hidden = false;
  buildNav();
  refreshBadges();
  go((location.hash || '#home').slice(1));
}

document.getElementById('signout').addEventListener('click', async () => {
  try { await api('/api/auth/signout', {}); } catch (e) { /* already out */ }
  if (current && current.unmount) current.unmount();
  current = null;
  start();
});
window.addEventListener('mwd:signed-out', () => start());
window.addEventListener('hashchange', () => { if (!shell.hidden) go(location.hash.slice(1)); });
window.addEventListener('mwd:toast', (e) => toast(e.detail));
start();
