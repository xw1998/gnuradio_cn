/*
 * GNU Radio 3.10.12 Windows 中文便携版 —— 单文件启动器（作者：BA4VIL）
 *
 * 双击本 exe 直接打开中文 GRC（Qt 版），不显示控制台窗口、不依赖任何脚本。
 * 原理：以自身所在目录为包根，设置与 setenv.cmd 完全相同的便携环境变量，
 *       然后以 CREATE_NO_WINDOW 方式启动 bin\python.exe -u bin\gnuradio-companion.py --qt。
 * 失败时弹出消息框并显示日志尾部（日志：home\tmp\gnuradio-launcher.log）。
 *
 * 可选参数：
 *   --gtk            使用 GTK 版 GRC
 *   <script.py> ...  用包内 Python 在控制台运行指定脚本
 */
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <shellapi.h>
#include <stdio.h>
#include <wchar.h>

#define ROOT_MAX 1024
#define CMD_MAX 32768

static wchar_t g_root[ROOT_MAX];     /* with trailing backslash */
static wchar_t g_root_ns[ROOT_MAX];  /* without trailing backslash */
static const wchar_t *g_title = L"GNU Radio 3.10.12 中文便携版（BA4VIL）";

static void die(const wchar_t *msg)
{
    MessageBoxW(NULL, msg, g_title, MB_OK | MB_ICONERROR);
    ExitProcess(1);
}

static void join_path(wchar_t *out, size_t cap, const wchar_t *a, const wchar_t *b)
{
    size_t na = wcslen(a);
    int need_sep = (na > 0 && a[na - 1] != L'\\' && a[na - 1] != L'/');
    _snwprintf(out, cap - 1, L"%ls%ls%ls", a, need_sep ? L"\\" : L"", b);
    out[cap - 1] = 0;
}

static void set_env_path(const wchar_t *name, const wchar_t *suffix)
{
    wchar_t buf[ROOT_MAX + 128];
    if (suffix && suffix[0])
        join_path(buf, ROOT_MAX + 128, g_root_ns, suffix);
    else
        _snwprintf(buf, ROOT_MAX + 127, L"%ls", g_root_ns);
    buf[sizeof(buf) / sizeof(buf[0]) - 1] = 0;
    SetEnvironmentVariableW(name, buf);
}

static void set_env_literal(const wchar_t *name, const wchar_t *value)
{
    SetEnvironmentVariableW(name, value);
}

static void ensure_dir(const wchar_t *p)
{
    CreateDirectoryW(p, NULL);
}

/* append one Windows command-line argument, quoting if needed */
static void append_arg(wchar_t *buf, size_t cap, const wchar_t *arg)
{
    size_t len = wcslen(buf);
    if (len > 0 && len + 2 < cap) {
        buf[len++] = L' ';
        buf[len] = 0;
    }
    if (len + 4 >= cap)
        return;
    int need_quote = (arg[0] == 0);
    for (const wchar_t *p = arg; *p; ++p) {
        if (*p == L' ' || *p == L'\t' || *p == L'"')
            need_quote = 1;
    }
    if (!need_quote) {
        wcscat(buf, arg);
        return;
    }
    buf[len++] = L'"';
    size_t bs = 0;
    for (const wchar_t *p = arg; *p; ++p) {
        if (*p == L'\\') {
            bs++;
        } else if (*p == L'"') {
            for (size_t i = 0; i < bs * 2 + 1 && len + 1 < cap; ++i)
                buf[len++] = L'\\';
            bs = 0;
            if (len + 1 < cap)
                buf[len++] = L'"';
        } else {
            for (size_t i = 0; i < bs && len + 1 < cap; ++i)
                buf[len++] = L'\\';
            bs = 0;
            if (len + 1 < cap)
                buf[len++] = *p;
        }
    }
    for (size_t i = 0; i < bs * 2 && len + 1 < cap; ++i)
        buf[len++] = L'\\';
    if (len + 1 < cap)
        buf[len++] = L'"';
    buf[len] = 0;
}

static int ends_with_ci(const wchar_t *s, const wchar_t *suffix)
{
    size_t ns = wcslen(s), nx = wcslen(suffix);
    if (nx > ns)
        return 0;
    return _wcsicmp(s + ns - nx, suffix) == 0;
}

static void setup_env(void)
{
    /* Mirrors setenv.cmd: every path is relative to the package root. */
    WCHAR sysroot[512];
    if (!GetEnvironmentVariableW(L"SystemRoot", sysroot, 512))
        wcscpy(sysroot, L"C:\\Windows");

    wchar_t pathbuf[ROOT_MAX + 512];
    _snwprintf(pathbuf, ROOT_MAX + 511,
               L"%ls\\bin;%ls\\system32;%ls\\System32\\Wbem;%ls\\System32\\WindowsPowerShell\\v1.0",
               g_root_ns, sysroot, sysroot, sysroot);
    pathbuf[ROOT_MAX + 511] = 0;
    set_env_literal(L"PATH", pathbuf);

    set_env_path(L"GRROOT", L"");
    set_env_path(L"PYTHONHOME", L"");
    set_env_path(L"PYTHONPATH", L"lib\\python3.14\\site-packages");
    set_env_literal(L"PYTHONUTF8", L"1");
    set_env_literal(L"PYTHONIOENCODING", L"utf-8");
    set_env_path(L"GR_PREFIX", L"");
    set_env_path(L"GR_CONF_GRC_GLOBAL_BLOCKS_PATH", L"share\\gnuradio\\grc\\blocks");
    set_env_path(L"GRC_BLOCKS_PATH", L"share\\gnuradio\\grc\\blocks");
    set_env_path(L"GR_CONF_GRC_EXAMPLES_PATH", L"share\\gnuradio\\examples");
    set_env_path(L"GR_CONF_MODTOOL_NEWMOD_PATH", L"share\\gnuradio\\modtool\\templates\\gr-newmod");
    set_env_path(L"HOME", L"home");
    set_env_path(L"XDG_CONFIG_HOME", L"home\\.config");
    set_env_path(L"XDG_CACHE_HOME", L"home\\.cache");
    set_env_path(L"XDG_STATE_HOME", L"home\\.local\\state");
    set_env_path(L"XDG_DATA_HOME", L"home\\.local\\share");
    set_env_path(L"XDG_DATA_DIRS", L"share");
    set_env_path(L"GR_PREFS_PATH", L"home\\.config\\gnuradio");
    set_env_path(L"GR_CACHE_PATH", L"home\\.cache\\gnuradio");
    set_env_path(L"GR_STATE_PATH", L"home\\.local\\state\\gnuradio");
    set_env_path(L"MPLCONFIGDIR", L"home\\.config\\matplotlib");
    set_env_path(L"GRC_HIER_PATH", L"home\\grc");
    set_env_path(L"GI_TYPELIB_PATH", L"lib\\girepository-1.0");
    set_env_path(L"GDK_PIXBUF_MODULE_FILE", L"lib\\gdk-pixbuf-2.0\\2.10.0\\loaders.cache");
    set_env_path(L"GDK_PIXBUF_MODULEDIR", L"lib\\gdk-pixbuf-2.0\\2.10.0\\loaders");
    set_env_path(L"GSETTINGS_SCHEMA_DIR", L"share\\glib-2.0\\schemas");
    set_env_path(L"QT_PLUGIN_PATH", L"plugins");
    set_env_path(L"QT_QPA_PLATFORM_PLUGIN_PATH", L"plugins\\platforms");
    set_env_path(L"FONTCONFIG_FILE", L"etc\\fonts\\fonts.conf");
    set_env_path(L"FONTCONFIG_PATH", L"etc\\fonts");
    set_env_literal(L"LANG", L"zh_CN.UTF-8");
    set_env_literal(L"LC_ALL", L"zh_CN.UTF-8");
    set_env_path(L"TMP", L"home\\tmp");
    set_env_path(L"TEMP", L"home\\tmp");
    /* Do not leak host Python settings into the bundled runtime. */
    SetEnvironmentVariableW(L"PYTHONSTARTUP", NULL);
}

static void show_failure(const wchar_t *log_path, DWORD rc)
{
    wchar_t msg[4096];
    wchar_t tail[3000];
    tail[0] = 0;

    HANDLE h = CreateFileW(log_path, GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
                           NULL, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
    if (h != INVALID_HANDLE_VALUE) {
        LARGE_INTEGER size;
        if (GetFileSizeEx(h, &size) && size.QuadPart > 0) {
            long keep = 2800;
            LONGLONG off = size.QuadPart > keep ? size.QuadPart - keep : 0;
            LARGE_INTEGER pos;
            pos.QuadPart = off;
            SetFilePointerEx(h, pos, NULL, FILE_BEGIN);
            char raw[3000];
            DWORD got = 0;
            if (ReadFile(h, raw, sizeof(raw) - 1, &got, NULL) && got > 0) {
                raw[got] = 0;
                /* skip a partial first line when we cut the file */
                if (off > 0) {
                    char *nl = strchr(raw, '\n');
                    if (nl)
                        memmove(raw, nl + 1, strlen(nl + 1) + 1);
                }
                MultiByteToWideChar(CP_UTF8, 0, raw, -1, tail, (int)(sizeof(tail) / sizeof(tail[0])));
            }
        }
        CloseHandle(h);
    }

    _snwprintf(msg, 4095,
               L"GNU Radio 未能正常启动（退出码 %lu）。\n\n日志文件：\n%ls\n\n%ls",
               rc, log_path, tail[0] ? tail : L"（日志为空，请检查解压是否完整）");
    msg[4095] = 0;
    MessageBoxW(NULL, msg, g_title, MB_OK | MB_ICONERROR);
}

int wmain(int argc, wchar_t **argv)
{
    /* 1) Locate the package root from the exe path. */
    DWORD n = GetModuleFileNameW(NULL, g_root, ROOT_MAX);
    if (n == 0 || n >= ROOT_MAX)
        die(L"无法确定启动器所在目录。");
    wchar_t *slash = wcsrchr(g_root, L'\\');
    if (!slash)
        die(L"无法确定启动器所在目录。");
    slash[1] = 0;
    _snwprintf(g_root_ns, ROOT_MAX - 1, L"%ls", g_root);
    size_t rl = wcslen(g_root_ns);
    if (rl > 0 && g_root_ns[rl - 1] == L'\\')
        g_root_ns[rl - 1] = 0;

    /* 2) Sanity check the package layout. */
    wchar_t python[ROOT_MAX], script[ROOT_MAX], missing[ROOT_MAX + 256];
    join_path(python, ROOT_MAX, g_root_ns, L"bin\\python.exe");
    join_path(script, ROOT_MAX, g_root_ns, L"bin\\gnuradio-companion.py");
    if (GetFileAttributesW(python) == INVALID_FILE_ATTRIBUTES) {
        _snwprintf(missing, ROOT_MAX + 255,
                   L"未找到 %ls。\n请把整个压缩包完整解压后再运行本程序（不要只复制 exe）。", python);
        die(missing);
    }
    if (GetFileAttributesW(script) == INVALID_FILE_ATTRIBUTES) {
        _snwprintf(missing, ROOT_MAX + 255,
                   L"未找到 %ls。\n请把整个压缩包完整解压后再运行本程序。", script);
        die(missing);
    }

    /* 3) Prepare the portable home directory and environment. */
    wchar_t dir[ROOT_MAX], tmpdir[ROOT_MAX], logpath[ROOT_MAX];
    join_path(dir, ROOT_MAX, g_root_ns, L"home");
    ensure_dir(dir);
    join_path(tmpdir, ROOT_MAX, g_root_ns, L"home\\tmp");
    ensure_dir(tmpdir);
    join_path(logpath, ROOT_MAX, g_root_ns, L"home\\tmp\\gnuradio-launcher.log");
    setup_env();

    /* 4) Decide mode: GRC (default) or running a dropped .py script in a console. */
    int script_mode = 0;
    if (argc > 1 && ends_with_ci(argv[1], L".py"))
        script_mode = 1;
    int use_gtk = 0;
    for (int i = 1; i < argc; ++i) {
        if (_wcsicmp(argv[i], L"--gtk") == 0)
            use_gtk = 1;
    }

    static wchar_t cmd[CMD_MAX];
    cmd[0] = 0;
    append_arg(cmd, CMD_MAX, python);
    append_arg(cmd, CMD_MAX, L"-u");
    if (script_mode) {
        for (int i = 1; i < argc; ++i)
            append_arg(cmd, CMD_MAX, argv[i]);
    } else {
        append_arg(cmd, CMD_MAX, script);
        if (!use_gtk)
            append_arg(cmd, CMD_MAX, L"--qt");
        for (int i = 1; i < argc; ++i)
            append_arg(cmd, CMD_MAX, argv[i]);
    }

    /* 5) Start the bundled Python. */
    HANDLE hLog = INVALID_HANDLE_VALUE, hNul = INVALID_HANDLE_VALUE;
    STARTUPINFOW si;
    PROCESS_INFORMATION pi;
    ZeroMemory(&si, sizeof(si));
    si.cb = sizeof(si);
    DWORD flags = 0;

    if (script_mode) {
        flags = CREATE_NEW_CONSOLE;
    } else {
        SECURITY_ATTRIBUTES sa;
        ZeroMemory(&sa, sizeof(sa));
        sa.nLength = sizeof(sa);
        sa.bInheritHandle = TRUE;
        hLog = CreateFileW(logpath, FILE_WRITE_DATA | FILE_APPEND_DATA,
                           FILE_SHARE_READ | FILE_SHARE_WRITE, &sa, CREATE_ALWAYS,
                           FILE_ATTRIBUTE_NORMAL, NULL);
        hNul = CreateFileW(L"NUL", GENERIC_READ, FILE_SHARE_READ | FILE_SHARE_WRITE,
                           &sa, OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, NULL);
        si.dwFlags = STARTF_USESTDHANDLES | STARTF_USESHOWWINDOW;
        si.wShowWindow = SW_SHOWNORMAL;
        si.hStdInput = hNul;
        si.hStdOutput = hLog;
        si.hStdError = hLog;
        flags = CREATE_NO_WINDOW;
    }
    ZeroMemory(&pi, sizeof(pi));

    BOOL ok = CreateProcessW(python, cmd, NULL, NULL, script_mode ? FALSE : TRUE,
                             flags, NULL, g_root_ns, &si, &pi);
    if (!ok) {
        DWORD err = GetLastError();
        wchar_t emsg[1024];
        _snwprintf(emsg, 1023, L"无法启动 GNU Radio（错误码 %lu）。\n%ls", err, cmd);
        emsg[1023] = 0;
        die(emsg);
    }

    WaitForSingleObject(pi.hProcess, INFINITE);
    DWORD rc = 0;
    GetExitCodeProcess(pi.hProcess, &rc);
    CloseHandle(pi.hThread);
    CloseHandle(pi.hProcess);
    if (hLog != INVALID_HANDLE_VALUE)
        CloseHandle(hLog);
    if (hNul != INVALID_HANDLE_VALUE)
        CloseHandle(hNul);

    if (rc != 0) {
        if (script_mode) {
            wchar_t emsg[512];
            _snwprintf(emsg, 511, L"脚本运行结束，退出码 %lu。", rc);
            emsg[511] = 0;
            MessageBoxW(NULL, emsg, g_title, MB_OK | MB_ICONWARNING);
        } else {
            show_failure(logpath, rc);
        }
    }
    return (int)rc;
}
