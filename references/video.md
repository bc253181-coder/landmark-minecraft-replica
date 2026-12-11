# 展示视频：渲染、合成、配乐

## 渲染（`scenes.py`）
`blender -b -P scenes.py -- out/preview.ply 输出目录 场景名 [test] [vert]`
- 场景：dawn（太阳 5°/95°）、noon（62°/175°）、sunset（4°/250° 暖色）、rain（灰天、湿石头湿地面、太阳 0.5）、night（深蓝天，两侧暖色投光 1e7 W、42° 光锥，脸部补光 5e6，基座冷白洗墙灯 4e6、65°）。
- 每段 240 帧（8 秒，30 fps），各有自己的环绕机位（`PATH`，角度 -90° 是正前方）。中心 `C` 和高度按新地标改。
- 引擎：EEVEE Next，光追、GTAO、Nishita 天空，太阳方向和天空一致；合成器：雾（Mist pass 混色）、Fog Glow、轻微镜头畸变。金属感由顶点色饱和度驱动（高饱和 = 铜金，有金属光泽；石头不带）。
- `test` 只渲第 1/120/240 帧，先拼一张小样表看构图，再全量渲（RTX 4070：竖屏 1200 帧约 15 分钟）。
- 竖屏 `vert`：1080×1920，焦距 ×1.25（×1.45 太紧，近景会裁掉手臂）。

## 合成（`composite.py`）
`python composite.py 输出.mp4 [test] [vert]`
- 顺序：声明卡（11 秒）→ 清晨 → 正午 → 阴雨 → 黄昏 → 夜晚 → 片尾卡（4.5 秒）。镜头之间交叉淡化 18 帧。
- 字幕：中文场景名 + 英文小字；横屏放左下，竖屏放左上（y=200）；角标"AI辅助生成 · 三维渲染"常驻右上（竖屏 y=190）。竖屏顶部压一层渐暗，避免亮天空吃字。
- 阴雨段叠加 PIL 画的斜向雨丝。
- 字体：`fonts/NotoSansSC-VF.otf`、`NotoSansKR-VF.ttf`（OFL，附 OFL.txt）。
- 声明卡文字用用户最终确认的版本；不要替用户写"著作权归某机构"之类没核实的说法（世宗像的修正版只写"原作著作权归原作者及相关权利人所有"）。

## 配乐
- ACE-Step 1.5（MIT，本机）：本机克隆的 `ACE-Step-1.5/`，用它自己的 `.venv\Scripts\python.exe` 跑（没有 uv）。参考脚本 `gen_sejong.py`：两种风格 × 两个种子，56 秒，66 BPM。
- 风格写法示例（韩国宫廷）：dignified Korean traditional court music fusion, gayageum plucked melody and daegeum bamboo flute, slow majestic orchestral strings, soft deep buk drum, solemn, reverent, cinematic。
- 先出样品给用户挑，再混音：
  `ffmpeg -i 视频 -i 音乐.flac -map 0:v -map 1:a -c:v copy -af "afade=t=in:d=1,afade=t=out:st=<时长-3>:d=3,loudnorm=I=-14:TP=-1.5:LRA=11" -c:a aac -b:a 192k -shortest 输出.mp4`
- 母带和留证（模型、种子、风格描述、日期）写进发布资料。

## 检查
- 每个成片抽 5–7 帧拼图看一遍（字幕可读、没有压主体、淡入淡出正常），`ebur128` 量响度。
