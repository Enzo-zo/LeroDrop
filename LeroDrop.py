#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""LeroDrop - Flagship Desktop Shell (PyWebView + Windows WebView2)."""

import ctypes
import json
import os
import sys
import threading
import webbrowser

if os.name == 'nt':
    try:
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(1)
            except Exception:
                ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass


def _dispatch_internal_worker():
    """Handle frozen & subprocess internal worker entrypoints before GUI imports."""
    if len(sys.argv) < 2:
        return False
    mode = sys.argv[1]
    if mode in ('--internal-ytdlp', '--internal-spotdl', '--internal-account-login'):
        try:
            if mode == '--internal-ytdlp':
                import yt_dlp
                sys.exit(yt_dlp.main(sys.argv[2:]) or 0)
            if mode == '--internal-account-login':
                from app_backend import _run_account_login_webview
                payload_path = sys.argv[2] if len(sys.argv) >= 3 else ''
                sys.exit(_run_account_login_webview(payload_path))
            import spotdl
            sys.argv = ['spotdl'] + sys.argv[2:]
            sys.exit(spotdl.console_entry_point() or 0)
        except SystemExit:
            raise
        except Exception as e:
            sys.stderr.write(f"Worker error ({mode}): {e}\n")
            sys.exit(1)
    return False


def _hex_to_colorref(hex_color):
    """Convert #RRGGBB hex color to Win32 COLORREF (0x00BBGGRR)."""
    h = hex_color.lstrip('#')
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return (b << 16) | (g << 8) | r


def apply_dwm_theme(window, effective_theme):
    """Synchronize Windows 11 native titlebar dark/light chrome, caption & border colors."""
    if os.name != 'nt' or window is None:
        return
    try:
        form = getattr(window, 'native', None)
        if form is None:
            return

        def _apply():
            try:
                hwnd = form.Handle.ToInt32()
                dwmapi = ctypes.windll.dwmapi
                is_dark = (effective_theme != 'light')
                use_dark = ctypes.c_int(1 if is_dark else 0)
                # DWMWA_USE_IMMERSIVE_DARK_MODE (20)
                dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(use_dark), ctypes.sizeof(use_dark))
                # DWMWA_CAPTION_COLOR (35), DWMWA_TEXT_COLOR (36), DWMWA_BORDER_COLOR (34)
                caption_color = ctypes.c_uint32(_hex_to_colorref('#090A0D' if is_dark else '#F3F4F6'))
                text_color = ctypes.c_uint32(_hex_to_colorref('#9CA3AF' if is_dark else '#525866'))
                border_color = ctypes.c_uint32(_hex_to_colorref('#1E2128' if is_dark else '#DCDFE6'))
                dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption_color), ctypes.sizeof(caption_color))
                dwmapi.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(text_color), ctypes.sizeof(text_color))
                dwmapi.DwmSetWindowAttribute(hwnd, 34, ctypes.byref(border_color), ctypes.sizeof(border_color))
            except Exception:
                pass

        try:
            from System import Func, Type
            form.Invoke(Func[Type](_apply))
        except Exception:
            _apply()
    except Exception:
        pass


class JsApi:
    """Bridge exposed to window.pywebview.api inside the Chromium WebView."""

    def __init__(self, service, window_ref):
        self._service = service
        self._window_ref = window_ref
        self._webview = None

    def _attach_webview(self, webview_mod, window):
        self._webview = webview_mod
        self._window_ref[0] = window

    def _get_window(self):
        return self._window_ref[0]

    # --- State & Settings ---
    def get_initial_state(self):
        return self._service.get_initial_state()

    def set_theme(self, mode):
        res = self._service.update_settings({'theme': mode})
        return {'settings': res, 'effective_theme': self._service.get_effective_theme()}

    def set_language(self, lang):
        res = self._service.update_settings({'language': lang})
        return {'settings': res}

    def update_settings(self, patch):
        res = self._service.update_settings(patch or {})
        return {'settings': res, 'effective_theme': self._service.get_effective_theme()}

    def set_sidebar_collapsed(self, collapsed):
        res = self._service.update_settings({'sidebar_collapsed': bool(collapsed)})
        return {'settings': res}

    # --- Downloads & Queue ---
    def inspect_input(self, raw_text):
        return self._service.inspect_input(raw_text)

    def enqueue_urls(self, raw_or_items):
        added = self._service.enqueue_urls(raw_or_items)
        return {'ok': True, 'count': len(added), 'tasks': added}

    def start_download(self, raw_input='', queued_only=False):
        return self._service.start_download(raw_input=raw_input, queued_only=queued_only)

    def stop_download(self):
        return {'ok': self._service.stop_download()}

    def fetch_formats(self, url):
        return self._service.fetch_formats(url)

    def delete_tasks(self, ids):
        return {'ok': self._service.delete_tasks(ids)}

    def clear_finished(self):
        return {'ok': self._service.clear_finished()}

    def clear_history(self):
        return {'ok': self._service.clear_history()}

    def redownload_task(self, task_id):
        with self._service._lock:
            rec = self._service.tasks_by_id.get(task_id)
            url = (rec.get('url') or '').strip() if rec else ''
        if not url:
            return {'ok': False, 'error': 'Missing URL'}
        return self._service.start_download(raw_input=url, queued_only=False)

    def open_task_file(self, task_id):
        return self._service.open_task_file(task_id)

    def reveal_task_folder(self, task_id):
        return self._service.reveal_task_folder(task_id)

    def copy_text(self, text):
        from app_backend import WinClipboard
        return {'ok': WinClipboard.set_text(text)}

    def read_clipboard(self):
        from app_backend import WinClipboard
        return {'text': WinClipboard.get_text()}

    def open_folder(self, kind='output'):
        from app_backend import open_directory_cross_platform
        self._service.ensure_valid_directories(log_on_fallback=True)
        if kind == 'music':
            target = (self._service.settings.get('music_output_dir') or '').strip() or self._service.settings.get('output_dir')
        elif kind == 'cookies':
            target = self._service.account_manager.ensure_cookies_dir()
        else:
            target = self._service.settings.get('output_dir')
        return {'ok': open_directory_cross_platform(target)}

    def open_external_url(self, url):
        target = (url or '').strip() if isinstance(url, str) else ''
        if not target.startswith(('https://', 'http://')):
            return {'ok': False}
        try:
            return {'ok': bool(webbrowser.open(target))}
        except Exception:
            return {'ok': False}

    def clear_logs(self):
        return {'ok': self._service.clear_logs()}

    def toggle_clipboard_monitor(self, enabled):
        res = self._service.update_settings({'clipboard_monitor': bool(enabled)})
        return {'settings': res}

    # --- Native File / Folder Pickers ---
    def pick_directory(self, kind='output'):
        win = self._get_window()
        wv = self._webview
        if not win or not wv:
            return {'ok': False, 'path': ''}
        cur = ''
        if kind == 'music':
            cur = self._service.settings.get('music_output_dir') or self._service.settings.get('output_dir') or ''
        elif kind == 'output':
            cur = self._service.settings.get('output_dir') or ''
        init_dir = cur if (cur and os.path.isdir(cur)) else self._service._default_downloads_dir()
        try:
            res = win.create_file_dialog(wv.FileDialog.FOLDER, directory=init_dir)
        except Exception:
            res = win.create_file_dialog(wv.FOLDER_DIALOG, directory=init_dir)
        if not res:
            return {'ok': False, 'path': ''}
        chosen = os.path.normpath(res[0] if isinstance(res, (list, tuple)) else str(res))
        if kind == 'output':
            self._service.update_settings({'output_dir': chosen})
            is_zh = self._service._lang() == 'zh'
            self._service.log_message(
                f"[设置] 默认下载目录已更新为：{chosen}" if is_zh else f"[Settings] Default download directory updated to: {chosen}",
                'info',
            )
        elif kind == 'music':
            self._service.update_settings({'music_output_dir': chosen})
            is_zh = self._service._lang() == 'zh'
            self._service.log_message(
                f"[设置] 音乐目录已更新为：{chosen}" if is_zh else f"[Settings] Music directory updated to: {chosen}",
                'info',
            )
        return {'ok': True, 'path': chosen}

    def pick_cookies_file(self):
        win = self._get_window()
        wv = self._webview
        if not win or not wv:
            return {'ok': False, 'path': ''}
        try:
            res = win.create_file_dialog(
                wv.FileDialog.OPEN,
                file_types=('Cookies (*.txt)', 'All files (*.*)'),
            )
        except Exception:
            res = win.create_file_dialog(wv.OPEN_DIALOG, file_types=('Cookies (*.txt)', 'All files (*.*)'))
        if not res:
            return {'ok': False, 'path': ''}
        chosen = os.path.normpath(res[0] if isinstance(res, (list, tuple)) else str(res))
        self._service.update_settings({'cookies_file': chosen})
        return {'ok': True, 'path': chosen}

    def pick_batch_txt_file(self):
        win = self._get_window()
        wv = self._webview
        if not win or not wv:
            return {'ok': False, 'text': ''}
        try:
            res = win.create_file_dialog(
                wv.FileDialog.OPEN,
                file_types=('Text files (*.txt)', 'All files (*.*)'),
            )
        except Exception:
            res = win.create_file_dialog(wv.OPEN_DIALOG, file_types=('Text files (*.txt)', 'All files (*.*)'))
        if not res:
            return {'ok': False, 'text': ''}
        path = res[0] if isinstance(res, (list, tuple)) else str(res)
        return self.read_text_file(path)

    def read_text_file(self, path):
        try:
            with open(path, 'r', encoding='utf-8', errors='replace') as f:
                return {'ok': True, 'text': f.read(), 'path': path}
        except Exception as e:
            return {'ok': False, 'text': '', 'error': str(e)}

    def pick_converter_files(self):
        win = self._get_window()
        wv = self._webview
        if not win or not wv:
            return {'ok': False, 'added': 0}
        try:
            res = win.create_file_dialog(
                wv.FileDialog.OPEN,
                allow_multiple=True,
                file_types=(
                    'Media files (*.mp4;*.mkv;*.avi;*.mov;*.flv;*.webm;*.mp3;*.m4a;*.flac;*.wav;*.ogg;*.opus;*.jpg;*.jpeg;*.png;*.webp;*.bmp)',
                    'All files (*.*)',
                ),
            )
        except Exception:
            res = win.create_file_dialog(wv.OPEN_DIALOG, allow_multiple=True)
        if not res:
            return {'ok': False, 'added': 0}
        added = self._service.converter.add_paths(list(res))
        return {'ok': True, 'added': added}

    def pick_converter_folder(self):
        win = self._get_window()
        wv = self._webview
        if not win or not wv:
            return {'ok': False, 'added': 0}
        try:
            res = win.create_file_dialog(wv.FileDialog.FOLDER)
        except Exception:
            res = win.create_file_dialog(wv.FOLDER_DIALOG)
        if not res:
            return {'ok': False, 'added': 0}
        folder = res[0] if isinstance(res, (list, tuple)) else str(res)
        added = self._service.converter.add_paths([folder])
        return {'ok': True, 'added': added}

    # --- Updater ---
    def check_ytdlp_update(self):
        return {'ok': self._service.check_version_async()}

    def perform_ytdlp_update(self):
        return self._service.perform_ytdlp_update(auto=False)

    def dismiss_update_prompt(self):
        return {'ok': self._service.dismiss_update_prompt()}

    # --- Converter ---
    def converter_add_paths(self, paths):
        added = self._service.converter.add_paths(paths or [])
        return {'ok': True, 'added': added}

    def converter_remove(self, ids):
        return {'ok': self._service.converter.remove_items(ids or [])}

    def converter_clear(self):
        return {'ok': self._service.converter.clear_all()}

    def converter_start(self, category, preset_index, same_dir=True, custom_dir=''):
        return self._service.converter.start(category, preset_index, same_dir=same_dir, custom_dir=custom_dir)

    def converter_stop(self):
        return {'ok': self._service.converter.stop()}

    def converter_open_folder(self, selected_id='', same_dir=True, custom_dir=''):
        return {'ok': self._service.converter.open_output_folder(selected_id, same_dir=same_dir, custom_dir=custom_dir)}

    # --- Accounts ---
    def get_accounts(self):
        return {'accounts': self._service.account_manager.get_platform_cards_state()}

    def account_preview_domain(self, login_url):
        norm = self._service.account_manager.normalize_login_url(login_url)
        dom = self._service.account_manager.extract_main_domain(norm or login_url)
        return {'domain': dom}

    def account_add_custom(self, name, login_url, domains_text=''):
        am = self._service.account_manager
        lang = self._service._lang()
        try:
            plat = am.add_custom_site(name, login_url, domains_text=domains_text)
        except ValueError as e:
            msg = str(e)
            if 'name' in msg.lower():
                msg = "请输入网站名称。" if lang == 'zh' else "Please enter a website name."
            else:
                msg = "请输入有效的登录网址（例如 https://x.com/login）。" if lang == 'zh' else "Please enter a valid login URL (e.g. https://x.com/login)."
            return {'ok': False, 'error': msg}

        dom_text = ', '.join(plat['url_domains'])
        self._service.log_message(
            f"已添加自定义网站：{plat['name_en']}（{dom_text}）" if lang == 'zh' else f"Added custom website: {plat['name_en']} ({dom_text})",
            'success',
        )

        def _on_favicon_ready(_pid):
            self._service._emit('accounts:sync', am.get_platform_cards_state())

        am.fetch_favicon_async(plat['id'], on_done=_on_favicon_ready)
        cards = am.get_platform_cards_state()
        self._service._emit('accounts:sync', cards)
        return {'ok': True, 'platform': plat['id'], 'accounts': cards}

    def account_delete_custom(self, platform_id):
        am = self._service.account_manager
        plat = am.get_platform(platform_id)
        if not plat or not plat.get('is_custom'):
            return {'ok': False}
        ok = am.delete_custom_site(platform_id)
        if ok:
            lang = self._service._lang()
            self._service.log_message(
                f"已删除自定义网站 {plat['name_en']} 并清理本地 Cookie。"
                if lang == 'zh' else
                f"Deleted custom website {plat['name_en']} and cleared local cookies.",
                'info',
            )
            cards = am.get_platform_cards_state()
            self._service._emit('accounts:sync', cards)
            return {'ok': True, 'accounts': cards}
        return {'ok': False}

    def account_logout(self, platform_id):
        am = self._service.account_manager
        plat = am.get_platform(platform_id)
        if not plat:
            return {'ok': False}
        am.logout(platform_id)
        lang = self._service._lang()
        pname = plat['name_zh'] if lang == 'zh' else plat['name_en']
        self._service.log_message(
            f"已退出 {pname} 账号并清除本地 Cookie。" if lang == 'zh' else f"Signed out of {pname} and cleared local cookies.",
            'info',
        )
        cards = am.get_platform_cards_state()
        self._service._emit('accounts:sync', cards)
        return {'ok': True, 'accounts': cards}

    def account_login(self, platform_id):
        am = self._service.account_manager
        lang = self._service._lang()
        plat = am.get_platform(platform_id)
        if not plat:
            return {'ok': False, 'error': 'Unknown platform'}
        if am.is_logging_in(platform_id):
            return {
                'ok': False,
                'error': "该账号的登录窗口已打开，请先完成登录或关闭现有窗口。"
                if lang == 'zh' else
                "A login window for this account is already open. Please finish or close it first.",
            }
        if not am.is_webview_available():
            return {
                'ok': False,
                'error': "未检测到内置浏览器组件 (pywebview)。" if lang == 'zh' else "Built-in browser component (pywebview) is not available.",
            }

        def _on_complete(res):
            cards = am.get_platform_cards_state()
            self._service._emit('accounts:sync', cards)
            pname = plat['name_zh'] if self._service._lang() == 'zh' else plat['name_en']
            cur_lang = self._service._lang()
            if res.get('saved'):
                self._service.log_message(
                    f"已成功登录 {pname} 并保存本地 Cookie。"
                    if cur_lang == 'zh' else
                    f"Signed in to {pname} and saved cookies.",
                    'success',
                )
            elif res.get('status') == 'error':
                self._service.log_message(
                    (f"打开登录窗口失败：\n{res.get('error', '')}" if cur_lang == 'zh' else f"Failed to open login window:\n{res.get('error', '')}"),
                    'error',
                )
            else:
                self._service.log_message(
                    f"已取消 {pname} 登录，未保存或修改本地 Cookie。"
                    if cur_lang == 'zh' else
                    f"Cancelled sign-in for {pname}. Local cookies were not modified.",
                    'info',
                )
            self._service._emit('accounts:login_result', {
                'platform_id': platform_id,
                'platform_name': pname,
                'saved': bool(res.get('saved')),
                'status': res.get('status', 'cancelled'),
                'count': int(res.get('count', 0)),
                'error': res.get('error', ''),
            })

        started = am.start_login_async(platform_id, lang=lang, on_complete=_on_complete)
        self._service._emit('accounts:sync', am.get_platform_cards_state())
        return {'ok': bool(started)}


def main():
    import multiprocessing
    multiprocessing.freeze_support()
    if _dispatch_internal_worker():
        return

    smoke_test = '--smoke-test' in sys.argv

    try:
        import tempfile
        import shutil
        import webview
        from webview.dom import DOMEventHandler
        import app_backend
        from app_backend import (
            APP_NAME,
            APP_VERSION,
            DownloadService,
            UI_CACHE_DIR,
            UI_DIR,
            get_app_icon_path,
        )
    except Exception as e:
        sys.stderr.write(f"Failed to load LeroDrop runtime: {e}\n")
        sys.exit(1)

    cache_dir = tempfile.mkdtemp(prefix='lerodrop_smoke_') if smoke_test else UI_CACHE_DIR
    os.makedirs(cache_dir, exist_ok=True)
    if smoke_test:
        # Isolate user's live settings/history files (including legacy paths) during smoke testing
        smoke_settings = os.path.join(cache_dir, 'settings.json')
        smoke_history = os.path.join(cache_dir, 'history.json')
        src_settings = (
            app_backend.SETTINGS_FILE
            if os.path.isfile(app_backend.SETTINGS_FILE)
            else app_backend._LEGACY_SETTINGS_FILE
        )
        src_history = (
            app_backend.HISTORY_FILE
            if os.path.isfile(app_backend.HISTORY_FILE)
            else app_backend._LEGACY_HISTORY_FILE
        )
        if os.path.isfile(src_settings):
            shutil.copy2(src_settings, smoke_settings)
        if os.path.isfile(src_history):
            shutil.copy2(src_history, smoke_history)
        app_backend.SETTINGS_FILE = smoke_settings
        app_backend.HISTORY_FILE = smoke_history
        app_backend._LEGACY_SETTINGS_FILE = os.path.join(cache_dir, 'legacy_settings_unused.json')
        app_backend._LEGACY_HISTORY_FILE = os.path.join(cache_dir, 'legacy_history_unused.json')

    win_ref = [None]
    js_ready = threading.Event()
    event_lock = threading.Lock()
    pending_events = []

    def push_event(event_name, payload):
        msg = json.dumps({'event': event_name, 'payload': payload}, ensure_ascii=False)
        win = win_ref[0]
        if not js_ready.is_set() or win is None:
            with event_lock:
                if len(pending_events) < 250:
                    pending_events.append(msg)
            return
        try:
            win.evaluate_js(f"window.__onBackendEvent && window.__onBackendEvent({msg})")
        except Exception:
            pass

    def on_ui_callback(kind, value):
        if kind == 'theme' and win_ref[0] is not None:
            apply_dwm_theme(win_ref[0], value)

    service = DownloadService(event_cb=push_event, ui_callback=on_ui_callback)
    api = JsApi(service, win_ref)

    effective_theme = service.get_effective_theme()
    initial_bg = '#101114' if effective_theme == 'dark' else '#FFFFFF'
    index_path = os.path.join(UI_DIR, 'index.html')
    icon_path = get_app_icon_path()

    window = webview.create_window(
        APP_NAME,
        url=index_path,
        js_api=api,
        width=1240,
        height=780,
        min_size=(920, 600),
        background_color=initial_bg,
        text_select=True,
        resizable=True,
        hidden=smoke_test,
    )
    api._attach_webview(webview, window)

    def _on_file_drop(e):
        try:
            files = (e or {}).get('dataTransfer', {}).get('files', [])
            paths = [f.get('pywebviewFullPath') for f in files if isinstance(f, dict) and f.get('pywebviewFullPath')]
            if paths:
                push_event('files:dropped', {'paths': paths})
        except Exception:
            pass

    def _on_ready(win):
        win.events.loaded.wait(15)
        apply_dwm_theme(win, service.get_effective_theme())
        try:
            win.dom.document.events.drop += DOMEventHandler(_on_file_drop, False, False)
        except Exception:
            pass

        js_ready.set()
        with event_lock:
            queued = list(pending_events)
            pending_events.clear()
        for msg in queued:
            try:
                win.evaluate_js(f"window.__onBackendEvent && window.__onBackendEvent({msg})")
            except Exception:
                pass

        if smoke_test:
            smoke_failed = False
            try:
                import time
                deadline = time.monotonic() + 4.0
                hydrated = False
                while time.monotonic() < deadline:
                    if win.evaluate_js("Boolean(window.__lerodropHydrated)") is True:
                        hydrated = True
                        break
                    time.sleep(0.1)

                res_json = win.evaluate_js(
                    "(() => {"
                    "const shell = document.getElementById('appShell');"
                    "const before = shell.classList.contains('sidebar-collapsed');"
                    "document.getElementById('btnToggleRail').click();"
                    "const after = shell.classList.contains('sidebar-collapsed');"
                    "const brandTitle = (document.getElementById('brandTitle')?.textContent || '').trim();"
                    "const brandSubtitle = (document.getElementById('brandSubtitle')?.textContent || '').trim();"
                    "document.getElementById('navSettings').click();"
                    "const engTab = document.querySelector('[data-stab=\"engine\"]');"
                    "if (engTab) engTab.click();"
                    "const aboutText = document.getElementById('settingsBody')?.innerText || '';"
                    "const hasAboutBrand = aboutText.includes('LeroDrop V2.00') && aboutText.includes('Crafted by koulero') && aboutText.includes('github.com/Enzo-zo/LeroDrop') && aboutText.includes('yt-dlp Core');"
                    "const legacyLbl = ['YT-DLP', 'Manager'].join(' ');"
                    "const noOldBrand = !aboutText.includes(legacyLbl) && !aboutText.toLowerCase().includes('made by');"
                    "document.getElementById('navDownloads').click();"
                    "const noMockLeak = !document.body.innerText.includes('Apple Design Awards 2026');"
                    "return JSON.stringify({"
                    "hasApi: Boolean(window.pywebview && window.pywebview.api),"
                    "hydrated: Boolean(window.__lerodropHydrated),"
                    "windowTitle: document.title,"
                    "brandTitle,"
                    "brandSubtitle,"
                    "hasAboutBrand,"
                    "noOldBrand,"
                    "navCount: document.querySelectorAll('.nav-item').length,"
                    "accountsCount: document.querySelectorAll('#accountsGrid .account-card:not(.add-card)').length,"
                    "theme: document.documentElement.getAttribute('data-theme'),"
                    "lang: document.documentElement.getAttribute('data-lang'),"
                    "noMockLeak,"
                    "singleToggleOk: before !== after"
                    "});"
                    "})()"
                )
                apply_dwm_theme(win, 'light')
                apply_dwm_theme(win, 'dark')
                parsed = json.loads(res_json)
                ok = bool(
                    hydrated
                    and parsed.get('hasApi')
                    and parsed.get('hydrated')
                    and parsed.get('brandTitle') == 'LeroDrop'
                    and parsed.get('brandSubtitle') == 'v2.00'
                    and parsed.get('hasAboutBrand')
                    and parsed.get('noOldBrand')
                    and parsed.get('navCount') == 7
                    and parsed.get('accountsCount', 0) >= 12
                    and parsed.get('noMockLeak')
                    and parsed.get('singleToggleOk')
                )
                if not ok:
                    smoke_failed = True
                    print("SMOKE_ERR:" + str(res_json), flush=True)
                else:
                    print("SMOKE_OK:" + str(res_json), flush=True)
            except Exception as ex:
                smoke_failed = True
                print("SMOKE_ERR:" + str(ex), flush=True)
            finally:
                try:
                    win.destroy()
                except Exception:
                    pass
                try:
                    shutil.rmtree(cache_dir, ignore_errors=True)
                except Exception:
                    pass
                if smoke_failed:
                    os._exit(1)
            return

        service.start_background_services()

    webview.start(
        _on_ready,
        window,
        gui='edgechromium' if os.name == 'nt' else None,
        http_server=True,
        private_mode=False,
        storage_path=cache_dir,
        icon=icon_path,
    )


if __name__ == '__main__':
    main()
