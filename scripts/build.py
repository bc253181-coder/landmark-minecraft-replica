# 世宗大王像（光化门广场）Minecraft 复刻：生成方块网格
# 用法: python build.py            → 生成 out/grid.npz（之后跑 export.py 和 render）
# 坐标：x 向东，y 向上，z 向南。雕像面朝南（+z），和真像一样。
import json, os, sys
import numpy as np
import trimesh
from scipy import ndimage
from PIL import Image, ImageDraw, ImageFont

# ===================== 参数（改这里） =====================
BPM = 38                 # 每米多少格。38 时总高约 361 格（基岩版上限 384）
MESH = sys.argv[1] if len(sys.argv) > 1 else "out/mesh_full_s1234.glb"
MESH_FRONT = "+z"        # 网格里雕像正面朝向（"+z" "-z" "+x" "-x"）
MESH_YAW_DEG = 0.0       # 正面微调角度
# 公开资料：雕像 6.2 m、基座 11.5×9.2×3.3 m、合计 9.5 m。
# 按照片比例判断 6.2 m 含宝座下的上层石台，所以雕像（含宝座）= 6.2 − 上层石台高
STATUE_H_M = 5.6
# 主基座（截棱台 + 正面竖直凹板）
PL_W_M, PL_D_M, PL_H_M = 11.5, 9.2, 3.3
PL_BATTER_M = 1.6        # 每侧从底到顶收进多少米（照片估算）
# 头、右手单独生成的高精度网格，替换主网格对应部位
# 每项：(网格, 去背景图, 在 front_a.png 上的裁剪框, 放大倍数, 替换框, 合并框, 前后对齐用的框, 对齐方式)
# 框都用 front_a.png 的像素坐标 (x0, y0, x1, y1)
MAIN_NOBG, MAIN_CROP = "out/mesh_full_s1234_nobg.png", (240, 40, 790, 664)
PARTS = [
    ("out/mesh_head.glb", "out/mesh_head_nobg.png", (440, 45, 600, 235), 4,
     (466, 0, 574, 206), (494, 206, 546, 236), (505, 140, 535, 178), "front"),
    ("out/mesh_hand.glb", "out/mesh_hand_nobg.png", (325, 170, 420, 260), 4,
     (330, 150, 405, 236), None, (330, 150, 405, 236), "front"),
]
# 右臂（含手）：正面照片把前臂压扁了，改用 3/4 角度照片（26912967511）生成的整像网格，
# ICP（带缩放）配准到主网格后，只取这个框（front_a 像素）里的部分替换
ARM_MESH, ARM_BOX = None, (335, 165, 440, 350)  # 试过 "out/mesh_q34b.glb"：网格里手臂是平伸的，与实物不符，停用
_unused = "out/mesh_q34b.glb", (335, 165, 440, 350)
PL_BAND_M = 0.25         # 底部浅色台带高
PANEL_TOP_FR = 0.85      # 正面竖直凹板：顶宽占基座顶宽比例
PANEL_BOT_FR = 0.32      # 正面竖直凹板：底宽占基座底宽比例
# 上层石台（雕像宝座下面）
UP_W_M, UP_D_M, UP_H_M = 7.4, 6.4, 0.6
# 正面前方黑色石台
SLAB_W_M, SLAB_D_M, SLAB_H_M, SLAB_GAP_M = 4.5, 1.6, 0.45, 2.2
PLAZA_MARGIN = 24        # 广场在基座外多留多少格
TEXT = "세종대왕"
FONT = "fonts/NotoSansKR-VF.ttf"
FONT_WEIGHT = 540
TEXT_H_FR = 0.18         # 字高占主基座高（照片量得）
TEXT_GAP_FR = 0.72       # 字间距占字高（照片量得，四个字分得很开）
TEXT_MID_FR = 0.31       # 字的中线离基座顶的距离（占主基座高）
SHELL = 3                # 雕像只保留外壳厚度（格），内部挖空
# 明暗分档：凹凸度（高斯差）超过多少倍标准差换色
DARK1, DARK2, LIGHT1, LIGHT2 = 0.9, 2.0, 1.1, 2.4   # 橙陶瓦 / 棕陶瓦 / 粗金块 / 金块
# 正面照片贴色：正面能看到的表面按照片局部明暗分 5 档（棕/橙/黄陶瓦/粗金/金）
PHOTO_TONE = True
PHOTO_Z = [-1.9, -0.9, 0.9, 1.9]   # 局部对比度（标准差单位）分界：棕|橙|黄陶瓦|粗金|金
# =========================================================

B = ["air", "yellow_terracotta", "orange_terracotta", "brown_terracotta", "raw_gold_block",
     "gold_block", "polished_diorite", "calcite", "smooth_stone", "polished_andesite",
     "blackstone", "polished_blackstone", "polished_diorite_stairs"]
ID = {n: i for i, n in enumerate(B)}
m = lambda v: int(round(v * BPM))

def _load(path):
    sc = trimesh.load(path)
    return sc.to_geometry() if isinstance(sc, trimesh.Scene) else sc

def _alpha_box(path, crop, up):
    """去背景图的不透明区域外框，换算成 front_a.png 像素坐标"""
    a = np.array(Image.open(path))[:, :, 3] > 128
    ys, xs = np.nonzero(a)
    return (crop[0] + xs.min() / up, crop[1] + ys.min() / up,
            crop[0] + (xs.max() + 1) / up, crop[1] + (ys.max() + 1) / up)

def _vox_points(v, faces):
    """网格（已在方块坐标里）→ 实心体素的整数坐标"""
    vg = trimesh.Trimesh(v, faces, process=False).voxelized(pitch=1.0, method="subdivide").fill()
    return np.round(vg.points).astype(np.int64)

def _surface_pts(occ, n=40000, seed=0):
    p = np.argwhere(occ & ~ndimage.binary_erosion(occ)).astype(np.float64)
    r = np.random.default_rng(seed)
    return p[r.choice(len(p), min(n, len(p)), replace=False)]

def _swap_arm(occ, px2g, off):
    """3/4 照片生成的网格 → ICP 配准到主体 → 替换右臂框"""
    from trimesh.registration import icp
    m = _load(ARM_MESH)
    v = m.vertices
    x0, y1 = px2g(ARM_BOX[0], ARM_BOX[1]); x1, y0 = px2g(ARM_BOX[2], ARM_BOX[3])
    x0, x1, y0, y1 = x0 + off, x1 + off, y0 + off, y1 + off
    X = np.arange(occ.shape[0])[:, None, None]; Y = np.arange(occ.shape[1])[None, :, None]
    box = (X >= x0) & (X <= x1) & (Y >= y0) & (Y <= y1)
    box = np.broadcast_to(box, occ.shape)
    # 初始：按外框对齐（高、宽平均缩放，x 居中，底对齐，最前对齐）
    nz = np.argwhere(occ)
    lo, hi = nz.min(0).astype(float), nz.max(0).astype(float) + 1
    s0 = ((hi[1] - lo[1]) / np.ptp(v[:, 1]) + (hi[0] - lo[0]) / np.ptp(v[:, 0])) / 2
    t0 = np.array([(lo[0] + hi[0]) / 2 - s0 * (v[:, 0].min() + v[:, 0].max()) / 2,
                   lo[1] - s0 * v[:, 1].min(),
                   hi[2] - s0 * v[:, 2].max()])
    M = np.eye(4); M[:3, :3] *= s0; M[:3, 3] = t0
    # ICP：两边都去掉右臂框附近，只用身体其余部分配准
    tgt = _surface_pts(occ & ~box)
    src = m.sample(60000)
    sp = src * s0 + t0
    keep = ~((sp[:, 0] >= x0 - 4) & (sp[:, 0] <= x1 + 4) & (sp[:, 1] >= y0 - 4) & (sp[:, 1] <= y1 + 4))
    M, _, cost = icp(src[keep], tgt, initial=M, threshold=1e-6, max_iterations=60, scale=True)
    P = trimesh.transform_points(v, M)
    pts = _vox_points(P, m.faces)
    ok = np.all((pts >= 0) & (pts < np.array(occ.shape)), axis=1)
    aocc = np.zeros(occ.shape, bool); aocc[tuple(pts[ok].T)] = True
    aocc = ndimage.binary_closing(aocc)
    sc = np.cbrt(abs(np.linalg.det(M[:3, :3])))
    print("右臂替换：ICP 残差", round(float(cost), 2), "缩放", round(float(sc / s0), 3), "体素", int((aocc & box).sum()))
    occ = (occ & ~box) | (aocc & box)
    return occ, box & aocc

def load_statue():
    main = _load(MESH)
    v = main.vertices.copy()
    yaw = {"+z": 0, "-z": 180, "+x": -90, "-x": 90}[MESH_FRONT] + MESH_YAW_DEG
    a = np.radians(yaw); c, s = np.cos(a), np.sin(a)
    v = np.c_[c * v[:, 0] + s * v[:, 2], v[:, 1], -s * v[:, 0] + c * v[:, 2]]
    vmin = v.min(0)
    S = (STATUE_H_M * BPM) / (v[:, 1].max() - vmin[1])
    G = (v - vmin) * S                                   # 方块坐标
    # 图片像素(front_a) → 方块坐标 的换算（用主网格外框对应去背景图外框）
    ax0, ay0, ax1, ay1 = _alpha_box(MAIN_NOBG, MAIN_CROP, 1)
    gx0, gx1, gy1 = G[:, 0].min(), G[:, 0].max(), G[:, 1].max()
    kx = (gx1 - gx0) / (ax1 - ax0); ky = gy1 / (ay1 - ay0); k = (kx + ky) / 2
    px2g = lambda x, y: ((x - ax0) * k + gx0, (ay1 - y) * k)
    off = 3                                              # occ 下标 = 方块坐标 + off
    pts = _vox_points(G, main.faces) + off
    occ = np.zeros(pts.max(0) + 1 + off + np.array([0, 30, 0]), bool)
    occ[tuple(pts.T)] = True
    occ = ndimage.binary_closing(occ, iterations=1)
    occ = ndimage.binary_fill_holes(occ)
    def box_mask(b):
        x0, y1 = px2g(b[0], b[1]); x1, y0 = px2g(b[2], b[3])
        x0, x1, y0, y1 = x0 + off, x1 + off, y0 + off, y1 + off
        X = np.arange(occ.shape[0])[:, None, None]; Y = np.arange(occ.shape[1])[None, :, None]
        return (X >= x0) & (X <= x1) & (Y >= y0) & (Y <= y1)
    hand_part = None
    for mp, nobg, crop, up, rep, uni, alb, how in PARTS:
        try:
            part = _load(mp)
        except Exception:
            print("跳过（还没生成）:", mp); continue
        pv = part.vertices
        bx0, by0, bx1, by1 = _alpha_box(nobg, crop, up)
        ps = (bx1 - bx0) / (pv[:, 0].max() - pv[:, 0].min())   # 像素/网格单位
        ps = (ps + (by1 - by0) / (pv[:, 1].max() - pv[:, 1].min())) / 2
        px = bx0 + (pv[:, 0] - pv[:, 0].min()) * ps
        py = by1 - (pv[:, 1] - pv[:, 1].min()) * ps
        gx, gy = px2g(px, py)
        gz = pv[:, 2] * ps * k
        P = np.c_[gx + off, gy + off, gz]
        x0, y1 = px2g(rep[0], rep[1]); x1, y0 = px2g(rep[2], rep[3])
        x0, x1, y0, y1 = x0 + off, x1 + off, y0 + off, y1 + off
        if how == "front":
            # 头：x、y 直接用照片坐标（和正面照片贴色对得上），只把最前面的点（鼻尖/胡子）对齐到旧头
            rm = box_mask(rep)
            Q = P[(P[:, 0] >= x0) & (P[:, 0] <= x1) & (P[:, 1] >= y0) & (P[:, 1] <= y1)]
            mi = np.argwhere(occ & rm)
            f = 1.0
            if "hand" in mp:
                # 照片是仰拍，伸向镜头的手在照片里显得偏高 → 不用照片的 y，接到主网格前臂最前端
                X3 = np.arange(occ.shape[0])[:, None, None]
                Y3 = np.arange(occ.shape[1])[None, :, None]
                fa = np.argwhere(occ & (X3 >= x0) & (X3 <= x1) & (Y3 >= y0 - 25))
                tip = fa[np.argmax(fa[:, 2])]
                ztop = Q[Q[:, 1] >= Q[:, 1].min() + 0.6 * np.ptp(Q[:, 1]), 2].max()
                front = Q[Q[:, 2] >= ztop - 4]                   # 手掌、手指那一层
                base_y = front[:, 1].min()                        # 掌根
                cp = np.array([0.0, base_y, ztop])
                cm = np.array([0.0, tip[1] - 2.0, tip[2] + 1.0])
                R = Y3 >= tip[1] - 4
                Z3 = np.arange(occ.shape[2])[None, None, :]
                rm = (X3 >= x0 - 2) & (X3 <= x1 + 2) & R & (Z3 >= tip[2] - 14)
                print("  手接在前臂端点", tip, "下移", round(float(base_y - cm[1]), 1))
            else:
                cp = np.array([0.0, 0.0, Q[:, 2].max()])
                cm = np.array([0.0, 0.0, mi[:, 2].max() + 0.5])
        else:
            # 手：主网格里手臂向前伸，手的 3D 位置比照片框低 → 找右臂最高最前的点（指尖）对齐，不缩放
            f = 1.0
            X = np.arange(occ.shape[0])[:, None, None]
            arm = occ & (X >= x0) & (X <= x1)
            ia = np.argwhere(arm[:, : int(y1) + 1, :])
            ia = ia[ia[:, 2] > np.percentile(ia[:, 2], 70)]          # 靠前的部分
            tip = ia[np.argmax(ia[:, 1] * 1.0 + ia[:, 2] * 0.5)]
            Q = P[(P[:, 0] >= x0) & (P[:, 0] <= x1)]
            ptip = Q[np.argmax(Q[:, 1])]
            cp = np.array([ptip[0], ptip[1], Q[:, 2].max() - 0.35 * np.ptp(Q[:, 2])])
            cm = np.array([tip[0], tip[1] + 0.5, tip[2] - 0.35 * np.ptp(Q[:, 2])])
            R = 0.75 * np.ptp(Q[:, 1])                              # 以指尖为心、手长为半径的球内替换
            Y = np.arange(occ.shape[1])[None, :, None]; Z = np.arange(occ.shape[2])[None, None, :]
            rm = ((X - tip[0]) ** 2 + (Y - (tip[1] - R * 0.6)) ** 2 + (Z - tip[2]) ** 2) <= R ** 2
        P = (P - cp) * f + cm
        ppts = _vox_points(P, part.faces)
        ok = np.all((ppts >= 0) & (ppts < np.array(occ.shape)), axis=1)
        pocc = np.zeros(occ.shape, bool)
        pocc[tuple(ppts[ok].T)] = True
        occ = (occ & ~rm) | (pocc & rm)
        if "hand" in mp:
            hand_part = ndimage.binary_dilation(pocc & rm, iterations=2)
        if uni is not None:
            occ |= pocc & box_mask(uni)
        print("替换部位", mp, "体素", int((pocc & rm).sum()), "缩放", round(float(f), 3), "越界", int((~ok).sum()))
    hand_rm = np.zeros(occ.shape, bool)
    if hand_part is not None:
        hand_rm = hand_part & occ
    if ARM_MESH and os.path.exists(ARM_MESH):
        occ, hand_rm = _swap_arm(occ, px2g, off)
    occ = ndimage.binary_fill_holes(occ)
    # 去掉悬空碎块：只保留最大的连通块
    lab, n = ndimage.label(occ)
    if n > 1:
        sizes = ndimage.sum(occ, lab, range(1, n + 1))
        occ = lab == (np.argmax(sizes) + 1)
    nz = np.nonzero(occ)
    c0 = np.array([nz[0].min(), nz[1].min(), nz[2].min()])
    occ = occ[c0[0]:nz[0].max() + 1, c0[1]:nz[1].max() + 1, c0[2]:nz[2].max() + 1]
    hand_rm = hand_rm[c0[0]:c0[0] + occ.shape[0], c0[1]:c0[1] + occ.shape[1], c0[2]:c0[2] + occ.shape[2]]
    # 体素下标 → front_a.png 像素（正面贴色用）
    def idx2px(ix, iy):
        gx = ix + c0[0] - off + 0.5; gy = iy + c0[1] - off + 0.5
        return ax0 + (gx - gx0) / k, ay1 - gy / k
    return occ, {"idx2px": idx2px, "k": k, "no_photo": hand_rm}

def photo_tone(occ, surf, info, nrm_z):
    """正面看得到的表面：按正面照片(front_a)的明暗分档。返回 (掩码, 档位 0..4)"""
    im = Image.open(MAIN_NOBG)
    L = np.array(im.convert("L"), np.float32); A = np.array(im)[:, :, 3] > 128
    px_per_block = 1.0 / info["k"]
    Lb = ndimage.gaussian_filter(L, px_per_block * 0.5)
    # 局部对比度归一化：减去周围约 4 格范围的平均亮度，再除以局部起伏，
    # 这样照片里整体偏暗的半边脸不会变成一大片棕色，只留下五官、纹样这些"线条"
    s1 = px_per_block * 4.0
    mu = ndimage.gaussian_filter(Lb, s1)
    sd = np.sqrt(ndimage.gaussian_filter((Lb - mu) ** 2, s1)) + 4.0
    Lc = (Lb - mu) / sd
    zf = np.where(occ.any(2), occ.shape[2] - 1 - np.argmax(occ[:, :, ::-1], axis=2), -1)
    X, Y, Z = np.nonzero(surf)
    vis = (Z >= zf[X, Y] - 1) & (nrm_z[X, Y, Z] > 0.55) & ~info["no_photo"][X, Y, Z]
    X, Y, Z = X[vis], Y[vis], Z[vis]
    px, py = info["idx2px"](X, Y)
    u = np.round(px - MAIN_CROP[0]).astype(int); v = np.round(py - MAIN_CROP[1]).astype(int)
    inside = (u >= 0) & (v >= 0) & (u < L.shape[1]) & (v < L.shape[0])
    X, Y, Z, u, v = X[inside], Y[inside], Z[inside], u[inside], v[inside]
    ok = A[v, u]
    X, Y, Z, val = X[ok], Y[ok], Z[ok], Lc[v[ok], u[ok]]
    tone = np.digitize(val, PHOTO_Z)                           # 0 最暗 … 4 最亮
    return (X, Y, Z), tone

def shade(occ, info=None):
    """按凹凸度（高斯差）和朝下程度给雕像表面分配金铜色；正面看得到的面改用照片明暗"""
    f = occ.astype(np.float32)
    surf = occ & ~ndimage.binary_erosion(occ)
    dog = ndimage.gaussian_filter(f, 4.0) - ndimage.gaussian_filter(f, 1.3)   # >0 凹，<0 凸
    # 只在表面上做平滑（归一化卷积），去掉体素台阶造成的条纹
    sm = ndimage.gaussian_filter(dog * surf, 1.2) / (ndimage.gaussian_filter(surf.astype(np.float32), 1.2) + 1e-6)
    g = np.gradient(ndimage.gaussian_filter(f, 2.0))
    nn = np.sqrt(g[0] ** 2 + g[1] ** 2 + g[2] ** 2) + 1e-6
    down = (-g[1] / nn) < -0.6                           # 朝下的面（袖底、衣摆下）
    val = sm[surf]
    val = val - np.median(val)                           # 表面上 DoG 有整体偏移，按中位数归零
    sd = val.std()
    val = val + 0.6 * sd * down[surf]
    out = np.zeros(occ.shape, np.uint8)
    out[occ] = ID["yellow_terracotta"]
    lab = np.full(val.shape, ID["yellow_terracotta"], np.uint8)
    lab[val > DARK1 * sd] = ID["orange_terracotta"]
    lab[val > DARK2 * sd] = ID["brown_terracotta"]
    lab[val < -LIGHT1 * sd] = ID["raw_gold_block"]
    lab[val < -LIGHT2 * sd] = ID["gold_block"]
    out[surf] = lab
    if info is not None and PHOTO_TONE:
        nrm_z = -g[2] / nn
        (X, Y, Z), tone = photo_tone(occ, surf, info, nrm_z)
        ladder = np.array([ID["brown_terracotta"], ID["orange_terracotta"], ID["yellow_terracotta"],
                           ID["raw_gold_block"], ID["gold_block"]], np.uint8)
        t = ladder[tone]
        # 照片最暗档只有几何上也凹进去（DoG 为正）才用棕色，否则用橙色，避免脸颊上出现"脏斑"
        geo = np.zeros(occ.shape, np.float32); geo[surf] = val
        concave = geo[X, Y, Z] > 0.3 * sd
        t[(tone == 0) & ~concave] = ID["orange_terracotta"]
        out[X, Y, Z] = t
        lab = out[surf]
        print("照片贴色体素", len(X))
    print("明暗分布", {B[i]: int((lab == i).sum()) for i in np.unique(lab)})
    # 内部挖空，只留外壳
    inner = ndimage.binary_erosion(occ, structure=np.ones((3, 3, 3), bool), iterations=SHELL)
    out[inner] = 0
    return out

def plinth(grid, cx, cz, y0):
    """主基座：截棱台，正面中间是竖直的倒梯形凹板"""
    W, D, H = m(PL_W_M), m(PL_D_M), m(PL_H_M)
    bat, band = m(PL_BATTER_M), max(2, m(PL_BAND_M))
    x0, z0 = cx - W // 2, cz - D // 2
    zfront_top = z0 + D - bat                     # 顶边所在的正面竖直面
    for dy in range(H):
        t = dy / (H - 1)                          # 0 底 1 顶
        ins = 0 if dy < band else int(round(bat * (dy - band) / (H - 1 - band)))
        xa, xb, za, zb = x0 + ins, x0 + W - ins, z0 + ins, z0 + D - ins
        sl = grid[xa:xb, y0 + dy, za:zb]
        sl[:] = ID["polished_diorite"]
        # 正面凹板：在 z > zfront_top 的部分挖掉
        topw = PANEL_TOP_FR * (W - 2 * bat); botw = PANEL_BOT_FR * W
        hw = int(round((botw + (topw - botw) * t) / 2))
        if dy >= band:
            grid[cx - hw:cx + hw, y0 + dy, zfront_top:zb] = 0
        if dy < band:
            grid[xa:xb, y0 + dy, za:zb] = ID["calcite"]
    # 顶面
    top = y0 + H - 1
    xs, zs = np.nonzero(grid[:, top, :] == ID["polished_diorite"])
    grid[xs, top, zs] = ID["smooth_stone"]
    # 石板缝：外露表面每 ~1.1 米竖缝、~0.6 米横缝用平滑石
    jx, jy = max(8, m(1.1)), max(6, m(0.6))
    sub = grid[:, y0 + band:y0 + H - 1, :]
    exposed = (sub == ID["polished_diorite"])
    X, Yy, Z = np.ogrid[:sub.shape[0], :sub.shape[1], :sub.shape[2]]
    joint = ((X % jx) == 0) | ((Z % jx) == 0) | ((Yy % jy) == 0)
    sub[exposed & joint] = ID["smooth_stone"]
    return zfront_top, H

def stairs_on_slopes(grid, y0, y1):
    """在基座收分台阶的每个台口放磨制闪长岩楼梯，让斜面更平滑。
    记录楼梯朝向（高的一侧朝里）：0东 1西 2南 3北"""
    solid = (grid == ID["polished_diorite"]) | (grid == ID["smooth_stone"]) | (grid == ID["calcite"])
    facing = {}
    for d, (dx, dz) in {0: (1, 0), 1: (-1, 0), 2: (0, 1), 3: (0, -1)}.items():
        # 空格 A 在实心 S 正上方；A 往里（-d 方向）是实心，往外（+d）是空
        A = np.zeros_like(solid)
        A[:, y0 + 1:y1, :] = (~solid[:, y0 + 1:y1, :]) & solid[:, y0:y1 - 1, :]
        inward = np.roll(solid, (dx, dz), axis=(0, 2))   # A 的 -d 方向邻格
        outward = np.roll(~solid, (-dx, -dz), axis=(0, 2))
        cand = A & inward & outward & (grid == 0)
        for p in zip(*np.nonzero(cand)):
            if p not in facing:
                facing[p] = {0: 1, 1: 0, 2: 3, 3: 2}[d]  # 高侧朝里
    for p, f in facing.items():
        grid[p] = ID["polished_diorite_stairs"]
    return facing

def text_mask(glyph_h):
    """逐字排版：每个字按字形外框缩放到同一字身高，字间留 TEXT_GAP_FR 倍字高"""
    ft = ImageFont.truetype(FONT, 400)
    try: ft.set_variation_by_axes([FONT_WEIGHT])
    except Exception: pass
    asc_bb = ft.getbbox("".join(TEXT))
    top, bot = asc_bb[1], asc_bb[3]                       # 四个字共用的上下边，保证基线一致
    sc = glyph_h / (bot - top)
    gap = int(round(TEXT_GAP_FR * glyph_h))
    cols = []
    for ch in TEXT:
        bb = ft.getbbox(ch)
        im = Image.new("L", (bb[2] - bb[0] + 8, bot - top + 8), 0)
        ImageDraw.Draw(im).text((4 - bb[0], 4 - top), ch, font=ft, fill=255)
        im = im.resize((max(1, int(round(im.width * sc))), glyph_h + int(round(8 * sc))), Image.LANCZOS)
        cols.append(np.array(im) > 110)
    h = max(c.shape[0] for c in cols)
    parts = []
    for i, c in enumerate(cols):
        parts.append(np.pad(c, ((0, h - c.shape[0]), (0, 0))))
        if i < len(cols) - 1: parts.append(np.zeros((h, gap), bool))
    m_ = np.concatenate(parts, 1)
    r = np.nonzero(m_.any(1))[0]; c = np.nonzero(m_.any(0))[0]
    return m_[r.min():r.max() + 1, c.min():c.max() + 1]   # (行=从上到下, 列=从左到右)

def main():
    occ = shade(*load_statue())
    sx, sy, sz = occ.shape
    W, D = m(PL_W_M), m(PL_D_M)
    slab_extra = m(SLAB_GAP_M + SLAB_D_M)
    GX = W + 2 * PLAZA_MARGIN
    GZ = D + 2 * PLAZA_MARGIN + slab_extra
    H_total = 1 + m(PL_H_M) + m(UP_H_M) + sy + 2
    grid = np.zeros((GX, H_total, GZ), np.uint8)
    cx, cz = GX // 2, PLAZA_MARGIN + D // 2
    # 广场（y=0 这一层替换草方块）
    grid[:, 0, :] = ID["smooth_stone"]
    X, Z = np.ogrid[:GX, :GZ]
    grid[:, 0, :][((X - cx) % 24 == 0) | ((Z - cz) % 24 == 0)] = ID["polished_andesite"]
    # 主基座
    zfront, Hp = plinth(grid, cx, cz, 1)
    ytop = 1 + Hp
    # 上层石台
    uw, ud, uh = m(UP_W_M), m(UP_D_M), m(UP_H_M)
    grid[cx - uw // 2:cx + uw // 2, ytop:ytop + uh, cz - ud // 2:cz + ud // 2] = ID["polished_diorite"]
    grid[cx - uw // 2:cx + uw // 2, ytop + uh - 1, cz - ud // 2:cz + ud // 2] = ID["smooth_stone"]
    grid[cx - uw // 2:cx + uw // 2, ytop, cz - ud // 2:cz + ud // 2] = ID["calcite"]
    # 雕像：宝座底放在上层石台顶上，水平居中
    ys = ytop + uh
    ox, oz = cx - sx // 2, cz - sz // 2
    reg = grid[ox:ox + sx, ys:ys + sy, oz:oz + sz]
    reg[occ > 0] = occ[occ > 0]
    # 正面刻字（黑石，嵌在凹板面上，深 1 格）
    tm = text_mask(int(round(TEXT_H_FR * Hp)))
    th, tw = tm.shape
    ytext_top = ytop - 1 - int(round(TEXT_MID_FR * Hp)) + th // 2
    x_left = cx - tw // 2
    for r in range(th):
        for c in range(tw):
            if tm[r, c]:
                # 左→右 = 西→东（站在南面朝北看，东在右手边），所以不镜像
                grid[x_left + c, ytext_top - r, zfront - 1] = ID["blackstone"]
    # 前方黑色石台
    sw, sd, sh = m(SLAB_W_M), m(SLAB_D_M), m(SLAB_H_M)
    zs0 = cz + D // 2 + m(SLAB_GAP_M)
    grid[cx - sw // 2:cx + sw // 2, 1:1 + sh, zs0:zs0 + sd] = ID["polished_blackstone"]
    facing = stairs_on_slopes(grid, 1, ytop)
    # 基座内部挖空（看不见），减少方块数
    stone = np.isin(grid, [ID[n] for n in ("polished_diorite", "smooth_stone", "calcite", "polished_blackstone")])
    stone[:, 0, :] = False
    grid[ndimage.binary_erosion(stone, iterations=SHELL)] = 0
    fx = np.array(list(facing.keys()), np.int32).reshape(-1, 3)
    fv = np.array(list(facing.values()), np.int8)
    np.savez_compressed("out/grid.npz", grid=grid, stairs_pos=fx, stairs_dir=fv,
                        names=np.array(B), statue_box=np.array([ox, ys, oz, sx, sy, sz]),
                        text_box=np.array([x_left, ytext_top, zfront - 1, tw, th]))
    cnt = {B[i]: int(n) for i, n in enumerate(np.bincount(grid.ravel(), minlength=len(B))) if i}
    print(json.dumps({"size_xyz": grid.shape, "statue_vox": [sx, sy, sz], "blocks": cnt,
                      "text_wh": [tw, th]}, ensure_ascii=False))

if __name__ == "__main__":
    main()
