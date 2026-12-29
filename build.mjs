/** Builds the website: puts the name, the places, the device table, the texts and the newest release into the pages, then checks everything.
 *    node public/build.mjs            writes site/*.html and README.md, prints problems, exits 1 if there are any
 *  A page with `folder: yes` in its first lines becomes site/<page>/index.html, with `hidden: yes` search engines leave it out.
 *  pages/*.html are the sources; {{word}} is filled in below. pages/data/ keeps a copy of what comes from the game, so that this also works in the public repository, where the game is not. */
import { existsSync, readFileSync, readdirSync, statSync, writeFileSync, mkdirSync } from 'node:fs';
import { join, posix } from 'node:path'; import { pathToFileURL } from 'node:url'; import vm from 'node:vm';
const t0 = Date.now(), here = import.meta.dirname, at = (...p) => join(here, ...p), text = (f) => readFileSync(f, 'utf8').replace(/\r\n/g, '\n').replace(/^\uFEFF/, ''), json = (f) => JSON.parse(text(f)), problems = [], bad = (m) => problems.push(m);
const me = { ...json(at('name.json')), ...(process.env.SERVER ? { server: process.env.SERVER } : {}) }, site = at('site'), game = at('../game/src/places'), home = existsSync(game);
const esc = (s) => String(s ?? '').replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
/** Texts from elsewhere still carry earlier names of the game. */
const named = (s) => me.before.reduce((a, old) => a.replace(new RegExp(`\\b${old}\\b`, 'g'), me.name), s);
const keep = (f, s) => { if (!existsSync(f) || text(f) !== s) writeFileSync(f, s); };

// ---- what comes from the game
if (home) {
  const { Route } = await import(pathToFileURL(at('../game/src/route.ts')).href), all = [];
  for (const id of readdirSync(game)) {
    const file = join(game, id, 'index.ts'); if (!existsSync(file)) continue; const lines = existsSync(join(game, id, 'routes.json')) ? json(join(game, id, 'routes.json')) : {}, ROUTES = existsSync(join(game, id, 'routes.ts')) ? (await import(pathToFileURL(join(game, id, 'routes.ts')).href)).ROUTES : [];
    const code = text(file).replace(/^import .*$/gm, '').replace(/scenery:.*$/m, '').replace(/ as const/g, '').replace('export default', 'place =').replace(/ satisfies Place;?/, ''), place = vm.runInNewContext(`let place; ${code.replace(/^export .*$/gm, '')}; place`, { lines, ROUTES });
    if (place.listed === false) continue; const shots = existsSync(join(game, id, 'pictures.json')) ? json(join(game, id, 'pictures.json')) : [];
    all.push({ id, name: place.name, region: place.region, blurb: place.blurb, order: place.order, captions: Object.fromEntries(shots.map((s) => [`${id}-${s.name}`, s.caption])), routes: place.routes.map((d) => { const r = new Route(d), n = 90, pick = (a, i) => a[Math.min(r.n - 1, Math.round(i / n * (r.loop ? r.n : r.n - 1)) % (r.loop ? r.n : 1e9))];
      return { id: d.id, name: d.name, blurb: d.blurb, length: Math.round(r.length), climb: Math.round(r.climb), loop: r.loop, map: Array.from({ length: n + 1 }, (_, i) => [Math.round(pick(r.x, i)), Math.round(pick(r.z, i))]), high: Array.from({ length: n + 1 }, (_, i) => +(pick(r.y, i) - r.low).toFixed(1)) }; }) });
  }
  keep(at('pages/data/places.json'), JSON.stringify(all.sort((a, b) => a.order - b.order), null, 0).replace(/\},\{"id"/g, '},\n{"id"') + '\n');
  for (const d of ['PRIVACY', 'RULES', 'SAFETY']) if (existsSync(at(`../docs/${d}.md`))) keep(at(`pages/data/${d}.md`), text(at(`../docs/${d}.md`)));
  keep(at('pages/data/CREDITS.md'), text(at('../CREDITS.md')));
}
const places = json(at('pages/data/places.json')), words = json(at('pages/data/words.json')), alt = json(at('pages/data/alt.json')), news = json(at('pages/data/news.json')), extra = json(at('pages/data/captions.json'));

// ---- small pieces
const mi = (m) => (m / 1609.344).toFixed(1).replace(/\.0$/, ''), km = (m) => (m / 1000).toFixed(1).replace(/\.0$/, ''), feet = (m) => Math.round(m * 3.28084 / 5) * 5;
const how = (m) => `${mi(m)} ${mi(m) === '1' ? 'mile' : 'miles'} <span class="soft">(${km(m)} km)</span>`;
const date = (d) => new Date(d).toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric', timeZone: 'UTC' });
/** A picture in two sizes and two formats. `sizes`: how wide it is shown. */
const pic = (name, sizes = '100vw', first = false) => { if (!alt[name]) bad(`Picture without a description in pages/data/alt.json: ${name}`); const set = (k) => [800, 1600].map((w) => `pictures/${name}-${w}.${k} ${w}w`).join(', ');
  return `<picture><source type="image/avif" srcset="${set('avif')}" sizes="${sizes}"><img src="pictures/${name}-800.webp" srcset="${set('webp')}" sizes="${sizes}" width="1600" height="900" alt="${esc(alt[name])}" ${first ? 'fetchpriority="high"' : 'loading="lazy" decoding="async"'}></picture>`; };
const LONGEST = Math.max(...places.flatMap((p) => p.routes.map((r) => r.length))), UP = 6; // every hill is drawn to one scale, so that places can be compared
/** The hills of a route: 1 unit is 20 m of way, heights are drawn six times as high. */
const hills = (r) => { const w = r.length / 20, k = UP / 20, h = Math.max(...r.high) * k, top = h + 6, pts = r.high.map((y, i) => `${(i / (r.high.length - 1) * w).toFixed(1)} ${(top - y * k).toFixed(1)}`);
  return `<svg class="hills" style="width:${(r.length / LONGEST * 100).toFixed(1)}%" viewBox="0 0 ${w.toFixed(1)} ${(top + 6).toFixed(1)}" preserveAspectRatio="none" aria-hidden="true"><path class="land" d="M0 ${(top + 6).toFixed(1)}L${pts.join('L')}L${w.toFixed(1)} ${(top + 6).toFixed(1)}Z"/><path class="line" d="M${pts.join('L')}"/></svg>`; };
/** The way on the map, north up, with a dot at the start. */
const way = (r) => { const xs = r.map.map((p) => p[0]), zs = r.map.map((p) => p[1]), x0 = Math.min(...xs), z0 = Math.min(...zs), w = Math.max(...xs) - x0, h = Math.max(...zs) - z0, k = 100 / Math.max(w, h), q = r.map.map(([x, z]) => [((x - x0) * k).toFixed(1), ((z - z0) * k).toFixed(1)]), e = q.at(-1);
  return `<svg class="way" viewBox="-6 -6 ${(w * k + 12).toFixed(0)} ${(h * k + 12).toFixed(0)}" role="img" aria-label="Map line of the route"><path class="run" pathLength="1" d="M${q.map((p) => p.join(' ')).join('L')}${r.loop ? 'Z' : ''}"/><circle cx="${q[0][0]}" cy="${q[0][1]}" r="4.5"/>${r.loop ? '' : `<path class="end" d="M${e[0] - 4} ${e[1] - 4}h8v8h-8z"/>`}</svg>`; };
const caption = (name) => named(extra[name] ?? places.flatMap((p) => Object.entries(p.captions)).find(([k]) => k === name)?.[1] ?? '');
const inline = (s) => esc(s).replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>').replace(/`(.+?)`/g, '<code>$1</code>').replace(/\[(.+?)\]\((https:[^)\s]+|[\w-]+\.html[^)\s]*)\)/g, '<a href="$2">$1</a>');
/** Enough Markdown for our own texts. The first heading is left out: the page has its own. */
const md = (s) => { let list = ''; const out = [], end = () => { if (list) out.push(`</${list}>`); list = ''; }, block = (tag, l) => { if (list !== tag) { end(); out.push(`<${tag}>`); list = tag; } out.push(`<li>${inline(l)}</li>`); }; let para = []; const flush = () => { if (para.length) out.push(`<p>${inline(para.join(' '))}</p>`); para = []; };
  for (const l of named(s).split('\n')) { const h = /^(#+) (.*)/.exec(l), b = /^\s*[-*] (.*)/.exec(l), n = /^\s*\d+\. (.*)/.exec(l); if (h) { flush(); end(); if (h[1].length > 1) out.push(`<h${Math.min(h[1].length, 4)}>${inline(h[2])}</h${Math.min(h[1].length, 4)}>`); } else if (b || n) { flush(); block(b ? 'ul' : 'ol', (b ?? n)[1]); } else if (!l.trim()) { flush(); end(); } else { if (list) end(); para.push(l.trim()); } } flush(); end(); return out.join('\n'); };

// ---- devices
const KIND = { treadmill: 'Treadmill', strap: 'Heart rate strap', sensor: 'Speed sensor', watch: 'Watch' };
const STEP = { heard: () => ['Nobody has tried it yet', ''], reads: (k) => k === 'strap' || k === 'watch' ? ['Shows your heart rate', ''] : k === 'sensor' ? ['Shows your speed', ''] : ['Shows your speed', 'You use the treadmill’s own buttons.'], testing: () => ['Being tested', 'Testers try control at walking speed.'], works: (k) => k === 'treadmill' ? ['Works', 'The game can set speed and incline, within your limits.'] : ['Works', ''], withdrawn: () => ['Control taken back', 'It shows your speed. You use the treadmill’s own buttons.'] };
const devices = []; { const own = at('devices'), dir = existsSync(own) && readdirSync(own).some((f) => f.endsWith('.json')) ? own : at('../shared/devices'), walk = (d) => existsSync(d) ? readdirSync(d, { withFileTypes: true }).flatMap((e) => e.isDirectory() ? (/record|test|check|example/i.test(e.name) ? [] : walk(join(d, e.name))) : e.name.endsWith('.json') ? [join(d, e.name)] : []) : [];
  for (const f of walk(dir)) { let d; try { d = json(f); } catch { bad(`Not readable: ${f}`); continue; } for (const p of Array.isArray(d) ? d : [d]) { if (!p?.step || !p.kind) continue; if (!STEP[p.step]) { bad(`Unknown step "${p.step}" in ${f}`); continue; } devices.push(p); } } }
const GROUP = { treadmill: 'Treadmills', strap: 'Heart rate straps and watches', sensor: 'Speed sensors' };
const order = ['works', 'testing', 'reads', 'withdrawn', 'heard']; devices.sort((a, b) => a.kind.localeCompare(b.kind) * -1 || order.indexOf(a.step) - order.indexOf(b.step) || `${a.maker} ${a.model}`.localeCompare(`${b.maker} ${b.model}`));
const table = () => !devices.length ? `<div class="note"><h3>The list is still empty</h3><p>It starts with the first test version. If you tell us now which treadmill or strap you own, it goes on the list as “Nobody has tried it yet”.</p></div>` :
  `<form class="find" role="search" hidden><label>Find yours <input type="search" id="find" autocomplete="off" placeholder="Maker or model"></label><p id="found" role="status"></p></form><div class="wide" tabindex="0" role="region" aria-label="Devices"><table id="devices" role="table"><thead role="rowgroup"><tr role="row"><th role="columnheader" scope="col">Device</th><th role="columnheader" scope="col">What it is</th><th role="columnheader" scope="col">How far we are</th></tr></thead><tbody role="rowgroup">${devices.map((d, i) => { const [a, b] = STEP[d.step](d.kind), model = Array.isArray(d.model ?? d.models) ? (d.model ?? d.models).join(', ') : d.model ?? d.name ?? d.id; return `${d.kind !== devices[i - 1]?.kind ? `<tr class="kind" role="row"><th role="columnheader" colspan="3" scope="colgroup">${GROUP[d.kind] ?? d.kind}</th></tr>` : ''}<tr role="row"><th role="rowheader" scope="row">${esc([d.maker, model].filter(Boolean).join(' '))}</th><td role="cell">${esc(KIND[d.kind] ?? d.kind)}</td><td role="cell"><span class="step ${d.step}"><i aria-hidden="true"></i>${a}</span> ${b}</td></tr>`; }).join('')}</tbody></table></div><p id="none" hidden>Not on the list yet. <a href="feedback.html#device">Tell us about it</a>.</p>`;

// ---- the newest release: releases.json is written by the workflow from GitHub's own list
const releases = (existsSync(at('releases.json')) ? json(at('releases.json')) : []).filter((r) => !r.draft).map((r) => ({ tag: r.tag_name, title: r.name || r.tag_name, day: r.published_at, test: r.prerelease, notes: r.body ?? '', url: r.html_url, file: (r.assets ?? []).find((a) => /\.(exe|msi)$/i.test(a.name)) })), newest = releases.find((r) => r.file && !r.test) ?? releases.find((r) => r.file);
const size = (b) => `${Math.round(b / 1048576)} MB`;
const download = () => `<div class="get" data-get>${newest ? `<a class="go" href="${esc(newest.file.browser_download_url)}">Download for Windows</a><p>${newest.test ? 'Test version' : 'Version'} ${esc(newest.tag.replace(/^v/, ''))}, ${date(newest.day)}, ${size(newest.file.size)}. Free.</p>` : `<p class="soon">The first test version is coming soon.</p><p>There is nothing to download yet. It will appear here, free, for Windows 10 and 11.</p>`}</div>`;
const versions = () => releases.length ? releases.map((r) => `<article class="entry"><h3>${esc(named(r.title))}</h3><p class="when">${date(r.day)}${r.test ? ', test version' : ''}</p>${md(r.notes)}</article>`).join('') : '<p>There is no version yet. Once there is, what changed in each one is listed here.</p>';

// ---- longer pieces
const place = (id) => places.find((p) => p.id === id) ?? (bad(`No place ${id}`), places[0]), range = (p) => { const l = p.routes.map((r) => r.length), a = Math.min(...l), b = Math.max(...l); return a === b ? how(a) : `${mi(a)} to ${mi(b)} miles <span class="soft">(${km(a)} to ${km(b)} km)</span>`; };
const card = (id, shot, sizes, cls = '') => { const p = place(id), r = p.routes[0]; return `<a class="card ${cls}" href="places.html#${id}">${pic(shot, sizes)}<div class="plate">${way(r).replace('role="img" aria-label="Map line of the route"', 'aria-hidden="true"')}<div><h3>${esc(named(p.name))}</h3><p>${esc(named(p.blurb))}</p><p class="far">${range(p)}</p></div></div></a>`; };
/** The other places of the start page, from morning to dusk, one screen each. */
const LEGS = [['flatwoods', 'flatwoods-mist', 'Morning'], ['rogers', 'rogers-lilies', 'Noon'], ['campbell', 'campbell-top', 'Afternoon'], ['greatwall', 'greatwall-run', 'Evening'], ['bayshore', 'bayshore-dusk-run', 'Dusk']];
const legs = () => LEGS.map(([id, shot, when]) => { const p = place(id), r = p.routes[0]; return `<a class="leg" href="places.html#${id}"><div class="leg-pic">${pic(shot, '100vw')}</div><div class="leg-words"><p class="when">${when}</p><h2>${esc(named(p.name))}</h2><p>${esc(named(p.blurb))}</p></div><div class="leg-way"><p><b>${mi(r.length)}</b> mi</p><p><b>${feet(r.climb).toLocaleString('en-US')}</b> ft up</p>${hills(r).replace(/ style="[^"]*"/, '')}</div></a>`; }).join('');
const every = () => places.map((p, i) => { const w = words[p.id]; if (!w) { bad(`No text for ${p.id} in pages/data/words.json`); return ''; } const [cover, ...more] = w.pictures;
  return `<section class="place" id="${p.id}" aria-labelledby="${p.id}-name"><header class="cover">${pic(cover, '100vw', i === 0)}<div class="cover-words"><p class="where">${esc(named(p.region))}</p><h2 id="${p.id}-name">${esc(named(p.name))}</h2></div></header><div class="wrap"><p class="lead">${esc(w.intro)}</p>
<ul class="routes">${p.routes.map((r) => `<li>${way(r)}<div><h3>${esc(named(r.name))}</h3><p>${esc(named(r.blurb))}</p><p class="numbers"><span><b>${mi(r.length)}</b> ${mi(r.length) === '1' ? 'mile' : 'miles'}</span> <span><b>${feet(r.climb).toLocaleString('en-US')}</b> feet up</span> <span class="soft">${km(r.length)} km, ${r.climb} m</span></p>${hills(r)}</div></li>`).join('')}</ul>
<div class="truth"><div><h3>What is real</h3><ul>${w.real.map((l) => `<li>${esc(l)}</li>`).join('')}</ul></div><div><h3>What is imagined</h3><ul>${w.imagined.map((l) => `<li>${esc(l)}</li>`).join('')}</ul></div></div></div>
<div class="strip n${more.length}">${more.map((n) => `<figure>${pic(n, '(min-width: 900px) 50vw, 100vw')}${caption(n) ? `<figcaption>${esc(caption(n))}</figcaption>` : ''}</figure>`).join('')}</div></section>`; }).join('\n');
const credits = () => { const rows = text(at('pages/data/CREDITS.md')).split('\n').filter((l) => /^\| /.test(l) && !/^\| What \|/.test(l)).map((l) => l.slice(2, -2).split(' | ').map((s) => s.trim())), groups = [['Maps, land and facts', /map|terrain|height|roof types|outlines|journey/i], ['People and clothes', /^runner|shoe/i], ['Animals', /^wildlife/i], ['Sculptures', /sculpture/i], ['Sounds', /^sound/i], ['Software and typeface', /three\.js|ez-tree|upscal|meshopt|typeface|bluetooth|ant\+|aiohttp|water ripple/i], ['Skies, surfaces and plants', /./]], got = groups.map(() => []);
  for (const r of rows) got[groups.findIndex(([, re], i) => re.test(r[0]) && !(i === 0 && /texture|^Aerial|upscal/i.test(r[0])))].push(r);
  const clean = (what) => { const w = what.replace(/^(Wildlife|Sound|Scanned surface or leaves|Scan of a sculpture, changed|Runner|Leaf photo, cut out): /, ''); return /^(runner|leaf)/i.test(what) ? w[0].toUpperCase() + w.slice(1) : w; };
  return groups.map(([name], i) => { const by = new Map(); for (const [what, who, lic, url] of got[i]) { const k = `${who.replace(/\.$/, '')}. ${lic.replace(' in src/places', '')}`; by.set(k, [...(by.get(k) ?? []), `<a href="${esc(url)}">${esc(clean(/^CC0/.test(lic) ? what.replace(/, (changed|made smaller)$/, '') : what))}</a>`]); }
    return `<h2>${name}</h2><ul class="credits">${[...by].map(([who, all]) => `<li><span>${esc(who)}</span> ${all.join(', ')}</li>`).join('')}</ul>`; }).join('\n'); };
const doc = (n) => existsSync(at(`pages/data/${n}.md`)) ? md(text(at(`pages/data/${n}.md`))) : null;

const NAV = [['places', 'Places'], ['treadmills', 'Treadmills'], ['events', 'Events'], ['safety', 'Safety'], ['news', 'News'], ['download', 'Download']], PEAK = '<svg class="peak" width="30" height="30" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 19 9.5 7l4 7 2.5-3.5L21 19z"/></svg>';
const fill = { name: () => esc(me.name), site: () => me.site, repo: () => `https://github.com/${me.repo}`, picture: (n, ...s) => pic(n, s.join(' ') || undefined), hero: (n) => pic(n, '100vw', true), card: (id, shot, cls, ...s) => card(id, shot, s.join(' '), cls), places: every, jump: () => `<nav class="jump" aria-label="Places on this page">${places.map((p) => `<a href="#${p.id}">${esc(named(p.name))}</a>`).join('')}</nav>`, devices: table, helped: () => { const t = [...new Set(devices.flatMap((d) => d.thanks ?? []))].filter((x) => typeof x === 'string'); return t.length ? `<h2>Thank you</h2><p>${t.map(esc).join(', ')}</p>` : ''; },
  legs, download, versions, credits, privacy: () => doc('PRIVACY') ?? '', rules: () => doc('RULES') ?? '', count: () => ['no', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten'][places.length] ?? places.length,
  news: () => news.map((n) => `<article class="entry"><h3>${esc(n.title)}</h3><p class="when">${date(n.date)}</p><p>${esc(n.text)}</p>${n.picture ? pic(n.picture, '(min-width: 760px) 700px, 100vw') : ''}</article>`).join(''), working: () => me.working ? `“${esc(me.name)}” is a working title and will change.` : '',
  filmsize: () => existsSync(join(site, 'film.mp4')) ? (statSync(join(site, 'film.mp4')).size / 1048576).toFixed(1) : (bad('site/film.mp4 is missing'), '?') };
const put = (s, f) => s.replace(/\{\{(\w+)((?: [^}]+)?)\}\}/g, (all, k, a) => fill[k] ? fill[k](...a.trim().split(' ').filter(Boolean)) : (bad(`${f}: unknown ${all}`), ''));
const safety = doc('SAFETY');
/** Only our own files, our own server, and GitHub's list of versions. Styles may stand in the page: they carry widths of drawings. */
const CSP = `default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self'; font-src 'self'; media-src 'self'; connect-src 'self' ${me.server} https://api.github.com; base-uri ${new URL(me.site).origin} 'self'; form-action 'self'`;
mkdirSync(site, { recursive: true }); const pages = readdirSync(at('pages')).filter((f) => f.endsWith('.html')), made = {};
for (const f of pages) {
  const src = text(at('pages', f)), head = Object.fromEntries([...(/^<!--([\s\S]*?)-->/.exec(src)?.[1] ?? '').matchAll(/^(\w+): (.*)$/gm)].map((m) => [m[1], put(m[2], f)])); if (!head.title || !head.about) bad(`${f}: no title or about line`); for (const old of [me.name, ...me.before]) if (new RegExp(`\\b${old}\\b`).test(src)) bad(`${f}: write {{name}}, not ${old}`);
  const id = f.slice(0, -5), lost = id === '404', deep = head.folder === 'yes', out = deep ? `${id}/index.html` : f, body = put(src.replace(/^<!--[\s\S]*?-->\s*/, ''), f), url = me.site + (id === 'index' ? '' : deep ? `${id}/` : f), base = lost ? `<base href="${me.site}">` : '';
  made[out] = `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="${CSP}"><meta name="viewport" content="width=device-width, initial-scale=1">${base}
<title>${id === 'index' ? `${esc(me.name)}: ${head.title}` : `${head.title}, ${esc(me.name)}`}</title><meta name="description" content="${esc(head.about)}">${head.hidden === 'yes' ? '<meta name="robots" content="noindex">' : ''}${lost ? '' : `<link rel="canonical" href="${url}">`}
<meta property="og:title" content="${esc(head.title)}"><meta property="og:description" content="${esc(head.about)}"><meta property="og:type" content="website"><meta property="og:url" content="${url}"><meta property="og:image" content="${me.site}pictures/share.jpg"><meta property="og:image:alt" content="${esc(alt['rome-forum-run'])}"><meta name="twitter:card" content="summary_large_image">
<meta name="color-scheme" content="dark"><meta name="theme-color" content="#050f0d"><link rel="icon" href="icon.svg" type="image/svg+xml"><link rel="preload" href="fonts/barlow-condensed-latin-700-normal.woff2" as="font" type="font/woff2" crossorigin><link rel="stylesheet" href="site.css"><script src="site.js" defer></script>${head.script ? `<script src="${head.script}" type="module"></script>` : ''}</head>
<body class="page-${id}" data-repo="${esc(me.repo)}" data-server="${esc(me.server)}"><a class="skip" href="#main">Skip to the text</a>
<header class="top"><a class="brand" href="index.html"${id === 'index' ? ' aria-current="page"' : ''}>${PEAK}${esc(me.name)}</a><nav aria-label="Main">${NAV.map(([n, l]) => `<a href="${n}.html"${n === id ? ' aria-current="page"' : ''}>${l}</a>`).join('')}</nav></header>
<main id="main" tabindex="-1">${body.trim()}</main>
<footer><div class="wrap"><nav aria-label="More"><a href="privacy.html">Privacy</a><a href="rules.html">Community rules</a><a href="credits.html">Credits</a><a href="feedback.html">Tell us</a><a href="account.html">My account</a></nav>
<p>${fill.working()} Every picture here is from the game. Map lines <a href="https://www.openstreetmap.org/copyright">©&nbsp;OpenStreetMap contributors</a>.</p><p>This website sets no cookies and follows nobody. It asks GitHub for the newest version and our own server for the next events, and shows nothing if they do not answer.</p></div></footer></body></html>
`; if (deep) { made[out] = made[out].replace(/ (href|src)="(?!https?:|#|\.\.\/|data:)([^"]+)"/g, ' $1="../$2"').replace(/srcset="([^"]+)"/g, (_, l) => `srcset="${l.split(', ').map((x) => `../${x}`).join(', ')}"`); mkdirSync(join(site, id), { recursive: true }); }
  keep(join(site, out), made[out]);
}
if (safety && !made['safety.html'].includes('data-doc')) console.log('Note: docs/SAFETY.md exists. Compare it with pages/safety.html.');
keep(at('README.md'), put(text(at('pages/README.md')), 'README.md'));

// ---- checks
const ids = Object.fromEntries(Object.entries(made).map(([f, h]) => [f, [...h.matchAll(/ id="([^"]+)"/g)].map((m) => m[1])])), used = new Set();
for (const [f, h] of Object.entries(made)) {
  const own = ids[f], twice = own.filter((x, i) => own.indexOf(x) !== i); if (twice.length) bad(`${f}: id used twice: ${twice}`); if ((h.match(/<h1[ >]/g) ?? []).length !== 1) bad(`${f}: needs exactly one h1`);
  let level = 1; for (const [, n] of h.replace(/^[\s\S]*?<h1/, '<h1').matchAll(/<h(\d)[ >]/g)) { if (+n > level + 1) bad(`${f}: heading jumps from h${level} to h${n}`); level = +n; }
  for (const [img] of h.matchAll(/<img [^>]*>/g)) { if (!/ alt="[^"]{12,}"/.test(img)) bad(`${f}: picture without a proper description: ${img.slice(0, 90)}`); if (!/ width="\d+" height="\d+"/.test(img)) bad(`${f}: picture without its size: ${img.slice(0, 90)}`); }
  for (const [, tag, link] of h.matchAll(/<(link|script|img|source|video|iframe)\b[^>]*?(?:src|href)="(https?:[^"]+)"/g)) if (tag !== 'link' || !h.includes(`rel="canonical" href="${link}"`)) bad(`${f}: loads from outside: ${link}`);
  const links = [...h.matchAll(/(?:href|src)="([^"]*)"/g)].map((m) => m[1]).concat([...h.matchAll(/srcset="([^"]*)"/g)].flatMap((m) => m[1].split(', ').map((s) => s.split(' ')[0])));
  for (const l of links) { if (/^https:\/\//.test(l)) { if (/[\s<>]/.test(l)) bad(`${f}: broken link ${l}`); continue; } if (/^http:/.test(l)) { if (!/credits/.test(f)) bad(`${f}: http link ${l}`); continue; } const [file0, hash] = l.split('#'), file = file0 && posix.join(posix.dirname(f), file0), to = file || f; if (file) used.add(file); if (!existsSync(join(site, to))) bad(`${f}: leads nowhere: ${l}`); else if (hash && ids[to] && !ids[to].includes(hash)) bad(`${f}: no #${hash} in ${to}`); }
}
const idle = new Set();
for (const f of readdirSync(site).filter((f) => f.endsWith('.js'))) if (/innerHTML|insertAdjacentHTML|document\.write|eval\(/.test(text(join(site, f)).replace(/watch\.innerHTML = '[^']*';/, ''))) bad(`${f}: writes HTML instead of text`);
/** Width and height written in a webp file. */
const webp = (b) => { const k = b.toString('latin1', 12, 16); return k === 'VP8 ' ? [b.readUInt16LE(26) & 0x3fff, b.readUInt16LE(28) & 0x3fff] : k === 'VP8X' ? [b.readUIntLE(24, 3) + 1, b.readUIntLE(27, 3) + 1] : null; };
for (const f of readdirSync(join(site, 'pictures'))) { const p = join(site, 'pictures', f), kb = statSync(p).size / 1024, w = +(/-(\d+)\./.exec(f)?.[1] ?? 0); if (kb > (w === 800 ? 110 : 330)) bad(`Too heavy: pictures/${f}, ${kb.toFixed(0)} KB`); if (w && f.endsWith('.webp')) { const s = webp(readFileSync(p)); if (!s || s[0] !== w || s[1] !== w * 9 / 16) bad(`Wrong size: pictures/${f}, ${s}`); } if (w && !used.has(`pictures/${f}`)) idle.add(f.replace(/-\d+\.\w+$/, '')); }
const own = ['site.css', 'site.js', 'run.js', 'icon.svg', ...readdirSync(join(site, 'fonts')).filter((f) => /latin-\d/.test(f)).map((f) => `fonts/${f}`)].reduce((n, f) => n + statSync(join(site, f)).size, 0), weights = Object.entries(made).map(([f, h]) => [f, (own + Buffer.byteLength(h)) / 1024]).sort((a, b) => b[1] - a[1]);
if (weights[0][1] > 300) bad(`${weights[0][0]} weighs ${weights[0][1].toFixed(0)} KB before pictures, 300 at most`); const film = existsSync(join(site, 'film.mp4')) ? statSync(join(site, 'film.mp4')).size : 0; if (film < 1e5 || film > 4 * 1048576) bad('film.mp4 is empty or over 4 MB');
if (idle.size) console.log(`Pictures nobody uses: ${[...idle].join(', ')}`);
for (const p of problems) console.log(`PROBLEM ${p}`);
console.log(`${pages.length} pages, ${places.length} places, ${devices.length} devices, ${releases.length} versions. Heaviest before pictures: ${weights[0][0]}, ${weights[0][1].toFixed(0)} KB. ${problems.length ? `${problems.length} problems` : 'No problems'}, ${((Date.now() - t0) / 1000).toFixed(1)} s.`); process.exit(problems.length ? 1 : 0);
