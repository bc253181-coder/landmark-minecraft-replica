# 根据 grid.npz 里雕像的位置，算出各预览机位（Blender 坐标：x东 y北 z上）
import json, math
import numpy as np

d = np.load("out/grid.npz")
ox, ys, oz, sx, sy, sz = d["statue_box"].tolist()
GX, GY, GZ = d["grid"].shape
cx, cz = ox + sx / 2, oz + sz / 2
B = lambda x, y, z: [x, -z, y]          # MC → Blender
views = []
def orbit(name, yaw_deg, dist, ty, cy, lens, tx=cx, tz=cz):
    # yaw 0 = 正南（雕像正面），90 = 东
    a = math.radians(yaw_deg)
    x, z = tx + dist * math.sin(a), tz + dist * math.cos(a)
    views.append({"name": name, "loc": B(x, cy, z), "target": B(tx, ty, tz), "lens": lens})

mon = GY * 0.47                                     # 整座纪念碑的中部
for name, yaw in [("01_front", 0), ("02_front_left45", -45), ("03_front_right45", 45),
                  ("04_side_right", 90), ("05_back", 180), ("06_side_left", -90)]:
    orbit(name, yaw, 820, mon, 60, 50)
# 雕像本体正面长焦（和参考照片同角度：略仰视）
orbit("07_statue_front", 0, 1150, ys + sy * 0.5, ys + sy * 0.32, 105)
# 脸部特写：头在雕像顶部
hy = ys + sy * 0.88
orbit("08_face", 0, 330, hy, hy - 25, 135, tz=cz + sz * 0.1)
orbit("08b_face_34", 35, 330, hy, hy - 25, 135, tz=cz + sz * 0.05)
# 右手（观众左侧，西边 x 小）、左手托书（观众右侧）
orbit("09_right_hand", -15, 420, ys + sy * 0.68, ys + sy * 0.6, 110, tx=ox + sx * 0.25, tz=cz + sz * 0.2)
orbit("10_book_hand", 20, 420, ys + sy * 0.55, ys + sy * 0.5, 110, tx=ox + sx * 0.68, tz=cz + sz * 0.2)
tb = d["text_box"].tolist()
orbit("11_inscription", 0, 520, tb[1] - tb[4] / 2, tb[1] - tb[4] / 2, 70, tx=tb[0] + tb[3] / 2, tz=tb[2])
orbit("12_aerial", 30, 900, GY * 0.35, GY * 0.9, 40)
json.dump(views, open("out/views.json", "w"), indent=1)
print(len(views), "views")
