"""make_sounds.py — 宇宙/流星系提示音（纯 numpy 合成）
  start.wav  流星降临：上升气流呼啸 + 星尘闪烁尾音（开始聆听）
  done.wav   星核回响：玻璃质感宇宙风铃，长 shimmer 衰减（识别完成）
  cancel.wav 坠入虚空：低沉下滑音，悄然隐没（取消）
"""
import os
import wave
import numpy as np

SR = 44100
rng = np.random.default_rng(42)


def save(path, sig, peak=0.68):
    sig = sig / max(np.abs(sig).max(), 1e-6) * peak
    pcm = (sig * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("generated", path, f"{len(sig)/SR:.2f}s")


def t(dur):
    return np.linspace(0, dur, int(SR * dur), endpoint=False)


# ── start：流星降临（上升呼啸 + 星尘尾音） ────────────────
def make_start():
    dur = 0.55
    x = t(dur)
    # 主呼啸：chirp 400→2400Hz，缓入快出
    f0, f1 = 400, 2400
    phase = 2 * np.pi * (f0 * x + (f1 - f0) / (2 * dur) * x ** 2)
    chirp = np.sin(phase) * 0.35
    # 气流噪声：随音高同步起伏的"风"
    noise = rng.standard_normal(len(x))
    # 简单高频化（差分）
    airy = np.diff(noise, prepend=0.0) * 0.22
    # 包络：快起缓收
    env = np.minimum(1.0, x / 0.06) * np.exp(-x * 4.5)
    # 星尘尾音：3 个高频小亮点
    sparkle = np.zeros_like(x)
    for t0, f in [(0.30, 5200), (0.38, 6100), (0.46, 4800)]:
        m = (x >= t0)
        sparkle += np.sin(2 * np.pi * f * (x - t0)) * np.exp(-(x - t0) * 30) * m * 0.12
    return (chirp * env + airy * env * 0.7 + sparkle)


# ── done：星核回响（宇宙风铃） ────────────────────────────
def make_done():
    dur = 1.3
    x = t(dur)
    # 基音 E6 + 微失谐泛音列（玻璃/太空钟感）
    partials = [(1.00, 1.00, 2.6), (2.01, 0.42, 4.5), (2.74, 0.28, 6.0),
                (4.07, 0.16, 9.0), (5.43, 0.08, 12.0)]
    f_base = 1318.5
    sig = np.zeros_like(x)
    for ratio, amp, decay in partials:
        f = f_base * ratio
        shimmer = 1.0 + 0.06 * np.sin(2 * np.pi * 5.5 * x + ratio)  # 慢 shimmer
        sig += np.sin(2 * np.pi * f * x) * amp * np.exp(-x * decay) * shimmer
    # 软起音
    sig *= np.minimum(1.0, x / 0.008)
    # 尾端加一点空气感
    air = np.diff(rng.standard_normal(len(x)), prepend=0.0) * 0.03 * np.exp(-x * 3.0)
    return sig * 0.9 + air


# ── cancel：坠入虚空（低沉下滑 + 隐没） ───────────────────
def make_cancel():
    dur = 0.65
    x = t(dur)
    f0, f1 = 520, 170
    phase = 2 * np.pi * (f0 * x + (f1 - f0) / (2 * dur) * x ** 2)
    glide = np.sin(phase)
    # 低八度伴音增加"深度"
    sub = np.sin(phase / 2) * 0.5
    env = np.minimum(1.0, x / 0.02) * np.exp(-x * 3.2)
    air = np.diff(rng.standard_normal(len(x)), prepend=0.0) * 0.06 * np.exp(-x * 6.0)
    return (glide + sub) * env * 0.8 + air


os.makedirs("assets", exist_ok=True)
save("assets/start.wav", make_start())
save("assets/done.wav", make_done())
save("assets/cancel.wav", make_cancel())
