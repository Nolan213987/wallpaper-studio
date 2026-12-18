# Wallpaper Studio · 壁纸工坊

把一张原图做成手机、平板、电脑和手表壁纸，再用最终壁纸生成六张 3:4 展示图。横图、竖图、方图可以混合批处理。每期分别交付壁纸包与展示包。

**[复制链接安装](#复制链接安装)** · [效果展示](#效果展示) · [打开 Skill 安装目录](./skills/wallpaper-studio) · [查看完整指令](./skills/wallpaper-studio/SKILL.md) · [查看处理流程](./skills/wallpaper-studio/references/production.md)

## 效果展示

**头像和署名可分别自定义。** 你可以把示例中的圆形头像和「Nolan」都换成自己的，只用其中一项，或两项都不放。默认两项都关闭，设置后也只显示在展示图上，四张纯壁纸不带头像和署名。

把原图和头像一起发给 Agent，试试这句话。

> 用壁纸工坊处理第一张图。把第二张图裁成圆形头像，署名用「云间」。封面和手机页显示头像与署名，电脑显示器底座只放署名。

每组第一排是封面、手机和宽屏手机，第二排是折叠屏、全家桶和电脑。点击图片可放大查看。

### 001 · 月下归航

从一张 1920 × 1080 的横图出发，手机竖屏向上延展夜空，为锁屏时间留出空间，船身和倒影仍在画面里。电脑横屏保留了两侧开阔的海面。

<p align="center">
  <a href="docs/examples/001-moon-ship/01-cover.jpg"><img src="docs/examples/001-moon-ship/01-cover.jpg" alt="月下归航 · 带圆形头像和 Nolan 署名的封面" width="32%"></a>
  <a href="docs/examples/001-moon-ship/02-phone.jpg"><img src="docs/examples/001-moon-ship/02-phone.jpg" alt="月下归航 · 带头像和署名的手机锁屏预览" width="32%"></a>
  <a href="docs/examples/001-moon-ship/03-wide.jpg"><img src="docs/examples/001-moon-ship/03-wide.jpg" alt="月下归航 · 宽屏手机锁屏" width="32%"></a>
</p>

<p align="center">
  <a href="docs/examples/001-moon-ship/04-fold-pair.jpg"><img src="docs/examples/001-moon-ship/04-fold-pair.jpg" alt="月下归航 · 折叠屏内外屏对照" width="32%"></a>
  <a href="docs/examples/001-moon-ship/05-collection.jpg"><img src="docs/examples/001-moon-ship/05-collection.jpg" alt="月下归航 · 笔记本、平板、手表和手机全家桶" width="32%"></a>
  <a href="docs/examples/001-moon-ship/06-desktop.jpg"><img src="docs/examples/001-moon-ship/06-desktop.jpg" alt="月下归航 · 带 Nolan 署名的电脑显示器" width="32%"></a>
</p>

### 002 · 莲间相逢

这张 1200 × 674 的横图里，两个人物分居左右。手机竖屏延展天空和莲池，保留两人的对视与伸出的手。电脑横屏保留右上角的「阴阳师」题字。

<p align="center">
  <a href="docs/examples/002-lotus/01-cover.jpg"><img src="docs/examples/002-lotus/01-cover.jpg" alt="莲间相逢 · 带圆形头像和 Nolan 署名的封面" width="32%"></a>
  <a href="docs/examples/002-lotus/02-phone.jpg"><img src="docs/examples/002-lotus/02-phone.jpg" alt="莲间相逢 · 带头像和署名的手机锁屏预览" width="32%"></a>
  <a href="docs/examples/002-lotus/03-wide.jpg"><img src="docs/examples/002-lotus/03-wide.jpg" alt="莲间相逢 · 宽屏手机锁屏" width="32%"></a>
</p>

<p align="center">
  <a href="docs/examples/002-lotus/04-fold-pair.jpg"><img src="docs/examples/002-lotus/04-fold-pair.jpg" alt="莲间相逢 · 折叠屏内外屏对照" width="32%"></a>
  <a href="docs/examples/002-lotus/05-collection.jpg"><img src="docs/examples/002-lotus/05-collection.jpg" alt="莲间相逢 · 笔记本、平板、手表和手机全家桶" width="32%"></a>
  <a href="docs/examples/002-lotus/06-desktop.jpg"><img src="docs/examples/002-lotus/06-desktop.jpg" alt="莲间相逢 · 带 Nolan 署名的电脑显示器" width="32%"></a>
</p>

两组案例仅用于演示壁纸适配和样机排版。「原创持续更新」是模板文案，原画权利归各自权利人，案例不提供原图或商用授权。

## 复制链接安装

复制下面这个目录地址。安装时需要一起取得脚本、依赖清单和配方文档。

```text
https://github.com/Nolan213987/wallpaper-studio/tree/main/skills/wallpaper-studio
```

### 交给 Codex

复制整段，发给 Codex 即可。

```text
请用 $skill-installer 安装下面的 GitHub Skill。
https://github.com/Nolan213987/wallpaper-studio/tree/main/skills/wallpaper-studio
安装后请检查 Python、依赖和中文字体，并运行自检。如已有同名 Skill，请保留现有版本并告诉我。
```

### 使用 Skills CLI

在有 Node.js、npx 和 Git 的电脑上运行下面的命令。按提示选择 Agent 和安装位置。

```sh
npx skills add https://github.com/Nolan213987/wallpaper-studio/tree/main/skills/wallpaper-studio
```

也可以直接指定一个 Agent。默认装到当前项目，需要个人全局安装时加上 `-g`。

```sh
npx skills add Nolan213987/wallpaper-studio -a claude-code
npx skills add Nolan213987/wallpaper-studio -a cursor
npx skills add Nolan213987/wallpaper-studio -a codex
```

只想检查能否识别时，使用 `npx skills add Nolan213987/wallpaper-studio --list`。安装后按客户端提示刷新或重新开启会话。支持范围和参数见 [Skills CLI 文档](https://github.com/vercel-labs/skills/blob/main/docs/commands.md) 和 [OpenAI Skills 安装说明](https://github.com/openai/skills)。

## 第一次使用

Agent 需要能够读写本地文件和运行 Python。安装器会复制 Skill 文件，运行环境还需要 Python 3.11 或更高版本、Pillow、NumPy 及中文字体。中文字体可用微软雅黑、苹方或 Noto Sans CJK。可以直接让 Agent 在独立虚拟环境中安装 [依赖](./skills/wallpaper-studio/requirements.txt) 并验证。手动执行时，在安装后的 `wallpaper-studio` 目录内运行以下命令，部分系统需将 `python` 换成 `python3`。

```sh
python -m pip install -r requirements.txt
python -B scripts/selfcheck.py
```

上传原图后，可以直接这样说。

> 用壁纸工坊把这张图做成四张纯壁纸和六张展示图。保留主要人物，头像和署名都不放。

> 第一张是原图，第二张是头像。展示图用圆形头像，署名「云间」。买家壁纸保持干净。

> 批量处理这个文件夹，从第 007 期开始，每期分别打包。只在展示图上署名「山海」。

## 每期收到什么

| 文件 | 内容 |
| --- | --- |
| `001-wallpapers.zip` | 4 张纯壁纸，手机 3000 × 6500、平板与折叠屏 4096 × 4096、电脑 5120 × 2880、手表 1440 × 1800 |
| `001-showcase.zip` | 6 张 1179 × 1572 商品图，依次为封面、手机、宽屏手机、折叠内外屏、全家桶、电脑 |
| `review/` | 取景检查、原尺寸细节和展示总览，供制作者核对 |

默认不添加头像和署名。两项可分别启用，头像会裁成圆形，姓名可以用中文或英文。个人资料保存在 Skill 目录之外。预览使用实际导出的壁纸，不把样机边框、时间和署名写进买家壁纸。

## 适用范围

- 裁切、排版、自检和打包由本地脚本完成。主体判断由 Agent 结合原图执行。
- 当直接裁切会截断主体时，脚本会生成扩图引导图。补画需要宿主提供图片编辑能力，或由用户提供额外底图。缺少合适素材时会保留待补项目。
- 高清导出尺寸不会自动增加低分辨率原图的纹理。样机是效果模拟，真实锁屏取景可能有差异。
- 使用自己的作品或获得许可的图片。公开分享前，请检查图片和文档，避免上传头像源文件、个人配置、未获准公开的素材或访问凭证。

本项目采用 [Agent Skills 目录格式](https://agentskills.io/specification)。
