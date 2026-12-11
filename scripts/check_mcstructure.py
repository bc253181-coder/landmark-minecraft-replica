# 读回 .mcstructure，校验结构是否自洽（尺寸、索引数、调色板）
import struct, sys, glob
import numpy as np
def rd(b, i, t):
    if t == 1: return struct.unpack_from("<b", b, i)[0], i + 1
    if t == 2: return struct.unpack_from("<h", b, i)[0], i + 2
    if t == 3: return struct.unpack_from("<i", b, i)[0], i + 4
    if t == 4: return struct.unpack_from("<q", b, i)[0], i + 8
    if t == 5: return struct.unpack_from("<f", b, i)[0], i + 4
    if t == 8:
        n = struct.unpack_from("<H", b, i)[0]; return b[i + 2:i + 2 + n].decode(), i + 2 + n
    if t == 9:
        et, n = struct.unpack_from("<bi", b, i); i += 5
        if et == 3: return np.frombuffer(b, "<i4", n, i), i + 4 * n
        out = []
        for _ in range(n): v, i = rd(b, i, et); out.append(v)
        return out, i
    if t == 10:
        d = {}
        while True:
            tt = b[i]; i += 1
            if tt == 0: return d, i
            k, i = rd(b, i, 8); d[k], i = rd(b, i, tt)
    raise ValueError(t)
for f in sorted(glob.glob(sys.argv[1]))[:3] + sorted(glob.glob(sys.argv[1]))[-1:]:
    b = open(f, "rb").read()
    assert b[0] == 10
    k, i = rd(b, 1, 8); root, i = rd(b, i, 10)
    assert i == len(b), (i, len(b))
    sx, sy, sz = root["size"]
    bi = root["structure"]["block_indices"]
    pal = root["structure"]["palette"]["default"]["block_palette"]
    assert len(bi[0]) == sx * sy * sz == len(bi[1])
    assert bi[0].max() < len(pal)
    print(f.split("/")[-1], root["size"], len(pal), [p["name"].split(":")[1] for p in pal][:6], pal[-1]["states"])
