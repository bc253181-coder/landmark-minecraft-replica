# 打包公开发布版：python make_release.py  → out/release/
#   基岩版 .mcaddon / .mcworld（带图标、中英名称）、Java .schem、发布页用图、合集 zip
import json, os, shutil, zipfile
from PIL import Image, ImageDraw, ImageFont

V = "1.0.0"
STAGE, OUT = "out/deliver/_stage", "out/release"
NAME = "King Sejong Statue · 世宗大王像 (Fan Build)"
DESC = ("Block replica of the King Sejong statue, Gwanghwamun, Seoul. Non-commercial fan work, not official. "
        "光化门世宗大王像方块复刻，个人同人作品，非官方。")
FONT = "fonts/NotoSansSC-VF.otf"

def font(size, w):
    f = ImageFont.truetype(FONT, size)
    try: f.set_variation_by_axes([w])
    except Exception: pass
    return f

def crop(img, w, h, cx=0.5, cy=0.5):
    """按目标比例裁切再缩放；cx/cy 是保留区域的中心（0~1）"""
    W, H = img.size; r = w / h
    cw, ch = (W, int(W / r)) if W / H < r else (int(H * r), H)
    x = min(max(int(cx * W - cw / 2), 0), W - cw); y = min(max(int(cy * H - ch / 2), 0), H - ch)
    return img.crop((x, y, x + cw, y + ch)).resize((w, h), Image.LANCZOS)

def images(dst):
    os.makedirs(dst, exist_ok=True)
    sc = lambda s, f: Image.open(f"out/sc/{s}/f{f:04d}.png").convert("RGB")
    # 封面：黄昏镜头 + 标题（左下，避开雕像）
    cov = sc("sunset", 200).copy(); d = ImageDraw.Draw(cov, "RGBA")
    for y in range(600, 1080): d.line([(0, y), (1920, y)], fill=(0, 0, 0, int(150 * ((y - 600) / 480) ** 1.4)))
    d.text((90, 700), "King Sejong", font=font(84, 600), fill=(255, 244, 222))      # 标题放在雕像左边，不压到雕像
    d.text((90, 800), "Statue", font=font(84, 600), fill=(255, 244, 222))
    d.text((92, 925), "世宗大王像 · Block Replica", font=font(36, 400), fill=(236, 214, 160))
    d.text((92, 975), "Fan Build · Bedrock & Java", font=font(36, 400), fill=(236, 214, 160))
    cov.save(f"{dst}/cover_1920x1080.jpg", quality=92)
    # 截图（16:9，1920x1080）
    for i, (s, f) in enumerate([("dawn", 200), ("noon", 240), ("rain", 200), ("sunset", 120), ("night", 160)], 1):
        sc(s, f).save(f"{dst}/screenshot_{i}_{s}.jpg", quality=90)
    for n in ["02_front_left45", "08b_face_34", "11_inscription", "12_aerial"]:
        crop(Image.open(f"out/deliver/previews/{n}.png").convert("RGB"), 1920, 1080).save(f"{dst}/detail_{n.split("_", 1)[1]}.jpg", quality=90)
    # 方形图标：夜景竖屏镜头里的上半身
    src = Image.open("out/sc_v/sunset/f0150.png").convert("RGB")   # 夜景脸部过曝，用黄昏
    icon = crop(src, 512, 512, 0.5, 0.36)
    icon.save(f"{dst}/logo_512.png"); icon.resize((400, 400), Image.LANCZOS).save(f"{dst}/logo_400.png")
    return icon

def zipdir(src, dst, prefix=""):
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _, fs in os.walk(src):
            for f in fs:
                p = os.path.join(root, f)
                z.write(p, os.path.join(prefix, os.path.relpath(p, src)).replace("\\", "/"))

def main():
    if os.path.isdir(OUT): shutil.rmtree(OUT)
    tmp = os.path.join(OUT, "_tmp"); os.makedirs(tmp)
    icon = images(os.path.join(OUT, "images"))

    bp = os.path.join(tmp, "sejong_bp"); shutil.copytree(os.path.join(STAGE, "sejong_bp"), bp)
    m = json.load(open(os.path.join(bp, "manifest.json"), encoding="utf-8"))
    m["header"]["name"] = NAME; m["header"]["description"] = DESC
    m["metadata"] = {"authors": [os.environ.get("LMR_AUTHOR", "YOUR_NAME")], "license": "Free for personal, non-commercial use. Do not re-upload or sell."}
    json.dump(m, open(os.path.join(bp, "manifest.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    icon.resize((256, 256), Image.LANCZOS).save(os.path.join(bp, "pack_icon.png"))

    world = os.path.join(tmp, "world"); shutil.copytree(os.path.join(STAGE, "world"), world)
    shutil.rmtree(os.path.join(world, "behavior_packs", "sejong_bp")); shutil.copytree(bp, os.path.join(world, "behavior_packs", "sejong_bp"))
    open(os.path.join(world, "levelname.txt"), "w", encoding="utf-8").write("King Sejong Statue 世宗大王像")
    crop(Image.open("out/sc/sunset/f0200.png").convert("RGB"), 800, 450).save(os.path.join(world, "world_icon.jpeg"), quality=88)

    tag = V.rsplit(".", 1)[0]
    zipdir(bp, os.path.join(OUT, f"SejongStatue_Bedrock_v{tag}.mcaddon"), "sejong_bp")
    zipdir(world, os.path.join(OUT, f"SejongStatue_Bedrock_World_v{tag}.mcworld"))
    shutil.copy("out/deliver/sejong_statue_java.schem", os.path.join(OUT, f"SejongStatue_Java_v{tag}.schem"))
    for f in ["INSTALL.md", "发布页文案.md"]:
        if os.path.exists(os.path.join("release_docs", f)): shutil.copy(os.path.join("release_docs", f), OUT)
    shutil.rmtree(tmp)

    # 合集 zip（CurseForge / Planet Minecraft 用）：三个游戏文件 + 安装说明
    allzip = os.path.join(OUT, f"SejongStatue_v{tag}_All.zip")
    with zipfile.ZipFile(allzip, "w", zipfile.ZIP_DEFLATED) as z:
        for f in os.listdir(OUT):
            if f.endswith((".mcaddon", ".mcworld", ".schem")) or f.startswith("INSTALL"):
                z.write(os.path.join(OUT, f), f)
    for f in sorted(os.listdir(OUT)): print(f, os.path.getsize(os.path.join(OUT, f)) if os.path.isfile(os.path.join(OUT, f)) else "")

if __name__ == "__main__":
    main()
