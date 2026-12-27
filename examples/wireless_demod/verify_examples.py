#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""无线解调例程自检脚本（在本例程目录内用便携包自带的 Python 运行）。

检查内容：
  1. demo_broadcast_offline.py 离线生成 FM/AM 演示 IQ 并解调出 WAV，校验主音 + 电平；
  2. 所有 .grc 图通过 GRC 校验并生成 Python 代码；
  3. fm_broadcast_file.grc / am_broadcast_file.grc 生成的脚本实际运行，输出 WAV 主音正确；
  4. wifi_80211_ofdm_loopback.grc / lte_ofdm_downlink_loopback.grc 生成的脚本实际运行，
     接收字节与发送载荷一致；
  5. Qt 界面图（fm/am_broadcast_hackrf、nbfm_hackrf、airband_am_hackrf、wifi_2g4_monitor、
     lte_band_monitor、adsb_1090_monitor）只做校验与代码生成
     （运行需要 HackRF 硬件和桌面环境，不在自动自检范围）。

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
sys.path.insert(0, HERE)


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

OFFLINE_GRCS = ["fm_broadcast_file.grc", "am_broadcast_file.grc"]
LOOPBACK_GRCS = ["wifi_80211_ofdm_loopback.grc", "lte_ofdm_downlink_loopback.grc"]
GUI_GRCS = ["fm_broadcast_hackrf.grc", "am_broadcast_hackrf.grc",
            "nbfm_hackrf.grc", "airband_am_hackrf.grc",
            "wifi_2g4_monitor.grc", "lte_band_monitor.grc",
            "adsb_1090_monitor.grc"]

# 与 make_loopbacks 中写入的载荷一致（50 字节）
LOOPBACK_PAYLOAD = {
    "wifi_80211_ofdm_loopback": b"GNU Radio 802.11a/g OFDM loopback test payload OK!",
    "lte_ofdm_downlink_loopback": b"GNU Radio LTE-style OFDM downlink payload test OK!",
}
OFFLINE_WAVS = {"fm_broadcast_file": ("fm_demo_out.wav", 1000.0),
                "am_broadcast_file": ("am_demo_out.wav", 1000.0)}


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

    # 1) 离线演示：生成 IQ 并解调
    import demo_broadcast_offline as demo
    ok, _ = demo.run(quiet=True)
    record("离线演示 FM/AM 解调（1 kHz 单音）", ok)

    # 2~4) 校验 / 生成 / 运行
    build_root = os.path.join(ROOT, "home", "tmp", "wireless_demo_check")
    for grc in OFFLINE_GRCS + LOOPBACK_GRCS + GUI_GRCS:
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

        if grc in OFFLINE_GRCS:
            t0 = time.time()
            p = subprocess.run([sys.executable, py_path], cwd=HERE, timeout=300,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            wav, tone = OFFLINE_WAVS[name]
            if p.returncode != 0:
                record("运行 " + grc, False, "退出码 %d: %s" % (p.returncode, p.stdout.decode("utf-8", "replace")[-300:]))
                continue
            a = demo.analyze_wav(os.path.join(HERE, wav), tone)
            record("运行 " + grc, a["ok"], "→ %s 主频 %.1f Hz，RMS %.1f dBFS（%.1f s）"
                   % (wav, a["fpeak"], a["rms_db"], time.time() - t0))
        elif grc in LOOPBACK_GRCS:
            try:
                mod = load_module(py_path)
                tb = getattr(mod, name)()
                tb.run()
                data = bytes(int(v) for v in tb.rx_bytes.data())
                payload = LOOPBACK_PAYLOAD[name]
                ok = data[:len(payload)] == payload
                record("运行 " + grc, ok, "接收 %d 字节，载荷%s" % (len(data), "一致" if ok else "不一致"))
            except Exception as e:
                record("运行 " + grc, False, str(e))

    passed = sum(1 for _, ok, _ in results if ok)
    total = len(results)
    print("\n自检结果：%d / %d 项通过" % (passed, total))
    return 0 if passed == total else 1


if __name__ == "__main__":
    sys.exit(main())
