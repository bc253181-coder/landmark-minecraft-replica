# 发布：YouTube 横版 / Shorts、游戏发布包

## 合规（发布前对照）
- 公共场所雕像/建筑：查所在国著作权法的"公共场所美术作品"条款。韩国第 35 条允许非商业复制，但"以销售复制品为目的"除外 → 不开变现、不收费。仍在保护期的雕塑都按这个保守处理。
- 简介写清：个人同人作品、非官方、原作者姓名、AI 辅助（网格生成工具名）、画面是三维渲染（不是实拍航拍，也不是游戏录屏）、配乐是 AI 原创。
- YouTube 设置：非儿童内容；"经过修改或合成的内容"选否（明显风格化，不像真实场景）；先"不公开"，用户确认后再改公开。
- Minecraft：不用官方 logo，不写 official，不收费，不加付费墙。

## 上传 YouTube 的做法
1. 内置浏览器（Claude_Browser）没有选文件的工具 → 用 Claude in Chrome。
2. `request_directory` 授权成片所在文件夹，否则 `file_upload` 会拒绝。
3. `file_upload` 单次 ≤10 MB → 先压：
   `ffmpeg -i in.mp4 -c:v libx265 -b:v 1300k -x265-params pass=1 -an -f null NUL` 然后 pass=2，加 `-tag:v hvc1 -c:a aac -b:a 128k -movflags +faststart`。53 秒 1080p 约 9.5 MB。
4. Chrome 默认登录的可能不是频道账号→ 让用户切换，核对频道名再继续。
5. Studio 上传对话框里用 JS 填表（稳定选择器）：
   - 标题 `ytcp-uploads-dialog #title-textarea #textbox`、简介 `#description-textarea #textbox`：`focus()` → `execCommand('selectAll')` → `execCommand('insertText', false, 文本)`。
   - 非儿童 `tp-yt-paper-radio-button[name="VIDEO_MADE_FOR_KIDS_NOT_MFK"]`；点 `#toggle-button` 展开后，修改内容选否 `[name="VIDEO_HAS_ALTERED_CONTENT_NO"]`。
   - 标签：`ytcp-free-text-chip-bar input` 填逗号分隔的值后发 Enter 键事件。
   - 用 `#next-button` 走到"公开范围"，选 `[name="UNLISTED"]` 或 `[name="PUBLIC"]`，`#done-button` 保存。
6. 保存/发布是对外动作：除非用户明确说"直接发"，先把标题、简介、公开范围、频道列给用户确认。
7. 发完到视频编辑页确认公开范围，把链接记进发布资料。
- Shorts：竖屏、≤3 分钟、标题带 `#Shorts`，简介附横版链接。

## 游戏发布包（`make_release.py`）
- 输出 `out/release/`：`.mcaddon`（压缩包里带包文件夹名）、`.mcworld`（带 `world_icon.jpeg`、改中英世界名）、`.schem`、合集 `_All.zip`、`INSTALL.md`、`发布页文案.md`、`images/`（1920×1080 封面、400/512 方形图标、5 张时段截图、细节图）。
- manifest：中英名称和简介、`metadata.authors`、`metadata.license`（"Free for personal, non-commercial use. Do not re-upload or sell."——别用 CC 许可，因为原作著作权不归我们）、256×256 `pack_icon.png`。
- 文案源文件放项目的 `release_docs/`，模板参考世宗像项目。注意尺寸用词：38 格/米不是 1:1，别写"1:1 scale"。
- 平台：MCPEDL（基岩版 Maps/Addons）、CurseForge（基岩版 Addons/Worlds，Java Worlds）、Planet Minecraft（Projects → Land Structure）。官方 Marketplace 只有签约伙伴、而且收费，不适用。
- 前提：用户在真游戏里测过（导入、命令跑完、外观正常）。账号、密码、同意条款都是用户的事；登录后选文件、填表可以代劳，提交前给用户确认。
