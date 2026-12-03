// Memory: what the agents may remember, and only what you allow.
// Waiting for you (Approve / Decline), Remembered (Keep out of memory), Kept out (Let back in).
import { api, el, act, toast, fmtDate } from '../lib.js';

export default {
  id: 'memory', title: 'Memory',
  async mount(stage, ctx) {
    const lists = await api('/api/memory');
    const move = (btn, card, verb, id, said) => act(btn, async () => {
      await api('/api/memory/' + verb, { id });
      card.classList.add('leaving');
      toast(said);
      ctx.refreshBadges();
      setTimeout(() => ctx.go('memory'), 260);
    });
    const card = (m, buttons) => {
      const c = el('article', { class: 'mem' });
      c.append(el('p', {}, m.text), el('div', { class: 'row' },
        el('span', { class: 'faint' }, (m.by === 'you' ? 'From you' : 'Suggested by ' + m.by) + ' · ' + fmtDate(m.created, { month: 'short', day: 'numeric' }) + ' · #' + (m.tags || []).join(' #')),
        el('div', { class: 'row-actions' }, buttons(c))));
      return c;
    };
    const b = (label, cls, verb, m, said) => (c) => { const x = el('button', { type: 'button', class: 'small ' + (cls || '') }, label); x.addEventListener('click', () => move(x, c, verb, m.id, said)); return x; };
    const col = (cls, title, note, items, buttons, empty) => el('section', { class: 'card mem-col ' + cls },
      el('h2', {}, title + ' (' + items.length + ')'), el('p', { class: 'faint' }, note),
      el('div', { class: 'list' }, items.length ? items.map((m) => card(m, (c) => buttons(m).map((f) => f(c)))) : el('p', { class: 'empty' }, empty)));

    const text = el('input', { type: 'text', placeholder: 'Tell your agents something to remember…', 'aria-label': 'A new memory', maxlength: 500 });
    const addBtn = el('button', { type: 'submit' }, 'Suggest');
    const form = el('form', { class: 'suggest-row' }, text, addBtn);
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      act(addBtn, async () => { await api('/api/memory/suggest', { text: text.value }); toast('Added to Waiting for you.'); ctx.refreshBadges(); ctx.go('memory'); });
    });

    stage.append(
      el('div', { class: 'section-head' }, el('h1', {}, 'Memory'), el('p', { class: 'muted' }, 'Nothing is remembered without your Approve. Kept out means no agent, no bridge and no brain can see it.')),
      form,
      el('div', { class: 'mem-cols' },
        col('waiting', 'Waiting for you', 'Suggested by you or an agent. Not remembered yet.', lists.waiting,
          (m) => [b('Approve', 'primary', 'approve', m, 'Remembered.'), b('Decline', 'ghost', 'decline', m, 'Declined. It will not be remembered.')], 'Nothing waiting.'),
        col('remembered', 'Remembered', 'Agents can see these.', lists.remembered,
          (m) => [b('Keep out of memory', 'warn', 'keep_out', m, 'Kept out. No agent can see it now.')], 'Nothing remembered yet.'),
        col('kept', 'Kept out', 'Hidden from every agent, the bridge and the second brain.', lists.kept_out,
          (m) => [b('Let back in', 'ghost', 'let_back_in', m, 'Back in memory.')], 'Nothing kept out.')));
  },
};
