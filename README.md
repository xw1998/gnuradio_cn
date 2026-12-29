# GNU Radio 3.10.12 · Windows 原生中文便携版

独立修改与发行项目：基于 GNU Radio 3.10.12.0 源码与运行时，面向 Windows 10/11 提供**全量中文化、解压即用、不改系统环境**的安装包，并提供面向脚本 / AI 客户端的 `grctl` CLI 与 `grctl-mcp`（MCP）接入层。

作者：BA4VIL（业余无线电呼号）。呼号只放在需要点开才能看到的位置：「关于」对话框、启动欢迎横幅、`tools/Python 交互环境.cmd` 欢迎行、`grctl info` / `--version` / `--help`、MCP `initialize` 以及包内文档；窗口标题等显眼位置不显示呼号。

> 说明：本仓库**不是**上游官方 GNU Radio 仓库的镜像，也不是简单 fork；上游源码树保留用于从源码构建与二次开发，发行形态与上游不同。原项目版权与许可证见 `COPYING`（GPLv3）。

## 界面截图

以下截图均由便携包内的 GNU Radio 3.10.12 中文便携版（Windows 原生、中文界面）实际启动后截取：

**中文 GRC 流程图编辑器（Qt 版）**——全中文模块库与菜单、拖放式流程图编辑、变量编辑器：

![GRC 中文界面](docs/screenshots/grc_editor.png)

**运行中的信号观测窗口**——同一流图运行时弹出的 Qt GUI 时域波形、功率谱与瀑布图（双音 + 噪声，离线仿真）：

![运行中的 Qt GUI 观测窗口](docs/screenshots/qtgui_running.png)

## 功能特性

- **全量模块中文化**：582 个 GRC 块的中文标题 / 分类 / 文档 / 参数标签 / option_labels / 230 个示例 `.grc` 的标题与描述全部中文化；GRC Qt 界面全中文——菜单/工具栏、模块库、变量编辑器、示例浏览器、OOT 浏览器、Wiki 标签页、**首选项（设置参数）**、**模块属性对话框（参数分组标签页与类型标注）**、**控制台/日志输出框（中文日志级别）**、错误与警告对话框、关于/帮助/保存提示框，以及 core 层校验错误消息（`zh_CN/LC_MESSAGES/grc.mo` 155 条目，源码 `_()` key 全命中）。
- **Windows 原生、解压即用**：便携包自带 Python 3.14、Qt5/PyQt5、GTK、所有 195 个运行时 DLL 与 582 个块，不依赖 MSYS2、系统 Python、系统 Qt，也不写注册表；**任意路径（含中文与空格）原生运行**——GNU Radio 运行库已改为按 UTF-8 处理环境变量与文件路径，不建 ASCII 联接、不写 `%PUBLIC%`。
- **功能完整**：所有模块均可导入，GRC（Qt/GTK）可用；硬件相关模块（audio / iio / soapy / uhd / video_sdl）按是否有设备决定实际运行或给出明确原因。
- **Windows 运行稳定性**：修复 MinGW 下 `set_thread_name` 刷错、线程优先级与 CPU 亲和掩码、实时调度误抬到 `REALTIME_PRIORITY_CLASS`；流图运行期间启用带引用计数的守护（1 ms 定时器分辨率、关 EcoQoS、进程/线程优先级提升，停止后还原，可在 `config.conf` 关闭）；gr-soapy 重置状态并限流 `sO`；SoapyHackRF 修复重启残留状态与虚假唤醒；libhackrf 在飞传输翻倍到 8。详见 `docs/portable/windows_stability.md`。
- **内置 HackRF 支持**：便携包自带 libhackrf（含稳定性补丁）、`hackrf_info/sweep/transfer` 命令行与 SoapyHackRF 模块，GRC 中直接使用「Soapy HackRF 输入」块；Windows 下需用 WinUSB 驱动绑定设备（如 Zadig）。20 Msps + CPU 负载实测 min 输出比 0.9997、无溢出。
- **无线解调工作例程**：仓库 `examples/wireless_demod/`（便携包内 `share/gnuradio/examples/wireless_demod/`，GRC 示例浏览器「无线解调例程」分组）附带 11 个 GRC 流图 + 2 个 Python 脚本——FM / AM 广播实时解调（HackRF，Qt 射频频谱 / 瀑布图 / 音频频谱，声卡播放）、NBFM 窄带调频（433.92 MHz）、航空 VHF AM（121.5 MHz）、离线 FM / AM 文件解调、802.11a/g 与 LTE 风格 OFDM 物理层环回、2.4 GHz WiFi / LTE 频段 / 1090 MHz ADS-B 20 Msps `sc8` 频谱监视；`verify_examples.py` 一键自检 16/16 通过（新增 3 个 Qt 实时图已完成校验与代码生成，实际接收需接 HackRF 现场验证）。详见 `examples/wireless_demod/README.md`。
- **雷达探测工作例程**：仓库 `examples/radar_demos/`（便携包内 `share/gnuradio/examples/radar_demos/`，GRC 示例浏览器「雷达探测例程」分组）附带 3 个 GRC 流图 + 3 个 Python 脚本——CW 多普勒测速（峰值 bin 27 → 19.76 m/s，真值 20）、LFM 脉冲压缩匹配滤波测距（峰值样点 399 → 4496.9 m）、FMCW 双目标测距（bin 4/8 → 74.9 / 149.9 m，真值 75 / 150）、64 chirp × 512 采样二维距离-多普勒处理（三目标全部匹配，输出 PNG 热力图）、SAR 点目标成像（距离-多普勒算法，10 GHz / 100 MHz / 256 脉冲，5 目标全部匹配，输出 PNG 图像）；全部为离线数值仿真，不驱动硬件、不涉及射频发射；`verify_examples.py` 一键自检 8/8 通过（含助手在便携包内实际运行的实测说明）。详见 `examples/radar_demos/README.md`。
- **`grctl`（CLI JSON 内核）**：所有能力（查块、建图、改图、校验、生成、后台运行、日志、vector_sink 采样）都是子命令，stdout 恰为一个 JSON 对象，错误码冻结；37 项验收全绿。
- **`grctl-mcp`（MCP 外壳）**：纯标准库 stdio JSON-RPC 2.0，固定 7 个工具（`gr_info / gr_blocks_search / gr_block_show / gr_graph / gr_run / gr_run_log / gr_tap`），超长响应会写入文件并返回不超过上限的 JSON `preview` 信封；54 项验收全绿。
- **AI 技能文件夹**：`skill/gnuradio-portable/`（仓库根与便携包根各一份）——`SKILL.md` + `references/`（CLI、MCP、端到端示例、排错），教 AI 客户端正确使用 `grctl` 与 `grctl-mcp`。
- **源码可改可验**：提供 Windows 源码构建、增量编译、安装、验证闭环说明与实测踩坑记录。

## 快速开始

### 1. 解压双击即用（无需任何设置）

1. 下载并合并便携包：`GNU Radio 3.10.12 中文便携版.zip`（约 236.8 MB）超过 Gitee 单文件与发行版附件上限，按 80 MiB 分三卷放在仓库 **`download/`** 目录（`.zip.001` / `.zip.002` / `.zip.003`）。用 7-Zip 直接解压 `.zip.001`，或按 `download/README.md` 用 `copy /b` / `cat` 合并成一个 zip（合并后 SHA-256 `ad123cde26b1bc9851193de1f8f5373be1a8db5a531c8058b998a6be54d50d93`），再解压到任意目录——中文或带空格的路径都可以。
2. 双击文件夹里的 **`GNU Radio 中文便携版.exe`**，中文 GRC 图形界面直接打开，即可使用。

不需要安装 MSYS2 / Python / Qt / GTK，不需要打开命令行，不需要运行任何脚本，也不需要管理员权限。首次启动会稍慢（生成字节码缓存），之后正常；整个文件夹可以随意移动、复制、改名，移动后再双击 exe 照样可用。

> 路径说明：便携包的 GNU Radio 运行库已改为**原生 UTF-8**（环境变量用 `gr::detail::env_utf8` 宽字符读取，文件打开用 `_wfopen`/`_wopen`/`std::filesystem::path`），所以中文与空格路径可以直接运行，**不会**在 `%PUBLIC%` 下建任何 ASCII 目录联接或 `target.txt`。（旧版曾在 `C:\Users\Public\GNU_Radio_3.10.12_Portable` 留过联接，可手动删除，本包不再使用。）

便携包结构（普通使用只需要 exe 和 `使用说明.txt`）：

```
GNU Radio 3.10.12 中文便携版/
  GNU Radio 中文便携版.exe   双击它 —— 直接打开中文 GRC（Qt 版）
  使用说明.txt
  bin/ lib/ share/ etc/ include/ plugins/ home/
  --- 以下是高级 / 可选，普通使用不用管 ---
  tools/                     命令行备用入口（GRC GTK 版、Python 交互环境）
  grctl.cmd / grctl_mcp.cmd  AI 与脚本接口（CLI 单个 JSON 输出 / MCP stdio）
  grctl/                     接入层源码副本
  skill/gnuradio-portable/   给 AI 使用的技能（SKILL.md + references/）
  docs/portable/             grctl CLI / MCP 冻结接口文档
  setenv.cmd                 环境初始化（exe 内置同样的环境；tools 下脚本调用它）
```

### 2. 高级：`grctl` CLI 示例（可选，普通使用不需要）


在包根或任意工作目录调用 `<包根>\grctl.cmd`：

```text
grctl.cmd info
grctl.cmd blocks list --search 加法 --limit 5
grctl.cmd blocks show blocks_add_xx --section params
grctl.cmd graph new demo.grc --id demo --title "演示"
grctl.cmd graph add demo.grc --key variable --name samp_rate --param value=32000
grctl.cmd graph validate demo.grc
grctl.cmd graph generate demo.grc
grctl.cmd run start demo.grc
grctl.cmd run status <session>
grctl.cmd run stop <session>
```

所有命令 stdout 为单个 JSON：成功 `{"ok":true,...}`；失败 `{"ok":false,"error":{"code","message","details"}}`。错误码：`USAGE / NOT_FOUND / INVALID_PARAM / INVALID_BLOCK / COMPILE_ERROR / UNSUPPORTED / RUN_FAILED / INVALID_TAP / INTERNAL`。

### 3. MCP 客户端配置

```json
{
  "mcpServers": {
    "gnuradio": {
      "command": "<解压后的包根>\\grctl_mcp.cmd",
      "args": [],
      "cwd": "<项目工作目录>"
    }
  }
}
```

`cwd` 是相对路径与会话状态目录（默认 `<cwd>\.grctl`）的基准。环境变量可按需设置：`GRCTL_STATE_DIR`、`GRCTL_MCP_MAX_BYTES`（默认 49152）、`GRCTL_MCP_CALL_TIMEOUT`（默认 120 s）、`GRCTL_MCP_CMD`。

### 4. 让 AI 用起来（skill 文件夹）

`skill/gnuradio-portable/` 是按 AgentSkills 规范编写的技能文件夹（便携包根也有同名副本）：

```
skill/gnuradio-portable/
  SKILL.md                     标准 8 步工作流 + 硬规则（no_gui、tap 仅 vector_sink、端口类型、参数 id、未知 key 提示、勿按进程名杀进程）
  references/cli.md            grctl 全部子命令、参数、JSON 字段速查
  references/mcp.md            7 个 MCP 工具 schema、客户端配置、裁剪与超时、典型调用序列
  references/workflow.md       端到端可复制示例（信号源→节流→加常量→向量接收器）与常用配方
  references/troubleshooting.md 错误码表与高频坑（类型不匹配、参数名错、tap 无快照等）
```

用法二选一：把 `skill/gnuradio-portable` 整个文件夹放进 AI 客户端的技能目录；或在提示里让 AI 先读 `<包根>\skill\gnuradio-portable\SKILL.md`。也可以把 `grctl_mcp.cmd` 配成 MCP 服务（上一节），此时 AI 直接调用 7 个工具即可。

## 仓库目录

```
README.md                                本文件
COPYING                                  许可证（GPLv3）
docs/README.md                           文档索引（中英）
docs/windows_build/gnuradio_windows_guide.md  Windows 源码构建、验证与踩坑记录
docs/windows_build/gr_demo/              常用模块 / 次要模块验证脚本
docs/portable/portable_package.md        中文便携包说明（结构、中文化范围、已知边界）
docs/portable/windows_stability.md      Windows 运行稳定性（根因、修复、配置项、HackRF 支持、实测数据）
docs/portable/patches/                  第三方补丁（libhackrf 在飞传输数、SoapyHackRF 重启与等待修复）
examples/wireless_demod/                 无线解调工作例程（FM/AM 广播、NBFM、航空 AM、WiFi 802.11a/g / LTE OFDM 环回、WiFi/LTE/ADS-B 频段监视、自检脚本；随包进入 GRC 示例浏览器）
examples/radar_demos/                    雷达探测工作例程（CW 多普勒、LFM 匹配滤波、FMCW 测距、二维距离-多普勒、SAR 点目标成像、自检脚本；离线仿真，随包进入 GRC 示例浏览器）
docs/portable/grctl_cli_v1.md            grctl CLI v1 冻结接口与验收判据
docs/portable/grctl_mcp_v1.md            grctl-mcp v1 冻结接口与验收判据
download/                                便携包分卷下载：GNU Radio 3.10.12 中文便携版.zip.001/.002/.003 + 合并说明 README.md
portable_launcher/                       原生启动器源码（launcher.c / 图标 / 清单 / 版本资源；产出包根 exe）
skill/gnuradio-portable/                 AI 技能文件夹（SKILL.md + references/）
（其余为 GNU Radio 3.10.12 源码树，可用于从源码构建）
```

发行便携包（约 236.8 MB）因超过 Gitee 单文件 100 MB 与发行版附件 200 MB 上限，按 80 MiB 分三卷放在仓库 `download/` 目录（`GNU Radio 3.10.12 中文便携版.zip.001` / `.002` / `.003`，合并与校验方法见 `download/README.md`）；其余仓库内容为源码、构建/验证脚本与全部文档。

## 验证摘要

| 项目 | 结果 |
| --- | --- |
| Windows 源码构建（MSYS2 UCRT64，Ninja，Release） | 1533/1533 目标，0 错误 |
| 源码构建 ctest 全量 | 265/266 通过；唯一失败 `qa_fastnoise` 为固定种子统计涨落踩容差边界（确定性、重跑一致，非构建缺陷） |
| 常用模块例程 10 项 | 10 PASS |
| 次要模块最小流图 16 项 | 12 PASS / 4 SKIP（硬件或未编入）/ 0 FAIL |
| 中文便携包 Python 探测 + 流图 + 块冒烟 | PROBE_OK / FLOW_OK / BLOCKS_OK（8/8） |
| 便携包 `grctl` 验收 A1–A10 | 37 PASS / 0 FAIL（最终改动后在 stage 复跑；中文+空格解压路径见 `docs/portable/portable_package.md` §6） |
| 便携包双击即用（`GNU Radio 中文便携版.exe`） | 模拟双击在中文+空格路径直接打开中文 GRC（Qt）：进程存活，窗口标题「GNU Radio 流程图编辑器（GRC 中文版）」（不含呼号）；无控制台窗口、不依赖任何脚本 |
| 便携包 `grctl-mcp` 验收 B1–B12 | 54 PASS / 0 FAIL（同上） |
| Windows 稳定性（HackRF One 实测） | 20 Msps 空闲 30 s min 0.9996 / 负载 15 s min 0.9997 / 长跑 60 s + 4 忙等 min 0.9996，`sO=0`；启停 16 次无挂死，停止后进程优先级恢复；`set_thread_name` 错误刷屏消除（`docs/portable/windows_stability.md` §6） |
| 原生 UTF-8 路径改造（中文+空格路径副本，无任何联接） | PASS：`import gnuradio`、中文文件名 `file_source`/`file_sink` 读写、GRC Qt 离屏 30 s 存活、`grctl info` 返回原生中文 `blocks_dir` |
| `grctl` 全流程冒烟（中文+空格路径） | PASS：info / blocks list(中文关键词) / show / graph new+add+connect+validate+generate / run start --tap / wait / tap / log / status |
| 无线解调工作例程（`examples/wireless_demod/verify_examples.py`） | 16/16 PASS：离线 FM/AM 解调输出 48 kHz WAV，主频 1000.0 Hz（RMS −9.9 / −17.5 dBFS，无削波）；11 个 `.grc` 校验与代码生成通过；802.11a/g 与 LTE 风格 OFDM 环回收发 50 字节载荷逐字节一致；4 个原有 Qt 实时/监视图接 HackRF One 离屏各运行约 8 s 无报错，20 Msps `sc8` 采到有效非零 IQ；新增 3 个 Qt 图（NBFM / 航空 AM / ADS-B 监视）通过校验与生成，实际接收需现场 HackRF 验证 |
| 雷达探测工作例程（`examples/radar_demos/verify_examples.py`） | 8/8 PASS：3 个 `.grc` 校验与生成通过；CW 峰值 bin 27（19.76 m/s，真值 20）、LFM 峰值样点 399（4496.9 m，延迟 300 样点）、FMCW 峰值 bin 4/8（74.9 / 149.9 m，真值 75 / 150，幅度比 0.60）；二维距离-多普勒脚本三目标全部匹配并输出 PNG 热力图；SAR 点目标成像脚本 5 目标全部匹配（499.65/0.00、479.67/−8.00、519.64/6.00、519.64/−5.00、489.66/9.00 m，真值 500/0、480/−8、520/6、520/−5、490/9）并输出 900×600 图像（助手在便携包内实际运行确认）；全部为离线仿真 |
| AI 可用性检查 | 未知块 key 报相近 key 与检索提示（`difflib`）；参数写错列出可用参数 id；`grctl --help` 末尾给出 9 步典型流程；MCP `instructions` 给出典型流程与限制 |
| skill 文件夹 | `skill/gnuradio-portable/` 通过 AgentSkills 校验（打包为 `gnuradio-portable.skill` 成功），便携包根含副本 |

以上结果在源码构建环境、stage 目录与中文+空格路径的新解压副本上实测；最终改动后 `grctl` A1–A10（37 断言）与 `grctl-mcp` B1–B12（54 断言）又在 stage 上复跑通过。

## 已知限制

- 便携包首次启动会现场编译 Python 字节码（zip 排除 `__pycache__`），首次导入略慢，之后正常。
- 源码构建只覆盖 MSYS2 UCRT64 工具链；无 MinGW32 / MSVC / clang-cl 配置。
- `grctl` 的 `run start` 只支持 `generate_options: no_gui` 的图；tap 只支持 `blocks_vector_sink_x`；长跑建议用 file sink 写文件。
- WiFi / 4G LTE 例程是**物理层 OFDM 调制解调环回 + 实时频段频谱监视**，不含完整协议解码：GRC 3.10 主干没有 802.11 MAC 解码块（完整收包需外部模块 gr-ieee802-11）与 LTE 协议栈（真实解码需 srsRAN / OpenAirInterface 等），便携包不包含这些组件；ADS-B 例程只做 1090 MHz 频谱监视，报文解码需 dump1090 / readsb / gr-adsb 等外部工具；NBFM 不含 CTCSS/亚音或数字模式，航空频段严禁发射；详见 `examples/wireless_demod/README.md`。
- 雷达例程是**离线数值仿真**（复正弦 / Chirp 向量合成，不驱动硬件、不发射），用于学习雷达信号处理原理；不要将仿真参数直接用于实际发射，雷达探测与无线电发射受当地无线电管理规定约束；SAR 例程为正侧视点目标 + 距离-多普勒算法（不做距离徙动校正、运动补偿或面目标/地物杂波），不代表完整 SAR 系统；详见 `examples/radar_demos/README.md`。
- 旧版 `%PUBLIC%\GNU_Radio_3.10.12_Portable` 目录联接已废弃；如存在可手动删除。旧辅助脚本 `portable_root.py` 不再随 zip 分发。
- `grctl-mcp` v1 只做 stdio + tools，不支持 HTTP/SSE、resources/prompts；每次调用起一个 CLI 子进程，首次加载 GRC 约 1 秒。
- 硬件收发依赖真实设备与驱动（UHD / SoapySDR / IIO / PortAudio 等）；无设备时对应模块可导入、可建图，但运行会失败或在日志中说明原因。HackRF One 已内置 libhackrf/SoapyHackRF，仅需在 Windows 上绑定 WinUSB 驱动（如 Zadig）。
- 稳定性守护不能突破 USB 2.0 物理带宽；Windows 的 USB 选择性暂停 / 电源计划需用户自行调整（见 `docs/portable/windows_stability.md` §7）。
- 中文化保留技术符号原文（QPSK/64QAM、公式、代码片段、URL 等）。

## 许可证

GNU Radio 及其衍生修改遵循 GPLv3，详见 `COPYING`；第三方组件遵循各自许可证。

## English Summary

This repository is an independent, modified Windows-native Chinese distribution of GNU Radio 3.10.12.0 (not an upstream mirror). It provides: full Chinese localization of all 582 GRC blocks, block documentation, labels, examples and GRC UI; a self-contained portable package with bundled Python/Qt/GTK and all runtime DLLs that runs from any path (including non-ASCII and spaces) natively without touching the system or creating ASCII junction aliases (GNU Radio runtime patched for UTF-8 environment variables and wide-character file paths); a JSON-only `grctl` CLI kernel covering block discovery, `.grc` editing, validation/code generation, background flowgraph sessions, logs and vector_sink tapping; a stdlib-only stdio MCP server (`grctl-mcp`) exposing 7 fixed tools with size-capped responses; and an AgentSkills-format `skill/gnuradio-portable/` folder (SKILL.md + CLI/MCP/workflow/troubleshooting references) that teaches AI clients to use the package. UI screenshots (Chinese GRC flowgraph editor and a running Qt GUI time/frequency/waterfall window, captured from the portable package) are in `docs/screenshots/` and shown near the top of this README. Acceptance results: source build 1533/1533 targets; ctest 265/266 (one deterministic tolerance-edge failure in `qa_fastnoise`); module smoke 10/10 and 12 PASS / 4 SKIP; portable probe/flow/blocks OK; `grctl` 37/37 and `grctl-mcp` 54/54 (re-run on the stage after the final AI-usability changes, plus a fresh Chinese+space zip extraction). It ships ready-to-run wireless demodulation examples (`examples/wireless_demod/` in the repository, `share/gnuradio/examples/wireless_demod/` in the portable package), 11 GRC flowgraphs + 2 Python scripts, also listed in the GRC Example Browser: real-time HackRF FM/AM broadcast receivers with spectrum/waterfall/audio views, NBFM voice (433.92 MHz) and aviation VHF AM (121.5 MHz), offline FM/AM file demodulators, 802.11a/g and LTE-style OFDM PHY loopbacks, 2.4 GHz WiFi / LTE band monitors and a 1090 MHz ADS-B spectrum monitor at 20 Msps using 8-bit IQ, plus `verify_examples.py` (16/16 checks pass; the three new GUI graphs pass validation/code generation and need a HackRF One for live checks). It also ships radar detection examples (`examples/radar_demos/` in the repository, `share/gnuradio/examples/radar_demos/` in the package), 3 GRC flowgraphs + 3 Python scripts, listed in the GRC Example Browser: CW Doppler velocity (19.76 m/s vs. 20 m/s truth), LFM pulse-compression / matched-filter ranging (4496.9 m), FMCW dual-target ranging (74.9 / 149.9 m vs. 75 / 150 m), a 2D range-Doppler Python demo (64 chirps × 512 samples, 24 GHz / 200 MHz, three targets matched, PNG heatmap), and a SAR point-target imaging Python demo (range-Doppler algorithm, 10 GHz / 100 MHz, 256 pulses, five targets matched, range/azimuth Hann windows, no RCMC, PNG image); `verify_examples.py` passes 8/8 and was actually re-run and confirmed inside the portable package (offline CPU simulation only). All radar examples are offline numerical simulations and do not transmit. It also bundles HackRF support (patched libhackrf with 8 in-flight USB transfers, hackrf_info/sweep/transfer CLI tools, patched SoapyHackRF and gr-soapy) and includes Windows stability fixes: working thread naming/priority/affinity on MinGW, no RT-priority promotion, a reference-counted runtime guard (1 ms timer resolution, EcoQoS opt-out, priority lift restored on stop, configurable under `[Windows]` in `config.conf`), and overflow-print rate limiting. Measured with a HackRF One at 20 Msps: min output ratio 0.9996–0.9997 under idle/load/60 s soak with zero overflows, 16 start/stop cycles clean. Author: BA4VIL (amateur radio callsign). Documentation lives under `docs/` (Windows source-build guide and portable/CLI/MCP specifications). Licensed under GPLv3 (`COPYING`).
