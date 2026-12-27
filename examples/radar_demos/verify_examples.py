#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""雷达探测例程自检脚本（在便携包内用自带的 Python 运行）。

检查内容：
  1. 三个 .grc 图通过 GRC 校验并生成 Python 代码（语法检查通过）；
  2. cw_doppler_radar.grc 生成的脚本实际运行：FFT 峰值 bin 与速度换算在允许误差内；
  3. pulse_lfm_matched_filter.grc 生成的脚本实际运行：匹配滤波峰值位于 399 号样点，
     对应目标延迟 300 采样、距离约 4497 m；
  4. fmcw_radar_range_fft.grc 生成的脚本实际运行：差拍 FFT 在 bin 4 与 bin 8 出现两个
     距离峰（对应 75 m / 150 m），幅度比约 0.6；
  5. fmcw_range_doppler_map.py 子进程运行：三个目标的二维距离-多普勒检测全部匹配真值，
     并输出 PNG 热力图（输出写在包内临时目录，不污染例程目录）；
  6. sar_point_target_imaging.py 子进程运行：距离-多普勒算法对 5 个点目标成像与峰值检测
     全部匹配真值，并输出 PNG 图像（输出写在包内临时目录）。

用法：
    python verify_examples.py
退出码 0 表示全部通过。
"""
import importlib.util
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))

C = 299792458.0


def find_root():
    cands = [os.environ.get("GRROOT")]
    p = HERE
    for _ in range(10):
        cands.append(p)
        p = os.path.dirname(p)
    for c in cands:
        if c and os.path.isfile(os.path.join(c, "grctl.cmd")):
            return c
    return None


ROOT = find_root()
if ROOT and ROOT not in sys.path:
    sys.path.insert(0, ROOT)

GRCS = ["cw_doppler_radar.grc", "pulse_lfm_matched_filter.grc", "fmcw_radar_range_fft.grc"]


def load_module(py_path):
    name = "grc_gen_" + os.path.splitext(os.path.basename(py_path))[0]
    spec = importlib.util.spec_from_file_location(name, py_path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def main():
    results = []

    def record(name, ok, detail=""):
        results.append((name, ok, detail))
        print("[%s] %s %s" % ("通过" if ok else "失败", name, detail))

    if ROOT is None:
        print("失败：未找到便携包根目录（grctl.cmd）。请在便携包的例题目录中运行本脚本，或设置 GRROOT。")
        return 2
    try:
        from grctl import gcompiler
    except Exception as e:
        print("失败：无法导入 grctl 编译器：%s" % e)
        return 2

    build_root = os.path.join(ROOT, "home", "tmp", "radar_demo_check")

    for grc in GRCS:
        path = os.path.join(HERE, grc)
        name = os.path.splitext(grc)[0]
        out_dir = os.path.join(build_root, name)
        try:
            okc, py_path, errors, warnings = gcompiler.compile_graph(path, out_dir)
        except Exception as e:
            record("校验 " + grc, False, str(e))
            continue
        if not okc:
            record("校验 " + grc, False, "; ".join(errors[:3]))
            continue
        try:
            with open(py_path, encoding="utf-8") as f:
                compile(f.read(), py_path, "exec")
        except Exception as e:
            record("校验 " + grc, False, "生成的 Python 语法错误: %s" % e)
            continue
        record("校验并生成 Python " + grc, True)

    # 2) CW 多普勒测速
    try:
        py = os.path.join(build_root, "cw_doppler_radar", "cw_doppler_radar.py")
        mod = load_module(py)
        t0 = time.time()
        tb = mod.cw_doppler_radar()
        tb.run()
        d = list(tb.sink.data())
        nfft = 4096
        if len(d) != nfft:
            record("运行 cw_doppler_radar.grc", False, "输出长度 %d != %d" % (len(d), nfft))
        else:
            pk = max(range(nfft), key=lambda i: d[i])
            f_peak = pk * 48000.0 / nfft
            v_est = f_peak * C / (2.0 * 2.4e9)
            med = sorted(d)[nfft // 2] + 1e-12
            ratio_db = 10.0 * __import__("math").log10((d[pk] + 1e-12) / med)
            ok = abs(pk - 27) <= 1 and abs(v_est - 20.0) <= 1.5 and ratio_db > 20.0
            record("运行 cw_doppler_radar.grc", ok,
                   "→ 峰值 bin %d，fd %.1f Hz，v≈%.2f m/s（真值 20.0），峰底比 %.0f dB（%.2f s）"
                   % (pk, f_peak, v_est, ratio_db, time.time() - t0))
    except Exception as e:
        record("运行 cw_doppler_radar.grc", False, str(e))

    # 3) LFM 脉冲匹配滤波
    try:
        py = os.path.join(build_root, "pulse_lfm_matched_filter", "pulse_lfm_matched_filter.py")
        mod = load_module(py)
        tb = mod.pulse_lfm_matched_filter()
        t0 = time.time()
        tb.run()
        d = list(tb.sink.data())
        if len(d) != 1024:
            record("运行 pulse_lfm_matched_filter.grc", False, "输出长度 %d != 1024" % len(d))
        else:
            pk = max(range(len(d)), key=lambda i: d[i])
            delay = pk - 99
            rng_m = delay * C / (2.0 * 10e6)
            ok = abs(pk - 399) <= 1 and abs(delay - 300) <= 1 and abs(rng_m - 4496.9) <= 25.0
            record("运行 pulse_lfm_matched_filter.grc", ok,
                   "→ 峰值样点 %d（延迟 %d 采样），距离≈%.1f m（真值 4496.9），峰值%.0f（%.2f s）"
                   % (pk, delay, rng_m, d[pk], time.time() - t0))
    except Exception as e:
        record("运行 pulse_lfm_matched_filter.grc", False, str(e))

    # 4) FMCW 双目标距离 FFT
    try:
        py = os.path.join(build_root, "fmcw_radar_range_fft", "fmcw_radar_range_fft.py")
        mod = load_module(py)
        tb = mod.fmcw_radar_range_fft()
        t0 = time.time()
        tb.run()
        d = list(tb.sink.data())
        nfft = 2000
        if len(d) != nfft:
            record("运行 fmcw_radar_range_fft.grc", False, "输出长度 %d != %d" % (len(d), nfft))
        else:
            p1 = max(range(1, 60), key=lambda i: d[i])
            p2 = max([i for i in range(5, 40) if abs(i - p1) > 2], key=lambda i: d[i])
            bin_range = (20e6 / nfft) * C / (2.0 * 8e10)   # 18.74 m
            r1, r2 = p1 * bin_range, p2 * bin_range
            amp_ratio = (d[p2] / (d[p1] + 1e-12)) ** 0.5
            ok = (abs(p1 - 4) <= 1 and abs(p2 - 8) <= 1 and abs(r1 - 75.0) <= 18.75
                  and abs(r2 - 150.0) <= 18.75 and abs(amp_ratio - 0.6) <= 0.08)
            record("运行 fmcw_radar_range_fft.grc", ok,
                   "→ 峰 bin %d/%d，距离 %.1f/%.1f m（真值 75/150），幅度比 %.2f（真值 0.6，%.2f s）"
                   % (p1, p2, r1, r2, amp_ratio, time.time() - t0))
    except Exception as e:
        record("运行 fmcw_radar_range_fft.grc", False, str(e))

    # 5) 2D 距离-多普勒处理脚本
    try:
        out_dir = os.path.join(build_root, "range_doppler")
        os.makedirs(out_dir, exist_ok=True)
        t0 = time.time()
        p = subprocess.run([sys.executable, os.path.join(HERE, "fmcw_range_doppler_map.py"),
                            "--outdir", out_dir],
                           cwd=HERE, timeout=180,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        txt = p.stdout.decode("utf-8", "replace")
        png = os.path.join(out_dir, "fmcw_range_doppler.png")
        ok = p.returncode == 0 and "全部通过" in txt and os.path.isfile(png) and os.path.getsize(png) > 1000
        record("运行 fmcw_range_doppler_map.py（3 目标 2D 检测）", ok,
               "→ 退出码 %d，PNG %s（%.2f s）"
               % (p.returncode, "已生成" if os.path.isfile(png) else "缺失", time.time() - t0))
    except Exception as e:
        record("运行 fmcw_range_doppler_map.py（3 目标 2D 检测）", False, str(e))

    # 6) SAR 点目标成像脚本
    try:
        out_dir = os.path.join(build_root, "sar")
        os.makedirs(out_dir, exist_ok=True)
        t0 = time.time()
        p = subprocess.run([sys.executable, os.path.join(HERE, "sar_point_target_imaging.py"),
                            "--outdir", out_dir],
                           cwd=HERE, timeout=180,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        txt = p.stdout.decode("utf-8", "replace")
        png = os.path.join(out_dir, "sar_point_targets.png")
        ok = p.returncode == 0 and "全部通过" in txt and os.path.isfile(png) and os.path.getsize(png) > 1000
        record("运行 sar_point_target_imaging.py（5 目标 SAR 成像）", ok,
               "→ 退出码 %d，PNG %s（%.2f s）"
               % (p.returncode, "已生成" if os.path.isfile(png) else "缺失", time.time() - t0))
    except Exception as e:
        record("运行 sar_point_target_imaging.py（5 目标 SAR 成像）", False, str(e))

    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print("\n自检结果：%d / %d 项通过" % (passed, total))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
