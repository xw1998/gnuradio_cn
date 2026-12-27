# 雷达探测工作例程（CW 多普勒 / LFM 脉冲压缩 / FMCW 测距 / 距离-多普勒）

本目录是 GNU Radio 3.10.12 中文便携版随包附带的雷达信号处理教学例程，共 3 个 GRC 流图和 2 个 Python 脚本，全部已在便携包内实测通过。例程以**离线数值仿真**的方式演示雷达收发与信号处理链路：用复正弦 / Chirp 向量合成发射与回波信号，经混频、匹配滤波、FFT 得到速度或距离估计，**不驱动任何无线电硬件，也不涉及任何射频发射**。

> 雷达探测与无线电发射受当地无线电管理规定约束。本组例程仅用于学习雷达信号处理原理，不要将仿真链路的参数直接用于实际发射。

## 文件清单

| 文件 | 类型 | 说明 |
| --- | --- | --- |
| `cw_doppler_radar.grc` | 无界面，离线仿真 | **连续波（CW）多普勒雷达测速**：基带载波 10 kHz、射频 2.4 GHz、目标径向速度 20 m/s（理论多普勒频移 fd = 2·v·fc/c ≈ 320.1 Hz）；发射与回波复正弦共轭相乘取出差频，1 kHz 低通后 4096 点 FFT（Blackman-Harris 窗），峰值 bin 换算速度约 **19.76 m/s** |
| `pulse_lfm_matched_filter.grc` | 无界面，离线仿真 | **LFM 脉冲压缩 / 匹配滤波测距**：采样率 10 MHz，脉冲 100 采样（10 µs），带宽 2 MHz（距离分辨率 c/(2B) ≈ 75 m），脉冲重复间隔 1000 采样；目标回波延迟 300 采样（约 **4497 m**）并叠加高斯噪声，用共轭翻转脉冲做匹配滤波，峰值出现在 **399 号样点**（扣掉脉冲宽度 99 得延迟 300） |
| `fmcw_radar_range_fft.grc` | 无界面，离线仿真 | **FMCW 调频连续波双目标测距**：采样率 20 MHz、每 chirp 2000 采样（100 µs）、扫频带宽 8 MHz（斜率 8e10 Hz/s，距离分辨率 18.75 m）；两个目标 **75 m / 150 m**（回波延迟 10 / 20 采样，第二个幅度 0.6），与发射 chirp 共轭相乘得差拍 40 kHz / 80 kHz，2000 点 FFT（Hann 窗）峰值在 **bin 4 / bin 8**，幅度比约 0.6 |
| `fmcw_range_doppler_map.py` | Python，离线仿真 | **FMCW 2D 距离-多普勒处理**（numpy + matplotlib）：24 GHz、64 chirp × 512 采样、带宽 200 MHz（距离分辨率 0.75 m、速度分辨率 3.81 m/s）；三个目标 (30 m, −12 m/s)、(55 m, 5 m/s)、(80 m, 22 m/s) 加复高斯噪声，快/慢时间二维 FFT + 峰值检测，三维目标全部匹配真值，并输出距离-多普勒热力图 PNG |
| `verify_examples.py` | Python，自检 | 一键校验全部雷达例程：3 个 `.grc` 的 GRC 校验与代码生成、3 个流图实际运行并核对峰位/物理量、2D 脚本子进程运行并核对 3 个目标与 PNG 输出 |

## 怎么用

### 1. 用中文 GRC 打开（推荐）

双击便携包根目录的启动器打开中文 GRC，左侧「示例浏览器」里展开 **雷达探测例程** 分类即可看到上述 3 个 `.grc`，双击加载后点工具栏运行按钮即可（均为 `no_gui` 无界面图，运行结束自动停止，结果在变量/探针查看器中查看；可配合 `grctl` 的 `run` / `tap` 读取 `vector_sink`）。

或者用包内 `grctl.cmd` 命令行生成并运行（在**例程目录内**）：

```text
<包根>\grctl.cmd graph validate cw_doppler_radar.grc
<包根>\grctl.cmd graph generate cw_doppler_radar.grc
<包根>\bin\python.exe <包根>\home\tmp\grctl\build\cw_doppler_radar\cw_doppler_radar.py
```

（`graph generate` 的生成位置以 `grctl` 返回的 `py` 字段为准，新版可能生成到当前目录的 `.grctl/build/<图名>/`。）

### 2. 命令行自检

先 `call <包根>\setenv.cmd` 后用便携包自带的 Python，在**例程目录内**运行：

```text
python verify_examples.py                    # 一键自检全部雷达例程（应输出 7 / 7 项通过）
python fmcw_range_doppler_map.py             # 单独运行 2D 距离-多普勒演示，在当前目录写出 fmcw_range_doppler.png
python fmcw_range_doppler_map.py --outdir D:\some\dir   # 指定 PNG 输出目录
```

`verify_examples.py` 的中间产物写在 `<包根>\home\tmp\radar_demo_check\`，不写入例程目录；`fmcw_range_doppler_map.py` 默认在脚本所在目录写出 `fmcw_range_doppler.png`（单张图，可随用随删）。

## 实测记录（便携包内）

- **CW 多普勒**：4096 点 FFT 峰值位于 bin 27（频率分辨率 11.72 Hz），换算差频 316.4 Hz、目标速度 19.76 m/s（真值 20.0 m/s，误差来自 FFT 栅栏效应，理论最近 bin 即 27）；峰底比约 150 dB（无噪声仿真）。
- **LFM 匹配滤波**：匹配滤波输出峰值位于 399 号样点，扣掉脉冲宽度 99 得延迟 300 采样，换算距离 4496.9 m（真值 4496.9 m）；峰值约 9934，噪声底约 0.03 量级。
- **FMCW 双目标测距**：差拍 FFT 两个峰位于 bin 4 与 bin 8（距离 bin 宽 18.74 m），换算距离 74.9 m / 149.9 m（设定 75 m / 150 m），幅度比 0.60（设定 0.6）。
- **2D 距离-多普勒**：检测到 3 个目标，估值 (29.98 m, −11.44 m/s)、(54.71 m, 3.81 m/s)、(80.19 m, 22.87 m/s)，与真值 (30, −12)、(55, 5)、(80, 22) 在 1.5 个分辨单元（距离 0.75 m、速度 3.81 m/s）内匹配；PNG 热力图红「+」检测点与白圈真值点重合。
- **自检**：`verify_examples.py` 7 / 7 项通过（便携包 stage 与临时副本均实测）。

## 原理速览

| 例程 | 核心公式 | 分辨能力 |
| --- | --- | --- |
| CW 多普勒 | fd = 2·v·fc / c，FFT 峰值频率 → v = fd·c / (2·fc) | 频率分辨率 fs/N = 11.72 Hz，对应速度约 0.37 m/s |
| LFM 匹配滤波 | 匹配滤波器抽头 h[n] = conj(s[N−1−n])，峰值时刻 = 目标延迟 + 脉冲宽度 − 1 | 距离分辨率 c/(2B) = 75 m（B = 2 MHz） |
| FMCW 测距 | 差拍频率 fb = 2·R·slope / c，距离 bin 宽 = (fs/N)·c / (2·slope) | 距离分辨率 c/(2B) = 18.75 m；每 bin 约 18.74 m |
| FMCW 2D 处理 | 快时间 FFT 得距离、慢时间 FFT 得多普勒 fd = 2·v/λ；R = fb·c/(2·slope)，v = fd·λ/2 | 距离分辨率 0.75 m；速度分辨率 λ/(2·Nc·Tc) ≈ 3.81 m/s |

说明：GRC 图里的波形向量由变量表达式生成（`cmath.exp`），GRC 生成的脚本不会自动导入 `cmath`，因此图中额外放了一个值为 `__import__("cmath")` 的变量 `cmath` 供后续表达式引用；numpy / matplotlib 仅 2D 脚本使用。

## 边界与限制（请先看这一节）

- **全部为离线数值仿真，不接收也不发射任何射频信号**。链路中省略了实际雷达的射频前端、天线方向图、脉冲压缩窗加权（旁瓣抑制）、多目标 CFAR 检测、通道校正与硬件损伤（I/Q 不平衡、相位噪声、频率漂移）；目的是把测速/测距信号处理链条拆开看清楚。
- **量化误差**：CW 与 FMCW 例程只取 FFT 峰值 bin 换算物理量，存在 FFT 栅栏效应（最大 ±0.5 bin）：CW 约 ±0.18 m/s，FMCW 约 ±9.4 m（半 bin）；实际工程中可加插值（如抛物线 / 相位差分）提高估计精度，本组例程为保持结构直观未加入。
- **FMCW 单 chirp 无速度信息**：`fmcw_radar_range_fft.grc` 只做距离维（一个 chirp 的差拍 FFT），无法区分速度；`fmcw_range_doppler_map.py` 才使用多 chirp 慢时间 FFT 得到速度维。
- **LFM 距离无模糊范围**：脉冲重复间隔 1000 采样（100 µs），对应无模糊距离约 15 km；本图只取 1024 个输出样点（覆盖延迟 ≤ 925 采样 ≈ 13.9 km），超出后会出现距离折叠。
- **参数可在 GRC 中直接修改**：目标距离 / 速度 / 延迟 / 采样率 / 点数都是变量，改动后运行即可观察峰值变化；若改 `chirp_bw`、`slope` 等需同时保证差拍频率低于 fs/2（否则 FFT 会出现镜像 / 混叠）。
- **2D 脚本依赖**：numpy 与 matplotlib 已随便携包附带；若用系统 Python 运行需自行安装。

## 常见问题

| 现象 | 处理 |
| --- | --- |
| GRC 示例浏览器里看不到雷达例程 | 确认运行的是便携包内 GRC，或检查 `GRC_CONF_GRC_EXAMPLES_PATH` 是否指向包内 `share\gnuradio\examples`（`setenv.cmd` 已设置） |
| 自检报找不到便携包根目录 | 在例程目录内运行，或先 `call <包根>\setenv.cmd`（会设置 `GRROOT`） |
| 自检报 FFTW / 缓冲对齐 warning | `buffer_double_mapped` 的对齐提示属于 GNU Radio 正常日志，不影响结果 |
| 修改参数后峰值不对 | 检查 `slope`、`fs`、`fft_len` 是否自洽（差拍 < fs/2；`fft_len` 不超过输出样点数） |
| 中文路径下运行 | 便携包已做宽路径修复，中文+空格路径正常；2D 脚本用 `--outdir` 指定输出目录时同样支持中文路径 |

## English Summary

This folder ships with the GNU Radio 3.10.12 Chinese portable package and provides ready-to-run radar signal-processing teaching examples (all offline numerical simulations — no RF hardware and no transmission):

- **`cw_doppler_radar.grc`** — CW Doppler velocity measurement: 10 kHz baseband carrier, 2.4 GHz RF, 20 m/s target (theoretical Doppler shift ≈ 320.1 Hz); conjugate multiplication of transmit and echo, 1 kHz low-pass, 4096-point FFT (Blackman-Harris). Peak bin 27 → 316.4 Hz → **19.76 m/s**.
- **`pulse_lfm_matched_filter.grc`** — LFM pulse compression: 10 MHz sample rate, 100-sample (10 µs) pulse, 2 MHz bandwidth (range resolution c/(2B) ≈ 75 m), 1000-sample PRI; target echo delayed 300 samples (~4497 m) plus Gaussian noise is compressed with the conjugate-reversed pulse; peak at **sample 399** (delay = 399 − 99 = 300).
- **`fmcw_radar_range_fft.grc`** — FMCW two-target ranging: 20 MHz sample rate, 2000 samples/chirp (100 µs), 8 MHz sweep (slope 8e10 Hz/s, range resolution 18.75 m); targets at **75 m / 150 m** (delays 10 / 20 samples, second amplitude 0.6) give beat tones 40 kHz / 80 kHz → FFT peaks at **bin 4 / bin 8**, amplitude ratio ≈ 0.6.
- **`fmcw_range_doppler_map.py`** — 2D range-Doppler processing (numpy + matplotlib): 24 GHz, 64 chirps × 512 samples, 200 MHz bandwidth (0.75 m range resolution, 3.81 m/s velocity resolution); three targets (30 m, −12 m/s), (55 m, 5 m/s), (80 m, 22 m/s) with complex Gaussian noise; 2D FFT and peak detection match all three targets and save a range-Doppler heatmap PNG.
- **`verify_examples.py`** — runs all checks: GRC validation/code generation for the 3 graphs, actual flowgraph execution against expected peak locations and physical quantities, and the 2D script subprocess (3 targets + PNG); **7 / 7 pass** in the portable package.

Limits: all examples are offline simulations without RF front-end, windowing/sidelobe control, CFAR detection or hardware impairments; FFT-bin quantization errors remain (≈ ±0.18 m/s for CW, ±9.4 m for FMCW); a single FMCW chirp gives range only (velocity needs the multi-chirp 2D script); the LFM PRI gives an unambiguous range of about 15 km. Waveform vectors are generated by GRC variable expressions using `cmath` (hence the `cmath = __import__("cmath")` helper variable), and the 2D script needs numpy/matplotlib which are bundled with the portable package.
