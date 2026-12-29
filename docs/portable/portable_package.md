# Windows 原生中文便携版说明

作者：BA4VIL（业余无线电呼号）。

目标：把 GNU Radio 3.10.12 做成 Windows 原生、解压即可运行的独立发行包，功能与上游一致（全部模块齐全），界面与模块库中文化；不依赖 MSYS2 / 系统 Python / 系统 Qt，也不写注册表或系统目录。

## 1. 发行包与结构

便携包名：`GNU Radio 3.10.12 中文便携版.zip`（解压得到同名文件夹，约 236.8 MB，16,947 个文件 / 16,955 个 zip 条目含 8 个空目录占位，解压约 697 MB）。打包时排除 `home/` 运行数据与 `__pycache__` / `*.pyc`：首次导入现场编译字节码，实测不影响模块导入与流图。

下载位置：因超过 Gitee 单文件 100 MB 与发行版附件 200 MB 上限，zip 按 80 MiB 分三卷放在仓库 `download/` 目录（`GNU Radio 3.10.12 中文便携版.zip.001` / `.002` / `.003`），合并方法（7-Zip 直接解压 `.001`，或 `copy /b` / `cat` 拼接）与 SHA-256 校验值见 `download/README.md`。

```
GNU Radio 3.10.12 中文便携版/
  GNU Radio 中文便携版.exe 唯一用户入口：双击直接打开中文 GRC（Qt 版），无控制台窗口、不依赖脚本
  使用说明.txt
  tools/                   命令行备用入口（高级/可选）：启动 GRC (Qt).cmd、启动 GRC (GTK).cmd、Python 交互环境.cmd
  grctl.cmd                AI / 脚本接入层 CLI 入口（单 JSON 输出）
  grctl_mcp.cmd            MCP 外壳入口（stdio JSON-RPC 2.0）
  grctl/                   接入层源码副本（gblocks/ggraph/gcompiler/grunner/runner_entry/cli/util/mcp_server）
  skill/gnuradio-portable/ 教 AI 使用本包的技能（SKILL.md + references/cli|mcp|workflow|troubleshooting.md）
  docs/portable/           grctl CLI / MCP 冻结接口文档、Windows 稳定性与 HackRF 文档及第三方补丁（patches/）
  setenv.cmd               GRROOT/PATH/PYTHONHOME/GR_PREFIX/XDG_*/GR_CONF_*/GRC_BLOCKS_PATH/QT_*/GTK 等
  bin/   近 200 个 DLL（含 libhackrf.dll、libSoapySDR.dll）+ hackrf_info/sweep/transfer.exe + python.exe + gnuradio-companion.py
  lib/   Python 3.14 stdlib + site-packages（numpy/scipy/matplotlib/PyQt5/gnuradio/grc/QDarkStyle 3.2.3）+ girepository + SoapySDR/modules0.9/libHackRFSupport.dll
  share/ grc 块定义（中文）、examples（含随包例程 wireless_demod、radar_demos）、icons、glib schemas、gtk 数据
  etc/ include/ plugins/ home/
```

## 2. 启动与路径

- **用户入口**：包根 `GNU Radio 中文便携版.exe` 是原生 Win32 启动器（`portable_launcher/launcher.c`，32 位、仅依赖 KERNEL32/USER32/msvcrt，静态链接）。双击后以自身目录为包根，在进程内设置与 `setenv.cmd` 完全相同的环境变量，再以 `CREATE_NO_WINDOW` 启动 `bin\python.exe -u bin\gnuradio-companion.py --qt`，stdout/stderr 重定向到 `home\tmp\gnuradio-launcher.log`；失败时弹出消息框并附日志尾部。可选参数：`--gtk` 用 GTK 版 GRC；把 `.py` 脚本拖到 exe 上会用包内 Python 在控制台运行。`tools/` 下的 `.cmd` 入口仅为高级/脚本备用，与启动器等价。
- `setenv.cmd` 用 `GRROOT=%~dp0` 推导全部路径，设 `PYTHONHOME=%GRROOT%`、`GR_PREFIX=%GRROOT%`、`GRC_BLOCKS_PATH`、`HOME/XDG_*`、`TMP/TEMP=%GRROOT%\home\tmp`；另设 `PYTHONUTF8=1` / `PYTHONIOENCODING=utf-8`。
- **中文 / 空格安装路径（原生 UTF-8，无别名）**：早期方案在 `%PUBLIC%` 下建 ASCII 目录联接来绕开路径问题；现在改为**直接支持任意 Unicode 路径**，不建联接、不写包外目录：
  - 运行时新增 `gnuradio-runtime/lib/utf8_env.h`：`gr::detail::env_utf8(name)` 在 Windows 下用 `MultiByteToWideChar(CP_UTF8)` → `_wgetenv` → `WideCharToMultiByte(CP_UTF8)` 读环境变量，非 Windows 走 `getenv`。
  - `constants.cc.in`（`GR_PREFIX`）、`sys_paths.cc`（TMP/HOME/APPDATA/GR_PREFS_PATH/XDG_* 等）改用 `env_utf8`；`prefs.cc` 的 `option_to_env()` 返回 thread_local UTF-8 字符串（修掉 `GR_CONF_*` 以 ANSI/GBK 传给 Python 造成 GRC `UnicodeDecodeError` 的问题）。
  - `prefs.cc`、`file_sink_base.cc`、`file_source_impl.cc`、`fft.cc`、`gr-trellis/fsm.cc`、`gr-trellis/interleaver.cc`、`gr-fec/alist.cc`、`gr-fec/fec_mtrx_impl.cc`、`gr-iio/device_source_impl.cc` 的文件打开改为宽字符路径（`_wfopen` / `_wopen` / `std::ifstream{fspath}`）。
  - `gr-blocks/lib/wavfile_sink_impl.cc`、`wavfile_source_impl.cc` 经新增的 `gr-blocks/lib/wavfile_sf_open.h`（Windows 下 UTF-8 → UTF-16 调 libsndfile `sf_wchar_open`）打开 WAV，中文路径可正常读写音频（无线解调例程在中文路径下输出 WAV 即依赖此项）。
  - `gr-fft/lib/fft.cc` 的 FFTW wisdom 锁文件改用 `_wopen` 与宽字符 `boost::interprocess::file_lock`（并让 `lock_wisdom()` 在初始化抛异常时释放互斥锁）：中文路径下 FFT 块（OFDM 环回、频谱等）不会再报 `Failed to create FFTW wisdom lockfile`。
  - `setenv.cmd` 删除了调用 `etc/portable_root.py` 建联接的整段；该脚本不再被引用，并在 `build_zip.py` 中排除，不再随 zip 分发（仅开发 stage 中保留为旧方案遗留）。
  - 实测：中文+空格路径副本（无联接）下 `import gnuradio`、`blocks.file_source/file_sink` 中文文件名读写、GRC Qt 离屏启动 30 s 存活、`grctl.cmd info` 返回原生中文 `blocks_dir` 全部通过。
- 包内 Python 3.14（MSYS2 UCRT 构建）的 `os.path.normpath` 输出正斜杠（`os.path.sep == '/'`），涉及路径比较时按 `normcase` 归一化。
- `setenv.cmd` 里 `for /f` 调用带引号的命令必须写 `call "..."`，否则 cmd 会吃掉首尾引号。

## 3. 中文化范围

- 模块名称（`.block.yml` 的 `title`/`label`/`name`）：全部 582 个块；包含 Socket PDU / TUNTAP PDU / RFNoC FFT / RFNoC F15 等补齐项，扫描结果 0 个纯英文标题。
- 16 个 `.tree.yml` 顶层分类全部中文。
- 模块文档 `documentation`：175 个带文档的块中 173 个含中文译文（段落级整段重译）；剩下 `iio_attr_sink` / `iio_attr_source` 仅有 wiki URL，无需译。
- `option_labels` 下拉选项：178 文件、224 行、554 个标签实例；含拉丁字母的剩余项为技术符号（QPSK/64QAM/APSK、速率、设备名、公式等），有意保留。
- 参数 `label`：52 处词义型标签补译（43 文件）；纯数学符号保留或加中文注。
- 断言提示（asserts）：qtgui_freq_sink_x / qtgui_sink_x / qtgui_waterfall_sink_x 已译。
- 示例 `.grc`：230 个示例中 422 个文件、570 行 options 的 title/description/category 已译（作者/版权/`[GRC Hier Blocks]` 保留；4 条多行截断描述与专有名称保留原文）。
- GRC Qt 界面全中文：菜单/工具栏/状态栏/右键菜单、模块库与搜索框（分类/块标题/参数标签/文档）、流程图标签与撤销栈、变量编辑器（导入/变量/表头）、示例浏览器、树外（OOT）模块浏览器、Wiki 标签页；**首选项对话框**（`available_preferences.yml` 的类别/条目/提示/枚举选项与运行时标签页、保存/取消按钮）；**模块属性对话框**（参数分组标签页 常规/高级/字段/配置/射频选项/前端校正/触发/滤波器/可选/发射 1/发射 2，参数类型标注如 [复浮点]/[整数]/[枚举]，确定/取消/在编辑器中打开/选择编辑器，数据文件选择框）；**控制台/日志输出框**（窗口标题、菜单、日志级别短名 调/信/警/错/严 与长名 调试/信息/警告/错误/严重）；错误与警告对话框及表头；「关于」「参与社区」「帮助」「类型」「快捷键」信息框；保存提示框（保存/放弃/取消）；数据类型显示名（复浮点 32 位、整数 8 位、比特、异步消息等）；core 层的校验错误消息（端口连接、类型、表达式求值、参数校验等）。翻译实现：仓库新增完整 `zh_CN/LC_MESSAGES/grc.po` + `grc.mo`（155 条目、154 个 `_()` 消息，全部有中文译文），Qt 标准按钮与多行/日志/错误文本直接写中文；已核对源码中 154 个 `_()` key 全部命中词表。
- 作者呼号 `BA4VIL` 展示（只在点开「关于」/信息处可见，窗口标题等显眼位置不放）：GRC Qt「关于」对话框（标题与正文）、启动欢迎横幅；GTK「关于」对话框；exe 版本资源 CompanyName；`tools/Python 交互环境.cmd` 欢迎行；`grctl info` / `--version` / `--help`；MCP `initialize` 的 `instructions` 与 `serverInfo`；包内 `使用说明.txt`、`README`、`docs/`、`skill/`。窗口标题（GRC Qt/GTK、`tools/启动 GRC (Qt).cmd`、`tools/启动 GRC (GTK).cmd`）不含呼号。
- 校验：577+ 个 `.block.yml` 与 460 个 `.grc` 全部 `yaml.safe_load` 通过；GRC 自身 `Platform.build_library()`（含 jsonschema 校验）`BLOCKS 582 / ERR_MSGS 0`。

## 4. 实测坑（已在包内修好）

1. `import gnuradio.video_sdl` 在只有 `stage\bin` 在 PATH 时挂死（PyInit 阶段卡住）；定位为只需把 `SDL3.dll` 放进 `bin\`（SDL2 在该目录也无用），挂死消失、导入 0.5 s 内完成。原因未完全追到（依赖表无直接引用，属动态加载/加载顺序问题），但可稳定复现与消除。
2b. GRC Qt 深色主题依赖 `qdarkstyle`（MIT，纯 Python + QSS 资源）：此前包内未带，启动即报「未找到 QDarkstyle，深色模式已禁用。」「无法应用深色主题，请确认已安装 QDarkStyle。」并退回浅色。现已随 `lib/python3.14/site-packages` 附带 QDarkStyle 3.2.3（其依赖 `qtpy` 包内已有）；包内 Python 3.14 / PyQt5 5.15.19 实测 `import qdarkstyle` 与 `load_stylesheet()` 正常（样式表约 54 KB），GRC Qt 启动后为深色界面、控制台无主题警告。`make_portable.py` 同步加入两项（`qdarkstyle` 与 `QDarkStyle-3.2.3.dist-info`）复制步骤。
2. `fec.cc_decoder` 的硬判决输入约定：`extended_decoder` 内部 `float_to_uchar(scale=48, bias=128)`，输入软比特必须是 -1 / +1（对应 80 / 176），给 0 / 1 会得到全错或 0 输出；`blocks.char_to_float(vlen, scale)` 实际是 `out = in / scale`（scale=0.5 才是 ×2）；流式 cc 解码器有 1 帧 history，喂 N 帧只出 N-1 帧。

## 5. AI / 脚本接入层

- `grctl`：CLI JSON 内核，覆盖 582 个块的检索/查看、`.grc` 新建/加块/改参数/删块/连线/断线/校验/生成、后台流图会话起停/状态/列表/等待/日志/vector_sink 采样；所有命令 stdout 单个 JSON。详见 `grctl_cli_v1.md`。
- `grctl-mcp`：纯标准库 stdio JSON-RPC 2.0 外壳，固定 7 个工具；响应默认上限 48 KiB，超限落盘并返回合法截断信封；MCP 层新增 `USAGE / TIMEOUT / INTERNAL`，CLI 错误码原样透传。详见 `grctl_mcp_v1.md`。
- **AI 使用技能**：`skill/gnuradio-portable/`（仓库根同名目录，便携包根亦带一份）——`SKILL.md` 给标准 8 步工作流与硬规则（no_gui、tap 仅 vector_sink、端口类型、参数 id、未知 key 提示、勿按进程名杀进程），`references/` 下 `cli.md`（子命令与 JSON 字段）、`mcp.md`（7 工具 schema 与调用序列）、`workflow.md`（端到端可复制示例）、`troubleshooting.md`（错误码与高频坑）。冻结接口文档随包放在 `docs/portable/`，以便 AI 客户端在解压包内直接查阅。
- **面向 AI 的可用性改进**：未知块 key 的 `NOT_FOUND` / `INVALID_BLOCK` 错误消息附加相近 key（`difflib`）与 `blocks list --search` 提示；参数写错列出可用参数 id；`grctl --help` 末尾给出 9 步典型流程与硬规则；MCP `instructions` 改写为带顺序的典型流程与限制提醒。错误码与工具 schema 不变。

## 6. 验收结果

| 项目 | 结果 |
| --- | --- |
| 模块导入 + 版本探测 | PROBE_OK（gnuradio/gr/blocks/qtgui/uhd/soapy/gi Gtk/PyQt5/numpy/scipy/matplotlib/grc） |
| 真实流图 4 条 | FLOW_OK：filter、file sink/source、trellis viterbi（224 bit, mismatch=0）、fec cc（4 帧→3 帧, mismatch=0） |
| 跨模块冒烟 8 项 | BLOCKS_OK：analog/channels/fft/dtv/wavelet/vocoder/pdu/filter |
| GRC Qt / GTK 离屏启动 | GRC_ALIVE（15 s 存活；block paths 指向包内原生路径 `share/gnuradio/grc/blocks`） |
| 中文化后重打 zip 复测（中文+空格新路径） | PROBE_OK、FLOW_OK、BLOCKS_OK（8/8）、GRC Platform `BLOCKS 582 / ERR_MSGS 0`；GRC_ALIVE ×2 |
| 原生 UTF-8 路径改造后复测（中文+空格路径副本，无任何联接） | `import gnuradio` / `gr.version()==3.10.12.0`；`blocks.file_source`/`file_sink` 中文文件名读写一致；GRC Qt 离屏 30 s 存活；`grctl.cmd info` 返回原生中文 `blocks_dir`（不经过 `%PUBLIC%`） |
| 解压即用入口（新 zip 解压到中文+空格路径，`tests/test_extract_ready.py`） | `grctl.cmd` 全流程（info / blocks list 中文关键词 / show / graph new+add+connect+validate+generate / run start --tap / wait / tap / log / status / 未知 key 提示）；包根 `GNU Radio 中文便携版.exe` 双击直接打开 GRC Qt（真窗口标题为中文且不含呼号，另测离屏）；`tools/Python 交互环境.cmd` 拖入 `.py` 与交互 REPL；`tools/启动 GRC (GTK).cmd` 离屏存活；`skill/gnuradio-portable/` 与 `docs/portable/` 在包根存在；全程不创建任何联接或 `target.txt` |
| 旧版 ASCII 联接遗留 | 不再创建、不再使用；`%PUBLIC%\GNU_Radio_3.10.12_Portable` 若由旧包创建过可手动删除（不占数据） |
| GRC Qt 真实窗口 | 正常 GUI 启动 30 s 存活且出现窗口标题「GNU Radio 流程图编辑器（GRC 中文版）」（不含呼号）；PrintWindow 截图核对主窗口菜单/工具栏/模块库/搜索框/控制台/变量编辑器/标签页均为中文，控制台输出为中文日志；运行时导出首选项对话框全部 46 条文本均为中文 |
| 双击即用（包根 exe） | 模拟双击 `GNU Radio 中文便携版.exe`（中文+空格路径）：无控制台窗口，3–30 s 内出现中文 GRC Qt 窗口（标题「GNU Radio 流程图编辑器（GRC 中文版）」），进程存活；环境与 `setenv.cmd` 一致；失败弹框带日志 |
| 作者呼号展示（BA4VIL） | `grctl info`/`--version` 含 `author`/`callsign`=`BA4VIL`；`--help` 含作者行；MCP `initialize` 的 `serverInfo` 含 `author`/`callsign`、`instructions` 含作者；GRC Qt 离屏欢迎横幅与「关于」对话框含 `BA4VIL`，窗口标题不含；GTK `show_about` 设置作者注释；exe 版本资源、`tools/Python 交互环境.cmd` 欢迎行、`使用说明.txt` 含 `BA4VIL` |
| Windows 运行稳定性 + HackRF One（20 Msps） | 空闲 30 s min 比例 0.9996、8 忙等负载 15 s min 0.9997、长跑 60 s + 4 忙等 min 0.9996，`sO=0`；启停 16 次正常、停止后进程优先级恢复 `NORMAL`；`set_thread_name` 错误刷屏消除（详见 `windows_stability.md` §6） |
| `grctl` A1–A10 | 37 PASS / 0 FAIL（最终改动后在 stage 复跑）；解压路径复测见上 |
| `grctl-mcp` B1–B12 | 54 PASS / 0 FAIL（最终改动后在 stage 复跑）；解压路径复测见上 |

## 7. Windows 稳定性与 HackRF 支持

- 运行库：`thread.cc`（SetThreadDescription、线程优先级、亲和掩码修复）、`realtime_impl.cc`（不再抬到 REALTIME/TIME_CRITICAL）、`scheduler_tpb.cc` / `tpb_thread_body.cc`（运行期引用计数守护：1 ms 定时器分辨率、关 EcoQoS、进程/线程优先级提升、停止还原）、`gr-soapy`（每次读前重置 flags/time_ns、`sO` 限流）。
- 第三方补丁（`docs/portable/patches/`）：SoapyHackRF 重启残留状态与虚假唤醒；libhackrf `TRANSFER_COUNT` 4→8。
- 配置项在 `home\.config\gnuradio\config.conf` 的 `[Windows]` 段：`stability`（默认 true）、`timer_resolution_ms`（默认 1）、`process_priority`（默认 above_normal）、`thread_priority`（默认 above_normal）；不写即默认开启。
- HackRF：包内 `bin\libhackrf.dll`、`hackrf_info/sweep/transfer.exe`、`lib\SoapySDR\modules0.9\libHackRFSupport.dll`，GRC 专用块「Soapy HackRF 输入」（`soapy_hackrf_source`）；Windows 需自行绑定 WinUSB 驱动（如 Zadig），详见 `docs/portable/windows_stability.md`。

## 8. 无线解调工作例程（FM / AM / NBFM / 航空 AM / WiFi / LTE / ADS-B）

便携包 `share/gnuradio/examples/wireless_demod/`（仓库 `examples/wireless_demod/`）随包附带 11 个 GRC 流图 + 2 个 Python 脚本，GRC「示例浏览器」中自动出现为 **无线解调例程** 分组。完整说明见包内 `share/gnuradio/examples/wireless_demod/README.md`（仓库 `examples/wireless_demod/README.md`），要点：

- **FM / AM 广播（完整解调）**：`fm_broadcast_hackrf.grc`（默认 104.0 MHz，2.4 Msps → 480 kHz 中频 → 48 kHz 音频，Qt 射频频谱 / 瀑布图 / 音频频谱）、`am_broadcast_hackrf.grc`（默认 1197 kHz，2.4 Msps → 240 kHz 中频 → 包络检波 → 48 kHz 音频）；另有离线文件解调图 `fm_broadcast_file.grc` / `am_broadcast_file.grc`。
- **NBFM / 航空 VHF AM / ADS-B 监视（新增 3 图）**：`nbfm_hackrf.grc`（默认 433.92 MHz，2.4 Msps → 240 kHz 中频 → `analog.nbfm_rx` 鉴频 tau 75 µs / ±5 kHz 最大频偏 → 48 kHz 音频）、`airband_am_hackrf.grc`（默认 121.5 MHz 航空应急频率，可调 118–136.975 MHz，AM 包络检波收听）、`adsb_1090_monitor.grc`（默认 1090 MHz，20 Msps `sc8` 频谱 + 瀑布图监视，只做监视、不解码 Mode S/ADS-B 报文）。
- **WiFi / 4G LTE（物理层 OFDM 环回 + 频段监视）**：`wifi_80211_ofdm_loopback.grc`（802.11a/g 数值：64 点 FFT、16 采样 CP、48 数据 + 4 导频子载波、BPSK 帧头、QPSK 载荷、扰码、AWGN）与 `lte_ofdm_downlink_loopback.grc`（LTE 风格下行：15 kHz 间隔、1.92 Msps、128 点 FFT、普通 CP 9 采样、6 个资源块、参考符号）；`wifi_2g4_monitor.grc`（默认 2437 MHz）与 `lte_band_monitor.grc`（默认 1890 MHz）用 20 Msps 8 位 IQ（`sc8`，经「整数字节转复数」转回复浮点显示）显示频谱 + 瀑布图。
- **脚本**：`demo_broadcast_offline.py` 合成 1 kHz 单音 FM/AM 演示 IQ 并按离线图解调、校验主音与电平；`verify_examples.py` 一键自检全部例程（离线演示、11 个 `.grc` 校验与生成、离线图实跑、两个 OFDM 环回收发字节一致，共 16 项）。
- **边界**：FM/AM 是完整广播解调（FM 为单声道，不做立体声解码）；NBFM 不含 CTCSS/亚音或数字模式（DMR/FT8 等）；航空 AM 只做包络检波收听（航空频段严禁发射）；WiFi/LTE 例程不包含 MAC/协议栈解码（完整 802.11 收包需 gr-ieee802-11 OOT，LTE 协议解码需 srsRAN / OpenAirInterface 等，便携包不含）；ADS-B 例程只做频谱监视，报文解码需 dump1090 / readsb / gr-adsb 等外部工具；全部为接收流程，不含发射。
- **实测**：FM 104.0 MHz 为实测最强台（55.8 dB），AM 1197 kHz 最强（比本底高约 27 dB）；离线演示输出 48 kHz WAV 主频 1000.0 Hz（FM RMS −9.9 dBFS、AM −17.5 dBFS，无削波）；两个 OFDM 环回均正确恢复 50 字节载荷；4 个原有 Qt 实时/监视图接 HackRF One 离屏各运行约 8 s 无报错；新增的 3 个实时图（NBFM / 航空 AM / ADS-B 监视）已完成 GRC 校验与代码生成，实际接收需接 HackRF 现场验证；`verify_examples.py` 16/16 通过（stage 与解压包内均实测）。

## 9. 雷达探测工作例程（CW / LFM / FMCW / 距离-多普勒）

便携包 `share/gnuradio/examples/radar_demos/`（仓库 `examples/radar_demos/`）随包附带 3 个 GRC 流图 + 3 个 Python 脚本，GRC「示例浏览器」中自动出现为 **雷达探测例程** 分组。全部为**离线数值仿真**，用复正弦 / Chirp 向量合成发射与回波，不驱动任何硬件、不涉及射频发射。完整说明见包内 `share/gnuradio/examples/radar_demos/README.md`（仓库 `examples/radar_demos/README.md`），要点：

- **CW 多普勒测速**：`cw_doppler_radar.grc`——基带 10 kHz、射频 2.4 GHz、目标 20 m/s（理论多普勒 ≈ 320 Hz），发射与回波共轭混频 + 1 kHz 低通 + 4096 点 FFT（Blackman-Harris 窗）；实测峰值 bin 27 → 19.76 m/s（真值 20）。
- **LFM 脉冲压缩 / 匹配滤波测距**：`pulse_lfm_matched_filter.grc`——10 MHz 采样、脉冲 100 样点（10 µs）、带宽 2 MHz（距离分辨率 75 m）、PRI 1000 样点；回波延迟 300 样点加高斯噪声，共轭翻转脉冲匹配滤波；实测峰值样点 399 → 4496.9 m。
- **FMCW 双目标测距**：`fmcw_radar_range_fft.grc`——20 MHz 采样、每 chirp 2000 样点、扫频 8 MHz（距离分辨率 18.75 m）；两目标 75 m / 150 m（延迟 10 / 20 样点，幅度 0.6），差拍 FFT 峰值 bin 4 / bin 8 → 74.9 m / 149.9 m，幅度比 0.60。
- **FMCW 2D 距离-多普勒**：`fmcw_range_doppler_map.py`（numpy + matplotlib）——24 GHz、64 chirp × 512 采样、200 MHz 带宽，三目标加噪声，二维 FFT + 峰值检测，输出距离-多普勒热力图 PNG（`--outdir` 可指定输出目录，默认写脚本目录）；实测三目标全部匹配（误差在 1.5 个分辨单元内）。
- **SAR 点目标成像**：`sar_point_target_imaging.py`（numpy + matplotlib）——正侧视条带 SAR，10 GHz 载频、100 MHz 带宽（距离分辨率 1.50 m）、2 µs LFM 脉冲、PRF 1000 Hz、256 脉冲（合成孔径 25.6 m，方位分辨率约 0.29 m）；5 个目标位于 480–520 m、方位 ±9 m，距离压缩（Hann 窗）+ 方位匹配滤波（无 RCMC：最大徙动 0.52 m < 1 个距离单元）→ 峰值检测，实测 5 个目标全部匹配真值并输出 SAR 图像 PNG（`--outdir` 可指定输出目录）。
- **自检**：`verify_examples.py` 8/8 通过（3 个 `.grc` 校验与生成、3 个流图运行并核对峰位/物理量、2D 脚本子进程与 PNG、SAR 脚本子进程与 PNG）；中间产物写 `<包根>\home\tmp\radar_demo_check\`，不写例程目录。雷达实测说明已由助手在便携包内实际运行确认（离线 CPU 仿真；SAR PNG 900×600 目视核对 5 目标与真值重合、背景约 −45 dB）。

## 10. 已知边界

- `grctl` / `grctl-mcp` 的 `run start` 只支持 `generate_options: no_gui`；tap 只支持 `blocks_vector_sink_x`（长流积累内存，长跑请用 file sink）。
- GRC 3.10.12 自身很宽松：未知块 id 静默丢弃、悬空连接只打 traceback 仍生成 `.py`；`grctl` 在 validate/generate 前加了结构预检，返回 `COMPILE_ERROR`。
- 停止流图不用控制台信号（`CREATE_NO_WINDOW` 下不可靠），改为写 `stop_request.json` 轮询优雅停，5 s 未退或 `--force` 才 `taskkill /PID <pid> /T /F` 自己的进程树。
- 所有运行态文件写在状态目录（默认 `./.grctl/`）；MCP 裁剪落盘文件只增不删，v1 不自动清理。
- 首次运行 GRC / Python 略慢（现场编译字节码 + 杀软扫描），之后正常。

## 11. English Summary

The portable distribution is a self-contained Windows folder (about 236.8 MB zipped, ~697 MB extracted) with bundled Python 3.14, Qt5/PyQt5, QDarkStyle 3.2.3, GTK, 195 DLLs, all 582 GNU Radio blocks and full Chinese localization. Any path works, including Chinese characters and spaces, natively: the GNU Radio runtime was patched to read environment variables and open files as UTF-8 via wide-character Windows APIs (`utf8_env.h`, `_wfopen`/`_wopen`/`std::filesystem::path`), so no ASCII junction alias is created any more (including the FFTW wisdom lockfile, opened with `_wopen` plus a wide-char file lock, and WAV files via `sf_wchar_open`). The single user entry is the native launcher `GNU Radio 中文便携版.exe` at the package root: unzip and double-click it to open the Chinese GRC (Qt) directly, with no console window and no `.cmd` script involved (a small 32-bit Win32 launcher built with mingw32, sources in `portable_launcher/`; `.cmd` entries under `tools/` are advanced fallbacks). It includes a JSON-only `grctl` CLI kernel, a stdlib stdio MCP server (`grctl-mcp`, 7 fixed tools), and a `skill/gnuradio-portable/` skill folder (SKILL.md + references for CLI, MCP, workflow and troubleshooting) that teaches AI clients to use the package; the frozen interface specs are shipped in `docs/portable/` inside the package. The callsign `BA4VIL` is kept only in places reached by opening About/info (About dialog, startup welcome banner, the Python REPL banner, `grctl info`/`--version`/`--help`, MCP `initialize` `instructions` and `serverInfo.title/author/callsign`, and package docs); window titles do not show it. Windows stability and HackRF support are covered in `docs/portable/windows_stability.md`: runtime fixes for thread naming/priority/affinity, real-time scheduling, a reference-counted flowgraph runtime guard (timer resolution, EcoQoS, priority lift, restored on stop, configurable via `[Windows]` in `config.conf`), gr-soapy overflow rate-limiting, SoapyHackRF and libhackrf patches; the package bundles libhackrf, `hackrf_info/sweep/transfer`, SoapyHackRF and gr-soapy, and a HackRF One at 20 Msps measured min output ratio 0.9996–0.9997 with zero overflows across idle, loaded and 60 s soak runs, plus 16 clean start/stop cycles. It also ships wireless demodulation examples under `share/gnuradio/examples/wireless_demod/` (11 GRC flowgraphs + 2 Python scripts, listed in the GRC Example Browser): real-time HackRF FM/AM broadcast receivers (default 104.0 MHz / 1197 kHz), NBFM voice (default 433.92 MHz, 75 µs tau, ±5 kHz deviation), aviation VHF AM (default 121.5 MHz), offline FM/AM file demodulators, 802.11a/g and LTE-style OFDM PHY loopbacks, 2.4 GHz WiFi / LTE band monitors and a 1090 MHz ADS-B spectrum monitor at 20 Msps using 8-bit IQ (`sc8`); `verify_examples.py` passes 16/16 (the three new GUI graphs pass GRC validation and code generation and need a HackRF One for live reception checks). WiFi and LTE examples are PHY-level loopbacks plus spectrum monitors, not full protocol decoders; the ADS-B graph is a spectrum monitor only (no Mode S decoding).

Radar detection examples ship under `share/gnuradio/examples/radar_demos/` (3 GRC flowgraphs + 3 Python scripts, listed in the GRC Example Browser): CW Doppler velocity (peak bin 27 → 19.76 m/s vs. 20 m/s truth), LFM pulse compression / matched-filter ranging (peak sample 399 → 4496.9 m), FMCW dual-target ranging (bins 4/8 → 74.9 / 149.9 m vs. 75 / 150 m), a 2D range-Doppler Python demo (64 chirps × 512 samples, 24 GHz / 200 MHz, three targets matched, PNG heatmap output), and a SAR point-target imaging Python demo (range-Doppler algorithm, 10 GHz / 100 MHz, 256 pulses, five targets matched, range/azimuth Hann windows, no RCMC, PNG image output); `verify_examples.py` passes 8/8 and was actually re-run and confirmed inside the package (offline CPU simulation; the SAR image was visually checked). All radar examples are offline numerical simulations and do not transmit. Verified on a Chinese+space path copy without any junction: `import gnuradio`, Chinese-named file_source/file_sink I/O, GRC Qt offscreen alive for 30 s, and `grctl.cmd info` returning the native Chinese `blocks_dir`. `grctl` 37/37 and `grctl-mcp` 54/54 were re-run and passed on the stage after the final AI-usability changes (error hints, `grctl --help` epilog, MCP instructions), and the updated extraction test (fresh zip on a Chinese+space path, no junction created) passed end to end.
