# 便携包原生启动器（`GNU Radio 中文便携版.exe`）

作者：BA4VIL（业余无线电呼号）。

包根的 `GNU Radio 中文便携版.exe` 是便携包唯一的用户入口：**解压后双击它，直接打开中文 GRC（Qt 版）**，不弹控制台、不调用任何 `.cmd` 脚本。

## 行为

- 以 exe 所在目录为包根（支持中文与空格路径），在进程内设置与 `setenv.cmd` 完全相同的环境变量（`PATH / PYTHONHOME / PYTHONPATH / GRROOT / GR_PREFIX / GRC_BLOCKS_PATH / HOME / XDG_* / QT_* / TMP / TEMP` 等）。
- 以 `CREATE_NO_WINDOW` 启动 `bin\python.exe -u bin\gnuradio-companion.py --qt`；stdout/stderr 写入 `home\tmp\gnuradio-launcher.log`。
- 退出码非 0 时弹出消息框并附日志尾部，便于排查解压不完整、DLL 缺失等问题。
- 可选参数：`--gtk` 使用 GTK 版 GRC；把 `.py` 脚本拖到 exe 上会用包内 Python 在控制台运行（参数原样传递）。
- 图标与版本资源来自 `gnuradio.ico`、`launcher.manifest`（DPI 感知）、`launcher.rc`（产品名/作者 BA4VIL）。

## 构建

使用 MSYS2 **mingw32** 工具链（32 位 PE，仅依赖系统自带的 `KERNEL32.dll / USER32.dll / msvcrt.dll`，在 64 位 Windows 10/11 上可直接运行，并能正常启动 64 位包内 Python）：

```bat
set PATH=<msys64>\mingw32\bin;%PATH%
windres -c 65001 -O coff -F pe-i386 -i launcher.rc -o launcher.res
gcc -O2 -municode -mwindows -static -Wall -Wextra -o "GNU Radio 中文便携版.exe" launcher.c launcher.res
```

也可直接运行 `build.cmd`（在 ASCII 路径下构建，避免 windres 在非 ASCII 工作目录下预处理失败）。

产物复制到便携包根目录即生效；`tools/` 下的 `.cmd` 入口是等价的高级备用入口（GTK 版、Python 交互环境）。
