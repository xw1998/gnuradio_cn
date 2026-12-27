# Windows 原生中文便携版说明

目标：把 GNU Radio 3.10.12 做成 Windows 原生、解压即可运行的独立发行包，功能与上游一致（全部模块齐全），界面与模块库中文化；不依赖 MSYS2 / 系统 Python / 系统 Qt，也不写注册表或系统目录。

## 1. 发行包与结构

便携包名：`GNU Radio 3.10.12 中文便携版.zip`（解压得到同名文件夹，约 235.4 MB，16,409 个文件 / 16,417 个 zip 条目含 8 个空目录占位，解压约 875 MB）。打包时排除 `home/` 运行数据与 `__pycache__` / `*.pyc`：首次导入现场编译字节码，实测不影响模块导入与流图。

```
GNU Radio 3.10.12 中文便携版/
  启动 GRC (Qt).cmd        推荐入口：Qt 版中文 GRC
  启动 GRC (GTK).cmd       GTK 版中文 GRC
  Python 交互环境.cmd      带好全部环境变量的 Python 命令行（可拖 .py 脚本运行）
  grctl.cmd                AI / 脚本接入层 CLI 入口（单 JSON 输出）
  grctl_mcp.cmd            MCP 外壳入口（stdio JSON-RPC 2.0）
  grctl/                   接入层源码副本（gblocks/ggraph/gcompiler/grunner/runner_entry/cli/util/mcp_server）
  setenv.cmd               GRROOT/PATH/PYTHONHOME/GR_PREFIX/XDG_*/GR_CONF_*/GRC_BLOCKS_PATH/QT_*/GTK 等
  使用说明.txt
  bin/   195 个 DLL + python.exe + gnuradio-companion.py
  lib/   Python 3.14 stdlib + site-packages（numpy/scipy/matplotlib/PyQt5/gnuradio/grc）+ girepository
  share/ grc 块定义（中文）、examples、icons、glib schemas、gtk 数据
  etc/ include/ plugins/ home/
```

## 2. 启动与路径

- `setenv.cmd` 用 `GRROOT=%~dp0` 推导全部路径，设 `PYTHONHOME=%GRROOT%`、`GR_PREFIX=%GRROOT%`、`GRC_BLOCKS_PATH`、`HOME/XDG_*`、`TMP/TEMP=%GRROOT%\home\tmp`。
- **非 ASCII（中文）安装路径**：MinGW libstdc++ 在 classic "C" locale 下窄字符串转宽字符失败，导致 `libgnuradio-runtime.dll` 的 DllMain 抛异常 → `DLL load failed while importing gr_python`。处理方式：`etc/portable_root.py` 在 `setenv.cmd` 启动时被包内 Python 调用——若 `GRROOT` 全 ASCII 原样返回；否则在 `%PUBLIC%\GNU_Radio_3.10.12_Portable\root` 建立指向包目录的目录联接（`_winapi.CreateJunction`，无需管理员），并在同目录 `target.txt` 记录当前目标；所有环境变量改用 ASCII 别名。每次启动用 `os.readlink` 校验联接实际指向（按 `normcase(normpath)` 规范化比较，忽略斜杠方向与大小写）——一致则直接复用；移动包、重新解压或 `target.txt` 丢失会自动删除旧联接并重指、更新 `target.txt`。若 `%PUBLIC%` 本身含非 ASCII 字符，退回系统 `C:\Users\Public`（联接基路径也需全 ASCII）。
- 包内 Python 3.14（MSYS2 UCRT 构建）的 `os.path.normpath` 输出正斜杠（`os.path.sep == '/'`），所以 `target.txt` 中路径为正斜杠；联接目标由系统返回反斜杠，比较前统一规范化。
- `setenv.cmd` 里 `for /f` 调用带引号的命令必须写 `call "..."`，否则 cmd 会吃掉首尾引号。

## 3. 中文化范围

- 模块名称（`.block.yml` 的 `title`/`label`/`name`）：全部 582 个块；包含 Socket PDU / TUNTAP PDU / RFNoC FFT / RFNoC F15 等补齐项，扫描结果 0 个纯英文标题。
- 16 个 `.tree.yml` 顶层分类全部中文。
- 模块文档 `documentation`：175 个带文档的块中 173 个含中文译文（段落级整段重译）；剩下 `iio_attr_sink` / `iio_attr_source` 仅有 wiki URL，无需译。
- `option_labels` 下拉选项：178 文件、224 行、554 个标签实例；含拉丁字母的剩余项为技术符号（QPSK/64QAM/APSK、速率、设备名、公式等），有意保留。
- 参数 `label`：52 处词义型标签补译（43 文件）；纯数学符号保留或加中文注。
- 断言提示（asserts）：qtgui_freq_sink_x / qtgui_sink_x / qtgui_waterfall_sink_x 已译。
- 示例 `.grc`：230 个示例中 422 个文件、570 行 options 的 title/description/category 已译（作者/版权/`[GRC Hier Blocks]` 保留；4 条多行截断描述与专有名称保留原文）。
- GRC 界面菜单/工具栏/对话框：102 条 gettext 译文（`zh_CN/LC_MESSAGES/grc.mo`）。
- 校验：577+ 个 `.block.yml` 与 460 个 `.grc` 全部 `yaml.safe_load` 通过；GRC 自身 `Platform.build_library()`（含 jsonschema 校验）`BLOCKS 582 / ERR_MSGS 0`。

## 4. 实测坑（已在包内修好）

1. `import gnuradio.video_sdl` 在只有 `stage\bin` 在 PATH 时挂死（PyInit 阶段卡住）；定位为只需把 `SDL3.dll` 放进 `bin\`（SDL2 在该目录也无用），挂死消失、导入 0.5 s 内完成。原因未完全追到（依赖表无直接引用，属动态加载/加载顺序问题），但可稳定复现与消除。
2. `fec.cc_decoder` 的硬判决输入约定：`extended_decoder` 内部 `float_to_uchar(scale=48, bias=128)`，输入软比特必须是 -1 / +1（对应 80 / 176），给 0 / 1 会得到全错或 0 输出；`blocks.char_to_float(vlen, scale)` 实际是 `out = in / scale`（scale=0.5 才是 ×2）；流式 cc 解码器有 1 帧 history，喂 N 帧只出 N-1 帧。

## 5. AI / 脚本接入层

- `grctl`：CLI JSON 内核，覆盖 582 个块的检索/查看、`.grc` 新建/加块/改参数/删块/连线/断线/校验/生成、后台流图会话起停/状态/列表/等待/日志/vector_sink 采样；所有命令 stdout 单个 JSON。详见 `grctl_cli_v1.md`。
- `grctl-mcp`：纯标准库 stdio JSON-RPC 2.0 外壳，固定 7 个工具；响应默认上限 48 KiB，超限落盘并返回合法截断信封；MCP 层新增 `USAGE / TIMEOUT / INTERNAL`，CLI 错误码原样透传。详见 `grctl_mcp_v1.md`。

## 6. 验收结果

| 项目 | 结果 |
| --- | --- |
| 模块导入 + 版本探测 | PROBE_OK（gnuradio/gr/blocks/qtgui/uhd/soapy/gi Gtk/PyQt5/numpy/scipy/matplotlib/grc） |
| 真实流图 4 条 | FLOW_OK：filter、file sink/source、trellis viterbi（224 bit, mismatch=0）、fec cc（4 帧→3 帧, mismatch=0） |
| 跨模块冒烟 8 项 | BLOCKS_OK：analog/channels/fft/dtv/wavelet/vocoder/pdu/filter |
| GRC Qt / GTK 离屏启动 | GRC_ALIVE（15 s 存活；日志 block paths 指向包内 ASCII 别名 `share/gnuradio/grc/blocks`） |
| 中文化后重打 zip 复测（中文+空格新路径） | PROBE_OK、FLOW_OK、BLOCKS_OK（8/8）、GRC Platform `BLOCKS 582 / ERR_MSGS 0`；GRC_ALIVE ×2 |
| 解压即用入口（新 zip 解压到中文+空格路径） | 首次启动（独立 ASCII `PUBLIC`）建 `GNU_Radio_3.10.12_Portable\root` 联接并写 `target.txt`；`Python 交互环境.cmd` 拖入 `.py` 运行输出 OK_PY、交互 REPL 输出 REPL_OK；GRC Qt / GTK 离屏存活（30 s+，GTK 日志含中文 GRC banner）；`grctl.cmd info` 经别名返回 `ok:true` |
| 移动包后重指向 | 包改名到新路径后启动：联接自动指向新目标、`target.txt` 更新、`grctl` 与 GRC Qt 正常；再次启动复用同一联接（`stat` inode/ctime 不变） |
| GRC Qt 真实窗口 | 正常 GUI 启动 30 s 存活且出现窗口标题「GNU Radio 流程图编辑器（GRC 中文版）」 |
| `grctl` A1–A10 | 37 PASS / 0 FAIL（stage 与解压路径各一次） |
| `grctl-mcp` B1–B12 | 54 PASS / 0 FAIL（stage 与解压路径各一次） |

## 7. 已知边界

- `grctl` / `grctl-mcp` 的 `run start` 只支持 `generate_options: no_gui`；tap 只支持 `blocks_vector_sink_x`（长流积累内存，长跑请用 file sink）。
- GRC 3.10.12 自身很宽松：未知块 id 静默丢弃、悬空连接只打 traceback 仍生成 `.py`；`grctl` 在 validate/generate 前加了结构预检，返回 `COMPILE_ERROR`。
- 停止流图不用控制台信号（`CREATE_NO_WINDOW` 下不可靠），改为写 `stop_request.json` 轮询优雅停，5 s 未退或 `--force` 才 `taskkill /PID <pid> /T /F` 自己的进程树。
- 所有运行态文件写在状态目录（默认 `./.grctl/`）；MCP 裁剪落盘文件只增不删，v1 不自动清理。
- 首次运行 GRC / Python 略慢（现场编译字节码 + 杀软扫描），之后正常。

## 8. English Summary

The portable distribution is a self-contained Windows folder (about 235 MB zipped, ~875 MB extracted) with bundled Python 3.14, Qt5/PyQt5, GTK, 195 DLLs, all 582 GNU Radio blocks and full Chinese localization. Any path works, including Chinese characters and spaces, via an ASCII directory-junction alias under `%PUBLIC%` managed by `etc/portable_root.py`. It includes a JSON-only `grctl` CLI kernel and a stdlib stdio MCP server (`grctl-mcp`, 7 fixed tools). Verified: PROBE_OK / FLOW_OK / BLOCKS_OK, GRC Qt and GTK offscreen alive, `grctl` 37/37 and `grctl-mcp` 54/54 on both stage and a fresh Chinese+space extraction path. The extraction-ready entry points were also tested end to end on a fresh extraction of the zip in a Chinese+space path: dropped .py script and REPL via `Python 交互环境.cmd`, GRC Qt/GTK launchers (including a real Qt window title), junction creation under an isolated ASCII `PUBLIC`, and automatic junction repointing plus `target.txt` update after moving the package.
