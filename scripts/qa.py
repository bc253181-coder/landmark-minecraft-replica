# 质检：悬空方块、外部能看到的挖空内部、文字镜像
import sys, numpy as np
from scipy import ndimage
d = np.load(sys.argv[1] if len(sys.argv) > 1 else "out/grid.npz")
g = d["grid"]; names = list(d["names"])
solid = g > 0
# 1) 悬空：与地面（y=0 层）不连通的方块（26 邻接）
lab, n = ndimage.label(solid, structure=np.ones((3, 3, 3), bool))
ground = set(np.unique(lab[:, 0, :])) - {0}
floating = solid & ~np.isin(lab, list(ground))
print("连通块", n, "悬空方块", int(floating.sum()))
# 2) 漏洞：从外部（6 邻接）能走进去的空气，若落在实体包络内部 → 能看到挖空的内部
air = ~solid
alab, _ = ndimage.label(air)
outside = alab == alab[0, -1, 0]
hull = ndimage.binary_fill_holes(solid)
# 包络内部且与外部相通、而且离表面超过 2 格 = 真漏洞（凹槽只有 1~2 格深）
deep = outside & ndimage.binary_erosion(ndimage.binary_closing(solid, iterations=3), iterations=3)
# 外壳厚 3 格；如果壳破了，挖空的内部会露出来，那里的空气离最近方块 >= 4 格
p = np.argwhere(deep)
dmax = 0.0
if len(p):
    lo = p.min(0); hi = p.max(0) + 1
    dist = ndimage.distance_transform_edt(~solid[lo[0]:hi[0], lo[1]:hi[1], lo[2]:hi[2]])
    dmax = float(dist[tuple((p - lo).T)].max())
print("外部可达的窄缝空气", len(p), "离方块最远", round(dmax, 2), "→", "通过（只是缝隙）" if dmax < 4 else "不通过：外壳有破洞")
print("封闭在内部的空气（不可见，正常）", int((air & ~outside).sum()))
