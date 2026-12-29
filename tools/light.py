"""Makes the light files of the website out of what takes.mjs brought into data/website: python public/tools/light.py [skies dress run crew screens room]
   Pictures become avif and webp, moving pictures short silent loops whose end runs softly into their beginning, each with a still of its first moment."""
import os, sys, glob, json, subprocess
os.environ['OPENCV_IO_ENABLE_OPENEXR'] = '1'
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
here = os.path.dirname(os.path.abspath(__file__)); raw = os.path.join(here, '../../data/website'); site = os.path.join(here, '../site'); pics = os.path.join(site, 'pictures'); what = sys.argv[1:] or ['skies', 'dress', 'run', 'crew', 'screens', 'room']
def both(im, name, q=58, wq=76):
    im.save(os.path.join(pics, name + '.avif'), quality=q, speed=4); im.save(os.path.join(pics, name + '.webp'), quality=wq, method=6)
def fresh(src, name): f = os.path.join(pics, name + '.webp'); return not os.path.exists(f) or os.path.getmtime(f) < os.path.getmtime(src)
def each(list, f):
    with ThreadPoolExecutor(4) as p: [None for _ in p.map(f, list)]
def loop(frames, name, fps=30, w=1280, h=720, rate='1700k', soft=0.5, first=0):
    n = len(glob.glob(frames.replace('%04d', '*'))) if '%04d' in frames else None; src = ['-framerate', str(fps), '-i', frames] if n else ['-i', frames]
    long = (n / fps) if n else float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', frames], capture_output=True, text=True).stdout); end = long - soft
    g = f"[0]scale={w}:{h}:flags=lanczos:out_range=tv:out_color_matrix=bt709,format=yuv420p,split[a][b];[a]trim={soft},setpts=PTS-STARTPTS[a1];[b]trim=0:{soft},setpts=PTS-STARTPTS[b1];[a1][b1]xfade=duration={soft}:offset={end - soft},format=yuv420p[v]"
    out = os.path.join(site, 'loops', name + '.mp4'); os.makedirs(os.path.dirname(out), exist_ok=True); log = os.path.join(raw, name); c = ['-an', '-c:v', 'libx264', '-preset', 'veryslow', '-b:v', rate, '-maxrate', '3200k', '-bufsize', '5000k', '-profile:v', 'high', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-colorspace', 'bt709', '-passlogfile', log]
    for tail in (['-pass', '1', '-f', 'null', '-'], ['-pass', '2', '-movflags', '+faststart', out]): subprocess.run(['ffmpeg', '-y', '-v', 'error', *src, '-filter_complex', g, '-map', '[v]', *c, *tail], check=True)
    still = os.path.join(raw, name + '-first.png'); subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', out, '-frames:v', '1', still], check=True); im = Image.open(still).convert('RGB')
    both(im, f'loop-{name}', 60); told = os.path.join(raw, 'run', name + '.json')
    if os.path.exists(told): a = json.load(open(told)); k = round(soft * fps / 3); json.dump(a[k:], open(os.path.join(site, 'loops', name + '.json'), 'w'))
    print(name, os.path.getsize(out) // 1024, 'KB', round(end, 1), 's')
if 'skies' in what:
    def one(f):
        n = 'view-' + os.path.basename(f)[:-4]
        if not fresh(f, n + '-1440'): return
        im = Image.open(f).convert('RGB'); both(im.resize((1440, 810), Image.LANCZOS), n + '-1440', 54, 72); both(im.resize((720, 405), Image.LANCZOS), n + '-720', 56, 74)
    each(glob.glob(raw + '/skies/*.png'), one)
if 'dress' in what:
    def one(f):
        n = 'dress-' + os.path.basename(f)[:-4]
        if fresh(f, n): both(Image.open(f).convert('RGB').resize((520, 860), Image.LANCZOS), n, 60, 78)
    each(glob.glob(raw + '/dress/*.png'), one)
if 'run' in what:
    for d in glob.glob(raw + '/run/*/'): loop(d + '%04d.jpg', os.path.basename(os.path.normpath(d)))
if 'crew' in what: loop(raw + '/crew/crew.mp4', 'crew', rate='1300k')
if 'screens' in what:
    used = json.load(open(os.path.join(here, '../pages/data/screens.json'), encoding='utf8'))  # only pages that stand on the website
    for f in glob.glob(raw + '/screens/*.png'):
        if os.path.basename(f)[:-4].split('-1600x900')[0] not in used: continue
        im = Image.open(f).convert('RGB'); n = os.path.basename(f)[:-4].split('-1600x900')[0]; im = im if im.width <= 1600 else im.resize((1600, round(im.height * 1600 / im.width)), Image.LANCZOS); both(im, 'screen-' + n, 60, 78)
if 'room' in what:
    import cv2, numpy as np
    def light(n, gain, sky=None):  # from measured light to a picture; `sky`: what stands in the window
        a = cv2.imread(f'{raw}/room/room-{n:04d}.exr', cv2.IMREAD_UNCHANGED).astype(np.float32); al = a[..., 3:4]; c = np.where(al > 1e-4, a[..., :3] / np.maximum(al, 1e-4), 0)[..., ::-1] * gain; c = c * (1 + c / 3.2) / (1 + c); c = np.where(c <= .0031308, c * 12.92, 1.055 * np.power(np.maximum(c, 1e-6), 1 / 2.4) - .055)
        if sky is not None: c = c * al + np.array(sky) * (1 - al); return Image.fromarray((np.clip(c, 0, 1) * 255).astype(np.uint8))
        a = (np.clip(np.concatenate([c, al], 2), 0, 1) * 255).astype(np.uint8); m = np.zeros(a.shape[:2], bool); x = a.shape[1]; k = (.31, .69) if a.shape[1] > a.shape[0] * 1.5 else (.12, .88) if a.shape[1] < a.shape[0] else (0, 1); m[:, int(x * k[0]):int(x * k[1])] = True; a[~m] = 0; return Image.fromarray(a, 'RGBA')  # only the treadmill
    for shape, n in (('wide', 0), ('tall', 2)): both(light(n, 2.7, (.90, .93, .95)), f'room-{shape}', 60, 80); both(light(n + 1, .62), f'mill-{shape}', 62, 82)
    deck = [light(n, 1.35) for n in range(4, 17)]; w, h = deck[0].size; w2, h2 = 720, round(720 * h / w); s = Image.new('RGBA', (w2 * 4, h2 * 4))
    for i, d in enumerate(deck): s.paste(d.resize((w2, h2), Image.LANCZOS), (i % 4 * w2, i // 4 * h2))
    both(s, 'deck', 58, 78); both(deck[6].resize((w2, h2), Image.LANCZOS), 'deck-still', 60, 80)
# small pictures for the buttons
game = os.path.join(here, '../../game/src'); choose = json.load(open(os.path.join(here, '../pages/data/dress.json'), encoding='utf8'))
for f in glob.glob(game + '/ui/skies/*.webp'): Image.open(f).convert('RGB').resize((96, 96), Image.LANCZOS).save(os.path.join(pics, 'sky-' + os.path.basename(f)), quality=82)
def tint(im, c): r, g, b, a = im.split(); return Image.merge('RGBA', [x.point(lambda v, k=k: int(v * k / 245) if v * k < 245 * 255 else 255) for x, k in zip((r, g, b), c)] + [a])  # the shirt everybody starts with is orange
for kind, own in (('shirt', 'own-tee'), ('shoes', 'own-shoes')):
    for i in choose['shirts' if kind == 'shirt' else 'shoes']:
        im = Image.open(f"{game}/creator/pictures/{own if i[0] == 'none' else i[0]}.webp").convert('RGBA'); im = tint(im, (240, 124, 44)) if i[0] == 'none' and kind == 'shirt' else im; bg = Image.new('RGBA', im.size, '#17352f'); bg.alpha_composite(im); bg.convert('RGB').resize((160, 160), Image.LANCZOS).save(os.path.join(pics, f'thing-{kind}-{i[0]}.webp'), quality=82)
for i in choose['people']:
    f = f'{raw}/dress/{i[0]}-none-none.png'
    if os.path.exists(f): import numpy as np; im = Image.open(f).convert('RGB'); px = np.asarray(im).astype(int); on = np.abs(px - px[4, 4]).sum(2) > 60; top = int(np.argmax(on.sum(1) > 4)); s = int(im.width * .27); mid = int(np.median(np.nonzero(on[top + s // 4:top + s // 2])[1])); box = im.crop((mid - s // 2, top - s // 8, mid - s // 2 + s, top - s // 8 + s)); box.resize((160, 160), Image.LANCZOS).save(os.path.join(pics, f'thing-who-{i[0]}.webp'), quality=84)  # the head, wherever it is
print('light files made')
