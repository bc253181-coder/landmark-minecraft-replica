# 合成展示片：声明卡 → 五个时间/天气镜头（交叉淡化、场景字幕、雨丝）→ 片尾卡
#   python composite.py 输出.mp4 [test] [vert]   （vert = 竖屏 1080x1920，给 Shorts）
import os, sys, subprocess, numpy as np
from PIL import Image, ImageDraw, ImageFont

OUT = sys.argv[1] if len(sys.argv) > 1 else "out/deliver/sejong_showcase.mp4"
TEST = "test" in sys.argv
VERT = "vert" in sys.argv
W, H, FPS = (1080, 1920, 30) if VERT else (1920, 1080, 30)
FONT = "fonts/NotoSansSC-VF.otf"
SC = "out/sc_v" if VERT else "out/sc"
# 竖屏避开 Shorts 界面：顶部约 180 px 有按钮，底部约 480 px 是标题和频道名，右侧约 150 px 是点赞栏
TAG_Y = 190 if VERT else 40
ORDER = [("dawn", "清晨", "Dawn"), ("noon", "正午", "Noon"), ("rain", "阴雨", "Rain"),
         ("sunset", "黄昏", "Sunset"), ("night", "夜晚", "Night")]
XF = 18                                # 镜头间交叉淡化帧数
CARD_S, END_S = 11.0, 4.5              # 声明卡、片尾卡时长（秒）
STATEMENT = [
    "本视频为个人Minecraft搭建练习，参考首尔光化门广场世宗大王铜像（作者金永元）的公开资料进行风格化临摹，"
    "原作著作权归原作者及相关权利人所有。",
    "仅为学习交流展示，无任何商业用途。建筑造型已做个人风格化处理，不代表原作官方复刻。",
    "雕像模型由AI辅助生成，画面为三维渲染。",
]
BG = (14, 13, 12)

def font(size, wght):
    f = ImageFont.truetype(FONT, size)
    try: f.set_variation_by_axes([wght])
    except Exception: pass
    return f

def wrap(draw, text, f, maxw):
    lines, cur = [], ""
    for ch in text:
        if draw.textlength(cur + ch, font=f) > maxw:
            # 标点不放行首
            if ch in "，。、）；：" and cur:
                cur += ch; lines.append(cur); cur = ""; continue
            lines.append(cur); cur = ch
        else:
            cur += ch
    if cur: lines.append(cur)
    return lines

def make_card():
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    f = font(44 if VERT else 40, 400); fs = font(26, 400)
    maxw = 860 if VERT else 1240; x0 = (W - maxw) // 2
    nl = sum(len(wrap(d, p, f, maxw)) for p in STATEMENT)
    total = 80 + nl * (70 if VERT else 64) + (len(STATEMENT) - 1) * 26
    y = (H - total) // 2 + 80
    d.text((x0, y - 80), "声明", font=font(30, 600), fill=(200, 170, 110))
    d.line([(x0, y - 30), (x0 + 60, y - 30)], fill=(200, 170, 110), width=2)
    for para in STATEMENT:
        for ln in wrap(d, para, f, maxw):
            d.text((x0, y), ln, font=f, fill=(232, 228, 220)); y += 70 if VERT else 64
        y += 26
    return np.asarray(im, np.float32)

def make_end():
    im = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(im)
    t1 = "世宗大王像 · Minecraft 方块复刻"; t2 = "个人同人作品 · 非官方 · 无商业用途"
    f1, f2 = font(56 if VERT else 64, 500), font(30, 400)
    if VERT: t1 = t1.replace(" · ", "\n")
    y1 = H // 2 - (150 if VERT else 70)
    for i, ln in enumerate(t1.split("\n")):
        d.text(((W - d.textlength(ln, font=f1)) / 2, y1 + i * 84), ln, font=f1, fill=(236, 214, 160))
    y2 = y1 + (84 * len(t1.split("\n"))) + 20
    d.text(((W - d.textlength(t2, font=f2)) / 2, y2), t2, font=f2, fill=(170, 165, 158))
    return np.asarray(im, np.float32)

def caption_layer(cn, en):
    """场景字幕（左下）+ 常驻 AI 标识（右上）：返回 RGBA"""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    f1, f2, f3 = font(54, 500), font(26, 400), font(22, 400)
    x, y = (80, 200) if VERT else (96, H - 190)
    d.text((x + 2, y + 2), cn, font=f1, fill=(0, 0, 0, 110)); d.text((x, y), cn, font=f1, fill=(255, 250, 240, 235))
    d.line([(x, y + 82), (x + 46, y + 82)], fill=(255, 230, 180, 220), width=2)
    d.text((x, y + 96), en.upper(), font=f2, fill=(255, 250, 240, 200))
    tag = "AI辅助生成 · 三维渲染"
    tw = d.textlength(tag, font=f3)
    d.rounded_rectangle([W - tw - 70, TAG_Y, W - 40, TAG_Y + 42], 8, fill=(0, 0, 0, 90))
    d.text((W - tw - 55, TAG_Y + 7), tag, font=f3, fill=(255, 255, 255, 210))
    return np.asarray(im, np.float32)

def tag_only():
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(im); f3 = font(22, 400)
    if VERT:   # 竖屏顶部压一层渐暗，亮天空上的字幕才看得清
        for yy in range(480): d.line([(0, yy), (W, yy)], fill=(0, 0, 0, int(95 * (1 - yy / 480) ** 1.5)))
    tag = "AI辅助生成 · 三维渲染"; tw = d.textlength(tag, font=f3)
    d.rounded_rectangle([W - tw - 70, TAG_Y, W - 40, TAG_Y + 42], 8, fill=(0, 0, 0, 90))
    d.text((W - tw - 55, TAG_Y + 7), tag, font=f3, fill=(255, 255, 255, 210))
    return np.asarray(im, np.float32)

class Rain:
    """斜向雨丝：每帧向下移动，带一点长度和亮度的随机"""
    def __init__(self, n=900, seed=3):
        r = np.random.default_rng(seed)
        self.x = r.uniform(-200, W + 200, n); self.y = r.uniform(0, H, n)
        self.v = r.uniform(55, 95, n); self.l = r.uniform(25, 70, n); self.a = r.uniform(40, 110, n)
    def layer(self):
        im = Image.new("L", (W, H), 0); d = ImageDraw.Draw(im)
        for x, y, l, a in zip(self.x, self.y, self.l, self.a):
            d.line([(x, y), (x - l * 0.18, y + l)], fill=int(a), width=1)
        self.y += self.v; self.x -= self.v * 0.18
        m = self.y > H; self.y[m] -= H + 80; self.x[m] += np.random.uniform(-40, 40, m.sum())
        return np.asarray(im, np.float32)[..., None] / 255.0

def over(base, rgba, k=1.0):
    a = rgba[..., 3:4] / 255.0 * k
    return base * (1 - a) + rgba[..., :3] * a

def seg_frames(name):
    fs = sorted(os.listdir(os.path.join(SC, name)))
    return [os.path.join(SC, name, f) for f in fs]

def main():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p",
                           "-crf", "18", "-preset", "slow", "-movflags", "+faststart", OUT], stdin=subprocess.PIPE)
    def emit(a): ff.stdin.write(np.clip(a, 0, 255).astype(np.uint8).tobytes())
    black = np.zeros((H, W, 3), np.float32) + np.array(BG, np.float32)

    card = make_card(); n = int(CARD_S * FPS); fi, fo = 15, 20
    for i in range(n if not TEST else 1):
        k = min(1, i / fi, (n - 1 - i) / fo)
        emit(black * (1 - k) + card * k)

    segs = []
    for name, cn, en in ORDER:
        if os.path.isdir(os.path.join(SC, name)):
            segs.append((name, seg_frames(name), caption_layer(cn, en)))
    tag = tag_only()
    rain = Rain()
    prev_tail = None
    for si, (name, frames, cap) in enumerate(segs):
        if TEST: frames = frames[119:121]
        nf = len(frames)
        for i, p in enumerate(frames):
            img = np.asarray(Image.open(p).convert("RGB"), np.float32)
            if name == "rain":
                img = img * 0.97 + rain.layer() * np.array([200, 205, 215], np.float32) * 0.55
            # 字幕：入场 0.6 s 后淡入，结束前淡出
            t = i / FPS
            ck = np.clip((t - 0.6) / 0.5, 0, 1) * np.clip((nf - 1 - i - XF) / 15, 0, 1)
            img = over(img, tag)
            img = over(img, cap * np.array([1, 1, 1, 1], np.float32), ck) if ck > 0 else img
            if prev_tail is not None and i < XF:              # 和上一段交叉淡化
                k = (i + 1) / (XF + 1); img = prev_tail[i] * (1 - k) + img * k
            if si < len(segs) - 1 and i >= nf - XF and not TEST:
                if i == nf - XF: tail = []
                tail.append(img); continue                    # 尾巴留给下一段混合
            if si == 0 and i < 15 and not TEST:               # 第一段从黑场淡入
                img = black * (1 - i / 15) + img * (i / 15)
            emit(img)
        prev_tail = None if TEST else (tail if si < len(segs) - 1 else None)
        print("段落完成", name, nf, flush=True)

    end = make_end(); n = int(END_S * FPS)
    last = img
    for i in range(n if not TEST else 1):
        k = min(1, i / 20)
        fade_out = min(1, (n - 1 - i) / 25)
        emit((last * (1 - k) + end * k) * fade_out + black * (1 - fade_out))
    ff.stdin.close(); ff.wait()
    print("完成", OUT)

if __name__ == "__main__":
    if "card" in sys.argv:
        Image.fromarray(make_card().astype(np.uint8)).save("out/card_preview%s.png" % ("_v" if VERT else ""))
        Image.fromarray(make_end().astype(np.uint8)).save("out/end_preview%s.png" % ("_v" if VERT else ""))
        base = np.asarray(Image.open(("out/scv_test" if VERT else "out/sc_test") + "/rain/f0120.png").convert("RGB"), np.float32)
        r = Rain(); [r.layer() for _ in range(5)]
        img = base * 0.97 + r.layer() * np.array([200, 205, 215], np.float32) * 0.55
        img = over(over(img, tag_only()), caption_layer("阴雨", "Rain"))
        Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).save("out/caption_preview%s.png" % ("_v" if VERT else ""))
    else:
        main()
