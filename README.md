# LeroDrop

一款面向 Windows 桌面端的音视频下载与本地格式处理应用。基于 PyWebView 与 Windows WebView2 硬件加速界面构建，内置 `yt-dlp`、`SpotDL`、`Aria2c` 与 `FFmpeg` 四大引擎，支持简体中文与 English 实时切换，纯本地离线存储设置与账户凭证。

A Windows desktop media downloader and local format conversion studio powered by a PyWebView + Windows WebView2 interface, bundling `yt-dlp`, `SpotDL`, `Aria2c`, and `FFmpeg` with real-time bilingual (`简体中文` / `English`) switching.

---

## 核心功能

### 媒体下载与音乐直搜
- **多引擎自动识别与解析**：输入链接后自动分流至 `yt-dlp`（视频与常规音视频站点）或 `SpotDL`（Spotify 链接）；支持格式编码检测，一键查看视频所有可用画质/音轨流并复制 Format ID。
- **音乐关键词直搜与歌词抓取**：直接在输入框输入「歌手 - 歌名」即可由 SpotDL 匹配下载音频，并支持自动抓取同步 `.lrc` 歌词。
- **批量队列与多种录入方式**：顶部胶囊输入栏支持回车提交、按钮粘贴（`Ctrl+V`）及匹配平台 Cookie 状态实时标识；支持批量导入窗口（`Ctrl+B`，自动去重与粘贴剪贴板）、直接将 `.txt` 链接清单拖入主窗口批量读取、或开启后台剪贴板自动监听捕获媒体链接。
- **队列筛选与快捷控制**：支持按「全部 / 视频 / 音乐 / 进行中 / 已完成」五类视图筛选，卡片实时展示进度条、下载速度与剩余时间（ETA），提供悬停与右键菜单（打开文件、定位目录、重新下载、复制链接、移除），底部配备可展开的实时运行日志抽屉（`Ctrl+L`）。

### 画质、合集与元数据控制
- **清晰度与音频规格**：支持自动最高画质、`4K (2160P)`、`2K (1440P)`、`1080P`、`720P`、`480P`、最小体积，支持自动合并 MP4 与纯音频提取（可选保留原视频）；音频格式提供原声无损直出（`raw_m4a`）、`MP3`、`M4A`、`Opus`、`FLAC`，并支持最高 / 标准 / 省流量三档音质调节。
- **合集与内容切片**：支持勾选「仅下载单个视频」忽略列表，或自定义合集起止集数范围；支持开启 SponsorBlock 自动跳过片中赞助广告、片头、片尾与非音乐片段，以及按视频章节信息自动拆分保存为多段独立文件。
- **字幕、封面与文件归档**：支持下载人工字幕与自动生成字幕并内嵌至视频，支持下载并内嵌缩略图封面、写入音视频标签元数据及导出 `.info.json` 完整信息文件；支持分别配置常规下载目录与独立音乐输出目录，并提供「原视频/歌曲标题」或「自动序号」两种命名模式。

### 可视化账户管理中心
- **12 个常用平台预设**：内置 Bilibili、YouTube、YouTube Music、TikTok、X (Twitter)、Instagram、抖音（Douyin）、SoundCloud、Twitch、Patreon、Bandcamp、Iwara；其中 YouTube 与 YouTube Music 共用 Google 登录态并保持界面状态同步。
- **内置浏览器登录与 Cookie 防误判校验**：点击平台卡片可打开轻量级 WebView2 窗口登录并提取标准 Netscape 格式 Cookie 保存至本地 `cookies/` 目录；系统自动过滤 Cloudflare 等游客/风控 Cookie，结合核心认证字段、登录页跳转状态与窗口内人工确认完成校验，直接关闭窗口视为取消且不写入无效凭据。
- **自定义网站扩展**：卡片流末尾提供「+ 添加网站」入口，支持填写名称、登录网址与逗号分隔的多匹配域名，自动抓取网站 Favicon 或生成首字母图标并保存至 `cookies/custom_sites.json`。
- **手动 Cookie 覆盖选项**：偏好设置「网络与登录」页支持手动选择本地 `cookies.txt` 或自动读取本地 Firefox 浏览器登录态；若手动配置了 Cookie 来源，下载时将优先于账户管理中的保存记录生效。

### 格式转换工坊（FFmpeg）
- **拖放批处理与安全命名**：支持拖放或批量选择单个文件与整个文件夹加入队列（在其他页面拖入音视频或图片文件也会自动跳转并加载至格式工坊），转换结果默认输出到原文件同目录并自动追加 `_converted` 后缀（重名自动递增编号，不破坏源文件），亦可指定自定义统一输出目录。
- **三类丰富转换预设**：
  - 视频转换（8 项）：MP4 通用高清 H.264、MP4 无损极速换壳（不重编码）、MP4 社交压缩版（CRF 28）、MKV 多音轨/字幕封装、MOV、AVI、WEBM（VP9 + Opus）、动态 GIF（15fps 与 480px 限宽），编码转换自动补齐偶数分辨率避免失败。
  - 音频提取与转换（6 项）：MP3 320kbps / 128kbps、M4A（AAC 256k）、FLAC 无损、WAV 未压缩母带、OGG（Vorbis）。
  - 图片格式转换（5 项）：JPG（透明背景自动填充纯白底）、PNG（保留透明通道）、WEBP、BMP、ICO（自动缩放并居中裁剪为 256×256 Windows 图标）。

### 加速、网络与桌面体验
- **Aria2c 分片加速与传输策略**：内置 Aria2c 8 线程分片加速（遇到直播流链接或特定异常场景时自动回退至原生下载器确保成功率），支持 1–8 并发下载、已存在文件跳过/覆盖策略、带宽限速与自定义重试次数（默认 10 次）。
- **代理与请求伪装**：支持填写 HTTP / SOCKS5 代理地址与自定义 User-Agent，同时作用于下载内核、版本检测与自定义网站图标抓取。
- **现代双主题与效率快捷键**：提供 Porcelain 亮色、Obsidian 暗色与跟随系统三种外观，自动同步 Windows 11 标题栏质感；支持可折叠侧边导航栏（`Ctrl+S`）与 `Ctrl+K` 全局命令面板，内置四大引擎状态检测与 `yt-dlp` 内核版本检测/一键更新弹窗。

---

## 便携版下载与使用

前往 [**GitHub Releases**](https://github.com/Enzo-zo/LeroDrop/releases) 获取便携免安装发行版（内置完整 Python 运行环境与 `yt-dlp`、`SpotDL`、`Aria2c`、`FFmpeg` 四大组件，解压后即开即用，体积 `233.76 MB`）：

- **`LeroDrop-v2.00-Windows-x64.7z`**（`77.87 MB`）— LZMA2 压缩格式，下载体积更小（需使用 7-Zip、NanaZip 等解压）
- **`LeroDrop-v2.00-Windows-x64.zip`**（`102.94 MB`）— Windows 资源管理器原生可直接解压

解压后双击运行 `LeroDrop.exe`，程序将在同级目录纯本地读写 `lerodrop_settings.json`、`lerodrop_history.json` 与 `cookies/`。

---

## 源码运行与打包

```bash
# 安装运行与打包依赖
pip install pyinstaller pywebview pillow "yt-dlp[default]" spotdl

# 将 aria2c.exe、ffmpeg.exe、ffprobe.exe（及共享 *.dll）置于根目录或系统 PATH
python LeroDrop.py
```

使用 `--onedir` 目录模式构建便携包：

```bash
pyinstaller --noconfirm --clean LeroDrop.spec
```

---

Crafted by koulero · [github.com/Enzo-zo/LeroDrop](https://github.com/Enzo-zo/LeroDrop)
