#!/usr/bin/env python3
"""Fatia o GLB de Los Santos em tiles (uint16 normalizado + cor RGB) p/ streaming no celular.
Uso: python3 tile_map.py mapa.glb saida/   (requer numpy). A geometria NAO e alterada."""
import sys, json, struct, os, numpy as np
src, out = sys.argv[1], sys.argv[2]; T = 200.0
os.makedirs(out, exist_ok=True)
f = open(src, 'rb'); f.read(12); cl, _ = struct.unpack('<II', f.read(8)); j = json.loads(f.read(cl))
bl, _ = struct.unpack('<II', f.read(8)); BIN = 20 + cl + 8 + 12 - 12 + 0; BIN = 12 + 8 + cl + 8
mm = np.memmap(src, np.uint8, 'r'); bv, acc, nodes = j['bufferViews'], j['accessors'], j['nodes']
def rd(i, nc, dt):
    a = acc[i]; v = bv[a['bufferView']]; it = np.dtype(dt).itemsize
    return np.ndarray((a['count'], nc), dt, buffer=mm, offset=BIN + v.get('byteOffset', 0) + a.get('byteOffset', 0), strides=(v.get('byteStride', nc * it), it))
def local(n):
    if 'matrix' in n: return np.array(n['matrix'], float).reshape(4, 4).T
    t, r, s = n.get('translation', [0, 0, 0]), n.get('rotation', [0, 0, 0, 1]), n.get('scale', [1, 1, 1]); x, y, z, w = r
    R = np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])
    M = np.eye(4); M[:3, :3] = R * np.array(s); M[:3, 3] = t; return M
world = {}; stack = [(j['scenes'][0]['nodes'][k], np.eye(4)) for k in range(len(j['scenes'][0]['nodes']))]
while stack:
    i, P = stack.pop(); W = P @ local(nodes[i]); world[i] = W
    stack += [(c, W) for c in nodes[i].get('children', [])]
mats = [np.array(m.get('pbrMetallicRoughness', {}).get('baseColorFactor', [1, 1, 1, 1])[:3], np.float32) for m in j['materials']]
P_, C_, I_, off = [], [], [], 0
for i, n in world.items():
    if 'mesh' not in nodes[i]: continue
    for p in j['meshes'][nodes[i]['mesh']]['primitives']:
        a = p['attributes']; pos = rd(a['POSITION'], 3, '<f4').astype(np.float64)
        pos = (pos @ n[:3, :3].T + n[:3, 3]).astype(np.float32)
        col = rd(a['COLOR_0'], 4, '<f4')[:, :3] if 'COLOR_0' in a else np.ones((len(pos), 3), np.float32)
        col = np.clip(col * mats[p.get('material', 0)] * 255 + .5, 0, 255).astype(np.uint8)
        P_.append(pos); C_.append(col); I_.append(rd(p['indices'], 1, '<u4').reshape(-1, 3) + off); off += len(pos)
P = np.concatenate(P_); C = np.concatenate(C_); I = np.concatenate(I_); del P_, C_, I_
print('verts', len(P), 'tris', len(I)); print('BBOX min', P.min(0), 'max', P.max(0))
cen = P[I].mean(1); kx = np.floor(cen[:, 0] / T).astype(int); kz = np.floor(cen[:, 2] / T).astype(int)
key = kx * 100000 + kz; order = np.argsort(key, kind='stable'); ks = key[order]
cuts = np.flatnonzero(np.diff(ks)) + 1; groups = np.split(order, cuts); index = {'tile': T, 'tiles': {}}
tot = 0
for g in groups:
    t = I[g]; used, inv = np.unique(t.ravel(), return_inverse=True); pv = P[used]; mn = pv.min(0); sz = np.maximum(pv.max(0) - mn, 1e-3)
    q = np.round((pv - mn) / sz * 65535).astype(np.uint16); big = len(used) > 65535
    idx = inv.astype(np.uint32 if big else np.uint16)
    k = '%d_%d' % (kx[g[0]], kz[g[0]])
    with open(os.path.join(out, 't%s.bin' % k), 'wb') as o: o.write(idx.tobytes()); o.write(q.tobytes()); o.write(C[used].tobytes())
    index['tiles'][k] = [len(used), len(idx) // 3, int(big)] + [round(float(v), 3) for v in mn] + [round(float(v), 3) for v in sz]
    tot += os.path.getsize(os.path.join(out, 't%s.bin' % k))
index['bbox'] = [round(float(v), 2) for v in list(P.min(0)) + list(P.max(0))]
json.dump(index, open(os.path.join(out, 'index.json'), 'w'), separators=(',', ':'))
print('tiles', len(groups), 'MB', tot / 1e6)
