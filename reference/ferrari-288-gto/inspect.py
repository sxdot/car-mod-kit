import bpy, json, pathlib, os
r = pathlib.Path('/home/dylan/Projects/Ferrari-288-GTO')
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.obj_import(filepath=str(r / 'references/source/ferrari 288 gto.obj'), use_split_groups=True)
rows = []
for o in bpy.context.scene.objects:
    if o.type != 'MESH' or not o.data.vertices: continue
    p = [o.matrix_world @ v.co for v in o.data.vertices]
    lo = [round(min(v[i] for v in p), 3) for i in range(3)]; hi = [round(max(v[i] for v in p), 3) for i in range(3)]
    rows.append(dict(name=o.name, lo=lo, hi=hi, faces=len(o.data.polygons), mats=[m.name for m in o.data.materials if m], uv=len(o.data.uv_layers)))
mats = {}
for m in bpy.data.materials:
    bs = m.node_tree.nodes.get('Principled BSDF') if m.use_nodes else None
    tex = [n.image.name for n in m.node_tree.nodes if n.type == 'TEX_IMAGE' and n.image] if m.use_nodes else []
    mats[m.name] = dict(base=[round(x, 3) for x in bs.inputs['Base Color'].default_value] if bs else None,
                        alpha=round(bs.inputs['Alpha'].default_value, 3) if bs else None, tex=tex)
(r / 'work/inspection.json').write_text(json.dumps(dict(objects=rows, materials=mats), indent=1))
bpy.ops.wm.save_as_mainfile(filepath=str(r / 'work/imported.blend')); os._exit(0)
