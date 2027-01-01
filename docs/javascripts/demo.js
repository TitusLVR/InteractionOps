/*
 * Operator demo videos with a list of steps.
 *
 *   <div class="iops-demo" data-demo="mesh_hinge"></div>
 *   <div class="iops-demo" data-demo="first:Tab title, second:Tab title"></div>
 *
 * Each name is a video, a poster and a list of steps in docs/video/ops
 * (tools/docs_video/to_site.py puts them there).
 *
 * Playing: a click on a step loops it. Paused by the viewer: a click only
 * shows the step, and Play then loops it. Left and Right go to the previous
 * and next step while a step loops. "Loop step" off plays on.
 */
(() => {
const BASE = new URL('../video/ops/', document.currentScript.src);
const STILL = matchMedia('(prefers-reduced-motion: reduce)').matches;
let videos = [];
let active = null;  // the player that the arrow keys drive

const el = (tag, attrs = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  e.append(...kids);
  return e;
};

async function player(name, title) {
  const load = async ext => {
    const r = await fetch(new URL(name + ext, BASE));
    if (!r.ok) throw new Error(`${name}${ext}: ${r.status}`);
    return r;
  };
  const {steps, duration} = await (await load('.json')).json();
  const end = i => i + 1 < steps.length ? steps[i + 1].t : duration;
  const button = (cls, text) => el('button', {type: 'button', class: cls}, text);
  const keys = s => s.keys.map(k => el('kbd', {}, k));

  const v = el('video', {playsinline: '', preload: 'auto', poster: new URL(name + '.jpg', BASE), 'aria-label': title + ' demo'});
  v.muted = true;
  const fills = steps.map(() => el('b'));
  const segs = steps.map((s, i) => el('button', {type: 'button', style: `flex:${end(i) - s.t}`, title: s.title, 'aria-label': s.title}, el('i', {}, fills[i])));
  const rows = steps.map(s => el('button', {type: 'button'}, el('span', {}, s.title), el('em', {}, ...keys(s))));
  const note = el('p', {class: 'iops-demo__note'});
  const play = button('iops-demo__play', 'Play'), rep = button('', 'Loop step'), slow = button('', 'Half speed');
  rep.title = 'Left / Right arrow: previous / next step';
  rep.ariaPressed = slow.ariaPressed = 'false';
  const box = el('div', {class: 'iops-demo__player'}, v,
    el('div', {class: 'iops-demo__bar'}, ...segs),
    el('div', {class: 'iops-demo__controls'}, play, rep, slow),
    note,
    el('ol', {}, ...rows.map(r => el('li', {}, r))));

  // pin: the step that loops, -1 for none. held: paused by the viewer.
  let cur = -1, pin = -1, held = STILL, visible = 1;
  const at = t => { let i = 0; while (i + 1 < steps.length && t >= steps[i + 1].t - 0.02) i++; return i; };
  const show = () => {
    const t = v.currentTime, i = pin < 0 ? at(t) : pin;
    if (i !== cur) {
      rows.forEach((r, k) => r.setAttribute('aria-current', k === i));
      note.textContent = steps[i].text;
    }
    cur = i;
    fills.forEach((f, k) => f.style.width = Math.max(0, Math.min(1, (t - steps[k].t) / (end(k) - steps[k].t))) * 100 + '%');
  };
  const start = () => { videos.forEach(d => d !== v && d.pause()); v.play().catch(() => {}); };
  const setPin = i => {
    pin = i;
    active = self;
    rep.ariaPressed = String(i >= 0);
    [rows, segs].forEach(list => list.forEach((b, k) => b.toggleAttribute('data-loop', k === i)));
  };
  const self = {
    box,
    open: () => { active = self; held = false; start(); },
    looping: () => pin >= 0 && box.isConnected && !box.hidden,
    step: d => {
      const i = pin + d, on = rows.indexOf(document.activeElement);
      if (pin < 0 || i < 0 || i >= steps.length) return;
      go(i, steps[i].t);
      if (on >= 0) rows[i].focus({preventScroll: true});
    },
  };
  const go = (i, t) => {
    setPin(i);
    v.currentTime = Math.min(t + 0.01, end(i) - 0.1);
    show();
    // On a small screen the list can be below the video.
    if (visible < 0.25) v.scrollIntoView({behavior: STILL ? 'auto' : 'smooth'});
    if (!held) start();
  };
  const tick = () => {
    if (pin >= 0 && !v.seeking && v.currentTime >= end(pin) - 0.05) v.currentTime = steps[pin].t + 0.01;
    show();
    if (!v.paused) requestAnimationFrame(tick);
  };
  rows.forEach((r, i) => r.onclick = () => go(i, steps[i].t));
  segs.forEach((s, i) => s.onclick = e => {
    const r = s.getBoundingClientRect(), k = e.detail ? (e.clientX - r.left) / r.width : 0;
    go(i, steps[i].t + k * (end(i) - steps[i].t));
  });
  v.onclick = play.onclick = () => { held = !v.paused; if (held) v.pause(); else start(); };
  rep.onclick = () => setPin(pin < 0 ? cur : -1);
  slow.onclick = () => {
    const on = slow.ariaPressed !== 'true';
    slow.ariaPressed = String(on);
    v.playbackRate = v.defaultPlaybackRate = on ? 0.5 : 1;
  };
  v.onplay = () => { play.textContent = 'Pause'; tick(); };
  v.onpause = () => play.textContent = 'Play';
  v.onended = () => { v.currentTime = pin < 0 ? 0 : steps[pin].t + 0.01; start(); };
  v.onseeked = show;
  show();

  // The whole file up front: seeking then works on any server.
  const url = URL.createObjectURL(await (await load('.mp4')).blob());
  v.src = url;
  videos.push(v);
  new IntersectionObserver((list, io) => {
    visible = list.at(-1).intersectionRatio;
    if (!v.isConnected) { io.disconnect(); URL.revokeObjectURL(url); }
    else if (visible < 0.25) v.pause();
    else if (visible >= 0.6 && !held && videos.every(d => d.paused)) start();
  }, {threshold: [0, 0.25, 0.6]}).observe(v);
  return self;
}

function mount(root) {
  const title = document.querySelector('.md-content h1')?.firstChild?.textContent ?? 'Operator';
  const list = root.dataset.demo.split(',').map(s => s.trim().split(':'));
  const loaded = {};
  let open = null;
  const show = async (name, byHand) => {
    open = name;
    try {
      const p = await (loaded[name] ??= player(name, title));
      if (open !== name) return;
      for (const other of root.querySelectorAll('.iops-demo__player')) {
        other.hidden = other !== p.box;
        if (other.hidden) other.querySelector('video').pause();
      }
      if (!p.box.isConnected) root.append(p.box);
      if (byHand) p.open();
    } catch (e) {
      console.error(e);
      delete loaded[name];
      if (!root.querySelector('.iops-demo__error')) root.append(el('p', {class: 'iops-demo__error'}, 'The demo could not be loaded.'));
    }
  };
  if (list.length > 1) {
    const tabs = list.map(([name, text]) => el('button', {type: 'button', 'aria-pressed': name === list[0][0]}, text));
    tabs.forEach((t, i) => t.onclick = () => { tabs.forEach(o => o.ariaPressed = String(o === t)); show(list[i][0], true); });
    root.append(el('div', {class: 'iops-demo__tabs'}, ...tabs));
  }
  show(list[0][0], false);
}

// Left / Right: the previous or next step, while a step loops.
document.addEventListener('keydown', e => {
  const d = {ArrowLeft: -1, ArrowRight: 1}[e.key];
  if (!d || e.ctrlKey || e.altKey || e.shiftKey || e.metaKey || e.target.closest?.('input, textarea, select, [contenteditable]')) return;
  if (!active?.looping()) return;
  e.preventDefault();
  active.step(d);
});

// Runs on every page, also when the theme swaps pages without a reload.
document$.subscribe(() => {
  videos = videos.filter(v => v.isConnected);
  document.querySelectorAll('.iops-demo:not([data-ready])').forEach(root => { root.dataset.ready = ''; mount(root); });
});
})();
