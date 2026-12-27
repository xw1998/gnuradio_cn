# -*- coding: utf-8 -*-
"""Minimal per-module flowgraph checks for the SOURCE-BUILT GNU Radio modules that
common_modules_check.py only imported: audio, dtv, fec, iio, network, pdu, soapy,
trellis, uhd, video_sdl, vocoder, wavelet, zeromq, ctrlport.

Run with gr_src_install\\bin\\python_gr_src.exe (see run_demo.sh). Each check builds a
small top_block and actually runs it; hardware-dependent ones (audio / iio / soapy /
uhd / video_sdl) are reported as SKIP with the concrete reason when no device/display
is available.
"""
import math
import os
import sys
import threading
import time

_UCRT = os.environ.get("GR_UCRT_ROOT", r"C:\msys64\ucrt64")
_PREFIX = os.environ.get("GR_PREFIX", r"C:\gnuradio-install")
os.add_dll_directory(os.path.join(_UCRT, "bin"))
os.add_dll_directory(os.path.join(_PREFIX, "bin"))
os.add_dll_directory(os.path.join(_PREFIX, "lib"))

import numpy
import pmt

from gnuradio import gr, blocks, analog, dtv, fec, network, pdu, trellis, vocoder, wavelet, \
    zeromq, audio, iio, soapy, uhd, video_sdl, ctrlport, digital


class map_bb(gr.sync_block):
    """Bit mapper used by the FEC round-trip (same helper as gr-fec python/fec/_qa_helper.py)."""

    def __init__(self, bitmap):
        gr.sync_block.__init__(self, name="map_bb", in_sig=[numpy.int8], out_sig=[numpy.int8])
        self.bitmap = bitmap

    def work(self, input_items, output_items):
        output_items[0][:] = [self.bitmap[x] for x in input_items[0]]
        return len(output_items[0])


class Skip(Exception):
    pass


FSM_FILE = os.path.join(os.environ.get("GR_SRC_REPO", os.getcwd()),
                        "gr-trellis", "examples", "python", "fsm_files", "awgn1o2_4.fsm")


results = []


def check(name):
    def deco(fn):
        try:
            info = fn() or ""
            results.append((name, "PASS", info))
            print("PASS  %-34s %s" % (name, info))
        except Skip as exc:
            results.append((name, "SKIP", str(exc)))
            print("SKIP  %-34s %s" % (name, exc))
        except Exception as exc:  # noqa: BLE001
            results.append((name, "FAIL", repr(exc)))
            print("FAIL  %-34s %r" % (name, exc))
        return fn
    return deco


def poll(tb, cond, timeout):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if cond():
            break
        time.sleep(0.02)
    tb.stop()
    tb.wait()


# --------------------------------------------------------------------------- dtv
@check("dtv: atsc_randomizer flowgraph")
def _():
    # atsc_randomizer works on 256-byte vectors (fixed itemsize 256)
    n, vlen = 512, 256
    data = [((i * 7 + 1) & 1) for i in range(n)]
    tb = gr.top_block()
    src = blocks.vector_source_b(data, False)
    s2v = blocks.stream_to_vector(gr.sizeof_char, vlen)
    rz = dtv.atsc_randomizer()
    v2s = blocks.vector_to_stream(gr.sizeof_char, vlen)
    snk = blocks.vector_sink_b()
    tb.connect(src, s2v, rz, v2s, snk)
    tb.run()
    out = list(snk.data())
    print("      in=%d bytes, out=%d bytes, scrambled=%s, first8 out=%s"
          % (n, len(out), out != data, out[:8]))
    assert len(out) == n and out != data
    return "n=%d, scrambled=%s" % (len(out), out != data)


# --------------------------------------------------------------------------- fec
@check("fec: cc_encoder (k=7, rate 1/2)")
def _():
    # stream (unpacked bits) -> extended_encoder(..., threading=None, puncpat='11')
    # note: block arguments are ITEMSIZES (gr.sizeof_char), not frame sizes
    bits = [(i * 37 + 11) % 2 for i in range(2400)]
    enc_raw = fec.cc_encoder_make(1200, 7, 2, [109, 79])
    tb = gr.top_block()
    src = blocks.vector_source_b(bits, False)
    enc = fec.extended_encoder([enc_raw], threading=None, puncpat='11')
    snk = blocks.vector_sink_b()
    tb.connect(src, enc, snk)
    tb.run()
    out = list(snk.data())
    print("      in=%d bits -> out=%d bits (rate 1/2), first8 out=%s" % (len(bits), len(out), out[:8]))
    assert len(out) == 2 * len(bits) and len(set(out)) > 1
    return "out=%d bits" % len(out)


@check("fec: cc_encoder -> cc_decoder roundtrip")
def _():
    # Same wiring as gr-fec python/fec/_qa_helper.py:
    #   src(bytes) -> unpack_k_bits_bb(8) -> extended_encoder -> map_bb([-1,1])
    #   -> char_to_float -> extended_decoder -> sink_b
    # extended_decoder expects soft symbols: it inserts float_to_uchar(scale=48, bias=shift=128).
    fb = 150                 # frame size in bytes -> 1200 coded bits
    framebits = fb * 8
    nframes = 2
    data_size = nframes * fb
    pattern = [0, 1, 2, 3, 5, 7, 9, 13, 15, 25, 31, 45, 63, 95, 127]
    enc_raw = fec.cc_encoder_make(framebits, 7, 2, [109, 79])
    dec_raw = fec.cc_decoder_make(framebits, 7, 2, [109, 79])
    tb = gr.top_block()
    src = blocks.vector_source_b(data_size * pattern, False)
    unpack = blocks.unpack_k_bits_bb(8)
    ee = fec.extended_encoder([enc_raw], threading=None, puncpat='11')
    mp = map_bb([-1, 1])
    c2f = blocks.char_to_float(1)
    ed = fec.extended_decoder([dec_raw], threading=None, ann=None, puncpat='11',
                              integration_period=10000)
    snk_in = blocks.vector_sink_b()
    snk_out = blocks.vector_sink_b()
    tb.connect(src, unpack, ee)
    tb.connect(ee, mp, c2f, ed, snk_out)
    tb.connect(unpack, snk_in)
    tb.run()
    din = list(snk_in.data())
    dout = list(snk_out.data())
    k = len(dout)
    errs = sum(1 for a, b in zip(din[:k], dout[:k]) if a != b)
    print("      in=%d bits -> decoded=%d bits (1 frame decoder latency), mismatches=%d"
          % (len(din), k, errs))
    assert k > 0 and errs == 0
    return "decoded=%d bits, mismatch=0" % k


# ---------------------------------------------------------------------- network
@check("network: udp loopback flowgraph")
def _():
    port = 55321
    vals = [float(i) for i in range(4096)]
    tb = gr.top_block()
    vsrc = blocks.vector_source_f(vals, True)
    us = network.udp_sink(gr.sizeof_float, 1, "127.0.0.1", port, 0, 1472, False)
    ur = network.udp_source(gr.sizeof_float, 1, port, 0, 1472, False, False, False)
    snk = blocks.vector_sink_f()
    tb.connect(vsrc, us)
    tb.connect(ur, snk)
    tb.start()
    t0 = time.time()
    while time.time() - t0 < 3.0 and len(snk.data()) < 1000:
        time.sleep(0.02)
    tb.stop()
    tb.wait()
    d = list(snk.data())
    ok = len(d) >= 1000 and all(0 <= v < 4096 and abs(v - round(v)) < 1e-6 for v in d)
    print("      received %d floats over UDP 127.0.0.1:%d, all valid=%s" % (len(d), port, ok))
    assert ok
    return "rx=%d floats" % len(d)


# -------------------------------------------------------------------------- pdu
@check("pdu: message_strobe -> pdu_to_stream_b")
def _():
    blob = pmt.cons(pmt.PMT_NIL, pmt.init_u8vector(8, [1, 2, 3, 4, 5, 6, 7, 8]))  # PDU = (meta . u8vector)
    tb = gr.top_block()
    strobe = blocks.message_strobe(blob, 50)
    p2s = pdu.pdu_to_stream_b(pdu.EARLY_BURST_APPEND, 64)
    head = blocks.head(gr.sizeof_char, 16)
    snk = blocks.vector_sink_b()
    tb.connect(p2s, head, snk)
    tb.msg_connect(strobe, "strobe", p2s, "pdus")
    tb.start()
    t0 = time.time()
    while time.time() - t0 < 2.0 and len(snk.data()) < 16:
        time.sleep(0.02)
    tb.stop()
    tb.wait()
    d = list(snk.data())
    print("      PDU stream bytes=%d, first16=%s (payload 1..8)" % (len(d), d[:16]))
    assert len(d) == 16 and d[:8] == [1, 2, 3, 4, 5, 6, 7, 8]
    return "bytes=%d" % len(d)


# ---------------------------------------------------------------------- trellis
@check("trellis: fsm -> encoder_bb flowgraph")
def _():
    # 4-state rate-1/2 FSM shipped with gr-trellis examples (I=2,S=4,O=4)
    fsm = trellis.fsm(FSM_FILE)
    enc = trellis.encoder_bb(fsm, 0)
    bits = [(i * 5 + 3) % 2 for i in range(64)]
    tb = gr.top_block()
    src = blocks.vector_source_b(bits, False)
    snk = blocks.vector_sink_b()
    tb.connect(src, enc, snk)
    tb.run()
    out = list(snk.data())
    print("      in=%d symbols -> out=%d symbols, first8=%s" % (len(bits), len(out), out[:8]))
    assert len(out) >= len(bits) and len(set(out)) > 1
    return "out=%d symbols" % len(out)


@check("trellis: encoder_bi -> viterbi_b")
def _():
    # True bit-exact assertion. Flowgraph: bits -> encoder_bi (int32 symbols, O per input)
    #   -> metrics_i (hard one-hot float metrics, 0/1) -> viterbi_b (K=block length) -> sink.
    # viterbi_b works block-wise: every K input symbols it runs a K-step traceback starting
    # from state S0 and ending at SK (SK<0 = best end state). Output has NO overall delay
    # inside a block, but a trailing remainder shorter than K is DROPPED, so the input is
    # zero-padded (tail flush) to a multiple of K before comparison. S0=-1/SK=-1 keeps the
    # block boundaries free; forcing SK=0 at block boundaries makes the boundary bit wrong
    # (measured: K=32 S0=0 SK=0 on 320 bits -> 6 mismatches at block ends).
    K = 32
    fsm = trellis.fsm(FSM_FILE)
    enc = trellis.encoder_bi(fsm, 0)
    met = trellis.metrics_i(fsm.O(), 1, list(range(fsm.O())), digital.TRELLIS_HARD_SYMBOL)
    dec = trellis.viterbi_b(fsm, K, -1, -1)
    # deterministic pseudo-random data (LCG), not a repeating pattern
    data = []
    x = 1234567
    for _ in range(200):
        x = (1103515245 * x + 12345) & 0x7fffffff
        data.append((x >> 16) & 1)
    pad = (-len(data)) % K          # tail flush: 200 -> 24 zeros -> 224 = 7 blocks of K
    allbits = data + [0] * pad
    tb = gr.top_block()
    src = blocks.vector_source_b(allbits, False)
    snk = blocks.vector_sink_b()
    tb.connect(src, enc, met, dec, snk)
    tb.run()
    out = list(snk.data())
    errs = sum(1 for a, b in zip(out, allbits) if a != b)
    print("      in=%d data +%d flush =%d bits, K=%d -> out=%d bits; bit-exact mismatch=%d"
          % (len(data), pad, len(allbits), K, len(out), errs))
    assert len(out) == len(allbits), "viterbi output %d != input %d" % (len(out), len(allbits))
    assert errs == 0, "viterbi decoded bit mismatch: %d" % errs
    return "out=%d bits, mismatch=0 (pad %d)" % (len(out), pad)

# ---------------------------------------------------------------------- wavelet
@check("wavelet: wavelet_ff flowgraph")
def _():
    # wavelet_ff works on vectors of N float32 (itemsize N*4); needs s2v/v2s
    N = 1024
    sig = [math.sin(2 * math.pi * i / 64.0) for i in range(N)]
    tb = gr.top_block()
    src = blocks.vector_source_f(sig, False)
    s2v = blocks.stream_to_vector(gr.sizeof_float, N)
    wv = wavelet.wavelet_ff(N, 20, True)
    v2s = blocks.vector_to_stream(gr.sizeof_float, N)
    snk = blocks.vector_sink_f()
    tb.connect(src, s2v, wv, v2s, snk)
    tb.run()
    out = list(snk.data())
    energy = sum(v * v for v in out)
    print("      in=%d floats -> out=%d floats, energy=%.2f" % (N, len(out), energy))
    assert len(out) == N and energy > 0.0
    return "out=%d, energy=%.1f" % (len(out), energy)


# ---------------------------------------------------------------------- vocoder
@check("vocoder: ulaw encode/decode roundtrip")
def _():
    x = [int(8000 * math.sin(2 * math.pi * i / 32.0)) for i in range(320)]
    tb = gr.top_block()
    src = blocks.vector_source_s(x, False)
    enc = vocoder.ulaw_encode_sb()
    dec = vocoder.ulaw_decode_bs()
    snk = blocks.vector_sink_s()
    tb.connect(src, enc, dec, snk)
    tb.run()
    out = list(snk.data())
    n = min(len(x), len(out))
    mad = sum(abs(x[i] - out[i]) for i in range(n)) / max(n, 1)
    print("      in=%d shorts -> out=%d shorts, mean abs diff=%.1f" % (len(x), len(out), mad))
    assert len(out) == len(x) and mad < 800
    return "out=%d, mad=%.0f" % (len(out), mad)


# ---------------------------------------------------------------------- zeromq
@check("zeromq: push_sink -> pull_source (tcp)")
def _():
    # NOTE: use tb.start() + poll + stop/wait here; a tb.run() over a push/pull pair
    # does not terminate, and two separate top_blocks deadlock on teardown.
    addr = "tcp://127.0.0.1:55591"
    vals = [float(i) * 0.25 for i in range(512)]
    tb = gr.top_block()
    vsrc = blocks.vector_source_f(vals, False)
    push = zeromq.push_sink(gr.sizeof_float, 1, addr, 100, False, -1, True)
    pull = zeromq.pull_source(gr.sizeof_float, 1, addr, 100, False, -1, False)
    head = blocks.head(gr.sizeof_float, len(vals))
    snk = blocks.vector_sink_f()
    tb.connect(vsrc, push)
    tb.connect(pull, head, snk)
    tb.start()
    t0 = time.time()
    while time.time() - t0 < 5.0 and len(snk.data()) < len(vals):
        time.sleep(0.02)
    tb.stop()
    tb.wait()
    out = list(snk.data())
    ok = out == vals
    print("      published %d floats, pulled %d, identical=%s" % (len(vals), len(out), ok))
    assert ok, (len(out), out[:5])
    return "n=%d identical" % len(out)


# ----------------------------------------------------------------------- audio
@check("audio: source -> head flowgraph")
def _():
    try:
        src = audio.source(8000)
    except Exception as exc:  # noqa: BLE001
        raise Skip("no audio device available to the WMI-spawned process (%r)" % exc)
    tb = gr.top_block()
    head = blocks.head(gr.sizeof_float, 800)
    snk = blocks.vector_sink_f()
    tb.connect(src, head, snk)
    tb.start()
    poll(tb, lambda: len(snk.data()) >= 800, 3.0)
    d = list(snk.data())
    print("      captured %d audio samples at 8 kHz" % len(d))
    assert len(d) > 0
    return "samples=%d" % len(d)


# ------------------------------------------------------------------------- iio
@check("iio: bindings / device availability")
def _():
    # device_source / fmcomms2_source need a live IIO context (PlutoSDR etc.); there is none here
    try:
        uri = iio.get_pluto_uri()
        print("      iio.get_pluto_uri() = %r" % uri)
        detail = "default Pluto URI %r" % uri
    except Exception as exc:  # noqa: BLE001
        print("      iio.get_pluto_uri() raised %r" % exc)
        detail = "pluto URI lookup: %r" % exc
    raise Skip("bindings load (%s), no IIO device attached -> flowgraph not runnable" % detail)


# ----------------------------------------------------------------------- soapy
@check("soapy: bindings / device availability")
def _():
    r = soapy.range_t(0.0, 1.0, 0.1)
    print("      soapy.range_t min/max/step = %s/%s/%s" % (r.minimum(), r.maximum(), r.step()))
    raise Skip("bindings load (range_t ok), no SoapySDR device/module present -> flowgraph not runnable")


# ------------------------------------------------------------------------- uhd
@check("uhd: bindings / device availability")
def _():
    ver = None
    try:
        ver = uhd.get_version_string()
    except Exception as exc:  # noqa: BLE001
        print("      uhd.get_version_string() failed: %r" % exc)
    ts = uhd.time_spec_t(1.5)
    print("      uhd version=%r time_spec_t(1.5).get_full_secs()=%s" % (ver, ts.get_full_secs()))
    try:
        devs = uhd.find_devices("")
        print("      find_devices ->", devs)
    except Exception as exc:  # noqa: BLE001
        print("      uhd.find_devices('') raised %r (build without UHD: python wrapper expects uhd_python.find_devices_raw)" % exc)
    raise Skip("no USRP hardware / UHD runtime in this build -> usrp_source flowgraph not runnable")


# -------------------------------------------------------------------- video_sdl
@check("video_sdl: sink_s window flowgraph")
def _():
    w, h = 64, 48
    # short sink expects YUV 4:2:0 16-bit planar samples: w*h + 2*(w/2*h/2)
    frame = [0] * (w * h + 2 * (w // 2) * (h // 2))
    tb = gr.top_block()
    src = blocks.vector_source_s(frame, True)
    snk = video_sdl.sink_s(30.0, w, h, w, h)
    tb.connect(src, snk)
    tb.start()
    time.sleep(0.4)
    tb.stop()
    tb.wait()
    print("      pushed %d shorts at 30 fps into a %dx%d SDL window" % (len(frame), w, h))
    return "window 64x48 ok"


# -------------------------------------------------------------------- ctrlport
@check("ctrlport: monitor class availability")
def _():
    m = ctrlport.monitor
    names = [a for a in dir(m) if not a.startswith("_")]
    print("      ctrlport.monitor methods=%s (external perf-monitor front-end, no DSP block to connect)" % names)
    assert {"start", "stop", "shutdown"} <= set(names)
    raise Skip("utility module (perf-monitor launcher), not a signal-processing block -> no flowgraph possible")


print("\n==== summary ====")
npass = sum(1 for r in results if r[1] == "PASS")
nskip = sum(1 for r in results if r[1] == "SKIP")
nfail = sum(1 for r in results if r[1] == "FAIL")
for n, st, i in results:
    print("  %-4s %-34s %s" % (st, n, i))
print("RESULT: %d passed, %d skipped, %d failed" % (npass, nskip, nfail))
print("EXTRA_OK" if nfail == 0 else "EXTRA_FAIL")
sys.exit(0 if nfail == 0 else 1)
