# -*- coding: utf-8 -*-
"""Common-module smoke check for the SOURCE-BUILT GNU Radio (<prefix>, env GR_PREFIX).
Run with gr_src_install\\bin\\python_gr_src.exe (see run_demo.sh) so that the freshly built
libgnuradio-*.dll in the application directory are loaded, not the pacman ones in ucrt64\\bin.
"""
import gc
import math
import os
import sys
import time

_UCRT = os.environ.get("GR_UCRT_ROOT", r"C:\msys64\ucrt64")
_PREFIX = os.environ.get("GR_PREFIX", r"C:\gnuradio-install")
os.add_dll_directory(os.path.join(_UCRT, "bin"))
os.add_dll_directory(os.path.join(_PREFIX, "bin"))
os.add_dll_directory(os.path.join(_PREFIX, "lib"))

import ctypes  # after add_dll_directory, otherwise _ctypes cannot find libffi-8.dll

import pmt
from gnuradio import gr, blocks, analog, filter, fft, digital, channels
from gnuradio.fft import window

results = []


def check(name):
    def deco(fn):
        try:
            info = fn()
            results.append((name, True, info or ""))
            print("PASS  %-28s %s" % (name, info or ""))
        except Exception as exc:  # noqa: BLE001
            results.append((name, False, repr(exc)))
            print("FAIL  %-28s %r" % (name, exc))
        return fn
    return deco


k32 = ctypes.WinDLL("kernel32", use_last_error=True)
k32.GetModuleHandleW.restype = ctypes.c_void_p
k32.GetModuleFileNameW.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_uint32]


def where(name):
    h = k32.GetModuleHandleW(name)
    buf = ctypes.create_unicode_buffer(512)
    k32.GetModuleFileNameW(h, buf, 512)
    return buf.value


@check("runtime / version")
def _():
    print("      gr.version() =", gr.version(), "| python", sys.version.split()[0])
    return "gr %s, python %s" % (gr.version(), sys.version.split()[0])


@check("all python modules import")
def _():
    mods = ["analog", "audio", "blocks", "channels", "digital", "dtv", "fec", "fft",
            "filter", "iio", "network", "pdu", "soapy", "trellis", "uhd", "video_sdl",
            "vocoder", "wavelet", "zeromq", "ctrlport"]
    ok, bad = [], []
    for m in mods:
        try:
            __import__("gnuradio." + m)
            ok.append(m)
        except Exception as e:  # noqa: BLE001
            bad.append("%s: %r" % (m, e))
    print("      imported %d/%d; failed: %s" % (len(ok), len(mods), bad or "none"))
    assert not bad, bad
    return "%d modules" % len(ok)


@check("DLLs loaded from gr_src_install")
def _():
    names = ["libgnuradio-runtime.dll", "libgnuradio-analog.dll", "libgnuradio-blocks.dll",
             "libgnuradio-filter.dll", "libgnuradio-fft.dll", "libgnuradio-digital.dll",
             "libgnuradio-channels.dll", "libgnuradio-pmt.dll", "libgnuradio-network.dll",
             "libgnuradio-fec.dll"]
    root = r"d:\aitools\gr_src_install\bin"
    bad = []
    for n in names:
        p = where(n)
        print("      %-26s -> %s" % (n, p))
        if not p.lower().startswith(root):
            bad.append("%s -> %s" % (n, p))
    assert not bad, bad
    return "%d DLLs under gr_src_install\\bin" % len(names)


@check("flowgraph: sine -> FIR LPF")
def _():
    sr, n, freq = 32000, 8000, 1000.0
    taps = filter.firdes.low_pass(1.0, sr, 8000, 1000, window.WIN_HAMMING)
    tb = gr.top_block()
    src = analog.sig_source_f(sr, analog.GR_SIN_WAVE, freq, 1.0, 0.0)
    thr = blocks.throttle(gr.sizeof_float, 160000.0, True)
    flt = filter.fir_filter_fff(1, taps)
    head = blocks.head(gr.sizeof_float, n)
    snk = blocks.vector_sink_f()
    tb.connect(src, thr, flt, head, snk)
    tb.run()
    d = list(snk.data())[len(taps):]
    rms = math.sqrt(sum(v * v for v in d) / len(d))
    print("      taps=%d samples=%d rms=%.4f (expect ~0.707)" % (len(taps), len(d), rms))
    assert len(snk.data()) == n and 0.68 < rms < 0.73, rms
    return "n=%d rms=%.3f" % (n, rms)


@check("flowgraph: vector -> FFT -> mag^2")
def _():
    N, bin_k = 1024, 64
    tone = [complex(math.cos(2 * math.pi * bin_k * i / N), math.sin(2 * math.pi * bin_k * i / N))
            for i in range(N)]
    tb = gr.top_block()
    vsrc = blocks.vector_source_c(tone, False)
    s2v = blocks.stream_to_vector(gr.sizeof_gr_complex, N)
    fftb = fft.fft_vcc(N, True, [], True)  # empty window = rectangular, shift=True
    mag = blocks.complex_to_mag_squared(N)  # vlen=N: matches the vector itemsize out of fft_vcc
    v2s = blocks.vector_to_stream(gr.sizeof_float, N)
    head = blocks.head(gr.sizeof_float, N)
    snk = blocks.vector_sink_f()
    tb.connect(vsrc, s2v, fftb, mag, v2s, head, snk)
    tb.run()
    d = list(snk.data())
    peak = max(range(len(d)), key=lambda i: d[i])
    exp_peak = (bin_k + N // 2) % N  # shift=True == fftshift, bin k lands at k + N/2
    print("      fft size=%d, peak bin=%d (expect %d with fftshift), peak=%.1f" % (N, peak, exp_peak, d[peak]))
    assert len(d) == N and abs(peak - exp_peak) <= 1 and d[peak] > 1e5
    return "peak bin=%d" % peak


@check("flowgraph: digital diff encoder")
def _():
    bits = [1, 0, 1, 1, 0, 0, 1, 0, 1, 0, 0, 1, 1, 1, 0, 1]
    tb = gr.top_block()
    vsrc = blocks.vector_source_b(bits, False)
    enc = digital.diff_encoder_bb(2)
    snk = blocks.vector_sink_b()
    tb.connect(vsrc, enc, snk)
    tb.run()
    out = list(snk.data())
    y, exp = 0, []
    for b in bits:
        y = (y + b) % 2  # diff_encoder_bb: y[n] = (y[n-1] + x[n]) mod modulus
        exp.append(y)
    print("      in=%s" % bits)
    print("      out=%s (expect %s)" % (out, exp))
    assert out == exp, (out, exp)
    return "n=%d" % len(out)


@check("flowgraph: channels.channel_model")
def _():
    n = 2000
    sr = 32000
    tb = gr.top_block()
    src = analog.sig_source_c(sr, analog.GR_COS_WAVE, 3000, 1.0, 0.0)
    head = blocks.head(gr.sizeof_gr_complex, n)
    ch = channels.channel_model(0.0, 0.0, 1.0, [1.0], 0, False)
    snk = blocks.vector_sink_c()
    tb.connect(src, head, ch, snk)
    tb.run()
    d = snk.data()
    print("      samples=%d (fed %d) max|y|=%.3f (expect ~1.0, no noise)" % (len(d), n, max(abs(v) for v in d)))
    assert n - 32 <= len(d) <= n and 0.95 < max(abs(v) for v in d) <= 1.01
    return "n=%d" % len(d)


@check("flowgraph: file_sink -> file_source")
def _():
    path = os.path.join(os.environ.get("TMP") or os.environ.get("TEMP") or ".", "gr_demo_f32.bin")
    vals = [float(i) * 0.5 - 3.0 for i in range(1024)]
    tb = gr.top_block()
    vsrc = blocks.vector_source_f(vals, False)
    fs = blocks.file_sink(gr.sizeof_float, path, False)
    tb.connect(vsrc, fs)
    tb.run()
    tb2 = gr.top_block()
    fsrc = blocks.file_source(gr.sizeof_float, path, False)
    head = blocks.head(gr.sizeof_float, len(vals))
    snk = blocks.vector_sink_f()
    tb2.connect(fsrc, head, snk)
    tb2.run()
    back = list(snk.data())
    del tb, tb2, fs, fsrc, vsrc, head, snk
    gc.collect()
    try:
        os.remove(path)
    except OSError as e:
        print("      note: temp file kept at", path, e)
    print("      wrote %d floats, read back %d, equal=%s" % (len(vals), len(back), back == vals))
    assert back == vals
    return "n=%d" % len(back)


@check("pmt dict + message_debug")
def _():
    d = pmt.make_dict()
    d = pmt.dict_add(d, pmt.intern("freq"), pmt.from_double(1000.0))
    d = pmt.dict_add(d, pmt.intern("name"), pmt.intern("demo"))
    assert pmt.dict_keys(d) and pmt.to_double(pmt.dict_ref(d, pmt.intern("freq"), pmt.PMT_NIL)) == 1000.0
    mdbg = blocks.message_debug()
    tb = gr.top_block()
    blk = blocks.message_strobe(pmt.intern("hello"), 100)
    tb.msg_connect(blk, "strobe", mdbg, "store")
    tb.start()
    time.sleep(0.35)
    tb.stop()
    tb.wait()
    nm = mdbg.num_messages()
    print("      dict roundtrip ok, message_debug messages=%d" % nm)
    assert nm >= 1
    return "messages=%d" % nm


@check("firdes band-pass design")
def _():
    taps = filter.firdes.band_pass(1.0, 48000, 1000, 3000, 100, window.WIN_HAMMING)
    print("      band_pass taps=%d" % len(taps))
    assert len(taps) > 10
    return "taps=%d" % len(taps)


print("\n==== summary ====")
failed = [n for n, ok, _i in results if not ok]
for n, ok, i in results:
    print("  %s %s" % ("ok  " if ok else "FAIL", n))
print("RESULT: %d passed, %d failed" % (len(results) - len(failed), len(failed)))
print("DEMO_OK" if not failed else "DEMO_FAIL")
sys.exit(0 if not failed else 1)
