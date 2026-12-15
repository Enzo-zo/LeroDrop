/* LeroDrop Flagship UI Controller */

(() => {
  'use strict';

  const isPreview = new URLSearchParams(window.location.search).get('preview') === '1';

  const state = {
    appVersion: 'V2.00',
    githubRepoUrl: 'https://github.com/Enzo-zo/LeroDrop',
    view: 'downloads',
    settingsTab: 'general',
    filter: 'all',
    consoleOpen: false,
    running: false,
    globalProgress: 0,
    statusText: 'Ready',
    statusLevel: 'success',
    settings: {
      language: 'zh',
      theme: 'dark',
      sidebar_collapsed: false,
      output_dir: 'C:\\Users\\zuozu\\Downloads',
      music_output_dir: '',
      cookie_source: 'none',
      cookies_file: '',
      naming_mode: 'title',
      video_quality: 'auto',
      audio_format: 'mp3',
      audio_quality: '0',
      threads: '4',
      overwrite: 'skip',
      proxy: '',
      user_agent: '',
      rate_limit: '',
      retries: '10',
      use_aria2c: true,
      merge_mp4: true,
      extract_audio: false,
      keep_video: false,
      write_subs: false,
      write_auto_subs: false,
      write_info_json: false,
      write_thumbnail: false,
      embed_subs: false,
      embed_thumbnail: false,
      add_metadata: false,
      no_playlist: false,
      playlist_start: '',
      playlist_end: '',
      sponsorblock: false,
      split_chapters: false,
      download_lyrics: true,
      clipboard_monitor: false,
    },
    effectiveTheme: 'dark',
    tasks: [],
    selectedTaskIds: new Set(),
    lastSelectedTaskId: null,
    logs: [],
    versionInfo: {
      status: 'up_to_date',
      current: '2026.12.12',
      latest: '2026.12.12',
      has_update: false,
      updating: false,
      method: 'portable binary',
      text: '2026.12.12 (Latest)',
    },
    deps: { ytdlp: true, ffmpeg: true, spotdl: true, aria2c: true },
    accounts: [],
    converter: {
      running: false,
      progress: 0,
      status_text: '',
      items: [],
      category: 'video',
      presetIndex: 0,
      sameDir: true,
      customDir: '',
      selectedIds: new Set(),
    },
    options: {
      video_quality: [
        { code: 'auto', en: 'Auto Best Quality (Recommended)', zh: '自动最高画质（推荐）' },
        { code: '2160p', en: '4K Ultra HD (2160P)', zh: '4K 超清 (2160P)' },
        { code: '1440p', en: '2K QHD (1440P)', zh: '2K 高清 (1440P)' },
        { code: '1080p', en: '1080P Full HD', zh: '1080P 高清' },
        { code: '720p', en: '720P HD', zh: '720P 标清' },
        { code: '480p', en: '480P SD', zh: '480P 流畅' },
        { code: 'worst', en: 'Smallest Size (Data Saver)', zh: '最小体积（省流量）' },
      ],
      audio_format: [
        { code: 'raw_m4a', en: 'Original Audio (m4a/opus Lossless Remux)', zh: '原声直出 (m4a/opus 无损封装)' },
        { code: 'mp3', en: 'mp3', zh: 'mp3' },
        { code: 'm4a', en: 'm4a', zh: 'm4a' },
        { code: 'opus', en: 'opus', zh: 'opus' },
        { code: 'flac', en: 'flac', zh: 'flac' },
      ],
      audio_quality: [
        { code: '0', en: 'Best Audio (Lossless/Original, Recommended)', zh: '最高音质（原始/无损级，推荐）' },
        { code: '5', en: 'Standard Audio (Balanced Size)', zh: '标准音质（体积适中）' },
        { code: '9', en: 'Data Saver (Smaller Size)', zh: '省流量模式（较小体积）' },
      ],
      naming_mode: [
        { code: 'title', en: 'Original Video / Song Title (Recommended)', zh: '使用原视频/歌曲标题（推荐）' },
        { code: 'index', en: 'Auto Numbered (video* / media*)', zh: '自动序号命名（video* / media*）' },
      ],
      overwrite: [
        { code: 'skip', en: 'Skip Existing (Recommended)', zh: '跳过已存在（推荐）' },
        { code: 'force', en: 'Overwrite Existing File', zh: '覆盖原文件' },
      ],
      cookie_source: [
        { code: 'none', en: 'None (Default)', zh: '不使用（默认）' },
        { code: 'file', en: 'Import Cookies File (.txt) manually', zh: '手动导入 Cookies 文件 (.txt)' },
        { code: 'firefox', en: 'Auto-read Firefox login', zh: '自动读取 Firefox 登录状态' },
      ],
      converter_categories: [
        { key: 'video', en: 'Video Conversion', zh: '视频转换' },
        { key: 'audio', en: 'Audio Extract & Convert', zh: '音频提取与转换' },
        { key: 'image', en: 'Image Conversion', zh: '图片格式转换' },
      ],
      converter_presets: {
        video: [
          { index: 0, en: 'MP4 (Universal HD H.264, Phone / Editor Compatible)', zh: 'MP4（通用高清 H.264，兼容手机/微信/剪映）', ext: '.mp4' },
          { index: 1, en: 'MP4 (Lossless Fast Remux, No Re-encode)', zh: 'MP4（无损极速换壳，不重新编码，1秒完成）', ext: '.mp4' },
        ],
        audio: [
          { index: 0, en: 'MP3 (320kbps Best Quality, Universal)', zh: 'MP3（320kbps 最高音质，通用兼容）', ext: '.mp3' },
          { index: 1, en: 'FLAC (Lossless Audio)', zh: 'FLAC（无损音质）', ext: '.flac' },
        ],
        image: [
          { index: 0, en: 'JPG (High Quality, Auto White Background for Transparency)', zh: 'JPG（高画质，体积小，自动将透明背景填充为纯白底）', ext: '.jpg' },
          { index: 1, en: 'ICO (Windows Icon, Auto Crop & Scale to 256x256)', zh: 'ICO（Windows 软件图标，自动缩放并居中裁剪为 256x256 正方形）', ext: '.ico' },
        ],
      },
    },
    inputInspect: { count: 0, engine: 'auto', platform_id: '', platform_name_zh: '', platform_name_en: '', cookie_mode: 'none' },
  };

  function lang() {
    return state.settings.language === 'en' ? 'en' : 'zh';
  }

  function t(key, ...args) {
    const dict = window.I18N[lang()] || window.I18N.zh;
    let s = dict[key] !== undefined ? dict[key] : (window.I18N.en[key] || key);
    for (const a of args) {
      s = s.replace('{}', String(a));
    }
    return s;
  }

  function escHtml(s) {
    return String(s ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  function hasBridge() {
    return Boolean(window.pywebview && window.pywebview.api);
  }

  async function apiCall(method, ...args) {
    if (hasBridge() && typeof window.pywebview.api[method] === 'function') {
      return await window.pywebview.api[method](...args);
    }
    if (isPreview) return mockApiCall(method, ...args);
    return null;
  }

  // ------------------------------------------------------------------ Mock Demo Harness (?preview=1)
  function createMockData(emptyMode = false) {
    const mockAccounts = [
      { id: 'bilibili', storage_key: 'bilibili', name_zh: 'Bilibili', name_en: 'Bilibili', login_url: 'https://passport.bilibili.com/login', url_domains: ['bilibili.com', 'b23.tv', 'bili2233.cn'], accent: '#fb7299', is_custom: false, logged_in: true, logging_in: false, cookie_count: 18, shared_ids: ['bilibili'], favicon_data_uri: '' },
      { id: 'youtube', storage_key: 'youtube', name_zh: 'YouTube', name_en: 'YouTube', login_url: 'https://accounts.google.com/ServiceLogin?service=youtube', url_domains: ['youtube.com', 'youtu.be', 'youtube-nocookie.com'], accent: '#ff0000', is_custom: false, logged_in: true, logging_in: false, cookie_count: 24, shared_ids: ['youtube', 'youtube_music'], favicon_data_uri: '' },
      { id: 'youtube_music', storage_key: 'youtube', name_zh: 'YouTube Music', name_en: 'YouTube Music', login_url: 'https://music.youtube.com/', url_domains: ['music.youtube.com'], accent: '#ff0033', is_custom: false, logged_in: true, logging_in: false, cookie_count: 24, shared_ids: ['youtube', 'youtube_music'], favicon_data_uri: '' },
      { id: 'tiktok', storage_key: 'tiktok', name_zh: 'TikTok', name_en: 'TikTok', login_url: 'https://www.tiktok.com/login', url_domains: ['tiktok.com', 'vm.tiktok.com', 'vt.tiktok.com'], accent: '#fe2c55', is_custom: false, logged_in: false, logging_in: false, cookie_count: 0, shared_ids: ['tiktok'], favicon_data_uri: '' },
      { id: 'x', storage_key: 'x', name_zh: 'X (Twitter)', name_en: 'X (Twitter)', login_url: 'https://x.com/i/flow/login', url_domains: ['x.com', 'twitter.com'], accent: '#1d9bf0', is_custom: false, logged_in: true, logging_in: false, cookie_count: 11, shared_ids: ['x'], favicon_data_uri: '' },
      { id: 'instagram', storage_key: 'instagram', name_zh: 'Instagram', name_en: 'Instagram', login_url: 'https://www.instagram.com/accounts/login/', url_domains: ['instagram.com'], accent: '#e1306c', is_custom: false, logged_in: true, logging_in: false, cookie_count: 9, shared_ids: ['instagram'], favicon_data_uri: '' },
      { id: 'douyin', storage_key: 'douyin', name_zh: '抖音', name_en: 'Douyin', login_url: 'https://www.douyin.com/', url_domains: ['douyin.com', 'iesdouyin.com'], accent: '#fe2c55', is_custom: false, logged_in: true, logging_in: false, cookie_count: 14, shared_ids: ['douyin'], favicon_data_uri: '' },
      { id: 'soundcloud', storage_key: 'soundcloud', name_zh: 'SoundCloud', name_en: 'SoundCloud', login_url: 'https://soundcloud.com/signin', url_domains: ['soundcloud.com'], accent: '#ff5500', is_custom: false, logged_in: false, logging_in: false, cookie_count: 0, shared_ids: ['soundcloud'], favicon_data_uri: '' },
      { id: 'twitch', storage_key: 'twitch', name_zh: 'Twitch', name_en: 'Twitch', login_url: 'https://www.twitch.tv/login', url_domains: ['twitch.tv'], accent: '#9146ff', is_custom: false, logged_in: false, logging_in: false, cookie_count: 0, shared_ids: ['twitch'], favicon_data_uri: '' },
      { id: 'patreon', storage_key: 'patreon', name_zh: 'Patreon', name_en: 'Patreon', login_url: 'https://www.patreon.com/login', url_domains: ['patreon.com'], accent: '#ff424d', is_custom: false, logged_in: false, logging_in: false, cookie_count: 0, shared_ids: ['patreon'], favicon_data_uri: '' },
      { id: 'bandcamp', storage_key: 'bandcamp', name_zh: 'Bandcamp', name_en: 'Bandcamp', login_url: 'https://bandcamp.com/login', url_domains: ['bandcamp.com'], accent: '#1da0c3', is_custom: false, logged_in: true, logging_in: false, cookie_count: 5, shared_ids: ['bandcamp'], favicon_data_uri: '' },
      { id: 'iwara', storage_key: 'iwara', name_zh: 'Iwara', name_en: 'Iwara', login_url: 'https://www.iwara.tv/login', url_domains: ['iwara.tv', 'ecchi.iwara.tv'], accent: '#009688', is_custom: false, logged_in: false, logging_in: false, cookie_count: 0, shared_ids: ['iwara'], favicon_data_uri: '' },
      { id: 'custom_vimeo_com', storage_key: 'custom_vimeo_com', name_zh: 'Vimeo', name_en: 'Vimeo', login_url: 'https://vimeo.com/log_in', url_domains: ['vimeo.com', 'player.vimeo.com'], accent: '#4f46e5', is_custom: true, logged_in: true, logging_in: false, cookie_count: 7, shared_ids: ['custom_vimeo_com'], favicon_data_uri: '' },
    ];

    const mockTasks = emptyMode ? [] : [
      {
        id: 't_1', name: '【4K 60fps】Linear & Raycast 桌面端美学与交互体系解析.mp4',
        url: 'https://www.bilibili.com/video/BV1xx411c7mD', output_dir: 'C:\\Users\\zuozu\\Downloads',
        filepath: '', size: '412.8 MiB', eta: '00:14', speed: '16.4 MiB/s', pct: 68.4,
        state: 'running', stage: 'downloading', kind: 'video', engine: 'ytdlp', platform_id: 'bilibili',
        cookie_source: 'account', resolution_desc: '', done: false, date: '2026/12/15 18:19',
      },
      {
        id: 't_2', name: 'Apple Design Awards 2026 - Spatial Craft Showcase.mp4',
        url: 'https://www.youtube.com/watch?v=dQw4w9WgXcQ', output_dir: 'C:\\Users\\zuozu\\Downloads',
        filepath: '', size: '248.0 MiB', eta: '--', speed: '--', pct: 100.0,
        state: 'running', stage: 'merging', kind: 'video', engine: 'ytdlp', platform_id: 'youtube',
        cookie_source: 'account', resolution_desc: '', done: false, date: '2026/12/15 18:18',
      },
      {
        id: 't_3', name: 'Fred again.. - adore u (Lossless Original Remux).m4a',
        url: 'https://music.youtube.com/watch?v=99887766', output_dir: 'C:\\Users\\zuozu\\Music',
        filepath: 'C:\\Users\\zuozu\\Music\\Fred again.. - adore u.m4a', size: '9.6 MiB', eta: '--', speed: '--', pct: 100.0,
        state: 'complete', stage: 'complete', kind: 'music', engine: 'ytdlp_audio', platform_id: 'youtube_music',
        cookie_source: 'account', resolution_desc: '', done: true, date: '2026/12/15 18:15',
      },
      {
        id: 't_4', name: 'Daft Punk - Instant Crush',
        url: 'https://open.spotify.com/track/2cGxRwrMyEAp8dEbuZaVv6', output_dir: 'C:\\Users\\zuozu\\Music',
        filepath: '', size: '--', eta: '--', speed: '--', pct: 0.0,
        state: 'queued', stage: 'queued', kind: 'music', engine: 'spotdl', platform_id: '',
        cookie_source: '', resolution_desc: '', done: false, date: '2026/12/15 18:14',
      },
      {
        id: 't_5', name: 'https://www.tiktok.com/@creator/video/7409123456',
        url: 'https://www.tiktok.com/@creator/video/7409123456', output_dir: 'C:\\Users\\zuozu\\Downloads',
        filepath: '', size: '--', eta: '--', speed: '--', pct: 0.0,
        state: 'error', stage: 'error', kind: 'video', engine: 'ytdlp', platform_id: 'tiktok',
        cookie_source: '', resolution_desc: '', done: false, date: '2026/12/15 18:10',
      },
      {
        id: 't_6', name: 'Instagram Reel - Architectural Minimalism.mp4',
        url: 'https://www.instagram.com/reel/C8xYz90AbCd/', output_dir: 'C:\\Users\\zuozu\\Downloads',
        filepath: 'C:\\Users\\zuozu\\Downloads\\Instagram Reel.mp4', size: '18.4 MiB', eta: '--', speed: '--', pct: 100.0,
        state: 'complete', stage: 'complete', kind: 'video', engine: 'ytdlp', platform_id: 'instagram',
        cookie_source: 'account', resolution_desc: '', done: true, date: '2026/12/15 18:08',
      },
    ];

    const mockConv = emptyMode ? [] : [
      { id: 'cv_1', path: 'C:\\Downloads\\raw_capture.mkv', name: 'raw_capture.mkv', ext: 'MKV', size_bytes: 184231920, size_str: '175.7 MB', status_code: 'done', status_text: '', out_name: 'raw_capture_converted.mp4', tag: 'done', out_path: 'C:\\Downloads\\raw_capture_converted.mp4' },
      { id: 'cv_2', path: 'C:\\Downloads\\podcast_master.wav', name: 'podcast_master.wav', ext: 'WAV', size_bytes: 64231920, size_str: '61.3 MB', status_code: 'waiting', status_text: '', out_name: '', tag: '', out_path: '' },
    ];

    const mockLogs = [
      { ts: '18:15:02', text: '[就绪] LeroDrop 已启动，正在后台检测依赖组件...', level: 'info' },
      { ts: '18:15:03', text: '[状态] 组件检测结果：YT-DLP / FFmpeg / SpotDL / Aria2c 已就绪', level: 'success' },
      { ts: '18:18:10', text: '[账号] 已自动挂载 Bilibili 已保存的登录 Cookie', level: 'info' },
      { ts: '18:19:01', text: '下载完成：实际画质 3840x2160 (4K 60帧)', level: 'success' },
    ];

    return { mockAccounts, mockTasks, mockConv, mockLogs };
  }

  async function mockApiCall(method, ...args) {
    if (method === 'set_theme') {
      state.settings.theme = args[0];
      state.effectiveTheme = args[0] === 'light' ? 'light' : 'dark';
      return { settings: state.settings, effective_theme: state.effectiveTheme };
    }
    if (method === 'set_language') {
      state.settings.language = args[0];
      return { settings: state.settings };
    }
    if (method === 'open_external_url') {
      return { ok: true };
    }
    if (method === 'update_settings') {
      Object.assign(state.settings, args[0] || {});
      return { settings: state.settings, effective_theme: state.effectiveTheme };
    }
    if (method === 'set_sidebar_collapsed') {
      state.settings.sidebar_collapsed = Boolean(args[0]);
      return { settings: state.settings };
    }
    if (method === 'inspect_input') {
      const s = String(args[0] || '').trim().toLowerCase();
      if (!s) return { count: 0, engine: 'auto', platform_id: '', platform_name_zh: '', platform_name_en: '', cookie_mode: 'none' };
      const engine = s.includes('spotify') ? 'spotdl' : (s.includes('music.youtube') ? 'ytdlp_audio' : (s.startsWith('http') ? 'ytdlp' : 'spotdl'));
      const matched = state.accounts.find((a) => (a.url_domains || []).some((d) => s.includes(d)));
      return {
        count: 1,
        engine,
        platform_id: matched ? matched.id : '',
        platform_name_zh: matched ? matched.name_zh : '',
        platform_name_en: matched ? matched.name_en : '',
        cookie_mode: matched && matched.logged_in ? 'account' : 'none',
      };
    }
    if (method === 'enqueue_urls') {
      const raw = args[0];
      const items = Array.isArray(raw) ? raw : String(raw || '').split('\n').map((x) => x.trim()).filter(Boolean);
      const added = items.map((u, idx) => ({
        id: `t_mock_${Date.now()}_${idx}`,
        name: u, url: u, output_dir: state.settings.output_dir, filepath: '',
        size: '--', eta: '--', speed: '--', pct: 0, state: 'queued', stage: 'queued',
        kind: u.includes('music.youtube') || u.includes('spotify') ? 'music' : 'video',
        engine: 'ytdlp', platform_id: '', cookie_source: '', done: false, date: '2026/12/15 18:22',
      }));
      state.tasks = [...added, ...state.tasks];
      return { ok: true, count: added.length, tasks: added };
    }
    if (method === 'delete_tasks') {
      const ids = new Set(args[0] || []);
      state.tasks = state.tasks.filter((x) => !ids.has(x.id));
      return { ok: true };
    }
    if (method === 'clear_finished') {
      state.tasks = state.tasks.filter((x) => !x.done);
      return { ok: true };
    }
    if (method === 'clear_logs') {
      state.logs = [];
      return { ok: true };
    }
    if (method === 'account_preview_domain') {
      const m = String(args[0] || '').replace(/^https?:\/\//i, '').split('/')[0].replace(/^www\./i, '');
      return { domain: m.includes('.') ? m : '' };
    }
    if (method === 'account_add_custom') {
      const [name, url, doms] = args;
      if (!name) return { ok: false, error: t('fieldSiteName') };
      if (!url || !url.includes('.')) return { ok: false, error: t('fieldLoginUrl') };
      const cleanDoms = doms ? doms.split(/[,，\s]+/).filter(Boolean) : [url.replace(/^https?:\/\//i, '').split('/')[0].replace(/^www\./i, '')];
      const card = {
        id: 'custom_' + Date.now(), storage_key: 'custom_' + Date.now(),
        name_zh: name, name_en: name, login_url: url, url_domains: cleanDoms,
        accent: '#0891b2', is_custom: true, logged_in: false, logging_in: false,
        cookie_count: 0, shared_ids: [], favicon_data_uri: '',
      };
      state.accounts.push(card);
      return { ok: true, accounts: state.accounts };
    }
    if (method === 'account_logout') {
      const plat = state.accounts.find((a) => a.id === args[0]);
      if (plat) {
        const key = plat.storage_key;
        state.accounts.forEach((a) => { if (a.storage_key === key) { a.logged_in = false; a.cookie_count = 0; } });
      }
      return { ok: true, accounts: state.accounts };
    }
    if (method === 'account_delete_custom') {
      state.accounts = state.accounts.filter((a) => a.id !== args[0]);
      return { ok: true, accounts: state.accounts };
    }
    if (method === 'toggle_clipboard_monitor') {
      state.settings.clipboard_monitor = Boolean(args[0]);
      return { settings: state.settings };
    }
    return { ok: true };
  }

  // Expose preview switcher for visual inspection
  window.__setPreviewState = function (opts = {}) {
    if (typeof opts.empty === 'boolean') {
      const d = createMockData(opts.empty);
      state.tasks = d.mockTasks;
      state.converter.items = d.mockConv;
      state.accounts = d.mockAccounts;
      state.logs = d.mockLogs;
    }
    if (opts.theme) {
      state.settings.theme = opts.theme;
      state.effectiveTheme = opts.theme === 'light' ? 'light' : 'dark';
    }
    if (opts.lang) {
      state.settings.language = opts.lang;
    }
    if (opts.view) {
      state.view = opts.view;
    }
    if (opts.settingsTab) {
      state.settingsTab = opts.settingsTab;
    }
    if (typeof opts.consoleOpen === 'boolean') {
      state.consoleOpen = opts.consoleOpen;
    }
    if (typeof opts.sidebarCollapsed === 'boolean') {
      state.settings.sidebar_collapsed = opts.sidebarCollapsed;
    }
    renderAll();
  };

  // ------------------------------------------------------------------ DOM Helpers & Toast
  const $ = (id) => document.getElementById(id);

  function showToast(msg, level = 'info') {
    const stack = $('toastStack');
    const el = document.createElement('div');
    el.className = `toast-item ${level}`;
    el.textContent = msg;
    stack.appendChild(el);
    setTimeout(() => {
      el.style.opacity = '0';
      el.style.transform = 'translateY(6px)';
      el.style.transition = 'all 180ms ease';
      setTimeout(() => el.remove(), 200);
    }, 3200);
  }

  function hydrateIcons() {
    document.querySelectorAll('[data-icon]').forEach((el) => {
      const k = el.getAttribute('data-icon');
      if (window.ICONS[k]) el.innerHTML = window.ICONS[k];
    });
    $('btnToggleRail').innerHTML = window.ICONS.sidebar;
    $('btnPasteUrl').innerHTML = window.ICONS.clipboard;
    $('btnCloseConsole').innerHTML = window.ICONS.close;
    document.querySelector('[data-theme-val="dark"]').innerHTML = window.ICONS.moon;
    document.querySelector('[data-theme-val="light"]').innerHTML = window.ICONS.sun;
    document.querySelector('[data-theme-val="system"]').innerHTML = window.ICONS.monitor;
  }

  // ------------------------------------------------------------------ Render Functions
  function applyThemeAndLangAttrs() {
    document.documentElement.setAttribute('data-theme', state.effectiveTheme || 'dark');
    document.documentElement.setAttribute('data-lang', lang());
    $('appShell').classList.toggle('sidebar-collapsed', Boolean(state.settings.sidebar_collapsed));

    document.querySelectorAll('[data-theme-val]').forEach((b) => {
      b.classList.toggle('active', b.getAttribute('data-theme-val') === state.settings.theme);
    });
    document.querySelectorAll('[data-lang-val]').forEach((b) => {
      b.classList.toggle('active', b.getAttribute('data-lang-val') === lang());
    });
    $('brandTitle').textContent = t('appName');
    const sub = $('brandSubtitle');
    if (sub) sub.textContent = (state.appVersion || 'V2.00').toLowerCase();
    document.querySelectorAll('.nav-item').forEach((btn) => {
      const lbl = btn.querySelector('.nav-label');
      if (lbl) {
        const txt = lbl.textContent.trim();
        btn.setAttribute('aria-label', txt);
        if (state.settings.sidebar_collapsed) btn.setAttribute('title', txt);
        else if (btn.id !== 'btnQuickPalette') btn.removeAttribute('title');
      }
    });
  }

  function applyStaticI18n() {
    document.querySelectorAll('[data-i18n]').forEach((el) => {
      const key = el.getAttribute('data-i18n');
      el.textContent = t(key);
    });
    document.querySelectorAll('[data-i18n-ph]').forEach((el) => {
      const key = el.getAttribute('data-i18n-ph');
      el.setAttribute('placeholder', t(key));
    });
  }

  function renderSidebarState() {
    document.querySelectorAll('.nav-item[data-view]').forEach((b) => {
      b.classList.toggle('active', b.getAttribute('data-view') === state.view);
    });
    document.querySelectorAll('.view-container').forEach((v) => {
      v.classList.toggle('active', v.id === `view-${state.view}`);
    });

    const activeOrQueued = state.tasks.filter((x) => !x.done).length;
    $('badgeDownloads').textContent = String(state.tasks.length);
    const convCnt = state.converter.items.length;
    $('badgeConverter').textContent = String(convCnt);
    $('badgeConverter').style.display = convCnt > 0 ? '' : 'none';

    const signedCount = state.accounts.filter((a) => a.logged_in).length;
    $('badgeAccounts').textContent = String(signedCount);

    const clipBtn = $('btnClipMonitor');
    const clipOn = Boolean(state.settings.clipboard_monitor);
    clipBtn.classList.toggle('armed', clipOn);
    const clipTxt = clipOn ? t('clipboardMonitorOn') : t('clipboardMonitorOff');
    $('clipMonitorText').textContent = clipTxt;
    clipBtn.setAttribute('title', clipTxt);
    clipBtn.setAttribute('aria-label', clipTxt);

    const v = state.versionInfo;
    const vBtn = $('btnVersionPill');
    vBtn.classList.toggle('has-update', Boolean(v.has_update));
    let verTxt = 'yt-dlp';
    if (v.updating) {
      verTxt = t('updatingEngine');
    } else if (v.status === 'checking') {
      verTxt = t('checkingVersion');
    } else if (v.has_update) {
      verTxt = `yt-dlp ${v.latest || ''} · ${t('updateAvailable')}`;
    } else if (v.current) {
      verTxt = `yt-dlp ${v.current}`;
    }
    $('versionPillText').textContent = verTxt;
    vBtn.setAttribute('title', verTxt);
    vBtn.setAttribute('aria-label', verTxt);
  }

  function renderCaptureBar() {
    const primaryBtn = $('btnPrimaryDownload');
    if (state.running) {
      primaryBtn.className = 'btn btn-danger';
      primaryBtn.innerHTML = `${window.ICONS.stop}<span>${escHtml(t('btnStop'))}</span>`;
    } else {
      primaryBtn.className = 'btn btn-primary';
      primaryBtn.innerHTML = `${window.ICONS.download}<span>${escHtml(t('btnDownload'))}</span>`;
    }

    $('btnBatchAdd').innerHTML = `${window.ICONS.plus}<span class="btn-compact-label">${escHtml(t('btnBatch'))}</span>`;
    $('btnBatchAdd').title = `${t('btnBatch')} (Ctrl+B)`;
    $('btnInspectFormats').innerHTML = `${window.ICONS.list}<span class="btn-compact-label">${escHtml(t('btnFormats'))}</span>`;
    $('btnInspectFormats').title = t('btnFormats');
    $('btnPasteUrl').title = t('pasteHint');

    const info = state.inputInspect || {};
    const engBadge = $('engineBadge');
    engBadge.className = 'pill';
    if (info.engine === 'spotdl') {
      engBadge.textContent = t('engineSpotdl');
      engBadge.classList.add('pill-ok');
    } else if (info.engine === 'ytdlp_audio') {
      engBadge.textContent = t('engineYtMusic');
      engBadge.classList.add('pill-info');
    } else if (info.engine === 'ytdlp') {
      engBadge.textContent = t('engineYtdlp');
      engBadge.classList.add('pill-info');
    } else if (info.engine === 'mixed') {
      engBadge.textContent = `${t('engineMixed')} (${info.count})`;
    } else {
      engBadge.textContent = t('engineAuto');
    }

    const cBadge = $('cookieMatchBadge');
    if (info.cookie_mode === 'manual_file') {
      cBadge.style.display = '';
      cBadge.textContent = t('cookieManual');
    } else if (info.cookie_mode === 'firefox') {
      cBadge.style.display = '';
      cBadge.textContent = t('cookieFirefox');
    } else if (info.cookie_mode === 'account' && (info.platform_name_zh || info.platform_name_en)) {
      cBadge.style.display = '';
      const pname = lang() === 'zh' ? info.platform_name_zh : info.platform_name_en;
      cBadge.textContent = `${pname} ${t('cookieAccountSuffix')}`;
    } else {
      cBadge.style.display = 'none';
    }
  }

  function renderFilterAndQueue() {
    const tasks = state.tasks;
    const cntAll = tasks.length;
    const cntVideo = tasks.filter((x) => x.kind === 'video').length;
    const cntMusic = tasks.filter((x) => x.kind === 'music').length;
    const cntActive = tasks.filter((x) => !x.done).length;
    const cntDone = tasks.filter((x) => x.done).length;

    $('countAll').textContent = cntAll;
    $('countVideo').textContent = cntVideo;
    $('countMusic').textContent = cntMusic;
    $('countActive').textContent = cntActive;
    $('countCompleted').textContent = cntDone;

    document.querySelectorAll('#filterTabs .seg-tab').forEach((b) => {
      b.classList.toggle('active', b.getAttribute('data-filter') === state.filter);
    });

    const qObj = state.options.video_quality.find((o) => o.code === state.settings.video_quality);
    const qShort = qObj ? (qObj.code === 'auto' ? (lang() === 'zh' ? '自动最高' : 'Auto Best') : qObj.code.toUpperCase()) : 'AUTO';
    $('chipQuality').textContent = `${t('qualityLabel')}: ${qShort}`;

    const clearBtn = $('chipClearDone');
    clearBtn.style.display = cntDone > 0 ? '' : 'none';
    clearBtn.textContent = t('btnClearDone');

    const selCnt = state.selectedTaskIds.size;
    const delBtn = $('chipDeleteSelected');
    delBtn.style.display = selCnt > 0 ? '' : 'none';
    delBtn.textContent = `${t('btnDeleteSelected')} (${selCnt})`;

    const visible = tasks.filter((r) => {
      if (state.filter === 'all') return true;
      if (state.filter === 'video') return r.kind === 'video';
      if (state.filter === 'music') return r.kind === 'music';
      if (state.filter === 'active') return !r.done;
      if (state.filter === 'completed') return r.done;
      return true;
    });

    const listEl = $('taskList');
    const emptyEl = $('downloadsEmpty');

    if (visible.length === 0) {
      listEl.innerHTML = '';
      emptyEl.style.display = 'flex';
      $('emptyArtImg').src = state.effectiveTheme === 'light' ? 'assets/empty_light.jpg' : 'assets/empty_dark.jpg';
      $('emptyTitle').textContent = tasks.length === 0 ? t('emptyTitle') : t('emptyFilterTitle');
      $('emptyDesc').textContent = tasks.length === 0 ? t('emptyDesc') : t('emptyFilterDesc');
      $('btnEmptyBatch').innerHTML = `${window.ICONS.plus}<span>${escHtml(t('emptyCtaBatch'))}</span>`;
      return;
    }

    emptyEl.style.display = 'none';
    listEl.innerHTML = visible.map((r) => buildTaskCardHtml(r)).join('');
  }

  function statePillInfo(rec) {
    if (rec.state === 'complete') return { cls: 'pill-ok', label: t('stateComplete') };
    if (rec.state === 'error') return { cls: 'pill-err', label: t('stateError') };
    if (rec.state === 'stopped') return { cls: 'pill-warn', label: t('stateStopped') };
    if (rec.state === 'preparing') return { cls: 'pill-info', label: t('statePreparing') };
    if (rec.state === 'running') {
      if (rec.stage === 'merging') return { cls: 'pill-warn', label: t('stateMerging') };
      return { cls: 'pill-info', label: `${Number(rec.pct || 0).toFixed(1)}%` };
    }
    return { cls: '', label: t('stateQueued') };
  }

  function taskIconHtml(rec) {
    if (rec.platform_id && window.renderPlatformSvg) {
      const svg = window.renderPlatformSvg(rec.platform_id, 18);
      if (svg) return svg;
    }
    return rec.kind === 'music' ? window.ICONS.music : window.ICONS.video;
  }

  function buildTaskCardHtml(rec) {
    const selected = state.selectedTaskIds.has(rec.id);
    const pill = statePillInfo(rec);
    const isPreparing = rec.state === 'preparing';
    const isRunning = rec.state === 'running';
    const showProgress = isPreparing || isRunning;
    const pct = Math.max(0, Math.min(100, Number(rec.pct || 0)));

    const metaParts = [];
    if (rec.engine) metaParts.push(rec.engine === 'ytdlp_audio' ? 'YouTube Music' : (rec.engine === 'spotdl' ? 'SpotDL' : 'yt-dlp'));
    if (rec.resolution_desc) metaParts.push(rec.resolution_desc);
    if (rec.size && rec.size !== '--') metaParts.push(rec.size);
    if (rec.cookie_source === 'account') metaParts.push(t('cookieAccountSuffix'));
    else if (rec.cookie_source === 'manual_file') metaParts.push(t('cookieManual'));
    if (rec.date) metaParts.push(rec.date);

    const hasTelemetry = isRunning && ((rec.speed && rec.speed !== '--') || (rec.eta && rec.eta !== '--'));
    const telemetryHtml = hasTelemetry
      ? `<div class="task-telemetry"><div class="task-telemetry-main">${escHtml(rec.speed)}</div><div>ETA ${escHtml(rec.eta)}</div></div>`
      : '';

    return `
      <div class="task-card ${selected ? 'selected' : ''} ${isPreparing ? 'stage-preparing' : ''}" data-task-id="${escHtml(rec.id)}">
        <div class="task-icon-box">${taskIconHtml(rec)}</div>
        <div class="task-main">
          <div class="task-title-row">
            <div class="task-title" title="${escHtml(rec.name)}">${escHtml(rec.name)}</div>
          </div>
          <div class="task-meta-row">
            ${metaParts.map((m) => `<span class="task-meta-chip">${escHtml(m)}</span>`).join('')}
          </div>
        </div>
        <div class="task-right">
          ${telemetryHtml}
          <span class="pill ${pill.cls}">${escHtml(pill.label)}</span>
          <div class="task-actions-hover">
            ${rec.done ? `<button class="icon-inline-btn" data-task-action="open" title="${escHtml(t('ctxOpenFile'))}">${window.ICONS.external}</button>` : ''}
            <button class="icon-inline-btn" data-task-action="folder" title="${escHtml(t('ctxOpenFolder'))}">${window.ICONS.folder}</button>
            <button class="icon-inline-btn" data-task-action="retry" title="${escHtml(t('ctxRedownload'))}">${window.ICONS.refresh}</button>
            <button class="icon-inline-btn" data-task-action="copy" title="${escHtml(t('ctxCopyUrl'))}">${window.ICONS.copy}</button>
            <button class="icon-inline-btn" data-task-action="delete" title="${escHtml(t('ctxDelete'))}">${window.ICONS.trash}</button>
          </div>
        </div>
        ${showProgress ? `<div class="task-progress-rail"><div class="task-progress-fill" style="width:${pct}%"></div></div>` : ''}
      </div>
    `;
  }

  function renderAccountsView() {
    const grid = $('accountsGrid');
    const curLang = lang();
    const cardsHtml = state.accounts.map((a) => {
      const name = curLang === 'zh' ? a.name_zh : a.name_en;
      let statusCls = '';
      let statusText = t('statusNotSignedIn');
      if (a.logging_in) {
        statusCls = 'logging-in';
        statusText = t('statusSigningIn');
      } else if (a.logged_in) {
        statusCls = 'signed-in';
        statusText = t('statusSignedIn');
      }

      let iconHtml = '';
      if (!a.is_custom && window.renderPlatformSvg) {
        iconHtml = window.renderPlatformSvg(a.id);
      }
      if (!iconHtml && a.favicon_data_uri) {
        iconHtml = `<img src="${a.favicon_data_uri}" alt="${escHtml(name)}" />`;
      }
      if (!iconHtml) {
        const ch = (name || '?').trim().charAt(0).toUpperCase();
        iconHtml = `<div class="account-monogram" style="background:${escHtml(a.accent || '#6366f1')}">${escHtml(ch)}</div>`;
      }

      let subtag = '';
      if (a.id === 'youtube' || a.id === 'youtube_music') {
        subtag = `<div class="account-subtag">${escHtml(t('sharedGoogleBadge'))}</div>`;
      } else if (a.is_custom && a.url_domains && a.url_domains.length) {
        subtag = `<div class="account-subtag">${escHtml(a.url_domains.join(', '))}</div>`;
      }

      return `
        <div class="account-card ${statusCls}" data-platform-id="${escHtml(a.id)}">
          <span class="account-corner-dot"></span>
          <div class="account-icon-pedestal">${iconHtml}</div>
          <div class="account-name">${escHtml(name)}</div>
          <div class="account-status-line">${escHtml(statusText)}</div>
          ${subtag}
        </div>
      `;
    }).join('');

    const addCardHtml = `
      <div class="account-card add-card" id="cardAddCustomSite">
        <div class="account-icon-pedestal" style="color:var(--accent-fg)">${window.ICONS.plus}</div>
        <div class="account-name">${escHtml(t('addWebsiteTitle'))}</div>
        <div class="account-status-line">${escHtml(t('addWebsiteHint'))}</div>
      </div>
    `;

    grid.innerHTML = cardsHtml + addCardHtml;
  }

  function renderConverterView() {
    const cv = state.converter;
    const curLang = lang();

    $('btnConvStart').style.display = cv.running ? 'none' : '';
    $('btnConvStop').style.display = cv.running ? '' : 'none';
    $('btnConvRemove').disabled = cv.running || cv.selectedIds.size === 0;
    $('btnConvClear').disabled = cv.running || cv.items.length === 0;

    // Categories
    const cats = state.options.converter_categories || [];
    $('convCategoryTabs').innerHTML = cats.map((c) => `
      <button class="seg-tab ${cv.category === c.key ? 'active' : ''}" data-conv-cat="${escHtml(c.key)}">
        ${escHtml(curLang === 'zh' ? c.zh : c.en)}
      </button>
    `).join('');

    // Presets
    const presets = (state.options.converter_presets && state.options.converter_presets[cv.category]) || [];
    if (cv.presetIndex >= presets.length) cv.presetIndex = 0;
    $('convPresetSelect').innerHTML = presets.map((p, idx) => `
      <option value="${idx}" ${idx === cv.presetIndex ? 'selected' : ''}>${escHtml(curLang === 'zh' ? p.zh : p.en)}</option>
    `).join('');

    $('convSameDirCheck').checked = cv.sameDir;
    $('convCustomDirRow').style.display = cv.sameDir ? 'none' : 'flex';
    $('convCustomDirInput').value = cv.customDir || '';

    $('convStatusText').textContent = cv.status_text || (cv.items.length ? t('converterFileCount', cv.items.length) : '—');
    $('convProgressText').textContent = `${Math.round(cv.progress || 0)}%`;

    const listEl = $('convQueueList');
    const emptyNotice = $('convEmptyNotice');
    if (cv.items.length === 0) {
      listEl.innerHTML = '';
      emptyNotice.style.display = 'block';
    } else {
      emptyNotice.style.display = 'none';
      listEl.innerHTML = cv.items.map((it) => {
        const sel = cv.selectedIds.has(it.id);
        let pillCls = '';
        if (it.tag === 'done' || it.tag === 'remedy') pillCls = 'pill-ok';
        else if (it.tag === 'error') pillCls = 'pill-err';
        else if (it.tag === 'skip') pillCls = 'pill-warn';
        else if (it.status_code === 'running') pillCls = 'pill-info';

        let stText = it.status_text;
        if (!stText) {
          if (it.status_code === 'waiting') stText = t('waiting');
          else if (it.status_code === 'done') stText = it.out_name ? `${t('done')} (${it.out_name})` : t('done');
        }

        return `
          <div class="converter-file-row ${sel ? 'selected' : ''}" data-conv-id="${escHtml(it.id)}" style="${sel ? 'border-color:var(--accent-border); background:var(--bg-surface-active);' : ''}">
            <span class="ext-badge">${escHtml(it.ext)}</span>
            <div style="flex:1; min-width:0;">
              <div class="task-title" title="${escHtml(it.path)}">${escHtml(it.name)}</div>
              <div class="task-meta-row mono-text">${escHtml(it.size_str)}</div>
            </div>
            <span class="pill ${pillCls}">${escHtml(stText)}</span>
          </div>
        `;
      }).join('');
    }
  }

  function renderSwitchRow(key, labelKey, descKey = null, disabled = false) {
    const checked = Boolean(state.settings[key]);
    return `
      <label class="toggle-row">
        <div class="toggle-row-text">
          <span class="toggle-row-label">${escHtml(t(labelKey))}</span>
          ${descKey ? `<span class="toggle-row-desc">${escHtml(t(descKey))}</span>` : ''}
        </div>
        <label class="switch">
          <input type="checkbox" data-setting="${escHtml(key)}" ${checked ? 'checked' : ''} ${disabled ? 'disabled' : ''} />
          <span class="switch-track"></span>
        </label>
      </label>
    `;
  }

  function renderSelectOptions(list, selectedCode) {
    const curLang = lang();
    return (list || []).map((o) => `
      <option value="${escHtml(o.code)}" ${o.code === selectedCode ? 'selected' : ''}>
        ${escHtml(curLang === 'zh' ? o.zh : o.en)}
      </option>
    `).join('');
  }

  function renderSettingsView() {
    document.querySelectorAll('#settingsSubTabs .seg-tab').forEach((b) => {
      b.classList.toggle('active', b.getAttribute('data-stab') === state.settingsTab);
    });
    const s = state.settings;
    const tab = state.settingsTab;
    const body = $('settingsBody');

    if (tab === 'general') {
      body.innerHTML = `
        <div class="surface-card">
          <h3 class="settings-section-title">${escHtml(t('secAppearance'))}</h3>
          <div class="theme-cards-row" style="margin-bottom:16px;">
            <button class="theme-choice ${s.theme === 'dark' ? 'active' : ''}" data-theme-card="dark">
              <span class="theme-swatch dark"></span>
              <span style="font-weight:550;">${escHtml(t('themeDark'))}</span>
            </button>
            <button class="theme-choice ${s.theme === 'light' ? 'active' : ''}" data-theme-card="light">
              <span class="theme-swatch light"></span>
              <span style="font-weight:550;">${escHtml(t('themeLight'))}</span>
            </button>
            <button class="theme-choice ${s.theme === 'system' ? 'active' : ''}" data-theme-card="system">
              <span class="theme-swatch system"></span>
              <span style="font-weight:550;">${escHtml(t('themeSystem'))}</span>
            </button>
          </div>
          <div class="field-group" style="max-width:260px;">
            <label class="field-label">${escHtml(t('labelLanguage'))}</label>
            <select class="select" data-setting="language">
              <option value="zh" ${s.language === 'zh' ? 'selected' : ''}>简体中文 (Chinese)</option>
              <option value="en" ${s.language === 'en' ? 'selected' : ''}>English</option>
            </select>
          </div>
        </div>

        <div class="surface-card">
          <h3 class="settings-section-title">${escHtml(t('secPathsNaming'))}</h3>
          <div style="display:flex; flex-direction:column; gap:14px;">
            <div class="field-group">
              <label class="field-label">${escHtml(t('labelDownloadDir'))}</label>
              <div class="input-row">
                <input type="text" class="input mono-text" data-setting="output_dir" value="${escHtml(s.output_dir)}" />
                <button class="btn btn-sm" id="btnSetPickOutput">${escHtml(t('btnBrowse'))}</button>
              </div>
            </div>
            <div class="field-group">
              <label class="field-label">${escHtml(t('labelMusicDir'))}</label>
              <div class="input-row">
                <input type="text" class="input mono-text" data-setting="music_output_dir" value="${escHtml(s.music_output_dir)}" placeholder="${escHtml(s.output_dir)}" />
                <button class="btn btn-sm" id="btnSetPickMusic">${escHtml(t('btnBrowse'))}</button>
              </div>
            </div>
            <div class="field-group" style="max-width:420px;">
              <label class="field-label">${escHtml(t('labelNamingMode'))}</label>
              <select class="select" data-setting="naming_mode">
                ${renderSelectOptions(state.options.naming_mode, s.naming_mode)}
              </select>
            </div>
          </div>
        </div>
      `;
    } else if (tab === 'format') {
      body.innerHTML = `
        <div class="surface-card">
          <h3 class="settings-section-title">${escHtml(t('secVideoAudio'))}</h3>
          <div class="form-grid">
            <div class="field-group">
              <label class="field-label">${escHtml(t('labelVideoQuality'))}</label>
              <select class="select" data-setting="video_quality">
                ${renderSelectOptions(state.options.video_quality, s.video_quality)}
              </select>
            </div>
            <div class="field-group">
              <label class="field-label">${escHtml(t('labelAudioFormat'))}</label>
              <select class="select" data-setting="audio_format">
                ${renderSelectOptions(state.options.audio_format, s.audio_format)}
              </select>
            </div>
            <div class="field-group">
              <label class="field-label">${escHtml(t('labelAudioQuality'))}</label>
              <select class="select" data-setting="audio_quality">
                ${renderSelectOptions(state.options.audio_quality, s.audio_quality)}
              </select>
            </div>
          </div>
        </div>

        <div class="surface-card">
          <h3 class="settings-section-title">${escHtml(t('secDownloadBehavior'))}</h3>
          <div class="toggle-list">
            ${renderSwitchRow('merge_mp4', 'optMergeMp4', 'optMergeMp4Desc')}
            ${renderSwitchRow('extract_audio', 'optExtractAudio', 'optExtractAudioDesc')}
            ${renderSwitchRow('keep_video', 'optKeepVideo')}
            ${renderSwitchRow('sponsorblock', 'optSponsorBlock', 'optSponsorBlockDesc')}
            ${renderSwitchRow('split_chapters', 'optSplitChapters')}
            ${renderSwitchRow('no_playlist', 'optNoPlaylist')}
          </div>
          <div style="display:flex; align-items:center; gap:8px; margin-top:12px; flex-wrap:wrap;">
            <span class="field-label">${escHtml(t('labelPlaylistRange'))}:</span>
            <span class="field-hint">${escHtml(t('labelEpFrom'))}</span>
            <input type="text" class="input mono-text" style="width:68px;" data-setting="playlist_start" value="${escHtml(s.playlist_start)}" ${s.no_playlist ? 'disabled' : ''} />
            <span class="field-hint">${escHtml(t('labelEpTo'))}</span>
            <input type="text" class="input mono-text" style="width:68px;" data-setting="playlist_end" value="${escHtml(s.playlist_end)}" ${s.no_playlist ? 'disabled' : ''} />
            <span class="field-hint">${escHtml(t('labelEpUnit'))}</span>
          </div>
        </div>

        <div class="surface-card">
          <h3 class="settings-section-title">${escHtml(t('secMetadata'))}</h3>
          <div class="toggle-list">
            ${renderSwitchRow('write_subs', 'optWriteSubs')}
            ${renderSwitchRow('write_auto_subs', 'optAutoSubs')}
            ${renderSwitchRow('embed_subs', 'optEmbedSubs')}
            ${renderSwitchRow('write_thumbnail', 'optWriteThumb')}
            ${renderSwitchRow('embed_thumbnail', 'optEmbedThumb')}
            ${renderSwitchRow('write_info_json', 'optInfoJson')}
            ${renderSwitchRow('add_metadata', 'optAddMeta')}
            ${renderSwitchRow('download_lyrics', 'optLyrics')}
          </div>
        </div>
      `;
    } else if (tab === 'network') {
      body.innerHTML = `
        <div class="surface-card">
          <h3 class="settings-section-title">${escHtml(t('secConcurrency'))}</h3>
          <div class="form-grid" style="margin-bottom:12px;">
            <div class="field-group">
              <label class="field-label">${escHtml(t('labelThreads'))}</label>
              <select class="select" data-setting="threads">
                ${['1','2','3','4','5','6','7','8'].map((n) => `<option value="${n}" ${s.threads === n ? 'selected' : ''}>${n}</option>`).join('')}
              </select>
            </div>
            <div class="field-group">
              <label class="field-label">${escHtml(t('labelOverwrite'))}</label>
              <select class="select" data-setting="overwrite">
                ${renderSelectOptions(state.options.overwrite, s.overwrite)}
              </select>
            </div>
          </div>
          ${renderSwitchRow('use_aria2c', 'optAria2c', 'optAria2cDesc')}
        </div>

        <div class="surface-card">
          <h3 class="settings-section-title">${escHtml(t('secNetworkProxy'))}</h3>
          <div class="form-grid">
            <div class="field-group">
              <label class="field-label">${escHtml(t('labelProxy'))}</label>
              <input type="text" class="input mono-text" data-setting="proxy" value="${escHtml(s.proxy)}" placeholder="${escHtml(t('phProxy'))}" />
            </div>
            <div class="field-group">
              <label class="field-label">${escHtml(t('labelUserAgent'))}</label>
              <input type="text" class="input mono-text" data-setting="user_agent" value="${escHtml(s.user_agent)}" />
            </div>
            <div class="field-group">
              <label class="field-label">${escHtml(t('labelRateLimit'))}</label>
              <input type="text" class="input mono-text" data-setting="rate_limit" value="${escHtml(s.rate_limit)}" />
            </div>
            <div class="field-group">
              <label class="field-label">${escHtml(t('labelRetries'))}</label>
              <input type="text" class="input mono-text" data-setting="retries" value="${escHtml(s.retries)}" />
            </div>
          </div>
        </div>

        <div class="surface-card">
          <h3 class="settings-section-title">${escHtml(t('secManualCookies'))}</h3>
          <p class="field-hint" style="margin:0 0 12px;">${escHtml(t('manualCookiesDesc'))}</p>
          <div class="field-group" style="max-width:420px; margin-bottom:12px;">
            <label class="field-label">${escHtml(t('labelLoginSource'))}</label>
            <select class="select" data-setting="cookie_source">
              ${renderSelectOptions(state.options.cookie_source, s.cookie_source)}
            </select>
          </div>
          <div class="field-group" style="${s.cookie_source === 'file' ? '' : 'display:none;'}">
            <label class="field-label">${escHtml(t('labelCookiesFile'))}</label>
            <div class="input-row">
              <input type="text" class="input mono-text" data-setting="cookies_file" value="${escHtml(s.cookies_file)}" />
              <button class="btn btn-sm" id="btnSetPickCookies">${escHtml(t('btnBrowse'))}</button>
            </div>
          </div>
        </div>
      `;
    } else {
      const d = state.deps || {};
      const v = state.versionInfo || {};
      const depPill = (val) => {
        if (val === true) return `<span class="pill pill-ok">${escHtml(t('depReady'))}</span>`;
        if (val === false) return `<span class="pill pill-err">${escHtml(t('depMissing'))}</span>`;
        return `<span class="pill">${escHtml(t('depChecking'))}</span>`;
      };
      body.innerHTML = `
        <div class="about-hero">
          <img src="assets/brand_icon.png" alt="LeroDrop" />
          <div style="flex:1; min-width:0;">
            <div style="font-size:16px; font-weight:700; letter-spacing:-0.02em;">LeroDrop ${escHtml(state.appVersion)}</div>
            <div style="font-size:12px; color:var(--text-secondary); margin-top:2px;">${escHtml(t('craftedBy'))} · Windows WebView2 Hardware Accelerated Shell</div>
            <button type="button" class="about-repo-link" id="btnOpenRepo" title="${escHtml(state.githubRepoUrl)}">
              <span>github.com/Enzo-zo/LeroDrop</span>${window.ICONS.external}
            </button>
          </div>
          <button class="btn btn-sm" id="btnSettingsCheckUpd">${escHtml(v.has_update ? t('btnUpdateNow') : t('btnCheckUpdate'))}</button>
        </div>

        <div class="surface-card">
          <h3 class="settings-section-title">${escHtml(t('secDepsHealth'))}</h3>
          <div class="toggle-list">
            <div class="toggle-row" style="cursor:default;">
              <div class="toggle-row-text">
                <span class="toggle-row-label">yt-dlp Core</span>
                <span class="toggle-row-desc mono-text">${escHtml(v.text || 'Checking...')}</span>
              </div>
              ${depPill(d.ytdlp)}
            </div>
            <div class="toggle-row" style="cursor:default;">
              <div class="toggle-row-text">
                <span class="toggle-row-label">FFmpeg & FFprobe</span>
                <span class="toggle-row-desc">4K/2K muxing & Format Converter engine</span>
              </div>
              ${depPill(d.ffmpeg)}
            </div>
            <div class="toggle-row" style="cursor:default;">
              <div class="toggle-row-text">
                <span class="toggle-row-label">SpotDL</span>
                <span class="toggle-row-desc">Spotify & song keyword metadata downloader</span>
              </div>
              ${depPill(d.spotdl)}
            </div>
            <div class="toggle-row" style="cursor:default;">
              <div class="toggle-row-text">
                <span class="toggle-row-label">Aria2c</span>
                <span class="toggle-row-desc">8-connection segmented high-speed downloader</span>
              </div>
              ${depPill(d.aria2c)}
            </div>
          </div>
        </div>
      `;
    }
  }

  function renderConsoleAndStatus() {
    $('consoleDrawer').classList.toggle('open', state.consoleOpen);
    $('logCountBadge').textContent = String(state.logs.length);
    const body = $('consoleBody');
    body.innerHTML = state.logs.slice(-250).map((l) => `
      <div class="log-line">
        <span class="log-ts">${escHtml(l.ts || '')}</span>
        <span class="log-msg ${escHtml(l.level || 'info')}">${escHtml(l.text)}</span>
      </div>
    `).join('');
    body.scrollTop = body.scrollHeight;

    const dot = $('statusDot');
    dot.className = `status-dot ${state.statusLevel || 'success'}`;
    let sText = state.statusText || '';
    if (!sText || sText === 'Ready') sText = t('ready');
    else if (sText === 'Completed') sText = t('completed');
    else if (sText === 'Stopped') sText = t('stopped');
    else if (sText === 'Starting') sText = t('starting');
    $('statusText').textContent = sText;
    let prog = state.globalProgress || 0;
    const activeTasks = state.tasks.filter((r) => r.state === 'running');
    if (activeTasks.length > 0 && prog === 0) {
      prog = activeTasks.reduce((acc, r) => acc + Number(r.pct || 0), 0) / activeTasks.length;
    }
    const pct = Math.max(0, Math.min(100, Math.round(prog)));
    $('globalProgressFill').style.width = `${pct}%`;
    $('globalProgressPct').textContent = `${pct}%`;
  }

  function renderAll() {
    applyThemeAndLangAttrs();
    applyStaticI18n();
    renderSidebarState();
    renderCaptureBar();
    renderFilterAndQueue();
    renderAccountsView();
    renderConverterView();
    if (state.view === 'settings') renderSettingsView();
    renderConsoleAndStatus();
  }

  // ------------------------------------------------------------------ Modals
  function openModal(html, { wide = false, palette = false } = {}) {
    const backdrop = $('modalBackdrop');
    const panel = $('modalPanel');
    panel.className = 'modal-panel' + (wide ? ' wide' : '') + (palette ? ' palette-panel' : '');
    panel.innerHTML = html;
    backdrop.classList.add('open');
  }

  function closeModal() {
    $('modalBackdrop').classList.remove('open');
    $('modalPanel').innerHTML = '';
  }

  function openBatchModal(prefill = '') {
    openModal(`
      <div class="modal-header">
        <h3 class="modal-title">${escHtml(t('modalBatchTitle'))}</h3>
        <button class="icon-inline-btn" data-close-modal>${window.ICONS.close}</button>
      </div>
      <div class="modal-body">
        <div class="field-hint">${escHtml(t('modalBatchDesc'))}</div>
        <textarea class="textarea mono-text" id="batchTextarea" rows="9" placeholder="https://www.bilibili.com/video/...&#10;https://www.youtube.com/watch?v=...">${escHtml(prefill)}</textarea>
        <div style="display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px;">
          <span class="pill pill-info" id="batchCountPill">${escHtml(t('batchCount', 0))}</span>
          <div style="display:flex; gap:6px;">
            <button class="btn btn-sm" id="btnBatchPaste">${escHtml(t('btnPasteClip'))}</button>
            <button class="btn btn-sm" id="btnBatchImportTxt">${escHtml(t('btnImportTxt'))}</button>
            <button class="btn btn-sm btn-ghost" id="btnBatchClear">${escHtml(t('btnClear'))}</button>
          </div>
        </div>
      </div>
      <div class="modal-footer">
        <button class="btn btn-ghost" data-close-modal>${escHtml(t('btnCancel'))}</button>
        <button class="btn" id="btnBatchQueue">${escHtml(t('btnAddToQueue'))}</button>
        <button class="btn btn-primary" id="btnBatchRun">${escHtml(t('btnDownloadNow'))}</button>
      </div>
    `, { wide: true });

    const ta = $('batchTextarea');
    const parseLines = () => {
      const seen = new Set();
      return ta.value.split(/\r?\n/).map((x) => x.trim()).filter((x) => x && !seen.has(x) && seen.add(x));
    };
    const updateCount = () => {
      $('batchCountPill').textContent = t('batchCount', parseLines().length);
    };
    ta.addEventListener('input', updateCount);
    updateCount();
    ta.focus();

    $('btnBatchPaste').onclick = async () => {
      const res = await apiCall('read_clipboard');
      const txt = (res && res.text) || '';
      if (!txt) { showToast(t('toastClipboardEmpty'), 'warning'); return; }
      ta.value = ta.value ? `${ta.value.trimEnd()}\n${txt}` : txt;
      updateCount();
    };
    $('btnBatchImportTxt').onclick = async () => {
      const res = await apiCall('pick_batch_txt_file');
      if (res && res.ok && res.text) {
        ta.value = ta.value ? `${ta.value.trimEnd()}\n${res.text}` : res.text;
        updateCount();
      }
    };
    $('btnBatchClear').onclick = () => { ta.value = ''; updateCount(); ta.focus(); };

    $('btnBatchQueue').onclick = async () => {
      const items = parseLines();
      if (!items.length) return;
      await apiCall('enqueue_urls', items);
      closeModal();
      showToast(t('toastAddedQueue', items.length), 'success');
      if (isPreview) renderAll();
    };
    $('btnBatchRun').onclick = async () => {
      const items = parseLines();
      if (!items.length) return;
      await apiCall('enqueue_urls', items);
      closeModal();
      await apiCall('start_download', '', true);
      if (isPreview) renderAll();
    };
  }

  function openAddSiteModal() {
    openModal(`
      <div class="modal-header">
        <h3 class="modal-title">${escHtml(t('modalAddSiteTitle'))}</h3>
        <button class="icon-inline-btn" data-close-modal>${window.ICONS.close}</button>
      </div>
      <div class="modal-body">
        <div class="field-group">
          <label class="field-label">${escHtml(t('fieldSiteName'))}</label>
          <input type="text" class="input" id="customSiteName" placeholder="${escHtml(t('phSiteName'))}" />
        </div>
        <div class="field-group">
          <label class="field-label">${escHtml(t('fieldLoginUrl'))}</label>
          <input type="text" class="input mono-text" id="customSiteUrl" placeholder="${escHtml(t('phLoginUrl'))}" />
        </div>
        <div class="field-group">
          <label class="field-label">${escHtml(t('fieldMatchDomains'))}</label>
          <input type="text" class="input mono-text" id="customSiteDomains" placeholder="${escHtml(t('phMatchDomains'))}" />
          <span class="field-hint" id="customDomainPreview" style="display:none"></span>
        </div>
      </div>
      <div class="modal-footer">
        <button class="btn btn-ghost" data-close-modal>${escHtml(t('btnCancel'))}</button>
        <button class="btn btn-primary" id="btnSubmitAddSite">${escHtml(t('btnAddSiteSubmit'))}</button>
      </div>
    `);

    const urlInput = $('customSiteUrl');
    const preview = $('customDomainPreview');
    const nameInput = $('customSiteName');
    nameInput.focus();

    urlInput.addEventListener('input', async () => {
      const res = await apiCall('account_preview_domain', urlInput.value);
      const dom = (res && res.domain) || '';
      if (dom) {
        preview.textContent = t('autoDomainPreview', dom);
        preview.style.display = '';
      } else {
        preview.textContent = '';
        preview.style.display = 'none';
      }
    });

    $('btnSubmitAddSite').onclick = async () => {
      const res = await apiCall(
        'account_add_custom',
        nameInput.value.trim(),
        urlInput.value.trim(),
        $('customSiteDomains').value.trim()
      );
      if (res && res.ok) {
        if (res.accounts) state.accounts = res.accounts;
        closeModal();
        renderSidebarState();
        renderAccountsView();
        showToast(`${nameInput.value.trim()} ✓`, 'success');
      } else {
        showToast((res && res.error) || 'Invalid input', 'error');
      }
    };
  }

  function openAccountActionsModal(plat) {
    const name = lang() === 'zh' ? plat.name_zh : plat.name_en;
    const isSharedGoogle = plat.id === 'youtube' || plat.id === 'youtube_music';
    const statusText = plat.logged_in ? t('accountCookieCount', plat.cookie_count) : t('accountCookieNone');

    openModal(`
      <div class="modal-header">
        <h3 class="modal-title">${escHtml(name)} — ${escHtml(t('modalAccountTitle'))}</h3>
        <button class="icon-inline-btn" data-close-modal>${window.ICONS.close}</button>
      </div>
      <div class="modal-body">
        <div class="pill ${plat.logged_in ? 'pill-ok' : ''}" style="align-self:flex-start;">${escHtml(statusText)}</div>
        ${isSharedGoogle ? `<div class="field-hint">${escHtml(t('accountGoogleSyncNote'))}</div>` : ''}
        ${plat.url_domains && plat.url_domains.length ? `<div class="field-hint mono-text">${escHtml(t('accountDomainsPrefix') + plat.url_domains.join(', '))}</div>` : ''}
        <div style="display:flex; flex-direction:column; gap:8px; margin-top:6px;">
          <button class="btn btn-primary" id="btnModalSignIn">${escHtml(plat.logged_in ? t('btnRelogin') : t('btnSignIn'))}</button>
          ${plat.logged_in ? `<button class="btn" id="btnModalSignOut">${escHtml(t('btnSignOut'))}</button>` : ''}
          ${plat.is_custom ? `<button class="btn btn-danger" id="btnModalDeleteSite">${escHtml(t('btnDeleteSite'))}</button>` : ''}
        </div>
      </div>
    `);

    $('btnModalSignIn').onclick = async () => {
      closeModal();
      const res = await apiCall('account_login', plat.id);
      if (res && !res.ok && res.error) showToast(res.error, 'warning');
    };
    const outBtn = $('btnModalSignOut');
    if (outBtn) {
      outBtn.onclick = async () => {
        if (!window.confirm(t('confirmSignOut', name))) return;
        const res = await apiCall('account_logout', plat.id);
        if (res && res.accounts) state.accounts = res.accounts;
        closeModal();
        renderSidebarState();
        renderAccountsView();
      };
    }
    const delBtn = $('btnModalDeleteSite');
    if (delBtn) {
      delBtn.onclick = async () => {
        if (!window.confirm(t('confirmDeleteSite', name))) return;
        const res = await apiCall('account_delete_custom', plat.id);
        if (res && res.accounts) state.accounts = res.accounts;
        closeModal();
        renderSidebarState();
        renderAccountsView();
      };
    }
  }

  function openFormatsModal(url) {
    openModal(`
      <div class="modal-header">
        <h3 class="modal-title">${escHtml(t('modalFormatsTitle'))}</h3>
        <button class="icon-inline-btn" data-close-modal>${window.ICONS.close}</button>
      </div>
      <div class="modal-body" id="formatsModalBody">
        <div class="field-hint">${escHtml(t('formatsLoading'))}</div>
      </div>
      <div class="modal-footer">
        <button class="btn" data-close-modal>${escHtml(t('btnClose'))}</button>
      </div>
    `, { wide: true });

    if (isPreview) {
      renderFormatsResult({
        ok: true,
        rows: [
          { id: '137', ext: 'mp4', resolution: '1920x1080', raw: '137 mp4 1920x1080 60fps 4500k avc1' },
          { id: '313', ext: 'webm', resolution: '3840x2160', raw: '313 webm 3840x2160 60fps 18200k vp9' },
          { id: '140', ext: 'm4a', resolution: 'audio', raw: '140 m4a audio only 129k mp4a.40.2' },
        ],
        raw: 'ID EXT RESOLUTION\n137 mp4 1920x1080\n313 webm 3840x2160\n140 m4a audio only',
      });
    } else {
      apiCall('fetch_formats', url).then((res) => {
        if (res && !res.ok && res.error) {
          const b = $('formatsModalBody');
          if (b) b.innerHTML = `<div class="pill pill-err">${escHtml(res.error)}</div>`;
        }
      });
    }
  }

  function renderFormatsResult(data) {
    const body = $('formatsModalBody');
    if (!body) return;
    if (!data.ok && data.error) {
      body.innerHTML = `<div class="pill pill-err">${escHtml(data.error)}</div><pre class="mono-text" style="font-size:11px; white-space:pre-wrap;">${escHtml(data.raw || '')}</pre>`;
      return;
    }
    const rows = data.rows || [];
    if (rows.length > 0) {
      body.innerHTML = `
        <table class="format-table">
          <thead>
            <tr>
              <th>${escHtml(t('formatsColId'))}</th>
              <th>${escHtml(t('formatsColExt'))}</th>
              <th>${escHtml(t('formatsColRes'))}</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            ${rows.map((r) => `
              <tr>
                <td><span class="pill pill-info">${escHtml(r.id)}</span></td>
                <td>${escHtml(r.ext)}</td>
                <td>${escHtml(r.raw)}</td>
                <td><button class="btn btn-ghost btn-sm" data-copy-fmt="${escHtml(r.id)}">${escHtml(t('formatsCopyId'))}</button></td>
              </tr>
            `).join('')}
          </tbody>
        </table>
      `;
    } else {
      body.innerHTML = `<pre class="mono-text" style="font-size:11.5px; white-space:pre-wrap;">${escHtml(data.raw || '')}</pre>`;
    }
  }

  function openUpdatePromptModal(info) {
    openModal(`
      <div class="modal-header">
        <h3 class="modal-title">${escHtml(t('modalUpdateTitle'))}</h3>
        <button class="icon-inline-btn" data-close-modal>${window.ICONS.close}</button>
      </div>
      <div class="modal-body">
        <p class="field-hint" style="margin:0;">${escHtml(t('modalUpdateDesc'))}</p>
        <div class="surface-card" style="margin:4px 0 0; display:flex; align-items:center; justify-content:space-around;">
          <div style="text-align:center;">
            <div class="field-hint">${escHtml(t('labelCurrentVer'))}</div>
            <div class="mono-text" style="font-size:14px; font-weight:650; margin-top:4px;">${escHtml(info.current || '—')}</div>
          </div>
          <span style="color:var(--text-muted);">→</span>
          <div style="text-align:center;">
            <div class="field-hint">${escHtml(t('labelLatestVer'))}</div>
            <div class="mono-text" style="font-size:14px; font-weight:650; color:var(--pill-ok-fg); margin-top:4px;">${escHtml(info.latest || '—')}</div>
          </div>
        </div>
      </div>
      <div class="modal-footer">
        <button class="btn btn-ghost" id="btnUpdLater">${escHtml(t('btnLater'))}</button>
        <button class="btn btn-primary" id="btnUpdNow">${escHtml(t('btnUpdateNow'))}</button>
      </div>
    `);

    $('btnUpdLater').onclick = () => { apiCall('dismiss_update_prompt'); closeModal(); };
    $('btnUpdNow').onclick = () => { apiCall('perform_ytdlp_update'); closeModal(); state.consoleOpen = true; renderConsoleAndStatus(); };
  }

  function openCommandPalette() {
    const cmds = [
      { id: 'paste_url', icon: 'clipboard', label: t('btnPasteClip'), kbd: 'Ctrl+V', run: async () => { const r = await apiCall('read_clipboard'); if (r && r.text) { $('urlInput').value = r.text; onUrlInputChange(); } $('urlInput').focus(); } },
      { id: 'batch_add', icon: 'plus', label: t('modalBatchTitle'), kbd: 'Ctrl+B', run: () => openBatchModal() },
      { id: 'go_downloads', icon: 'download', label: t('navDownloads'), kbd: '', run: () => switchView('downloads') },
      { id: 'go_converter', icon: 'converter', label: t('navConverter'), kbd: '', run: () => switchView('converter') },
      { id: 'go_accounts', icon: 'accounts', label: t('navAccounts'), kbd: '', run: () => switchView('accounts') },
      { id: 'go_settings', icon: 'settings', label: t('navSettings'), kbd: '', run: () => switchView('settings') },
      { id: 'toggle_theme', icon: state.effectiveTheme === 'dark' ? 'sun' : 'moon', label: state.effectiveTheme === 'dark' ? t('themeLight') : t('themeDark'), kbd: '', run: () => switchTheme(state.effectiveTheme === 'dark' ? 'light' : 'dark') },
      { id: 'toggle_lang', icon: 'command', label: lang() === 'zh' ? 'Switch to English' : '切换为简体中文', kbd: '', run: () => switchLanguage(lang() === 'zh' ? 'en' : 'zh') },
      { id: 'toggle_console', icon: 'terminal', label: t('consoleTitle'), kbd: 'Ctrl+L', run: () => { state.consoleOpen = !state.consoleOpen; renderConsoleAndStatus(); } },
      { id: 'open_dl', icon: 'folder', label: t('quickOpenDownloads'), kbd: '', run: () => apiCall('open_folder', 'output') },
      { id: 'check_upd', icon: 'refresh', label: t('btnCheckUpdate'), kbd: '', run: () => apiCall('check_ytdlp_update') },
    ];

    openModal(`
      <div class="palette-search-row">
        <span style="color:var(--text-muted);">${window.ICONS.command}</span>
        <input type="text" class="palette-input" id="paletteSearch" placeholder="${escHtml(t('palettePlaceholder'))}" />
        <span class="kbd-chip">ESC</span>
      </div>
      <div class="palette-list" id="paletteList"></div>
    `, { palette: true });

    let activeIdx = 0;
    let filtered = cmds;
    const input = $('paletteSearch');
    const listEl = $('paletteList');

    const renderList = () => {
      listEl.innerHTML = filtered.map((c, i) => `
        <button class="palette-item ${i === activeIdx ? 'active' : ''}" data-pal-idx="${i}">
          <span class="palette-item-left">${window.ICONS[c.icon] || ''}<span>${escHtml(c.label)}</span></span>
          ${c.kbd ? `<span class="kbd-chip">${escHtml(c.kbd)}</span>` : ''}
        </button>
      `).join('');
    };

    input.addEventListener('input', () => {
      const q = input.value.trim().toLowerCase();
      filtered = cmds.filter((c) => c.label.toLowerCase().includes(q) || c.id.includes(q));
      activeIdx = 0;
      renderList();
    });

    input.addEventListener('keydown', (e) => {
      if (e.key === 'ArrowDown') { e.preventDefault(); activeIdx = Math.min(filtered.length - 1, activeIdx + 1); renderList(); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); activeIdx = Math.max(0, activeIdx - 1); renderList(); }
      else if (e.key === 'Enter' && filtered[activeIdx]) { e.preventDefault(); const fn = filtered[activeIdx].run; closeModal(); fn(); }
    });

    listEl.addEventListener('click', (e) => {
      const btn = e.target.closest('[data-pal-idx]');
      if (!btn) return;
      const item = filtered[Number(btn.getAttribute('data-pal-idx'))];
      closeModal();
      if (item) item.run();
    });

    renderList();
    input.focus();
  }

  // ------------------------------------------------------------------ Actions & Wiring
  function switchView(view) {
    state.view = view;
    renderSidebarState();
    if (view === 'settings') renderSettingsView();
  }

  async function switchTheme(mode) {
    const res = await apiCall('set_theme', mode);
    if (res && res.effective_theme) state.effectiveTheme = res.effective_theme;
    else state.effectiveTheme = mode === 'light' ? 'light' : 'dark';
    state.settings.theme = mode;
    applyThemeAndLangAttrs();
    renderFilterAndQueue();
  }

  async function switchLanguage(nextLang) {
    await apiCall('set_language', nextLang);
    state.settings.language = nextLang;
    renderAll();
  }

  let inspectTimer = null;
  function onUrlInputChange() {
    clearTimeout(inspectTimer);
    inspectTimer = setTimeout(async () => {
      const val = $('urlInput').value;
      const res = await apiCall('inspect_input', val);
      if (res) {
        state.inputInspect = res;
        renderCaptureBar();
      }
    }, 80);
  }

  async function triggerPrimaryDownload() {
    if (state.running) {
      await apiCall('stop_download');
      return;
    }
    const raw = $('urlInput').value.trim();
    const res = await apiCall('start_download', raw, !raw);
    if (res && !res.ok && res.error) {
      showToast(res.error, 'warning');
      return;
    }
    if (raw) {
      $('urlInput').value = '';
      onUrlInputChange();
    }
  }

  // Context menu
  let ctxTaskId = null;
  function showTaskContextMenu(x, y, taskId) {
    ctxTaskId = taskId;
    const rec = state.tasks.find((r) => r.id === taskId);
    const hasHistory = state.tasks.some((r) => r.done);
    const menu = $('taskContextMenu');
    menu.innerHTML = `
      <button class="ctx-item" data-ctx="open" ${rec && rec.done ? '' : 'disabled'}>${window.ICONS.external}<span>${escHtml(t('ctxOpenFile'))}</span></button>
      <button class="ctx-item" data-ctx="folder">${window.ICONS.folder}<span>${escHtml(t('ctxOpenFolder'))}</span></button>
      <div class="ctx-sep"></div>
      <button class="ctx-item" data-ctx="retry" ${rec && rec.url ? '' : 'disabled'}>${window.ICONS.refresh}<span>${escHtml(t('ctxRedownload'))}</span></button>
      <button class="ctx-item" data-ctx="copy" ${rec && rec.url ? '' : 'disabled'}>${window.ICONS.copy}<span>${escHtml(t('ctxCopyUrl'))}</span></button>
      <div class="ctx-sep"></div>
      <button class="ctx-item danger" data-ctx="delete">${window.ICONS.trash}<span>${escHtml(t('ctxDelete'))}</span></button>
      <button class="ctx-item danger" data-ctx="clear_history" ${hasHistory ? '' : 'disabled'}>${window.ICONS.trash}<span>${escHtml(t('ctxClearHistory'))}</span></button>
    `;
    menu.style.left = `${Math.min(x, window.innerWidth - 210)}px`;
    menu.style.top = `${Math.min(y, window.innerHeight - 230)}px`;
    menu.classList.add('open');
  }

  function hideContextMenu() {
    $('taskContextMenu').classList.remove('open');
  }

  async function handleTaskAction(action, taskId) {
    const rec = state.tasks.find((r) => r.id === taskId);
    if (!rec) return;
    if (action === 'open') {
      const res = await apiCall('open_task_file', taskId);
      if (res && !res.ok && res.error) showToast(res.error, 'warning');
    } else if (action === 'folder') {
      await apiCall('reveal_task_folder', taskId);
    } else if (action === 'retry') {
      await apiCall('redownload_task', taskId);
    } else if (action === 'copy') {
      await apiCall('copy_text', rec.url);
      showToast(t('toastCopied'), 'success');
    } else if (action === 'delete') {
      const ids = state.selectedTaskIds.has(taskId) ? [...state.selectedTaskIds] : [taskId];
      await apiCall('delete_tasks', ids);
      ids.forEach((id) => state.selectedTaskIds.delete(id));
      renderFilterAndQueue();
      renderSidebarState();
    } else if (action === 'clear_history') {
      if (!window.confirm(t('ctxClearHistory') + '?')) return;
      await apiCall('clear_history');
      showToast(t('toastHistoryCleared'), 'success');
    }
  }

  function bindEvents() {
    // Sidebar nav & quick links
    document.querySelectorAll('.nav-item[data-view]').forEach((b) => {
      b.addEventListener('click', () => switchView(b.getAttribute('data-view')));
    });
    $('btnToggleRail').addEventListener('click', () => {
      const next = !state.settings.sidebar_collapsed;
      state.settings.sidebar_collapsed = next;
      apiCall('set_sidebar_collapsed', next);
      applyThemeAndLangAttrs();
    });
    $('btnQuickDownloads').addEventListener('click', () => apiCall('open_folder', 'output'));
    $('btnQuickMusic').addEventListener('click', () => apiCall('open_folder', 'music'));
    $('btnQuickPalette').addEventListener('click', openCommandPalette);

    $('btnClipMonitor').addEventListener('click', async () => {
      const next = !state.settings.clipboard_monitor;
      state.settings.clipboard_monitor = next;
      await apiCall('toggle_clipboard_monitor', next);
      renderSidebarState();
    });
    $('btnVersionPill').addEventListener('click', () => {
      if (state.versionInfo.has_update) openUpdatePromptModal(state.versionInfo);
      else apiCall('check_ytdlp_update');
    });

    $('themeMiniGroup').addEventListener('click', (e) => {
      const btn = e.target.closest('[data-theme-val]');
      if (btn) switchTheme(btn.getAttribute('data-theme-val'));
    });
    $('langMiniGroup').addEventListener('click', (e) => {
      const btn = e.target.closest('[data-lang-val]');
      if (btn) switchLanguage(btn.getAttribute('data-lang-val'));
    });

    // Capture bar
    $('urlInput').addEventListener('input', onUrlInputChange);
    $('urlInput').addEventListener('keydown', (e) => {
      if (e.key === 'Enter') { e.preventDefault(); triggerPrimaryDownload(); }
    });
    $('btnPasteUrl').addEventListener('click', async () => {
      const res = await apiCall('read_clipboard');
      if (res && res.text) {
        $('urlInput').value = res.text;
        onUrlInputChange();
        $('urlInput').focus();
      } else {
        showToast(t('toastClipboardEmpty'), 'warning');
      }
    });
    $('btnPrimaryDownload').addEventListener('click', triggerPrimaryDownload);
    $('btnBatchAdd').addEventListener('click', () => openBatchModal());
    $('btnEmptyBatch').addEventListener('click', () => openBatchModal());
    $('btnInspectFormats').addEventListener('click', () => {
      const url = $('urlInput').value.trim();
      if (!url) { showToast(lang() === 'zh' ? '请先输入视频链接' : 'Please enter a URL first', 'warning'); return; }
      openFormatsModal(url);
    });

    // Filter toolbar
    $('filterTabs').addEventListener('click', (e) => {
      const tab = e.target.closest('[data-filter]');
      if (!tab) return;
      state.filter = tab.getAttribute('data-filter');
      renderFilterAndQueue();
    });
    $('chipQuality').addEventListener('click', () => {
      state.settingsTab = 'format';
      switchView('settings');
    });
    $('chipClearDone').addEventListener('click', async () => {
      await apiCall('clear_finished');
      state.selectedTaskIds.clear();
      renderFilterAndQueue();
      renderSidebarState();
    });
    $('chipDeleteSelected').addEventListener('click', async () => {
      const ids = [...state.selectedTaskIds];
      await apiCall('delete_tasks', ids);
      state.selectedTaskIds.clear();
      renderFilterAndQueue();
      renderSidebarState();
    });

    // Task list interactions
    $('taskList').addEventListener('click', (e) => {
      const actionBtn = e.target.closest('[data-task-action]');
      const card = e.target.closest('[data-task-id]');
      if (!card) return;
      const tid = card.getAttribute('data-task-id');
      if (actionBtn) {
        e.stopPropagation();
        handleTaskAction(actionBtn.getAttribute('data-task-action'), tid);
        return;
      }
      if (e.ctrlKey || e.metaKey) {
        if (state.selectedTaskIds.has(tid)) state.selectedTaskIds.delete(tid);
        else state.selectedTaskIds.add(tid);
      } else if (e.shiftKey && state.lastSelectedTaskId) {
        const cards = [...$('taskList').querySelectorAll('[data-task-id]')].map((el) => el.getAttribute('data-task-id'));
        const i1 = cards.indexOf(state.lastSelectedTaskId);
        const i2 = cards.indexOf(tid);
        if (i1 !== -1 && i2 !== -1) {
          const [lo, hi] = i1 < i2 ? [i1, i2] : [i2, i1];
          for (let i = lo; i <= hi; i++) state.selectedTaskIds.add(cards[i]);
        }
      } else {
        state.selectedTaskIds.clear();
        state.selectedTaskIds.add(tid);
      }
      state.lastSelectedTaskId = tid;
      renderFilterAndQueue();
    });

    $('taskList').addEventListener('dblclick', (e) => {
      const card = e.target.closest('[data-task-id]');
      if (card) handleTaskAction('folder', card.getAttribute('data-task-id'));
    });

    $('taskList').addEventListener('contextmenu', (e) => {
      const card = e.target.closest('[data-task-id]');
      if (!card) return;
      e.preventDefault();
      const tid = card.getAttribute('data-task-id');
      if (!state.selectedTaskIds.has(tid)) {
        state.selectedTaskIds.clear();
        state.selectedTaskIds.add(tid);
        renderFilterAndQueue();
      }
      showTaskContextMenu(e.clientX, e.clientY, tid);
    });

    $('taskContextMenu').addEventListener('click', (e) => {
      const btn = e.target.closest('[data-ctx]');
      if (!btn || btn.disabled) return;
      hideContextMenu();
      handleTaskAction(btn.getAttribute('data-ctx'), ctxTaskId);
    });
    document.addEventListener('click', (e) => {
      if (!e.target.closest('#taskContextMenu')) hideContextMenu();
    });

    // Accounts view
    $('btnOpenCookiesDir').addEventListener('click', () => apiCall('open_folder', 'cookies'));
    $('accountsGrid').addEventListener('click', (e) => {
      if (e.target.closest('#cardAddCustomSite')) { openAddSiteModal(); return; }
      const card = e.target.closest('[data-platform-id]');
      if (!card) return;
      const pid = card.getAttribute('data-platform-id');
      const plat = state.accounts.find((a) => a.id === pid);
      if (!plat) return;
      if (plat.logging_in) {
        showToast(lang() === 'zh' ? '登录窗口已打开，请先完成登录' : 'Login window is already open', 'warning');
        return;
      }
      if (!plat.logged_in && !plat.is_custom) {
        apiCall('account_login', plat.id);
      } else {
        openAccountActionsModal(plat);
      }
    });

    // Converter view
    const dz = $('convDropzone');
    dz.addEventListener('dragover', (e) => { e.preventDefault(); dz.classList.add('drag-over'); });
    dz.addEventListener('dragleave', () => dz.classList.remove('drag-over'));
    dz.addEventListener('drop', (e) => { e.preventDefault(); dz.classList.remove('drag-over'); });
    $('btnConvAddFiles').addEventListener('click', () => apiCall('pick_converter_files'));
    $('btnConvAddFolder').addEventListener('click', () => apiCall('pick_converter_folder'));
    $('btnConvRemove').addEventListener('click', () => {
      apiCall('converter_remove', [...state.converter.selectedIds]);
      state.converter.selectedIds.clear();
    });
    $('btnConvClear').addEventListener('click', () => {
      apiCall('converter_clear');
      state.converter.selectedIds.clear();
    });
    $('convCategoryTabs').addEventListener('click', (e) => {
      const btn = e.target.closest('[data-conv-cat]');
      if (!btn || state.converter.running) return;
      state.converter.category = btn.getAttribute('data-conv-cat');
      state.converter.presetIndex = 0;
      renderConverterView();
    });
    $('convPresetSelect').addEventListener('change', (e) => {
      state.converter.presetIndex = Number(e.target.value || 0);
    });
    $('convSameDirCheck').addEventListener('change', (e) => {
      state.converter.sameDir = e.target.checked;
      renderConverterView();
    });
    $('convCustomDirInput').addEventListener('input', (e) => {
      state.converter.customDir = e.target.value;
    });
    $('btnConvBrowseDir').addEventListener('click', async () => {
      const res = await apiCall('pick_directory', 'converter');
      if (res && res.ok && res.path) {
        state.converter.customDir = res.path;
        renderConverterView();
      }
    });
    $('convQueueList').addEventListener('click', (e) => {
      const row = e.target.closest('[data-conv-id]');
      if (!row) return;
      const cid = row.getAttribute('data-conv-id');
      if (state.converter.selectedIds.has(cid)) state.converter.selectedIds.delete(cid);
      else state.converter.selectedIds.add(cid);
      renderConverterView();
    });
    $('btnConvStart').addEventListener('click', async () => {
      const res = await apiCall(
        'converter_start',
        state.converter.category,
        state.converter.presetIndex,
        state.converter.sameDir,
        state.converter.customDir
      );
      if (res && !res.ok && res.error) showToast(res.error, 'warning');
    });
    $('btnConvStop').addEventListener('click', () => apiCall('converter_stop'));
    $('btnConvOpenOut').addEventListener('click', () => {
      const firstSel = [...state.converter.selectedIds][0] || '';
      apiCall('converter_open_folder', firstSel, state.converter.sameDir, state.converter.customDir);
    });

    // Settings view
    $('settingsSubTabs').addEventListener('click', (e) => {
      const b = e.target.closest('[data-stab]');
      if (!b) return;
      state.settingsTab = b.getAttribute('data-stab');
      renderSettingsView();
    });

    $('settingsBody').addEventListener('change', async (e) => {
      const el = e.target.closest('[data-setting]');
      if (!el) return;
      const key = el.getAttribute('data-setting');
      const val = el.type === 'checkbox' ? el.checked : el.value;
      state.settings[key] = val;
      if (key === 'language') {
        await switchLanguage(val);
        return;
      }
      await apiCall('update_settings', { [key]: val });
      if (key === 'no_playlist' || key === 'cookie_source') renderSettingsView();
      renderFilterAndQueue();
      onUrlInputChange();
    });

    $('settingsBody').addEventListener('click', async (e) => {
      const tCard = e.target.closest('[data-theme-card]');
      if (tCard) {
        await switchTheme(tCard.getAttribute('data-theme-card'));
        renderSettingsView();
        return;
      }
      if (e.target.closest('#btnSetPickOutput')) {
        const res = await apiCall('pick_directory', 'output');
        if (res && res.ok) { state.settings.output_dir = res.path; renderSettingsView(); }
      } else if (e.target.closest('#btnSetPickMusic')) {
        const res = await apiCall('pick_directory', 'music');
        if (res && res.ok) { state.settings.music_output_dir = res.path; renderSettingsView(); }
      } else if (e.target.closest('#btnSetPickCookies')) {
        const res = await apiCall('pick_cookies_file');
        if (res && res.ok) { state.settings.cookies_file = res.path; renderSettingsView(); onUrlInputChange(); }
      } else if (e.target.closest('#btnSettingsCheckUpd')) {
        if (state.versionInfo.has_update) openUpdatePromptModal(state.versionInfo);
        else apiCall('check_ytdlp_update');
      } else if (e.target.closest('#btnOpenRepo')) {
        apiCall('open_external_url', state.githubRepoUrl || 'https://github.com/Enzo-zo/LeroDrop');
      }
    });

    // Console drawer
    $('btnToggleConsole').addEventListener('click', () => { state.consoleOpen = !state.consoleOpen; renderConsoleAndStatus(); });
    $('btnCloseConsole').addEventListener('click', () => { state.consoleOpen = false; renderConsoleAndStatus(); });
    $('btnCopyLogs').addEventListener('click', async () => {
      const text = state.logs.map((l) => `${l.ts} ${l.text}`).join('\n');
      await apiCall('copy_text', text);
      showToast(t('toastCopied'), 'success');
    });
    $('btnClearLogs').addEventListener('click', async () => {
      await apiCall('clear_logs');
      state.logs = [];
      renderConsoleAndStatus();
    });

    // Modal close & copy-format delegation
    $('modalBackdrop').addEventListener('click', (e) => {
      if (e.target === $('modalBackdrop') || e.target.closest('[data-close-modal]')) {
        closeModal();
        return;
      }
      const copyBtn = e.target.closest('[data-copy-fmt]');
      if (copyBtn) {
        apiCall('copy_text', copyBtn.getAttribute('data-copy-fmt'));
        showToast(t('toastCopied'), 'success');
      }
    });

    // Global Keyboard Shortcuts
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape') {
        hideContextMenu();
        closeModal();
        return;
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        openCommandPalette();
        return;
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'b') {
        e.preventDefault();
        openBatchModal();
        return;
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'l') {
        e.preventDefault();
        state.consoleOpen = !state.consoleOpen;
        renderConsoleAndStatus();
        return;
      }
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
        e.preventDefault();
        $('btnToggleRail').click();
        return;
      }
      if (e.key === 'Delete' && state.view === 'downloads' && !document.activeElement.matches('input,textarea')) {
        if (state.selectedTaskIds.size > 0) $('chipDeleteSelected').click();
      }
    });
  }

  // ------------------------------------------------------------------ Backend Push Event Receiver
  window.__onBackendEvent = function (msg) {
    if (!msg || !msg.event) return;
    const { event, payload } = msg;

    if (event === 'task:added') {
      state.tasks.unshift(payload);
      if (payload.state === 'preparing' || payload.state === 'running') state.running = true;
      renderSidebarState();
      renderCaptureBar();
      renderFilterAndQueue();
    } else if (event === 'task:update') {
      const idx = state.tasks.findIndex((r) => r.id === payload.id);
      if (idx !== -1) state.tasks[idx] = payload;
      else state.tasks.unshift(payload);
      if (payload.state === 'running' || payload.state === 'preparing') {
        state.running = true;
        state.globalProgress = payload.pct || state.globalProgress;
      }
      renderCaptureBar();
      renderFilterAndQueue();
      renderConsoleAndStatus();
    } else if (event === 'tasks:sync') {
      state.tasks = Array.isArray(payload) ? payload : [];
      renderSidebarState();
      renderFilterAndQueue();
    } else if (event === 'download:finished') {
      state.running = false;
      renderCaptureBar();
      renderSidebarState();
      renderFilterAndQueue();
      renderConsoleAndStatus();
    } else if (event === 'log:append') {
      state.logs.push(payload);
      if (state.logs.length > 500) state.logs = state.logs.slice(-400);
      renderConsoleAndStatus();
    } else if (event === 'log:cleared') {
      state.logs = [];
      renderConsoleAndStatus();
    } else if (event === 'status:update') {
      state.statusText = payload.text || state.statusText;
      state.statusLevel = payload.level || state.statusLevel;
      if (typeof payload.progress === 'number') state.globalProgress = payload.progress;
      if (typeof payload.running === 'boolean') state.running = payload.running;
      renderCaptureBar();
      renderConsoleAndStatus();
    } else if (event === 'version:update') {
      state.versionInfo = payload;
      renderSidebarState();
      if (state.view === 'settings' && state.settingsTab === 'engine') renderSettingsView();
    } else if (event === 'updater:prompt') {
      openUpdatePromptModal(payload);
    } else if (event === 'deps:update') {
      state.deps = payload;
      if (state.view === 'settings' && state.settingsTab === 'engine') renderSettingsView();
    } else if (event === 'accounts:sync') {
      state.accounts = Array.isArray(payload) ? payload : [];
      renderSidebarState();
      renderAccountsView();
      onUrlInputChange();
    } else if (event === 'accounts:login_result') {
      if (payload.saved) showToast(`${payload.platform_name} ✓`, 'success');
      else if (payload.error) showToast(payload.error, 'error');
    } else if (event === 'converter:state') {
      Object.assign(state.converter, {
        running: payload.running,
        progress: payload.progress,
        status_text: payload.status_text,
        items: payload.items || [],
      });
      renderSidebarState();
      renderConverterView();
    } else if (event === 'converter:item') {
      const idx = state.converter.items.findIndex((i) => i.id === payload.id);
      if (idx !== -1) state.converter.items[idx] = payload;
      renderConverterView();
    } else if (event === 'converter:progress') {
      state.converter.progress = payload.progress || 0;
      state.converter.status_text = payload.status_text || '';
      renderConverterView();
    } else if (event === 'converter:log') {
      state.logs.push({ ts: new Date().toTimeString().slice(0, 8), text: payload.text, level: payload.level || 'info' });
      renderConsoleAndStatus();
    } else if (event === 'formats:result') {
      renderFormatsResult(payload);
    } else if (event === 'settings:updated') {
      state.settings = payload;
      renderAll();
    } else if (event === 'files:dropped') {
      const paths = (payload && payload.paths) || [];
      if (!paths.length) return;
      if (state.view === 'converter') {
        apiCall('converter_add_paths', paths);
      } else {
        const txtPath = paths.find((p) => p.toLowerCase().endsWith('.txt'));
        if (txtPath) {
          apiCall('read_text_file', txtPath).then((res) => {
            if (res && res.ok && res.text) openBatchModal(res.text);
          });
        } else {
          switchView('converter');
          apiCall('converter_add_paths', paths);
        }
      }
    }
  };

  // ------------------------------------------------------------------ Bootstrap
  let uiBooted = false;
  let bridgeHydrated = false;

  function bootDomOnce() {
    if (uiBooted) return;
    uiBooted = true;
    hydrateIcons();
    bindEvents();
  }

  async function init() {
    bootDomOnce();

    if (hasBridge()) {
      if (bridgeHydrated) return;
      bridgeHydrated = true;
      try {
        const initData = await apiCall('get_initial_state');
        if (initData) {
          state.appVersion = initData.app_version || 'V2.00';
          if (initData.github_repo_url) state.githubRepoUrl = initData.github_repo_url;
          state.settings = Object.assign({}, state.settings, initData.settings || {});
          state.effectiveTheme = initData.effective_theme || 'dark';
          state.tasks = initData.tasks || [];
          state.logs = initData.logs || [];
          state.versionInfo = initData.version_info || state.versionInfo;
          state.deps = initData.deps || state.deps;
          state.running = Boolean(initData.running);
          state.globalProgress = initData.global_progress || 0;
          state.statusText = initData.status_text || 'Ready';
          state.statusLevel = initData.status_level || 'success';
          state.accounts = initData.accounts || [];
          state.options = initData.options || state.options;
          if (initData.converter) {
            state.converter.items = initData.converter.items || [];
            state.converter.running = Boolean(initData.converter.running);
            state.converter.progress = initData.converter.progress || 0;
            state.converter.status_text = initData.converter.status_text || '';
          }
        }
        renderAll();
        window.__lerodropHydrated = true;
      } catch (e) {
        console.error('Failed to hydrate initial state:', e);
      }
      return;
    }

    if (isPreview && !window.__lerodropHydrated) {
      const d = createMockData(false);
      state.accounts = d.mockAccounts;
      state.tasks = d.mockTasks;
      state.converter.items = d.mockConv;
      state.logs = d.mockLogs;
      renderAll();
      window.__lerodropHydrated = true;
    }
  }

  window.addEventListener('DOMContentLoaded', () => {
    bootDomOnce();
    if (isPreview || hasBridge()) init();
  });
  window.addEventListener('pywebviewready', () => {
    init();
  });
})();
