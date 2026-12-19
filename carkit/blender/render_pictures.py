# carkit pictures (Blender): render the converted car (day body, its own rims, plain tyres) for the dealer and maker
# pictures. Writes work/pictures/raw_studio.png (front three-quarters on a dark studio floor), raw_cutout.png (the same
# view, transparent, with its shadow) and raw_side.png (low side view, for the maker backdrop). carkit.py makes the
# game-sized pictures from them.
# Run by carkit.py: blender -b --factory-startup -t 4 --python render_pictures.py -- work/spec.json
import bpy, json, math, os, pathlib, sys
sys.stdout.reconfigure(errors="replace"); sys.stderr.reconfigure(errors="replace")   # a Windows log file takes only its code page
from mathutils import Vector

spec = json.loads(pathlib.Path(sys.argv[sys.argv.index('--') + 1]).read_text(encoding='utf-8'))
P = spec['project']; PIC = spec.get('pictures', {})
R = pathlib.Path(P['dir']); W = R / 'work'; O = W / 'pictures'; O.mkdir(exist_ok=True)
conv = json.loads((W / 'conversion.json').read_text(encoding='utf-8'))
MODEL = P['model']

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene

def gl2bl(g):
    return Vector((g[0], -g[2], g[1]))

def srgb_lin(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c] + [1.0]

def imp(path):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    return [o for o in bpy.data.objects if o not in before]

car = imp(W / conv['files']['day'])
paint = srgb_lin(PIC.get('paint') or next(iter(spec.get('paints', {}).values()), '#B0B4B8'))
for m in {s.material for o in car if o.type == 'MESH' for s in o.material_slots if s.material}:
    n = m.name.lower()
    if not ('paint' in n or 'body' in n) or not m.use_nodes:
        continue
    nt = m.node_tree
    bs = next((x for x in nt.nodes if x.type == 'BSDF_PRINCIPLED'), None)
    if not bs:
        continue
    link = bs.inputs['Base Color'].links
    if link:  # the paint texture times the chosen colour, as the games draw it
        mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
        mix.inputs['Factor'].default_value = 1.0
        nt.links.new(link[0].from_socket, mix.inputs['A']); mix.inputs['B'].default_value = paint
        nt.links.new(mix.outputs['Result'], bs.inputs['Base Color'])
    else:
        bs.inputs['Base Color'].default_value = paint
    bs.inputs['Coat Weight'].default_value = 0.6; bs.inputs['Roughness'].default_value = 0.25

# wheels: the mod's rim at each hub, inside a plain tyre
rubber = bpy.data.materials.new('tyre'); rubber.use_nodes = True
rb = rubber.node_tree.nodes['Principled BSDF']; rb.inputs['Base Color'].default_value = (0.02, 0.02, 0.02, 1); rb.inputs['Roughness'].default_value = 0.8
rim_r = conv.get('rim_radius_m')
wheels = []
for k, g in conv['hubs_gltf'].items():
    hub = gl2bl(g); tr = conv['tyre_radius_m'][k]; tw = conv['tyre_width_m'][k]
    left = hub.x > 0
    rr = (rim_r.get(k) if isinstance(rim_r, dict) else rim_r) or tr * 0.65  # one radius, or one per wheel
    if conv['files'].get('rim'):
        objs = imp(W / conv['files']['rim'])
        root = [o for o in objs if o.parent is None]
        for o in root:
            o.scale = (rr if left else -rr, rr, rr)
            o.location = hub + Vector(((tw / 2 * 0.92) * (1 if left else -1), 0, 0))
        wheels += objs
    bpy.ops.mesh.primitive_torus_add(major_radius=(tr + rr) / 2, minor_radius=(tr - rr) / 2, major_segments=64, minor_segments=16)
    t = bpy.context.active_object; t.rotation_euler = (0, math.pi / 2, 0)
    t.scale = (1, 1, (tw / 2) / ((tr - rr) / 2)); t.location = hub; t.data.materials.append(rubber)
    bpy.ops.object.shade_smooth(); wheels.append(t)
bpy.context.view_layer.update()

meshes = [o for o in car + wheels if o.type == 'MESH']
corners = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
lo = Vector([min(c[i] for c in corners) for i in range(3)]); hi = Vector([max(c[i] for c in corners) for i in range(3)])
centre = (lo + hi) / 2

# studio: dark floor, dark world, three area lights
bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, 0)); floor = bpy.context.active_object
fm = bpy.data.materials.new('floor'); fm.use_nodes = True
fb = fm.node_tree.nodes['Principled BSDF']; fb.inputs['Base Color'].default_value = srgb_lin(PIC.get('floor', '#0c0d10'))
fb.inputs['Roughness'].default_value = 0.85; fb.inputs['IOR'].default_value = 1.2; floor.data.materials.append(fm)
sc.world = bpy.data.worlds.new('studio'); sc.world.use_nodes = True
bg = sc.world.node_tree.nodes['Background']; bg.inputs[0].default_value = srgb_lin(PIC.get('backdrop', '#0b0c10')); bg.inputs[1].default_value = 1.0
L = max(hi - lo)
for name, loc, power, size in (('key', (L * 0.5, -L * 0.6, L * 1.4), 1600, L * 0.6), ('fill', (-L * 1.2, -L * 0.4, L * 0.6), 700, L),
                               ('rim', (0, L * 1.3, L * 0.9), 1500, L * 0.6), ('top', (0, 0, L * 1.2), 350, L * 0.5)):
    ld = bpy.data.lights.new(name, 'AREA'); ld.energy = power * L * L / 16; ld.size = size
    lo_ = bpy.data.objects.new(name, ld); sc.collection.objects.link(lo_); lo_.location = loc
    lo_.rotation_euler = (centre - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()

cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 50; cam.data.clip_end = 500
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = int(PIC.get('samples', 24)); sc.cycles.use_denoising = True
sc.render.threads_mode = 'FIXED'; sc.render.threads = 4
sc.view_settings.view_transform = 'Standard'; sc.view_settings.look = 'None'

def shoot(name, az_deg, el_deg, w, h, margin, transparent):
    sc.render.resolution_x, sc.render.resolution_y = w, h
    sc.render.film_transparent = transparent; floor.is_shadow_catcher = transparent
    az, el = math.radians(az_deg), math.radians(el_deg)
    d = Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)))  # 0 = straight at the nose
    cam.location = centre + d * L * 3
    cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.view_layer.update()
    flat = [x for c in corners for x in c]
    loc, _ = cam.camera_fit_coords(bpy.context.evaluated_depsgraph_get(), flat)
    cam.location = centre + (Vector(loc) - centre) * margin
    sc.render.filepath = str(O / f'raw_{name}.png'); bpy.ops.render.render(write_still=True)

az = float(PIC.get('yaw', 35))
shoot('studio', az, 9, 1280, 896, 1.18, False)
shoot('cutout', az, 9, 960, 640, 1.08, True)
shoot('side', 90, 3, 1280, 896, 1.6, False)
print('carkit pictures: rendered', O)
os._exit(0)
