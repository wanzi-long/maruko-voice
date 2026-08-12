"""orbcpu.py — 螺旋星系光球（纯 CPU numpy，灵感源自 reactbits Galaxy，按选款图样式定制）
设计：对数螺旋星臂 + 亮核 + 闪烁星点，整体置于圆盘内。
语音驱动：旋转速度 ∝ 音量（沉默近静止），星核亮度 ∝ 音量，星点常驻微闪。
不依赖任何 GPU / OpenGL / 透明合成 —— 虚拟显卡、远程桌面同样稳定。
"""
import numpy as np
from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QWidget

# 皮肤 → (星臂色, 星核色, 深空底色)
SKIN_COLORS = {
    "blue":   ((0.38, 0.62, 1.00), (0.85, 0.92, 1.00), (0.05, 0.07, 0.22)),
    "violet": ((0.66, 0.50, 1.00), (0.90, 0.85, 1.00), (0.14, 0.05, 0.28)),
    "teal":   ((0.20, 0.85, 0.75), (0.80, 1.00, 0.95), (0.02, 0.18, 0.16)),
    "orange": ((1.00, 0.60, 0.28), (1.00, 0.92, 0.80), (0.26, 0.10, 0.02)),
}
ERROR_COLORS = ((1.00, 0.35, 0.35), (1.00, 0.85, 0.80), (0.30, 0.03, 0.03))

BG = np.array([15 / 255, 17 / 255, 23 / 255], dtype=np.float32)
RENDER_SIZE = 96


def _smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


class OrbCPU(QWidget):
    """对外接口与历代 Orb 一致：set_level / set_skin / set_state"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(160, 160)
        self._target = 0.0
        self._level = 0.0
        self._time = 0.0
        self._rot = 0.0
        self._state = "listening"
        self._set_colors("blue")
        self._img = None
        self._idle_n = 0               # 沉默时的降帧计数器

        s = RENDER_SIZE
        ax = (np.arange(s, dtype=np.float32) + 0.5) / s * 2.0 - 1.0
        self._uy, self._ux = np.meshgrid(ax, ax, indexing="ij")

        # 星点：固定伪随机位置 + 各自相位（种子一次生成，闪烁随时间）
        rng = np.random.default_rng(20260210)
        self._star_pos = rng.random((14, 2), dtype=np.float32) * 1.7 - 0.85
        self._star_phase = rng.random(14, dtype=np.float32) * 6.283
        self._star_size = rng.random(14, dtype=np.float32) * 0.5 + 0.5

        self._timer = QTimer(self, timeout=self._tick)
        self._timer.start(33)

    def _set_colors(self, skin: str):
        a, b, c = SKIN_COLORS.get(skin, SKIN_COLORS["blue"])
        self._c_arm = np.array(a, np.float32)
        self._c_core = np.array(b, np.float32)
        self._c_space = np.array(c, np.float32)

    # ── 对外接口 ────────────────────────────────────────
    def set_level(self, norm: float):
        self._target = max(0.0, min(1.0, norm))

    def set_skin(self, skin: str):
        if self._state != "error":
            self._set_colors(skin)
        if self._state == "listening":
            self._render_frame()
            self.update()

    def set_state(self, state: str):
        prev = self._state
        self._state = state
        if state == "error":
            a, b, c = ERROR_COLORS
            self._c_arm = np.array(a, np.float32)
            self._c_core = np.array(b, np.float32)
            self._c_space = np.array(c, np.float32)
        elif prev == "error":
            self._set_colors("blue")
        if state == "recognizing":
            self._target = 0.55

    # ── 动画节拍 ────────────────────────────────────────
    def _tick(self):
        if self._target > self._level:
            self._level += (self._target - self._level) * 0.45   # 快攻
        else:
            self._level += (self._target - self._level) * 0.12   # 慢放

        dt = 0.033
        if self._state == "recognizing":
            self._time += dt * 2.4
            self._rot += dt * 2.2
        else:
            # 沉默时极缓自转（近静止的活物感），说话时随音量加速
            self._time += dt * (0.10 + self._level * 1.2)
            self._rot += dt * (0.03 + self._level * 1.4)

        busy = (abs(self._target - self._level) > 0.001
                or self._state == "recognizing" or self._level > 0.02)
        if busy:
            self._idle_n = 0
            self._render_frame()
            self.update()
        else:
            # 沉默时星点微闪降帧到 ~5fps（CPU 占用降为 1/6）
            self._idle_n += 1
            if self._idle_n % 6 == 0:
                self._render_frame()
                self.update()

    # ── 星系渲染 ────────────────────────────────────────
    def _render_frame(self):
        ux, uy = self._ux, self._uy
        t, rot, level = self._time, self._rot, self._level

        # 整体自转
        s_, c_ = np.sin(rot), np.cos(rot)
        rx = c_ * ux - s_ * uy
        ry = s_ * ux + c_ * uy

        r = np.sqrt(rx * rx + ry * ry) + 1e-4
        ang = np.arctan2(ry, rx)

        # 对数螺旋双臂：相位随时间推进，音量增加对比与亮度
        spiral = np.cos(3.0 * np.log(r) - ang * 2.0 + t * 1.2)
        arm = _smoothstep(0.15, 0.95, spiral) * _smoothstep(1.05, 0.30, r)
        arm_boost = 1.1 + level * 1.3

        # 星核：音量越大越亮越胀
        core_r = 16.0 - level * 6.0
        core = np.exp(-r * r * core_r) * (1.6 + level * 1.8)

        # 次级星云晕染
        halo = np.exp(-r * 2.2) * 0.35

        # 星点闪烁（常驻微闪 + 说话更亮）
        stars = np.zeros_like(r)
        for (sx, sy), ph, ss in zip(self._star_pos, self._star_phase, self._star_size):
            d2 = (rx - sx) ** 2 + (ry - sy) ** 2
            tw = 0.5 + 0.5 * np.sin(t * 2.0 + ph)
            stars += np.exp(-d2 * 2200.0) * ss * tw
        stars *= (0.8 + level * 1.2)

        # 合成
        col = (self._c_space * (0.6 + halo[..., None])
               + self._c_arm * (arm * arm_boost)[..., None]
               + self._c_core * core[..., None]
               + np.ones(3, np.float32) * stars[..., None] * 0.95)

        # 圆盘软边 → alpha 通道（光球直接悬浮，无背板）
        alpha = np.clip((1.0 - r) / 0.05 + 0.5, 0, 1)
        self._img = np.dstack([(np.clip(col, 0, 1) * 255).astype(np.uint8),
                               (alpha * 255).astype(np.uint8)]).copy()

    # ── 绘制 ────────────────────────────────────────────
    def paintEvent(self, _e):
        if self._img is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        img = QImage(self._img.data, RENDER_SIZE, RENDER_SIZE,
                     RENDER_SIZE * 4, QImage.Format_RGBA8888)
        side = min(self.width(), self.height())
        x = (self.width() - side) // 2
        y = (self.height() - side) // 2
        p.drawImage(x, y, img.scaled(side, side, Qt.IgnoreAspectRatio,
                                     Qt.SmoothTransformation))
        p.end()
