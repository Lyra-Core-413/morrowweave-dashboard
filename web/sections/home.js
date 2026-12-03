// Home: the clock, a greeting, the day's headline and the Ask box, with the second brain turning behind.
// Four counts open where they live. Below: what needs you, and what the agents did.
import { api, el, act, fmtDate } from '../lib.js';
import { mountBrain } from '../brain3d.js';
import { askAgent } from './agents.js';

let brain = null, tick = 0;

function greeting(name) {
  const h = new Date().getHours();
  return (h < 12 ? 'Good morning' : h < 18 ? 'Good afternoon' : 'Good evening') + (name ? ', ' + name : '');
}

export default {
  id: 'home', title: 'Home',
  async mount(stage, ctx) {
    const [home, brainData] = await Promise.all([api('/api/home'), api('/api/brain')]);
    const t = home.today, name = t.profile.name;
    const clock = el('div', { class: 'clock', 'aria-hidden': 'true' });
    const setClock = () => { clock.textContent = new Date().toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' }); };
    setClock();
    tick = setInterval(setClock, 15000);

    const ready = home.agents.filter((a) => a.ready);
    let chosen = ready[0] ? ready[0].id : 'demo';
    const chips = el('div', { class: 'chips', role: 'group', 'aria-label': 'Ask which agent' }, home.agents.map((a) => {
      const b = el('button', { type: 'button', class: 'chip' + (a.ready ? '' : ' off'), 'aria-pressed': String(a.id === chosen), title: a.ready ? 'Ask ' + a.name : a.name + ' is not set up yet: ' + a.how, disabled: !a.ready }, a.name);
      b.addEventListener('click', () => { chosen = a.id; for (const c of chips.children) c.setAttribute('aria-pressed', String(c === b)); });
      return b;
    }));
    const input = el('input', { type: 'text', placeholder: 'Ask your agents anything…', 'aria-label': 'Ask your agents' });
    const askBtn = el('button', { type: 'submit', class: 'primary' }, 'Ask');
    const answer = el('div', { class: 'answer', hidden: true, 'aria-live': 'polite' });
    const form = el('form', { class: 'ask' }, input, askBtn);
    form.addEventListener('submit', (e) => {
      e.preventDefault();
      const q = input.value.trim();
      if (!q) return;
      answer.hidden = false;
      answer.textContent = 'Thinking…';
      act(askBtn, async () => {
        const out = await askAgent(chosen, q, []);
        answer.replaceChildren(out.reply, el('span', { class: 'faint' }, '\n— ' + out.answered_by + (out.tools.length ? ' · tools run: ' + out.tools.map((x) => x.tool).join(', ') : '')));
        if (out.suggested.length) {
          answer.append(el('span', { class: 'faint' }, '\nA memory is waiting for your Approve in Memory.'));
          ctx.refreshBadges();
          const m = await api('/api/memory');
          memStat.querySelector('b').textContent = String(m.waiting.length);
          memStat.classList.toggle('warm', m.waiting.length > 0);
        }
        input.value = '';
      }).catch(() => {});
    });

    const stat = (n, label, go, warm) => {
      const b = el('button', { type: 'button', class: 'stat' + (warm && n ? ' warm' : '') }, el('b', {}, String(n)), el('span', {}, label));
      b.addEventListener('click', () => ctx.go(go));
      return b;
    };
    const c = t.counts;
    const memStat = stat(c.memories_waiting, 'Memories to review', 'memory', true);
    const heardLine = el('button', { type: 'button', class: 'heard-line' }, el('span', { class: 'live-dot', 'aria-hidden': 'true' }),
      c.heard + (c.heard === 1 ? ' conversation' : ' conversations') + ' heard today · ' + c.worth_keeping + ' worth keeping');
    heardLine.addEventListener('click', () => ctx.go('ambient'));
    const bg = el('div', { class: 'brain-bg', 'aria-hidden': 'true' });
    const scene = el('section', { class: 'home-scene', 'aria-label': 'Today at a glance' }, bg,
      el('div', { class: 'home-words' },
        clock,
        el('h1', { class: 'hello' }, greeting(name)),
        el('p', { class: 'headline' }, fmtDate(t.date) + '. ' + (t.profile.headline || '')),
        heardLine,
        form, chips, answer),
      el('div', { class: 'stats' },
        stat(c.heard, 'Heard today', 'ambient'),
        stat(c.mine, 'Yours today', 'board'),
        stat(c.wait, 'Waiting on others', 'board'),
        memStat,
        stat(c.done_today, 'Done today', 'board')));

    const needs = el('ul', { class: 'list' });
    for (const task of t.top) needs.append(el('li', { class: 'row' }, el('span', {}, task.title), el('span', { class: 'pill' }, task.where || 'task')));
    for (const m of home.waiting) {
      const b = el('button', { type: 'button', class: 'small' }, 'Review');
      b.addEventListener('click', () => ctx.go('memory'));
      needs.append(el('li', { class: 'row' }, el('span', {}, '“' + m.text + '”'), b));
    }
    if (!needs.children.length) needs.append(el('li', { class: 'empty' }, 'Nothing needs you right now.'));

    const did = el('ul', { class: 'list' });
    for (const [agent, n] of Object.entries(home.latest).sort((a, b) => b[1].date.localeCompare(a[1].date))) {
      did.append(el('li', { class: 'agent-note' }, el('b', {}, agent), el('span', { class: 'faint' }, ' · ' + fmtDate(n.date, { month: 'short', day: 'numeric' })),
        el('p', {}, 'Learned: ' + (n.learned[0] || 'nothing new'))));
    }
    if (!did.children.length) did.append(el('li', { class: 'empty' }, 'No agent has written a daily note yet.'));

    stage.append(scene, el('div', { class: 'grid-2 home-panels' },
      el('section', { class: 'card' }, el('h3', {}, 'What needs you'), needs),
      el('section', { class: 'card' }, el('h3', {}, 'What the agents did'), did)));
    brain = mountBrain(bg, brainData, { speed: 5 });
  },
  unmount() { clearInterval(tick); if (brain) brain.destroy(); brain = null; },
};
