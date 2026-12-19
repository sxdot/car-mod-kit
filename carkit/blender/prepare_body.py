# carkit prepare (Blender): work/imported.blend -> work/<model>.glb (day body), work/<model>_night.glb (when [night]
# raises parts), work/<model>_rim.glb, work/conversion.json, driven entirely by car.toml (resolved to work/spec.json).
#   - turns the car to the games' frame (nose to -Y in Blender = +Z in glTF), scales it by the real wheelbase, puts the
#     origin on the ground at mid-wheelbase;
#   - removes the four wheels and cuts the front-left rim out into the rim frame (1 = rim radius, outer face on x = 0);
#   - renames every material by the [[materials]] rules (first match on "object/material"), with optional overrides;
#   - re-encodes every texture as PNG at most [source] max_texture px;
#   - bakes ambient occlusion into a paint texture for paint materials that have no texture of their own;
#   - leaves one UV set per mesh.
# Run by carkit.py: blender -b --factory-startup -t 4 --python prepare_body.py -- work/spec.json
import bpy, bmesh, json, math, os, pathlib, re, sys
sys.stdout.reconfigure(errors="replace"); sys.stderr.reconfigure(errors="replace")   # a Windows log file takes only its code page
import numpy as np
from mathutils import Matrix, Vector

spec = json.loads(pathlib.Path(sys.argv[sys.argv.index('--') + 1]).read_text(encoding='utf-8'))
P, S = spec['project'], spec['source']
R = pathlib.Path(P['dir']); W = R / 'work'; TEX = R / 'textures'; TEX.mkdir(exist_ok=True)
MODEL = P['model']
parts = S.get('parts', {})
rx = lambda key: re.compile(parts[key], re.I) if parts.get(key) else None
RE_TYRE, RE_WHEEL, RE_RIM, RE_DEL = rx('tyres'), rx('wheels'), rx('rim'), rx('delete')
problems = []

bpy.ops.wm.open_mainfile(filepath=str(W / 'imported.blend'))
sc = bpy.context.scene
bpy.context.window.scene = sc

def gl(v):  # Blender (car facing -Y, Z up) -> glTF (X, Y up, car facing +Z)
    return [round(v[0], 4), round(v[2], 4), round(-v[1], 4)]

def bl(g):  # glTF -> Blender
    return Vector((g[0], -g[2], g[1]))

# ------------------------------------------------------------------ flatten: world transforms into the meshes
for o in list(sc.objects):
    if o.type == 'MESH' and o.data.polygons and not (RE_DEL and RE_DEL.search(o.name)):
        o['src'] = o.name
for o in list(sc.objects):
    if 'src' not in o.keys():
        continue
    mw = o.matrix_world.copy()
    if o.data.users > 1:
        o.data = o.data.copy()
    o.parent = None
    o.data.transform(mw); o.matrix_world = Matrix.Identity(4)
for o in list(sc.objects):
    if 'src' not in o.keys():
        bpy.data.objects.remove(o, do_unlink=True)
bpy.context.view_layer.update()

# ------------------------------------------------------------------ orientation: up Z, nose to -Y
up = S.get('up', 'z').lower().lstrip('+')
UP = {'z': Matrix.Identity(4), 'y': Matrix.Rotation(math.pi / 2, 4, 'X'), '-y': Matrix.Rotation(-math.pi / 2, 4, 'X'),
      '-z': Matrix.Rotation(math.pi, 4, 'X'), 'x': Matrix.Rotation(-math.pi / 2, 4, 'Y'), '-x': Matrix.Rotation(math.pi / 2, 4, 'Y')}[up]
front = S['front'].lower()  # where the nose points after the up fix
FRONT = {'-y': 0, '+y': math.pi, 'y': math.pi, '+x': -math.pi / 2, 'x': -math.pi / 2, '-x': math.pi / 2}[front]
T0 = Matrix.Rotation(FRONT, 4, 'Z') @ UP
for o in sc.objects:
    o.data.transform(T0)
bpy.context.view_layer.update()

def pts(objs):
    a = [np.array([v.co[:] for v in o.data.vertices], np.float64) for o in objs if len(o.data.vertices)]
    return np.concatenate(a) if a else np.zeros((0, 3))

# ------------------------------------------------------------------ the four wheels from the tyres (or the wheels)
tyre_objs = [o for o in sc.objects if RE_TYRE and RE_TYRE.search(o['src'])] or [o for o in sc.objects if RE_WHEEL and RE_WHEEL.search(o['src'])]
if not tyre_objs:
    raise SystemExit('carkit prepare: no tyre or wheel objects matched [source.parts] tyres / wheels')
tp = pts(tyre_objs)
mid = (tp.min(0) + tp.max(0)) / 2
quad = {}
for name, sx, sy in (('fl', 1, -1), ('fr', -1, -1), ('rl', 1, 1), ('rr', -1, 1)):
    q = tp[((tp[:, 0] - mid[0]) * sx > 0) & ((tp[:, 1] - mid[1]) * sy > 0)]
    if not len(q):
        raise SystemExit(f'carkit prepare: no tyre points in the {name} quarter: check [source] front / up and the tyre regex')
    quad[name] = (q.min(0), q.max(0))
hub = {k: (lo + hi) / 2 for k, (lo, hi) in quad.items()}
fy = (hub['fl'][1] + hub['fr'][1]) / 2; ry = (hub['rl'][1] + hub['rr'][1]) / 2
cx = sum(h[0] for h in hub.values()) / 4
ground = tp[:, 2].min()
scale = S['wheelbase_m'] / abs(fy - ry)
T1 = Matrix.Scale(scale, 4) @ Matrix.Translation((-cx, -(fy + ry) / 2, -ground))
for o in sc.objects:
    o.data.transform(T1)
bpy.context.view_layer.update()
hub_m = {k: (T1 @ Vector(h)) for k, h in hub.items()}
tyre_r = {k: (hi[2] - lo[2]) / 2 * scale for k, (lo, hi) in quad.items()}
tyre_w = {k: (hi[0] - lo[0]) * scale for k, (lo, hi) in quad.items()}

# ------------------------------------------------------------------ the rim: the front-left one's geometry, in the rim frame
rim_src = [o for o in sc.objects if RE_RIM and RE_RIM.search(o['src'])]
rim = None
if rim_src:
    h = hub_m['fl']; rr = tyre_r['fl'] * 1.05
    copies = []
    for o in rim_src:
        c = o.copy(); c.data = o.data.copy(); sc.collection.objects.link(c)
        bm = bmesh.new(); bm.from_mesh(c.data)
        far = [v for v in bm.verts if (v.co.y - h.y) ** 2 + (v.co.z - h.z) ** 2 > rr * rr or v.co.x < 0]
        bmesh.ops.delete(bm, geom=far, context='VERTS'); bm.to_mesh(c.data); bm.free()
        if c.data.polygons:
            copies.append(c)
        else:
            bpy.data.objects.remove(c, do_unlink=True)
    if copies:
        for x in sc.objects:
            x.select_set(x in copies)
        bpy.context.view_layer.objects.active = copies[0]
        if len(copies) > 1:
            bpy.ops.object.join()
        rim = bpy.context.view_layer.objects.active
        rv = np.array([v.co[:] for v in rim.data.vertices])
        rad = float(np.sqrt((rv[:, 1] - h.y) ** 2 + (rv[:, 2] - h.z) ** 2).max())
        rim.data.transform(Matrix.Scale(1 / rad, 4) @ Matrix.Translation((-rv[:, 0].max(), -h.y, -h.z)))
        rim.name = rim.data.name = MODEL + '_rim'; rim['src'] = '__rim__'
        rim_radius_m = rad
if rim is None:
    problems.append('no rim cut out: [source.parts] rim matched nothing near the front-left hub')
    rim_radius_m = None

# drop the wheels from the body
for o in list(sc.objects):
    if o is rim:
        continue
    if (RE_WHEEL and RE_WHEEL.search(o['src'])) or (RE_TYRE and RE_TYRE.search(o['src'])) or (RE_RIM and RE_RIM.search(o['src'])):
        bpy.data.objects.remove(o, do_unlink=True)

# ------------------------------------------------------------------ materials
ORDER = [('paint', ('paint', 'body')), ('glass', ('glass', 'window')), ('chrome', ('chrome', 'metal')),
         ('brake/tail', ('brake', 'tail')), ('lamp', ('head', 'lamp', 'light'))]
def role(n):
    n = n.lower()
    return next((r for r, words in ORDER for w in words if w in n), 'plain')

rules = [dict(r, _re=re.compile(r['match'], re.I)) for r in spec.get('materials', [])]

def hexcol(h, a=1.0):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [a]

def principled(m):
    if not m.use_nodes:
        m.use_nodes = True
    nt = m.node_tree
    bs = next((n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if bs is None:
        col = m.diffuse_color[:]
        nt.nodes.clear()
        out = nt.nodes.new('ShaderNodeOutputMaterial'); bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
        nt.links.new(bs.outputs[0], out.inputs['Surface']); bs.inputs['Base Color'].default_value = col
    return bs

def base_tex(m):
    bs = principled(m); l = bs.inputs['Base Color'].links
    node = l[0].from_node if l else None
    while node is not None and node.type != 'TEX_IMAGE':  # through mix / multiply nodes
        ins = [i for i in node.inputs if i.links]
        node = ins[0].links[0].from_node if ins else None
    return node

made = {}  # (rule name, source material) -> material
used_names = {}
def material_for(obj_src, mat):
    key = f'{obj_src}/{mat.name if mat else "<none>"}'
    rule = next((r for r in rules if r['_re'].search(key)), None)
    if rule is None:
        problems.append(f'no [[materials]] rule matches "{key}"')
        return mat
    ident = (rule['name'], mat.name if mat else None)
    if ident in made:
        return made[ident]
    name = rule['name']
    n = used_names.get(name, 0); used_names[name] = n + 1
    if n:
        name = f'{name}_{n + 1}'  # another source material under the same rule: keep its own texture
    m = mat.copy() if mat else bpy.data.materials.new(name)
    m.name = name
    bs = principled(m); nt = m.node_tree
    if 'texture' in rule:
        im = bpy.data.images.load(str((R / rule['texture']).resolve()))
        for l in list(bs.inputs['Base Color'].links):
            nt.links.remove(l)
        t = nt.nodes.new('ShaderNodeTexImage'); t.image = im; nt.links.new(t.outputs['Color'], bs.inputs['Base Color'])
    if 'color' in rule:
        for l in list(bs.inputs['Base Color'].links):
            if rule.get('drop_texture', True) and 'texture' not in rule:
                nt.links.remove(l)
        bs.inputs['Base Color'].default_value = hexcol(rule['color'])
    if 'metallic' in rule:
        bs.inputs['Metallic'].default_value = rule['metallic']
    if 'roughness' in rule:
        bs.inputs['Roughness'].default_value = rule['roughness']
    a = rule.get('alpha')
    if a is not None:
        for l in list(bs.inputs['Alpha'].links):
            nt.links.remove(l)
        tex = base_tex(m)
        if a == 'opaque':
            bs.inputs['Alpha'].default_value = 1.0; m.surface_render_method = 'DITHERED'
        elif a == 'mask' and tex:
            rnd = nt.nodes.new('ShaderNodeMath'); rnd.operation = 'ROUND'
            nt.links.new(tex.outputs['Alpha'], rnd.inputs[0]); nt.links.new(rnd.outputs[0], bs.inputs['Alpha'])
            m.surface_render_method = 'DITHERED'
        elif a == 'texture' and tex:
            nt.links.new(tex.outputs['Alpha'], bs.inputs['Alpha']); m.surface_render_method = 'BLENDED'
        elif isinstance(a, (int, float)):
            bs.inputs['Alpha'].default_value = float(a); m.surface_render_method = 'BLENDED'
        else:
            problems.append(f'{name}: alpha "{a}" needs a texture')
    made[ident] = m
    return m

for o in list(sc.objects):
    if o is rim:
        src = 'rim'
    else:
        src = o['src']
    slots = list(o.data.materials) or [None]
    new = [material_for(src, s) for s in slots]
    if o.data.materials:
        # in place: materials.clear() sets every face back to the first slot (multi-material meshes lost the rest)
        for i, m in enumerate(new):
            o.data.materials[i] = m
    else:
        o.data.materials.append(new[0])

# ------------------------------------------------------------------ textures: PNG, at most max_texture px, packed
MAXT = int(S.get('max_texture', 2048))
def safe(n):
    return re.sub(r'[^A-Za-z0-9_-]+', '_', pathlib.Path(n).stem)[:60] or 'tex'
seen = set()
for m in [m for m in bpy.data.materials if m.users and m.use_nodes]:
    for node in m.node_tree.nodes:
        if node.type != 'TEX_IMAGE' or not node.image or node.image.name in seen:
            continue
        im = node.image
        w, h = im.size
        if not w or not h:
            problems.append(f'texture {im.name} has no pixels (missing file?)'); continue
        px = np.empty(w * h * 4, np.float32); im.pixels.foreach_get(px)
        new = bpy.data.images.new(safe(im.name), w, h, alpha=True)
        new.colorspace_settings.name = im.colorspace_settings.name
        new.pixels.foreach_set(px)
        if max(w, h) > MAXT:
            f = MAXT / max(w, h); new.scale(max(1, round(w * f)), max(1, round(h * f)))
        new.file_format = 'PNG'; new.filepath_raw = str(TEX / (new.name + '.png')); new.save(); new.pack()
        im.user_remap(new); seen.add(new.name)

# ------------------------------------------------------------------ split the body by material (for the bake and the night parts)
body = [o for o in sc.objects if o is not rim]
for x in sc.objects:
    x.select_set(x in body)
bpy.context.view_layer.objects.active = body[0]
bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
bpy.ops.mesh.separate(type='MATERIAL'); bpy.ops.object.mode_set(mode='OBJECT')
body = [o for o in sc.objects if o is not rim and o.data.polygons]
for o in sc.objects:  # one UV set
    while len(o.data.uv_layers) > 1:
        keep = o.data.uv_layers.active_index if o.data.uv_layers.active else 0
        o.data.uv_layers.remove(o.data.uv_layers[1 if keep == 0 else 0])

# ------------------------------------------------------------------ the night body's raised parts
night = spec.get('night', {})
raised = {}
for rot in night.get('rotate', []):
    r_ = re.compile(rot['objects'], re.I)
    hinge = bl(rot['hinge']); ax = {'x': 'X', 'y': 'Z', 'z': 'Y'}[rot.get('axis', 'x')]  # glTF axis -> Blender axis
    ang = math.radians(rot['degrees']) * (-1 if rot.get('axis', 'x') == 'z' else 1)
    M = Matrix.Translation(hinge) @ Matrix.Rotation(ang, 4, ax) @ Matrix.Translation(-hinge)
    hit = [o for o in body if r_.search(o['src']) and o.name not in raised]
    if not hit:
        problems.append(f'[[night.rotate]] objects "{rot["objects"]}" matched nothing')
    for o in hit:
        c = o.copy(); sc.collection.objects.link(c); c.matrix_world = M @ o.matrix_world; raised[o.name] = c
bpy.context.view_layer.update()

# ------------------------------------------------------------------ paint AO bake for untextured paint
BAKE = int(S.get('bake_paint_ao', 2048))
paint_objs = [o for o in body if any(m and role(m.name) == 'paint' and base_tex(m) is None for m in o.data.materials)]
if BAKE and paint_objs:
    for x in sc.objects:
        x.select_set(x in paint_objs)
    bpy.context.view_layer.objects.active = paint_objs[0]
    for o in paint_objs:
        while o.data.uv_layers:
            o.data.uv_layers.remove(o.data.uv_layers[0])
        o.data.uv_layers.new(name='uv')
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.003, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.pack_islands(rotate=True, margin=0.003)
    bpy.ops.object.mode_set(mode='OBJECT')
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.render.threads_mode = 'FIXED'; sc.render.threads = 4
    sc.world = bpy.data.worlds.new('bake world'); sc.world.use_nodes = True
    sc.world.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1)
    sc.world.light_settings.distance = 0.30; sc.cycles.samples = int(S.get('bake_samples', 64))
    ao_img = bpy.data.images.new('paint_ao', BAKE, BAKE, alpha=False, float_buffer=True); ao_img.colorspace_settings.name = 'Non-Color'
    pmats = {m for o in paint_objs for m in o.data.materials if m}
    nodes = {}
    for m in pmats:
        t = m.node_tree.nodes.new('ShaderNodeTexImage'); t.image = ao_img; m.node_tree.nodes.active = t; nodes[m] = t
    for o in sc.objects:
        o.hide_render = o in raised.values() or o is rim or any(m and m.surface_render_method == 'BLENDED' for m in o.data.materials)
        o.select_set(o in paint_objs)
    bpy.ops.object.bake(type='AO', margin=8, use_clear=True)
    ao = np.array(ao_img.pixels[:], np.float32).reshape(BAKE, BAKE, 4)[..., 0]
    shade = np.clip(0.30 + 0.70 * np.power(np.clip(ao, 0, 1), 1.6), 0, 1)
    srgb = np.where(shade <= 0.0031308, shade * 12.92, 1.055 * np.power(shade, 1 / 2.4) - 0.055)
    pt = bpy.data.images.new(MODEL + '_paint', BAKE, BAKE, alpha=False)
    px = np.ones((BAKE, BAKE, 4), np.float32); px[..., 0] = px[..., 1] = px[..., 2] = srgb
    pt.pixels.foreach_set(px.ravel()); pt.file_format = 'PNG'; pt.filepath_raw = str(TEX / (pt.name + '.png')); pt.save(); pt.pack()
    for m, t in nodes.items():
        t.image = pt
        bs = principled(m); bs.inputs['Base Color'].default_value = (1, 1, 1, 1)
        m.node_tree.links.new(t.outputs['Color'], bs.inputs['Base Color'])
    bpy.data.images.remove(ao_img)
    for o in sc.objects:
        o.hide_render = False

# ------------------------------------------------------------------ export
def export(objs, path):
    for x in sc.objects:
        x.select_set(x in objs)
    bpy.ops.export_scene.gltf(filepath=str(W / path), export_format='GLB', export_yup=True, use_selection=True,
                              export_apply=True, export_image_format='AUTO')
day = [o for o in body]
export(day, MODEL + '.glb')
night_file = None
if raised:
    export([raised.get(o.name, o) for o in day], MODEL + '_night.glb'); night_file = MODEL + '_night.glb'
if rim:
    export([rim], MODEL + '_rim.glb')
bpy.ops.wm.save_as_mainfile(filepath=str(W / (MODEL + '.blend')), compress=True)

bb = pts(day)
mats = sorted({m.name for o in day for m in o.data.materials if m})
info = dict(scale=scale, wheelbase_m=S['wheelbase_m'],
            hubs_gltf={k: gl(v) for k, v in hub_m.items()},
            tyre_radius_m={k: round(v, 4) for k, v in tyre_r.items()}, tyre_width_m={k: round(v, 4) for k, v in tyre_w.items()},
            rim_radius_m=rim_radius_m,
            track_front_m=round(abs(hub_m['fl'].x - hub_m['fr'].x), 4), track_rear_m=round(abs(hub_m['rl'].x - hub_m['rr'].x), 4),
            body_bounds_gltf=[gl(bb.min(0)), gl(bb.max(0))],
            length_m=round(float(np.ptp(bb[:, 1])), 4), width_m=round(float(np.ptp(bb[:, 0])), 4), height_m=round(float(bb[:, 2].max()), 4),
            tris=sum(len(p.vertices) - 2 for o in day for p in o.data.polygons),
            rim_tris=sum(len(p.vertices) - 2 for p in rim.data.polygons) if rim else 0,
            materials={m: role(m) for m in mats}, files=dict(day=MODEL + '.glb', night=night_file, rim=MODEL + '_rim.glb' if rim else None),
            problems=problems)
(W / 'conversion.json').write_text(json.dumps(info, indent=1), encoding='utf-8')
for p in problems:
    print('carkit prepare: PROBLEM', p)
print('carkit prepare: done', W / 'conversion.json')
os._exit(0)
