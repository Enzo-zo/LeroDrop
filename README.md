# LeroDrop (V2.00)

> Crafted by koulero · [GitHub](https://github.com/Enzo-zo/LeroDrop)

一款面向 Windows 桌面端、兼具现代美学与工程效率的音视频下载与本地格式处理应用；采用 PyWebView + Windows WebView2 硬件加速界面，完整整合 `yt-dlp`、`SpotDL`、`Aria2c` 与 `FFmpeg`，开箱即用，支持中英文双语无缝切换。

A modern Windows desktop media downloader and local conversion studio powered by a hardware-accelerated PyWebView + WebView2 shell, unifying `yt-dlp`, `SpotDL`, `Aria2c`, and `FFmpeg` in one cohesive bilingual (**中文 / English**) workspace.

---

## 核心亮点 / Key Highlights

- **现代双主题桌面工作台 / Dual-Theme Flagship UI**
  - 原生级 **Obsidian 暗色** 与 **Porcelain 亮色** 主题体系，支持跟随 Windows 系统深浅色并同步调整 Windows 11 原生标题栏材质。
  - 可折叠左侧导航栏、Raycast 风格链接捕获栏、`Ctrl+K` 全局命令面板与后台剪贴板静默监听。
- **内置可视化「账户管理中心」 / Visual Account Management Center**
  - 预设 **12 个高频平台**（Bilibili、YouTube、YouTube Music、TikTok、X / Twitter、Instagram、抖音 / Douyin、SoundCloud、Twitch、Patreon、Bandcamp、Iwara），支持 YouTube 与 YouTube Music 共用 Google 登录态自动同步。
  - 末尾「+ 添加网站 / Add Website」支持任意站点与多域名匹配（自动抓取 Favicon 或首字母徽标兜底，持久化至 `cookies/custom_sites.json`）。
  - 轻量级 WebView2 内置登录与严格多因子校验（过滤 Cloudflare 等游客/风控 Cookie，仅保存真实有效会话）；同时保留手动导入 `cookies.txt` 与 Firefox 最高优先级覆盖选项。
- **四合一引擎深度整合 / 4-in-1 Media Engine Stack**
  - **`yt-dlp` 内核**：1000+ 站点支持，最高 4K/2K 画质选择、原声无损直出（`raw_m4a`）、SponsorBlock 跳过片段、按章节拆分，内置高可靠一键热更新与启动更新弹窗提醒。
  - **`SpotDL` 音乐引擎**：支持 Spotify 链接与 `"歌手 - 歌名"` 关键词直搜，自动抓取歌词（`.lrc`）与完整元信息。
  - **`Aria2c` 8 线程分片加速**：并发下载显著提速，直播流与异常场景自动平滑回退原生下载器。
  - **`FFmpeg` 格式转换工坊**：支持文件与文件夹原生拖放批处理，涵盖视频转码/无损换壳、音频提取、透明图转 JPG 自动补白底、奇分辨率修复及 256×256 `.ico` 图标裁剪生成。

---

## 快速使用 / Quick Start

1. 前往 [**Releases**](https://github.com/Enzo-zo/LeroDrop/releases) 下载最新版本压缩包并解压至任意目录。
2. 确保目录包含 `LeroDrop.exe`、`app.ico`、`aria2c.exe`、`ffmpeg.exe`、`ffprobe.exe` 及 `_internal/` 运行时目录。
3. 双击 `LeroDrop.exe` 即可运行；首次启动会在程序目录生成 `lerodrop_settings.json` 与 `lerodrop_history.json`（若存在旧版配置与历史文件将自动无损迁移）。

---

## 源码运行与打包 / Run from Source & Build

```bash
# 安装依赖 / Install dependencies
pip install yt-dlp spotdl pillow pywebview

# 将 aria2c.exe、ffmpeg.exe、ffprobe.exe 放入项目根目录或系统 PATH，然后启动：
python LeroDrop.py
```

使用 PyInstaller 打包桌面分发版：

```bash
pyinstaller --noconfirm --clean LeroDrop.spec
```

打包完成后产物位于 `dist\LeroDrop\LeroDrop.exe`，将 `app.ico`、`aria2c.exe`、`ffmpeg.exe`、`ffprobe.exe` 置于同级目录即可分发。
