# landmark-minecraft-replica

A [Claude Code](https://claude.com/claude-code) skill that turns photos of a real landmark, statue or building into a giant Minecraft block replica, and carries it through to a shader-style showcase video and a free game release package.

把真实地标、雕像、建筑的照片做成 Minecraft 巨型方块复刻，再一路做到光影展示片和免费游戏发布包的 Claude Code skill。

> **NOT AN OFFICIAL MINECRAFT PRODUCT. NOT APPROVED BY OR ASSOCIATED WITH MOJANG OR MICROSOFT.**

## Demo / 演示

Videos made with this workflow (King Sejong statue, Seoul; non-commercial fan work):

- Showcase, 16:9: https://www.youtube.com/watch?v=wNEzGv75nog
- Shorts, 9:16: https://www.youtube.com/shorts/bxZYlfWdXYU

## What it does / 流程

1. Photo → mesh with a **locally installed** [Hunyuan3D-2](https://github.com/Tencent-Hunyuan/Hunyuan3D-2), with detail parts (head, hands) generated separately and swapped in.
2. Mesh → voxels, coloured by curvature and photo tone (`build.py`), checked by `qa.py` (one connected body, no floating blocks).
3. Export: Bedrock `.mcstructure` tiles + behaviour pack functions, `.mcworld`, `.mcaddon`, and Java Sponge `.schem` (`export.py`, hand-written little-endian NBT, no paid tools).
4. Preview renders in Blender and side-by-side checks against the reference photos.
5. Showcase video: five times of day / weather in Blender EEVEE, landscape 16:9 and vertical 9:16 (Shorts), statement card, AI label, music mix at -14 LUFS.
6. Publishing notes: YouTube compliance checklist, release package layout, platform notes (MCPEDL, CurseForge, Planet Minecraft).

The reference implementation was a replica of the King Sejong statue in Seoul (38 blocks per metre, about 2.1 million blocks). **No statue data, photos, meshes or renders are included in this repository**, only the workflow and scripts.

`SKILL.md` and `references/` are written in Chinese.

## Install / 安装

Copy this folder to `~/.claude/skills/landmark-minecraft-replica/`. Claude Code picks it up when you ask for something like "turn this statue into Minecraft blocks".

把整个文件夹复制到 `~/.claude/skills/landmark-minecraft-replica/` 即可。

Do not run the scripts inside the skill folder: copy `scripts/` into your own project folder first, then go through the "必改清单" (must-change list) in `SKILL.md`. In particular, change the two `uuid5` seed strings in `export.py`, or your pack will clash with other packs made from these scripts.

## Requirements / 依赖

- Windows was used for development; Linux and macOS have not been tested.
- Python 3.12, CUDA PyTorch (an 8 GB GPU was enough), `trimesh`, `scipy`, `numpy`, `Pillow`.
- Hunyuan3D-2 source and weights, installed by you. Set `LMR_TOOLS` to choose the model cache folder (default `./tools`).
- Blender 4.2, FFmpeg. Optional: ACE-Step 1.5 for music.
- Fonts: Noto / Source Han (SIL OFL) only.
- Environment variables: `LMR_AUTHOR` (pack author name), `BDS_DIR` (Bedrock Dedicated Server, optional test).

## Third-party licences you must check yourself / 第三方许可

- **Hunyuan3D-2** is under the *Tencent Hunyuan 3D 2.0 Community License*. Its territory **excludes the European Union, the United Kingdom and South Korea**, it bars using outputs to train other AI models, and services with over 1 million monthly active users need a separate licence from Tencent. This repository does not include the model; read the licence before you install it.
- **Statues and buildings** can still be under copyright. Check the "works in public places" rule of the country where the work stands. The reference project was published non-commercially with no monetisation for this reason.
- **Minecraft**: follow the Minecraft Usage Guidelines. Do not use official logos, do not say "official", do not charge for content.
- Disclose AI assistance where the platform requires it.

## Status / 现状（如实）

- Verified: the Sejong build passed `qa.py`, the `.mcstructure` files were read back and checked, the videos were rendered and published.
- Tested on the official Bedrock Dedicated Server 1.26.70: the release `.mcworld` loads, all 7 functions run, and a per-tile spot check of 2,880 blocks across all 72 tiles matched the design with 0 mismatches. This test caught a real bug (a `[` in `say` text made every function fail to load) that is now fixed.
- **Not tested**: how it looks in a real Minecraft client; Java Edition `.schem` import; running the whole pipeline on a second landmark. Expect some hard-coded values that still need to move into the must-change list.

## License

GPL-3.0-or-later (the Blender scripts use the `bpy` API). See `LICENSE`.
