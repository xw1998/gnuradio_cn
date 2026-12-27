#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线生成 FM / AM 演示 IQ 并用 GNU Radio 解调出 WAV（无需无线电硬件）。

用法（在本例程目录内）：
    python demo_broadcast_offline.py
    python demo_broadcast_offline.py --duration 1.0 --tone 1000

会在本目录生成 4 个文件：
    fm_demo_iq.c64   2.4 Msps complex64 浮点 IQ，FM 调频（75 kHz 频偏、1 kHz 单音）
    am_demo_iq.c64   2.4 Msps complex64 浮点 IQ，AM 调幅（50% 调制度、1 kHz 单音）
    fm_demo_out.wav  48 kHz 单声道 WAV（解调结果）
    am_demo_out.wav  48 kHz 单声道 WAV（解调结果）

解调链参数与 fm_broadcast_file.grc / am_broadcast_file.grc 完全一致，
所以也可以先用本脚本生成 iq 文件，再用 GRC 打开这两个 .grc 运行。
"""
import argparse
import os
import sys
import wave

import numpy as np
from gnuradio import analog, blocks, filter as grfilter, gr
from gnuradio.fft import window

HERE = os.path.dirname(os.path.abspath(__file__))
SAMP_RATE = 2.4e6
FM_RF_DECIM = 5
FM_AUDIO_DECIM = 10
AM_RF_DECIM = 10
AM_AUDIO_DECIM = 5


def make_fm_iq(duration=1.0, tone=1000.0, deviation=75e3, seed=0, path=None):
    """FM 调频信号：1 kHz 单音、75 kHz 频偏，载波正好位于 0 Hz 中频。"""
    fs = SAMP_RATE
    n = int(fs * duration)
    t = np.arange(n) / fs
    mod = np.sin(2.0 * np.pi * tone * t)
    phase = 2.0 * np.pi * np.cumsum(deviation * mod) / fs
    rng = np.random.default_rng(seed)
    noise = 0.01 * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
    iq = (0.7 * np.exp(1j * phase) + noise).astype(np.complex64)
    path = path or os.path.join(HERE, "fm_demo_iq.c64")
    iq.tofile(path)
    return path, n


def make_am_iq(duration=1.0, tone=1000.0, depth=0.5, offset=0.0, seed=0, path=None):
    """AM 调幅信号：1 kHz 单音、50% 调制度，载波位于 offset Hz 中频（默认 0）。"""
    fs = SAMP_RATE
    n = int(fs * duration)
    t = np.arange(n) / fs
    env = 1.0 + depth * np.sin(2.0 * np.pi * tone * t)
    rng = np.random.default_rng(seed)
    noise = 0.01 * (rng.standard_normal(n) + 1j * rng.standard_normal(n))
    iq = (0.5 * env * np.exp(2j * np.pi * offset * t) + noise).astype(np.complex64)
    path = path or os.path.join(HERE, "am_demo_iq.c64")
    iq.tofile(path)
    return path, n


def demod_fm(iq_path, wav_path):
    fs = SAMP_RATE
    quad_rate = fs / FM_RF_DECIM
    audio_rate = int(quad_rate / FM_AUDIO_DECIM)
    tb = gr.top_block("demo_fm_offline")
    src = blocks.file_source(gr.sizeof_gr_complex, iq_path, False, 0, 0)
    chan = grfilter.freq_xlating_fir_filter_ccc(
        FM_RF_DECIM, grfilter.firdes.low_pass(1.0, fs, 100e3, 20e3, window.WIN_HAMMING, 6.76), 0.0, fs)
    wfm = analog.wfm_rcv(quad_rate=quad_rate, audio_decimation=FM_AUDIO_DECIM)
    vol = blocks.multiply_const_ff(0.5)
    sink = blocks.wavfile_sink(wav_path, 1, audio_rate, blocks.FORMAT_WAV, blocks.FORMAT_PCM_16)
    tb.connect(src, chan, wfm, vol, sink)
    tb.run()
    return audio_rate


def demod_am(iq_path, wav_path):
    fs = SAMP_RATE
    chan_rate = fs / AM_RF_DECIM
    audio_rate = int(chan_rate / AM_AUDIO_DECIM)
    tb = gr.top_block("demo_am_offline")
    src = blocks.file_source(gr.sizeof_gr_complex, iq_path, False, 0, 0)
    chan = grfilter.freq_xlating_fir_filter_ccc(
        AM_RF_DECIM, grfilter.firdes.low_pass(1.0, fs, 8e3, 4e3, window.WIN_HAMMING, 6.76), 0.0, fs)
    am = analog.am_demod_cf(channel_rate=chan_rate, audio_decim=AM_AUDIO_DECIM,
                            audio_pass=5000.0, audio_stop=5500.0)
    vol = blocks.multiply_const_ff(0.5)
    sink = blocks.wavfile_sink(wav_path, 1, audio_rate, blocks.FORMAT_WAV, blocks.FORMAT_PCM_16)
    tb.connect(src, chan, am, vol, sink)
    tb.run()
    return audio_rate


def analyze_wav(path, tone=None):
    """读 WAV，返回 dict：采样率、时长、RMS(dBFS)、峰值频率(Hz)、是否通过。"""
    with wave.open(path, "rb") as w:
        nch = w.getnchannels()
        width = w.getsampwidth()
        rate = w.getframerate()
        nframes = w.getnframes()
        raw = w.readframes(nframes)
    assert width == 2 and nch == 1, "期望 16 位单声道 WAV：width=%d nch=%d" % (width, nch)
    x = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    dur = nframes / float(rate)
    rms = float(np.sqrt(np.mean(x * x))) if nframes else 0.0
    rms_db = 20.0 * np.log10(rms) if rms > 0 else -999.0
    # 去掉前 0.05 s 的滤波器瞬态
    seg = x[int(0.05 * rate):] if nframes > int(0.1 * rate) else x
    win = np.hanning(len(seg))
    spec = np.abs(np.fft.rfft(seg * win))
    freqs = np.fft.rfftfreq(len(seg), 1.0 / rate)
    mask = (freqs >= 50.0) & (freqs <= 8000.0)
    fpeak = float(freqs[mask][np.argmax(spec[mask])]) if mask.any() else 0.0
    peak_frac = float(np.mean(np.abs(x) > 0.999)) if nframes else 1.0
    ok = rms_db > -40.0 and rms_db < -1.0 and peak_frac < 0.01
    if tone is not None:
        ok = ok and abs(fpeak - tone) <= 60.0
    return {"rate": rate, "duration": dur, "rms_db": rms_db, "fpeak": fpeak, "clip": peak_frac, "ok": ok}


def run(duration=1.0, tone=1000.0, quiet=False):
    def say(msg):
        if not quiet:
            print(msg)
    fm_iq, n = make_fm_iq(duration, tone)
    say("生成 FM 演示 IQ：%s（%d 复采样，%.1f s @ %.1f Msps）" % (os.path.basename(fm_iq), n, duration, SAMP_RATE / 1e6))
    am_iq, n = make_am_iq(duration, tone)
    say("生成 AM 演示 IQ：%s（%d 复采样，%.1f s @ %.1f Msps）" % (os.path.basename(am_iq), n, duration, SAMP_RATE / 1e6))

    fm_wav = os.path.join(HERE, "fm_demo_out.wav")
    am_wav = os.path.join(HERE, "am_demo_out.wav")
    demod_fm(fm_iq, fm_wav)
    demod_am(am_iq, am_wav)

    results = []
    for name, path, expect in (("FM", fm_wav, tone), ("AM", am_wav, tone)):
        a = analyze_wav(path, expect)
        say("%s 解调输出 %s：%.0f Hz，%.2f s，RMS %.1f dBFS，主频 %.1f Hz，削波比例 %.4f → %s"
            % (name, os.path.basename(path), a["rate"], a["duration"], a["rms_db"], a["fpeak"], a["clip"],
               "通过" if a["ok"] else "失败"))
        results.append((name, a))
    ok = all(a["ok"] for _, a in results)
    say("离线演示：%s（期望主音为 %.0f Hz）" % ("全部通过" if ok else "存在失败项", tone))
    return ok, results


def main(argv=None):
    ap = argparse.ArgumentParser(description="离线生成 FM/AM 演示 IQ 并解调出 WAV")
    ap.add_argument("--duration", type=float, default=1.0, help="信号时长（秒），默认 1.0")
    ap.add_argument("--tone", type=float, default=1000.0, help="调制单音频率（Hz），默认 1000")
    ap.add_argument("--quiet", action="store_true", help="只输出结论")
    args = ap.parse_args(argv)
    ok, _ = run(args.duration, args.tone, args.quiet)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
