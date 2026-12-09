# Ferrari 288 GTO: align the OBJ (groups as objects, see tools/inspect.py), give every part a game material role,
# the upscaled textures (tools/textures.py), a 2048 paint shading bake, the pop-up headlamp pods shut (day body) and
# raised (night body), one rim. Run:  blender -b -t 4 --python tools/prepare.py
import bpy, bmesh, json, math, os, pathlib
import numpy as np
from mathutils import Matrix, Vector

R = pathlib.Path('/home/dylan/Projects/Ferrari-288-GTO')
TEX = R / 'textures'
WHEELBASE = 2.450
bpy.ops.wm.open_mainfile(filepath=str(R / 'work/imported.blend'))
sc = bpy.context.scene
bpy.context.window.scene = sc
ob = lambda n: bpy.data.objects[n]

def bbox(objs):
    p = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
    return Vector([min(v[i] for v in p) for i in range(3)]), Vector([max(v[i] for v in p) for i in range(3)])

# ------------------------------------------------------------------ transform: metres, nose to -Y, origin on the ground
tyres = {n: bbox([ob(f'Wheeltire{n}')]) for n in range(1, 5)}
hub = {n: (lo + hi) / 2 for n, (lo, hi) in tyres.items()}
fy = (hub[1].y + hub[2].y) / 2; ry = (hub[3].y + hub[4].y) / 2
cx = sum(h.x for h in hub.values()) / 4
ground = min(lo.z for lo, hi in tyres.values())
scale = WHEELBASE / abs(fy - ry)
T = Matrix.Scale(scale, 4) @ Matrix.Rotation(math.pi, 4, 'Z') @ Matrix.Translation((-cx, -(fy + ry) / 2, -ground))
tyre_r = (tyres[1][1].z - tyres[1][0].z) / 2 * scale
track_f = abs(hub[1].x - hub[2].x) * scale; track_r = abs(hub[3].x - hub[4].x) * scale
hub_z = (sum(h.z for h in hub.values()) / 4 - ground) * scale
for n in [f'Wheeltire{k}' for k in range(1, 5)] + [f'Wheelrim{k}' for k in (2, 3, 4)] + [f'Wheelinnerrim{k}' for k in (2, 3, 4)]:
    bpy.data.objects.remove(ob(n), do_unlink=True)
for o in list(sc.objects):
    if o.type != 'MESH' or not len(o.data.polygons):
        bpy.data.objects.remove(o, do_unlink=True); continue
    o.data.transform(T @ o.matrix_world); o.matrix_world = Matrix.Identity(4)
bpy.context.view_layer.update()

# ------------------------------------------------------------------- materials
def img(f):
    im = bpy.data.images.get(f)
    return im or bpy.data.images.load(str(TEX / f))

# name: (texture or None, base colour (linear RGBA), alpha: None | 'CLIP' | 'TEX' | 'CONST', metallic, roughness)
LOOK = {
    'paint_body':         (None, (0.42, 0.01, 0.01, 1), None, 0.0, 0.25),
    'paint_pod':          (None, (0.42, 0.01, 0.01, 1), None, 0.0, 0.25),
    'trim_black':         (None, (0.012, 0.012, 0.012, 1), None, 0.0, 0.6),
    'trim_black_satin':   (None, (0.02, 0.02, 0.02, 1), None, 0.0, 0.8),
    'trim_grey':          (None, (0.30, 0.30, 0.31, 1), None, 0.3, 0.45),
    'trim_yellow':        (None, (0.8, 0.6, 0.0, 1), None, 0.0, 0.4),
    'trim_decals':        ('gto_decals.png', (1, 1, 1, 1), 'CLIP', 0.0, 0.4),
    'trim_gauges':        ('gto_gauges.png', (1, 1, 1, 1), 'CLIP', 0.0, 0.4),
    'trim_seat':          ('gto_seat.png', (1, 1, 1, 1), None, 0.0, 0.8),
    'trim_badge':         ('gto_badge.png', (1, 1, 1, 1), None, 0.0, 0.3),
    'trim_reflector':     ('gto_lamps_a.png', (1, 1, 1, 1), 'CLIP', 0.4, 0.2),
    'metal_exhaust':      (None, (0.12, 0.12, 0.13, 1), None, 0.8, 0.35),
    'metal_rim':          (None, (0.16, 0.165, 0.19, 1), None, 0.5, 0.35),
    'head_lamp':          ('gto_lamps_b.png', (1, 1, 1, 1), None, 0.0, 0.2),
    'head_lamp_grille':   ('gto_lamps_b.png', (1, 1, 1, 1), None, 0.0, 0.2),
    'brake_tail_lamp':    ('gto_lamps_b.png', (1, 1, 1, 1), None, 0.0, 0.2),
    'brake_tail_lens':    ('gto_lens_tail.png', (1, 1, 1, 1), 'TEX', 0.0, 0.1),
    'window_lens_head':   ('gto_lens_head.png', (1, 1, 1, 1), 'TEX', 0.0, 0.05),
    'window_lens_grille': ('gto_lens_grille.png', (1, 1, 1, 1), 'TEX', 0.0, 0.05),
    'window_glass':       (None, (0.01, 0.008, 0.022, 0.40), 'CONST', 0.0, 0.05),
    'window_screen':      (None, (0.01, 0.008, 0.022, 0.30), 'CONST', 0.0, 0.05),
    'window_clear':       (None, (0.37, 0.37, 0.38, 0.10), 'CONST', 0.0, 0.05),
}
SEE_THROUGH = {k for k, v in LOOK.items() if v[2] in ('TEX', 'CONST')}

def new_name(obj, mat):
    pod = obj.startswith('Gto84headlightframe')
    m = mat.replace('Mtl', '').replace('Gto84', '')
    if obj.startswith('Wheel'):
        return 'metal_rim'
    return {
        'headlightframer0031': 'paint_pod' if pod else 'paint_body',
        'steer0081': 'trim_black', 'body0121': 'trim_black', 'steer0111': 'trim_black_satin',
        'headlightframer0011': 'trim_grey', 'steer0071': 'trim_yellow',
        'doorr0041': 'trim_decals', 'body0011': 'trim_gauges', 'seatl0021': 'trim_seat', 'steer1': 'trim_badge',
        'headlightframer0021': 'trim_reflector', 'fenderr1': 'metal_exhaust',
        'nosecone0041': 'brake_tail_lamp' if 'taillight' in obj else 'head_lamp',
        'nosecone0071': 'head_lamp_grille', 'nosecone0081': 'window_lens_grille', 'taillightr0041': 'brake_tail_lens',
        'headlightframer1': 'window_lens_head', 'doorglassr1': 'window_glass', 'windshield1': 'window_screen',
        'body0151': 'window_clear',
    }[m]

def build_material(name):
    m = bpy.data.materials.get(name)
    if m:
        return m
    f, base, alpha, metal, rough = LOOK[name]
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); bs = nt.nodes.new('ShaderNodeBsdfPrincipled')
    nt.links.new(bs.outputs[0], out.inputs['Surface'])
    bs.inputs['Base Color'].default_value = base
    bs.inputs['Metallic'].default_value = metal; bs.inputs['Roughness'].default_value = rough
    if f:
        tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = img(f)
        nt.links.new(tex.outputs['Color'], bs.inputs['Base Color'])
        if alpha == 'CLIP':  # glTF MASK, cutoff 0.5
            rnd = nt.nodes.new('ShaderNodeMath'); rnd.operation = 'ROUND'
            nt.links.new(tex.outputs['Alpha'], rnd.inputs[0]); nt.links.new(rnd.outputs[0], bs.inputs['Alpha'])
        elif alpha == 'TEX':  # glTF BLEND from the texture
            nt.links.new(tex.outputs['Alpha'], bs.inputs['Alpha']); m.surface_render_method = 'BLENDED'
    elif alpha == 'CONST':
        bs.inputs['Alpha'].default_value = base[3]; m.surface_render_method = 'BLENDED'
    return m

for o in sc.objects:
    names = [new_name(o.name, s.name) for s in o.data.materials]
    o.data.materials.clear()
    for n in names:
        o.data.materials.append(build_material(n))
    o['role'] = names[0]

# ------------------------------------------------------------------- group into a few objects
def join(objs, name):
    for x in sc.objects:
        x.select_set(False)
    for x in objs:
        x.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    if len(objs) > 1:
        bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active; o.name = name; o.data.name = name
    return o

def kind(o):
    r = o['role']
    return 'glass' if r in SEE_THROUGH else 'paint' if r.startswith('paint') else 'rest'

groups = {}
for o in list(sc.objects):
    if o.name.startswith('Wheel'):
        part = 'rim'
    elif o.name.startswith('Gto84headlightframe'):
        part = 'pod_' + ('l' if o.name[19] == 'l' else 'r') + '_' + kind(o)
    else:
        part = 'shell_' + kind(o)
    groups.setdefault(part, []).append(o)
parts = {k: join(v, k) for k, v in groups.items()}

# ------------------------------------------------------------------- the rim (left front), 1 = rim radius, face on x = 0
rim = parts.pop('rim')
lo, hi = bbox([rim])
cy, cz = (lo.y + hi.y) / 2, (lo.z + hi.z) / 2
rad = max(math.hypot(v.co.y - cy, v.co.z - cz) for v in rim.data.vertices)
xface = hi.x
rim.data.transform(Matrix.Scale(1 / rad, 4) @ Matrix.Translation((-xface, -cy, -cz)))
rim_scene = bpy.data.scenes.new('288 GTO rim'); rim_scene.collection.objects.link(rim); sc.collection.objects.unlink(rim)
rim.name = rim.data.name = 'gto_288_rim'
rim_radius_m = rad

# ------------------------------------------------------------------- pods: raised copies about their hinges
pods_up = {}
for side in 'lr':
    pod = [parts[k] for k in parts if k.startswith(f'pod_{side}_')]
    lens = parts[f'pod_{side}_glass']
    P = np.array([lens.matrix_world @ v.co for v in lens.data.vertices])
    _, _, vt = np.linalg.svd(P - P.mean(0)); n = vt[2]
    if n[1] > 0:
        n = -n  # outwards: forwards (-Y), and down while shut
    ang = math.atan2(-n[2], -n[1])
    allp = np.array([o.matrix_world @ v.co for o in pod for v in o.data.vertices])
    top = allp[:, 2].max(); near = allp[allp[:, 2] > top - 0.06 * scale]
    hinge = Vector((0, near[:, 1].max(), top))  # the pod's top rear edge
    Rm = Matrix.Translation(hinge) @ Matrix.Rotation(-ang, 4, 'X') @ Matrix.Translation(-hinge)
    print('POD', side, 'shut lens normal', n.round(3), 'raise deg', round(math.degrees(ang), 1), 'hinge', hinge[:])
    for o in pod:
        c = o.copy(); sc.collection.objects.link(c)  # shares its mesh: one UV layout, one bake
        c.matrix_world = Rm @ o.matrix_world; c.name = o.name.replace('pod_', 'podup_')
        pods_up[c.name] = c
bpy.context.view_layer.update()
up_lens = pods_up['podup_l_glass']
nn = sum(((up_lens.matrix_world.to_3x3() @ p.normal) * p.area for p in up_lens.data.polygons), Vector())
print('raised lens faces', (nn.normalized())[:])

# ------------------------------------------------------------------- paint UVs and AO bakes
def uv_pack(objs, angle=60):
    for x in sc.objects:
        x.select_set(False)
    for o in objs:
        while o.data.uv_layers:
            o.data.uv_layers.remove(o.data.uv_layers[0])
        o.data.uv_layers.new(name='uv'); o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=0.003, area_weight=0.0, correct_aspect=True, scale_to_bounds=False)
    bpy.ops.uv.pack_islands(rotate=True, margin=0.003)
    bpy.ops.object.mode_set(mode='OBJECT')

uv_pack([parts['shell_paint']])
uv_pack([parts['pod_l_paint'], parts['pod_r_paint']])

sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.render.threads_mode = 'FIXED'; sc.render.threads = 4
sc.world = bpy.data.worlds.new('bake world'); sc.world.use_nodes = True
sc.world.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1)
sc.world.light_settings.distance = 0.30
sc.cycles.samples = 64

def bake(matname, size, targets, hidden, out):
    pm = bpy.data.materials[matname]; nt = pm.node_tree
    ao_img = bpy.data.images.new(out + '_ao', size, size, alpha=False, float_buffer=True)
    ao_img.colorspace_settings.name = 'Non-Color'
    tgt = nt.nodes.new('ShaderNodeTexImage'); tgt.image = ao_img; nt.nodes.active = tgt
    for o in sc.objects:
        o.hide_render = o in hidden or kind_of(o) == 'glass'
        o.select_set(o in targets)
    bpy.context.view_layer.objects.active = targets[0]
    bpy.ops.object.bake(type='AO', margin=8, use_clear=True)
    ao = np.array(ao_img.pixels[:], np.float32).reshape(size, size, 4)[..., 0]
    shade = np.clip(0.30 + 0.70 * np.power(np.clip(ao, 0, 1), 1.6), 0, 1)
    srgb = np.where(shade <= 0.0031308, shade * 12.92, 1.055 * np.power(shade, 1 / 2.4) - 0.055)
    pt = bpy.data.images.new(out, size, size, alpha=False)
    px = np.ones((size, size, 4), np.float32); px[..., 0] = px[..., 1] = px[..., 2] = srgb
    pt.pixels.foreach_set(px.ravel()); pt.filepath_raw = str(TEX / (out + '.png')); pt.file_format = 'PNG'; pt.save()
    nt.nodes.remove(tgt); bpy.data.images.remove(ao_img)
    tex = nt.nodes.new('ShaderNodeTexImage'); tex.image = pt
    nt.links.new(tex.outputs['Color'], nt.nodes['Principled BSDF'].inputs['Base Color'])

kind_of = lambda o: o.name.split('_')[-1]
pods_down = [parts[k] for k in parts if k.startswith('pod_')]
bake('paint_body', 2048, [parts['shell_paint']], set(pods_down) | set(pods_up.values()), 'gto_paint')
bake('paint_pod', 1024, [pods_up['podup_l_paint'], pods_up['podup_r_paint']], set(pods_down), 'gto_paint_pod')
for o in sc.objects:
    o.hide_render = False

# ------------------------------------------------------------------- export: day body (pods shut), night body (raised), rim
for im in bpy.data.images:
    if im.users and im.source in ('FILE', 'GENERATED'):
        im.file_format = 'PNG'
        if not im.packed_file:
            im.pack()
shell = [parts[k] for k in parts if k.startswith('shell_')]
def export(objs, path, scene=sc):
    bpy.context.window.scene = scene
    for x in scene.objects:
        x.select_set(x in objs)
    bpy.ops.export_scene.gltf(filepath=str(R / 'work' / path), export_format='GLB', export_yup=True, use_selection=True,
                              use_active_scene=True, export_apply=True, export_image_format='AUTO')
export(shell + pods_down, 'gto_288.glb')
export(shell + list(pods_up.values()), 'gto_288_night.glb')
export([rim], 'gto_288_rim.glb', rim_scene)
bpy.context.window.scene = sc
bpy.ops.wm.save_as_mainfile(filepath=str(R / 'Ferrari_288_GTO.blend'), compress=True)

blo, bhi = bbox(shell + pods_down)
info = dict(scale=scale, wheelbase_m=WHEELBASE, hub_z=hub_z, tyre_radius_m=tyre_r, rim_radius_m=rim_radius_m,
            body_bounds=[blo[:], bhi[:]], track_front=track_f, track_rear=track_r,
            tris=sum(len(p.vertices) - 2 for o in shell + pods_down for p in o.data.polygons),
            rim_tris=sum(len(p.vertices) - 2 for p in rim.data.polygons),
            materials=sorted({m.name for o in shell + pods_down for m in o.data.materials}))
(R / 'work/conversion.json').write_text(json.dumps(info, indent=1))
os._exit(0)
