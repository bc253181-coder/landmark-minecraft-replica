# 把 out/grid.npz 转成只含外露面的彩色网格（out/preview.ply），给 Blender 渲染用
# 颜色是各方块贴图的平均色（近似），不用 Mojang 贴图
import numpy as np

COL = {"yellow_terracotta": (186, 133, 35), "orange_terracotta": (161, 83, 37),
       "brown_terracotta": (77, 51, 35), "raw_gold_block": (221, 169, 46),
       "gold_block": (246, 208, 61), "polished_diorite": (192, 193, 194),
       "calcite": (223, 224, 220), "smooth_stone": (158, 158, 158),
       "polished_andesite": (132, 134, 133), "blackstone": (42, 35, 40),
       "polished_blackstone": (53, 48, 56), "polished_diorite_stairs": (184, 185, 186)}

def main(src="out/grid.npz", dst="out/preview.ply"):
    d = np.load(src)
    g, names = d["grid"], list(d["names"])
    pal = np.zeros((len(names), 3), np.uint8)
    for i, n in enumerate(names):
        if n in COL: pal[i] = COL[n]
    solid = g > 0
    P = np.pad(solid, 1)
    verts, cols, nf = [], [], 0
    # 六个方向：(轴, 方向)；四个角点按外法线逆时针
    quads = {
        (0, 1): [(1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1)],
        (0, -1): [(0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0)],
        (1, 1): [(0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0)],
        (1, -1): [(0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1)],
        (2, 1): [(0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1)],
        (2, -1): [(0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0)],
    }
    for (ax, s), corners in quads.items():
        sh = [1, 1, 1]; sh[ax] += s
        nb = P[sh[0]:sh[0] + g.shape[0], sh[1]:sh[1] + g.shape[1], sh[2]:sh[2] + g.shape[2]]
        idx = np.argwhere(solid & ~nb)
        c = pal[g[tuple(idx.T)]]
        for co in corners:
            verts.append(idx + np.array(co))
        cols.append(c)
        nf += len(idx)
    # 组织成每个面 4 个独立顶点
    V = []
    k = 0
    for (ax, s), corners in quads.items():
        group = verts[k:k + 4]; k += 4
        V.append(np.stack(group, 1).reshape(-1, 3))
    V = np.concatenate(V).astype(np.float32)
    C = np.repeat(np.concatenate(cols), 4, axis=0)
    # Minecraft (x东, y上, z南) → Blender (x东, y北, z上)
    Vb = np.c_[V[:, 0], -V[:, 2], V[:, 1]].astype(np.float32)
    F = np.arange(len(Vb), dtype=np.int32).reshape(-1, 4)
    with open(dst, "wb") as f:
        f.write(("ply\nformat binary_little_endian 1.0\nelement vertex %d\n"
                 "property float x\nproperty float y\nproperty float z\n"
                 "property uchar red\nproperty uchar green\nproperty uchar blue\n"
                 "element face %d\nproperty list uchar int vertex_indices\nend_header\n"
                 % (len(Vb), len(F))).encode())
        vd = np.zeros(len(Vb), dtype=[("p", "<f4", 3), ("c", "u1", 3)])
        vd["p"], vd["c"] = Vb, C
        f.write(vd.tobytes())
        fd = np.zeros(len(F), dtype=[("n", "u1"), ("i", "<i4", 4)])
        fd["n"], fd["i"] = 4, F
        f.write(fd.tobytes())
    print("faces", len(F), "size", g.shape)

if __name__ == "__main__":
    import sys
    main(*sys.argv[1:])
