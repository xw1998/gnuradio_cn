# 文档索引

本仓库文档描述 **GNU Radio 3.10.12 Windows 原生中文便携版** 项目（独立修改发行，非上游镜像）。

作者：BA4VIL（业余无线电呼号）。

| 文档 | 内容 |
| --- | --- |
| [../README.md](../README.md) | 项目总览、功能、快速开始、验证摘要、已知限制（中文 + English Summary） |
| [windows_build/gnuradio_windows_guide.md](windows_build/gnuradio_windows_guide.md) | Windows 源码构建：MSYS2 UCRT64 配置、编译、安装、验证闭环；4 个实测坑；ctest 与例程结果 |
| [windows_build/gr_demo/common_modules_check.py](windows_build/gr_demo/common_modules_check.py) | 常用模块冒烟（10 项） |
| [windows_build/gr_demo/extra_modules_check.py](windows_build/gr_demo/extra_modules_check.py) | 14 个次要模块最小流图（16 项：12 PASS / 4 SKIP） |
| [portable/portable_package.md](portable/portable_package.md) | 便携包说明：结构、启动方式、中文化范围、原生 UTF-8 路径处理、AI 接入与 skill、验证与边界 |
| [portable/windows_stability.md](portable/windows_stability.md) | Windows 运行稳定性：Win32 线程/优先级/亲和修复、运行期守护、gr-soapy/SoapyHackRF/libhackrf 补丁、`[Windows]` 配置项、内置 HackRF 与实测数据 |
| [../examples/wireless_demod/README.md](../examples/wireless_demod/README.md) | 无线解调工作例程：FM/AM 广播实时与离线解调、NBFM、航空 VHF AM、802.11a/g 与 LTE 风格 OFDM 环回、WiFi/LTE/ADS-B 频段监视，含文件清单、用法、实测记录与边界说明（随包进入 GRC 示例浏览器） |
| [screenshots/README.md](screenshots/README.md) | 界面截图：GRC 中文流程图编辑器（Qt 版）、运行中的 Qt GUI 观测窗口（时域 / 功率谱 / 瀑布图） |
| [../download/README.md](../download/README.md) | 便携包分卷下载（`download/` 目录）：`GNU Radio 3.10.12 中文便携版.zip.001/.002/.003`，7-Zip 直接解压或 `copy /b`/`cat` 合并，附合并后 SHA-256 |
| [../examples/radar_demos/README.md](../examples/radar_demos/README.md) | 雷达探测工作例程：CW 多普勒测速、LFM 脉冲压缩测距、FMCW 双目标测距、二维距离-多普勒演示、SAR 点目标成像（距离-多普勒算法）与自检脚本；离线数值仿真、不触发射频，含实测说明（随包进入 GRC 示例浏览器） |
| [portable/patches/](portable/patches/) | 第三方补丁：`libhackrf_transfer_count.patch`（在飞传输 4→8）、`soapyhackrf_stability.patch`（重启残留状态/虚假唤醒） |
| [portable/grctl_cli_v1.md](portable/grctl_cli_v1.md) | `grctl` CLI v1 冻结接口：命令、JSON 信封、错误码、A1–A10 验收判据 |
| [portable/grctl_mcp_v1.md](portable/grctl_mcp_v1.md) | `grctl-mcp` 外壳 v1 冻结接口：7 个工具 schema、裁剪、错误码、B1–B12 验收判据 |
| [../portable_launcher/README.md](../portable_launcher/README.md) | 包根原生启动器 `GNU Radio 中文便携版.exe` 的行为与构建（mingw32 / windres，产物双击直接打开中文 GRC） |
| [../skill/gnuradio-portable/SKILL.md](../skill/gnuradio-portable/SKILL.md) | AI 技能文件夹：标准工作流与硬规则；`references/` 含 CLI/MCP 速查、端到端示例、排错（便携包根同名副本随包分发） |

说明：
- 上游 GNU Radio 原有的 Sphinx 文档位于 `docs/sphinx/`、`docs/doxygen/` 等目录，未做改动。
- 上述文档不包含任何本机绝对路径；命令中的 `<包根>`、`<prefix>`、`<ascii-src>` 等为占位符，按实际位置替换。
- 中文文档均附 English Summary。

## English Summary

Documentation index for the independent Windows-native Chinese distribution of GNU Radio 3.10.12: root README (overview + quick start), Windows source-build guide and demo scripts, portable package notes, Windows runtime stability & HackRF support (`windows_stability.md`) with third-party patches under `portable/patches/`, the native launcher (`portable_launcher/`), the wireless demodulation examples (`examples/wireless_demod/`), the radar detection examples (`examples/radar_demos/`), the frozen CLI v1 / MCP v1 specifications, the UI screenshots under `docs/screenshots/`, and the `skill/gnuradio-portable/` AI skill (SKILL.md plus CLI/MCP/workflow/troubleshooting references). No machine-specific absolute paths are used; placeholders such as `<package_root>` and `<prefix>` should be replaced locally.
