// Board: four lanes. Mine and Not mine say whose a card is; Done keeps it in view, grey, with Reopen.
import { api, el, act, toast } from '../lib.js';

const LANES = [['sort', 'To sort'], ['mine', 'Yours today'], ['wait', 'Waiting on others'], ['done', 'Done today']];

export default {
  id: 'board', title: 'Board',
  async mount(stage, ctx) {
    const data = await api('/api/board');
    const reload = () => ctx.go('board');
    const doIt = (btn, action, id, extra) => act(btn, async () => { await api('/api/board/' + action, Object.assign({ id }, extra)); reload(); });

    const title = el('input', { type: 'text', placeholder: 'Add a task…', 'aria-label': 'New task', required: true, maxlength: 200 });
    const lane = el('select', { 'aria-label': 'Lane' }, el('option', { value: 'sort' }, 'To sort'), el('option', { value: 'mine' }, 'Yours today'), el('option', { value: 'wait' }, 'Waiting on…'));
    const owner = el('input', { type: 'text', placeholder: 'For or from whom', 'aria-label': 'Who it is for', maxlength: 60 });
    const add = el('button', { type: 'submit', class: 'primary' }, 'Add');
    const form = el('form', { class: 'add-row' }, title, owner, lane, add);
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      act(add, async () => { await api('/api/board/add', { title: title.value, lane: lane.value, owner: owner.value }); toast('Added.'); reload(); });
    });

    const strip = (t, laneId) => {
      const s = el('article', { class: 'strip' + (laneId === 'done' ? ' is-done' : '') });
      const meta = el('div', { class: 'meta' });
      if (t.where) meta.append(el('span', { class: 'pill' }, t.where));
      if (t.due) meta.append(el('span', { class: 'pill' }, 'due ' + t.due.slice(5)));
      if (laneId === 'wait') meta.append(el('span', { class: 'pill' }, 'on ' + (t.waiting_on || '?') + (t.chase ? ' · chase ' + t.chase.slice(5) : '')));
      const actions = el('div', { class: 'row-actions' });
      const btn = (label, action, cls) => { const b = el('button', { type: 'button', class: 'small ' + (cls || '') }, label); b.addEventListener('click', () => doIt(b, action, t.id)); return b; };
      if (laneId === 'sort') actions.append(btn('Mine', 'mine'), btn('Not mine', 'not_mine', 'ghost'));
      if (laneId === 'mine') actions.append(btn('Done', 'done'), waitBtn(t, s), btn('Not mine', 'not_mine', 'ghost'));
      if (laneId === 'wait') actions.append(btn('Done', 'done'), btn('Take back', 'mine', 'ghost'), waitBtn(t, s, 'Update'));
      if (laneId === 'done') actions.append(btn('Reopen', 'reopen', 'ghost'));
      s.append(el('span', { class: 't' }, t.title), meta, actions);
      return s;
    };
    const waitBtn = (t, s, label) => {
      const b = el('button', { type: 'button', class: 'small ghost' }, label || 'Waiting…');
      b.addEventListener('click', () => {
        if (s.querySelector('.wait-form')) return;
        const who = el('input', { type: 'text', placeholder: 'Waiting on whom?', 'aria-label': 'Waiting on whom', value: t.waiting_on || '', required: true });
        const chase = el('input', { type: 'date', 'aria-label': 'Chase date', value: t.chase || '' });
        const save = el('button', { type: 'submit', class: 'small primary' }, 'Save');
        const f = el('form', { class: 'wait-form' }, who, chase, save);
        f.addEventListener('submit', (e) => { e.preventDefault(); doIt(save, 'wait', t.id, { who: who.value, chase: chase.value }); });
        s.append(f);
        who.focus();
      });
      return b;
    };

    const lanes = el('div', { class: 'lanes' }, LANES.map(([id, name]) => {
      const cards = data.lanes[id];
      return el('section', { class: 'lane', 'aria-label': name }, el('h2', {}, el('span', {}, name), el('span', { class: 'faint' }, String(cards.length))),
        cards.length ? cards.map((t) => strip(t, id)) : el('p', { class: 'empty' }, id === 'done' ? 'Nothing done yet today.' : 'Empty'));
    }));
    stage.append(el('div', { class: 'section-head' }, el('h1', {}, 'Board'), el('p', { class: 'muted' }, 'Nothing here is sent to anyone.')), form, lanes);
  },
};
