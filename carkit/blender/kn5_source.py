# carkit: open an Assetto Corsa .kn5 with the "KN5 Tools" extension (extensions.blender.org) and make the result plain
# enough for prepare_body.py and the glTF exporter. Used by inspect_model.py.
import addon_utils, bpy, json, re
import numpy as np

ADDON = 'bl_ext.blender_org.kn5_blender_tools'
CORNER = re.compile(r'^(WHEEL|TYRE|TIRE|RIM|HUB|SUSP|DISC)_(LF|RF|LR|RR)$', re.I)


def load(path):
    # carkit runs Blender with --factory-startup, which leaves installed extensions off: switch this one on
    if addon_utils.enable(ADDON, default_set=False) is None:
        raise SystemExit('carkit: .kn5 needs the KN5 Tools extension: blender --online-mode --command extension install -s -e kn5_blender_tools')
    if bpy.ops.import_scene.assetto_corsa_kn5(filepath=str(path), organize_meshes=False, clean_mesh_names=False) != {'FINISHED'}:
        raise SystemExit(f'carkit: KN5 Tools could not read {path} (encrypted or damaged?)')
    _name_wheel_parts()
    for m in bpy.data.materials:
        if 'kn5_shader' in m:
            _plain_material(m)


def _name_wheel_parts():
    # a mesh in a wheel often has a name like "object12", only its parent node says WHEEL_LF: put that in front, so
    # the [source.parts] regexes can find it
    for o in bpy.context.scene.objects:
        if o.type != 'MESH':
            continue
        path = json.loads(o.get('kn5_parent_path', '[]'))
        node = next((n for n in reversed(path) if CORNER.match(n)), None)
        if node:
            o.name = f'{node}/{o["kn5_original_name"]}'


def _mean_linear(im):
    px = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(px)
    c = px.reshape(-1, 4)[:, :3]
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4).mean(0)


def _plain_material(m):
    # keep: the base texture, one colour factor, alpha. The tiled detail texture (often the paint's colour) becomes
    # its mean colour, glass becomes alpha instead of transmission; normal and packed maps go.
    nt = m.node_tree
    bs = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL')
    slot = {n.get('kn5_texture_slot'): n for n in nt.nodes if n.type == 'TEX_IMAGE'}
    base = next((slot[s] for s in ('txDiffuse', 'txBaseColor', 'txAlbedo', 'txBase', 'txColor') if s in slot), None)
    factor = np.ones(3)
    tint, detail = nt.nodes.get('KN5 Color Tint'), nt.nodes.get('KN5 Detail Color')
    if tint:
        factor *= np.array(tint.inputs[2].default_value[:3])
    if detail and 'txDetail' in slot:
        w = detail.inputs[0].default_value
        factor *= 1 - w + w * _mean_linear(slot['txDetail'].image)
    factor = [float(min(1.0, x)) for x in factor]

    cut = m.get('kn5_alpha_test') or m['kn5_shader'].lower().startswith('ksperpixelat')
    clear = bs.inputs['Transmission Weight'].default_value > 0 or m.get('kn5_blend_mode') == 1
    alpha = bs.inputs['Alpha'].default_value
    for n in list(nt.nodes):
        if n not in (bs, out, base):
            nt.nodes.remove(n)
    for l in list(bs.inputs['Transmission Weight'].links) + list(bs.inputs['Alpha'].links):
        nt.links.remove(l)
    bs.inputs['Transmission Weight'].default_value = 0.0
    bs.inputs['Alpha'].default_value = alpha if clear else 1.0
    if base is None:
        if detail:
            bs.inputs['Base Color'].default_value = factor + [1.0]
    else:
        colour = base.outputs['Color']
        if min(factor) < 0.999:
            mix = nt.nodes.new('ShaderNodeMix'); mix.data_type = 'RGBA'; mix.blend_type = 'MULTIPLY'
            mix.inputs['Factor'].default_value = 1.0
            a, b = [i for i in mix.inputs if i.type == 'RGBA']
            b.default_value = factor + [1.0]; nt.links.new(colour, a)
            colour = next(o for o in mix.outputs if o.type == 'RGBA')
        nt.links.new(colour, bs.inputs['Base Color'])
        if cut:
            rnd = nt.nodes.new('ShaderNodeMath'); rnd.operation = 'ROUND'
            nt.links.new(base.outputs['Alpha'], rnd.inputs[0]); nt.links.new(rnd.outputs[0], bs.inputs['Alpha'])
        elif clear:
            nt.links.new(base.outputs['Alpha'], bs.inputs['Alpha'])
    m.surface_render_method = 'BLENDED' if clear and not cut else 'DITHERED'
