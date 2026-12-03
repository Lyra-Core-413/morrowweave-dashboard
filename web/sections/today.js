// Today: the date and the counts, next up, today's calendar with tick-off tasks, and the next three days.
import { api, el, act, fmtDate } from '../lib.js';

export default {
  id: 'today', title: 'Today',
  async mount(stage, ctx) {
    const t = await api('/api/today');
    const c = t.counts;
    const head = el('div', { class: 'section-head' }, el('h1', {}, fmtDate(t.date)),
      el('p', { class: 'muted' }, c.mine + ' yours today · ' + c.wait + ' waiting · ' + c.done_today + ' done'));

    const next = el('section', { class: 'card next-up' }, el('h3', {}, 'Next up'),
      t.next_up ? el('h2', {}, t.next_up.title) : el('p', { class: 'empty' }, 'Nothing left for today. Nice.'));

    const tasks = el('ul', { class: 'list' });
    const taskRow = (task, done) => {
      const box = el('input', { type: 'checkbox', checked: done, 'aria-label': (done ? 'Reopen ' : 'Done: ') + task.title });
      box.addEventListener('change', () => act(box, async () => {
        await api('/api/board/' + (box.checked ? 'done' : 'reopen'), { id: task.id });
        ctx.go('today');
      }));
      return el('li', { class: 'task' + (done ? ' done' : '') }, box, el('span', {}, task.title), task.where ? el('span', { class: 'pill' }, task.where) : null);
    };
    t.mine.forEach((x) => tasks.append(taskRow(x, false)));
    t.done.forEach((x) => tasks.append(taskRow(x, true)));
    if (!tasks.children.length) tasks.append(el('li', { class: 'empty' }, 'No tasks today.'));

    const cal = el('ul', { class: 'list' }, t.calendar.map((e) => el('li', { class: 'event' }, el('time', {}, e.time), el('span', {}, e.title, el('span', { class: 'faint' }, ' · ' + (e.where || ''))))));
    if (!t.calendar.length) cal.append(el('li', { class: 'empty' }, 'Nothing on the calendar.'));

    const ahead = el('div', { class: 'ahead' }, t.ahead.map((d) => el('section', { class: 'card' },
      el('h3', {}, fmtDate(d.date, { weekday: 'short', month: 'short', day: 'numeric' })),
      el('ul', { class: 'list' },
        d.events.map((e) => el('li', { class: 'event' }, el('time', {}, e.time), el('span', {}, e.title))),
        d.due.map((x) => el('li', {}, 'Due: ' + x.title)),
        !d.events.length && !d.due.length ? el('li', { class: 'empty' }, 'Free') : null))));

    stage.append(head,
      el('div', { class: 'today-grid' },
        el('div', { class: 'grid-2' }, next, el('section', { class: 'card' }, el('h3', {}, 'Tasks'), tasks)),
        el('section', { class: 'card' }, el('h3', {}, 'Calendar'), cal)),
      el('h3', { class: 'section-gap' }, 'The days ahead'), ahead);
    stage.querySelector('.section-gap').style.margin = '24px 0 10px';
  },
};
