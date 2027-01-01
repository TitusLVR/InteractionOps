/* Home page (docs/index.md): the reel, the keycaps and the previews of the tools. */
(() => {
const STILL = matchMedia('(prefers-reduced-motion: reduce)');

const el = (tag, attrs = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  e.append(...kids);
  return e;
};

/* The name of the tool that the video shows is marked below it. */
function reel(root) {
  const v = root.querySelector('video'), links = [...root.querySelectorAll('a[data-t]')];
  const toggle = el('button', {type: 'button'}, 'Play');
  let held = STILL.matches;
  root.querySelector('ul').append(el('li', {}, toggle));
  const mark = () => {
    const now = links.findLast(a => v.currentTime >= +a.dataset.t);
    links.forEach(a => a === now ? a.setAttribute('aria-current', 'true') : a.removeAttribute('aria-current'));
  };
  v.muted = true;
  v.ontimeupdate = mark;
  v.onplay = () => toggle.textContent = 'Pause';
  v.onpause = () => toggle.textContent = 'Play';
  v.onclick = toggle.onclick = () => { held = !v.paused; if (held) v.pause(); else v.play(); };
  mark();
  new IntersectionObserver(([e], io) => {
    if (!v.isConnected) io.disconnect();
    else if (!e.isIntersecting) v.pause();
    else if (!held) v.play().catch(() => {});
  }).observe(v);
}

/* The table of the F-keys as keycaps. A key that changes the mode does so here too. */
function keys(root) {
  const table = root.querySelector('table');
  const names = [...table.tHead.rows[0].cells].slice(1).map(c => c.textContent.trim());
  const modes = new Map([...table.tBodies[0].rows].map(r => {
    const [mode, ...does] = [...r.cells].map(c => c.textContent.trim());
    return [mode, does];
  }));
  const leadsTo = (mode, does) => {
    if (mode === 'UV Editor') return null;
    const name = does.replace(/^Edit (.)/, (_, c) => c.toUpperCase());
    return name !== mode && modes.has(name) ? name : null;
  };
  const tabs = [...modes.keys()].map(m => el('button', {type: 'button'}, m));
  const row = el('div', {class: 'iops-keys__row', 'aria-live': 'polite'});
  const show = (mode, focus) => {
    tabs.forEach(t => t.ariaPressed = String(t.textContent === mode));
    row.replaceChildren(...modes.get(mode).map((does, i) => {
      const to = leadsTo(mode, does);
      const key = el(to ? 'button' : 'div', {class: 'iops-key'}, el('b', {}, names[i]), el('span', {}, does));
      if (to) { key.type = 'button'; key.onclick = () => show(to, i); }
      else key.tabIndex = -1;
      if (!does) key.dataset.idle = '';
      return key;
    }));
    // The pressed key was replaced: the focus goes to the new one.
    if (focus !== undefined) row.children[focus].focus({preventScroll: true});
  };
  tabs.forEach(t => t.onclick = () => show(t.textContent));
  (table.closest('.md-typeset__scrollwrap') ?? table).replaceWith(el('div', {class: 'iops-keys__modes'}, ...tabs), row);
  show('Object Mode');
}

/* A tool plays its demo while the mouse or the focus is on it. */
function preview(a) {
  const img = a.querySelector('img');
  if (!img) return;
  const shot = el('span', {class: 'iops-shot'});
  img.replaceWith(shot);
  shot.append(img);
  let v = null;
  const start = () => {
    if (STILL.matches || v) return;
    v = el('video', {src: img.src.replace(/\.webp$/, '.mp4'), playsinline: '', loop: '', tabindex: '-1', 'aria-hidden': 'true'});
    const mine = v;
    v.style.setProperty('--x', img.dataset.x ?? 210);
    v.muted = true;
    v.onplaying = () => mine.dataset.on = '';
    shot.append(v);
    v.play().catch(() => {});
  };
  const stop = () => {
    if (!v || a.matches(':hover, :focus-visible')) return;
    v.pause();
    v.removeAttribute('src');
    v.load();
    v.remove();
    v = null;
  };
  a.addEventListener('pointerenter', e => { if (e.pointerType === 'mouse') start(); });
  a.addEventListener('pointerleave', stop);
  a.addEventListener('focus', () => { if (a.matches(':focus-visible')) start(); });
  a.addEventListener('blur', stop);
}

// Runs on every page, also when the theme swaps pages without a reload.
document$.subscribe(() => {
  const home = document.querySelector('.iops-home:not([data-ready])');
  if (!home) return;
  home.dataset.ready = '';
  reel(home.querySelector('.iops-reel'));
  keys(home.querySelector('.iops-keys'));
  home.querySelectorAll('.iops-group li a').forEach(preview);
});
})();
