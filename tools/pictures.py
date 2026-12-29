"""Makes the website's light pictures: every picture as avif and webp, 1600 and 800 wide. Needs the game beside this folder.
   python public/tools/pictures.py [folder with new png stills]      Only what has changed is made again."""
import json, os, sys, glob
from concurrent.futures import ThreadPoolExecutor
from PIL import Image
here = os.path.dirname(os.path.abspath(__file__)); out = os.path.join(here, '../site/pictures'); places = os.path.join(here, '../../game/src/places')
want = json.load(open(os.path.join(here, '../pages/data/alt.json'), encoding='utf8')); jobs = []
for name in want:
    place, shot = name.split('-', 1); a = os.path.join(places, place, 'pictures', shot + '.webp'); b = os.path.join(sys.argv[1], name + '.png') if len(sys.argv) > 1 else ''
    src = b if b and os.path.exists(b) else a
    if not os.path.exists(src):
        if not os.path.exists(os.path.join(out, name + '-1600.webp')): print('MISSING', name)
        continue
    jobs.append((name, src))
def make(j):
    name, src = j; im = None
    for w in (1600, 800):
        for kind, opt in (('avif', dict(quality=60 if w == 1600 else 58, speed=4)), ('webp', dict(quality=74, method=6))):
            to = os.path.join(out, f'{name}-{w}.{kind}')
            if os.path.exists(to) and os.path.getmtime(to) > os.path.getmtime(src): continue
            im = im or Image.open(src).convert('RGB'); im.resize((w, w * 9 // 16), Image.LANCZOS).save(to, **opt)
with ThreadPoolExecutor(4) as p: list(p.map(make, jobs))
if not os.path.exists(os.path.join(out, 'share.jpg')) and len(sys.argv) > 1:
    im = Image.open(os.path.join(sys.argv[1], 'rome-forum-run.png')).convert('RGB'); w = im.width; h = w * 630 // 1200; top = (im.height - h) // 2; im.crop((0, top, w, top + h)).resize((1200, 630), Image.LANCZOS).save(os.path.join(out, 'share.jpg'), quality=82)
for k in ('1600.avif', '800.avif', '1600.webp', '800.webp'):
    s = [os.path.getsize(f) for f in glob.glob(os.path.join(out, '*' + k))]; print(k, len(s), 'files, largest', max(s) // 1024, 'KB, together', sum(s) // 1024, 'KB')
