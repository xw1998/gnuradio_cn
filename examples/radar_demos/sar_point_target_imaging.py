#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""SAR 点目标成像演示（距离-多普勒算法，纯离线数值仿真）。

模拟正侧视条带 SAR：平台以速度 V 沿方位向匀速飞行，发射线性调频（LFM）脉冲，
对地面点目标的回波做
  距离脉冲压缩（匹配滤波）→ 方位向匹配滤波（距离-多普勒算法 RDA，忽略距离徙动）→
  二维成像 → 峰值检测，
把峰值 bin 换算为（距离, 方位位置），与真值比对，并保存 SAR 图像 PNG。

参数（写在代码顶部，便于修改）：
  载频 10 GHz（波长约 29.98 mm），带宽 100 MHz（距离分辨率 1.50 m），
  快时间采样率 120 MHz，脉冲宽度 2 us（240 采样），
  PRF 1000 Hz，256 个脉冲（合成孔径时间 0.256 s），平台速度 100 m/s
  → 合成孔径长度约 25.6 m，方位分辨率约 0.29 m；
  场景目标位于 480–520 m、方位 ±9 m 内，最大距离徙动约 0.52 m（小于 1 个距离单元），
  因此本演示不做距离徙动校正（RCMC），点目标近似呈二维冲激响应。

用法：
    python sar_point_target_imaging.py [--outdir 输出目录]
退出码 0 表示全部目标成像与检测匹配。
"""
import argparse
import os
import sys

import numpy as np

# ---------------- SAR 参数 ----------------
C = 299792458.0
FC = 10e9                        # 载频 (Hz)
LAM = C / FC                     # 波长 (m)
B = 100e6                        # 发射带宽 (Hz) → 距离分辨率 c/(2B) = 1.50 m
FS = 120e6                       # 快时间采样率 (Hz)
TP = 2e-6                        # 脉冲宽度 (s)
K = B / TP                       # 调频斜率 (Hz/s)
NR = 1024                        # 快时间采样数（覆盖约 1280 m 距离窗）
PRF = 1000.0                     # 脉冲重复频率 (Hz)
NA = 256                         # 方位向脉冲数（孔径时间 0.256 s）
V = 100.0                        # 平台速度 (m/s)
N_PULSE = int(round(TP * FS))    # 脉冲采样数 = 240

RANGE_RES = C / (2.0 * B)
R_REF = 500.0
AZ_RES = LAM * R_REF / (2.0 * V * NA / PRF)
# (斜距 m, 方位位置 m, 幅度)
TARGETS = [
    (480.0, -8.0, 1.00),
    (490.0, 9.0, 0.45),
    (500.0, 0.0, 0.90),
    (520.0, 6.0, 0.70),
    (520.0, -5.0, 0.55),
]


def simulate(noise_std=0.5, seed=2025):
    """生成（NA 个脉冲 × NR 个快时间采样）的 SAR 原始回波数据。"""
    t_fast = np.arange(NR) / FS
    eta = (np.arange(NA) - NA // 2) / PRF      # 慢时间（以孔径中心为 0）
    raw = np.zeros((NA, NR), dtype=np.complex128)
    for r0, x0, amp in TARGETS:
        rng = np.sqrt(r0 * r0 + (V * eta - x0) ** 2)   # 瞬时斜距
        dly = 2.0 * rng / C
        rel = t_fast[None, :] - dly[:, None]           # 快时间相对发射脉冲的偏移
        valid = (rel >= 0.0) & (rel < TP)
        chirp = np.where(valid, np.exp(1j * np.pi * K * rel * rel), 0.0)
        raw += amp * np.exp(-1j * 4.0 * np.pi * FC * rng / C)[:, None] * chirp
    rngs = np.random.default_rng(seed)
    raw += noise_std * (rngs.standard_normal(raw.shape) +
                        1j * rngs.standard_normal(raw.shape)) / np.sqrt(2.0)
    return raw, eta


def range_compress(raw):
    """距离向匹配滤波（频域），输出峰值位于 delay_samples + N_PULSE - 1。"""
    t = np.arange(N_PULSE) / FS
    ref = np.exp(1j * np.pi * K * t * t) * np.hanning(N_PULSE)   # Hann 窗压低距离旁瓣
    h = np.conj(ref[::-1])
    H = np.fft.fft(h, NR)
    S = np.fft.fft(raw, axis=1)
    return np.fft.ifft(S * H[None, :], axis=1)


def azimuth_compress(y, eta):
    """距离-多普勒算法：每个距离门用该距离的方位参考信号做匹配滤波。

    不做距离徙动校正（RCMC）——本演示场景最大徙动小于 1 个距离单元。
    """
    win = np.hanning(NA)
    out = np.zeros_like(y)
    for m in range(NR):
        dly_s = m - (N_PULSE - 1)
        if dly_s <= 0:
            continue
        r_ref = dly_s * C / (2.0 * FS)
        az_ref = np.exp(-1j * 4.0 * np.pi * np.sqrt(r_ref * r_ref + (V * eta) ** 2) / LAM)
        Hm = np.conj(np.fft.fft(az_ref * win))
        out[:, m] = np.fft.ifft(np.fft.fft(y[:, m]) * Hm)
    return out


def bin_to_measurement(row, col):
    """bin → (斜距 m, 方位位置 m)。行=距离门，列=方位向采样。"""
    dly_s = row - (N_PULSE - 1)
    rng_m = dly_s * C / (2.0 * FS)
    # 图像已沿方位维 fftshift 居中：列 NA//2 对应方位 0
    x_m = (col - NA // 2) * V / PRF
    return rng_m, x_m


def detect_peaks(mag_db, count, guard_r=4, guard_a=8, threshold_db=-30.0):
    """按幅度从高到低挑 count 个局部峰值（带邻域抑制与相对门限）。"""
    work = mag_db.copy()
    peaks = []
    for _ in range(count):
        idx = int(np.argmax(work))
        row, col = divmod(idx, work.shape[1])
        if work[row, col] < threshold_db:
            break
        peaks.append((row, col, float(work[row, col])))
        r0, r1 = max(0, row - guard_r), min(work.shape[0], row + guard_r + 1)
        c0, c1 = max(0, col - guard_a), min(work.shape[1], col + guard_a + 1)
        work[r0:r1, c0:c1] = -np.inf
    return peaks


def main(argv=None):
    ap = argparse.ArgumentParser(description="SAR 点目标成像演示（距离-多普勒算法）")
    ap.add_argument("--outdir", default=os.path.dirname(os.path.abspath(__file__)),
                    help="PNG 输出目录（默认脚本所在目录）")
    args = ap.parse_args(argv)

    raw, eta = simulate()
    rc = range_compress(raw)
    img = azimuth_compress(rc, eta).T   # 转置后：行=距离门，列=方位向采样
    img = np.fft.fftshift(img, axes=1)  # 方位维零频居中，避免循环相关边界把主瓣劈成两半
    mag = np.abs(img) ** 2
    mag_db = 10.0 * np.log10(mag / mag.max() + 1e-12)

    # 只在目标所在距离窗内检测（避免边缘噪声与卷绕）
    r_lo = min(t[0] for t in TARGETS) - 40.0
    r_hi = max(t[0] for t in TARGETS) + 40.0
    rows = np.where((np.arange(NR) - (N_PULSE - 1)) * C / (2.0 * FS) >= r_lo)[0]
    rows = rows[(np.arange(NR) - (N_PULSE - 1))[rows] * C / (2.0 * FS) <= r_hi]

    peaks = detect_peaks(mag_db[rows, :], count=len(TARGETS))
    # 行号还原为整幅图的行号
    peaks = [(int(rows[r]), c, v) for r, c, v in peaks]

    print("SAR 参数：fc = %.1f GHz，fs = %.0f MHz，B = %.0f MHz，PRF = %.0f Hz，"
          "%d 脉冲 × %d 采样，V = %.0f m/s"
          % (FC / 1e9, FS / 1e6, B / 1e6, PRF, NA, NR, V))
    print("距离分辨率 c/(2B) = %.2f m，方位分辨率约 %.2f m，合成孔径 %.1f m"
          % (RANGE_RES, AZ_RES, V * NA / PRF))
    print("检测到 %d 个目标：" % len(peaks))
    print("  %-6s %-10s %-10s %-10s %-10s %-8s"
          % ("序号", "斜距(m)", "方位(m)", "真值距离", "真值方位", "峰值dB"))

    ok = len(peaks) == len(TARGETS)
    used = set()
    for i, (row, col, amp_db) in enumerate(peaks):
        rng_m, x_m = bin_to_measurement(row, col)
        best, best_err = None, 1e9
        for j, (rt, xt, _) in enumerate(TARGETS):
            if j in used:
                continue
            err = abs(rng_m - rt) / RANGE_RES + abs(x_m - xt) / AZ_RES
            if err < best_err:
                best, best_err = j, err
        if best is None:
            ok = False
            print("  %-6d %-10.2f %-10.2f %-10s %-10s %-8.1f" % (i + 1, rng_m, x_m, "-", "-", amp_db))
            continue
        used.add(best)
        rt, xt, _ = TARGETS[best]
        hit = abs(rng_m - rt) <= 1.5 * RANGE_RES and abs(x_m - xt) <= 2.0 * AZ_RES
        ok = ok and hit
        print("  %-6d %-10.2f %-10.2f %-10.2f %-10.2f %-8.1f %s"
              % (i + 1, rng_m, x_m, rt, xt, amp_db, "匹配" if hit else "偏差过大"))

    png_path = os.path.join(args.outdir, "sar_point_targets.png")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        row0 = int(np.argmin(np.abs((np.arange(NR) - (N_PULSE - 1)) * C / (2.0 * FS) - r_lo)))
        row1 = int(np.argmin(np.abs((np.arange(NR) - (N_PULSE - 1)) * C / (2.0 * FS) - r_hi)))
        crop_db = mag_db[row0:row1, :]
        fig, ax = plt.subplots(figsize=(7.5, 5.0), dpi=120)
        im = ax.imshow(crop_db, origin="lower", aspect="auto",
                       extent=[-V * NA / 2.0 / PRF, V * NA / 2.0 / PRF, r_lo, r_hi],
                       cmap="viridis", vmin=-45, vmax=0)
        for row, col, _ in peaks:
            rng_m, x_m = bin_to_measurement(row, col)
            ax.plot(x_m, rng_m, "r+", ms=10, mew=1.5)
        for rt, xt, _ in TARGETS:
            ax.plot(xt, rt, "wo", ms=9, mfc="none", mew=1.2)
        ax.set_xlabel("Azimuth position (m)")
        ax.set_ylabel("Slant range (m)")
        ax.set_title("SAR point targets (red +: detected, white o: truth)")
        fig.colorbar(im, ax=ax, label="Normalized power (dB)")
        fig.tight_layout()
        fig.savefig(png_path)
        plt.close(fig)
        print("已保存 SAR 图像：%s" % png_path)
    except Exception as e:
        print("绘图失败（不影响成像校验）：%s" % e)

    print("结果：%s" % ("全部通过" if ok else "存在偏差"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
