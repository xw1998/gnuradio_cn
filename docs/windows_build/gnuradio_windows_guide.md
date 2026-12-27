# GNU Radio 3.10.12 on Windows：从源码构建、验证与实测记录

本文档描述在 Windows 10/11 上用 MSYS2 UCRT64 工具链从 GNU Radio 3.10.12.0 源码构建、安装、验证并做增量修改的流程。文中 `<repo>`、`<ascii-src>`、`<build>`、`<prefix>`、`<ucrt64>`、`<tmp>` 为占位符，请替换为本地目录；**源码与构建目录请使用纯 ASCII 路径**（原因见 §4.2）。

## 1. 环境与目录约定

| 用途 | 占位符 | 说明 |
| --- | --- | --- |
| 源码仓库 | `<repo>` | 本仓库（tag v3.10.12.0 + 本项目的文档/发行改动） |
| 源码 ASCII 入口 | `<ascii-src>` | NTFS 目录联接 → `<repo>`；构建必须走 ASCII 路径 |
| 构建目录 | `<build>` | CMake + Ninja，`CMAKE_BUILD_TYPE=Release` |
| 安装前缀 | `<prefix>` | `bin / lib / include / share / etc`，源码编译产物 |
| 工具链 | `<ucrt64>` | MSYS2 UCRT64：gcc/g++、cmake、ninja、boost、pybind11、cppzmq |
| 临时目录 | `<tmp>` | 构建日志、验证脚本与临时文件 |

工具链自检要求：`gcc`、`g++`、`cmake`、`ninja`、`make`、`pkg-config` 均来自 UCRT64；`PYTHONHOME` / `PYTHONPATH` 不应指向其它 Python（避免 `SRE module mismatch` 等混用问题）。

## 2. 标准闭环：配置 → 构建 → 安装 → 验证

以下命令均在 MSYS2 UCRT64 bash 中执行（`MSYSTEM=UCRT64`，`TMP/TEMP` 指到 `<tmp>`）。

### 2.1 配置（首次或改 CMake 选项时）

```bash
cmake -S "<ascii-src>" -B "<build>" -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_INSTALL_PREFIX="<prefix>" \
  -DBoost_USE_STATIC_LIBS=OFF \
  -DBoost_ATOMIC_LIBRARY="<ucrt64>/bin/libboost_atomic-mt.dll" \
  -DBoost_CHRONO_LIBRARY="<ucrt64>/bin/libboost_chrono-mt.dll" \
  -DBoost_DATE_TIME_LIBRARY="<ucrt64>/bin/libboost_date_time-mt.dll" \
  -DBoost_PROGRAM_OPTIONS_LIBRARY="<ucrt64>/bin/libboost_program_options-mt.dll" \
  -DBoost_THREAD_LIBRARY="<ucrt64>/bin/libboost_thread-mt.dll" \
  -DBoost_UNIT_TEST_FRAMEWORK_LIBRARY="<ucrt64>/bin/libboost_unit_test_framework-mt.dll" \
  -DENABLE_CTRLPORT_THRIFT=OFF \
  -DMATHJAX2_JS_PATH="<ucrt64>/share/mathjax2" \
  -DENABLE_GRC=OFF -DENABLE_GR_QT=OFF -DENABLE_GR_QTGUI=OFF -DENABLE_DOXYGEN=OFF \
  -DENABLE_PYTHON=ON -DENABLE_TESTING=ON
```

Boost 库文件名以本机 UCRT64 实际文件为准（`libboost_*-mt.dll` 或 `libboost_*.dll`），用 `ls <ucrt64>/bin/libboost_*.dll` 核对。

### 2.2 增量构建

```bash
cmake --build "<build>" -j 12
```

全量约 1500+ 目标；只改一两个 C++/Python 文件时是增量的。判据：退出码 0（日志结尾 `NINJA_RC=0`）。

### 2.3 安装到前缀

```bash
cmake --install "<build>" --prefix "<prefix>"
```

判据：退出码 0（日志结尾 `INSTALL_RC=0`）。

### 2.4 验证

验证脚本要求：先 `os.add_dll_directory` 再 `import ctypes` / `import gnuradio`；断言加载的 `libgnuradio-*.dll` 都在 `<prefix>/bin` 下；跑 500 Hz 余弦源 → `blocks.head(1000)` → `vector_sink_f`，得到 1000 样本、max 1.000 / min -1.000，打印 `FLOWGRAPH_OK`。

## 3. 源码可改性实测

在 `gr-analog/lib/sig_source_impl.cc` 构造函数里临时插入一行 `std::fprintf(stderr, ...)`，增量构建只重编 14 个目标、重链 13 个，安装并验证后 marker 出现在 stderr，流图仍 `FLOWGRAPH_OK`；随后还原源码并重新构建/安装/验证，确认 marker 消失且 DLL 与构建产物 sha256 一致。说明“改源码 → 重新编译 → 验证”闭环有效。

## 4. 实测踩坑与做法

### 4.1 `0xC0000135 STATUS_DLL_NOT_FOUND`：被注入的终端里 gcc 族起不来

在带有第三方删除保护 / DLL 注入钩子的进程树中启动 `gcc / g++ / cc1 / collect2 / ninja / pkg-config`，会直接以 `0xC0000135` 退出（只加载 `ntdll/kernel32/KernelBase` 后即退出）；而 `cmake / as / ld / ar / objdump` 不受影响。
**做法**：在干净终端（或通过 WMI `Win32_Process.Create` 在受注入影响进程树之外）启动构建；包装脚本统一设置 `MSYSTEM=UCRT64`、清空 `PYTHONHOME/PYTHONPATH`、`TMP/TEMP/TMPDIR` 指向 `<tmp>`。

### 4.2 中文源码路径导致 CMake `SyntaxError`

`cmake/Modules/GrPython.cmake` 会生成 `hashlib.md5(b'<路径列表>')` 这类 bytes 字面量；源码路径含非 ASCII 字符时 Python 报 `SyntaxError: bytes can only contain ASCII literal characters`。
**做法**：不移动仓库，建立 ASCII 目录联接 `<ascii-src>` → `<repo>`，`cmake -S` 使用联接路径（CMake 不会解析回中文真实路径）。

### 4.3 Boost 静态库与 DLL 符号重复定义

MinGW 自动导出全部符号，Boost 静态库与 `libgnuradio-runtime.dll.a` 会冲突（`multiple definition of boost::thread::get_id() ...`）。
**做法**（参考 MSYS2 `mingw-w64-gnuradio` PKGBUILD）：`-DBoost_USE_STATIC_LIBS=OFF`，并把 atomic / chrono / date_time / program_options / thread / unit_test_framework 六个 Boost 库显式指向 `<ucrt64>/bin` 下的 DLL。

### 4.4 其它配置项

- `-DENABLE_CTRLPORT_THRIFT=OFF`：UCRT64 未装 thrift，关闭不影响流图。
- `-DMATHJAX2_JS_PATH=<ucrt64>/share/mathjax2`：仅为消警告。
- `-DENABLE_GRC=OFF -DENABLE_GR_QT=OFF -DENABLE_GR_QTGUI=OFF -DENABLE_DOXYGEN=OFF`：源码构建默认不编 GUI/文档；需要 GRC 时另装 Qt5/PyQt5 后打开对应开关重配。
- `-DENABLE_PYTHON=ON -DENABLE_TESTING=ON`：编译 Python 绑定与测试目标。

### 4.5 源码产物被 pacman 版 GNU Radio DLL 遮蔽（最隐蔽）

若 UCRT64 中通过 pacman 装过 `mingw-w64-ucrt-x86_64-gnuradio`，其 `libgnuradio-*.dll` 位于 `<ucrt64>/bin`；Windows 加载器把**可执行文件所在目录**排在 PATH / `os.add_dll_directory` 之前，用 `<ucrt64>/bin/python.exe` 跑时加载的仍是 pacman 版 DLL，改了源码也不生效（假绿）。另外 MSYS 形式的 PATH 对 Windows 加载器不可靠，`_ctypes` 等扩展又需要 `add_dll_directory` 补 `libffi-8.dll`、`libpython3.14.dll`，因此必须在 `import ctypes` 之前调用 `add_dll_directory`。
**做法**：把 `<ucrt64>/bin/python.exe` 复制为 `<prefix>/bin/python_gr_src.exe`（让应用目录就是刚编的 DLL 目录）；脚本先 `add_dll_directory` 三个目录（`<ucrt64>/bin`、`<prefix>/bin`、`<prefix>/lib`），并设置 `PYTHONHOME=<ucrt64>`、`PYTHONPATH=<prefix>/lib/python3.14/site-packages`；验证脚本断言三个 `libgnuradio-*.dll` 的模块路径都以 `<prefix>/bin` 开头。

### 4.6 验证时两条无害日志

`vmcircbuf_prefs ... failed to open`（首次运行 prefs 文件不存在，会自动生成）与 `set_thread_name ... not implemented on this platform`（Windows 平台未实现的线程命名）。

## 5. 验证结果（实测）

| 项目 | 结果 |
| --- | --- |
| 配置 | `CMAKE_RC=0`（Ninja，Release） |
| 编译 | 1533/1533 目标，0 错误 |
| 安装 | `INSTALL_RC=0` |
| 源码运行验证 | `gnuradio-config-info --version` = `3.10.12.0`；Python 导入 `gnuradio.gr/blocks/analog`；三 DLL 路径断言通过；余弦流图 1000 样本 max 1.000 / min -1.000，`FLOWGRAPH_OK` |
| 增量闭环 | 改 `sig_source_impl.cc` → 重编 14 目标 / 重链 13 → 安装 → marker 出现 → 还原 → 不再出现、sha256 一致 |
| ctest 全量 | 266 项：265 通过 / 1 失败，耗时约 119 s（`ctest -j 4 --timeout 180`） |
| 常用模块例程 | 10/10 PASS（`common_modules_check.py`） |
| 次要模块最小流图 | 16 项：12 PASS / 4 SKIP / 0 FAIL（`extra_modules_check.py`） |

ctest 唯一失败为 `qa_fastnoise` 的 `test_001_real_laplacian_moments`：固定种子（seed=43，num=2²²）下 1e6 样本方差 1.99293，与期望 2 差 0.00707，超 `assertAlmostEqual(places=2)` 的 0.005 容差；重跑 5 次完全一致（确定性），其余 11 个子测通过。按 Laplace 样本方差理论标准差 ≈0.0045，属 1.6σ 统计涨落踩线，不是构建缺陷，未改源码。

次要模块 4 个 SKIP 原因：`iio`（无 PlutoSDR 设备）、`soapy`（无 SoapySDR 设备/模块）、`uhd`（本次构建未带 UHD Python wrapper，且无 USRP 硬件）、`ctrlport`（只有 monitor 类，无可接的 DSP 块）。其余 `dtv / fec 编解码 / network / pdu / trellis / wavelet / vocoder / zeromq / audio / video_sdl` 均实际运行通过。

例程脚本中的 API 注意点（接法/语义坑，非 GNU Radio 缺陷）：
- `fec.encoder/decoder` 第 2、3 参数是 itemsize（`gr.sizeof_char`）；`puncpat` 缺省 None 会抛 TypeError，显式给 `'11'`；`cc_decoder` 吃中心 128 的软判决 uchar，需经 `map_bb([-1,1])` → `char_to_float` → `extended_decoder`；Python 自定义块必须保留局部引用避免被 GC。
- `dtv.atsc_randomizer` 固定 itemsize 256；`wavelet_ff(N,20,True)` 固定 itemsize `N*4`，都要用 `stream_to_vector` / `vector_to_stream` 包一层。
- `pdu.pdu_to_stream_b` 要真正的 PDU（`pmt.cons(pmt.PMT_NIL, pmt.init_u8vector(...))`）。
- `trellis.fsm` 用 fsm 文件而不是整数构造；`viterbi_b` 输入是浮点度量，必须接 `trellis.metrics_i(fsm.O(), 1, list(range(fsm.O())), digital.TRELLIS_HARD_SYMBOL)`；`viterbi_b` 按 K 分块回溯，尾部不足 K 要补零 flush，块边界用 `S0=-1, SK=-1`。
- `zeromq` 不能 `tb.run()`，要 `tb.start()` → 轮询 → `tb.stop()` / `tb.wait()`；`pub_sink` 签名与 `push_sink` 不同。

## 6. 已知限制

- 源码构建未编 GRC / Qt GUI / 文档；便携包另行预编译并包含 GRC Qt/GTK。
- 仅覆盖 MSYS2 UCRT64 工具链；无 MinGW32 / MSVC / clang-cl 配置。
- 源码产物需注意 PATH 与 `os.add_dll_directory`（§4.5），不做全局安装以免与 pacman 包冲突。
- ctest 的 `qa_fastnoise` 容差问题见 §5，属统计边界而非缺陷。

## 7. English Summary

This guide documents building GNU Radio 3.10.12.0 from source on Windows with MSYS2 UCRT64 (Ninja, Release), installing to a prefix, and verifying real flowgraphs. Key practical findings: use an ASCII junction for the source path (CMake generates non-ASCII bytes literals otherwise); disable Boost static linking and point the six Boost libraries at UCRT64 DLLs; avoid starting gcc-family tools inside processes with third-party DLL injection; copy `python.exe` into the install prefix as `python_gr_src.exe` and call `os.add_dll_directory` before `import ctypes` so freshly built DLLs are not shadowed by pacman-installed GNU Radio DLLs. Verified: 1533/1533 targets, 265/266 ctest (one deterministic tolerance-edge failure in `qa_fastnoise`), 10/10 common-module checks and 12 PASS / 4 SKIP secondary-module flowgraphs.
