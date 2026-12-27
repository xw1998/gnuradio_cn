#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FMCW 雷达 2D 距离-多普勒（Range-Doppler）处理演示（纯离线数值仿真）。

模拟 24 GHz 调频连续波雷达：64 个 chirp × 512 个快时间采样，
三个目标（距离/速度不同），加入复高斯噪声后做
  快时间 FFT（距离维）→ 慢时间 FFT（多普勒维）→ 二维峰值检测，
再把峰值 bin 换算为距离（m）与径向速度（m/s），并保存距离-多普勒热力图 PNG。

参数（写在代码顶部，便于修改）：
  载频 24 GHz（波长约 12.49 mm），快时间采样率 20 MHz，
  每 chirp 512 采样（25.6 us），扫频带宽 200 MHz，
  距离分辨率 c/(2B) = 0.75 m，速度分辨率 lambda/(2*Nc*Tc) ≈ 3.81 m/s。

用法：
    python fmcw_range_doppler_map.py [--outdir 输出目录]
退出码 0 表示峰值检测与真值比对全部通过。
"""
import argparse
import os
import sys

import numpy as np

# ---------------- 雷达参数 ----------------
C = 299792458.0
FC = 24e9
LAM = C / FC
FS = 20e6            # 快时间采样率 (Hz)
NS = 512             # 每 chirp 快时间采样数
B = 200e6            # 扫频带宽 (Hz)
TC = NS / FS         # chirp 周期 (s)
SLOPE = B / TC       # 调频斜率 (Hz/s)
NC = 64              # 每帧 chirp 数
FS_SLOW = 1.0 / TC   # 慢时间采样率 (Hz)
RANGE_RES = C / (2.0 * B)
VEL_RES = LAM / (2.0 * NC * TC)
# (距离 m, 径向速度 m/s, 幅度)
TARGETS = [(30.0, -12.0, 1.0), (55.0, 5.0, 0.7), (80.0, 22.0, 0.5)]


def simulate(noise_std=0.05, seed=2024):
    """生成（NC 个 chirp × NS 个快时间采样）的差拍复基带数据。"""
    t_fast = np.arange(NS) / FS
    t_slow = np.arange(NC) * TC
    sig = np.zeros((NC, NS), dtype=np.complex128)
    for rng_m, vel_mps, amp in TARGETS:
        f_beat = 2.0 * rng_m * SLOPE / C
        f_doppler = 2.0 * vel_mps / LAM
        sig += amp * np.exp(1j * 2.0 * np.pi * (
            f_beat * t_fast[None, :] + f_doppler * t_slow[:, None]))
    rng = np.random.default_rng(seed)
    sig += noise_std * (rng.standard_normal(sig.shape) +
                        1j * rng.standard_normal(sig.shape)) / np.sqrt(2.0)
    return sig


def range_doppler_fft(cube):
    """快时间 FFT（距离维）→ 慢时间 FFT（多普勒维，fftshift 后零频居中）。"""
    win_r = np.hanning(NS)[None, :]
    spec_r = np.fft.fft(cube * win_r, axis=1)
    sig_r = spec_r[:, : NS // 2]                # 只保留正差拍频率（单边距离像）
    win_d = np.hanning(NC)[:, None]
    spec_d = np.fft.fftshift(np.fft.fft(sig_r * win_d, axis=0), axes=0)
    return spec_d


def detect_peaks(mag_db, count=3, guard_r=3, guard_d=2, threshold_db=10.0):
    """按幅度从高到低挑 count 个局部峰值（带邻域抑制与峰值信噪比门限）。"""
    work = mag_db.copy()
    floor = np.median(mag_db)
    peaks = []
    for _ in range(count):
        idx = int(np.argmax(work))
        vd, rd = divmod(idx, work.shape[1])   # 行=多普勒 bin，列=距离 bin
        if work[vd, rd] < floor + threshold_db:
            break
        peaks.append((rd, vd, float(work[vd, rd])))
        d0, d1 = max(0, vd - guard_d), min(work.shape[0], vd + guard_d + 1)
        r0, r1 = max(0, rd - guard_r), min(work.shape[1], rd + guard_r + 1)
        work[d0:d1, r0:r1] = -np.inf
    return peaks


def peak_to_measurement(rd, vd):
    """bin → 物理量。距离以 fs/NS 为 bin 宽；多普勒以 fs_slow/NC 为 bin 宽。"""
    f_beat = rd * (FS / NS)
    rng_m = f_beat * C / (2.0 * SLOPE)
    k = vd - NC // 2
    f_doppler = k * (FS_SLOW / NC)
    vel_mps = f_doppler * LAM / 2.0
    return rng_m, vel_mps


def main(argv=None):
    ap = argparse.ArgumentParser(description="FMCW 雷达 2D 距离-多普勒处理演示")
    ap.add_argument("--outdir", default=os.path.dirname(os.path.abspath(__file__)),
                    help="PNG 输出目录（默认脚本所在目录）")
    args = ap.parse_args(argv)

    cube = simulate()
    spec = range_doppler_fft(cube)
    mag = np.abs(spec) ** 2
    mag_db = 10.0 * np.log10(mag / mag.max() + 1e-12)

    peaks = detect_peaks(mag_db, count=len(TARGETS))
    print("雷达参数：fc = %.1f GHz，fs = %.1f MHz，B = %.0f MHz，%d chirp × %d 采样"
          % (FC / 1e9, FS / 1e6, B / 1e6, NC, NS))
    print("距离分辨率 c/(2B) = %.2f m，速度分辨率 %.2f m/s，距离 bin 宽 %.2f m"
          % (RANGE_RES, VEL_RES, (FS / NS) * C / (2.0 * SLOPE)))
    print("检测到 %d 个目标：" % len(peaks))
    print("  %-8s %-10s %-12s %-10s %-10s" % ("序号", "距离(m)", "速度(m/s)", "真值距离", "真值速度"))

    ok = len(peaks) == len(TARGETS)
    used = set()
    for i, (rd, vd, amp_db) in enumerate(peaks):
        rng_m, vel_mps = peak_to_measurement(rd, vd)
        # 与最近的真值目标比对（格子量化误差：±1 距离 bin / ±1 速度 bin 内视为正确）
        best, best_err = None, 1e9
        for j, (rt, vt, _) in enumerate(TARGETS):
            if j in used:
                continue
            err = abs(rng_m - rt) / RANGE_RES + abs(vel_mps - vt) / VEL_RES
            if err < best_err:
                best, best_err = j, err
        if best is None:
            ok = False
            print("  %-8d %-10.2f %-12.2f %-10s %-10s" % (i + 1, rng_m, vel_mps, "-", "-"))
            continue
        used.add(best)
        rt, vt, _ = TARGETS[best]
        hit = abs(rng_m - rt) <= 1.5 * RANGE_RES and abs(vel_mps - vt) <= 1.5 * VEL_RES
        ok = ok and hit
        print("  %-8d %-10.2f %-12.2f %-10.2f %-10.2f %s"
              % (i + 1, rng_m, vel_mps, rt, vt, "匹配" if hit else "偏差过大"))

    png_path = os.path.join(args.outdir, "fmcw_range_doppler.png")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        # 横轴：多普勒频率 (kHz)，纵轴：距离 (m)
        fig, ax = plt.subplots(figsize=(7.5, 5.0), dpi=120)
        im = ax.imshow(mag_db.T, origin="lower", aspect="auto",   # 转置后横轴=多普勒、纵轴=距离
                       extent=[-(NC // 2 + 0.5) * (FS_SLOW / NC) / 1000.0,
                               (NC // 2 - 0.5) * (FS_SLOW / NC) / 1000.0,
                               0, (NS // 2) * (FS / NS) * C / (2.0 * SLOPE)],
                       cmap="viridis", vmin=-45, vmax=0)
        for rd, vd, _ in peaks:
            rng_m, vel_mps = peak_to_measurement(rd, vd)
            f_d = 2.0 * vel_mps / LAM / 1000.0
            ax.plot(f_d, rng_m, "r+", ms=10, mew=1.5)
        for rt, vt, _ in TARGETS:
            ax.plot(2.0 * vt / LAM / 1000.0, rt, "wo", ms=9, mfc="none", mew=1.2)
        ax.set_xlabel("Doppler frequency (kHz)")
        ax.set_ylabel("Range (m)")
        ax.set_title("FMCW range-Doppler map (red +: detected, white o: truth)")
        fig.colorbar(im, ax=ax, label="Normalized power (dB)")
        fig.tight_layout()
        fig.savefig(png_path)
        plt.close(fig)
        print("已保存距离-多普勒图：%s" % png_path)
    except Exception as e:
        print("绘图失败（不影响检测校验）：%s" % e)

    print("结果：%s" % ("全部通过" if ok else "存在偏差"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
