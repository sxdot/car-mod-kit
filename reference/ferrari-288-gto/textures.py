# Source textures (64-512 px) -> textures/*.png: transparent texels take their opaque neighbours' colour (no magenta
# fringes on cut-outs), then Lanczos up to 1024 (the seat cloth 512). Lens copies carry the source's opacity (map_d x d).
# Run: python3 -I tools/textures.py
import pathlib
import numpy as np
from PIL import Image, ImageFilter
R = pathlib.Path('/home/dylan/Projects/Ferrari-288-GTO'); S = R / 'references/source'; O = R / 'textures'; O.mkdir(exist_ok=True)

def fill(a):
    rgb, al = a[..., :3].astype(np.float32), (a[..., 3:4] >= 128).astype(np.float32)
    acc, w = rgb * al, al.copy()
    out = rgb.copy(); done = al[..., 0] > 0
    for _ in range(64):
        if done.all():
            break
        p = lambda x: np.pad(x, ((1, 1), (1, 1), (0, 0)), mode='edge')
        pa, pw = p(acc), p(w)
        acc = sum(pa[1 + dy:pa.shape[0] - 1 + dy, 1 + dx:pa.shape[1] - 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1))
        w = sum(pw[1 + dy:pw.shape[0] - 1 + dy, 1 + dx:pw.shape[1] - 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1))
        new = (~done) & (w[..., 0] > 0)
        out[new] = acc[new] / w[new]
        done |= new
        acc, w = out * done[..., None], done[..., None].astype(np.float32)
    a = a.copy(); a[..., :3] = np.clip(out, 0, 255).astype(np.uint8)
    return a

def up(name, size, out, alpha_mul=None):
    a = np.array(Image.open(S / name).convert('RGBA'))
    a = fill(a)
    im = Image.fromarray(a).resize((size, size), Image.LANCZOS)
    im = im.filter(ImageFilter.UnsharpMask(radius=1.5, percent=40, threshold=2))
    if alpha_mul is not None:
        b = np.array(im); b[..., 3] = (b[..., 3].astype(np.float32) * alpha_mul).astype(np.uint8); im = Image.fromarray(b)
    im.save(O / out, optimize=True); print(out, im.size)

up('Gto84body0011_diff.png', 1024, 'gto_gauges.png')
up('Gto84doorr0041_diff.png', 1024, 'gto_decals.png')
up('Gto84headlightframer0021_diff.png', 1024, 'gto_lamps_a.png')
up('Gto84headlightframer0021_diff.png', 1024, 'gto_lens_head.png', 0.75)
up('Gto84headlightframer0021_diff.png', 1024, 'gto_lens_grille.png', 0.80)
up('Gto84nosecone0041_diff.png', 1024, 'gto_lamps_b.png')
up('Gto84nosecone0041_diff.png', 1024, 'gto_lens_tail.png', 0.80)
up('Gto84seatl0021_diff.png', 512, 'gto_seat.png')
up('Gto84steer1_diff.png', 1024, 'gto_badge.png')
