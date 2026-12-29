/** Takes the website's own pictures and the short film from the game (needs the game's code beside this folder, so it only works in the private repository).
 *  From game/:  node ../public/tools/film.mjs <out folder> stills|film [route ...]
 *  Stills are PNG 2560x1440. The film steps the game's clock by hand, one thirtieth of a second for every picture, so it is smooth however slowly it draws. */
import { createRequire } from 'node:module'; import { mkdirSync, rmSync, writeFileSync } from 'node:fs'; import { join, resolve } from 'node:path'; import { pathToFileURL } from 'node:url';
const game = resolve(import.meta.dirname, '../../game'), need = createRequire(join(game, 'package.json')), load = (n) => import(pathToFileURL(need.resolve(n)).href);
await import(pathToFileURL(join(game, 'tools/turn.mjs')).href);
const { chromium } = (await load('playwright')).default ?? (await load('playwright')), { createServer } = await import(pathToFileURL(join(game, 'node_modules/vite/dist/node/index.js')).href);
const [out, what, ...only] = process.argv.slice(2); mkdirSync(out, { recursive: true });
/** still: [name, weather, metres, view, fov?] or [name, weather, [stand...], fov]. film: [name, weather, metres, view, seconds] */
const LIST = {
  'rome-way': { still: [['rome-forum-run', 'clear', 4085, 'follow'], ['rome-colosseum-run', 'golden', 3520, 'follow'], ['rome-appia', 'golden', 330, 'follow'], ['rome-circus-run', 'clear', 5560, 'follow'], ['rome-side', 'golden', 3420, 'side']], film: [['1-rome', 'golden', 3516, 'follow', 4]] },
  'greatwall-jinshanling': { still: [['greatwall-run', 'golden', 2208, 'follow'], ['greatwall-climb', 'clear', 1560, 'follow'], ['greatwall-tower', 'clear', 1215, 'follow'], ['greatwall-side', 'golden', 3100, 'side']], film: [['2-wall', 'golden', 2200, 'follow', 4]] },
  'bayshore-north': { still: [['bayshore-run', 'golden', 4570, 'follow'], ['bayshore-side', 'golden', 3560, 'side'], ['bayshore-dusk-run', 'dusk', 5300, 'follow']], film: [['3-bay', 'golden', 4570, 'follow', 4]] },
  'flatwoods-loop': { still: [['flatwoods-run', 'golden', 1864, 'follow'], ['flatwoods-mist-run', 'morning', 10990, 'follow'], ['flatwoods-side', 'golden', 2400, 'side']], film: [['4-woods', 'golden', 1864, 'follow', 4]] },
};
process.chdir(game); const cache = `node_modules/.vite-film-${process.pid}`, server = await createServer({ root: game, logLevel: 'error', cacheDir: cache, server: { port: 0, host: '127.0.0.1', hmr: false, watch: null }, optimizeDeps: { entries: ['tour.html', 'src/models/*.ts', 'src/places/*/*.ts'], include: ['@dgreenheck/ez-tree'] } }); await server.listen();
const browser = await chromium.launch({ channel: 'chrome', args: ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist'] });
try {
  for (const [route, jobs] of Object.entries(LIST)) {
    if (only.length && !only.includes(route)) continue;
    const page = await browser.newPage({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: what === 'film' ? 1 : 4 / 3 }); page.on('pageerror', (e) => console.error('PAGE ERROR', e.message));
    await page.addInitScript(() => { const raf = window.requestAnimationFrame.bind(window), now = performance.now.bind(performance); let hand = false, t = 0, list = []; performance.now = () => (hand ? t : now()); window.requestAnimationFrame = (f) => (hand ? list.push(f) : raf((x) => (hand ? list.push(f) : f(x))));
      window.byHand = () => { t = now(); hand = true; }; window.tick = (ms) => { t += ms; const l = list; list = []; for (const f of l) f(t); }; });
    await page.goto(`${server.resolvedUrls.local[0]}tour.html?route=${route}&still=1`); await page.waitForFunction(() => window.world?.loaded, null, { timeout: 120000 }); await page.evaluate(() => { const w = window.world; Object.defineProperty(w, 'slow', { get: () => 0, set() {} }); w.scale = 1; w.fit(); });
    for (const [name, weather, at, view, more] of jobs[what === 'film' ? 'film' : 'still']) {
      const go = () => page.evaluate(([at, v]) => window.go(at, v), [at, view]); await page.evaluate((w) => window.world.weather(w), weather); await go(); await page.waitForTimeout(7000); await go();
      if (what !== 'film') { await page.waitForTimeout(1500); await page.screenshot({ path: join(out, `${name}.png`) }); console.log(name); continue; }
      await page.evaluate(() => window.byHand()); await page.waitForTimeout(200); const dir = join(out, name); mkdirSync(dir, { recursive: true });
      for (let i = -20; i < more * 30; i++) { const jpg = await page.evaluate((keep) => { window.tick(1000 / 30); return keep ? document.getElementById('c').toDataURL('image/jpeg', 0.94).split(',')[1] : ''; }, i >= 0); if (i >= 0) writeFileSync(join(dir, `${String(i).padStart(4, '0')}.jpg`), Buffer.from(jpg, 'base64')); } console.log(name);
    }
    await page.close();
  }
} finally { await browser.close(); await server.close(); rmSync(cache, { recursive: true, force: true }); }
/* Then, in the folder of the film (four seconds each, soft changes, and the end runs into the beginning):
   ffmpeg -framerate 30 -i 1-rome/%04d.jpg … 4-woods/%04d.jpg, each scaled to 1280x720, [a][b]xfade=duration=0.5:offset=3.5, 7, 10.5, and Rome again at 14; trim=2:16; libx264 -preset veryslow -b:v 2150k in two passes, -movflags +faststart */
