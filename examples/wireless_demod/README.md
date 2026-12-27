# 无线解调工作例程（FM / AM 广播、NBFM、航空 AM、WiFi 802.11a/g、4G LTE、ADS-B 监视）

本目录是 GNU Radio 3.10.12 中文便携版随包附带的无线解调工作例程，共 11 个 GRC 流图和 2 个 Python 脚本，全部已在便携包内通过自检（其中新增的 3 个实时图已完成 GRC 校验与代码生成，实际接收需接 HackRF 现场验证）。便携版已内置 HackRF One 的 SoapySDR 支持，插上 HackRF 即可直接运行实时接收的图形界面例程；没有硬件时也可以运行离线文件与 OFDM 环回例程。

> 只做接收与教学验证，不包含任何发射流程。无线频谱属于公共资源，请遵守当地无线电管理规定，不要干扰正常通信。

## 文件清单

| 文件 | 类型 | 说明 |
| --- | --- | --- |
| `fm_broadcast_hackrf.grc` | Qt 界面，实时 | HackRF 接收 FM 广播（默认 **104.0 MHz**，2.4 Msps → 480 kHz 中频 → 48 kHz 音频），声卡播放，显示射频频谱 / 瀑布图 / 音频频谱；频率与 LNA/VGA/音量可调 |
| `am_broadcast_hackrf.grc` | Qt 界面，实时 | HackRF 接收中波 AM 广播（默认 **1197 kHz**，2.4 Msps → 240 kHz 中频 → 包络检波 → 48 kHz 音频），声卡播放，显示频谱 / 瀑布图 / 音频频谱 |
| `nbfm_hackrf.grc` | Qt 界面，实时 | HackRF 接收窄带调频 NBFM 话音（默认 **433.92 MHz**，也适用于 430–440 MHz 业余频段；2.4 Msps → 240 kHz 中频 ±8 kHz → `analog.nbfm_rx` 鉴频 tau 75 µs / 最大频偏 ±5 kHz → 48 kHz 音频），声卡播放，显示频谱 / 瀑布图 / 音频频谱 |
| `airband_am_hackrf.grc` | Qt 界面，实时 | HackRF 接收航空 VHF 波段 AM 话音通话（默认 **121.5 MHz** 应急/守听频率，可改 118–136.975 MHz 机场/进近频率；2.4 Msps → 240 kHz 中频 → 包络检波 + 5 kHz 音频低通 → 48 kHz 音频） |
| `fm_broadcast_file.grc` | 无界面，离线 | 读 `fm_demo_iq.c64` 解调出 `fm_demo_out.wav` |
| `am_broadcast_file.grc` | 无界面，离线 | 读 `am_demo_iq.c64` 解调出 `am_demo_out.wav` |
| `wifi_80211_ofdm_loopback.grc` | 无界面，环回 | **802.11a/g 物理层 OFDM 环回**：64 点 FFT、16 采样循环前缀、48 数据 + 4 导频子载波、BPSK 帧头、QPSK 载荷、扰码、AWGN 信道，校验收发字节一致 |
| `lte_ofdm_downlink_loopback.grc` | 无界面，环回 | **LTE 风格下行 OFDM 环回**：15 kHz 子载波间隔、1.92 Msps、128 点 FFT、普通 CP 9 采样、6 个资源块 72 个有效子载波、每 6 个子载波一个参考符号、BPSK 帧头、QPSK 载荷，校验收发字节一致 |
| `wifi_2g4_monitor.grc` | Qt 界面，实时 | HackRF 20 Msps（8 位 IQ）监视 2.4 GHz WiFi 频段（默认 **2437 MHz** = 信道 6），频谱 + 瀑布图 |
| `lte_band_monitor.grc` | Qt 界面，实时 | HackRF 20 Msps（8 位 IQ）监视 4G LTE 频段（默认 **1890 MHz**，Band 39 附近），频谱 + 瀑布图 |
| `adsb_1090_monitor.grc` | Qt 界面，实时 | HackRF 20 Msps（8 位 IQ）监视 **1090 MHz** ADS-B（1090ES，Mode S 脉冲位置调制）频段，频谱 + 瀑布图；只做频谱监视，不做 Mode S/ADS-B 报文解码 |
| `demo_broadcast_offline.py` | Python，离线 | 合成 FM / AM 演示 IQ（1 kHz 单音），按与离线图一致的解调链写出 WAV，并校验主音与电平 |
| `verify_examples.py` | Python，自检 | 一键校验全部例程：离线演示、11 个 `.grc` 的 GRC 校验与代码生成、离线图运行出 WAV、两个 OFDM 环回收发字节一致 |

## 怎么用

### 1. 用中文 GRC 打开（推荐）

双击便携包根目录的启动器打开中文 GRC，左侧「示例浏览器」里展开 **无线解调例程** 分类即可看到上述 11 个 `.grc`，双击加载，再点工具栏的运行按钮（实时图会先提示确认）。

- 实时图（FM / AM / NBFM / 航空 AM 解调与 WiFi / LTE / ADS-B 监视）：需要 HackRF One 已用 WinUSB 驱动绑定（如 Zadig，见包内 `docs/portable/windows_stability.md` 与 `使用说明.txt`）。窗口顶部的 **中心频率** 输入框改完按回车生效；LNA（0–40 dB）、VGA（0–62 dB）与音量用滑块调；频谱不动时先把 LNA 拉满试试。
- 离线图（`*_file.grc`、两个 `*_loopback.grc`）：先运行 `demo_broadcast_offline.py` 生成演示 IQ（见下节），再运行离线图；带相对路径 `fm_demo_iq.c64` 等，**请把 GRC 的工作目录设在例程目录**（在例程目录下启动，或直接用命令行方式运行下面的生成脚本）。

### 2. 命令行运行（便携包的 Python）

在**例程目录内**用便携包自带的 Python 运行（例如通过「Python 交互环境」命令行，或先 `call <包根>\setenv.cmd` 再用 `<包根>\bin\python.exe`）：

```text
python demo_broadcast_offline.py            # 生成 fm/am_demo_iq.c64 并解调出两个 WAV，校验 1 kHz 主音
python verify_examples.py                   # 一键自检全部例程（应输出 16 / 16 项通过）
```

`demo_broadcast_offline.py` 会在当前目录写出：

- `fm_demo_iq.c64` / `am_demo_iq.c64`：2.4 Msps complex64 浮点 IQ（默认各 1 s，约 19 MB/个）
- `fm_demo_out.wav` / `am_demo_out.wav`：48 kHz 单声道 16 位 WAV，可直接播放听 1 kHz 单音

这两个大文件属于演示产物，随用随删，不需要随包分发。

用 `grctl.cmd` 生成并运行离线图的等价命令（在例程目录内）：

```text
<包根>\grctl.cmd graph validate fm_broadcast_file.grc
<包根>\grctl.cmd graph generate fm_broadcast_file.grc
<包根>\bin\python.exe <生成的 fm_broadcast_file.py>
```

（`graph generate` 会把 `.py` 生成到 `<包根>\home\tmp\grctl\build\<图名>\`，运行时当前目录需为例程目录，才能找到 `fm_demo_iq.c64`。）

## 实测记录（便携包 + HackRF One）

- **FM**：2.4 Msps 扫频实测 104.0 MHz 为最强台（55.8 dB），另有 87.5 / 89.9 / 93.7 / 95.3 / 98.7 / 101.1 / 106.9 MHz 等；用 HackRF 实采 IQ 解调，输出 48 kHz WAV 归一化 RMS 约 −16 dBFS，频谱呈语音/音乐特征。例程默认 104.0 MHz。
- **AM**：1.3 MHz 中心实采后按 9 kHz 频道统计，1197 kHz 最强（比本底高约 27 dB），1404 / 1395 kHz 次之；解调输出 48 kHz WAV RMS 约 −7 dBFS，能量集中在 8 kHz 以下。例程默认 1197 kHz。
- **离线演示**：`demo_broadcast_offline.py` 实测 FM 输出 RMS −9.9 dBFS、AM −17.5 dBFS，主频均为 1000.0 Hz，无削波。
- **OFDM 环回**：802.11a/g 环回与 LTE 风格环回均实测接收 150 字节（50 字节载荷 + 两个冲刷零帧），前 50 字节与发送载荷逐字节一致。
- **实时界面图**：原有 4 个 Qt 图（FM / AM / WiFi 监视 / LTE 监视）用生成脚本在 `QT_QPA_PLATFORM=offscreen` 下连接 HackRF 连续运行 8 s 无异常退出、无报错；20 Msps `sc8` 采集在 2437 MHz / 1890 MHz 均得到有效非零 IQ（RMS 约 0.03，峰值约 0.1–0.2）。新增的 `nbfm_hackrf.grc`、`airband_am_hackrf.grc`、`adsb_1090_monitor.grc` 已完成 GRC 校验与代码生成（结构克隆自上述已实测的 AM 图与监视图）；其实际接收效果需要在接有 HackRF One 的现场验证。
- **自检**：`verify_examples.py` 16 / 16 项通过（新增 3 个 Qt 图的校验与代码生成计入总项数）。

## 边界与限制（请先看这一节）

- **FM / AM 是完整的广播解调**（宽带调频鉴频 + 音频滤波；AM 包络检波 + 5 kHz 音频低通），可直接听；FM 为单声道（`analog.wfm_rcv` 不做立体声解码）。
- **WiFi 与 4G LTE 是「物理层 OFDM 调制解调环回」+「实时频段频谱监视」，不是完整的协议解码**：
  - GNU Radio 3.10 主干**没有** 802.11 MAC/帧解码块，完整的 802.11a/g 收包需要外部模块 gr-ieee802-11（OOT，需自行编译，便携包未包含）；
  - GNU Radio 3.10 主干**没有** LTE 协议栈，真实的 LTE 下行解码需要 srsRAN / OpenAirInterface 等工具（便携包未包含）；
  - 两个 `*_loopback.grc` 验证的是 802.11a/g 与 LTE 风格的 OFDM 物理层参数与收发链路；两个 `*_monitor.grc` 用于观察信道占用、突发与上下行交替等时频特征。
- **HackRF 硬件特性**：半双工、8 位 ADC、USB 2.0 带宽有限，20 Msps 时必须用 8 位 IQ（`sc8`，经「整数字节转复数」转回复浮点显示），2.4 Msps 用 32 位复浮点（`fc32`）。用 HackRF 做完整 WiFi/LTE 解调并不现实，例程的定位是学习与频段观察。
- **NBFM（433.92 MHz 等）**：`nbfm_hackrf.grc` 是窄带调频话音鉴频（±8 kHz 信道、±5 kHz 最大频偏、tau 75 µs），不含 CTCSS/亚音解码、信令或数字模式（DMR/FT8 等）；433.92 MHz 多为微功率遥控/对讲，话音可能很少；430–440 MHz 业余频段发射需业余无线电执照。
- **航空 VHF AM（118–136.975 MHz）**：`airband_am_hackrf.grc` 只做 AM 包络检波收听，信道间隔 25 kHz（部分欧洲国家 8.33 kHz，本图 ±8 kHz 低通仍可用）；航空频段严禁擅自发射。
- **ADS-B 监视**：`adsb_1090_monitor.grc` 只观察 1090 MHz 频谱与瀑布图（飞机应答机的短脉冲突发），不做 Mode S 前导/CRC/CPR 解码；完整 ADS-B 报文解码请用 dump1090 / readsb / gr-adsb 等外部工具（便携包不含）。
- **中波 AM 灵敏度**：HackRF 在 1.3 MHz 附近灵敏度有限（没有前端调谐回路），信号弱时请靠近窗口或接长天线；也可以改「中心频率」看其他中波台（台间隔 9 kHz）。
- **音频**：`audio_sink` 使用系统默认输出设备、48 kHz 采样率；没有声音时检查系统默认播放设备。
- **相对路径**：离线图的 IQ / WAV 文件名是相对路径，运行时当前目录必须是例程目录；`demo_broadcast_offline.py` 与 `verify_examples.py` 自身按脚本所在目录定位文件，可在任意目录运行（但自检需要用便携包的 Python）。

## 常见问题

| 现象 | 处理 |
| --- | --- |
| 打开实时图报找不到 HackRF / 设备打开失败 | 确认设备已用 WinUSB 驱动绑定；关闭其他占用 HackRF 的程序（SDR#、hackrf_transfer 等） |
| 频谱全平或全是噪声底 | 先调高 LNA/VGA，确认中心频率在目标频段（FM 87–108 MHz，中波 530–1700 kHz，2.4 GHz 2400–2483.5 MHz，LTE 按当地运营商频段） |
| 离线图报 `File not found` | 当前目录不是例程目录；先在该目录运行 `demo_broadcast_offline.py` 再运行图 |
| 没有声音 | 检查系统默认播放设备；把「音量」滑块拉到 0.5 左右；AM 解调输出较大，注意不要拉满 |
| 界面图在无桌面环境（CI）报 Qt 错误 | 设置环境变量 `QT_QPA_PLATFORM=offscreen` 可离屏运行 |

## English Summary

This folder ships with the GNU Radio 3.10.12 Chinese portable package and contains ready-to-run wireless demodulation examples (all verified inside the package):

- **Real-time Qt GUI receivers for HackRF One**: `fm_broadcast_hackrf.grc` (default 104.0 MHz WFM), `am_broadcast_hackrf.grc` (default 1197 kHz medium-wave AM), `nbfm_hackrf.grc` (default 433.92 MHz narrowband FM voice, tau 75 µs / ±5 kHz deviation, also usable for 430–440 MHz amateur NBFM) and `airband_am_hackrf.grc` (default 121.5 MHz aviation VHF AM, tune 118–136.975 MHz): 2.4 Msps RF → decimating channel filter → demod → 48 kHz audio out plus RF spectrum, waterfall and audio spectrum. Center frequency, LNA/VGA gain and volume are adjustable in the GUI.
- **Offline file demodulators** (`fm_broadcast_file.grc`, `am_broadcast_file.grc`) that read `fm_demo_iq.c64` / `am_demo_iq.c64` and write `fm_demo_out.wav` / `am_demo_out.wav`.
- **PHY-level OFDM loopbacks**: `wifi_80211_ofdm_loopback.grc` (802.11a/g numerology: 64 FFT, 16-sample CP, 48 data + 4 pilot carriers, BPSK header, QPSK payload, scrambling, AWGN) and `lte_ofdm_downlink_loopback.grc` (LTE-style downlink: 15 kHz spacing, 1.92 Msps, 128 FFT, normal CP 9 samples, 6 RBs, reference symbols every 6 carriers). Both verify that the received bytes equal the transmitted payload.
- **Real-time band monitors** (`wifi_2g4_monitor.grc` default 2437 MHz, `lte_band_monitor.grc` default 1890 MHz, `adsb_1090_monitor.grc` default 1090 MHz ADS-B spectrum/waterfall only, no Mode S decoding) at 20 Msps using 8-bit IQ (`sc8`) converted back to complex float, showing spectrum and waterfall.
- **Scripts**: `demo_broadcast_offline.py` synthesizes 1 kHz-tone FM/AM IQ, demodulates it and checks the recovered tone and level; `verify_examples.py` validates and generates every `.grc`, runs the offline graphs and both OFDM loopbacks and reports 16/16 checks.

Important scope limits: the FM, AM, NBFM and airband AM examples are real voice/broadcast demodulators (NBFM has no CTCSS/signalling or digital modes; transmit on 430–440 MHz needs an amateur licence; aviation band transmit is prohibited). The WiFi and 4G/LTE examples are PHY-level OFDM loopbacks plus spectrum monitors; the ADS-B example is a spectrum/waterfall monitor only (no Mode S decoding) — GNU Radio 3.10 trunk has no 802.11 MAC decoder (use the gr-ieee802-11 out-of-tree module for full decoding) and no LTE stack (use srsRAN / OpenAirInterface for real LTE decoding). HackRF is half-duplex with 8-bit ADC over USB 2.0, so 20 Msps operation uses `sc8`. Receive-only; comply with local radio regulations.

Measured in this package with a HackRF One: FM 104.0 MHz was the strongest station (55.8 dB) and AM 1197 kHz the strongest medium-wave station (~27 dB above noise floor); offline demo outputs peak at 1000.0 Hz with RMS −9.9 dBFS (FM) and −17.5 dBFS (AM); both OFDM loopbacks recover the 50-byte payload exactly; the four original GUI graphs ran 8 s offscreen against the hardware without errors; the three new GUI graphs (`nbfm_hackrf`, `airband_am_hackrf`, `adsb_1090_monitor`) pass GRC validation and code generation and need a HackRF One on site for live reception checks; `verify_examples.py` passed 16/16.
