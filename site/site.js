/* Only the live parts: the film, the newest version, who is running now, the next events, and the search in the device list.
   Every page is complete without this file. What does not answer is left out, without a word. */
(() => {
  const $ = (q, from = document) => from.querySelector(q), all = (q) => [...document.querySelectorAll(q)], { repo, server } = document.body.dataset;
  const make = (tag, text, more = {}) => Object.assign(document.createElement(tag), { textContent: text }, more);
  const ask = async (url) => { try { const r = await fetch(url, { signal: AbortSignal.timeout(6000), credentials: 'omit' }); return r.ok ? await r.json() : null; } catch { return null; } };

  // The film: starts by itself only on a large screen, with a good connection, and if the person has not asked for less movement.
  const film = $('[data-film]');
  if (film) {
    const button = make('button', '', { type: 'button' }), calm = matchMedia('(prefers-reduced-motion: reduce)').matches || navigator.connection?.saveData || /2g|3g/.test(navigator.connection?.effectiveType ?? '') || innerWidth < 900; let video;
    const say = () => { button.textContent = !video ? `Play the film, ${film.dataset.size} MB, no sound` : video.paused ? 'Play the film' : 'Pause the film'; };
    const play = () => { if (!video) { video = make('video', '', { muted: true, loop: true, playsInline: true, src: film.dataset.film }); video.setAttribute('aria-hidden', 'true'); video.addEventListener('playing', () => { video.classList.add('on'); say(); }); video.addEventListener('pause', say); video.addEventListener('error', () => { video.remove(); button.remove(); }); button.before(video); } video.play().catch(say); };
    button.onclick = () => (video && !video.paused ? video.pause() : play()); film.append(button); say(); if (!calm) (document.readyState === 'complete' ? play() : addEventListener('load', play));
  }

  // The newest version.
  const day = (d) => new Date(d).toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric' }), gets = all('[data-get]'), list = $('[data-versions]');
  if (gets.length || list) ask(`https://api.github.com/repos/${repo}/releases?per_page=20`).then((found) => {
    const ready = (Array.isArray(found) ? found : []).filter((r) => !r.draft), file = (r) => r.assets?.find((a) => /\.(exe|msi)$/i.test(a.name)), newest = ready.find((r) => file(r) && !r.prerelease) ?? ready.find(file);
    if (newest) for (const g of gets) g.replaceChildren(make('a', 'Download for Windows', { className: 'go', href: file(newest).browser_download_url }), make('p', `${newest.prerelease ? 'Test version' : 'Version'} ${newest.tag_name.replace(/^v/, '')}, ${day(newest.published_at)}, ${Math.round(file(newest).size / 1048576)} MB. Free.`));
    if (list && ready.length > list.querySelectorAll('.entry').length) list.replaceChildren(...ready.map((r) => { const a = make('article', '', { className: 'entry' }); a.append(make('h3', r.name || r.tag_name), make('p', day(r.published_at) + (r.prerelease ? ', test version' : ''), { className: 'when' }), ...(r.body ?? '').split(/\n+/).map((l) => l.replace(/^[#\s*-]+|\*\*/g, '').trim()).filter(Boolean).map((l) => make('p', l))); return a; }));
  });

  // Who is running now. Nobody: nothing is said.
  const now = $('[data-now]');
  if (now) ask(`${server}/v1/now`).then((d) => { const n = Object.values(d?.now ?? {}).reduce((a, b) => a + (+b || 0), 0); if (n) { now.textContent = n === 1 ? 'One person is running now.' : `${n} people are running now.`; now.hidden = false; } });

  // The next events, in the visitor's own time.
  const events = $('[data-events]');
  if (events) ask(`${server}/v1/events`).then((d) => {
    const next = (Array.isArray(d?.events) ? d.events : []).filter((e) => e.kind === 'event' && e.state !== 'over').sort((a, b) => a.start - b.start).slice(0, 6); if (!next.length) return;
    const ul = make('ul', '', { className: 'coming' }), when = (s) => new Date(s * 1000).toLocaleString('en-US', { weekday: 'long', month: 'long', day: 'numeric', hour: 'numeric', minute: '2-digit', timeZoneName: 'short' });
    for (const e of next) { const li = make('li', ''); li.append(make('h3', e.title), make('p', e.state === 'running' ? 'Running now' : when(e.start))); if (e.joined > 0) li.append(make('p', e.joined === 1 ? 'One person has joined.' : `${e.joined} people have joined.`)); ul.append(li); }
    events.replaceChildren(ul, make('p', 'Times are shown in your own time zone. You join in the game.', { className: 'quiet' }));
  });

  // Search in the device list.
  const find = $('#find');
  if (find) {
    const rows = all('#devices tbody tr'); $('.find').hidden = false; $('.find').onsubmit = (e) => e.preventDefault();
    const look = () => { const want = find.value.toLowerCase().split(/\s+/).filter(Boolean); let n = 0; for (const r of rows) { r.hidden = !want.every((w) => r.textContent.toLowerCase().includes(w)); n += !r.hidden; } $('#found').textContent = want.length ? (n === 1 ? '1 device' : `${n} devices`) : ''; $('#none').hidden = n > 0; };
    find.oninput = look; look();
  }
})();
