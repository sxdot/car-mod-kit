# Connected pieces of the lamp materials in the exported body, glTF coordinates (X, Y up, Z forward).
import sys, json, struct
import numpy as np
d = open(sys.argv[1], 'rb').read(); L = struct.unpack('<I', d[12:16])[0]; j = json.loads(d[20:20 + L]); B = d[20 + L + 8:]
def acc(i):
    a = j['accessors'][i]; bv = j['bufferViews'][a['bufferView']]
    n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
    dt = {5126: np.float32, 5125: np.uint32, 5123: np.uint16, 5121: np.uint8}[a['componentType']]
    off = bv.get('byteOffset', 0) + a.get('byteOffset', 0)
    return np.frombuffer(B, dt, a['count'] * n, off).reshape(-1, n) if n > 1 else np.frombuffer(B, dt, a['count'], off)
want = sys.argv[2:]
for mi, m in enumerate(j['meshes']):
    for p in m['primitives']:
        name = j['materials'][p['material']]['name']
        if name not in want: continue
        P = acc(p['attributes']['POSITION']); I = acc(p['indices']).reshape(-1, 3)
        # weld by position, then union-find over triangles
        key = {tuple(np.round(v, 4)): k for k, v in enumerate(P)}
        canon = np.array([key[tuple(np.round(v, 4))] for v in P])
        par = list(range(len(P)))
        def f(x):
            while par[x] != x: par[x] = par[par[x]]; x = par[x]
            return x
        for a, b, c in canon[I]:
            par[f(b)] = f(a); par[f(c)] = f(a)
        groups = {}
        for t in canon[I]:
            groups.setdefault(f(t[0]), []).append(t)
        rows = []
        for g in groups.values():
            vs = P[np.unique(np.array(g))]
            tri = P[np.array(g)]
            area = 0.5 * np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1).sum()
            rows.append((area, vs.min(0), vs.max(0), len(g)))
        rows.sort(key=lambda r: -r[0])
        for area, lo, hi, n in rows[:14]:
            print(f'{name:16s} area {area:.4f} tris {n:5d}  x {lo[0]:+.3f}..{hi[0]:+.3f}  y {lo[1]:.3f}..{hi[1]:.3f}  z {lo[2]:+.3f}..{hi[2]:+.3f}')
