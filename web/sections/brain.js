// Second brain, full screen: every note and every approved memory as a point of light, grouped by tag.
// Click a point to read it. A memory can be kept out from right here, and it leaves the brain at once.
import { api, el, act, toast } from '../lib.js';
import { mountBrain, groupColor } from '../brain3d.js';
import { renderMarkdown } from './notes.js';

let brain = null;

export default {
  id: 'brain', title: 'Second brain',
  async mount(stage, ctx) {
    let data = await api('/api/brain');
    const box = el('div', { class: 'brain-full' });
    const legend = el('div', { class: 'brain-legend', 'aria-label': 'Groups' });
    const pick = el('aside', { class: 'brain-pick', hidden: true, 'aria-live': 'polite' });
    const hint = el('p', { class: 'brain-hint' });
    const full = el('button', { type: 'button', class: 'small' }, 'Full screen');
    full.addEventListener('click', () => (document.fullscreenElement ? document.exitFullscreen() : box.requestFullscreen()).catch(() => {}));

    function drawLegend() {
      const notes = data.nodes.filter((n) => n.kind === 'note').length, mems = data.nodes.length - notes;
      legend.replaceChildren(...data.groups.map((g) => el('span', { class: 'pill' }, el('span', { class: 'swatch', 'data-c': groupColor(data.groups, g) }), '#' + g)),
        el('span', { class: 'pill' }, el('span', { class: 'swatch', 'data-c': '#f3c77a' }), 'memory'),
        el('span', { class: 'pill' }, el('span', { class: 'swatch', 'data-c': '#b6d7cd' }), 'heard'));
      for (const s of legend.querySelectorAll('.swatch')) s.style.background = s.dataset.c;
      hint.textContent = notes + ' notes and ' + mems + ' memories. Drag to turn it; click a point to read it.';
    }

    async function onPick(n) {
      if (!n) { pick.hidden = true; return; }
      pick.hidden = false;
      const close = el('button', { type: 'button', class: 'small ghost', 'aria-label': 'Close' }, 'Close');
      close.addEventListener('click', () => { pick.hidden = true; });
      const head = el('div', { class: 'row' }, el('span', { class: 'pill' }, n.kind === 'memory' ? 'memory · #' + n.group : 'note · #' + n.group), close);
      if (n.kind === 'memory') {
        const out = el('button', { type: 'button', class: 'small warn' }, 'Keep out of memory');
        out.addEventListener('click', () => act(out, async () => {
          await api('/api/memory/keep_out', { id: n.id.slice(2) });
          data = await api('/api/brain');
          brain.update(data); drawLegend();
          pick.hidden = true;
          toast('Kept out. It has left the brain, and no agent can see it.');
          ctx.refreshBadges();
        }));
        pick.replaceChildren(head, el('p', {}, n.text), el('p', { class: 'faint' }, 'Remembered' + (n.by ? ', from ' + n.by : '') + '.'), el('div', { class: 'row-actions' }, out));
      } else {
        const r = await api('/api/notes/read?path=' + encodeURIComponent(n.path));
        const openBtn = el('button', { type: 'button', class: 'small' }, 'Open in Notes');
        openBtn.addEventListener('click', () => ctx.go('notes', { path: n.path }));
        pick.replaceChildren(head, renderMarkdown(r.text, () => {}), el('div', { class: 'row-actions' }, openBtn));
      }
    }

    box.append(legend, el('div', { class: 'brain-tools' }, full), pick, hint);
    stage.append(el('div', { class: 'section-head' }, el('h1', {}, 'Second brain'), el('p', { class: 'muted' }, 'Your notes and approved memories. Kept-out memories are never here.')), box);
    drawLegend();
    brain = mountBrain(box, data, { interactive: true, onPick, speed: 4 });
    box.prepend(box.lastChild); // the canvas sits under the overlays
  },
  unmount() { if (brain) brain.destroy(); brain = null; if (document.fullscreenElement) document.exitFullscreen().catch(() => {}); },
};
