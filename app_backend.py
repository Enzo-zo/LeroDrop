#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LeroDrop - Zero-Tkinter Core Services, Download Engine, Converter, Updater & Account Manager."""

import base64
import ctypes
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import urlsplit

# Lock working directory to app folder (compatible with source and PyInstaller frozen bundle)
_APP_DIR = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, 'frozen', False) else __file__))
os.chdir(_APP_DIR)
if _APP_DIR not in os.environ.get('PATH', ''):
    os.environ['PATH'] = _APP_DIR + os.pathsep + os.environ.get('PATH', '')

_RESOURCE_DIR = getattr(sys, '_MEIPASS', _APP_DIR)
UI_DIR = os.path.join(_RESOURCE_DIR, 'ui')
if not os.path.isdir(UI_DIR):
    UI_DIR = os.path.join(_APP_DIR, 'ui')

APP_NAME = "LeroDrop"
APP_VERSION = "V2.00"
GITHUB_REPO_URL = "https://github.com/Enzo-zo/LeroDrop"
IS_WINDOWS = os.name == 'nt'
CREATION_FLAGS = subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0

AUTO_UPDATE_YTDLP = False
PROMPT_UPDATE_YTDLP = True

SETTINGS_FILE = os.path.join(_APP_DIR, 'lerodrop_settings.json')
HISTORY_FILE = os.path.join(_APP_DIR, 'lerodrop_history.json')
_LEGACY_SETTINGS_FILE = os.path.join(_APP_DIR, 'YT-DLP_Manager_settings.json')
_LEGACY_HISTORY_FILE = os.path.join(_APP_DIR, 'YT-DLP_Manager_history.json')
COOKIES_DIR = os.path.join(_APP_DIR, 'cookies')
UI_CACHE_DIR = os.path.join(_APP_DIR, '.ui_cache')


def migrate_legacy_data_files(
    settings_file=None,
    history_file=None,
    legacy_settings_file=None,
    legacy_history_file=None,
):
    """Migrate legacy settings/history JSON files into LeroDrop filenames if target does not exist."""
    pairs = [
        (legacy_settings_file or _LEGACY_SETTINGS_FILE, settings_file or SETTINGS_FILE),
        (legacy_history_file or _LEGACY_HISTORY_FILE, history_file or HISTORY_FILE),
    ]
    migrated = []
    for src, dst in pairs:
        if not src or not dst:
            continue
        if os.path.abspath(src) == os.path.abspath(dst):
            continue
        if os.path.isfile(dst) or not os.path.isfile(src):
            continue
        try:
            dst_dir = os.path.dirname(os.path.abspath(dst))
            if dst_dir:
                os.makedirs(dst_dir, exist_ok=True)
            try:
                os.replace(src, dst)
            except Exception:
                shutil.copy2(src, dst)
                os.remove(src)
            migrated.append((src, dst))
        except Exception:
            pass
    return migrated


def _resolve_console_python(python_exe=None):
    """Map pythonw.exe to sibling python.exe on Windows so subprocess stdout/stderr work."""
    py = python_exe or sys.executable
    if not py:
        return py
    if IS_WINDOWS and os.path.basename(py).lower() == 'pythonw.exe':
        console_py = os.path.join(os.path.dirname(py), 'python.exe')
        if os.path.isfile(console_py):
            return console_py
    return py


def _get_local_ytdlp_exe():
    """Find adjacent standalone yt-dlp.exe for portable hot-updates."""
    exe_name = 'yt-dlp.exe' if IS_WINDOWS else 'yt-dlp'
    candidate = os.path.join(_APP_DIR, exe_name)
    return candidate if os.path.isfile(candidate) else None


def ytdlp_base_cmd():
    """Return yt-dlp invocation args (local yt-dlp.exe -> frozen internal -> PATH -> python -m)."""
    local_exe = _get_local_ytdlp_exe()
    if local_exe:
        return [local_exe]
    if getattr(sys, 'frozen', False):
        return [sys.executable, '--internal-ytdlp']
    exe = shutil.which('yt-dlp')
    if exe:
        return [exe]
    return [_resolve_console_python(sys.executable), '-m', 'yt_dlp']


def _find_bundled_exe(exe_stem, extra_dirs=None):
    """Search app dir, executable dir, extra_dirs, _MEIPASS, cwd, and PATH for an executable."""
    exe_name = f"{exe_stem}.exe" if IS_WINDOWS else exe_stem
    search_dirs = [_APP_DIR]
    if getattr(sys, 'frozen', False):
        search_dirs.append(os.path.dirname(os.path.abspath(sys.executable)))
    if extra_dirs:
        search_dirs.extend(extra_dirs)
    meipass = getattr(sys, '_MEIPASS', '')
    if meipass:
        search_dirs.append(meipass)
    search_dirs.append(os.getcwd())

    seen = set()
    for folder in search_dirs:
        if not folder or folder in seen:
            continue
        seen.add(folder)
        candidate = os.path.join(folder, exe_name)
        if os.path.isfile(candidate):
            return candidate
    return shutil.which(exe_stem) or shutil.which(exe_name)


def get_aria2c_path():
    return _find_bundled_exe('aria2c')


def get_ffmpeg_path():
    return _find_bundled_exe('ffmpeg', extra_dirs=[os.path.join(_APP_DIR, 'ffmpeg')])


def get_ffprobe_path():
    return _find_bundled_exe('ffprobe', extra_dirs=[os.path.join(_APP_DIR, 'ffmpeg')])


def get_app_icon_path():
    """Locate app.ico across _MEIPASS, executable dir, script dir, and _APP_DIR."""
    search_dirs = []
    meipass = getattr(sys, '_MEIPASS', '')
    if meipass:
        search_dirs.append(meipass)
    if getattr(sys, 'executable', None):
        search_dirs.append(os.path.dirname(os.path.abspath(sys.executable)))
    search_dirs.append(os.path.dirname(os.path.abspath(__file__)))
    search_dirs.append(_APP_DIR)

    seen = set()
    for folder in search_dirs:
        if not folder or folder in seen:
            continue
        seen.add(folder)
        candidate = os.path.join(folder, 'app.ico')
        if os.path.isfile(candidate):
            return candidate
    return None


def _is_progress_line(text):
    if '[download]' in text and '%' in text:
        return True
    return bool(re.search(r'\[#\S+.*\(\d+(?:\.\d+)?%\).*\]', text))


def _subprocess_utf8_env():
    env = os.environ.copy()
    env['PYTHONIOENCODING'] = 'utf-8'
    env['PYTHONUTF8'] = '1'
    return env


def _run_subprocess(cmd, **kwargs):
    opts = {
        'capture_output': True,
        'text': True,
        'encoding': 'utf-8',
        'errors': 'replace',
        'env': _subprocess_utf8_env(),
        'creationflags': CREATION_FLAGS,
    }
    opts.update(kwargs)
    return subprocess.run(cmd, **opts)


def create_subprocess(cmd, shell=False, timeout=None):
    return subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        encoding="utf-8",
        errors="replace",
        env=_subprocess_utf8_env(),
        universal_newlines=True,
        creationflags=CREATION_FLAGS,
        shell=shell,
    )


def open_directory_cross_platform(directory):
    if not directory or not os.path.exists(directory):
        return False
    if IS_WINDOWS:
        os.startfile(directory)
    else:
        subprocess.run(['open' if sys.platform == 'darwin' else 'xdg-open', directory])
    return True


def open_file_cross_platform(filepath):
    if not filepath or not os.path.isfile(filepath):
        return False
    if IS_WINDOWS:
        os.startfile(filepath)
    else:
        subprocess.run(['open' if sys.platform == 'darwin' else 'xdg-open', filepath])
    return True


def reveal_in_explorer(filepath):
    if not filepath or not os.path.exists(filepath):
        return False
    if IS_WINDOWS:
        subprocess.Popen(['explorer', '/select,', os.path.normpath(filepath)], creationflags=CREATION_FLAGS)
    else:
        open_directory_cross_platform(os.path.dirname(filepath))
    return True


class WinClipboard:
    """Thread-safe native Win32 Unicode clipboard access without Tkinter."""

    CF_UNICODETEXT = 13
    GMEM_MOVEABLE = 0x0002

    @classmethod
    def get_text(cls):
        if not IS_WINDOWS:
            return ''
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        user32.OpenClipboard.argtypes = [ctypes.c_void_p]
        user32.OpenClipboard.restype = ctypes.c_bool
        user32.IsClipboardFormatAvailable.argtypes = [ctypes.c_uint]
        user32.IsClipboardFormatAvailable.restype = ctypes.c_bool
        user32.GetClipboardData.argtypes = [ctypes.c_uint]
        user32.GetClipboardData.restype = ctypes.c_void_p
        user32.CloseClipboard.restype = ctypes.c_bool
        kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalUnlock.restype = ctypes.c_bool

        if not user32.IsClipboardFormatAvailable(cls.CF_UNICODETEXT):
            return ''
        if not user32.OpenClipboard(None):
            return ''
        try:
            handle = user32.GetClipboardData(cls.CF_UNICODETEXT)
            if not handle:
                return ''
            ptr = kernel32.GlobalLock(handle)
            if not ptr:
                return ''
            try:
                text = ctypes.wstring_at(ptr)
                return text.strip() if isinstance(text, str) else ''
            finally:
                kernel32.GlobalUnlock(handle)
        except Exception:
            return ''
        finally:
            try:
                user32.CloseClipboard()
            except Exception:
                pass

    @classmethod
    def set_text(cls, text):
        if not IS_WINDOWS:
            return False
        s = str(text or '')
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        user32.OpenClipboard.argtypes = [ctypes.c_void_p]
        user32.OpenClipboard.restype = ctypes.c_bool
        user32.EmptyClipboard.restype = ctypes.c_bool
        user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
        user32.SetClipboardData.restype = ctypes.c_void_p
        user32.CloseClipboard.restype = ctypes.c_bool
        kernel32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
        kernel32.GlobalAlloc.restype = ctypes.c_void_p
        kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalUnlock.restype = ctypes.c_bool

        data = s.encode('utf-16-le') + b'\x00\x00'
        if not user32.OpenClipboard(None):
            return False
        try:
            user32.EmptyClipboard()
            h_mem = kernel32.GlobalAlloc(cls.GMEM_MOVEABLE, len(data))
            if not h_mem:
                return False
            ptr = kernel32.GlobalLock(h_mem)
            if not ptr:
                return False
            try:
                ctypes.memmove(ptr, data, len(data))
            finally:
                kernel32.GlobalUnlock(h_mem)
            return bool(user32.SetClipboardData(cls.CF_UNICODETEXT, h_mem))
        except Exception:
            return False
        finally:
            try:
                user32.CloseClipboard()
            except Exception:
                pass


def detect_windows_system_theme():
    """Return 'light' or 'dark' based on Windows Personalize registry setting."""
    if not IS_WINDOWS:
        return 'dark'
    try:
        import winreg
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            r'Software\Microsoft\Windows\CurrentVersion\Themes\Personalize',
        ) as key:
            val, _ = winreg.QueryValueEx(key, 'AppsUseLightTheme')
            return 'light' if int(val) == 1 else 'dark'
    except Exception:
        return 'dark'


# ---------------------------------------------------------------------------
# Option Registries & Presets (Preserved 100% from V1.07)
# ---------------------------------------------------------------------------

ACCOUNT_PLATFORMS = [
    {
        'id': 'bilibili',
        'storage_key': 'bilibili',
        'name_zh': 'Bilibili',
        'name_en': 'Bilibili',
        'login_url': 'https://passport.bilibili.com/login',
        'url_domains': ('bilibili.com', 'b23.tv', 'bili2233.cn'),
        'cookie_domains': ('bilibili.com', 'biligame.com', 'b23.tv', 'hdslb.com'),
        'auth_cookie_names': ('SESSDATA',),
        'accent': '#fb7299',
    },
    {
        'id': 'youtube',
        'storage_key': 'youtube',
        'name_zh': 'YouTube',
        'name_en': 'YouTube',
        'login_url': 'https://accounts.google.com/ServiceLogin?service=youtube&continue=https%3A%2F%2Fwww.youtube.com%2F',
        'url_domains': ('youtube.com', 'youtu.be', 'youtube-nocookie.com'),
        'cookie_domains': ('youtube.com', 'google.com', 'googleusercontent.com', 'youtu.be', 'gstatic.com'),
        'auth_cookie_names': ('SAPISID', '__Secure-1PSID', '__Secure-3PSID', '__Secure-1PAPISID', '__Secure-3PAPISID', 'SID'),
        'accent': '#ff0000',
    },
    {
        'id': 'youtube_music',
        'storage_key': 'youtube',
        'name_zh': 'YouTube Music',
        'name_en': 'YouTube Music',
        'login_url': 'https://accounts.google.com/ServiceLogin?service=youtube&continue=https%3A%2F%2Fmusic.youtube.com%2F',
        'url_domains': ('music.youtube.com',),
        'cookie_domains': ('youtube.com', 'google.com', 'googleusercontent.com', 'youtu.be', 'gstatic.com'),
        'auth_cookie_names': ('SAPISID', '__Secure-1PSID', '__Secure-3PSID', '__Secure-1PAPISID', '__Secure-3PAPISID', 'SID'),
        'accent': '#ff0033',
    },
    {
        'id': 'tiktok',
        'storage_key': 'tiktok',
        'name_zh': 'TikTok',
        'name_en': 'TikTok',
        'login_url': 'https://www.tiktok.com/login',
        'url_domains': ('tiktok.com', 'vm.tiktok.com', 'vt.tiktok.com'),
        'cookie_domains': ('tiktok.com', 'tiktokv.com', 'tiktokcdn.com', 'bytedance.com'),
        'auth_cookie_names': ('sessionid', 'sessionid_ss', 'sid_tt', 'uid_tt', 'uid_tt_ss'),
        'accent': '#fe2c55',
    },
    {
        'id': 'x',
        'storage_key': 'x',
        'name_zh': 'X (Twitter)',
        'name_en': 'X (Twitter)',
        'login_url': 'https://x.com/i/flow/login',
        'url_domains': ('x.com', 'twitter.com'),
        'cookie_domains': ('x.com', 'twitter.com'),
        'auth_cookie_names': ('auth_token', 'twid'),
        'accent': '#1d9bf0',
    },
    {
        'id': 'instagram',
        'storage_key': 'instagram',
        'name_zh': 'Instagram',
        'name_en': 'Instagram',
        'login_url': 'https://www.instagram.com/accounts/login/',
        'url_domains': ('instagram.com',),
        'cookie_domains': ('instagram.com',),
        'auth_cookie_names': ('sessionid', 'ds_user_id'),
        'accent': '#e1306c',
    },
    {
        'id': 'douyin',
        'storage_key': 'douyin',
        'name_zh': '抖音',
        'name_en': 'Douyin',
        'login_url': 'https://www.douyin.com/',
        'url_domains': ('douyin.com', 'iesdouyin.com'),
        'cookie_domains': ('douyin.com', 'iesdouyin.com', 'bytedance.com', 'snssdk.com'),
        'auth_cookie_names': ('sessionid', 'sessionid_ss', 'sid_tt', 'uid_tt', 'uid_tt_ss', 'sid_guard'),
        'accent': '#fe2c55',
    },
    {
        'id': 'soundcloud',
        'storage_key': 'soundcloud',
        'name_zh': 'SoundCloud',
        'name_en': 'SoundCloud',
        'login_url': 'https://soundcloud.com/signin',
        'url_domains': ('soundcloud.com',),
        'cookie_domains': ('soundcloud.com',),
        'auth_cookie_names': ('oauth_token',),
        'accent': '#ff5500',
    },
    {
        'id': 'twitch',
        'storage_key': 'twitch',
        'name_zh': 'Twitch',
        'name_en': 'Twitch',
        'login_url': 'https://www.twitch.tv/login',
        'url_domains': ('twitch.tv',),
        'cookie_domains': ('twitch.tv',),
        'auth_cookie_names': ('auth-token', 'twilight-user', 'login'),
        'accent': '#9146ff',
    },
    {
        'id': 'patreon',
        'storage_key': 'patreon',
        'name_zh': 'Patreon',
        'name_en': 'Patreon',
        'login_url': 'https://www.patreon.com/login',
        'url_domains': ('patreon.com',),
        'cookie_domains': ('patreon.com',),
        'auth_cookie_names': ('session_id',),
        'accent': '#ff424d',
    },
    {
        'id': 'bandcamp',
        'storage_key': 'bandcamp',
        'name_zh': 'Bandcamp',
        'name_en': 'Bandcamp',
        'login_url': 'https://bandcamp.com/login',
        'url_domains': ('bandcamp.com',),
        'cookie_domains': ('bandcamp.com',),
        'auth_cookie_names': ('identity',),
        'accent': '#1da0c3',
    },
    {
        'id': 'iwara',
        'storage_key': 'iwara',
        'name_zh': 'Iwara',
        'name_en': 'Iwara',
        'login_url': 'https://www.iwara.tv/login',
        'url_domains': ('iwara.tv', 'ecchi.iwara.tv'),
        'cookie_domains': ('iwara.tv', 'ecchi.iwara.tv'),
        'auth_cookie_names': (),
        'check_storage_auth': True,
        'accent': '#009688',
    },
]
ACCOUNT_PLATFORM_BY_ID = {p['id']: p for p in ACCOUNT_PLATFORMS}


def _build_option_maps(rows):
    label_to_code = {
        label: row[0]
        for row in rows
        for label in (row[1], row[2])
    }
    code_to_labels = {
        row[0]: {"en": row[1], "zh": row[2]}
        for row in rows
    }
    return label_to_code, code_to_labels


VIDEO_QUALITY_OPTIONS = [
    ("auto", "Auto Best Quality (Recommended)", "自动最高画质（推荐）", "bestvideo+bestaudio/best"),
    ("2160p", "4K Ultra HD (2160P)", "4K 超清 (2160P)", "bestvideo[height<=2160]+bestaudio/best[height<=2160]/bestvideo+bestaudio/best"),
    ("1440p", "2K QHD (1440P)", "2K 高清 (1440P)", "bestvideo[height<=1440]+bestaudio/best[height<=1440]/bestvideo+bestaudio/best"),
    ("1080p", "1080P Full HD", "1080P 高清", "bestvideo[height<=1080]+bestaudio/best[height<=1080]/best"),
    ("720p", "720P HD", "720P 标清", "bestvideo[height<=720]+bestaudio/best[height<=720]/best"),
    ("480p", "480P SD", "480P 流畅", "bestvideo[height<=480]+bestaudio/best[height<=480]/best"),
    ("worst", "Smallest Size (Data Saver)", "最小体积（省流量）", "worstvideo+worstaudio/worst"),
]
VIDEO_LABEL_TO_CODE, VIDEO_CODE_TO_LABELS = _build_option_maps(VIDEO_QUALITY_OPTIONS)
VIDEO_CODE_TO_FORMAT = {code: fmt for code, _, _, fmt in VIDEO_QUALITY_OPTIONS}

AUDIO_FORMAT_OPTIONS = [
    ("raw_m4a", "Original Audio (m4a/opus Lossless Remux)", "原声直出 (m4a/opus 无损封装)"),
    ("mp3", "mp3", "mp3"),
    ("m4a", "m4a", "m4a"),
    ("opus", "opus", "opus"),
    ("flac", "flac", "flac"),
]
AUDIO_FMT_LABEL_TO_CODE, AUDIO_FMT_CODE_TO_LABELS = _build_option_maps(AUDIO_FORMAT_OPTIONS)

NAMING_MODE_OPTIONS = [
    ("title", "Original Video / Song Title (Recommended)", "使用原视频/歌曲标题（推荐）"),
    ("index", "Auto Numbered (video* / media*)", "自动序号命名（video* / media*）"),
]
NAMING_LABEL_TO_CODE, NAMING_CODE_TO_LABELS = _build_option_maps(NAMING_MODE_OPTIONS)

AUDIO_QUALITY_OPTIONS = [
    ("0", "Best Audio (Lossless/Original, Recommended)", "最高音质（原始/无损级，推荐）", "0", "320k"),
    ("5", "Standard Audio (Balanced Size)", "标准音质（体积适中）", "5", "192k"),
    ("9", "Data Saver (Smaller Size)", "省流量模式（较小体积）", "9", "128k"),
]
AUDIO_LABEL_TO_CODE, AUDIO_CODE_TO_LABELS = _build_option_maps(AUDIO_QUALITY_OPTIONS)
AUDIO_CODE_TO_YTDLP = {code: q for code, _, _, q, _ in AUDIO_QUALITY_OPTIONS}
AUDIO_CODE_TO_SPOTDL = {code: br for code, _, _, _, br in AUDIO_QUALITY_OPTIONS}

OVERWRITE_OPTIONS = [
    ("skip", "Skip Existing (Recommended)", "跳过已存在（推荐）"),
    ("force", "Overwrite Existing File", "覆盖原文件"),
]
OVERWRITE_LABEL_TO_CODE, OVERWRITE_CODE_TO_LABELS = _build_option_maps(OVERWRITE_OPTIONS)

COOKIE_SOURCE_OPTIONS = [
    ("none", "None (Default)", "不使用（默认）"),
    ("file", "Import Cookies File (.txt) manually", "手动导入 Cookies 文件 (.txt)"),
    ("firefox", "Auto-read Firefox login", "自动读取 Firefox 登录状态"),
]
COOKIE_LABEL_TO_CODE, COOKIE_CODE_TO_LABELS = _build_option_maps(COOKIE_SOURCE_OPTIONS)

VIDEO_EXTS = {'.mp4', '.mkv', '.avi', '.mov', '.flv', '.webm', '.wmv', '.m4v', '.ts', '.mpg', '.mpeg', '.3gp', '.rmvb'}
AUDIO_EXTS = {'.mp3', '.m4a', '.aac', '.flac', '.wav', '.ogg', '.opus', '.wma', '.ape', '.alac'}
IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.webp', '.bmp', '.gif', '.tiff', '.tif', '.ico'}
ALL_MEDIA_EXTS = VIDEO_EXTS | AUDIO_EXTS | IMAGE_EXTS

CONVERTER_CATEGORIES = [
    ("video", "Video Conversion", "视频转换"),
    ("audio", "Audio Extract & Convert", "音频提取与转换"),
    ("image", "Image Conversion", "图片格式转换"),
]
CONVERTER_CAT_LABEL_TO_KEY, CONVERTER_CAT_KEY_TO_LABELS = _build_option_maps(CONVERTER_CATEGORIES)

CONVERTER_PRESETS = {
    "video": [
        {
            "zh": "MP4（通用高清 H.264，兼容手机/微信/剪映）",
            "en": "MP4 (Universal HD H.264, Phone / Editor Compatible)",
            "ext": ".mp4",
            "args": ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
                     "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart"],
            "even_pad": True,
        },
        {
            "zh": "MP4（无损极速换壳，不重新编码，1秒完成）",
            "en": "MP4 (Lossless Fast Remux, No Re-encode)",
            "ext": ".mp4",
            "args": ["-c", "copy", "-movflags", "+faststart"],
            "is_remux": True,
        },
        {
            "zh": "MP4（压缩体积版，适合微信/社交软件发送，CRF 28）",
            "en": "MP4 (Compact Size, CRF 28 for Messaging)",
            "ext": ".mp4",
            "args": ["-c:v", "libx264", "-preset", "medium", "-crf", "28", "-pix_fmt", "yuv420p",
                     "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart"],
            "even_pad": True,
        },
        {
            "zh": "MKV（高清封装，保留多音轨/字幕）",
            "en": "MKV (HD Container, Keep Multi-Audio & Subtitles)",
            "ext": ".mkv",
            "args": ["-map", "0", "-c", "copy"],
            "is_remux": True,
        },
        {
            "zh": "MOV（苹果设备 / Mac / Final Cut 兼容）",
            "en": "MOV (Apple / Mac / Final Cut Compatible)",
            "ext": ".mov",
            "args": ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k"],
            "even_pad": True,
        },
        {
            "zh": "AVI（传统设备兼容）",
            "en": "AVI (Legacy Device Compatible)",
            "ext": ".avi",
            "args": ["-c:v", "mpeg4", "-q:v", "5", "-c:a", "libmp3lame", "-b:a", "192k"],
            "even_pad": True,
        },
        {
            "zh": "WEBM（网页嵌入专用）",
            "en": "WEBM (Web Embed VP9 + Opus)",
            "ext": ".webm",
            "args": ["-c:v", "libvpx-vp9", "-crf", "30", "-b:v", "0", "-c:a", "libopus", "-b:a", "128k"],
            "even_pad": True,
        },
        {
            "zh": "GIF（动态表情包，自动限制为 15fps 且宽度缩放至 480px 防体积爆炸）",
            "en": "GIF (Animated, 15fps & Max 480px Width)",
            "ext": ".gif",
            "args": [],
            "filter": "fps=15,scale='min(480,iw)':-1:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse",
        },
    ],
    "audio": [
        {"zh": "MP3（320kbps 最高音质，通用兼容）", "en": "MP3 (320kbps Best Quality, Universal)", "ext": ".mp3", "args": ["-vn", "-c:a", "libmp3lame", "-b:a", "320k"]},
        {"zh": "MP3（128kbps 轻量体积，适合语音/播客）", "en": "MP3 (128kbps Compact, Voice / Podcast)", "ext": ".mp3", "args": ["-vn", "-c:a", "libmp3lame", "-b:a", "128k"]},
        {"zh": "M4A（AAC 高音质，苹果设备原生兼容）", "en": "M4A (AAC High Quality, Apple Native)", "ext": ".m4a", "args": ["-vn", "-c:a", "aac", "-b:a", "256k"]},
        {"zh": "FLAC（无损音质）", "en": "FLAC (Lossless Audio)", "ext": ".flac", "args": ["-vn", "-c:a", "flac"]},
        {"zh": "WAV（未压缩无损母带，剪辑/音频处理专用）", "en": "WAV (Uncompressed PCM for Editing)", "ext": ".wav", "args": ["-vn", "-c:a", "pcm_s16le"]},
        {"zh": "OGG（游戏/网页音效专用）", "en": "OGG (Vorbis for Web / Games)", "ext": ".ogg", "args": ["-vn", "-c:a", "libvorbis", "-q:a", "5"]},
    ],
    "image": [
        {"zh": "JPG（高画质，体积小，自动将透明背景填充为纯白底）", "en": "JPG (High Quality, Auto White Background for Transparency)", "ext": ".jpg", "args": ["-q:v", "2"], "white_bg": True, "pix_fmt": "yuvj420p"},
        {"zh": "PNG（无损画质，保留透明背景）", "en": "PNG (Lossless, Keep Transparency)", "ext": ".png", "args": ["-c:v", "png"]},
        {"zh": "WEBP（网页高压缩高清格式）", "en": "WEBP (Web High Compression & Quality)", "ext": ".webp", "args": ["-quality", "88"]},
        {"zh": "BMP（无压缩位图）", "en": "BMP (Uncompressed Bitmap, White Background)", "ext": ".bmp", "args": [], "white_bg": True, "pix_fmt": "bgr24"},
        {"zh": "ICO（Windows 软件图标，自动缩放并居中裁剪为 256x256 正方形）", "en": "ICO (Windows Icon, Auto Crop & Scale to 256x256)", "ext": ".ico", "args": [],
         "filter": "scale=256:256:force_original_aspect_ratio=increase,crop=256:256"},
    ],
}

LOG_ZH_EXACT = {
    "[READY] LeroDrop started. Checking dependencies in background...": "[就绪] LeroDrop 已启动，正在后台检测依赖组件...",
    "[REPORT] Dependency Status Report:": "[状态] 组件检测结果：",
    "[YT-DLP] Available": "[YT-DLP] 已就绪",
    "[YT-DLP] Available - Full video processing support": "[YT-DLP] 已就绪",
    "[YT-DLP] Available - Core video download engine ready": "[YT-DLP] 已就绪",
    "[YT-DLP] Not available": "[YT-DLP] 未检测到",
    "[FFmpeg] Available": "[FFmpeg] 已就绪",
    "[FFmpeg] Available - Full video processing support": "[FFmpeg] 已就绪",
    "[FFmpeg] Not available - Video processing may be limited": "[FFmpeg] 未检测到（仅影响合并与转换）",
    "[SpotDL] Available - Full music download support": "[SpotDL] 已就绪",
    "[SpotDL] Not available - Music mode may not work": "[SpotDL] 未检测到（仅影响 Spotify/搜歌）",
    "Checking FFmpeg installation...": "检测 FFmpeg...",
    "Checking SpotDL installation...": "检测 SpotDL...",
    "[OK] SpotDL found": "[正常] SpotDL 已就绪",
    "[WARN] FFmpeg not found": "[提示] 未检测到 FFmpeg",
    "[WARN] SpotDL not found": "[提示] 未检测到 SpotDL",
    ">> Auto-update enabled: updating yt-dlp now...": "[更新] 检测到新版本，正在自动升级 yt-dlp...",
    ">> Starting YT-DLP update...": "[更新] 正在升级 yt-dlp...",
    ">> Updating yt-dlp...": "[更新] 正在升级 yt-dlp...",
    ">> YT-DLP updated successfully!": "[更新] yt-dlp 已更新至最新版。",
    ">> YT-DLP update completed successfully!": "[更新] yt-dlp 已更新至最新版。",
    ">> YT-DLP update failed. Please try again later.": "[更新] yt-dlp 更新失败。",
    ">> Download in progress; yt-dlp update deferred until downloads finish.":
        "[更新] 当前有下载任务运行中，为避免文件占用已暂停升级，请在下载完成后点击更新。",
    ">> Click 'Update Available' button to upgrade!": "[更新] 有新版本可用，点击升级按钮更新。",
    ">> Update skipped by user": "[更新] 已跳过本次更新。",
    ">> Update postponed by user": "[更新] 已选择暂不更新，可随时手动升级。",
    "Download stopped by user": "[提示] 下载已停止。",
    "Download process timed out": "[错误] 下载超时，请检查网络连接。",
    "Network error. Please check your internet connection.": "[错误] 网络连接异常，请检查网络或代理。",
    "Rate limit reached. Please wait and try again later.": "[错误] 请求被限流，请稍后重试。",
    "Unknown": "未知版本",
}

LOG_ZH_REPLACEMENTS = (
    ("Starting Video (yt-dlp) download:", "开始视频下载任务："),
    ("Starting Music (SpotDL) download:", "开始音乐下载任务："),
    ("Starting Music (YouTube) download:", "开始音乐下载任务："),
    ("Starting Video download:", "开始视频下载任务："),
    ("Starting Music download:", "开始音乐下载任务："),
    ("Video (yt-dlp) Download Starting...", "视频下载任务准备启动..."),
    ("Music (SpotDL) Download Starting...", "音乐下载任务准备启动..."),
    ("Video Download Starting...", "视频下载任务准备启动..."),
    ("Music Download Starting...", "音乐下载任务准备启动..."),
    ("Executing:", "执行命令："),
    ("[OK] FFmpeg found:", "[正常] 已检测到 FFmpeg："),
    (">> Version check:", ">> 版本检查："),
    ("Version check:", "版本检查："),
    ("Updating yt-dlp via ", "正在更新 yt-dlp，方式："),
    ("YT-DLP updated successfully!", "yt-dlp 更新成功！"),
    ("Retrying update with fallback", "主方式未完成升级，正在尝试回退方式"),
    ("Update failed:", "更新失败："),
    ("(Latest)", "（已是最新版）"),
    ("(Update Available:", "（发现新版本："),
    ("[aria2c]", "[Aria2c 多线程]"),
    ("[Merger]", "[音视频合并]"),
    ("Download complete:", "下载完成："),
    ("Extracting URL:", "正在解析视频链接："),
    ("Downloading webpage", "正在获取网页与视频信息..."),
    ("Downloading video formats", "正在获取可用画质列表..."),
    ("Downloading tv client config", "正在获取播放配置..."),
    ("Downloading ios player API JSON", "正在获取播放接口信息..."),
    ("Downloading android player API JSON", "正在获取播放接口信息..."),
    ("Downloading m3u8 information", "正在解析流媒体信息..."),
    ("Downloading 1 format(s):", "正在准备下载格式："),
    ("[download] Destination:", "[下载] 保存路径："),
    ("Destination:", "保存路径："),
    ("[Merger] Merging formats into", "[合并] 正在调用 FFmpeg 合并音视频画面："),
    ("Merging formats into", "正在调用 FFmpeg 合并音视频画面："),
    ("[ExtractAudio] Destination:", "[音频提取] 保存路径："),
    ("Deleting original file", "正在清理临时分段文件"),
    ("has already been downloaded", "该文件已存在，自动跳过下载"),
    ("Video (yt-dlp) download completed successfully!", "下载任务已全部完成！"),
    ("Music (SpotDL) download completed successfully!", "音乐下载任务已全部完成！"),
    ("Video download completed successfully!", "下载任务已全部完成！"),
    ("Music download completed successfully!", "音乐下载任务已全部完成！"),
    ("Video (yt-dlp) download failed with code:", "下载异常终止，错误代码："),
    ("Music (SpotDL) download failed with code:", "音乐下载异常终止，错误代码："),
    ("Video download failed with code:", "下载异常终止，错误代码："),
    ("Music download failed with code:", "下载异常终止，错误代码："),
    ("downloader not found. Please check installation.", "未找到下载引擎，请检查组件安装。"),
)


# ---------------------------------------------------------------------------
# DependencyChecker & VersionChecker (Preserved from V1.06/V1.07)
# ---------------------------------------------------------------------------

class DependencyChecker:
    def __init__(self, progress_callback=None):
        self.progress_callback = progress_callback
        self.ffmpeg_available = False
        self.spotdl_available = False

    def log_progress(self, message):
        if self.progress_callback:
            self.progress_callback(message)

    def check_command_available(self, command, version_flag='--version'):
        try:
            flags = list(version_flag) if isinstance(version_flag, (list, tuple)) else [version_flag]
            result = _run_subprocess([command] + flags, timeout=10)
            if result and result.returncode == 0:
                return True, result.stdout.strip() if result.stdout else ""
            return False, ""
        except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired, UnicodeDecodeError):
            return False, ""

    def check_package_manager_available(self, manager):
        available, _ = self.check_command_available(manager, '--help')
        return available

    def check_ffmpeg(self):
        self.log_progress("Checking FFmpeg installation...")
        local_ffmpeg_dir = os.path.join(_APP_DIR, "ffmpeg")
        if os.path.isdir(local_ffmpeg_dir):
            current_path = os.environ.get('PATH', '')
            if local_ffmpeg_dir not in current_path:
                os.environ['PATH'] = local_ffmpeg_dir + os.pathsep + current_path

        ffmpeg_exe = get_ffmpeg_path() or 'ffmpeg'
        available, version_info = self.check_command_available(ffmpeg_exe, '-version')
        if available:
            version_line = version_info.split('\n')[0] if version_info else "FFmpeg"
            self.log_progress(f"[OK] FFmpeg found: {version_line}")
            self.ffmpeg_available = True
            return True
        self.log_progress("[WARN] FFmpeg not found")
        self.ffmpeg_available = False
        return False

    def install_ffmpeg_winget(self):
        try:
            self.log_progress("Installing FFmpeg using winget...")
            result = _run_subprocess(['winget', 'install', '-e', '--id', 'Gyan.FFmpeg', '--silent'], timeout=180)
            if result.returncode == 0:
                self.log_progress("[OK] FFmpeg installed successfully via winget!")
                return True
            error_msg = result.stderr.strip() if result.stderr else "Unknown error"
            self.log_progress(f"[WARN] Winget install failed: {error_msg}")
            return False
        except subprocess.TimeoutExpired:
            self.log_progress("[WARN] Winget installation timed out (3 minutes)")
            return False
        except Exception as e:
            self.log_progress(f"[WARN] Winget install error: {str(e)}")
            return False

    def install_ffmpeg_chocolatey(self):
        try:
            self.log_progress("Installing FFmpeg using chocolatey...")
            result = _run_subprocess(['choco', 'install', 'ffmpeg', '-y', '--limit-output'], timeout=180)
            if result.returncode == 0:
                self.log_progress("[OK] FFmpeg installed successfully via chocolatey!")
                return True
            error_msg = result.stderr.strip() if result.stderr else "Unknown error"
            self.log_progress(f"[WARN] Chocolatey install failed: {error_msg}")
            return False
        except subprocess.TimeoutExpired:
            self.log_progress("[WARN] Chocolatey installation timed out (3 minutes)")
            return False
        except Exception as e:
            self.log_progress(f"[WARN] Chocolatey install error: {str(e)}")
            return False

    def download_ffmpeg_binary(self):
        try:
            import zipfile
            import tempfile
            self.log_progress("Downloading FFmpeg binaries...")
            ffmpeg_url = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
            with tempfile.TemporaryDirectory() as temp_dir:
                zip_path = os.path.join(temp_dir, "ffmpeg.zip")
                urllib.request.urlretrieve(ffmpeg_url, zip_path)
                self.log_progress("FFmpeg downloaded, extracting...")
                ffmpeg_dir = os.path.join(_APP_DIR, "ffmpeg")
                with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                    zip_ref.extractall(temp_dir)
                extracted_dirs = [d for d in os.listdir(temp_dir)
                                  if os.path.isdir(os.path.join(temp_dir, d)) and 'ffmpeg' in d]
                if extracted_dirs:
                    bin_path = os.path.join(temp_dir, extracted_dirs[0], "bin")
                    if os.path.exists(bin_path):
                        if os.path.exists(ffmpeg_dir):
                            shutil.rmtree(ffmpeg_dir)
                        shutil.copytree(bin_path, ffmpeg_dir)
                        current_path = os.environ.get('PATH', '')
                        if ffmpeg_dir not in current_path:
                            os.environ['PATH'] = ffmpeg_dir + os.pathsep + current_path
                        self.log_progress("[OK] FFmpeg binaries installed successfully!")
                        return True
            self.log_progress("[ERROR] Failed to extract FFmpeg binaries")
            return False
        except Exception as e:
            self.log_progress(f"[ERROR] Failed to download FFmpeg: {str(e)}")
            return False

    def install_ffmpeg(self):
        if self.check_ffmpeg():
            return True
        installation_methods = []
        if self.check_package_manager_available('winget'):
            installation_methods.append(("Winget", self.install_ffmpeg_winget))
        if self.check_package_manager_available('choco'):
            installation_methods.append(("Chocolatey", self.install_ffmpeg_chocolatey))
        installation_methods.append(("Direct Download", self.download_ffmpeg_binary))
        for method_name, install_func in installation_methods:
            self.log_progress(f"Trying {method_name} installation method...")
            try:
                if install_func() and self.check_ffmpeg():
                    return True
                self.log_progress(f"[WARN] {method_name} installation failed")
            except Exception as e:
                self.log_progress(f"[ERROR] {method_name} installation error: {str(e)}")
        self.log_progress("[ERROR] All FFmpeg installation methods failed!")
        return False

    def check_spotdl(self):
        self.log_progress("Checking SpotDL installation...")
        if importlib.util.find_spec('spotdl') is not None or shutil.which('spotdl'):
            self.log_progress("[OK] SpotDL found")
            self.spotdl_available = True
            return True
        if not getattr(sys, 'frozen', False):
            available, version_info = self.check_command_available(sys.executable, ['-m', 'spotdl', '--version'])
            if available:
                version_line = version_info.split('\n')[0] if version_info else "SpotDL"
                self.log_progress(f"[OK] SpotDL found: {version_line}")
                self.spotdl_available = True
                return True
        self.log_progress("[WARN] SpotDL not found")
        self.spotdl_available = False
        return False

    def install_spotdl(self):
        try:
            self.log_progress("Installing SpotDL via pip...")
            result = _run_subprocess(['pip', 'install', 'spotdl'], timeout=180)
            if result.returncode == 0:
                self.log_progress("[OK] SpotDL installed successfully!")
                return self.check_spotdl()
            self.log_progress(f"[ERROR] SpotDL installation failed: {result.stderr}")
            return False
        except Exception as e:
            self.log_progress(f"[ERROR] SpotDL installation error: {str(e)}")
            return False


class VersionChecker:
    """Resilient yt-dlp version checker and updater."""

    _MAX_LAUNCHER_BYTES = 2 * 1024 * 1024
    _PYPI_JSON_URL = 'https://pypi.org/pypi/yt-dlp/json'
    _GH_LATEST_URL = 'https://github.com/yt-dlp/yt-dlp/releases/latest'
    _GH_API_URL = 'https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest'

    def __init__(self, proxy_getter=None):
        self.current_version = None
        self.latest_version = None
        self.update_available = False
        self.last_error = None
        self.install_info = None
        self._proxy_getter = proxy_getter

    def _get_proxy(self):
        if not self._proxy_getter:
            return ''
        try:
            return (self._proxy_getter() or '').strip()
        except Exception:
            return ''

    def _open_url(self, url, timeout=8):
        req = urllib.request.Request(url, headers={'User-Agent': 'LeroDrop'})
        proxy = self._get_proxy()
        if proxy:
            proxy_url = proxy if '://' in proxy else f'http://{proxy}'
            scheme = urlsplit(proxy_url).scheme.lower()
            if scheme in ('http', 'https'):
                opener = urllib.request.build_opener(
                    urllib.request.ProxyHandler({'http': proxy_url, 'https': proxy_url})
                )
                return opener.open(req, timeout=timeout)
        return urllib.request.urlopen(req, timeout=timeout)

    @classmethod
    def _extract_shebang_python(cls, exe_path):
        try:
            if not exe_path or not os.path.isfile(exe_path):
                return None
            if os.path.getsize(exe_path) >= cls._MAX_LAUNCHER_BYTES:
                return None
            with open(exe_path, 'rb') as f:
                data = f.read()
        except OSError:
            return None

        if data.startswith(b'#!'):
            idx = 0
        else:
            zip_pos = data.find(b'PK\x03\x04')
            search_end = zip_pos if zip_pos != -1 else len(data)
            idx = data.rfind(b'#!', 0, search_end)
            if idx == -1:
                return None

        line_end = data.find(b'\n', idx)
        raw_line = data[idx + 2:line_end if line_end != -1 else len(data)]
        shebang = raw_line.decode('utf-8', errors='replace').strip()
        if not shebang:
            return None

        if shebang.startswith('"') and '"' in shebang[1:]:
            candidate = shebang[1:shebang.index('"', 1)]
        else:
            parts = shebang.split()
            if not parts:
                return None
            if os.path.basename(parts[0]).lower() == 'env' and len(parts) >= 2:
                candidate = shutil.which(parts[1]) or parts[1]
            else:
                candidate = parts[0]

        candidate = candidate.strip().strip('"')
        if os.path.isfile(candidate) and 'python' in os.path.basename(candidate).lower():
            return _resolve_console_python(candidate)
        return None

    @staticmethod
    def _find_adjacent_python(exe_path):
        if not exe_path:
            return None
        exe_dir = os.path.dirname(os.path.abspath(exe_path))
        if os.path.basename(exe_dir).lower() not in ('scripts', 'bin'):
            return None
        parent_dir = os.path.dirname(exe_dir)
        candidates = (
            [os.path.join(parent_dir, 'python.exe'), os.path.join(exe_dir, 'python.exe')]
            if IS_WINDOWS
            else [os.path.join(exe_dir, 'python3'), os.path.join(exe_dir, 'python')]
        )
        cur_py_dir = os.path.dirname(os.path.abspath(sys.executable)) if sys.executable else ''
        for cand in candidates:
            if not os.path.isfile(cand):
                continue
            resolved = _resolve_console_python(cand)
            if cur_py_dir and os.path.normcase(os.path.dirname(resolved)) == os.path.normcase(cur_py_dir):
                return resolved
            if os.path.isdir(os.path.join(parent_dir, 'Lib', 'site-packages', 'yt_dlp')):
                return resolved
            try:
                chk = _run_subprocess([resolved, '-c', 'import yt_dlp'], timeout=10)
                if chk.returncode == 0:
                    return resolved
            except Exception:
                pass
        return None

    def detect_install_info(self):
        local_exe = _get_local_ytdlp_exe()
        if local_exe:
            self.install_info = {'method': 'standalone', 'exe': local_exe, 'python': None, 'label': 'local yt-dlp.exe'}
            return self.install_info
        if getattr(sys, 'frozen', False):
            self.install_info = {'method': 'frozen', 'exe': sys.executable, 'python': None, 'label': 'portable binary'}
            return self.install_info

        exe = shutil.which('yt-dlp')
        if not exe:
            py = _resolve_console_python(sys.executable)
            self.install_info = {'method': 'pip', 'exe': None, 'python': py, 'label': 'pip (python -m yt_dlp)'}
            return self.install_info

        real_exe = os.path.realpath(exe)
        path_blob = f"{exe} {real_exe}".lower()
        shebang_py = self._extract_shebang_python(real_exe) or self._extract_shebang_python(exe)

        if 'pipx' in path_blob and shutil.which('pipx'):
            self.install_info = {'method': 'pipx', 'exe': exe, 'python': shebang_py, 'label': 'pipx'}
            return self.install_info
        if ('\\uv\\tools\\' in path_blob or '/uv/tools/' in path_blob) and shutil.which('uv'):
            self.install_info = {'method': 'uv', 'exe': exe, 'python': shebang_py, 'label': 'uv tool'}
            return self.install_info
        pip_py = shebang_py or self._find_adjacent_python(real_exe) or self._find_adjacent_python(exe)
        if pip_py:
            env_name = os.path.basename(os.path.dirname(pip_py)) or 'python'
            self.install_info = {'method': 'pip', 'exe': exe, 'python': pip_py, 'label': f'pip ({env_name})'}
            return self.install_info
        if 'winget' in path_blob and shutil.which('winget'):
            self.install_info = {'method': 'winget', 'exe': exe, 'python': None, 'label': 'winget'}
            return self.install_info
        if 'scoop' in path_blob and shutil.which('scoop'):
            self.install_info = {'method': 'scoop', 'exe': exe, 'python': None, 'label': 'scoop'}
            return self.install_info

        self.install_info = {'method': 'standalone', 'exe': exe, 'python': None, 'label': 'standalone binary'}
        return self.install_info

    def get_current_version(self):
        try:
            result = _run_subprocess(ytdlp_base_cmd() + ['--version'], check=True, timeout=15)
            ver = result.stdout.strip().splitlines()[0].strip() if result.stdout.strip() else ''
            if ver:
                self.current_version = ver
                return self.current_version
            return None
        except Exception:
            return None

    def _fetch_pypi_version(self):
        with self._open_url(self._PYPI_JSON_URL, timeout=8) as resp:
            data = json.loads(resp.read().decode('utf-8'))
        return (data.get('info', {}).get('version') or '').strip() or None

    def _fetch_github_redirect_version(self):
        with self._open_url(self._GH_LATEST_URL, timeout=8) as resp:
            final_url = resp.geturl() or ''
        m = re.search(r'/releases/tag/([^/?#]+)', final_url)
        return m.group(1).strip() if m else None

    def _fetch_github_api_version(self):
        with self._open_url(self._GH_API_URL, timeout=8) as resp:
            data = json.loads(resp.read().decode('utf-8'))
        return (data.get('tag_name') or '').strip() or None

    def get_latest_version(self):
        info = self.detect_install_info()
        if info['method'] in ('pip', 'pipx', 'uv'):
            fetchers = (self._fetch_pypi_version, self._fetch_github_redirect_version, self._fetch_github_api_version)
        else:
            fetchers = (self._fetch_github_redirect_version, self._fetch_github_api_version, self._fetch_pypi_version)
        for fetch in fetchers:
            try:
                ver = fetch()
                if ver:
                    self.latest_version = ver
                    return self.latest_version
            except Exception:
                continue
        return None

    @staticmethod
    def _ver_tuple(v):
        return tuple(int(x) for x in re.findall(r'\d+', str(v or '')))

    @classmethod
    def _is_newer(cls, latest, current):
        if not latest or not current:
            return False
        lt, ct = cls._ver_tuple(latest), cls._ver_tuple(current)
        if lt and ct:
            return lt > ct
        return str(latest).strip() != str(current).strip()

    def check_for_updates(self):
        current = self.get_current_version()
        latest = self.get_latest_version()
        if not current or not latest:
            self.update_available = False
            return False
        self.update_available = self._is_newer(latest, current)
        return self.update_available

    def get_version_status(self):
        if not self.current_version:
            return "Unknown"
        if self.update_available and self.latest_version:
            return f"{self.current_version} (Update Available: {self.latest_version})"
        if self.latest_version:
            return f"{self.current_version} (Latest)"
        return f"{self.current_version}"

    @staticmethod
    def _summarize_error(result):
        combined = f"{result.stderr or ''}\n{result.stdout or ''}"
        lines = []
        for raw in combined.replace('\r', '\n').splitlines():
            s = raw.strip()
            if not s or set(s) <= set('-\\|/#█░▓▒. '):
                continue
            lines.append(s)
        if not lines:
            return f"exit code {result.returncode}"
        key_lines = [
            ln for ln in lines
            if re.search(r'error|failed|denied|unable|could not|exception|no matching|not found|timeout', ln, re.I)
        ]
        chosen = key_lines[-2:] if key_lines else lines[-2:]
        msg = ' | '.join(chosen)
        return msg[:240] + ('...' if len(msg) > 240 else '')

    def _build_update_env(self):
        env = _subprocess_utf8_env()
        proxy = self._get_proxy()
        if proxy:
            proxy_url = proxy if '://' in proxy else f'http://{proxy}'
            env['HTTP_PROXY'] = proxy_url
            env['HTTPS_PROXY'] = proxy_url
            env['http_proxy'] = proxy_url
            env['https_proxy'] = proxy_url
        return env

    def _build_pip_attempts(self, python_exe, proxy):
        py = _resolve_console_python(python_exe or sys.executable)
        base = [py, '-m', 'pip', 'install', '--upgrade', '--no-input', '--disable-pip-version-check']
        if proxy:
            base.extend(['--proxy', proxy])
        return [
            ('pip', base + ['yt-dlp'], 180),
            ('pip (PyPI direct)', base + ['--no-cache-dir', '--index-url', 'https://pypi.org/simple', 'yt-dlp'], 180),
        ]

    def _download_standalone_ytdlp(self, target_path):
        asset_name = 'yt-dlp.exe' if IS_WINDOWS else 'yt-dlp'
        download_url = f'https://github.com/yt-dlp/yt-dlp/releases/latest/download/{asset_name}'
        tmp_path = target_path + '.download.tmp'
        try:
            with self._open_url(download_url, timeout=120) as resp:
                with open(tmp_path, 'wb') as f:
                    shutil.copyfileobj(resp, f, length=256 * 1024)
            if not os.path.isfile(tmp_path) or os.path.getsize(tmp_path) < 1024 * 1024:
                raise RuntimeError("downloaded binary is incomplete")
            if not IS_WINDOWS:
                os.chmod(tmp_path, 0o755)
            chk = _run_subprocess([tmp_path, '--version'], timeout=15)
            if chk.returncode != 0 or not (chk.stdout or '').strip():
                raise RuntimeError(f"binary verification failed: {self._summarize_error(chk)}")
            os.replace(tmp_path, target_path)
            return True, None
        except Exception as exc:
            try:
                if os.path.exists(tmp_path):
                    os.remove(tmp_path)
            except OSError:
                pass
            return False, str(exc)

    def update_ytdlp(self, progress_callback=None):
        def emit(msg):
            if progress_callback:
                progress_callback(msg)

        self.last_error = None
        try:
            before_ver = self.get_current_version()
            info = self.detect_install_info()
            method = info['method']

            if method == 'frozen':
                target_exe = os.path.join(_APP_DIR, 'yt-dlp.exe' if IS_WINDOWS else 'yt-dlp')
                emit("Updating yt-dlp via portable binary...")
                ok, err = self._download_standalone_ytdlp(target_exe)
                if not ok:
                    self.last_error = f"portable download: {err}"
                    emit(f"Update failed: {self.last_error}")
                    return False
                after_ver = self.get_current_version()
                reached_latest = bool(
                    self.latest_version and after_ver and not self._is_newer(self.latest_version, after_ver)
                )
                advanced = bool(after_ver and before_ver and self._is_newer(after_ver, before_ver))
                if reached_latest or advanced:
                    self.update_available = (
                        self._is_newer(self.latest_version, after_ver)
                        if (self.latest_version and after_ver)
                        else False
                    )
                    if before_ver and after_ver and before_ver != after_ver:
                        emit(f"YT-DLP updated successfully! ({before_ver} -> {after_ver})")
                    else:
                        emit("YT-DLP updated successfully!")
                    return True
                self.last_error = f"portable download: version unchanged ({after_ver or before_ver or 'unknown'})"
                emit(f"Update failed: {self.last_error}")
                return False

            proxy = self._get_proxy()
            env = self._build_update_env()
            attempts = []
            if method == 'pip':
                attempts.extend(self._build_pip_attempts(info['python'], proxy))
            elif method == 'pipx':
                attempts.append(('pipx', ['pipx', 'upgrade', 'yt-dlp'], 180))
                if info['python']:
                    attempts.extend(self._build_pip_attempts(info['python'], proxy))
            elif method == 'uv':
                attempts.append(('uv tool', ['uv', 'tool', 'upgrade', 'yt-dlp'], 180))
                if info['python']:
                    attempts.extend(self._build_pip_attempts(info['python'], proxy))
            elif method == 'winget':
                attempts.append((
                    'winget',
                    ['winget', 'upgrade', '--id', 'yt-dlp.yt-dlp', '-e',
                     '--silent', '--disable-interactivity',
                     '--accept-source-agreements', '--accept-package-agreements'],
                    240,
                ))
                if info['exe']:
                    self_cmd = [info['exe'], '-U'] + (['--proxy', proxy] if proxy else [])
                    attempts.append(('yt-dlp -U', self_cmd, 180))
            elif method == 'scoop':
                attempts.append(('scoop', ['scoop', 'update', 'yt-dlp'], 180))
                if info['exe']:
                    self_cmd = [info['exe'], '-U'] + (['--proxy', proxy] if proxy else [])
                    attempts.append(('yt-dlp -U', self_cmd, 180))
            else:
                self_cmd = [info['exe'], '-U'] + (['--proxy', proxy] if proxy else [])
                attempts.append(('yt-dlp -U', self_cmd, 180))

            emit(f"Updating yt-dlp via {info['label']}...")
            pip_fallback_added = (method == 'pip')
            idx = 0
            while idx < len(attempts):
                step_name, cmd, timeout_sec = attempts[idx]
                idx += 1
                try:
                    result = _run_subprocess(cmd, env=env, timeout=timeout_sec)
                except subprocess.TimeoutExpired:
                    self.last_error = f"{step_name} timed out ({timeout_sec}s)"
                    emit(f"Update step '{step_name}' timed out.")
                    continue
                except OSError as exc:
                    self.last_error = f"{step_name} error: {exc}"
                    emit(f"Update step '{step_name}' failed: {exc}")
                    continue

                if step_name == 'yt-dlp -U' and not pip_fallback_added:
                    combined_low = f"{result.stdout or ''}\n{result.stderr or ''}".lower()
                    if 'installed yt-dlp with pip' in combined_low or 'wheel from pypi' in combined_low:
                        pip_fallback_added = True
                        attempts.extend(self._build_pip_attempts(sys.executable, proxy))
                        emit("Detected pip-managed yt-dlp, switching to pip upgrade...")
                        continue

                after_ver = self.get_current_version()
                reached_latest = bool(
                    self.latest_version and after_ver and not self._is_newer(self.latest_version, after_ver)
                )
                advanced = bool(after_ver and before_ver and self._is_newer(after_ver, before_ver))
                if reached_latest or (result.returncode == 0 and advanced):
                    self.update_available = (
                        self._is_newer(self.latest_version, after_ver)
                        if (self.latest_version and after_ver)
                        else False
                    )
                    if before_ver and after_ver and before_ver != after_ver:
                        emit(f"YT-DLP updated successfully! ({before_ver} -> {after_ver})")
                    else:
                        emit("YT-DLP updated successfully!")
                    return True

                if result.returncode != 0:
                    self.last_error = f"{step_name}: {self._summarize_error(result)}"
                else:
                    self.last_error = (
                        f"{step_name}: finished without changing active version "
                        f"({after_ver or before_ver or 'unknown'})"
                    )
                if idx < len(attempts):
                    emit(f"Retrying update with fallback ({attempts[idx][0]})...")

            after_ver = self.get_current_version()
            if self.latest_version and after_ver and not self._is_newer(self.latest_version, after_ver):
                self.update_available = False
                emit("YT-DLP updated successfully!")
                return True

            local_exe = _get_local_ytdlp_exe()
            if method == 'standalone' and local_exe and os.path.normcase(info.get('exe') or '') == os.path.normcase(local_exe):
                emit("Retrying update with fallback (direct binary download)...")
                ok, err = self._download_standalone_ytdlp(local_exe)
                if ok:
                    after_ver = self.get_current_version()
                    reached_latest = bool(
                        self.latest_version and after_ver and not self._is_newer(self.latest_version, after_ver)
                    )
                    advanced = bool(after_ver and before_ver and self._is_newer(after_ver, before_ver))
                    if reached_latest or advanced:
                        self.update_available = (
                            self._is_newer(self.latest_version, after_ver)
                            if (self.latest_version and after_ver)
                            else False
                        )
                        if before_ver and after_ver and before_ver != after_ver:
                            emit(f"YT-DLP updated successfully! ({before_ver} -> {after_ver})")
                        else:
                            emit("YT-DLP updated successfully!")
                        return True
                elif err:
                    self.last_error = f"direct binary download: {err}"

            if self.latest_version and after_ver:
                self.update_available = self._is_newer(self.latest_version, after_ver)
            emit(f"Update failed: {self.last_error or 'unknown error'}")
            return False
        except Exception as e:
            self.last_error = str(e)
            emit(f"Update error: {str(e)}")
            return False


# ---------------------------------------------------------------------------
# AccountManager & Built-in WebView2 Login Worker (Preserved from V1.07)
# ---------------------------------------------------------------------------

_LOGIN_DESKTOP_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

_CUSTOM_SITE_ACCENTS = (
    '#6366f1', '#0891b2', '#9333ea', '#16a34a',
    '#ea580c', '#475569', '#2563eb', '#db2777',
)
_TWO_LEVEL_TLDS = {
    'co.uk', 'org.uk', 'gov.uk', 'ac.uk', 'com.cn', 'net.cn', 'org.cn',
    'gov.cn', 'com.tw', 'org.tw', 'com.hk', 'co.jp', 'ne.jp', 'or.jp',
    'ac.jp', 'co.kr', 'com.au', 'com.br', 'com.sg', 'com.my', 'co.nz',
}

# Guest, analytics, UI preference, anti-bot/WAF, and CSRF cookies that NEVER prove authentication
GUEST_COOKIE_EXACT_NAMES = frozenset({
    # Anti-bot / WAF / CDN
    'cf_clearance', '__cf_bm', '__cfduid', '__cflb', '__cfruid', 'cf_chl_2',
    'cf_chl_rc_m', 'cf_chl_rc_ni', 'cf_use_ob', 'cf_ob_info',
    '__ddg1_', '__ddg2_', '__ddg5_', '__ddg8_', '__ddg9_', '__ddg10_',
    '__ddgid_', '__ddgmark_', 'ak_bmsc', 'bm_sv', 'bm_sz', 'bm_mi',
    'abck', '_abck', 'datadome', 'incap_ses', 'visid_incap', 'reese84',
    'px3', '_px3', '_px2', '_pxvid', '_pxff_cc',
    # Analytics / Ads
    '_ga', '_gid', '_gat', '_gcl_au', '_fbp', '_fbc', '_tt_enable_cookie', '_ttp',
    'amplitude_id', 'ajs_anonymous_id', 'ajs_user_id', 'mp_mixpanel', 'intercom-id',
    'hubspotutk', '__hstc', '__hssc', '__hssrc', '_clck', '_clsk',
    'nid', 'consent', 'socs', 'aec', 'pm_sess',
    # Locale / UI / Consent / CSRF / Guest IDs
    'lang', 'language', 'locale', 'hl', 'gl', 'theme', 'color_scheme', 'dark_mode',
    'timezone', 'tz', 'country', 'region', 'currency',
    'cookie_consent', 'cookieconsent_status', 'cookies_accepted', 'gdpr', 'ccpa',
    'optanonconsent', 'optanonalertboxclosed', 'euconsent-v2',
    'csrftoken', 'csrf_token', 'xsrf-token', 'xsrf_token', '_csrf', 'csrf', '__host-csrf',
    'device_id', 'guest_id', 'guest_id_ads', 'guest_id_marketing', 'personalization_id',
    'ct0', 'gt', 'att', 'kdt', 'mid', 'ig_did', 'ig_nrcb', 'datr', 'wd', 'dpr', 'rur',
    'ttwid', 'tt_csrf_token', 'mstoken', 'odin_tt', 'passport_csrf_token',
    'passport_csrf_token_default', 'buvid3', 'buvid4', 'b_nut', 'b_lsid',
    '_uuid', 'unique_id', 'visitor_id', 'ysc', 'pref', 'gps', 'client_id',
    'ab_test', 'show_nsfw', 'mature', 'age_verified', 'over18',
})

GUEST_COOKIE_PREFIXES = (
    'cf_', '__cf', '__ddg', '_ga', '_gid', '_gat', '_gcl_', '_hj', '_clck', '_clsk',
    '_px', '_fb', '_ym_', '_pk_', '__utm', 'utm_', '__hs', 'bm_', 'ak_',
    'incap_ses_', 'visid_incap_', 'nlbi_', 'optanon', 'cookieconsent', 'euconsent',
    'guest_', 'csrf', 'xsrf', 'amp_', 'mp_', 'ajs_', 'intercom-', 'i18n',
)

_LOGIN_PATH_RE = re.compile(
    r'(?:^|/)(?:login|signin|sign-in|sign_in|log_in|log-in|auth|oauth|sso|passport|accounts/login|i/flow/login|session/new|register|signup)(?:/|$)',
    re.IGNORECASE,
)


class AccountManager:
    """Multi-platform & custom website login, Netscape cookie storage, Favicon cache & URL matching."""

    def __init__(self, cookies_dir=None, proxy_getter=None):
        self.cookies_dir = cookies_dir or COOKIES_DIR
        self._proxy_getter = proxy_getter
        self._active_logins = set()
        self._lock = threading.Lock()
        self._custom_sites = []
        self._load_custom_sites()
        self.cleanup_invalid_cookie_files()

    @property
    def custom_sites_file(self):
        return os.path.join(self.cookies_dir, 'custom_sites.json')

    @property
    def favicons_dir(self):
        return os.path.join(self.cookies_dir, '.favicons')

    @staticmethod
    def normalize_login_url(raw_url):
        text = (raw_url or '').strip()
        if not text:
            return ''
        if not re.match(r'^https?://', text, re.IGNORECASE):
            text = 'https://' + text
        parsed = urlsplit(text)
        host = (parsed.hostname or '').strip().lower()
        if not host or ('.' not in host and host != 'localhost'):
            return ''
        return text

    @staticmethod
    def extract_main_domain(url_or_host):
        text = (url_or_host or '').strip()
        if not text:
            return ''
        if '://' not in text:
            text = 'https://' + text
        try:
            host = (urlsplit(text).hostname or '').strip().lower().strip('.')
        except Exception:
            return ''
        if not host:
            return ''
        if host.startswith('www.'):
            host = host[4:]
        if re.match(r'^\d+(?:\.\d+){3}$', host) or ':' in host:
            return host
        parts = [p for p in host.split('.') if p]
        if len(parts) <= 2:
            return '.'.join(parts)
        tail2 = '.'.join(parts[-2:])
        if tail2 in _TWO_LEVEL_TLDS and len(parts) >= 3:
            return '.'.join(parts[-3:])
        return tail2

    @classmethod
    def parse_domains_text(cls, raw_text):
        if not raw_text:
            return []
        tokens = [t.strip() for t in re.split(r'[,，;\s]+', raw_text.strip()) if t.strip()]
        out = []
        seen = set()
        for tok in tokens:
            item = tok.strip().lstrip('*.')
            if '://' in item or '/' in item:
                try:
                    parsed = urlsplit(item if '://' in item else 'https://' + item)
                    item = (parsed.hostname or '').strip().lower()
                except Exception:
                    continue
            else:
                item = item.split(':')[0].strip().lower()
            item = item.lstrip('.')
            if item.startswith('www.') and item.count('.') >= 2:
                item = item[4:]
            if not item or ('.' not in item and item != 'localhost'):
                continue
            if item not in seen:
                seen.add(item)
                out.append(item)
        return out

    def _normalize_custom_record(self, rec):
        if not isinstance(rec, dict):
            return None
        sid = str(rec.get('id') or '').strip()
        name = str(rec.get('name') or rec.get('name_en') or '').strip()
        login_url = self.normalize_login_url(rec.get('login_url', ''))
        if not sid or not name or not login_url:
            return None
        raw_url_domains = rec.get('url_domains') or []
        url_domains = tuple(self.parse_domains_text(','.join(raw_url_domains))) if raw_url_domains else ()
        main_dom = self.extract_main_domain(login_url)
        if not url_domains and main_dom:
            url_domains = (main_dom,)
        cookie_domains = list(url_domains)
        if main_dom and main_dom not in cookie_domains:
            cookie_domains.append(main_dom)
        fav_file = str(rec.get('favicon_file') or f"{sid}.png").strip()
        fav_path = os.path.join(self.favicons_dir, fav_file) if fav_file else ''
        accent = str(rec.get('accent') or _CUSTOM_SITE_ACCENTS[abs(hash(sid)) % len(_CUSTOM_SITE_ACCENTS)])
        return {
            'id': sid,
            'storage_key': str(rec.get('storage_key') or sid),
            'name_zh': name,
            'name_en': name,
            'login_url': login_url,
            'url_domains': url_domains,
            'cookie_domains': tuple(cookie_domains),
            'auth_cookie_names': (),
            'accent': accent,
            'is_custom': True,
            'favicon_file': fav_file,
            'favicon_path': fav_path,
        }

    def _load_custom_sites(self):
        loaded = []
        path = self.custom_sites_file
        if os.path.isfile(path):
            try:
                with open(path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                if isinstance(data, list):
                    seen = set(ACCOUNT_PLATFORM_BY_ID.keys())
                    for rec in data:
                        norm = self._normalize_custom_record(rec)
                        if norm and norm['id'] not in seen:
                            seen.add(norm['id'])
                            loaded.append(norm)
            except Exception:
                loaded = []
        with self._lock:
            self._custom_sites = loaded

    def _save_custom_sites(self):
        self.ensure_cookies_dir()
        with self._lock:
            serializable = [
                {
                    'id': p['id'],
                    'storage_key': p['storage_key'],
                    'name': p['name_en'],
                    'login_url': p['login_url'],
                    'url_domains': list(p['url_domains']),
                    'cookie_domains': list(p['cookie_domains']),
                    'accent': p['accent'],
                    'favicon_file': p.get('favicon_file', f"{p['id']}.png"),
                }
                for p in self._custom_sites
            ]
        tmp_path = f"{self.custom_sites_file}.tmp.{os.getpid()}"
        with open(tmp_path, 'w', encoding='utf-8') as f:
            json.dump(serializable, f, ensure_ascii=False, indent=2)
        os.replace(tmp_path, self.custom_sites_file)

    def get_custom_platforms(self):
        with self._lock:
            return list(self._custom_sites)

    def get_platforms(self):
        return list(ACCOUNT_PLATFORMS) + self.get_custom_platforms()

    def get_platform(self, platform_id):
        if platform_id in ACCOUNT_PLATFORM_BY_ID:
            return ACCOUNT_PLATFORM_BY_ID[platform_id]
        with self._lock:
            for p in self._custom_sites:
                if p['id'] == platform_id:
                    return p
        return None

    def get_shared_platforms(self, platform_id):
        plat = self.get_platform(platform_id)
        if not plat:
            return []
        key = plat['storage_key']
        return [p for p in self.get_platforms() if p['storage_key'] == key]

    def get_cookie_path(self, platform_id_or_key):
        plat = self.get_platform(platform_id_or_key)
        key = plat['storage_key'] if plat else platform_id_or_key
        return os.path.join(self.cookies_dir, f"{key}.txt")

    def get_profile_dir(self, platform_id_or_key):
        plat = self.get_platform(platform_id_or_key)
        key = plat['storage_key'] if plat else platform_id_or_key
        return os.path.join(self.cookies_dir, '.profiles', key)

    def ensure_cookies_dir(self):
        os.makedirs(self.cookies_dir, exist_ok=True)
        return self.cookies_dir

    def add_custom_site(self, name, login_url, domains_text=''):
        clean_name = (name or '').strip()
        if not clean_name:
            raise ValueError("Website name is required")
        clean_url = self.normalize_login_url(login_url)
        if not clean_url:
            raise ValueError("Invalid login URL")

        main_dom = self.extract_main_domain(clean_url)
        parsed_domains = self.parse_domains_text(domains_text)
        if not parsed_domains and main_dom:
            parsed_domains = [main_dom]

        slug_src = re.sub(r'[^a-z0-9]+', '_', (main_dom or clean_name).lower()).strip('_')
        slug_src = (slug_src or 'site')[:24]
        existing_ids = {p['id'] for p in self.get_platforms()}
        base_id = f"custom_{slug_src}"
        sid = base_id
        idx = 2
        while sid in existing_ids:
            sid = f"{base_id}_{idx}"
            idx += 1

        accent = _CUSTOM_SITE_ACCENTS[len(self._custom_sites) % len(_CUSTOM_SITE_ACCENTS)]
        raw = {
            'id': sid,
            'storage_key': sid,
            'name': clean_name,
            'login_url': clean_url,
            'url_domains': parsed_domains,
            'accent': accent,
            'favicon_file': f"{sid}.png",
        }
        plat = self._normalize_custom_record(raw)
        with self._lock:
            self._custom_sites.append(plat)
        self._save_custom_sites()
        return plat

    def delete_custom_site(self, platform_id):
        plat = self.get_platform(platform_id)
        if not plat or not plat.get('is_custom'):
            return False
        self.logout(platform_id)
        fav_path = plat.get('favicon_path') or ''
        if fav_path and os.path.isfile(fav_path):
            try:
                os.remove(fav_path)
            except Exception:
                pass
        with self._lock:
            self._custom_sites = [p for p in self._custom_sites if p['id'] != platform_id]
        self._save_custom_sites()
        return True

    def fetch_favicon_async(self, platform_id, on_done=None):
        plat = self.get_platform(platform_id)
        if not plat or not plat.get('is_custom'):
            return

        def worker():
            saved = False
            try:
                from io import BytesIO
                from PIL import Image
                from urllib.parse import urljoin

                login_url = plat.get('login_url', '')
                parsed = urlsplit(login_url)
                origin = f"{parsed.scheme}://{parsed.netloc}" if parsed.scheme and parsed.netloc else ''
                main_dom = self.extract_main_domain(login_url) or (plat.get('url_domains') or ('',))[0]

                proxy = ''
                if callable(self._proxy_getter):
                    try:
                        proxy = (self._proxy_getter() or '').strip()
                    except Exception:
                        proxy = ''

                handlers = []
                if proxy:
                    proxy_url = proxy if '://' in proxy else f'http://{proxy}'
                    handlers.append(urllib.request.ProxyHandler({'http': proxy_url, 'https': proxy_url}))
                opener = urllib.request.build_opener(*handlers)

                def _fetch_bytes(u, timeout=5):
                    req = urllib.request.Request(u, headers={'User-Agent': _LOGIN_DESKTOP_UA})
                    with opener.open(req, timeout=timeout) as resp:
                        return resp.read(512 * 1024)

                candidates = []
                if origin:
                    candidates.append(f"{origin}/favicon.ico")
                if main_dom:
                    candidates.append(f"https://www.google.com/s2/favicons?domain={main_dom}&sz=128")
                    candidates.append(f"https://icons.duckduckgo.com/ip3/{main_dom}.ico")

                def _try_save_img(raw_bytes):
                    if not raw_bytes or len(raw_bytes) < 32:
                        return False
                    with Image.open(BytesIO(raw_bytes)) as im:
                        im.load()
                        rgba = im.convert('RGBA')
                        if rgba.width < 8 or rgba.height < 8:
                            return False
                        resample = getattr(Image, 'Resampling', Image).LANCZOS
                        rgba = rgba.resize((128, 128), resample=resample)
                        os.makedirs(self.favicons_dir, exist_ok=True)
                        out_path = plat.get('favicon_path') or os.path.join(self.favicons_dir, f"{plat['id']}.png")
                        tmp_path = f"{out_path}.tmp.{os.getpid()}"
                        rgba.save(tmp_path, format='PNG')
                        os.replace(tmp_path, out_path)
                        return True

                for idx, cand_url in enumerate(candidates):
                    try:
                        data = _fetch_bytes(cand_url, timeout=5)
                        if _try_save_img(data):
                            saved = True
                            break
                    except Exception:
                        pass
                    if idx == 0 and origin:
                        try:
                            html = _fetch_bytes(origin + '/', timeout=4).decode('utf-8', errors='ignore')
                            m = re.search(
                                r'<link[^>]+rel=["\'][^"\']*icon[^"\']*["\'][^>]+href=["\']([^"\']+)["\']',
                                html,
                                re.IGNORECASE,
                            ) or re.search(
                                r'<link[^>]+href=["\']([^"\']+)["\'][^>]+rel=["\'][^"\']*icon[^"\']*["\']',
                                html,
                                re.IGNORECASE,
                            )
                            if m:
                                icon_url = urljoin(origin + '/', m.group(1).strip())
                                if not icon_url.lower().endswith('.svg'):
                                    data2 = _fetch_bytes(icon_url, timeout=5)
                                    if _try_save_img(data2):
                                        saved = True
                                        break
                        except Exception:
                            pass
            except Exception:
                saved = False
            if saved and callable(on_done):
                try:
                    on_done(platform_id)
                except Exception:
                    pass

        threading.Thread(target=worker, daemon=True).start()

    @staticmethod
    def _domain_matches(host, domain_pattern):
        h = (host or '').strip().lower().lstrip('.')
        d = (domain_pattern or '').strip().lower().lstrip('.')
        if not h or not d:
            return False
        return h == d or h.endswith('.' + d)

    def match_platform_by_url(self, url):
        if not url or not isinstance(url, str):
            return None
        text = url.strip()
        if not re.match(r'^https?://', text, re.IGNORECASE):
            return None
        try:
            host = (urlsplit(text).hostname or '').lower()
        except Exception:
            return None
        if not host:
            return None

        best_match = None
        best_len = -1
        for plat in self.get_platforms():
            for dom in plat.get('url_domains', ()):
                if self._domain_matches(host, dom) and len(dom) > best_len:
                    best_match = plat
                    best_len = len(dom)
        return best_match

    @staticmethod
    def parse_netscape_cookies(filepath):
        items = []
        if not filepath or not os.path.isfile(filepath):
            return items
        try:
            with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
                for raw in f:
                    line = raw.strip()
                    if not line:
                        continue
                    if line.startswith('#HttpOnly_'):
                        line = line[len('#HttpOnly_'):]
                    elif line.startswith('#'):
                        continue
                    parts = line.split('\t')
                    if len(parts) < 7:
                        continue
                    try:
                        exp = int(float(parts[4]))
                    except Exception:
                        exp = 0
                    items.append({
                        'domain': parts[0],
                        'include_subdomains': parts[1].upper() == 'TRUE',
                        'path': parts[2] or '/',
                        'secure': parts[3].upper() == 'TRUE',
                        'expires': exp,
                        'name': parts[5],
                        'value': parts[6],
                    })
        except Exception:
            return []
        return items

    @classmethod
    def write_netscape_cookies(cls, filepath, cookies, allowed_domains=None):
        os.makedirs(os.path.dirname(os.path.abspath(filepath)), exist_ok=True)
        lines = [
            "# Netscape HTTP Cookie File",
            "# https://curl.se/docs/http-cookies.html",
            "# This file was generated by LeroDrop.",
            "",
        ]
        seen = set()
        written = 0
        for c in cookies:
            domain = str(c.get('domain') or '').strip()
            name = str(c.get('name') or '').replace('\t', '').replace('\r', '').replace('\n', '')
            value = str(c.get('value') or '').replace('\t', '').replace('\r', '').replace('\n', '')
            path = str(c.get('path') or '/').replace('\t', '').replace('\r', '').replace('\n', '') or '/'
            if not domain or not name:
                continue
            if allowed_domains and not any(cls._domain_matches(domain, d) for d in allowed_domains):
                continue
            dedup_key = (domain.lower(), path, name)
            if dedup_key in seen:
                continue
            seen.add(dedup_key)
            include_sub = 'TRUE' if domain.startswith('.') else 'FALSE'
            secure = 'TRUE' if c.get('secure') else 'FALSE'
            try:
                expires = max(0, int(c.get('expires') or 0))
            except Exception:
                expires = 0
            lines.append(f"{domain}\t{include_sub}\t{path}\t{secure}\t{expires}\t{name}\t{value}")
            written += 1

        tmp_path = f"{filepath}.tmp.{os.getpid()}"
        with open(tmp_path, 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(lines) + '\n')
        os.replace(tmp_path, filepath)
        return written

    @staticmethod
    def is_guest_or_noise_cookie(name):
        low = (name or '').strip().lower()
        if not low:
            return True
        if low in GUEST_COOKIE_EXACT_NAMES:
            return True
        return any(low.startswith(pref) for pref in GUEST_COOKIE_PREFIXES)

    @classmethod
    def filter_effective_cookies(cls, cookies, allowed_domains=None):
        if not cookies:
            return []
        dom_list = tuple(allowed_domains or ())
        now = time.time()
        effective = []
        for c in cookies:
            name = (c.get('name') or '').strip()
            val = c.get('value') or ''
            if not name or not val:
                continue
            if cls.is_guest_or_noise_cookie(name):
                continue
            dom = c.get('domain', '')
            if dom_list and not any(cls._domain_matches(dom, d) for d in dom_list):
                continue
            exp = c.get('expires', 0)
            if exp and exp < now:
                continue
            effective.append(c)
        return effective

    @staticmethod
    def is_still_on_login_page(current_url, initial_login_url=''):
        cur = (current_url or '').strip()
        if not cur or cur.lower().startswith('about:'):
            return True
        try:
            parsed_cur = urlsplit(cur)
        except Exception:
            return True
        cur_host = (parsed_cur.hostname or '').lower()
        cur_path = '/' + (parsed_cur.path or '').strip('/')
        if _LOGIN_PATH_RE.search(cur_path):
            return True
        if initial_login_url:
            try:
                parsed_init = urlsplit(initial_login_url.strip())
                init_host = (parsed_init.hostname or '').lower()
                init_path = '/' + (parsed_init.path or '').strip('/')
                if init_path != '/' and cur_host == init_host and cur_path == init_path:
                    return True
            except Exception:
                pass
        return False

    @classmethod
    def effective_cookie_signature(cls, cookies, allowed_domains=None):
        sig = set()
        for c in cls.filter_effective_cookies(cookies, allowed_domains=allowed_domains):
            sig.add(((c.get('domain') or '').lower(), c.get('name', ''), c.get('value', '')))
        return sig

    @classmethod
    def _cookies_match_rules(cls, cookies, auth_names=None, allowed_domains=None):
        if not cookies:
            return False
        auth_set = set(auth_names or ())
        dom_list = tuple(allowed_domains or ())
        now = time.time()
        if auth_set:
            for c in cookies:
                name = c.get('name', '')
                val = c.get('value', '')
                if not val or name not in auth_set or cls.is_guest_or_noise_cookie(name):
                    continue
                dom = c.get('domain', '')
                if dom_list and not any(cls._domain_matches(dom, d) for d in dom_list):
                    continue
                exp = c.get('expires', 0)
                if exp and exp < now:
                    continue
                return True
            return False
        return len(cls.filter_effective_cookies(cookies, allowed_domains=allowed_domains)) > 0

    @classmethod
    def validate_login_submission(
        cls,
        cookies,
        *,
        auth_names=(),
        allowed_domains=(),
        current_url='',
        login_url='',
        initial_effective_sig=None,
        frontend_tokens=None,
        user_confirmed=False,
        check_storage_auth=False,
        was_logged_in=False,
    ):
        auth_tuple = tuple(auth_names or ())
        dom_tuple = tuple(allowed_domains or ())

        if auth_tuple:
            if cls._cookies_match_rules(cookies, auth_names=auth_tuple, allowed_domains=dom_tuple):
                return True, 'auth_cookie'
            return False, 'no_auth_cookie'

        if not user_confirmed:
            return False, 'needs_confirm'

        if cls.is_still_on_login_page(current_url, login_url):
            return False, 'still_on_login_page'

        effective = cls.filter_effective_cookies(cookies, allowed_domains=dom_tuple)
        if initial_effective_sig is not None and not was_logged_in:
            cur_sig = cls.effective_cookie_signature(cookies, allowed_domains=dom_tuple)
            has_new_effective = bool(cur_sig - set(initial_effective_sig))
        else:
            has_new_effective = len(effective) > 0

        if has_new_effective:
            return True, 'effective_cookie'

        valid_tokens = [
            str(tok).strip() for tok in (frontend_tokens or ())
            if isinstance(tok, str) and len(tok.strip()) >= 16
        ]
        if check_storage_auth and valid_tokens:
            return True, 'storage_token'

        return False, 'only_guest_cookies'

    def has_valid_auth_cookies(self, platform_id, cookies):
        plat = self.get_platform(platform_id)
        if not plat or not cookies:
            return False
        return self._cookies_match_rules(
            cookies,
            auth_names=plat.get('auth_cookie_names'),
            allowed_domains=plat.get('cookie_domains') or plat.get('url_domains'),
        )

    def cleanup_invalid_cookie_files(self):
        removed = []
        seen_paths = set()
        for plat in self.get_platforms():
            key = plat['storage_key']
            with self._lock:
                if key in self._active_logins:
                    continue
            path = self.get_cookie_path(key)
            if path in seen_paths or not os.path.isfile(path):
                continue
            seen_paths.add(path)
            cookies = self.parse_netscape_cookies(path)
            doms = plat.get('cookie_domains') or plat.get('url_domains')
            valid = self.has_valid_auth_cookies(plat['id'], cookies)
            if not valid:
                effective = self.filter_effective_cookies(cookies, allowed_domains=doms)
                if not cookies or len(effective) == 0:
                    try:
                        os.remove(path)
                        removed.append(path)
                    except Exception:
                        pass
        return removed

    def get_status(self, platform_id):
        plat = self.get_platform(platform_id)
        if not plat:
            return {'logged_in': False, 'logging_in': False, 'cookie_path': '', 'cookie_count': 0, 'storage_key': ''}
        key = plat['storage_key']
        path = self.get_cookie_path(key)
        cookies = self.parse_netscape_cookies(path)
        logged_in = self.has_valid_auth_cookies(platform_id, cookies)
        with self._lock:
            logging_in = key in self._active_logins
        return {
            'logged_in': logged_in,
            'logging_in': logging_in,
            'cookie_path': path,
            'cookie_count': len(cookies) if logged_in else 0,
            'storage_key': key,
        }

    def is_logged_in(self, platform_id):
        return self.get_status(platform_id)['logged_in']

    def is_logging_in(self, platform_id):
        plat = self.get_platform(platform_id)
        if not plat:
            return False
        with self._lock:
            return plat['storage_key'] in self._active_logins

    def resolve_cookie_for_url(self, url):
        if not url or not isinstance(url, str):
            return None, None
        text = url.strip()
        if not re.match(r'^https?://', text, re.IGNORECASE):
            return None, None
        try:
            host = (urlsplit(text).hostname or '').lower()
        except Exception:
            return None, None
        if not host:
            return None, None

        candidates = []
        for plat in self.get_platforms():
            matched_lens = [
                len(dom) for dom in plat.get('url_domains', ())
                if self._domain_matches(host, dom)
            ]
            if matched_lens:
                candidates.append((max(matched_lens), plat))

        candidates.sort(key=lambda item: (-item[0], 1 if item[1].get('is_custom') else 0))
        for _dom_len, plat in candidates:
            st = self.get_status(plat['id'])
            if st['logged_in'] and os.path.isfile(st['cookie_path']):
                return st['cookie_path'], plat
        return None, None

    def logout(self, platform_id):
        plat = self.get_platform(platform_id)
        if not plat:
            return False
        key = plat['storage_key']
        cookie_path = self.get_cookie_path(key)
        profile_dir = self.get_profile_dir(key)
        if os.path.isfile(cookie_path):
            try:
                os.remove(cookie_path)
            except Exception:
                pass
        if os.path.isdir(profile_dir):
            shutil.rmtree(profile_dir, ignore_errors=True)
        return True

    @staticmethod
    def is_webview_available():
        return importlib.util.find_spec('webview') is not None

    def get_platform_cards_state(self):
        self.cleanup_invalid_cookie_files()
        cards = []
        for plat in self.get_platforms():
            st = self.get_status(plat['id'])
            shared = self.get_shared_platforms(plat['id'])
            fav_uri = ''
            fav_path = plat.get('favicon_path') or ''
            if fav_path and os.path.isfile(fav_path):
                try:
                    with open(fav_path, 'rb') as f:
                        fav_uri = 'data:image/png;base64,' + base64.b64encode(f.read()).decode('ascii')
                except Exception:
                    fav_uri = ''
            cards.append({
                'id': plat['id'],
                'storage_key': plat['storage_key'],
                'name_zh': plat['name_zh'],
                'name_en': plat['name_en'],
                'login_url': plat['login_url'],
                'url_domains': list(plat.get('url_domains', ())),
                'accent': plat.get('accent', '#6366f1'),
                'is_custom': bool(plat.get('is_custom', False)),
                'logged_in': bool(st['logged_in']),
                'logging_in': bool(st['logging_in']),
                'cookie_count': int(st['cookie_count']),
                'cookie_path': st['cookie_path'],
                'shared_ids': [s['id'] for s in shared],
                'favicon_data_uri': fav_uri,
            })
        return cards

    def start_login_async(self, platform_id, lang='zh', on_complete=None):
        plat = self.get_platform(platform_id)
        if not plat:
            return False
        key = plat['storage_key']
        with self._lock:
            if key in self._active_logins:
                return False
            self._active_logins.add(key)

        self.ensure_cookies_dir()
        cookie_path = self.get_cookie_path(key)
        profile_dir = self.get_profile_dir(key)
        os.makedirs(profile_dir, exist_ok=True)
        proxy = ''
        if callable(self._proxy_getter):
            try:
                proxy = (self._proxy_getter() or '').strip()
            except Exception:
                proxy = ''

        payload = {
            'platform_id': plat['id'],
            'storage_key': key,
            'platform_name': plat['name_zh'] if lang == 'zh' else plat['name_en'],
            'login_url': plat['login_url'],
            'cookie_domains': list(plat.get('cookie_domains', ())),
            'auth_cookie_names': list(plat.get('auth_cookie_names', ())),
            'is_custom': bool(plat.get('is_custom', False)),
            'check_storage_auth': bool(plat.get('check_storage_auth', False)),
            'was_logged_in': bool(self.is_logged_in(platform_id)),
            'cookie_path': cookie_path,
            'profile_dir': profile_dir,
            'lang': lang,
            'proxy': proxy,
            'icon_path': get_app_icon_path() or '',
        }

        def worker():
            res_info = {'status': 'error', 'saved': False, 'count': 0, 'error': '', 'platform_id': platform_id}
            payload_file = os.path.join(self.cookies_dir, f'.login_req_{key}_{os.getpid()}_{int(time.time() * 1000)}.json')
            try:
                with open(payload_file, 'w', encoding='utf-8') as f:
                    json.dump(payload, f, ensure_ascii=False)

                if getattr(sys, 'frozen', False):
                    cmd = [sys.executable, '--internal-account-login', payload_file]
                else:
                    py_exe = _resolve_console_python(sys.executable)
                    entry_py = os.path.join(_APP_DIR, 'LeroDrop.py')
                    script_target = entry_py if os.path.isfile(entry_py) else os.path.abspath(__file__)
                    cmd = [py_exe, script_target, '--internal-account-login', payload_file]

                env = _subprocess_utf8_env()
                if proxy:
                    extra_arg = f'--proxy-server={proxy}'
                    prev = env.get('WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS', '').strip()
                    env['WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS'] = f"{prev} {extra_arg}".strip() if prev else extra_arg

                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    encoding='utf-8',
                    errors='replace',
                    env=env,
                    creationflags=CREATION_FLAGS,
                )
                marker = '__ACCOUNT_LOGIN_RESULT__:'
                parsed = None
                for line in reversed((proc.stdout or '').splitlines()):
                    if line.startswith(marker):
                        try:
                            parsed = json.loads(line[len(marker):])
                            break
                        except Exception:
                            pass
                if isinstance(parsed, dict):
                    res_info.update(parsed)
                elif proc.returncode != 0:
                    err_text = (proc.stderr or proc.stdout or f'exit code {proc.returncode}').strip()
                    res_info['status'] = 'error'
                    res_info['error'] = err_text[-600:]
                else:
                    res_info['status'] = 'cancelled'
            except Exception as e:
                res_info['status'] = 'error'
                res_info['error'] = str(e)
            finally:
                try:
                    if os.path.isfile(payload_file):
                        os.remove(payload_file)
                except Exception:
                    pass
                with self._lock:
                    self._active_logins.discard(key)
                if callable(on_complete):
                    try:
                        on_complete(res_info)
                    except Exception:
                        pass

        threading.Thread(target=worker, daemon=True).start()
        return True


def _run_account_login_webview(payload_path):
    """Run lightweight PyWebView(WebView2) login window in child process with strict save rules."""
    result = {'status': 'cancelled', 'saved': False, 'count': 0, 'error': ''}
    try:
        with open(payload_path, 'r', encoding='utf-8') as f:
            cfg = json.load(f)
    except Exception as e:
        print('__ACCOUNT_LOGIN_RESULT__:' + json.dumps({'status': 'error', 'error': f'Invalid payload: {e}'}, ensure_ascii=False), flush=True)
        return 1

    try:
        import webview
        import webview.menu as wm
    except Exception as e:
        print('__ACCOUNT_LOGIN_RESULT__:' + json.dumps({'status': 'error', 'error': f'pywebview import error: {e}'}, ensure_ascii=False), flush=True)
        return 1

    plat_id = cfg.get('platform_id', '')
    plat_name = cfg.get('platform_name', plat_id)
    login_url = cfg.get('login_url', '')
    cookie_domains = tuple(cfg.get('cookie_domains') or ())
    auth_cookie_names = tuple(cfg.get('auth_cookie_names') or ())
    check_storage_auth = bool(cfg.get('check_storage_auth', False))
    was_logged_in = bool(cfg.get('was_logged_in', False))
    cookie_path = cfg.get('cookie_path', '')
    profile_dir = cfg.get('profile_dir', '')
    lang = cfg.get('lang', 'zh')
    icon_path = cfg.get('icon_path') or None
    is_zh = (lang == 'zh')

    if profile_dir:
        os.makedirs(profile_dir, exist_ok=True)

    webview.settings['OPEN_EXTERNAL_LINKS_IN_BROWSER'] = False

    if auth_cookie_names:
        base_title = (
            f"登录 {plat_name} — 请先完成登录（直接关闭窗口将取消并放弃保存）"
            if is_zh else
            f"Sign in to {plat_name} — Complete sign-in first (closing window cancels without saving)"
        )
    else:
        base_title = (
            f"登录 {plat_name} — 完成后请点击下方「我已完成登录 / 保存登录态」（直接关闭窗口不保存）"
            if is_zh else
            f"Sign in to {plat_name} — Click 'I've Signed In / Save' below when done (closing window cancels)"
        )

    auto_saved_title = (
        f"[已自动保存登录态] {plat_name} — 可关闭窗口"
        if is_zh else
        f"[Session Saved] {plat_name} — Safe to close this window"
    )
    ready_confirm_title = (
        f"[请确认保存] {plat_name} — 请点击「我已完成登录 / 保存登录态」完成绑定"
        if is_zh else
        f"[Ready to Save] {plat_name} — Click 'I've Signed In / Save' to bind account"
    )

    state = {
        'ready': False,
        'finalized': False,
        'stop_poll': False,
        'auto_saved': False,
        'ready_prompted': False,
        'initial_auth_sig': None,
        'initial_effective_sig': None,
        'initial_tokens': set(),
    }
    capture_lock = threading.Lock()
    confirm_lock = threading.Lock()

    def _auth_cookie_signature(cookies):
        if not auth_cookie_names:
            return set()
        auth_set = set(auth_cookie_names)
        sig = set()
        for c in (cookies or ()):
            name = c.get('name', '')
            val = c.get('value', '')
            if not val or name not in auth_set or AccountManager.is_guest_or_noise_cookie(name):
                continue
            dom = c.get('domain', '')
            if cookie_domains and not any(AccountManager._domain_matches(dom, d) for d in cookie_domains):
                continue
            sig.add((dom.lower(), name, val))
        return sig

    def _capture_all_cookies(win, timeout=5.0):
        if not state['ready']:
            return []
        with capture_lock:
            try:
                form = getattr(win, 'native', None)
                browser = getattr(form, 'browser', None) if form is not None else None
                wv = getattr(browser, 'webview', None) if browser is not None else None
                if form is not None and browser is not None and wv is not None and webview.renderer == 'edgechromium':
                    from System import Action, DateTime, DateTimeKind, Func, Type
                    from System.Collections.Generic import List
                    from System.Threading.Tasks import Task
                    from Microsoft.Web.WebView2.Core import CoreWebView2Cookie
                    from threading import Semaphore

                    epoch = DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc)
                    captured = []
                    sem = Semaphore(0)
                    err_box = [None]

                    def _on_done(task):
                        try:
                            raw = list(task.Result)
                        except Exception as ex:
                            err_box[0] = ex
                            sem.release()
                            return

                        def _parse():
                            try:
                                for c in raw:
                                    try:
                                        exp = 0 if c.IsSession else int((c.Expires.ToUniversalTime() - epoch).TotalSeconds)
                                    except Exception:
                                        exp = 0
                                    captured.append({
                                        'name': str(c.Name),
                                        'value': str(c.Value),
                                        'domain': str(c.Domain),
                                        'path': str(c.Path) or '/',
                                        'secure': bool(c.IsSecure),
                                        'httponly': bool(c.IsHttpOnly),
                                        'expires': max(0, exp),
                                    })
                            except Exception as ex2:
                                err_box[0] = ex2
                            finally:
                                sem.release()

                        try:
                            wv.Invoke(Func[Type](_parse))
                        except Exception as ex3:
                            err_box[0] = ex3
                            sem.release()

                    def _kick():
                        try:
                            core = wv.CoreWebView2
                            if core is None:
                                sem.release()
                                return
                            core.CookieManager.GetCookiesAsync("").ContinueWith(
                                Action[Task[List[CoreWebView2Cookie]]](_on_done),
                                browser.syncContextTaskScheduler,
                            )
                        except Exception as ex4:
                            err_box[0] = ex4
                            sem.release()

                    form.Invoke(Func[Type](_kick))
                    if sem.acquire(timeout=timeout) and err_box[0] is None:
                        return captured
            except Exception:
                pass

            try:
                from email.utils import parsedate_to_datetime
                raw_cookies = win.get_cookies() or []
                out = []
                for sc in raw_cookies:
                    for name, morsel in sc.items():
                        exp = 0
                        exp_str = morsel.get('expires') or ''
                        if exp_str:
                            try:
                                exp = max(0, int(parsedate_to_datetime(exp_str).timestamp()))
                            except Exception:
                                exp = 0
                        out.append({
                            'name': str(name),
                            'value': str(morsel.value),
                            'domain': str(morsel.get('domain') or ''),
                            'path': str(morsel.get('path') or '/'),
                            'secure': bool(morsel.get('secure')),
                            'httponly': bool(morsel.get('httponly')),
                            'expires': exp,
                        })
                return out
            except Exception:
                return []

    def _get_current_url(win):
        try:
            u = win.get_current_url()
            if u:
                return str(u)
        except Exception:
            pass
        try:
            u = win.evaluate_js("window.location.href")
            if u:
                return str(u)
        except Exception:
            pass
        return ''

    def _capture_frontend_auth_tokens(win):
        if not check_storage_auth:
            return []
        try:
            res = win.evaluate_js(
                "(() => {"
                "  try {"
                "    const keys = ['token', 'accessToken', 'access_token', 'auth_token', 'refresh_token', 'user_token'];"
                "    const found = [];"
                "    for (const k of keys) {"
                "      const v = (window.localStorage && window.localStorage.getItem(k)) || '';"
                "      if (typeof v === 'string' && v.trim().length >= 16) found.push(v.trim());"
                "    }"
                "    return JSON.stringify(found);"
                "  } catch (_) { return '[]'; }"
                "})()"
            )
            if isinstance(res, str):
                parsed = json.loads(res)
                if isinstance(parsed, list):
                    return [str(x).strip() for x in parsed if isinstance(x, str) and len(x.strip()) >= 16]
            elif isinstance(res, list):
                return [str(x).strip() for x in res if isinstance(x, str) and len(x.strip()) >= 16]
        except Exception:
            pass
        return []

    def _jwt_expiry(tok):
        try:
            parts = str(tok).split('.')
            if len(parts) == 3:
                pad = '=' * (-len(parts[1]) % 4)
                data = json.loads(base64.urlsafe_b64decode(parts[1] + pad).decode('utf-8'))
                exp = int(data.get('exp') or 0)
                if exp > 0:
                    return exp
        except Exception:
            pass
        return 0

    def _set_bar_status(win, msg, kind='info'):
        if win is None or state['finalized']:
            return
        try:
            payload_js = json.dumps({'msg': msg, 'kind': kind}, ensure_ascii=False)
            win.evaluate_js(f"window.__lerodropSetLoginBarStatus && window.__lerodropSetLoginBarStatus({payload_js})")
        except Exception:
            pass

    def _ensure_floating_bar(win):
        if win is None or state['finalized']:
            return
        labels = json.dumps({
            'confirm': "✓ 我已完成登录 / 保存登录态" if is_zh else "✓ I've Signed In / Save",
            'saving': "正在校验并保存..." if is_zh else "Validating...",
            'cancel': "取消" if is_zh else "Cancel",
            'autoSaved': "✓ 已自动保存登录态，可关闭窗口" if is_zh else "✓ Session Saved — Close Window",
            'isAutoSaved': bool(state['auto_saved']),
        }, ensure_ascii=False)
        script = f"""
        (() => {{
          try {{
            const cfg = {labels};
            window.__lerodropSetLoginBarStatus = function(st) {{
              const host = document.getElementById('__lerodrop_login_bar_host__');
              if (!host || !host.shadowRoot) return;
              const statusEl = host.shadowRoot.getElementById('lerodrop-status');
              const btnOk = host.shadowRoot.getElementById('lerodrop-confirm');
              if (statusEl && st && typeof st.msg === 'string') {{
                statusEl.textContent = st.msg;
                statusEl.dataset.kind = st.kind || 'info';
                statusEl.style.display = st.msg ? 'block' : 'none';
              }}
              if (btnOk) {{
                btnOk.disabled = false;
                btnOk.textContent = cfg.confirm;
              }}
            }};
            if (document.getElementById('__lerodrop_login_bar_host__')) return true;
            const root = document.body || document.documentElement;
            if (!root) return false;
            const host = document.createElement('div');
            host.id = '__lerodrop_login_bar_host__';
            host.style.cssText = 'position:fixed;right:16px;bottom:16px;z-index:2147483647;pointer-events:auto;';
            const sr = host.attachShadow({{ mode: 'open' }});
            sr.innerHTML = `
              <style>
                .bar {{
                  display:flex; flex-direction:column; gap:6px;
                  padding:9px 11px; border-radius:12px;
                  background:rgba(16,17,22,0.92); color:#F4F5F7;
                  border:1px solid rgba(255,255,255,0.16);
                  box-shadow:0 12px 32px rgba(0,0,0,0.45);
                  backdrop-filter:blur(12px); -webkit-backdrop-filter:blur(12px);
                  font:500 12.5px/1.4 'Segoe UI Variable','Segoe UI','Microsoft YaHei UI',sans-serif;
                  max-width:360px;
                }}
                .row {{ display:flex; align-items:center; gap:8px; }}
                button {{
                  appearance:none; border:none; border-radius:8px; cursor:pointer;
                  font:600 12px/1.2 inherit; padding:7px 12px; transition:opacity .15s ease;
                }}
                button:disabled {{ opacity:0.6; cursor:wait; }}
                #lerodrop-confirm {{
                  background:#4F46E5; color:#FFFFFF;
                }}
                #lerodrop-confirm:hover:not(:disabled) {{ opacity:0.9; }}
                #lerodrop-cancel {{
                  background:rgba(255,255,255,0.10); color:#E5E7EB;
                  border:1px solid rgba(255,255,255,0.14);
                }}
                #lerodrop-cancel:hover {{ background:rgba(255,255,255,0.18); }}
                #lerodrop-status {{
                  display:none; font-size:11.5px; line-height:1.4; padding:4px 8px;
                  border-radius:6px; background:rgba(255,255,255,0.06);
                }}
                #lerodrop-status[data-kind="warn"] {{ color:#FBBF24; background:rgba(245,158,11,0.14); }}
                #lerodrop-status[data-kind="ok"] {{ color:#34D399; background:rgba(16,185,129,0.16); }}
              </style>
              <div class="bar">
                <div class="row">
                  <button id="lerodrop-confirm" type="button"></button>
                  <button id="lerodrop-cancel" type="button"></button>
                </div>
                <div id="lerodrop-status"></div>
              </div>
            `;
            const btnOk = sr.getElementById('lerodrop-confirm');
            const btnNo = sr.getElementById('lerodrop-cancel');
            const stEl = sr.getElementById('lerodrop-status');
            btnOk.textContent = cfg.confirm;
            btnNo.textContent = cfg.cancel;
            if (cfg.isAutoSaved) {{
              stEl.textContent = cfg.autoSaved;
              stEl.dataset.kind = 'ok';
              stEl.style.display = 'block';
            }}
            btnOk.addEventListener('click', async () => {{
              if (!window.pywebview || !window.pywebview.api) return;
              btnOk.disabled = true;
              btnOk.textContent = cfg.saving;
              try {{
                const res = await window.pywebview.api.confirm_login();
                if (!res || !res.ok) {{
                  window.__lerodropSetLoginBarStatus({{ msg: (res && res.message) || 'Validation failed', kind: 'warn' }});
                }}
              }} catch (e) {{
                window.__lerodropSetLoginBarStatus({{ msg: String(e), kind: 'warn' }});
              }}
            }});
            btnNo.addEventListener('click', async () => {{
              if (window.pywebview && window.pywebview.api) {{
                await window.pywebview.api.cancel_login();
              }}
            }});
            root.appendChild(host);
            return true;
          }} catch (_) {{ return false; }}
        }})()
        """
        try:
            win.evaluate_js(script)
        except Exception:
            pass

    def _save_cookies_to_disk(cookies_to_write):
        written = AccountManager.write_netscape_cookies(cookie_path, cookies_to_write, allowed_domains=cookie_domains)
        if written > 0:
            result['status'] = 'ok'
            result['saved'] = True
            result['count'] = written
            result['error'] = ''
            return True
        return False

    def _confirm_and_save(win):
        if state['finalized']:
            return False, ''
        with confirm_lock:
            if state['finalized']:
                return False, ''
            cookies = _capture_all_cookies(win, timeout=5.0)
            cur_url = _get_current_url(win)
            frontend_tokens = _capture_frontend_auth_tokens(win) if check_storage_auth else []

            ok, reason = AccountManager.validate_login_submission(
                cookies,
                auth_names=auth_cookie_names,
                allowed_domains=cookie_domains,
                current_url=cur_url,
                login_url=login_url,
                initial_effective_sig=state['initial_effective_sig'],
                frontend_tokens=frontend_tokens,
                user_confirmed=True,
                check_storage_auth=check_storage_auth,
                was_logged_in=was_logged_in,
            )

            if not ok:
                if reason == 'still_on_login_page':
                    msg = (
                        "当前仍在登录页，请先完成登录后再点击保存。"
                        if is_zh else
                        "Still on the login page. Please complete sign-in first."
                    )
                elif reason == 'only_guest_cookies':
                    msg = (
                        "未检测到有效登录会话（仅发现游客/风控 Cookie），请先完成登录。"
                        if is_zh else
                        "No valid login session detected (guest/anti-bot cookies only). Please sign in first."
                    )
                else:
                    msg = (
                        "未检测到核心登录凭证，请确认已登录成功后再保存。"
                        if is_zh else
                        "Core auth cookies not detected yet. Please finish signing in first."
                    )
                _set_bar_status(win, msg, 'warn')
                return False, msg

            cookies_to_write = list(cookies or ())
            if reason == 'storage_token' and len(AccountManager.filter_effective_cookies(cookies_to_write, allowed_domains=cookie_domains)) == 0:
                primary_dom = cookie_domains[0] if cookie_domains else (AccountManager.extract_main_domain(login_url) or 'localhost')
                synth_dom = primary_dom if primary_dom.startswith('.') else f'.{primary_dom}'
                cookies_to_write.append({
                    'name': f'{plat_id or "site"}_auth_token',
                    'value': frontend_tokens[0],
                    'domain': synth_dom,
                    'path': '/',
                    'secure': True,
                    'httponly': False,
                    'expires': _jwt_expiry(frontend_tokens[0]),
                })

            if _save_cookies_to_disk(cookies_to_write):
                state['stop_poll'] = True
                state['finalized'] = True
                ok_msg = "已保存登录状态" if is_zh else "Login session saved"
                try:
                    win.destroy()
                except Exception:
                    pass
                return True, ok_msg

            err_msg = "保存 Cookie 失败，请重试。" if is_zh else "Failed to write cookie file."
            _set_bar_status(win, err_msg, 'warn')
            return False, err_msg

    win_holder = [None]

    def _cancel_and_close(win):
        state['stop_poll'] = True
        state['finalized'] = True
        if win is not None:
            try:
                win.destroy()
            except Exception:
                pass

    class _LoginJsApi:
        def confirm_login(self):
            w = win_holder[0]
            if w is None:
                return {'ok': False, 'message': 'Window unavailable'}
            ok, msg = _confirm_and_save(w)
            return {'ok': bool(ok), 'message': msg}

        def cancel_login(self):
            w = win_holder[0]
            threading.Thread(target=_cancel_and_close, args=(w,), daemon=True).start()
            return {'ok': True}

    def _action_save_close():
        w = win_holder[0]
        if w is not None:
            threading.Thread(target=_confirm_and_save, args=(w,), daemon=True).start()

    def _action_reload():
        w = win_holder[0]
        if w is not None:
            try:
                w.load_url(login_url)
            except Exception:
                pass

    def _action_clear_session():
        w = win_holder[0]
        if w is not None:
            try:
                w.clear_cookies()
                if check_storage_auth:
                    try:
                        w.evaluate_js("try{window.localStorage.clear();window.sessionStorage.clear();}catch(_){}")
                    except Exception:
                        pass
                state['auto_saved'] = False
                state['ready_prompted'] = False
                state['initial_auth_sig'] = set()
                state['initial_effective_sig'] = set()
                state['initial_tokens'] = set()
                result['saved'] = False
                result['status'] = 'cancelled'
                result['count'] = 0
                w.set_title(base_title)
                w.load_url(login_url)
            except Exception:
                pass

    def _action_cancel_close():
        w = win_holder[0]
        threading.Thread(target=_cancel_and_close, args=(w,), daemon=True).start()

    menu_items = [
        wm.Menu(
            "账号操作" if is_zh else "Account",
            [
                wm.MenuAction("我已完成登录 / 保存登录态" if is_zh else "I've Signed In / Save Session", _action_save_close),
                wm.MenuAction("回到登录页 / 刷新" if is_zh else "Reload Login Page", _action_reload),
                wm.MenuSeparator(),
                wm.MenuAction("清除当前会话重新登录" if is_zh else "Clear Session & Sign In Again", _action_clear_session),
                wm.MenuAction("取消并关闭" if is_zh else "Cancel & Close", _action_cancel_close),
            ],
        )
    ]

    window = webview.create_window(
        base_title,
        url=login_url,
        js_api=_LoginJsApi(),
        width=1020,
        height=720,
        min_size=(760, 540),
        resizable=True,
    )
    win_holder[0] = window

    def _on_closing():
        # Closing the window directly with [X] ALWAYS acts as Cancel (never auto-saves on close).
        state['stop_poll'] = True
        state['finalized'] = True
        return True

    def _on_page_loaded():
        threading.Thread(target=_ensure_floating_bar, args=(window,), daemon=True).start()

    window.events.closing += _on_closing
    window.events.loaded += _on_page_loaded

    def _bg_watcher(win):
        try:
            win.events.loaded.wait(15)
            state['ready'] = True
            time.sleep(0.8)
            _ensure_floating_bar(win)
            init_cookies = _capture_all_cookies(win, timeout=3.0)
            state['initial_auth_sig'] = _auth_cookie_signature(init_cookies)
            state['initial_effective_sig'] = AccountManager.effective_cookie_signature(
                init_cookies, allowed_domains=cookie_domains
            )
            if check_storage_auth:
                state['initial_tokens'] = set(_capture_frontend_auth_tokens(win))

            while not state['stop_poll'] and not state['finalized']:
                time.sleep(2.0)
                if state['stop_poll'] or state['finalized']:
                    break
                _ensure_floating_bar(win)
                cookies = _capture_all_cookies(win, timeout=3.0)

                if auth_cookie_names:
                    # Path (a): auto-detect explicit core auth cookies & save immediately
                    if not state['auto_saved'] and AccountManager._cookies_match_rules(
                        cookies, auth_names=auth_cookie_names, allowed_domains=cookie_domains
                    ):
                        cur_auth_sig = _auth_cookie_signature(cookies)
                        if not state['initial_auth_sig'] or cur_auth_sig != state['initial_auth_sig']:
                            if _save_cookies_to_disk(cookies):
                                state['auto_saved'] = True
                                try:
                                    win.set_title(auto_saved_title)
                                except Exception:
                                    pass
                                _set_bar_status(
                                    win,
                                    "✓ 已自动保存登录态，可关闭窗口" if is_zh else "✓ Session Saved — Close Window",
                                    'ok',
                                )
                else:
                    # Path (b) only for Iwara & custom sites: never auto-save, only hint when ready to confirm
                    if not state['ready_prompted']:
                        cur_url = _get_current_url(win)
                        if not AccountManager.is_still_on_login_page(cur_url, login_url):
                            cur_eff_sig = AccountManager.effective_cookie_signature(
                                cookies, allowed_domains=cookie_domains
                            )
                            has_new_eff = bool(cur_eff_sig - (state['initial_effective_sig'] or set()))
                            cur_toks = set(_capture_frontend_auth_tokens(win)) if check_storage_auth else set()
                            has_new_tok = bool(cur_toks - state['initial_tokens'])
                            if has_new_eff or has_new_tok:
                                state['ready_prompted'] = True
                                try:
                                    win.set_title(ready_confirm_title)
                                except Exception:
                                    pass
        except Exception:
            pass

    try:
        webview.start(
            _bg_watcher,
            window,
            gui='edgechromium' if IS_WINDOWS else None,
            user_agent=_LOGIN_DESKTOP_UA,
            private_mode=False,
            storage_path=profile_dir or None,
            menu=menu_items,
            icon=icon_path,
        )
    except Exception as e:
        if not result['saved']:
            result['status'] = 'error'
            result['error'] = str(e)

    print('__ACCOUNT_LOGIN_RESULT__:' + json.dumps(result, ensure_ascii=False), flush=True)
    return 0 if result['status'] != 'error' else 1


# ---------------------------------------------------------------------------
# Format Converter Service (FFmpeg Batch Engine + 5 Auto-Remedies)
# ---------------------------------------------------------------------------

class ConverterService:
    """Thread-safe local FFmpeg batch conversion engine."""

    def __init__(self, event_cb, get_lang, get_default_dir):
        self._emit = event_cb
        self._get_lang = get_lang
        self._get_default_dir = get_default_dir
        self._lock = threading.RLock()
        self._items = []
        self._seen_paths = set()
        self._next_id = 1
        self._worker_thread = None
        self._active_proc = None
        self._stop_flag = False
        self._running = False
        self._last_out_dir = ''
        self._progress = 0.0
        self._status_text = ''

    def _lang(self):
        return 'zh' if self._get_lang() == 'zh' else 'en'

    @staticmethod
    def format_size(num_bytes):
        size = float(num_bytes)
        for unit in ('B', 'KB', 'MB', 'GB'):
            if size < 1024 or unit == 'GB':
                return f"{size:.1f} {unit}" if unit != 'B' else f"{int(size)} B"
            size /= 1024.0
        return f"{size:.1f} GB"

    def get_state(self):
        with self._lock:
            return {
                'running': self._running,
                'progress': self._progress,
                'status_text': self._status_text,
                'items': [dict(it) for it in self._items],
                'ffmpeg_available': bool(get_ffmpeg_path()),
            }

    def add_paths(self, raw_paths):
        collected = []
        for p in (raw_paths or ()):
            if not p:
                continue
            norm = os.path.normpath(str(p))
            if os.path.isfile(norm):
                if os.path.splitext(norm)[1].lower() in ALL_MEDIA_EXTS:
                    collected.append(norm)
            elif os.path.isdir(norm):
                for dp, _, fns in os.walk(norm):
                    for fn in sorted(fns):
                        full = os.path.join(dp, fn)
                        if os.path.splitext(fn)[1].lower() in ALL_MEDIA_EXTS:
                            collected.append(full)

        added = []
        lang = self._lang()
        wait_lbl = "等待中" if lang == 'zh' else "Waiting"
        with self._lock:
            for path in collected:
                key = os.path.normcase(os.path.abspath(path))
                if key in self._seen_paths:
                    continue
                self._seen_paths.add(key)
                try:
                    sz = os.path.getsize(path)
                except OSError:
                    sz = 0
                item = {
                    'id': f"cv_{self._next_id}",
                    'path': path,
                    'name': os.path.basename(path),
                    'ext': os.path.splitext(path)[1].lower().lstrip('.').upper() or '-',
                    'size_bytes': sz,
                    'size_str': self.format_size(sz),
                    'status_code': 'waiting',
                    'status_text': wait_lbl,
                    'tag': '',
                    'out_path': '',
                }
                self._next_id += 1
                self._items.append(item)
                added.append(dict(item))
        if added:
            self._emit('converter:state', self.get_state())
        return len(added)

    def remove_items(self, ids):
        if self._running:
            return False
        id_set = set(ids or ())
        with self._lock:
            kept = []
            for it in self._items:
                if it['id'] in id_set:
                    key = os.path.normcase(os.path.abspath(it['path']))
                    self._seen_paths.discard(key)
                else:
                    kept.append(it)
            self._items = kept
        self._emit('converter:state', self.get_state())
        return True

    def clear_all(self):
        if self._running:
            return False
        with self._lock:
            self._items.clear()
            self._seen_paths.clear()
            self._progress = 0.0
            self._status_text = ''
        self._emit('converter:state', self.get_state())
        return True

    @staticmethod
    def _build_safe_out_path(src_path, out_dir, target_ext):
        stem = os.path.splitext(os.path.basename(src_path))[0]
        candidate = os.path.join(out_dir, f"{stem}_converted{target_ext}")
        idx = 2
        while os.path.exists(candidate):
            candidate = os.path.join(out_dir, f"{stem}_converted ({idx}){target_ext}")
            idx += 1
        return candidate

    @staticmethod
    def _has_video_stream(src_path):
        ext = os.path.splitext(src_path)[1].lower()
        ffprobe = get_ffprobe_path()
        if ext in AUDIO_EXTS and not ffprobe:
            return False
        if not ffprobe:
            return ext not in AUDIO_EXTS
        try:
            res = _run_subprocess(
                [ffprobe, '-v', 'error', '-select_streams', 'v',
                 '-show_entries', 'stream=codec_type:stream_disposition=attached_pic',
                 '-of', 'json', src_path],
                timeout=10,
            )
            if res.returncode != 0 or not res.stdout:
                return ext not in AUDIO_EXTS
            streams = json.loads(res.stdout).get('streams') or []
            for st in streams:
                if st.get('disposition', {}).get('attached_pic') != 1:
                    return True
            return False
        except Exception:
            return ext not in AUDIO_EXTS

    @staticmethod
    def _translate_ffmpeg_error(stderr_text, lang='zh'):
        low = (stderr_text or "").lower()
        checks = [
            (('permission denied', 'being used by another process', 'resource temporarily unavailable'),
             "原文件正在被其他软件打开占用或目录无写入权限，请关闭占用程序后重试",
             "File is in use by another program or folder lacks write permission; close it and retry."),
            (('no space left on device', 'not enough space', 'disk full'),
             "磁盘剩余空间不足，请清理硬盘空间或更换输出目录后重试",
             "Insufficient disk space; free up space or choose another output folder."),
            (('invalid data found', 'moov atom not found', 'corrupt', 'end of file', 'invalid argument'),
             "原文件已损坏或不完整，FFmpeg 无法读取解码",
             "Source file appears corrupted or incomplete and cannot be decoded."),
            (('no such file or directory',),
             "找不到原文件（可能已被移动、删除或位于已断开的磁盘）",
             "Source file not found (may have been moved, deleted, or disconnected)."),
            (('does not contain any stream', 'matches no streams', 'has no audio'),
             "原文件缺少目标所需的音视频轨道（例如无声视频无法提取音频）",
             "Source file lacks the required audio/video stream (e.g. muted video has no audio)."),
            (('unknown encoder', 'encoder', 'not found'),
             "当前 FFmpeg 缺少该目标编码器支持，建议改选 MP4 (H.264) 等通用格式",
             "Required encoder not supported by current FFmpeg; try universal MP4 (H.264)."),
        ]
        for patterns, zh_msg, en_msg in checks:
            if any(p in low for p in patterns):
                return zh_msg if lang == 'zh' else en_msg
        return (
            "转换失败，请检查原文件是否完整或尝试改用通用 MP4 / MP3 格式"
            if lang == 'zh' else
            "Conversion failed; check source integrity or try universal MP4 / MP3 format."
        )

    def _run_ffmpeg_cmd(self, cmd):
        proc = subprocess.Popen(
            cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace",
            env=_subprocess_utf8_env(),
            creationflags=CREATION_FLAGS,
        )
        self._active_proc = proc
        _out, err = proc.communicate()
        self._active_proc = None
        return proc.returncode, err or ""

    @staticmethod
    def _build_ffmpeg_cmd(ffmpeg_exe, src_path, out_path, preset, force_reencode=False, force_geq_white=False):
        cmd = [ffmpeg_exe, '-y', '-hide_banner', '-loglevel', 'error', '-i', src_path]
        if force_reencode:
            cmd.extend([
                '-c:v', 'libx264', '-preset', 'medium', '-crf', '20', '-pix_fmt', 'yuv420p',
                '-vf', 'pad=ceil(iw/2)*2:ceil(ih/2)*2',
                '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart',
            ])
        elif preset.get('white_bg'):
            if force_geq_white:
                cmd.extend([
                    '-vf',
                    "format=rgba,geq=r='r(X,Y)*alpha(X,Y)/255+255*(1-alpha(X,Y)/255)':"
                    "g='g(X,Y)*alpha(X,Y)/255+255*(1-alpha(X,Y)/255)':"
                    "b='b(X,Y)*alpha(X,Y)/255+255*(1-alpha(X,Y)/255)'",
                ])
                cmd.extend(preset['args'])
            else:
                pix_fmt = preset.get('pix_fmt', 'yuvj420p')
                cmd.extend([
                    '-f', 'lavfi', '-i', 'color=c=white:s=16x16',
                    '-filter_complex', f"[1:v][0:v]scale2ref[bg][fg];[bg][fg]overlay=shortest=1:format=auto,format={pix_fmt}",
                    '-frames:v', '1',
                ])
                cmd.extend(preset['args'])
        else:
            if preset.get('even_pad'):
                cmd.extend(['-vf', 'pad=ceil(iw/2)*2:ceil(ih/2)*2'])
            elif preset.get('filter'):
                cmd.extend(['-vf', preset['filter']])
            cmd.extend(preset['args'])
        cmd.append(out_path)
        return cmd

    def _set_item_status(self, item, status_code, status_text, tag=''):
        with self._lock:
            item['status_code'] = status_code
            item['status_text'] = status_text
            item['tag'] = tag
        self._emit('converter:item', dict(item))

    def _log_diag(self, msg, level='info'):
        self._emit('converter:log', {'text': msg, 'level': level})

    def _convert_single_item(self, ffmpeg_exe, rec, cat_key, preset, same_dir, custom_dir):
        lang = self._lang()
        src_path = rec['path']
        if not os.path.exists(src_path):
            fail_lbl = "失败（文件不存在）" if lang == 'zh' else "Failed (Missing)"
            self._set_item_status(rec, 'error', fail_lbl, 'error')
            self._log_diag(
                f"[错误] {rec['name']}：找不到原文件。" if lang == 'zh' else f"[Error] {rec['name']}: Source file not found.",
                'error',
            )
            return False

        ext_lower = os.path.splitext(src_path)[1].lower()
        if cat_key == "video" and not self._has_video_stream(src_path):
            msg = "不含视频画面，已跳过（请选音频格式）" if lang == 'zh' else "No video stream; skipped"
            skip_pfx = "已跳过" if lang == 'zh' else "Skipped"
            self._set_item_status(rec, 'skip', f"{skip_pfx} ({msg})", 'skip')
            self._log_diag(f"[提示] {rec['name']}: {msg}", 'warning')
            return False

        if cat_key == "audio" and ext_lower in IMAGE_EXTS:
            msg = "图片不含音频轨，已跳过" if lang == 'zh' else "Image has no audio; skipped"
            skip_pfx = "已跳过" if lang == 'zh' else "Skipped"
            self._set_item_status(rec, 'skip', f"{skip_pfx} ({msg})", 'skip')
            self._log_diag(f"[提示] {rec['name']}: {msg}", 'warning')
            return False

        out_dir = os.path.dirname(src_path) if same_dir else (custom_dir.strip() or self._get_default_dir())
        os.makedirs(out_dir, exist_ok=True)
        self._last_out_dir = out_dir
        out_path = self._build_safe_out_path(src_path, out_dir, preset['ext'])
        with self._lock:
            rec['out_path'] = out_path

        self._set_item_status(rec, 'running', "转换中..." if lang == 'zh' else "Converting...", '')
        cmd = self._build_ffmpeg_cmd(ffmpeg_exe, src_path, out_path, preset)
        rc, err = self._run_ffmpeg_cmd(cmd)
        remedied = False

        if rc != 0 and not self._stop_flag and preset.get('is_remux'):
            if os.path.exists(out_path):
                try:
                    os.remove(out_path)
                except OSError:
                    pass
            self._log_diag(
                f"[提示] {rec['name']}：无损换壳失败，切换兼容 H.264 重编码..."
                if lang == 'zh' else
                f"[Notice] {rec['name']}: Remux failed; switching to H.264 re-encode...",
                'warning',
            )
            cmd_re = self._build_ffmpeg_cmd(ffmpeg_exe, src_path, out_path, preset, force_reencode=True)
            rc, err = self._run_ffmpeg_cmd(cmd_re)
            if rc == 0:
                remedied = True

        if rc != 0 and not self._stop_flag and 'not divisible by 2' in err.lower() and '-vf' not in cmd:
            if os.path.exists(out_path):
                try:
                    os.remove(out_path)
                except OSError:
                    pass
            insert_pos = max(len(cmd) - 1, 0)
            cmd[insert_pos:insert_pos] = ['-vf', 'pad=ceil(iw/2)*2:ceil(ih/2)*2']
            rc, err = self._run_ffmpeg_cmd(cmd)
            if rc == 0:
                remedied = True

        if rc != 0 and not self._stop_flag and preset.get('white_bg'):
            if os.path.exists(out_path):
                try:
                    os.remove(out_path)
                except OSError:
                    pass
            cmd_geq = self._build_ffmpeg_cmd(ffmpeg_exe, src_path, out_path, preset, force_geq_white=True)
            rc, err = self._run_ffmpeg_cmd(cmd_geq)
            if rc == 0:
                remedied = True

        if self._stop_flag:
            if os.path.exists(out_path):
                try:
                    os.remove(out_path)
                except OSError:
                    pass
            self._set_item_status(rec, 'stopped', "已停止" if lang == 'zh' else "Stopped", 'skip')
            return False

        if rc == 0:
            if remedied:
                self._set_item_status(rec, 'done', "重编码完成" if lang == 'zh' else "Auto-remedied & Done", 'remedy')
                self._log_diag(
                    f"[完成] {rec['name']} 已重编码输出 -> {os.path.basename(out_path)}"
                    if lang == 'zh' else
                    f"[Done] {rec['name']} re-encoded -> {os.path.basename(out_path)}",
                    'success',
                )
            else:
                done_word = "完成" if lang == 'zh' else "Done"
                self._set_item_status(rec, 'done', f"{done_word} ({os.path.basename(out_path)})", 'done')
                self._log_diag(
                    f"[完成] {rec['name']} -> {os.path.basename(out_path)}"
                    if lang == 'zh' else
                    f"[Done] {rec['name']} -> {os.path.basename(out_path)}",
                    'success',
                )
            return True

        if os.path.exists(out_path):
            try:
                os.remove(out_path)
            except OSError:
                pass
        friendly_reason = self._translate_ffmpeg_error(err, lang)
        fail_pfx = "失败：" if lang == 'zh' else "Failed: "
        self._set_item_status(rec, 'error', f"{fail_pfx}{friendly_reason}", 'error')
        self._log_diag(f"[错误] {rec['name']}: {friendly_reason}", 'error')
        return False

    def start(self, category, preset_index, same_dir=True, custom_dir=''):
        lang = self._lang()
        with self._lock:
            if self._running:
                return {'ok': False, 'error': 'Already running'}
            if not self._items:
                return {'ok': False, 'error': "请先添加需要转换的文件。" if lang == 'zh' else "Please add files to convert first."}
            ffmpeg_exe = get_ffmpeg_path()
            if not ffmpeg_exe:
                return {'ok': False, 'error': "未找到 ffmpeg.exe，请检查程序目录或系统 PATH。" if lang == 'zh' else "ffmpeg.exe not found in app folder or PATH."}
            presets = CONVERTER_PRESETS.get(category, [])
            if not (0 <= int(preset_index) < len(presets)):
                return {'ok': False, 'error': "Invalid preset"}
            preset = presets[int(preset_index)]
            if not same_dir and not (custom_dir or '').strip():
                return {'ok': False, 'error': "请选择输出目录或勾选输出到原文件目录。" if lang == 'zh' else "Please select a custom output folder or enable same-folder output."}

            self._stop_flag = False
            self._running = True
            self._progress = 0.0
            self._status_text = "准备转换..." if lang == 'zh' else "Preparing..."
            recs = list(self._items)

        self._emit('converter:state', self.get_state())

        def _worker():
            ok = 0
            total = len(recs)
            try:
                for i, rec in enumerate(recs, 1):
                    if self._stop_flag:
                        break
                    self._status_text = f"正在转换 {i}/{total}..." if lang == 'zh' else f"Converting {i}/{total}..."
                    self._emit('converter:progress', {'progress': self._progress, 'status_text': self._status_text})
                    if self._convert_single_item(ffmpeg_exe, rec, category, preset, same_dir, custom_dir):
                        ok += 1
                    self._progress = (i / total) * 100.0
                    self._emit('converter:progress', {'progress': self._progress, 'status_text': self._status_text})
            finally:
                with self._lock:
                    self._running = False
                    if self._stop_flag:
                        self._status_text = "已停止" if lang == 'zh' else "Stopped"
                    else:
                        self._status_text = f"转换结束：成功 {ok}/{total}" if lang == 'zh' else f"Done: {ok}/{total} succeeded"
                self._emit('converter:state', self.get_state())

        self._worker_thread = threading.Thread(target=_worker, daemon=True)
        self._worker_thread.start()
        return {'ok': True}

    def stop(self):
        self._stop_flag = True
        if self._active_proc:
            try:
                self._active_proc.terminate()
            except Exception:
                pass
        self._log_diag(
            "[提示] 已停止批量转换。" if self._lang() == 'zh' else "[Notice] Conversion stopped.",
            'warning',
        )
        return True

    def open_output_folder(self, selected_id='', same_dir=True, custom_dir=''):
        target = None
        with self._lock:
            if selected_id:
                rec = next((it for it in self._items if it['id'] == selected_id), None)
                if rec:
                    if rec.get('out_path') and os.path.exists(os.path.dirname(rec['out_path'])):
                        target = os.path.dirname(rec['out_path'])
                    elif os.path.exists(os.path.dirname(rec['path'])):
                        target = os.path.dirname(rec['path'])
            if not target:
                if self._last_out_dir and os.path.exists(self._last_out_dir):
                    target = self._last_out_dir
                elif not same_dir and custom_dir and os.path.exists(custom_dir.strip()):
                    target = custom_dir.strip()
                elif self._items:
                    target = os.path.dirname(self._items[0]['path'])
                else:
                    target = self._get_default_dir()
        if target and os.path.exists(target):
            open_directory_cross_platform(target)
            return True
        return False


# ---------------------------------------------------------------------------
# Main Download Service (Queue, History, Settings, Engine, Updater, Clipboard)
# ---------------------------------------------------------------------------

class DownloadService:
    """Thread-safe application controller backing the PyWebView Chromium UI."""

    MONITOR_DOMAINS = (
        'youtube.com',
        'youtu.be',
        'music.youtube.com',
        'bilibili.com',
        'b23.tv',
        'open.spotify.com',
        'tiktok.com',
        'vm.tiktok.com',
        'vt.tiktok.com',
    )

    def __init__(self, event_cb=None, ui_callback=None):
        self._raw_emit = event_cb
        self._ui_callback = ui_callback
        self._lock = threading.RLock()
        self._proc_lock = threading.Lock()
        self._active_processes = set()
        self.process = None
        self.download_thread = None
        self._stopped = False
        self._running = False
        self._next_task_id = 1
        self._last_progress_emit = {}

        migrate_legacy_data_files()
        self.settings = self._load_normalized_settings()
        self.ensure_valid_directories(log_on_fallback=False)

        self.tasks = []
        self.tasks_by_id = {}
        self.current_task = None
        self.logs = []
        self.global_progress = 0.0
        self.status_text = "Ready"
        self.status_level = "success"

        self.version_checker = VersionChecker(proxy_getter=lambda: (self.settings.get('proxy') or '').strip())
        self.account_manager = AccountManager(
            cookies_dir=COOKIES_DIR,
            proxy_getter=lambda: (self.settings.get('proxy') or '').strip(),
        )
        self.converter = ConverterService(
            event_cb=self._emit,
            get_lang=lambda: self.settings.get('language', 'zh'),
            get_default_dir=lambda: self.settings.get('output_dir') or self._default_downloads_dir(),
        )

        self._is_checking_version = False
        self._is_updating_ytdlp = False
        self._update_prompt_dismissed = False
        self.version_info = {
            'status': 'checking',
            'current': '',
            'latest': '',
            'has_update': False,
            'updating': False,
            'method': '',
            'text': 'Checking version...',
        }
        self.deps = {
            'ytdlp': None,
            'ffmpeg': None,
            'spotdl': None,
            'aria2c': bool(get_aria2c_path()),
        }

        self._clipboard_stop = threading.Event()
        self._clipboard_last = WinClipboard.get_text()
        self._clipboard_captured = set()
        self._clipboard_thread = None

        self.load_history()

    def _emit(self, event_name, payload=None):
        if callable(self._raw_emit):
            try:
                self._raw_emit(event_name, payload)
            except Exception:
                pass

    def _lang(self):
        return 'zh' if self.settings.get('language', 'zh') == 'zh' else 'en'

    @staticmethod
    def _default_downloads_dir():
        return os.path.join(os.path.expanduser("~"), "Downloads")

    @staticmethod
    def _normalize_code(value, code_to_labels, label_to_code, default_code):
        if value in code_to_labels:
            return value
        if value in label_to_code:
            return label_to_code[value]
        return default_code

    def _default_settings(self):
        return {
            'language': 'zh',
            'theme': 'dark',
            'sidebar_collapsed': False,
            'output_dir': self._default_downloads_dir(),
            'music_output_dir': '',
            'cookie_source': 'none',
            'cookies_file': '',
            'naming_mode': 'title',
            'video_quality': 'auto',
            'audio_format': 'mp3',
            'audio_quality': '0',
            'threads': '4',
            'overwrite': 'skip',
            'proxy': '',
            'user_agent': '',
            'rate_limit': '',
            'retries': '10',
            'use_aria2c': True,
            'merge_mp4': True,
            'extract_audio': False,
            'keep_video': False,
            'write_subs': False,
            'write_auto_subs': False,
            'write_info_json': False,
            'write_thumbnail': False,
            'embed_subs': False,
            'embed_thumbnail': False,
            'add_metadata': False,
            'no_playlist': False,
            'playlist_start': '',
            'playlist_end': '',
            'sponsorblock': False,
            'split_chapters': False,
            'download_lyrics': True,
            'clipboard_monitor': False,
        }

    def _load_normalized_settings(self):
        cfg = self._default_settings()
        try:
            if os.path.isfile(SETTINGS_FILE):
                with open(SETTINGS_FILE, 'r', encoding='utf-8') as f:
                    raw = json.load(f)
                if isinstance(raw, dict):
                    for k, v in raw.items():
                        if k in cfg:
                            cfg[k] = v
        except Exception:
            pass

        cfg['language'] = 'en' if cfg.get('language') == 'en' else 'zh'
        if cfg.get('theme') not in ('dark', 'light', 'system'):
            cfg['theme'] = 'dark'
        cfg['cookie_source'] = self._normalize_code(cfg.get('cookie_source'), COOKIE_CODE_TO_LABELS, COOKIE_LABEL_TO_CODE, 'none')
        cfg['audio_format'] = self._normalize_code(cfg.get('audio_format'), AUDIO_FMT_CODE_TO_LABELS, AUDIO_FMT_LABEL_TO_CODE, 'mp3')
        cfg['naming_mode'] = self._normalize_code(cfg.get('naming_mode'), NAMING_CODE_TO_LABELS, NAMING_LABEL_TO_CODE, 'title')
        cfg['video_quality'] = self._normalize_code(cfg.get('video_quality'), VIDEO_CODE_TO_LABELS, VIDEO_LABEL_TO_CODE, 'auto')
        cfg['audio_quality'] = self._normalize_code(cfg.get('audio_quality'), AUDIO_CODE_TO_LABELS, AUDIO_LABEL_TO_CODE, '0')
        cfg['overwrite'] = self._normalize_code(cfg.get('overwrite'), OVERWRITE_CODE_TO_LABELS, OVERWRITE_LABEL_TO_CODE, 'skip')
        cfg['threads'] = str(max(1, min(8, int(cfg.get('threads') or 4)))) if str(cfg.get('threads') or '4').isdigit() else '4'
        for bkey in (
            'sidebar_collapsed', 'use_aria2c', 'merge_mp4', 'extract_audio', 'keep_video',
            'write_subs', 'write_auto_subs', 'write_info_json', 'write_thumbnail',
            'embed_subs', 'embed_thumbnail', 'add_metadata', 'no_playlist',
            'sponsorblock', 'split_chapters', 'download_lyrics', 'clipboard_monitor',
        ):
            cfg[bkey] = bool(cfg.get(bkey))
        for skey in ('output_dir', 'music_output_dir', 'cookies_file', 'proxy', 'user_agent', 'rate_limit', 'retries', 'playlist_start', 'playlist_end'):
            cfg[skey] = str(cfg.get(skey) or '').strip()
        if not cfg['retries']:
            cfg['retries'] = '10'
        return cfg

    def save_settings(self):
        with self._lock:
            payload = dict(self.settings)
        try:
            tmp_path = f"{SETTINGS_FILE}.tmp.{os.getpid()}"
            with open(tmp_path, 'w', encoding='utf-8') as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, SETTINGS_FILE)
        except Exception:
            pass

    def update_settings(self, patch):
        if not isinstance(patch, dict):
            return dict(self.settings)
        theme_changed = False
        lang_changed = False
        clip_changed = None
        with self._lock:
            for k, v in patch.items():
                if k not in self.settings:
                    continue
                if k == 'language':
                    nv = 'en' if v == 'en' else 'zh'
                    if nv != self.settings['language']:
                        lang_changed = True
                    self.settings[k] = nv
                elif k == 'theme':
                    nv = v if v in ('dark', 'light', 'system') else 'dark'
                    if nv != self.settings['theme']:
                        theme_changed = True
                    self.settings[k] = nv
                elif k == 'cookie_source':
                    self.settings[k] = self._normalize_code(v, COOKIE_CODE_TO_LABELS, COOKIE_LABEL_TO_CODE, 'none')
                elif k == 'audio_format':
                    self.settings[k] = self._normalize_code(v, AUDIO_FMT_CODE_TO_LABELS, AUDIO_FMT_LABEL_TO_CODE, 'mp3')
                elif k == 'naming_mode':
                    self.settings[k] = self._normalize_code(v, NAMING_CODE_TO_LABELS, NAMING_LABEL_TO_CODE, 'title')
                elif k == 'video_quality':
                    self.settings[k] = self._normalize_code(v, VIDEO_CODE_TO_LABELS, VIDEO_LABEL_TO_CODE, 'auto')
                elif k == 'audio_quality':
                    self.settings[k] = self._normalize_code(v, AUDIO_CODE_TO_LABELS, AUDIO_LABEL_TO_CODE, '0')
                elif k == 'overwrite':
                    self.settings[k] = self._normalize_code(v, OVERWRITE_CODE_TO_LABELS, OVERWRITE_LABEL_TO_CODE, 'skip')
                elif k == 'threads':
                    try:
                        self.settings[k] = str(max(1, min(8, int(v))))
                    except Exception:
                        self.settings[k] = '4'
                elif k == 'clipboard_monitor':
                    nv = bool(v)
                    if nv != self.settings['clipboard_monitor']:
                        clip_changed = nv
                    self.settings[k] = nv
                elif isinstance(self.settings[k], bool):
                    self.settings[k] = bool(v)
                else:
                    self.settings[k] = str(v or '').strip()

        self.ensure_valid_directories(log_on_fallback=True)
        self.save_settings()
        if clip_changed is not None:
            if clip_changed:
                self._clipboard_last = WinClipboard.get_text()
            self._ensure_clipboard_thread()
        if theme_changed and callable(self._ui_callback):
            try:
                self._ui_callback('theme', self.get_effective_theme())
            except Exception:
                pass
        if lang_changed:
            self._emit('settings:updated', dict(self.settings))
        else:
            self._emit('settings:updated', dict(self.settings))
        return dict(self.settings)

    def get_effective_theme(self):
        t = self.settings.get('theme', 'dark')
        if t == 'system':
            return detect_windows_system_theme()
        return 'light' if t == 'light' else 'dark'

    def ensure_valid_directories(self, log_on_fallback=True):
        default_dir = self._default_downloads_dir()
        os.makedirs(default_dir, exist_ok=True)
        lang = self._lang()
        changed = False
        with self._lock:
            out_dir = (self.settings.get('output_dir') or '').strip()
            if not out_dir:
                self.settings['output_dir'] = default_dir
                changed = True
            elif not os.path.exists(out_dir):
                self.settings['output_dir'] = default_dir
                changed = True
                if log_on_fallback:
                    self.log_message(
                        "[提示] 原定下载目录不存在，已自动恢复为系统默认 Downloads 文件夹。"
                        if lang == 'zh' else
                        "[Notice] Previous download folder does not exist; automatically restored to system Downloads folder.",
                        'warning',
                    )
            music_dir = (self.settings.get('music_output_dir') or '').strip()
            if music_dir and not os.path.exists(music_dir):
                self.settings['music_output_dir'] = default_dir
                changed = True
                if log_on_fallback:
                    self.log_message(
                        "[提示] 原定音乐目录不存在，已自动恢复为系统默认 Downloads 文件夹。"
                        if lang == 'zh' else
                        "[Notice] Previous music folder does not exist; automatically restored to system Downloads folder.",
                        'warning',
                    )
        if changed:
            self.save_settings()

    # ------------------------------------------------------------------ Logging
    def _translate_log_line(self, message):
        if self._lang() != 'zh':
            return message
        stripped = message.strip()
        if stripped in LOG_ZH_EXACT:
            return LOG_ZH_EXACT[stripped]
        for eng, zh in LOG_ZH_REPLACEMENTS:
            if eng in message:
                message = message.replace(eng, zh)
        return message

    def log_message(self, message, level='info'):
        if level == 'raw':
            level = 'info'
        text = self._translate_log_line(str(message))
        entry = {
            'ts': time.strftime('%H:%M:%S'),
            'text': text,
            'level': level,
        }
        with self._lock:
            self.logs.append(entry)
            if len(self.logs) > 1000:
                self.logs = self.logs[-800:]
        self._emit('log:append', entry)

    def clear_logs(self):
        with self._lock:
            self.logs.clear()
        self._emit('log:cleared', {})
        return True

    def _set_status(self, text, level='info'):
        with self._lock:
            self.status_text = text
            self.status_level = level
        self._emit('status:update', {'text': text, 'level': level, 'progress': self.global_progress, 'running': self._running})

    # ------------------------------------------------------------------ Startup Checks & Updater
    def start_background_services(self):
        self.log_message("[READY] LeroDrop started. Checking dependencies in background...")
        self.check_dependencies_async()
        self.check_version_async()
        self._ensure_clipboard_thread()

    def check_dependencies_async(self):
        def worker():
            try:
                ytdlp_ok = bool(_get_local_ytdlp_exe()) or bool(shutil.which('yt-dlp')) or importlib.util.find_spec('yt_dlp') is not None
                if not ytdlp_ok and not getattr(sys, 'frozen', False):
                    self.log_message("[WARN] YT-DLP not found. Installing...", 'warning')
                    py_exe = _resolve_console_python(sys.executable)
                    res = _run_subprocess(
                        [py_exe, '-m', 'pip', 'install', '--no-input', '--disable-pip-version-check', 'yt-dlp'],
                        timeout=180,
                    )
                    if res.returncode != 0 and shutil.which('winget'):
                        res = _run_subprocess(
                            ['winget', 'install', '--id', 'yt-dlp.yt-dlp', '-e',
                             '--silent', '--disable-interactivity',
                             '--accept-source-agreements', '--accept-package-agreements'],
                            timeout=240,
                        )
                    ytdlp_ok = res.returncode == 0
                    if ytdlp_ok:
                        self.log_message("[OK] YT-DLP installed successfully!", 'success')
                    else:
                        self.log_message(f"[ERROR] Failed to install YT-DLP: {res.stderr}", 'error')

                dep_checker = DependencyChecker(progress_callback=self.log_message)
                ffmpeg_ok = dep_checker.check_ffmpeg()
                if not ffmpeg_ok and not getattr(sys, 'frozen', False):
                    ffmpeg_ok = dep_checker.install_ffmpeg()

                spotdl_ok = dep_checker.check_spotdl()
                if not spotdl_ok and not getattr(sys, 'frozen', False):
                    spotdl_ok = dep_checker.install_spotdl()

                with self._lock:
                    self.deps = {
                        'ytdlp': bool(ytdlp_ok),
                        'ffmpeg': bool(ffmpeg_ok),
                        'spotdl': bool(spotdl_ok),
                        'aria2c': bool(get_aria2c_path()),
                    }
                    snapshot = dict(self.deps)
                self._emit('deps:update', snapshot)
                self.log_message("[REPORT] Dependency Status Report:")
                self.log_message(f"  [YT-DLP] {'Available' if ytdlp_ok else 'Not available'}")
                self.log_message(f"  [FFmpeg] {'Available' if ffmpeg_ok else 'Not available - Video processing may be limited'}")
                self.log_message(f"  [SpotDL] {'Available - Full music download support' if spotdl_ok else 'Not available - Music mode may not work'}")
            except Exception as e:
                self.log_message(f"[WARN] Dependency check error: {e}", 'warning')

        threading.Thread(target=worker, daemon=True).start()

    def check_version_async(self):
        if self._is_checking_version or self._is_updating_ytdlp:
            return False
        self._is_checking_version = True
        with self._lock:
            self.version_info.update({'status': 'checking', 'text': 'Checking...'})
        self._emit('version:update', dict(self.version_info))

        def worker():
            try:
                current = self.version_checker.get_current_version()
                latest = self.version_checker.get_latest_version()
                has_update = bool(current and latest and self.version_checker._is_newer(latest, current))
                self.version_checker.update_available = has_update
                status_text = self.version_checker.get_version_status()
                method = (self.version_checker.install_info or {}).get('label', '')
                with self._lock:
                    self.version_info = {
                        'status': 'update_available' if has_update else ('up_to_date' if current else 'unknown'),
                        'current': current or '',
                        'latest': latest or '',
                        'has_update': has_update,
                        'updating': False,
                        'method': method,
                        'text': status_text,
                    }
                    snap = dict(self.version_info)
                self._emit('version:update', snap)
                self.log_message(f">> Version check: {status_text}", 'info')

                if has_update:
                    if AUTO_UPDATE_YTDLP:
                        self.perform_ytdlp_update(auto=True)
                    elif PROMPT_UPDATE_YTDLP and not self._update_prompt_dismissed:
                        self._emit('updater:prompt', {
                            'current': current or '',
                            'latest': latest or '',
                            'method': method,
                        })
                    else:
                        self.log_message(">> Click 'Update Available' button to upgrade!", 'info')
            except Exception as e:
                with self._lock:
                    self.version_info.update({'status': 'error', 'text': f'Version check failed: {e}'})
                    snap = dict(self.version_info)
                self._emit('version:update', snap)
            finally:
                self._is_checking_version = False

        threading.Thread(target=worker, daemon=True).start()
        return True

    def perform_ytdlp_update(self, auto=False):
        if self._is_updating_ytdlp:
            return {'ok': False, 'error': 'Already updating'}
        if self._running:
            self.log_message(">> Download in progress; yt-dlp update deferred until downloads finish.", 'warning')
            return {'ok': False, 'error': 'Download in progress'}
        self._is_updating_ytdlp = True
        with self._lock:
            self.version_info['updating'] = True
            self.version_info['status'] = 'updating'
            self.version_info['text'] = 'Updating...'
            snap = dict(self.version_info)
        self._emit('version:update', snap)

        def worker():
            success = False
            try:
                if auto:
                    self.log_message(">> Auto-update enabled: updating yt-dlp now...", 'info')
                else:
                    self.log_message(">> Starting YT-DLP update...", 'info')
                success = self.version_checker.update_ytdlp(progress_callback=lambda m: self.log_message(m, 'info'))
                cur = self.version_checker.current_version or ''
                lat = self.version_checker.latest_version or ''
                if success:
                    self.version_checker.check_for_updates()
                    cur = self.version_checker.current_version or cur
                    lat = self.version_checker.latest_version or lat
                    has_upd = bool(self.version_checker.update_available)
                    with self._lock:
                        self.version_info = {
                            'status': 'update_available' if has_upd else 'up_to_date',
                            'current': cur,
                            'latest': lat,
                            'has_update': has_upd,
                            'updating': False,
                            'method': (self.version_checker.install_info or {}).get('label', ''),
                            'text': self.version_checker.get_version_status(),
                        }
                        snap2 = dict(self.version_info)
                    self._emit('version:update', snap2)
                    self.log_message(">> YT-DLP updated successfully!", 'success')
                else:
                    with self._lock:
                        self.version_info.update({
                            'updating': False,
                            'status': 'update_failed',
                            'text': self.version_checker.get_version_status(),
                        })
                        snap2 = dict(self.version_info)
                    self._emit('version:update', snap2)
                    self.log_message(">> YT-DLP update failed. Please try again later.", 'error')
            finally:
                self._is_updating_ytdlp = False
                self._emit('updater:done', {'success': success, 'error': self.version_checker.last_error or ''})

        threading.Thread(target=worker, daemon=True).start()
        return {'ok': True}

    def dismiss_update_prompt(self):
        self._update_prompt_dismissed = True
        self.log_message(">> Update postponed by user", 'info')
        return True

    # ------------------------------------------------------------------ URL Parsing & Cookie Priority
    @staticmethod
    def _detect_engine(text):
        s = (text or "").strip()
        low = s.lower()
        if 'spotify.com' in low or 'spotify:' in low:
            return 'spotdl'
        if 'music.youtube.com' in low:
            return 'ytdlp_audio'
        if not re.match(r'^https?://', s, re.IGNORECASE):
            return 'spotdl'
        return 'ytdlp'

    @staticmethod
    def _parse_batch_urls(raw_text):
        text = (raw_text or '').strip()
        if not text:
            return []
        tokens = [t for t in re.split(r'[\s,;]+', text) if t]
        if len(tokens) >= 2 and all(re.match(r'^https?://', t, re.IGNORECASE) for t in tokens):
            return tokens
        return [text]

    @staticmethod
    def parse_multiline_items(raw_text):
        seen = set()
        items = []
        for line in (raw_text or "").splitlines():
            s = line.strip()
            if not s or s in seen:
                continue
            seen.add(s)
            items.append(s)
        return items

    def _resolve_cookie_for_url(self, url=None):
        code = self.settings.get('cookie_source', 'none')
        if code == 'file':
            cookies_file = (self.settings.get('cookies_file') or '').strip()
            if cookies_file:
                return 'manual_file', cookies_file, None
        elif code == 'firefox':
            return 'firefox', 'firefox', None
        if url:
            cookie_path, plat = self.account_manager.resolve_cookie_for_url(url)
            if cookie_path:
                return 'account', cookie_path, plat
        return None, None, None

    def _is_cookie_configured(self, url=None):
        src, _, _ = self._resolve_cookie_for_url(url)
        return src is not None

    def _append_cookie_args(self, cmd, url=None):
        src, value, _plat = self._resolve_cookie_for_url(url)
        if src == 'firefox':
            cmd.extend(['--cookies-from-browser', value])
        elif src in ('manual_file', 'account') and value:
            cmd.extend(['--cookies', value])

    def inspect_input(self, raw_text):
        raw = (raw_text or '').strip()
        if not raw:
            return {'count': 0, 'engine': 'auto', 'platform_id': '', 'platform_name_zh': '', 'platform_name_en': '', 'cookie_mode': 'none'}
        urls = self._parse_batch_urls(raw)
        engines = {self._detect_engine(u) for u in urls}
        engine = next(iter(engines)) if len(engines) == 1 else 'mixed'
        first_url = urls[0]
        plat = self.account_manager.match_platform_by_url(first_url)
        cookie_src, _, cookie_plat = self._resolve_cookie_for_url(first_url)
        effective_plat = cookie_plat or plat
        return {
            'count': len(urls),
            'engine': engine,
            'platform_id': effective_plat['id'] if effective_plat else '',
            'platform_name_zh': effective_plat['name_zh'] if effective_plat else '',
            'platform_name_en': effective_plat['name_en'] if effective_plat else '',
            'cookie_mode': cookie_src or 'none',
        }

    # ------------------------------------------------------------------ Clipboard Monitor
    def _is_monitored_media_url(self, text):
        s = (text or "").strip()
        if not re.match(r'^https?://', s, re.IGNORECASE):
            return False
        try:
            host = (urlsplit(s).hostname or "").lower()
        except Exception:
            return False
        if any(AccountManager._domain_matches(host, dom) for dom in self.MONITOR_DOMAINS):
            return True
        return self.account_manager.match_platform_by_url(s) is not None

    def _ensure_clipboard_thread(self):
        if self._clipboard_thread and self._clipboard_thread.is_alive():
            return
        if not self.settings.get('clipboard_monitor'):
            return
        self._clipboard_stop.clear()

        def poll_loop():
            while not self._clipboard_stop.is_set():
                if not self.settings.get('clipboard_monitor'):
                    time.sleep(0.5)
                    continue
                try:
                    text = WinClipboard.get_text()
                    if text != self._clipboard_last:
                        self._clipboard_last = text
                        if text:
                            with self._lock:
                                existing_urls = {r.get('url') for r in self.tasks if r.get('url')}
                            to_add = []
                            for line in text.splitlines():
                                u = line.strip()
                                if not self._is_monitored_media_url(u):
                                    continue
                                if u in self._clipboard_captured or u in existing_urls:
                                    continue
                                self._clipboard_captured.add(u)
                                existing_urls.add(u)
                                to_add.append(u)
                            if to_add:
                                self.enqueue_urls(to_add)
                                for u in to_add:
                                    if self._lang() == 'zh':
                                        self.log_message(f"[剪贴板监听] 已自动捕获并加入队列: {u}", 'info')
                                    else:
                                        self.log_message(f"[Clipboard Monitor] Auto-captured and queued: {u}", 'info')
                except Exception:
                    pass
                time.sleep(0.8)

        self._clipboard_thread = threading.Thread(target=poll_loop, daemon=True)
        self._clipboard_thread.start()

    # ------------------------------------------------------------------ Command Builders
    def _effective_threads(self):
        try:
            return max(1, min(8, int(self.settings.get('threads') or 4)))
        except Exception:
            return 4

    def _effective_overwrite(self):
        return self.settings.get('overwrite', 'skip')

    def _effective_audio_format(self):
        return self.settings.get('audio_format', 'mp3')

    def _effective_naming_mode(self):
        return self.settings.get('naming_mode', 'title')

    @staticmethod
    def next_index(directory, prefix):
        biggest = 0
        try:
            for name in os.listdir(directory):
                m = re.match(r'^' + re.escape(prefix) + r'(\d+)(?:\.|$)', name, re.IGNORECASE)
                if m:
                    biggest = max(biggest, int(m.group(1)))
        except OSError:
            pass
        return biggest + 1

    def ytdlp_name_args(self, directory, prefix, start_index=None):
        n = start_index if start_index is not None else self.next_index(directory, prefix)
        if self._effective_naming_mode() == 'title':
            return ['--windows-filenames', '-o', f'%(title|{prefix}{n})s.%(ext)s']
        return ['-o', f'{prefix}%(autonumber+{n - 1})d.%(ext)s']

    def _ytdlp_audio_format_args(self):
        fmt_code = self._effective_audio_format()
        if fmt_code == 'raw_m4a':
            return "bestaudio[ext=m4a]/bestaudio[acodec^=mp4a]/bestaudio/best", "m4a"
        return "bestaudio/best", fmt_code

    def _append_playlist_args(self, cmd):
        if self.settings.get('no_playlist'):
            cmd.append('--no-playlist')
            return
        start_ep = (self.settings.get('playlist_start') or '').strip()
        end_ep = (self.settings.get('playlist_end') or '').strip()
        if start_ep or end_ep:
            if (start_ep and not start_ep.isdigit()) or (end_ep and not end_ep.isdigit()):
                msg = (
                    "合集选集起止集数必须为正整数（留空表示不限制）"
                    if self._lang() == 'zh'
                    else "Playlist start and end items must be positive integers (leave blank for all)."
                )
                raise ValueError(msg)
            cmd.extend(['--playlist-items', f"{start_ep}:{end_ep}"])

    def _append_content_flags(self, cmd):
        if self.settings.get('sponsorblock'):
            cmd.extend(['--sponsorblock-remove', 'sponsor,intro,outro,music_offtopic'])
        if self.settings.get('split_chapters'):
            cmd.append('--split-chapters')

    @staticmethod
    def _is_live_stream_url(url):
        return bool(re.search(
            r'(^https?://live\.|/live(?:/|\?|$)|twitch\.tv/|douyu\.com/|huya\.com/|kick\.com/|\.m3u8(?:$|\?))',
            url.strip(),
            re.IGNORECASE,
        ))

    def _append_aria2c_args(self, cmd, url):
        if not self.settings.get('use_aria2c') or self._is_live_stream_url(url):
            return False
        aria2c_path = get_aria2c_path()
        if not aria2c_path:
            return False
        cmd.extend([
            "--external-downloader", aria2c_path,
            "--external-downloader-args", "aria2c:-x 8 -s 8 -k 1M --check-certificate=false --console-log-level=warn",
        ])
        return True

    @staticmethod
    def _strip_flag_with_arg(cmd, flag):
        out = []
        skip_next = False
        for item in cmd:
            if skip_next:
                skip_next = False
                continue
            if item == flag:
                skip_next = True
                continue
            out.append(item)
        return out

    def build_command(self, url_override, start_index_override=None, list_formats=False):
        url = (url_override or '').strip()
        if not url:
            raise ValueError("Please enter a video URL")
        cmd = ytdlp_base_cmd()

        if list_formats:
            cmd.append('--list-formats')
            proxy = (self.settings.get('proxy') or '').strip()
            if proxy:
                cmd.extend(['--proxy', proxy])
            self._append_cookie_args(cmd, url)
            cmd.append(url)
            return cmd

        s = self.settings
        audio_fmt_expr, ytdlp_audio_fmt = self._ytdlp_audio_format_args()
        if s.get('extract_audio'):
            cmd.append('--extract-audio')
            cmd.extend(['--audio-format', ytdlp_audio_fmt])
            audio_code = s.get('audio_quality', '0')
            cmd.extend(['--audio-quality', AUDIO_CODE_TO_YTDLP.get(audio_code, '0')])
        if s.get('keep_video'):
            cmd.append('--keep-video')
        if s.get('write_subs'):
            cmd.append('--write-subs')
        if s.get('write_auto_subs'):
            cmd.append('--write-auto-subs')
        if s.get('write_info_json'):
            cmd.append('--write-info-json')
        if s.get('write_thumbnail'):
            cmd.append('--write-thumbnail')

        is_audio_only = bool(s.get('extract_audio') and not s.get('keep_video'))
        if is_audio_only:
            format_expr = audio_fmt_expr
        else:
            video_code = s.get('video_quality', 'auto')
            format_expr = VIDEO_CODE_TO_FORMAT.get(video_code, "bestvideo+bestaudio/best")
        cmd.extend(['--format', format_expr])

        output_dir = (s.get('output_dir') or '').strip()
        if output_dir:
            cmd.extend(['-P', output_dir])

        prefix = 'media' if is_audio_only else 'video'
        cmd.extend(self.ytdlp_name_args(output_dir or os.getcwd(), prefix, start_index_override))
        cmd.append('--force-overwrites' if self._effective_overwrite() == 'force' else '--no-overwrites')

        proxy = (s.get('proxy') or '').strip()
        if proxy:
            cmd.extend(['--proxy', proxy])

        user_agent = (s.get('user_agent') or '').strip()
        if not user_agent and ('youtube.com' in url.lower() or 'youtu.be' in url.lower()):
            user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        if user_agent:
            cmd.extend(['--user-agent', user_agent])

        if 'music.youtube.com' in url.lower():
            cmd.extend(['--add-header', 'Referer:https://music.youtube.com/'])
            cmd.extend(['--extractor-args', 'youtube:player_client=ios,web,android'])
            cmd.extend(['--extractor-args', 'youtube:player_skip=webpage,configs,js'])
            cmd.extend(['--extractor-args', 'youtube:innertube_key=AIzaSyAO_FJ2SlqU8Q4STEHLGCilw_Y9_11qcW8'])

        self._append_cookie_args(cmd, url)
        threads = str(self._effective_threads())
        if threads != '1':
            cmd.extend(['--concurrent-fragments', threads])
        rate_limit = (s.get('rate_limit') or '').strip()
        if rate_limit:
            cmd.extend(['--limit-rate', rate_limit])
        retries = (s.get('retries') or '').strip()
        if retries and retries != '10':
            cmd.extend(['--retries', retries])

        self._append_playlist_args(cmd)
        self._append_content_flags(cmd)

        if not is_audio_only and s.get('merge_mp4'):
            cmd.extend(['--merge-output-format', 'mp4'])
        if s.get('embed_subs'):
            cmd.append('--embed-subs')
        if s.get('embed_thumbnail'):
            cmd.append('--embed-thumbnail')
        if s.get('add_metadata'):
            cmd.append('--add-metadata')

        cmd.extend(['--newline'])
        self._append_aria2c_args(cmd, url)
        cmd.append(url)
        return cmd

    def build_ytdlp_audio_command(self, url_override, start_index_override=None):
        url = (url_override or '').strip()
        s = self.settings
        cmd = ytdlp_base_cmd()

        audio_fmt_expr, ytdlp_audio_fmt = self._ytdlp_audio_format_args()
        cmd.extend(['--format', audio_fmt_expr])
        cmd.append('--extract-audio')
        cmd.extend(['--audio-format', ytdlp_audio_fmt])

        audio_code = s.get('audio_quality', '0')
        cmd.extend(['--audio-quality', AUDIO_CODE_TO_YTDLP.get(audio_code, '0')])

        output_dir = (s.get('music_output_dir') or '').strip() or (s.get('output_dir') or '').strip()
        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
            cmd.extend(['-P', output_dir])

        cmd.extend(self.ytdlp_name_args(output_dir or os.getcwd(), 'media', start_index_override))
        threads = str(self._effective_threads())
        if threads != '1':
            cmd.extend(['--concurrent-fragments', threads])
        cmd.append('--force-overwrites' if self._effective_overwrite() == 'force' else '--no-overwrites')

        proxy = (s.get('proxy') or '').strip()
        if proxy:
            cmd.extend(['--proxy', proxy])

        user_agent = (s.get('user_agent') or '').strip()
        if not user_agent and ('youtube.com' in url.lower() or 'youtu.be' in url.lower()):
            user_agent = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        if user_agent:
            cmd.extend(['--user-agent', user_agent])

        if 'music.youtube.com' in url.lower():
            cmd.extend(['--add-header', 'Referer:https://music.youtube.com/'])
            cmd.extend(['--extractor-args', 'youtube:player_client=ios,web,android'])
            cmd.extend(['--extractor-args', 'youtube:player_skip=webpage,configs,js'])
            cmd.extend(['--extractor-args', 'youtube:innertube_key=AIzaSyAO_FJ2SlqU8Q4STEHLGCilw_Y9_11qcW8'])

        self._append_cookie_args(cmd, url)
        self._append_playlist_args(cmd)
        self._append_content_flags(cmd)
        cmd.extend(['--no-warnings', '--prefer-insecure', '--embed-metadata'])
        if s.get('download_lyrics'):
            cmd.extend(['--write-subs', '--write-auto-subs'])
        cmd.append('--newline')
        self._append_aria2c_args(cmd, url)
        cmd.append(url)
        return cmd

    def build_spotdl_command(self, url_override, start_index_override=None):
        url = (url_override or '').strip()
        if not url:
            raise ValueError("Please enter a Spotify URL or search query")
        s = self.settings
        cmd = [sys.executable, '--internal-spotdl'] if getattr(sys, 'frozen', False) else [sys.executable, '-m', 'spotdl']
        fmt_code = self._effective_audio_format()
        spotdl_fmt = 'm4a' if fmt_code == 'raw_m4a' else fmt_code
        cmd.extend(['--format', spotdl_fmt])
        audio_code = s.get('audio_quality', '0')
        cmd.extend(['--bitrate', AUDIO_CODE_TO_SPOTDL.get(audio_code, '320k')])

        output_dir = (s.get('music_output_dir') or '').strip() or (s.get('output_dir') or '').strip()
        target = output_dir or os.getcwd()
        n = start_index_override if start_index_override is not None else self.next_index(target, 'media')
        url_text = url.lower()
        is_list = any(k in url_text for k in ('/playlist/', '/album/', 'playlist:', 'album:', '/artist/'))
        if self._effective_naming_mode() == 'title':
            name = '{title}-{list-position}' if is_list else '{title}'
        else:
            name = f'media{n}-{{list-position}}' if is_list else f'media{n}'
        output_template = name + '.{output-ext}'

        if output_dir:
            os.makedirs(output_dir, exist_ok=True)
            cmd.extend(['--output', os.path.join(output_dir, output_template).replace('\\', '/')])
        else:
            cmd.extend(['--output', output_template])

        cmd.extend(['--threads', str(self._effective_threads())])
        cmd.extend(['--overwrite', self._effective_overwrite()])
        if not s.get('download_lyrics'):
            cmd.extend(['--lyrics', 'none'])
        else:
            cmd.extend(['--lyrics', 'genius', 'musixmatch'])
        cmd.extend(['--max-retries', '3', '--headless', '--print-errors', url])
        return cmd

    # ------------------------------------------------------------------ Tasks & History
    def _resolve_task_meta(self, target_url):
        video_out = (self.settings.get('output_dir') or '').strip() or os.getcwd()
        music_out = (self.settings.get('music_output_dir') or '').strip() or video_out
        is_audio_only = bool(self.settings.get('extract_audio') and not self.settings.get('keep_video'))
        engine = self._detect_engine(target_url)
        if engine in ('spotdl', 'ytdlp_audio') or is_audio_only:
            return 'music', music_out if engine in ('spotdl', 'ytdlp_audio') else video_out, engine
        return 'video', video_out, engine

    def _make_task(self, title, kind, url='', output_dir='', state='queued', engine='ytdlp', platform_id='', cookie_src=''):
        with self._lock:
            tid = f"t_{self._next_task_id}"
            self._next_task_id += 1
            rec = {
                'id': tid,
                'name': title,
                'url': url or title,
                'output_dir': output_dir,
                'filepath': '',
                'size': '--',
                'eta': '--',
                'speed': '--',
                'pct': 0.0,
                'state': state,
                'stage': '',
                'kind': kind,
                'engine': engine,
                'platform_id': platform_id,
                'cookie_source': cookie_src or '',
                'resolution_desc': '',
                'done': False,
                'date': time.strftime('%Y/%m/%d %H:%M'),
            }
            self.tasks.insert(0, rec)
            self.tasks_by_id[tid] = rec
        return rec

    def get_tasks(self):
        with self._lock:
            return [dict(r) for r in self.tasks]

    def enqueue_urls(self, raw_or_items):
        self.ensure_valid_directories(log_on_fallback=True)
        items = raw_or_items if isinstance(raw_or_items, (list, tuple)) else self.parse_multiline_items(raw_or_items)
        added = []
        for target_url in items:
            s = str(target_url or '').strip()
            if not s:
                continue
            kind, out_dir, engine = self._resolve_task_meta(s)
            c_src, _, c_plat = self._resolve_cookie_for_url(s)
            plat = c_plat or self.account_manager.match_platform_by_url(s)
            rec = self._make_task(
                s, kind, url=s, output_dir=out_dir, state='queued',
                engine=engine, platform_id=plat['id'] if plat else '', cookie_src=c_src or '',
            )
            added.append(dict(rec))
            self._emit('task:added', dict(rec))
        return added

    def save_history(self):
        try:
            with self._lock:
                entries = []
                # Persist newest-first? Original saved insertion order; keep chronological oldest->newest so load_history inserts clean
                for rec in reversed(self.tasks):
                    if not (rec.get('done') and rec.get('state') == 'complete'):
                        continue
                    fpath = (rec.get('filepath') or '').strip()
                    out_dir = (rec.get('output_dir') or (os.path.dirname(fpath) if fpath else '')).strip()
                    entries.append({
                        'name': rec.get('name') or '',
                        'size': rec.get('size') or '--',
                        'state': 'complete',
                        'date': rec.get('date') or '--',
                        'url': rec.get('url') or '',
                        'filepath': fpath,
                        'output_dir': out_dir,
                        'kind': rec.get('kind') if rec.get('kind') in ('video', 'music') else 'video',
                    })
            tmp_path = f"{HISTORY_FILE}.tmp.{os.getpid()}"
            with open(tmp_path, 'w', encoding='utf-8') as f:
                json.dump(entries, f, ensure_ascii=False, indent=2)
            os.replace(tmp_path, HISTORY_FILE)
        except Exception:
            pass

    def load_history(self):
        try:
            if not os.path.isfile(HISTORY_FILE):
                return
            with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
                entries = json.load(f)
            if not isinstance(entries, list):
                return
            for item in entries:
                if not isinstance(item, dict):
                    continue
                fpath = (item.get('filepath') or '').strip()
                out_dir = (item.get('output_dir') or (os.path.dirname(fpath) if fpath else '')).strip()
                kind = item.get('kind') if item.get('kind') in ('video', 'music') else 'video'
                url = item.get('url') or ''
                plat = self.account_manager.match_platform_by_url(url)
                engine = self._detect_engine(url) if url else ('spotdl' if kind == 'music' else 'ytdlp')
                rec = self._make_task(
                    item.get('name') or os.path.basename(fpath) or url or 'Unknown',
                    kind, url=url, output_dir=out_dir, state='complete',
                    engine=engine, platform_id=plat['id'] if plat else '',
                )
                rec['filepath'] = fpath
                rec['size'] = item.get('size') or '--'
                rec['pct'] = 100.0
                rec['done'] = True
                rec['date'] = item.get('date') or '--'
        except Exception:
            pass

    def delete_tasks(self, ids):
        id_set = set(ids or ())
        removed_done = False
        active_ids = set()
        if self._running:
            with self._lock:
                for r in self.tasks:
                    if r.get('state') in ('preparing', 'running'):
                        active_ids.add(r['id'])
        with self._lock:
            kept = []
            for rec in self.tasks:
                if rec['id'] in id_set and rec['id'] not in active_ids:
                    if rec.get('done'):
                        removed_done = True
                    self.tasks_by_id.pop(rec['id'], None)
                else:
                    kept.append(rec)
            self.tasks = kept
        if removed_done:
            self.save_history()
        self._emit('tasks:sync', self.get_tasks())
        return True

    def clear_finished(self):
        removed = False
        with self._lock:
            kept = []
            for rec in self.tasks:
                if rec.get('done'):
                    self.tasks_by_id.pop(rec['id'], None)
                    removed = True
                else:
                    kept.append(rec)
            self.tasks = kept
        if removed:
            self.save_history()
            self._emit('tasks:sync', self.get_tasks())
        return removed

    def clear_history(self):
        self.clear_finished()
        try:
            with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
                json.dump([], f, ensure_ascii=False, indent=2)
        except Exception:
            pass
        self._set_status("已清空下载历史记录。" if self._lang() == 'zh' else "Download history cleared.", 'success')
        return True

    def _resolve_task_filepath(self, rec):
        if not rec:
            return None
        fpath = (rec.get('filepath') or '').strip()
        if fpath and os.path.isfile(fpath):
            return fpath
        out_dir = (rec.get('output_dir') or '').strip()
        name = (rec.get('name') or '').strip()
        if out_dir and name:
            cand = os.path.join(out_dir, name)
            if os.path.isfile(cand):
                return cand
        return None

    def open_task_file(self, task_id):
        with self._lock:
            rec = self.tasks_by_id.get(task_id)
        fpath = self._resolve_task_filepath(rec)
        if not fpath:
            return {'ok': False, 'error': "未在磁盘上找到对应文件。" if self._lang() == 'zh' else "File not found on disk."}
        return {'ok': open_file_cross_platform(fpath)}

    def reveal_task_folder(self, task_id):
        with self._lock:
            rec = self.tasks_by_id.get(task_id)
        fpath = self._resolve_task_filepath(rec)
        if fpath:
            return {'ok': reveal_in_explorer(fpath)}
        out_dir = (rec.get('output_dir') if rec else '') or ''
        if out_dir and os.path.isdir(out_dir):
            return {'ok': open_directory_cross_platform(out_dir)}
        target = (self.settings.get('music_output_dir') or self.settings.get('output_dir')) if (rec and rec.get('kind') == 'music') else self.settings.get('output_dir')
        if target and os.path.isdir(target):
            return {'ok': open_directory_cross_platform(target)}
        return {'ok': False}

    # ------------------------------------------------------------------ Execution & Progress
    def _build_download_jobs(self, item_pairs):
        video_out = (self.settings.get('output_dir') or '').strip() or os.getcwd()
        music_out = (self.settings.get('music_output_dir') or '').strip() or video_out
        is_audio_only = bool(self.settings.get('extract_audio') and not self.settings.get('keep_video'))
        video_prefix = 'media' if is_audio_only else 'video'
        next_video_n = self.next_index(video_out, video_prefix)
        next_music_n = self.next_index(music_out, 'media')

        audio_fmt_code = self._effective_audio_format()
        audio_quality_label = AUDIO_CODE_TO_LABELS.get(self.settings.get('audio_quality', '0'), {}).get(self._lang(), '')
        audio_fmt_label = AUDIO_FMT_CODE_TO_LABELS.get(audio_fmt_code, {}).get(self._lang(), audio_fmt_code)
        selected_quality_label = VIDEO_CODE_TO_LABELS.get(self.settings.get('video_quality', 'auto'), {}).get(self._lang(), '')

        jobs = []
        for target_url, existing_rec in item_pairs:
            engine = self._detect_engine(target_url)
            if engine == "spotdl":
                cmd = self.build_spotdl_command(target_url, next_music_n)
                next_music_n += 1
                job_mode, dl_type, job_out, task_kind = "music", "Music (SpotDL)", music_out, "music"
                ctx_extract, ctx_keep = True, False
            elif engine == "ytdlp_audio":
                cmd = self.build_ytdlp_audio_command(target_url, next_music_n)
                next_music_n += 1
                job_mode, dl_type, job_out, task_kind = "ytdlp_audio", "Music (YouTube)", music_out, "music"
                ctx_extract, ctx_keep = True, False
            else:
                cmd = self.build_command(target_url, next_video_n)
                next_video_n += 1
                job_mode, dl_type, job_out = "video", "Video (yt-dlp)", video_out
                task_kind = "music" if is_audio_only else "video"
                ctx_extract = bool(self.settings.get('extract_audio'))
                ctx_keep = bool(self.settings.get('keep_video'))

            cookie_src, _, cookie_plat = self._resolve_cookie_for_url(target_url)
            matched_plat = cookie_plat or self.account_manager.match_platform_by_url(target_url)
            ctx = {
                'selected_quality': selected_quality_label,
                'selected_quality_code': self.settings.get('video_quality', 'auto'),
                'cookies_configured': cookie_src is not None,
                'cookie_source': cookie_src,
                'cookie_platform': matched_plat,
                'lang': self._lang(),
                'is_list_formats': False,
                'extract_audio': ctx_extract,
                'keep_video': ctx_keep,
                'audio_format': audio_fmt_label,
                'audio_format_code': audio_fmt_code,
                'audio_quality': audio_quality_label,
                'output_dir': job_out,
                'download_type': dl_type,
                'engine': engine,
            }
            jobs.append({
                'url': target_url, 'cmd': cmd, 'mode': job_mode,
                'ctx': ctx, 'rec': existing_rec, 'task_kind': task_kind,
            })
        return jobs

    def start_download(self, raw_input='', queued_only=False):
        if self.download_thread and self.download_thread.is_alive():
            return {'ok': False, 'error': "当前已有下载任务在进行中" if self._lang() == 'zh' else "Download is already in progress"}

        try:
            self.ensure_valid_directories(log_on_fallback=True)
            raw = "" if queued_only else (raw_input or '').strip()
            if raw:
                urls = self._parse_batch_urls(raw)
                item_pairs = [(u, None) for u in urls]
            else:
                with self._lock:
                    queued_recs = [r for r in self.tasks if r.get('state') == 'queued' and not r.get('done') and r.get('url')]
                # Process queued tasks oldest->newest
                queued_recs = list(reversed(queued_recs))
                if not queued_recs:
                    msg = "请输入网址或歌名搜索词" if self._lang() == 'zh' else "Please enter a URL or search query"
                    return {'ok': False, 'error': msg}
                item_pairs = [(r['url'], r) for r in queued_recs]

            threads = self._effective_threads()
            jobs = self._build_download_jobs(item_pairs)
            is_zh = (self._lang() == 'zh')
            if len(jobs) > 1:
                self.log_message(
                    f"批量并发下载：共 {len(jobs)} 项（并发 {min(threads, len(jobs))}）"
                    if is_zh else
                    f"Starting batch download: {len(jobs)} URLs ({min(threads, len(jobs))} threads)"
                )
            else:
                self.log_message(
                    f"开始任务：{jobs[0]['ctx']['download_type']}"
                    if is_zh else
                    f"Starting: {jobs[0]['ctx']['download_type']}"
                )
                self.log_message(f"Executing: {' '.join(jobs[0]['cmd'])}")

            if (
                self.settings.get('use_aria2c')
                and any(j['mode'] in ('video', 'ytdlp_audio') and not self._is_live_stream_url(j['url']) for j in jobs)
                and not get_aria2c_path()
            ):
                self.log_message(
                    "[提示] 未找到 aria2c.exe，使用原生下载器。"
                    if is_zh else
                    "[Notice] aria2c.exe not found; using native yt-dlp downloader.",
                    'info',
                )

            self._stopped = False
            self._running = True
            self.global_progress = 0.0
            self._set_status("启动中" if is_zh else "Starting", 'info')

            for job in jobs:
                ctx = job['ctx']
                plat = ctx.get('cookie_platform')
                if job['rec'] is not None:
                    rec = job['rec']
                    with self._lock:
                        rec['kind'] = job['task_kind']
                        rec['output_dir'] = ctx.get('output_dir', '')
                        rec['state'] = 'preparing'
                        rec['stage'] = 'preparing'
                        rec['engine'] = ctx.get('engine', 'ytdlp')
                        rec['cookie_source'] = ctx.get('cookie_source') or ''
                        if plat:
                            rec['platform_id'] = plat['id']
                        rec['pct'] = 0.0
                    self._emit('task:update', dict(rec))
                else:
                    rec = self._make_task(
                        job['url'], job['task_kind'], url=job['url'],
                        output_dir=ctx.get('output_dir', ''), state='preparing',
                        engine=ctx.get('engine', 'ytdlp'),
                        platform_id=plat['id'] if plat else '',
                        cookie_src=ctx.get('cookie_source') or '',
                    )
                    job['rec'] = rec
                    self._emit('task:added', dict(rec))

            self.download_thread = threading.Thread(target=self._download_worker, args=(jobs, threads), daemon=True)
            self.download_thread.start()
            return {'ok': True, 'count': len(jobs)}
        except ValueError as e:
            return {'ok': False, 'error': str(e)}
        except Exception as e:
            self.log_message(f"Error starting download: {str(e)}", 'error')
            return {'ok': False, 'error': str(e)}

    def stop_download(self):
        self._stopped = True
        with self._proc_lock:
            procs = list(self._active_processes)
        if not procs and self.process:
            procs = [self.process]
        if procs:
            for proc in procs:
                try:
                    proc.terminate()
                except Exception:
                    pass
            self.log_message("Download stopped by user", 'warning')
            self._set_status("已停止" if self._lang() == 'zh' else "Stopped", 'warning')
        return True

    def fetch_formats(self, url):
        target = (url or '').strip()
        if not target:
            return {'ok': False, 'error': "请先输入网址或歌名" if self._lang() == 'zh' else "Please enter a URL first"}
        if self._detect_engine(target) == 'spotdl':
            return {'ok': False, 'error': "仅 HTTP/HTTPS 视频链接支持查询可用格式。" if self._lang() == 'zh' else "Format listing only supports HTTP/HTTPS video links (yt-dlp)."}

        def worker():
            try:
                cmd = self.build_command(target, list_formats=True)
                self.log_message(f"Executing: {' '.join(cmd)}", 'info')
                res = _run_subprocess(cmd, timeout=45)
                raw_text = ((res.stdout or '') + '\n' + (res.stderr or '')).strip()
                rows = []
                for line in raw_text.splitlines():
                    s = line.strip()
                    if not s or s.startswith('[') or s.startswith('ID ') or set(s) <= set('- '):
                        continue
                    # Heuristic parse for yt-dlp format table columns
                    parts = re.split(r'\s{2,}|\s*\|\s*', s)
                    if parts and len(parts) >= 3 and re.match(r'^[\w.\-]+$', parts[0].split()[0]):
                        tokens = s.replace('|', ' ').split()
                        if len(tokens) >= 3:
                            rows.append({
                                'id': tokens[0],
                                'ext': tokens[1],
                                'resolution': tokens[2],
                                'raw': s,
                            })
                self._emit('formats:result', {
                    'ok': res.returncode == 0,
                    'url': target,
                    'rows': rows,
                    'raw': raw_text,
                    'error': '' if res.returncode == 0 else (res.stderr or 'Failed to list formats')[-400:],
                })
            except Exception as e:
                self._emit('formats:result', {'ok': False, 'url': target, 'rows': [], 'raw': '', 'error': str(e)})

        threading.Thread(target=worker, daemon=True).start()
        return {'ok': True}

    def _update_task_from_line(self, line, rec):
        if not rec:
            return
        now = time.monotonic()
        tid = rec['id']

        m = re.search(r'\[download\]\s+([\d.]+)%\s+of\s+~?\s*(\S+)(?:\s+at\s+(.+?)\s+ETA\s+(\S+))?', line)
        if m:
            pct = float(m.group(1))
            with self._lock:
                rec['state'] = 'running'
                rec['stage'] = 'downloading'
                rec['pct'] = pct
                rec['size'] = m.group(2)
                if m.group(3):
                    rec['speed'], rec['eta'] = m.group(3), m.group(4)
                self.global_progress = pct
            if now - self._last_progress_emit.get(tid, 0) >= 0.08 or pct >= 99.9:
                self._last_progress_emit[tid] = now
                self._emit('task:update', dict(rec))
            return

        m_aria = re.search(
            r'\[#\S+\s+[\d.]+\w*/([\d.]+\w*)\(([\d.]+)%\)(?:.*?DL:(\S+?))?(?:\s+ETA:(\S+?))?\]',
            line,
        )
        if m_aria:
            pct = float(m_aria.group(2))
            with self._lock:
                rec['state'] = 'running'
                rec['stage'] = 'downloading'
                rec['size'] = m_aria.group(1)
                rec['pct'] = pct
                if m_aria.group(3):
                    spd = m_aria.group(3)
                    rec['speed'] = spd if '/s' in spd else f"{spd}/s"
                if m_aria.group(4):
                    rec['eta'] = m_aria.group(4)
                self.global_progress = pct
            if now - self._last_progress_emit.get(tid, 0) >= 0.08 or pct >= 99.9:
                self._last_progress_emit[tid] = now
                self._emit('task:update', dict(rec))
            return

        if '[Merger]' in line or '[ExtractAudio]' in line or '[VideoRemuxer]' in line:
            with self._lock:
                rec['state'] = 'running'
                rec['stage'] = 'merging'
            self._emit('task:update', dict(rec))

        m_dest = (
            re.search(r'\[download\] Destination: (.+)', line)
            or re.search(r'\[Merger\] Merging formats into "(.+)"', line)
            or re.search(r'\[VideoRemuxer\].*?to "(.+)"', line)
            or re.search(r'\[ExtractAudio\] Destination: (.+)', line)
        )
        if m_dest:
            cand = m_dest.group(1).strip()
            if not os.path.isabs(cand) and rec.get('output_dir'):
                cand = os.path.join(rec['output_dir'], cand)
            with self._lock:
                rec['filepath'] = cand
                rec['name'] = os.path.basename(cand)
            self._emit('task:update', dict(rec))
            return

        m_done = re.search(r'\[download\] (.+) has already been downloaded', line)
        if m_done:
            cand = m_done.group(1).strip()
            if not os.path.isabs(cand) and rec.get('output_dir'):
                cand = os.path.join(rec['output_dir'], cand)
            with self._lock:
                rec['filepath'] = cand
                rec['name'] = os.path.basename(cand)
                rec['state'] = 'running'
                rec['pct'] = 100.0
            self._emit('task:update', dict(rec))

    def _finish_task(self, rc, rec, final_path=''):
        if rec:
            with self._lock:
                if final_path:
                    rec['filepath'] = final_path
                    rec['name'] = os.path.basename(final_path)
                    try:
                        if os.path.isfile(final_path) and rec.get('size', '--') in ('--', ''):
                            rec['size'] = ConverterService.format_size(os.path.getsize(final_path))
                    except OSError:
                        pass
                rec['speed'] = '--'
                rec['eta'] = '--'
                if self._stopped:
                    rec['state'] = 'stopped'
                    rec['stage'] = 'stopped'
                elif rc == 0:
                    rec['state'] = 'complete'
                    rec['stage'] = 'complete'
                    rec['done'] = True
                    rec['pct'] = 100.0
                    self.global_progress = 100.0
                else:
                    rec['state'] = 'error'
                    rec['stage'] = 'error'
                snap = dict(rec)
            self._emit('task:update', snap)
            if rc == 0 and not self._stopped:
                self.save_history()

    @staticmethod
    def _resolution_tier(width, height, lang='zh'):
        short_side = min(width, height) if (width and height) else (height or 0)
        for threshold, label in (
            (2160, "4K"), (1440, "2K"), (1080, "1080P"),
            (720, "720P"), (480, "480P"), (360, "360P"),
        ):
            if short_side >= threshold:
                return label
        if short_side:
            return f"{short_side}P"
        return "未知" if lang == 'zh' else "Unknown"

    @classmethod
    def _format_resolution_desc(cls, width, height, fps=None, lang='zh'):
        tier = cls._resolution_tier(width, height, lang=lang)
        fps_unit = "帧" if lang == 'zh' else "fps"
        fps_note = f" {int(round(fps))}{fps_unit}" if fps and fps >= 50 else ""
        return f"{width}x{height} ({tier}{fps_note})"

    @staticmethod
    def _probe_video_file(filepath):
        ffprobe_exe = get_ffprobe_path()
        if not filepath or not os.path.isfile(filepath) or not ffprobe_exe:
            return None, None, None
        try:
            res = _run_subprocess(
                [ffprobe_exe, '-v', 'error', '-select_streams', 'v:0',
                 '-show_entries', 'stream=width,height,r_frame_rate',
                 '-of', 'json', filepath],
                timeout=10,
            )
            if res.returncode != 0 or not res.stdout:
                return None, None, None
            streams = json.loads(res.stdout).get('streams') or []
            if not streams:
                return None, None, None
            st = streams[0]
            w = int(st['width']) if st.get('width') else None
            h = int(st['height']) if st.get('height') else None
            fps = None
            rate = st.get('r_frame_rate', '')
            if '/' in rate:
                num, den = rate.split('/', 1)
                if float(den) > 0:
                    fps = float(num) / float(den)
            elif rate:
                fps = float(rate)
            return w, h, fps
        except Exception:
            return None, None, None

    @staticmethod
    def _parse_max_format(formats_json):
        try:
            formats = json.loads(formats_json)
        except Exception:
            return None
        best = None
        for f in formats:
            if not isinstance(f, dict) or f.get('vcodec') == 'none':
                continue
            h = f.get('height')
            w = f.get('width')
            if not isinstance(h, (int, float)) or h <= 0:
                continue
            fps = f.get('fps') or 0
            w_val = int(w) if isinstance(w, (int, float)) and w > 0 else int(h * 16 / 9)
            cand = (int(h), float(fps), w_val)
            if best is None or cand > best:
                best = cand
        if best is None:
            return None
        return best[2], best[0], best[1]

    @staticmethod
    def _replace_cmd_flag_value(cmd, flag, new_value):
        new_cmd = list(cmd)
        if flag in new_cmd:
            idx = new_cmd.index(flag)
            if idx + 1 < len(new_cmd):
                new_cmd[idx + 1] = new_value
                return new_cmd
        insert_pos = max(len(new_cmd) - 1, 0)
        new_cmd[insert_pos:insert_pos] = [flag, new_value]
        return new_cmd

    @staticmethod
    def _get_cmd_flag_value(cmd, flag):
        if flag in cmd:
            idx = cmd.index(flag)
            if idx + 1 < len(cmd):
                return cmd[idx + 1]
        return None

    @staticmethod
    def _build_fallback_formats(primary_format, audio_only=False):
        if audio_only:
            candidates = ["bestaudio/best", "best", "worst"]
        else:
            candidates = [
                "bestvideo[height<=1080]+bestaudio/best[height<=1080]/best",
                "best[height<=1080]/best[height<=720]/best",
                "best/worst",
            ]
            if primary_format and "height<=1080" in primary_format:
                candidates = candidates[1:]
            elif primary_format and ("height<=720" in primary_format or "height<=480" in primary_format or "worst" in primary_format):
                candidates = ["best/worst"]
        return [c for c in candidates if c != primary_format]

    @staticmethod
    def _detect_cookie_error_hint(line, lang='zh'):
        low = line.lower()
        is_cookie_ctx = any(k in low for k in (
            'cookie', 'cookies-from-browser', 'dpapi', 'decrypt',
            'chrome', 'edge', 'firefox', 'brave', 'chromium'
        ))
        if not is_cookie_ctx:
            return None
        if 'dpapi' in low or 'failed to decrypt' in low or ('decrypt' in low and 'cookie' in low):
            return (
                "[提示] 浏览器 Cookie 解密受限，请先关闭浏览器后重试，或改用 Firefox / 导入 cookies.txt。"
                if lang == 'zh' else
                "[Notice] Browser cookie decryption failed. Close browser completely or use Firefox / cookies.txt."
            )
        if 'could not find' in low and 'cookie' in low:
            return (
                "[提示] 未找到所选浏览器的本地 Cookie，请确认已安装并登录。"
                if lang == 'zh' else
                "[Notice] Local browser cookies not found. Verify browser is installed and signed in."
            )
        if any(k in low for k in (
            'could not copy', 'database is locked', 'cookie database',
            'permission denied', 'errno 13', 'being used by another process',
            'unable to extract', 'cookies-from-browser'
        )):
            return (
                "[提示] 浏览器 Cookie 被占用，请完全关闭 Chrome/Edge 后台窗口后重试，或改用 Firefox。"
                if lang == 'zh' else
                "[Notice] Browser cookie database locked. Close Chrome/Edge background windows or use Firefox."
            )
        return None

    def _run_ytdlp_once(self, run_cmd, probe, task_rec=None):
        proc = create_subprocess(run_cmd)
        self.process = proc
        with self._proc_lock:
            self._active_processes.add(proc)
        try:
            while True:
                output = proc.stdout.readline()
                if output == '' and proc.poll() is not None:
                    break
                if not output:
                    continue
                line = output.strip()
                if not line:
                    continue
                if line.startswith('__YTDLP_FORMATS__:'):
                    parsed = self._parse_max_format(line[len('__YTDLP_FORMATS__:'):])
                    if parsed:
                        probe['max_videos'].append(parsed)
                    continue
                if line.startswith('__YTDLP_FINAL__:'):
                    parts = line[len('__YTDLP_FINAL__:'):].split('|')
                    if len(parts) >= 4:
                        fpath = parts[0].strip()
                        w = int(float(parts[1])) if parts[1] not in ('', 'NA', 'None') else None
                        h = int(float(parts[2])) if parts[2] not in ('', 'NA', 'None') else None
                        fps = float(parts[3]) if parts[3] not in ('', 'NA', 'None') else None
                        if fpath and fpath != 'NA':
                            probe['final_files'].append((fpath, w, h, fps))
                    continue

                m = (
                    re.search(r'\[Merger\] Merging formats into "(.+)"', line)
                    or re.search(r'\[VideoRemuxer\].*?to "(.+)"', line)
                    or re.search(r'\[VideoConvertor\].*?to "(.+)"', line)
                    or re.search(r'\[download\] Destination: (.+)', line)
                    or re.search(r'\[download\] (.+) has already been downloaded', line)
                )
                if m:
                    candidate = m.group(1).strip()
                    if not os.path.isabs(candidate) and probe.get('output_dir'):
                        candidate = os.path.join(probe['output_dir'], candidate)
                    probe['tracked_files'].append(candidate)

                if _is_progress_line(line):
                    self._update_task_from_line(line, task_rec)
                    continue

                self.log_message(line, 'info')
                self._update_task_from_line(line, task_rec)

                cookie_hint = self._detect_cookie_error_hint(line, probe.get('lang', 'zh'))
                if cookie_hint:
                    probe['cookie_error'] = True
                    continue
            return proc.wait()
        finally:
            with self._proc_lock:
                self._active_processes.discard(proc)

    def _report_video_quality(self, probe, ctx, fallback_used, task_rec=None):
        if probe['final_files']:
            fpath, y_w, y_h, y_fps = probe['final_files'][-1]
        elif probe['tracked_files']:
            fpath, y_w, y_h, y_fps = probe['tracked_files'][-1], None, None, None
        else:
            return

        p_w, p_h, p_fps = self._probe_video_file(fpath)
        actual_w = p_w or y_w
        actual_h = p_h or y_h
        actual_fps = p_fps or y_fps or 0
        if not actual_w or not actual_h:
            return

        lang = self._lang()
        is_zh = (lang == 'zh')
        actual_desc = self._format_resolution_desc(actual_w, actual_h, actual_fps, lang=lang)
        if task_rec:
            with self._lock:
                task_rec['resolution_desc'] = actual_desc
            self._emit('task:update', dict(task_rec))
        self.log_message(
            f"下载完成：实际画质 {actual_desc}" if is_zh else f"Download complete: actual quality {actual_desc}",
            'success',
        )

        if probe.get('cookie_fallback_guest'):
            self.log_message(
                f"提示：当前下载的是游客模式最高画质（{actual_desc}）；若确实需要 4K / 大会员画质，可在“账户管理”重新登录或前往“设置 → 网络”导入 cookies.txt。"
                if is_zh else
                f"Notice: Downloaded at maximum guest-mode quality ({actual_desc}). For 4K / VIP quality, re-login in Accounts or import cookies.txt under Settings -> Network.",
                'warning',
            )
            return

        max_video = max(probe['max_videos'], key=lambda x: (x[1], x[2], x[0])) if probe['max_videos'] else None
        selected_code = ctx.get('selected_quality_code', 'auto')
        selected_quality = ctx.get('selected_quality', '')
        cookies_ok = ctx.get('cookies_configured', False)
        ffmpeg_ok = bool(get_ffmpeg_path())

        if max_video:
            max_w, max_h, max_fps = max_video
            is_lower_res = max_h > actual_h
            is_lower_fps = (max_h == actual_h and max_fps >= 50 and 0 < actual_fps < 50)
            if is_lower_res or is_lower_fps:
                max_desc = self._format_resolution_desc(max_w, max_h, max_fps, lang=lang)
                if is_zh:
                    if fallback_used:
                        reason = "高画质流下载受限（网络或权限原因），已自动平滑降级"
                    elif selected_code != 'auto' and selected_quality:
                        reason = f"当前选择了画质限制（{selected_quality}）"
                    elif not ffmpeg_ok:
                        reason = "未检测到 FFmpeg 无法合并独立高清视频流与音频流"
                    elif not cookies_ok:
                        reason = "通常是因为未配置登录 Cookies 权限或该画质需要平台会员"
                    else:
                        reason = "可能受平台登录权限、会员限制或当前可用流策略影响"
                    self.log_message(
                        f"提示：未获取到更高画质（原视频可用最高为 {max_desc}，实际下载 {actual_desc}），原因：{reason}。",
                        'info',
                    )
                else:
                    if fallback_used:
                        reason = "higher quality stream was restricted (network/permissions); gracefully fell back"
                    elif selected_code != 'auto' and selected_quality:
                        reason = f"quality cap is currently selected ({selected_quality})"
                    elif not ffmpeg_ok:
                        reason = "FFmpeg was not detected to merge separate HD video and audio streams"
                    elif not cookies_ok:
                        reason = "login cookies are not configured or that quality requires platform membership"
                    else:
                        reason = "platform login permissions, membership limits, or stream availability"
                    self.log_message(
                        f"Note: Higher quality was not obtained (source max {max_desc}, downloaded {actual_desc}); reason: {reason}.",
                        'info',
                    )
                return

        if min(actual_w, actual_h) <= 1080 and not cookies_ok and selected_code == 'auto':
            self.log_message(
                f"提示：当前接口最高返回 {actual_desc}；若原视频本身提供 4K/高帧率但未获取到，通常是因为未配置登录 Cookies 权限。"
                if is_zh else
                f"Note: Current endpoint returned up to {actual_desc}; if the source offers 4K/high FPS, it usually requires configured login cookies.",
                'info',
            )

    def _execute_single_job(self, job):
        cmd = list(job['cmd'])
        mode = job['mode']
        ctx = job['ctx']
        task_rec = job.get('rec')
        download_type = ctx.get('download_type', 'Video')
        return_code = -1
        final_path = ''
        try:
            cmd_str = ' '.join(cmd)
            is_video_probe = mode == "video" and (not ctx.get('extract_audio') or ctx.get('keep_video'))
            if mode in ("video", "ytdlp_audio"):
                extra_flags = []
                if '--no-warnings' not in cmd_str:
                    extra_flags.append('--no-warnings')
                if '--progress' not in cmd_str:
                    extra_flags.append('--progress')
                if '--newline' not in cmd_str:
                    extra_flags.append('--newline')
                extra_flags.extend(['--no-simulate', '--no-quiet'])
                if is_video_probe:
                    extra_flags.extend([
                        '--print', 'pre_process:__YTDLP_FORMATS__:%(formats.:.{width,height,fps,vcodec,format_note})j',
                    ])
                extra_flags.extend([
                    '--print', 'after_move:__YTDLP_FINAL__:%(filepath)s|%(width)s|%(height)s|%(fps)s',
                ])
                if extra_flags:
                    insert_pos = max(len(cmd) - 1, 0)
                    cmd[insert_pos:insert_pos] = extra_flags

            self.log_message(f"Starting {download_type} download: {job['url']}", 'info')
            if mode in ("video", "ytdlp_audio") and ctx.get('cookie_source') == 'account' and ctx.get('cookie_platform'):
                cplat = ctx['cookie_platform']
                c_lang = ctx.get('lang', 'zh')
                cname = cplat['name_zh'] if c_lang == 'zh' else cplat['name_en']
                self.log_message(
                    f"[账号] 已自动挂载 {cname} 已保存的登录 Cookie"
                    if c_lang == 'zh' else
                    f"[Account] Auto-loaded saved {cname} cookies",
                    'info',
                )

            probe = {
                'max_videos': [],
                'final_files': [],
                'tracked_files': [],
                'output_dir': ctx.get('output_dir', os.getcwd()),
                'lang': ctx.get('lang', 'zh'),
                'cookie_error': False,
                'cookie_fallback_guest': False,
            }
            return_code = self._run_ytdlp_once(cmd, probe, task_rec)
            fallback_used = False

            if (
                return_code != 0
                and not self._stopped
                and (probe.get('cookie_error') and ('--cookies-from-browser' in cmd or '--cookies' in cmd))
            ):
                lang = ctx.get('lang', 'zh')
                if ctx.get('cookie_source') == 'account':
                    self.log_message(
                        "[提示] 已保存的账号 Cookie 读取失败或已过期，已切换免登录模式继续下载（可在“账户管理”中重新登录刷新）。"
                        if lang == 'zh' else
                        "[Notice] Saved account cookies failed or expired; switched to guest mode (re-login in Account Management to refresh).",
                        'warning',
                    )
                else:
                    self.log_message(
                        "[提示] 未能读取浏览器登录状态，已切换免登录模式继续下载。"
                        if lang == 'zh' else
                        "[Notice] Failed to read browser cookies; switched to guest mode.",
                        'warning',
                    )
                cmd = self._strip_flag_with_arg(cmd, '--cookies-from-browser')
                cmd = self._strip_flag_with_arg(cmd, '--cookies')
                probe['cookie_error'] = False
                probe['cookie_fallback_guest'] = True
                return_code = self._run_ytdlp_once(cmd, probe, task_rec)

            if (
                return_code != 0
                and not self._stopped
                and not probe.get('cookie_error')
                and '--external-downloader' in cmd
            ):
                self.log_message(
                    "[提示] Aria2c 异常，已回退原生下载器继续..."
                    if ctx.get('lang', 'zh') == 'zh' else
                    "[Notice] Aria2c failed; falling back to native yt-dlp...",
                    'warning',
                )
                cmd = self._strip_flag_with_arg(cmd, '--external-downloader')
                cmd = self._strip_flag_with_arg(cmd, '--external-downloader-args')
                return_code = self._run_ytdlp_once(cmd, probe, task_rec)

            if (
                return_code != 0
                and not self._stopped
                and not probe.get('cookie_error')
                and mode in ("video", "ytdlp_audio")
            ):
                audio_only = (mode == "ytdlp_audio") or bool(ctx.get('extract_audio') and not ctx.get('keep_video'))
                primary_fmt = self._get_cmd_flag_value(cmd, '--format')
                for fb_fmt in self._build_fallback_formats(primary_fmt, audio_only=audio_only):
                    if self._stopped:
                        break
                    fallback_used = True
                    self.log_message(
                        "[提示] 当前画质受限，自动降级尝试次高画质..."
                        if self._lang() == 'zh' else
                        "[Notice] Quality restricted; falling back to next available quality...",
                        'warning',
                    )
                    fb_cmd = self._replace_cmd_flag_value(cmd, '--format', fb_fmt)
                    return_code = self._run_ytdlp_once(fb_cmd, probe, task_rec)
                    if return_code == 0:
                        break

            if probe['final_files']:
                final_path = probe['final_files'][-1][0]
            elif probe['tracked_files']:
                final_path = probe['tracked_files'][-1]

            if return_code == 0:
                if is_video_probe and (probe['final_files'] or probe['tracked_files']):
                    self._report_video_quality(probe, ctx, fallback_used, task_rec=task_rec)
                elif ctx.get('extract_audio') and not ctx.get('keep_video'):
                    fmt = 'M4A (原声直出)' if (ctx.get('audio_format_code') == 'raw_m4a' and self._lang() == 'zh') else (
                        'M4A (Lossless Remux)' if ctx.get('audio_format_code') == 'raw_m4a' else ctx.get('audio_format', 'mp3').upper()
                    )
                    q_label = ctx.get('audio_quality', '')
                    self.log_message(
                        f"下载完成：纯音频提取 ({fmt}，{q_label})"
                        if self._lang() == 'zh' else
                        f"Download complete: audio extracted ({fmt}, {q_label})",
                        'success',
                    )
                else:
                    self.log_message(f"{download_type} download completed successfully!", 'success')
            else:
                self.log_message(f"{download_type} download failed with code: {return_code}", 'error')
        except subprocess.TimeoutExpired:
            self.log_message("Download process timed out", 'error')
        except FileNotFoundError:
            self.log_message(f"{download_type} downloader not found. Please check installation.", 'error')
        except Exception as e:
            error_msg = str(e)
            if "rate limit" in error_msg.lower():
                self.log_message("Rate limit reached. Please wait and try again later.", 'error')
            elif "network" in error_msg.lower() or "connection" in error_msg.lower():
                self.log_message("Network error. Please check your internet connection.", 'error')
            else:
                self.log_message(f"{download_type} download error: {error_msg}", 'error')
        finally:
            self._finish_task(return_code, task_rec, final_path)
        return return_code

    def _download_worker(self, jobs, threads=4):
        try:
            if len(jobs) == 1:
                self._execute_single_job(jobs[0])
            else:
                max_workers = max(1, min(int(threads), len(jobs)))
                results = []
                with ThreadPoolExecutor(max_workers=max_workers) as pool:
                    futures = [pool.submit(self._execute_single_job, job) for job in jobs]
                    for fut in as_completed(futures):
                        results.append(fut.result())
                ok_cnt = sum(1 for rc in results if rc == 0)
                if not self._stopped:
                    level = 'success' if ok_cnt == len(jobs) else 'warning'
                    self.log_message(
                        f"批量下载完成：成功 {ok_cnt}/{len(jobs)} 个任务"
                        if self._lang() == 'zh' else
                        f"Batch download finished: {ok_cnt}/{len(jobs)} succeeded",
                        level,
                    )
        finally:
            with self._lock:
                self._running = False
            if self._stopped:
                self._set_status("已停止" if self._lang() == 'zh' else "Stopped", 'warning')
            else:
                self._set_status("已完成" if self._lang() == 'zh' else "Completed", 'success')
            self._emit('download:finished', {'running': False, 'stopped': self._stopped})

    # ------------------------------------------------------------------ Snapshot for Frontend
    def get_initial_state(self):
        lang = self._lang()
        with self._lock:
            return {
                'app_name': APP_NAME,
                'app_version': APP_VERSION,
                'github_repo_url': GITHUB_REPO_URL,
                'settings': dict(self.settings),
                'effective_theme': self.get_effective_theme(),
                'tasks': [dict(r) for r in self.tasks],
                'logs': list(self.logs),
                'version_info': dict(self.version_info),
                'deps': dict(self.deps),
                'running': self._running,
                'global_progress': self.global_progress,
                'status_text': self.status_text,
                'status_level': self.status_level,
                'accounts': self.account_manager.get_platform_cards_state(),
                'cookies_dir': self.account_manager.cookies_dir,
                'converter': self.converter.get_state(),
                'options': {
                    'video_quality': [{'code': c, 'en': en, 'zh': zh} for c, en, zh, _ in VIDEO_QUALITY_OPTIONS],
                    'audio_format': [{'code': c, 'en': en, 'zh': zh} for c, en, zh in AUDIO_FORMAT_OPTIONS],
                    'audio_quality': [{'code': c, 'en': en, 'zh': zh} for c, en, zh, _, _ in AUDIO_QUALITY_OPTIONS],
                    'naming_mode': [{'code': c, 'en': en, 'zh': zh} for c, en, zh in NAMING_MODE_OPTIONS],
                    'overwrite': [{'code': c, 'en': en, 'zh': zh} for c, en, zh in OVERWRITE_OPTIONS],
                    'cookie_source': [{'code': c, 'en': en, 'zh': zh} for c, en, zh in COOKIE_SOURCE_OPTIONS],
                    'converter_categories': [{'key': k, 'en': en, 'zh': zh} for k, en, zh in CONVERTER_CATEGORIES],
                    'converter_presets': {
                        cat: [{'index': i, 'en': p['en'], 'zh': p['zh'], 'ext': p['ext']} for i, p in enumerate(plist)]
                        for cat, plist in CONVERTER_PRESETS.items()
                    },
                },
                'lang': lang,
            }


if __name__ == '__main__' and len(sys.argv) >= 3 and sys.argv[1] == '--internal-account-login':
    sys.exit(_run_account_login_webview(sys.argv[2]))
