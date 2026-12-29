"""The room of the trailer (trailer/room/room.py), seen for the website: from behind the treadmill, and from the side while the deck goes up. Nothing of the room is copied here: its script is read and run, with two small additions.
   blender -b -P public/tools/room.py -- job.json      made by tools/takes.mjs"""
import sys, os, json
here = os.path.dirname(os.path.abspath(__file__)); src = open(os.path.join(here, '../../trailer/room/room.py'), encoding='utf8').read(); cut = '# ---------- pictures ----------'; assert cut in src
extra = '''
# the deck can go up: everything that lies on it turns about its back end
DECK = [o for o in S.collection.objects if o.name.split('.')[0] in ('belt', 'deck', 'side rail', 'foot strip', 'rib', 'end cap', 'roller', 'hood', 'hood line')]; REST = [(o, o.matrix_world.copy()) for o in DECK]
bpy.context.view_layer.update(); REST = [(o, o.matrix_world.copy()) for o in DECK]
def raise_deck(percent):
    pivot = Vector((0, D0, BELT - .05)); turn = Matrix.Translation(pivot) @ Matrix.Rotation(math.atan(percent / 100), 4, 'X') @ Matrix.Translation(-pivot)
    for o, m in REST: o.matrix_world = turn @ m
if job.get('bare'):  # without the things that stand in the way of the side view
    for o in list(S.collection.objects):
        if o.name.split('.')[0] in ('leg', 'bar', 'washing', 'towel', 'cord', 'speck', 'box', 'box 2', 'tape', 'chair leg', 'seat', 'chair back', 'lamp foot', 'lamp pole', 'shade', 'curtain 1', 'curtain 2', 'curtain rail', 'radiator', 'radiator pipe', 'mat'): o.hide_render = True
'''
src = src.replace(cut, extra + cut).replace("fr = job['clock'][n]; go(n, fr);", "fr = job['clock'][n]; go(n, fr); raise_deck(fr.get('deck', 0));"); assert 'raise_deck(fr.get' in src
exec(compile(src, 'room.py', 'exec'), globals())
