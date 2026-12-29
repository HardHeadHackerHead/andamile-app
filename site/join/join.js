/* The page behind an invitation. The code stands after # in the address, so whoever hosts the website never sees it; only our own server is asked, once, and nothing is stored.
   Without an answer the page stays as it is: what this is, and the way to the download. */
(() => {
  const $ = (q) => document.querySelector(q), { server } = document.body.dataset, make = (tag, text = '', more = {}) => Object.assign(document.createElement(tag), { textContent: text }, more);
  /** Picture, name as it stands in "Run together in ...", and what the picture shows. */
  const PLACES = {
    rome: ['rome-colosseum-run', 'ancient Rome', 'A runner on the wide square beside the Colosseum in low sun, with market stalls and people in tunics around.'], greatwall: ['greatwall-run', 'China, on the Great Wall', 'A runner on top of the Great Wall in golden evening light, hazy mountains all around.'],
    flatwoods: ['flatwoods-run', 'Flatwoods Park', 'A runner on the paved loop between tall pines, with palmetto and white sand at the edge.'], rogers: ['rogers-canoes', 'Lake Rogers Park', 'Three canoes on the shore of a wide calm lake in pale evening light.'],
    bayshore: ['bayshore-run', 'Tampa, along the bay', 'A runner on the bay sidewalk in evening light, downtown Tampa on the horizon.'], campbell: ['campbell-top', 'Tampa, over the bay', 'A runner near the top of a long trail bridge over the bay.'], forest: ['forest-pines', 'the forest', 'A runner on a dirt trail through a spruce forest with mist and mountains behind.'],
  };
  const clean = (s) => s.toUpperCase().replace(/[^A-Z0-9]/g, ''), spaced = (c) => `${c.slice(0, 4)} ${c.slice(4)}`;
  const own = $('[data-has]').cloneNode(true), first = { title: $('[data-title]').textContent, lead: $('[data-lead]').textContent };
  let turn = 0;

  /** "Today", "Tomorrow" or the day, counted in the visitor's own days. */
  function day(at, now) {
    const start = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate()), days = Math.round((start(at) - start(now)) / 864e5);
    return days === 0 ? 'Today' : days === 1 ? 'Tomorrow' : at.toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric' });
  }
  function type(text) {
    const p = make('p', text), form = make('form'), label = make('label', '', { className: 'skip', htmlFor: 'code' }), input = make('input', '', { id: 'code', autocomplete: 'off', spellcheck: false, maxLength: 11, placeholder: 'Code' });
    label.textContent = 'Code'; input.setAttribute('aria-label', 'Code'); form.append(input, make('button', 'Show the run')); form.onsubmit = (e) => { e.preventDefault(); const c = clean(input.value); if (c.length === 8) location.hash = c; else input.focus(); };
    const box = make('div', '', { className: 'ask-code' }); box.append(p, form); $('[data-has]').replaceChildren(box);
  }
  function show(i, code) {
    const [picture, place, alt] = PLACES[i.place] ?? [null, null], at = new Date(i.start * 1000), now = new Date(), time = at.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }), going = i.start <= i.now;
    if (picture) { const img = $('[data-cover] img'); $('[data-cover] source').srcset = [800, 1600].map((w) => `../pictures/${picture}-${w}.avif ${w}w`).join(', '); img.srcset = [800, 1600].map((w) => `../pictures/${picture}-${w}.webp ${w}w`).join(', '); img.src = `../pictures/${picture}-800.webp`; img.alt = alt; }
    const where = place ? ` in ${place}` : ''; $('[data-title]').textContent = i.from ? `${i.from} invites you to run${where}` : `Run together${where}`; document.title = $('[data-title]').textContent;
    $('[data-when]').textContent = going ? `It began at ${time}. You can still join in.` : `${day(at, now)} at ${time}`;
    const zone = new Intl.DateTimeFormat('en-US', { timeZoneName: 'long' }).formatToParts(at).find((p) => p.type === 'timeZoneName')?.value; $('[data-zone]').textContent = `On your clock${zone ? `, ${zone}` : ''}.`;
    $('[data-lead]').textContent = 'Everybody starts at the same time, each on their own treadmill.';
    const facts = [[i.name, i.title && i.title !== 'Run together' ? i.title : 'The route'], i.length ? [`${(i.length / 1609.344).toFixed(1)} miles`, `${(i.length / 1000).toFixed(1)} km. Stop whenever you like.`] : null, [`${Math.round(i.late / 60)} minutes`, 'You may start this much later'], i.together ? ['Side by side', 'You are shown together, whatever your pace'] : null].filter((f) => f && f[0]);
    $('[data-facts] ul').replaceChildren(...facts.map(([b, s]) => { const li = make('li'); li.append(make('b', b), document.createTextNode(s)); return li; })); $('[data-facts]').hidden = false;
    const box = make('div', '', { className: 'ask-code' }), row = make('div', '', { className: 'row' }), copy = make('button', 'Copy the code', { type: 'button' }); copy.onclick = () => navigator.clipboard.writeText(code).then(() => { copy.textContent = 'Copied'; }, () => { copy.textContent = 'Mark it and copy it by hand'; });
    row.append(make('a', 'Open in the game', { className: 'go', href: `run-with-me://join/${code}` }), copy); box.append(make('p', 'Your code'), make('b', spaced(code)), row); $('[data-has]').replaceChildren(box, make('p', matchMedia('(pointer: coarse)').matches ? 'On a phone or tablet? Send the link to the computer with the game, or start the game there, choose Events, and type the code in.' : 'If nothing opens, start the game, choose Events, and type the code in there.', { className: 'quiet' }));
    $('[data-then]').textContent = 'When it is installed, come back to this page and choose “Open in the game”.';
  }
  async function start() {
    const mine = ++turn, code = clean(decodeURIComponent(location.hash.slice(1)).slice(0, 40)); $('[data-has]').replaceWith(own.cloneNode(true)); $('[data-facts]').hidden = true; for (const q of ['[data-when]', '[data-zone]', '[data-then]']) $(q).textContent = ''; $('[data-title]').textContent = first.title; $('[data-lead]').textContent = first.lead;
    if (code.length !== 8) return type(code ? 'That code is not complete. It has 8 letters and digits.' : 'Do you have a code? Type it in to see the run.');
    $('[data-when]').textContent = 'Looking for your invitation';
    let i = null, status = 0; try { const r = await fetch(`${new URLSearchParams(location.search).get('server') && /^(localhost|127\.0\.0\.1)$/.test(location.hostname) ? new URLSearchParams(location.search).get('server') : server}/v1/invites/${code}`, { signal: AbortSignal.timeout(8000), credentials: 'omit', referrerPolicy: 'no-referrer', cache: 'no-store' }); status = r.status; if (r.ok) i = await r.json(); } catch { /* no answer */ }
    if (mine !== turn) return; $('[data-when]').textContent = '';
    if (i) return show(i, code);
    if (status === 404) { $('[data-title]').textContent = 'This invitation has ended'; $('[data-lead]').textContent = 'The run is over, or it was called off, or a letter in the code is not right. Ask whoever sent it to you for a new one.'; return type('Another code?'); }
    $('[data-lead]').textContent = 'We cannot look up the time right now. Try again in a minute, or ask whoever sent you the link.'; const again = make('button', 'Try again', { type: 'button', onclick: start }), box = make('div', '', { className: 'ask-code' }), row = make('div', '', { className: 'row' }); row.append(again); box.append(make('p', 'Your code'), make('b', spaced(code)), row); $('[data-has]').replaceChildren(box, make('p', 'It also works in the game: choose Events and type it in there.', { className: 'quiet' }));
  }
  addEventListener('hashchange', start); start();
})();
