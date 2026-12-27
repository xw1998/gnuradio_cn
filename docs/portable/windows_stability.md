# Windows 运行稳定性与数据采集支持（HackRF）

作者：BA4VIL（业余无线电呼号）。

本文说明便携版在 Windows 上为保证流图稳定运行、特别是 USB SDR（HackRF One）连续采样稳定所做的运行库修复、第三方库补丁、配置项与实测结果。

## 1. 背景

上游 GNU Radio 3.10.12 的 Windows 桌面版在长时间 / 高采样率数据采集时常见的稳定性问题及根因：

| 现象 | 根因 |
| --- | --- |
| 每启动一个块线程刷 3 条 `function set_thread_name(...) not implemented` 日志 | Windows 分支仅在 MSVC 下编译，MinGW 下走「未实现」分支 |
| `gr::thread::thread_bind_to_processor` / `thread_unbind` 行为不对 | `thread_unbind` 传了 `sizeof(DWORD_PTR)-1`（64 位下为 7）当掩码，等于把线程锁在 0..2 核；`1 << entry` 在 64 位下有位移类型溢出 |
| 块/流图设置的线程优先级被忽略或报「未实现」 | `thread_priority` / `set_thread_priority` 在 Windows 下未实现 |
| `enable_realtime_scheduling()` 后整机卡顿、USB 溢出、音频断续 | 无条件把进程提到 `REALTIME_PRIORITY_CLASS`，线程可到 `TIME_CRITICAL`，会饿死 USB 栈与桌面 |
| 后台/最小化运行时采样率掉、USB 溢出增多 | Windows 默认 15.6 ms 定时器分辨率、EcoQoS 降频降优先级、NORMAL 优先级被浏览器/更新程序抢占 |
| 停止后再启动采集偶发卡死或 `buf_count` 异常 | SoapyHackRF `activateStream` 重启时未清掉上次停止残留的 `overflow / remainder*` 状态 |
| 高采样率下偶发 `sO` 溢出并刷屏 | libhackrf 只有 4 个在飞 USB 传输缓冲，Windows 调度抖动余量小；gr-soapy 每次溢出都往 stderr 写一个 `sO` 并刷新 |
| gr-soapy 偶发提前返回 TIMEOUT 导致空转 | `readStream` 前 `flags/time_ns` 未重置；SoapyHackRF 等待用 `wait_for` 单次等待，虚假唤醒直接返回 |

## 2. 已实施的修复（均在仓库源码中）

### 2.1 运行库线程层 `gnuradio-runtime/lib/thread/thread.cc`

- `set_thread_name`：优先调用 `SetThreadDescription`（Windows 10 1607+，动态 `GetProcAddress`，UTF-8 → UTF-16），MSVC 下保留 `RaiseException` 旧回退，MinGW 下没有可用接口时静默 no-op，不再每次启动块线程刷错误日志。
- `thread_priority` / `set_thread_priority`：用 `GetThreadPriority` / `SetThreadPriority` 实现；GNU Radio 的 POSIX 优先级（0..99）映射到 Windows 相对优先级：`<=0` 或 `<20` → `BELOW_NORMAL`，`<40` → `NORMAL`，`<60` → `ABOVE_NORMAL`，其余 → `HIGHEST`。**永远不返回 `TIME_CRITICAL`**，单个失控 DSP 块不能饿死 USB 栈 / 音频驱动 / 桌面。
- `thread_bind_to_processor`：掩码改为 `DWORD_PTR(1) << entry` 并做 0..位数 边界检查。
- `thread_unbind`：改用 `GetProcessAffinityMask` 取进程全掩码，不再错锁 0..2 核。

### 2.2 实时调度 `gnuradio-runtime/lib/realtime_impl.cc`

`enable_realtime_scheduling()` 在 Windows 下不再使用 `REALTIME_PRIORITY_CLASS` 与 `TIME_CRITICAL`：

- 进程最高 `HIGH_PRIORITY_CLASS`；
- 线程优先级 `<=2` → `THREAD_PRIORITY_ABOVE_NORMAL`，其余封顶 `THREAD_PRIORITY_HIGHEST`。

### 2.3 流图运行期稳定性守护 `scheduler_tpb.cc` / `scheduler_tpb.h` / `tpb_thread_body.cc`

`thread-per-block` 调度器在 Windows 下对流图运行期加一层带引用计数的守护（嵌套流图、反复启停都正确）：

- **定时器分辨率**：以动态方式加载 `winmm.dll` 调用 `timeBeginPeriod(N)`（默认 1 ms，可配 1..15），停止时 `timeEndPeriod` 还原。提升 boost 定时等待 / 短睡眠的唤醒精度。
- **EcoQoS**：`SetProcessInformation(ProcessPowerThrottling, EXECUTION_SPEED, StateMask=0)`，流图运行期间进程不被系统当成后台任务降频/降调度。
- **进程优先级**：默认把进程提到 `ABOVE_NORMAL_PRIORITY_CLASS`（可配 `above_normal` / `high` / `normal`），**流图停止（`join` 后）恢复原优先级**——即使 TopBlock 对象仍被 Python/GUI 持有。
- **块线程优先级**：块自身未设 priority 时，流图线程默认 `THREAD_PRIORITY_ABOVE_NORMAL`（可配 `above_normal` / `high` / `none`）；块自带 `priority>0` 时用块设置。
- 构造线程期间抛异常也会释放守护；`wait()` join 后释放，析构时兜底释放。

### 2.4 gr-soapy `gr-soapy/lib/source_impl.{h,cc}`

- 每次 `readStream` 前重置 `flags = 0; time_ns = -1`（它们是输出参数）。
- `OVERFLOW` 的 `"sO"` stderr 输出限流为每 1 秒最多一次（成员 `_last_overflow_print`），持续溢出时不再刷屏、也不再每次同步刷新拖慢恢复。

### 2.5 SoapyHackRF 补丁 `patches/soapyhackrf_stability.patch`

- `activateStream` RX 重启时加 `_buf_mutex` 锁并清零 `buf_count/buf_head/buf_tail/overflow/remainderSamps/remainderOffset`、置 `remainderHandle = -1`，修复「停止时缓冲被部分消费，下次启动 `buf_count` 无符号下溢导致挂死」。
- `acquireReadBuffer` 改为绝对 deadline 循环（`wait_until`），容忍虚假唤醒，不再一次虚假唤醒就返回 `SOAPY_SDR_TIMEOUT` 让 gr-soapy 空转。

### 2.6 libhackrf 补丁 `patches/libhackrf_transfer_count.patch`

- `TRANSFER_COUNT` 由 `4` 改为 `8`：高采样率（20 Msps）下每个 256 KiB 传输只有约 6.5 ms 样本，上游 4 个在飞传输对 Windows 调度抖动只有约 26 ms 余量；8 个翻倍到约 52 ms，仅多占约 2 MiB 内存。这是 Windows 上降低 USB 溢出最直接的一项。

两份第三方补丁放在 `docs/portable/patches/`，对上游源码 `git apply` 即可：

```text
git -C <libhackrf-src> apply <包根>/docs/portable/patches/libhackrf_transfer_count.patch
git -C <SoapyHackRF-src> apply <包根>/docs/portable/patches/soapyhackrf_stability.patch
```

## 3. 配置项（可选，默认全部开启）

运行时配置在 `<包根>\home\.config\gnuradio\config.conf`（由 `setenv.cmd` 的 `GR_PREFS_PATH` 指定，随包内 `home` 存放，不写系统目录）。新增 `[Windows]` 段，不写即用默认值：

```ini
[Windows]
# 总开关：false 时以下守护全部不启用（保持上游行为）
stability = true
# 流图运行期间的定时器分辨率（毫秒），1..15；<=0 或 >15 不改
timer_resolution_ms = 1
# 流图运行期间的进程优先级：above_normal | high | normal
process_priority = above_normal
# 流图线程默认相对优先级：above_normal | high | none
thread_priority = above_normal
```

说明：`process_priority = high` 会让本进程在所有普通程序中优先，一般不需要；`above_normal` 已足够。守护只在流图运行时生效，停止后进程优先级与定时器分辨率都会还原。

## 4. 内置 HackRF 支持

便携包内置了完整链路，无需另装驱动 SDK 或 SoapySDR：

| 组件 | 包内位置 | 说明 |
| --- | --- | --- |
| libhackrf | `bin\libhackrf.dll` | 已应用 `TRANSFER_COUNT = 8` 补丁 |
| HackRF 命令行 | `bin\hackrf_info.exe`、`hackrf_sweep.exe`、`hackrf_transfer.exe` | 排查设备 / 扫频 / 原始传输 |
| SoapyHackRF | `lib\SoapySDR\modules0.9\libHackRFSupport.dll` | 已应用稳定性补丁 |
| SoapySDR 与 gr-soapy | `bin\libSoapySDR.dll`、`bin\libgnuradio-soapy.dll` | GNU Radio 通过 Soapy 访问 |
| 模块 | `gnuradio.soapy`（块 `soapy_hackrf_source` / `soapy_source` / `soapy_sink` 等） | 在 GRC 模块库「SoapySDR」分类中 |

### 4.1 驱动要求（Windows）

HackRF One 在 Windows 上需要 **WinUSB / libusb 驱动**（Zadig 或官方驱动的 WinUSB 安装方式任一）绑定到设备（VID `1D50` / PID `6089`）后，`bin\hackrf_info.exe` 能列出序列号即表示就绪。便携包不修改系统驱动，也不自动安装驱动。

### 4.2 检查与采集

```text
<包根>\bin\hackrf_info.exe
```

返回设备信息（序列号、固件版本、板子型号）。随后在 GRC 模块库「SoapySDR」分类中拖入专用块 **`Soapy HackRF 输入`**（块 key `soapy_hackrf_source`）：

- Output Type：`fc32`（复浮点）
- Sample Rate：如 `2000000`（2 Msps）~ `20000000`（20 Msps）
- Center Freq (Hz)：按需，如 `100000000`（100 MHz）
- IF Gain (0–40 dB) / VGA Gain (0–62 dB) / Amp On (+11 dB)：按需

通用块 `Soapy 输入`（`soapy_source`）选设备类型 `hackrf` 也可。或在 Python 中：

```python
from gnuradio import blocks, gr, soapy
tb = gr.top_block()
src = soapy.source("driver=hackrf", "fc32", 1, "", "", [""], [""])
src.set_sample_rate(0, 2000000)
src.set_frequency(0, 100e6)
src.set_gain(0, "LNA", 16)
src.set_gain(0, "VGA", 16)
sink = blocks.file_sink(gr.sizeof_gr_complex, "capture.cfile")
tb.connect(src, sink)
tb.run()
```

### 4.3 排查要点

1. `hackrf_info.exe` 报 `No HackRF boards found`：驱动未绑定 WinUSB（Zadig 选中 HackRF 替换驱动），或换 USB 口 / 线。
2. 日志出现 `sO`：表示 USB 溢出丢样本。已限流为每秒一次；先确认采样率不超过 USB 带宽，再检查是否同时有其它设备占用同一 USB 控制器（`hackrf_info` 会提示同总线有其它设备）。8 个在飞传输与优先级守护能显著降低偶发溢出，但物理带宽不足时仍会溢出。
3. 回调丢样与 USB 选择性暂停：Windows 电源计划里的「USB 选择性暂停」可能让闲置 USB 设备被挂起；采集时建议在设备管理器 → 通用串行总线控制器 → 对应根集线器属性 → 电源管理中取消勾选「允许计算机关闭此设备以节约电源」（这是系统级设置，本包不代改）。笔记本请插电源并设高性能/平衡电源计划。
4. 不要删除 `bin\libhackrf.dll` 与 `lib\SoapySDR\modules0.9\libHackRFSupport.dll`；`soapy.source` 枚举不到 `hackrf` 时先用 `hackrf_info.exe` 验证驱动。

## 5. 从源码重建（发布构建流程参考）

第三方库容器化安装到独立的 `<prefix>` 后，把 DLL/exe 复制进便携包：

1. **libhackrf**（HackRF 源码 `host/` 子目录）：应用 `patches/libhackrf_transfer_count.patch`，用 MSYS2 UCRT64 的 CMake + Ninja（Release）构建并 `--install` 到 `<prefix>`；复制 `libhackrf.dll`、`hackrf_info.exe`、`hackrf_sweep.exe`、`hackrf_transfer.exe` 到包 `bin\`。
2. **SoapyHackRF**：应用 `patches/soapyhackrf_stability.patch`，指定 `-DLIBHACKRF_INCLUDE_DIR` / `LIBHACKRF_LIBRARIES` 指向 libhackrf 安装前缀构建并安装；复制 `libHackRFSupport.dll` 到包 `lib\SoapySDR\modules0.9\`。
3. **gnuradio-runtime / gr-soapy**：在 GNU Radio 源码构建目录（Ninja，Release）构建 `gnuradio-runtime` 与 `gnuradio-soapy` 目标，安装后把 `libgnuradio-runtime.dll`、`libgnuradio-soapy.dll` 复制到包 `bin\`。

工具链：`<msys64>\ucrt64\bin`（gcc 16.2、cmake、ninja）加入 `PATH`；构建与安装均在源码树外独立 build 目录进行，不改系统目录。

## 6. 实测结果（HackRF One，Windows 11，20 Msps 等）

测试脚本用 `soapy.source("driver=hackrf", "fc32", 1, ...)` + `blocks.probe_rate` 统计最小输出比例，同时记录 stderr 中 `sO` 次数、进程优先级类、定时器分辨率与进程 CPU 时间。

| 场景 | 改造前（仅上游行为） | 改造后 |
| --- | --- | --- |
| 空闲，20 Msps，30 s | min 比例 0.9994，`sO=0`，每线程刷 3 条 `set_thread_name` 错误 | min 比例 0.9996，`sO=0`，无 `set_thread_name` 错误 |
| 2 / 8 / 10 Msps 各 20 s | 无溢出（`sO=0`） | 无溢出（`sO=0`） |
| 负载：20 Msps 15 s + 8 个 CPU 忙等进程（同机另有其它重负载） | — | 进程优先级 `ABOVE_NORMAL`，4 个流图线程优先级 +1、其余 0；min 比例 0.9997，`sO=0`；CPU sys 1.84 s / user 1.66 s |
| 长跑：20 Msps 60 s + 4 个 CPU 忙等进程 | — | min 比例 0.9996，`sO=0`；CPU sys 7.36 s / user 6.44 s |
| 启停循环：20 Msps 连续启停 10 次与 6 次 | — | 每次启动均正常出数，无挂死 / 崩溃，`sO=0`；结束后进程优先级恢复 `NORMAL` |

> 说明：测试机系统常驻进程可能已把系统定时器分辨率抬到 1 ms，因此定时器分辨率一项的单独效果未能从系统全局值上隔离验证；进程/线程优先级提升与恢复、启停稳定性、`sO` 与错误日志消除均已直接观测到。

## 7. 局限

- 稳定性措施针对 Windows 调度与 USB 传输层，**不能突破 USB 2.0 物理带宽**：HackRF One 20 Msps 接近上限，同控制器上还有其它高带宽设备时仍可能溢出。
- 不修改系统电源计划、USB 选择性暂停与驱动绑定（见 4.3 第 1、3 条，需用户手动设置）。
- 20 Msps 时 CPU 占用较高，低配机器上仍可能因整体算力不足掉样；可降采样率或关闭 GRC 中的实时波形显示。
- 便携版默认把 `[Windows] stability` 打开（面向开箱即用）；需要对比上游行为可在 `config.conf` 设为 `false`。

## English Summary

This document covers the Windows stability work in the portable GNU Radio 3.10.12 build. The runtime was fixed so that MinGW builds no longer emit `set_thread_name(...) not implemented` spam (dynamic `SetThreadDescription`), thread priority get/set and CPU affinity bind/unbind work on Windows (POSIX 0..99 mapped to Windows relative priorities, never `TIME_CRITICAL`; unbind uses the full process affinity mask), and `enable_realtime_scheduling()` no longer promotes the whole process to `REALTIME_PRIORITY_CLASS`. While a flowgraph runs, the TPB scheduler holds a reference-counted Windows guard: 1 ms timer resolution (`timeBeginPeriod` via `winmm.dll`), EcoQoS opt-out (`ProcessPowerThrottling`), configurable process priority (`above_normal` default) and block-thread priority lift, all restored after join/stop. gr-soapy resets `flags`/`time_ns` per read and rate-limits `sO` overflow prints to once per second. Two third-party patches (shipped in `docs/portable/patches/`) fix SoapyHackRF restart state/remainder underflow and spurious wakeups, and raise libhackrf `TRANSFER_COUNT` from 4 to 8 for roughly double the scheduling slack at 20 Msps. All options live in the optional `[Windows]` section of `home/.config/gnuradio/config.conf` (`stability`, `timer_resolution_ms`, `process_priority`, `thread_priority`) and default to enabled. The package now bundles libhackrf (patched), `hackrf_info/sweep/transfer`, SoapyHackRF (`libHackRFSupport.dll`) and gr-soapy; a WinUSB driver (e.g. via Zadig) is still required on Windows. Measured with a HackRF One at 20 Msps: idle 30 s min ratio 0.9996 with `sO=0`; loaded 15 s with 8 CPU hogs min ratio 0.9997, `sO=0`, process priority observed `ABOVE_NORMAL`; 60 s soak with 4 hogs min ratio 0.9996, `sO=0`; 16 start/stop cycles all clean with priority restored to `NORMAL` afterwards. Limits: USB 2.0 bandwidth is not exceeded by software, system power/USB selective-suspend settings are left to the user, and the guard can be disabled with `stability = false`.
