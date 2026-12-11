# 参考照片和渲染图并排，方便逐项对比：python compare.py 渲染目录 输出.jpg
import sys
from PIL import Image, ImageDraw

R = sys.argv[1]
pairs = [("refs/front_a.png", (240, 40, 790, 664), f"{R}/07_statue_front.png", None),
         ("refs/front_a.png", (455, 50, 590, 230), f"{R}/08_face.png", None),
         ("refs/flickr/49426991423_9a7803e379_b.jpg", (150, 60, 880, 500), f"{R}/01_front.png", None),
         ("refs/flickr/19460895748_acd142d756_b.jpg", (230, 0, 720, 480), f"{R}/02_front_left45.png", None)]
H = 560
rows = []
for ref, box, ren, rbox in pairs:
    a = Image.open(ref).convert("RGB").crop(box)
    b = Image.open(ren).convert("RGB")
    if rbox: b = b.crop(rbox)
    a = a.resize((int(a.width * H / a.height), H)); b = b.resize((int(b.width * H / b.height), H))
    row = Image.new("RGB", (a.width + b.width + 10, H), "white")
    row.paste(a, (0, 0)); row.paste(b, (a.width + 10, 0)); rows.append(row)
W = max(r.width for r in rows)
out = Image.new("RGB", (W, H * len(rows) + 10 * len(rows)), "white")
for i, r in enumerate(rows): out.paste(r, (0, i * (H + 10)))
out.save(sys.argv[2], quality=88)
