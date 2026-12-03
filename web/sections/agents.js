// Agents: a card for each, and a chat. The conversation is kept in this browser until New chat.
// Each reply says who answered and which bridge tools really ran (from the bridge's own log).
import { api, el, act, toast } from '../lib.js';

const KEY = 'mwd.chat.v1';
let inflight = null;

function load() { try { return JSON.parse(localStorage.getItem(KEY)) || { agent: null, turns: [] }; } catch (e) { return { agent: null, turns: [] }; } }
function save(s) { try { localStorage.setItem(KEY, JSON.stringify({ agent: s.agent, turns: s.turns.slice(-60) })); } catch (e) { /* private window */ } }

export async function askAgent(agent, message, history, chatId) {
  return api('/api/agents/chat', { agent, message, history, chat_id: chatId || null });
}

export default {
  id: 'agents', title: 'Agents',
  async mount(stage, ctx) {
    const { agents } = await api('/api/agents');
    const state = load();
    if (!agents.some((a) => a.id === state.agent && a.ready)) state.agent = (agents.find((a) => a.ready) || agents[0]).id;
    const byId = Object.fromEntries(agents.map((a) => [a.id, a]));

    const roster = el('div', { class: 'roster', role: 'group', 'aria-label': 'Agents' });
    const chatHead = el('div', { class: 'chat-head' });
    const log = el('div', { class: 'log', 'aria-live': 'polite' });
    const input = el('input', { type: 'text', placeholder: 'Message…', 'aria-label': 'Message' });
    const send = el('button', { type: 'submit', class: 'primary' }, 'Send');
    const stop = el('button', { type: 'button', hidden: true }, 'Stop');
    const fresh = el('button', { type: 'button', class: 'ghost' }, 'New chat');
    const composer = el('form', { class: 'composer' }, input, send, stop);

    function drawRoster() {
      roster.replaceChildren(...agents.map((a) => {
        const b = el('button', { type: 'button', class: 'agent-card', 'aria-pressed': String(a.id === state.agent) },
          el('span', { class: 'name' }, el('span', { class: 'dot' + (a.ready ? ' on' : '') }), a.name),
          el('small', {}, a.ready ? 'Sends to: ' + a.sends_to : 'Not set up'),
          !a.ready ? el('small', { class: 'how' }, a.how) : null);
        b.addEventListener('click', () => { if (!a.ready) { toast(a.how); return; } state.agent = a.id; save(state); drawRoster(); drawHead(); });
        return b;
      }));
      const again = el('button', { type: 'button', class: 'small ghost' }, 'Look again for installed agents');
      again.addEventListener('click', () => act(again, async () => { await api('/api/agents?fresh=1'); ctx.go('agents'); }));
      roster.append(again);
    }
    function drawHead() {
      const a = byId[state.agent];
      chatHead.replaceChildren(el('div', { class: 'row' }, el('div', {}, el('h2', {}, 'Talking with ' + a.name), el('p', { class: 'faint' }, 'It is given: the Read first note, today, and the memories you approved. Sends to: ' + a.sends_to)), fresh));
    }
    function bubble(turn) {
      const m = el('div', { class: 'msg ' + (turn.role === 'you' ? 'you' : 'agent') + (turn.error ? ' err' : '') }, turn.text);
      if (turn.role === 'agent' && !turn.error) {
        m.append(el('span', { class: 'by' }, turn.by + ' · ' + (turn.tools && turn.tools.length ? 'tools run: ' + turn.tools.join(', ') : 'no tools run')));
        if (turn.suggested) m.append(el('span', { class: 'sugg' }, 'Suggested a memory. It waits in Memory for your Approve.'));
      }
      return m;
    }
    function drawLog() {
      log.replaceChildren(...state.turns.map(bubble));
      if (!state.turns.length) {
        const starters = ['What’s on today?', 'What do you know about me?', 'What did the agents learn?', 'Remember that I like tea'];
        log.append(el('p', { class: 'faint' }, 'Try one:'), el('div', { class: 'starters' }, starters.map((s) => {
          const b = el('button', { type: 'button', class: 'small' }, s);
          b.addEventListener('click', () => { input.value = s; composer.requestSubmit(); });
          return b;
        })));
      }
      log.scrollTop = log.scrollHeight;
    }

    fresh.addEventListener('click', () => { state.turns = []; save(state); drawLog(); input.focus(); });
    stop.addEventListener('click', async () => {
      if (!inflight) return;
      inflight.stopped = true;
      try { await api('/api/agents/stop', { chat_id: inflight.id }); } catch (e) { /* it may have finished */ }
    });
    composer.addEventListener('submit', async (e) => {
      e.preventDefault();
      const text = input.value.trim();
      if (!text || inflight) return;
      const history = state.turns.filter((t) => !t.error).map((t) => ({ role: t.role === 'you' ? 'you' : 'agent', text: t.text }));
      state.turns.push({ role: 'you', text });
      input.value = '';
      drawLog();
      const pending = el('div', { class: 'msg agent' }, byId[state.agent].name + ' is thinking…');
      log.append(pending);
      log.scrollTop = log.scrollHeight;
      inflight = { id: 'c' + Date.now(), stopped: false };
      send.disabled = true; stop.hidden = false;
      try {
        const out = await askAgent(state.agent, text, history, inflight.id);
        state.turns.push({ role: 'agent', text: out.reply || '(no words)', by: out.answered_by, tools: out.tools.map((t) => t.tool), suggested: out.suggested.length > 0 });
        if (out.suggested.length) ctx.refreshBadges();
      } catch (x) {
        state.turns.push({ role: 'agent', error: true, text: inflight.stopped ? 'Stopped.' : x.message });
      } finally {
        inflight = null; send.disabled = false; stop.hidden = true;
        save(state); drawLog();
        if (stage.isConnected) input.focus();
      }
    });

    drawRoster(); drawHead(); drawLog();
    stage.append(el('div', { class: 'section-head' }, el('h1', {}, 'Agents'), el('p', { class: 'muted' }, 'Agents can suggest a memory. Only you can approve one.')),
      el('div', { class: 'agents-wrap' }, roster, el('section', { class: 'card chat' }, chatHead, log, composer)));
    input.focus();
  },
};
