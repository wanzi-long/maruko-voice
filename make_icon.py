"""make_icon.py — 生成 assets/orb.ico：白芯蓝边的渐变光球图标"""
import os
import numpy as np
from PIL import Image

S = 256
y, x = np.mgrid[0:S, 0:S].astype(np.float32)
cx = cy = S / 2.0
d = np.sqrt((x - cx) ** 2 + (y - cy) ** 2) / (S / 2.0 - 4)   # 0=中心 1=边缘
d = np.clip(d, 0, 1)

def smoothstep(a, b, t):
    t = np.clip((t - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)

mix = smoothstep(0.0, 0.62, d)          # 白 → 蓝 的混合系数
r = 255 + (96 - 255) * mix
g = 255 + (165 - 255) * mix
b = 255 + (250 - 255) * mix
alpha = (1 - smoothstep(0.60, 1.0, d)) * 255

img = np.stack([r, g, b, alpha], axis=-1).astype(np.uint8)
out = Image.fromarray(img, "RGBA")
os.makedirs("assets", exist_ok=True)
out.save(os.path.join("assets", "orb.ico"),
         sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
print("assets/orb.ico generated")
