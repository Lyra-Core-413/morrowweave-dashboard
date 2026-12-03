// Ambient: what your AI heard today. Hearing is not remembering.
// Conversations from a wearable (Bee, Omi, Plaud, any transcript file). Each one shows what is worth keeping:
// memories wait for your Approve in Memory, to-dos wait in Board > To sort. Keep out a conversation and
// everything that came from it goes with it.
import { api, el, act, toast, fmtDate, reducedMotion } from '../lib.js';

let wave = 0;

function waveform(canvas) {
  const g = canvas.getContext('2d');
  let t = 0, raf = 0, last = performance.now();
  function draw(now) {
    raf = 0;
    t += Math.min(0.05, (now - last) / 1000); last = now;
    const dpr = Math.min(window.devicePixelRatio || 1, 2), w = canvas.clientWidth, h = canvas.clientHeight;
    if (canvas.width !== w * dpr) { canvas.width = w * dpr; canvas.height = h * dpr; }
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.clearRect(0, 0, w, h);
    const bars = Math.floor(w / 6);
    for (let i = 0; i < bars; i++) {
      const x = i * 6 + 2, p = i / bars;
      const amp = (0.25 + 0.75 * Math.abs(Math.sin(p * 9 + t * 1.3) * Math.sin(p * 3.1 - t * 0.7))) * Math.sin(Math.PI * p);
      const bh = Math.max(2, amp * h * 0.9);
      g.fillStyle = `rgba(182, 215, 205, ${0.35 + amp * 0.6})`;
      g.fillRect(x, (h - bh) / 2, 3, bh);
    }
    if (!reducedMotion() && canvas.isConnected && !document.hidden) raf = requestAnimationFrame(draw);
    wave = raf;
  }
  draw(performance.now());
}

export default {
  id: 'ambient', title: 'Ambient',
  async mount(stage, ctx) {
    const date = ctx.opts.date || null;
    const [data, ag] = await Promise.all([api('/api/ambient' + (date ? '?date=' + date : '')), api('/api/agents')]);
    const ollama = ag.agents.find((a) => a.id === 'ollama' && a.ready);
    const reload = (d) => ctx.go('ambient', { date: d || data.date });

    const canvas = el('canvas', { class: 'amb-wave', 'aria-hidden': 'true' });
    const head = el('section', { class: 'amb-head' },
      el('div', {},
        el('h1', {}, 'What your AI heard'),
        el('p', { class: 'muted' }, fmtDate(data.date) + ' · ' + data.counts.heard + (data.counts.heard === 1 ? ' conversation' : ' conversations') + ' · ' + data.counts.worth_keeping + ' worth keeping'),
        el('p', { class: 'faint' }, 'Hearing is not remembering. Nothing here reaches an agent until you approve it.')),
      canvas);

    const refresh = el('button', { type: 'button', class: 'small' }, 'Check the inbox');
    refresh.addEventListener('click', () => act(refresh, async () => { const r = await api('/api/ambient/refresh', {}); toast(r.added ? r.added + ' new conversation(s).' : 'Nothing new in inbox/ambient.'); reload(); }));
    const days = el('div', { class: 'chips', role: 'group', 'aria-label': 'Day' }, data.dates.slice(0, 7).map((d) => {
      const b = el('button', { type: 'button', class: 'chip', 'aria-pressed': String(d === data.date) }, fmtDate(d, { weekday: 'short', month: 'short', day: 'numeric' }));
      b.addEventListener('click', () => reload(d));
      return b;
    }), refresh);

    const card = (c) => {
      const lines = el('ol', { class: 'amb-lines', hidden: true }, c.lines.map((l) => el('li', {}, l.speaker ? el('b', {}, l.speaker + ' ') : null, l.text)));
      const show = el('button', { type: 'button', class: 'small ghost' }, 'Transcript (' + c.lines.length + ' lines)');
      show.addEventListener('click', () => { lines.hidden = !lines.hidden; show.setAttribute('aria-expanded', String(!lines.hidden)); });
      const keep = el('div', { class: 'amb-keep' });
      for (const m of c.memories) {
        const go = el('button', { type: 'button', class: 'small' }, m.status === 'pending' ? 'Review' : 'Remembered');
        go.addEventListener('click', () => ctx.go('memory'));
        keep.append(el('div', { class: 'amb-chip mem ' + m.status }, el('span', { class: 'amb-kind' }, 'memory'), el('span', {}, m.text), go));
      }
      for (const t of c.tasks) {
        const go = el('button', { type: 'button', class: 'small' }, t.lane === 'sort' ? 'To sort' : 'On board');
        go.addEventListener('click', () => ctx.go('board'));
        keep.append(el('div', { class: 'amb-chip task' }, el('span', { class: 'amb-kind' }, 'to-do'), el('span', {}, t.title), go));
      }
      if (!keep.children.length) keep.append(el('p', { class: 'faint' }, 'Nothing worth keeping was heard.'));
      const out = el('button', { type: 'button', class: 'small warn' }, 'Keep out this conversation');
      out.addEventListener('click', () => act(out, async () => { await api('/api/ambient/keep_out', { id: c.id }); toast('Kept out, with everything that came from it.'); ctx.refreshBadges(); reload(); }));
      const actions = el('div', { class: 'row-actions' }, show, out);
      if (ollama) {
        const sum = el('button', { type: 'button', class: 'small' }, 'Summarise with Ollama');
        sum.addEventListener('click', async () => {
          sum.textContent = 'Summarising on this PC…';
          const ok = await act(sum, async () => { await api('/api/ambient/summarise', { id: c.id }); return true; });
          if (ok) { ctx.refreshBadges(); reload(); } else sum.textContent = 'Summarise with Ollama';
        });
        actions.prepend(sum);
      }
      return el('article', { class: 'amb-card' },
        el('div', { class: 'amb-time' }, el('time', {}, c.time || '—'), el('span', { class: 'amb-dot', 'aria-hidden': 'true' })),
        el('div', { class: 'amb-body' },
          el('div', { class: 'row' }, el('h2', {}, c.title), el('span', { class: 'pill' }, c.source || 'transcript')),
          c.summary ? el('p', {}, c.summary, c.summarised_by ? el('span', { class: 'faint' }, ' — ' + c.summarised_by) : null) : null,
          el('h3', {}, 'Worth keeping'), keep, actions, lines));
    };

    const list = el('div', { class: 'amb-list' }, data.conversations.length ? data.conversations.map(card)
      : el('p', { class: 'empty' }, 'Nothing heard on this day. Drop transcript files into inbox/ambient and press Check the inbox.'));

    const kept = el('section', { class: 'card amb-kept' }, el('h3', {}, 'Kept out (' + data.kept_out.length + ')'),
      data.kept_out.length ? el('ul', { class: 'list' }, data.kept_out.map((c) => {
        const b = el('button', { type: 'button', class: 'small ghost' }, 'Let back in');
        b.addEventListener('click', () => act(b, async () => { await api('/api/ambient/let_back_in', { id: c.id }); toast('Back in, with what came from it.'); ctx.refreshBadges(); reload(); }));
        return el('li', { class: 'row' }, el('span', {}, c.title + ' · ' + fmtDate(c.date, { month: 'short', day: 'numeric' })), b);
      })) : el('p', { class: 'empty' }, 'Nothing kept out.'));

    stage.append(head, days, list, kept);
    waveform(canvas);
  },
  unmount() { cancelAnimationFrame(wave); },
};
