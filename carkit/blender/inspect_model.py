# carkit inspect (Blender): import the source model, list its objects, materials and textures, render four views
# so the front can be told, and save work/imported.blend for prepare_body.py.
# Run by carkit.py: blender -b --factory-startup -t 4 --python inspect_model.py -- work/spec.json
import bpy, json, math, os, pathlib, sys
sys.stdout.reconfigure(errors="replace"); sys.stderr.reconfigure(errors="replace")   # a Windows log file takes only its code page
from mathutils import Vector

spec = json.loads(pathlib.Path(sys.argv[sys.argv.index('--') + 1]).read_text(encoding='utf-8'))
R = pathlib.Path(spec['project']['dir']); W = R / 'work'; W.mkdir(exist_ok=True)
src = R / spec['source']['file']
ext = src.suffix.lower()

bpy.ops.wm.read_factory_settings(use_empty=True)
if ext in ('.glb', '.gltf'):
    bpy.ops.import_scene.gltf(filepath=str(src))
elif ext == '.fbx':
    bpy.ops.import_scene.fbx(filepath=str(src))
elif ext == '.obj':
    bpy.ops.wm.obj_import(filepath=str(src), use_split_groups=True)
elif ext == '.dae':
    bpy.ops.wm.collada_import(filepath=str(src))
elif ext == '.kn5':  # Assetto Corsa
    sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
    import kn5_source
    kn5_source.load(src)
elif ext == '.blend':
    bpy.ops.wm.open_mainfile(filepath=str(src))
else:
    raise SystemExit(f'carkit: {ext} not supported (glb, gltf, fbx, obj, dae, kn5, blend)')
sc = bpy.context.scene

rows, allp = [], []
for o in sc.objects:
    if o.type != 'MESH' or not o.data.vertices:
        continue
    p = [o.matrix_world @ v.co for v in o.data.vertices]
    allp += p
    lo = [round(min(v[i] for v in p), 4) for i in range(3)]; hi = [round(max(v[i] for v in p), 4) for i in range(3)]
    rows.append(dict(name=o.name, lo=lo, hi=hi, faces=len(o.data.polygons), mats=[m.name for m in o.data.materials if m],
                     uv_sets=len(o.data.uv_layers), parent=o.parent.name if o.parent else None))
mats = {}
for m in bpy.data.materials:
    if not m.users:
        continue
    bs = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m.use_nodes and m.node_tree else None
    tex = [dict(name=n.image.name, size=list(n.image.size), file=n.image.filepath) for n in (m.node_tree.nodes if m.node_tree else [])
           if n.type == 'TEX_IMAGE' and n.image]
    mats[m.name] = dict(base=[round(x, 3) for x in bs.inputs['Base Color'].default_value] if bs else None,
                        alpha=round(bs.inputs['Alpha'].default_value, 3) if bs else None,
                        blend=getattr(m, 'surface_render_method', None), textures=tex)
lo = Vector([min(v[i] for v in allp) for i in range(3)]); hi = Vector([max(v[i] for v in allp) for i in range(3)])
size = hi - lo
info = dict(source=str(src), bounds=[lo[:], hi[:]], size=size[:], objects=rows, materials=mats,
            hint='Blender frame: Z up. Look at work/inspect/views.png to see which way the nose points; set [source] front.')

# extras that carry the author and licence (Sketchfab glTF)
if ext in ('.glb', '.gltf'):
    try:
        import struct
        d = src.read_bytes()
        j = json.loads(d[20:20 + struct.unpack('<I', d[12:16])[0]]) if ext == '.glb' else json.loads(d)
        info['asset'] = j.get('asset')
    except Exception as e:
        info['asset'] = f'not read: {e}'
(W / 'inspection.json').write_text(json.dumps(info, indent=1), encoding='utf-8')

# four orthographic views (top, +Y, -Y, +X), Cycles at few samples, 4 threads
O = W / 'inspect'; O.mkdir(exist_ok=True)
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 8; sc.cycles.use_denoising = False
sc.render.threads_mode = 'FIXED'; sc.render.threads = 4
sc.render.resolution_x = sc.render.resolution_y = 480; sc.render.film_transparent = False
sc.world = bpy.data.worlds.new('w'); sc.world.use_nodes = True
sc.world.node_tree.nodes['Background'].inputs[0].default_value = (0.8, 0.8, 0.8, 1)
cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
cam.data.type = 'ORTHO'; cam.data.ortho_scale = max(size) * 1.15
c = (lo + hi) / 2; d = max(size) * 3
views = {'top': ((0, 0, d), (0, 0, 0)), 'from_plus_y': ((0, d, 0), (math.radians(90), 0, math.radians(180))),
         'from_minus_y': ((0, -d, 0), (math.radians(90), 0, 0)), 'from_plus_x': ((d, 0, 0), (math.radians(90), 0, math.radians(90)))}
for n, (off, rot) in views.items():
    cam.location = c + Vector(off); cam.rotation_euler = rot
    cam.data.clip_end = d * 3
    sc.render.filepath = str(O / f'{n}.png'); bpy.ops.render.render(write_still=True)
bpy.ops.wm.save_as_mainfile(filepath=str(W / 'imported.blend'))
print('carkit inspect: done', W / 'inspection.json')
os._exit(0)
