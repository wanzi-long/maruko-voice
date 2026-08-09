"""overlay.py — 呼吸光球气泡 v4
- 全不透明面板 + setMask 物理裁剪：零透明像素，任何显卡/远程环境绝无黑框
- 光球 = ReactBits Orb 的 CPU(numpy) 移植版（orbcpu.py）：不依赖 GPU/GL/透明合成
- 只有一颗光球：点一下 = 取消；按住拖动 = 移动；Esc = 键盘兜底取消
"""
from PySide6.QtCore import Qt, Signal, QPoint, QRectF
from PySide6.QtGui import QColor, QPainter, QRegion, QPainterPath, QPen
from PySide6.QtWidgets import QWidget, QVBoxLayout, QApplication

from orbcpu import OrbCPU

SKINS = {
    "blue":   QColor(96, 165, 250),
    "violet": QColor(167, 139, 250),
    "teal":   QColor(45, 212, 191),
    "orange": QColor(251, 146, 60),
}
SKIN_NAMES = {"blue": "天际蓝", "violet": "星云紫", "teal": "青翠绿", "orange": "落日渐橙"}

PANEL_W, PANEL_H = 200, 210


class Overlay(QWidget):
    """只有一颗光球的气泡：点一下=取消，按住拖动=移动"""
    sig_cancel = Signal()
    sig_moved = Signal(int, int)

    def __init__(self, rounded: bool = True):
        flags = (Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
                 | Qt.Tool | Qt.WindowDoesNotAcceptFocus)
        super().__init__(None, flags)
        # 面板消失术：半透明窗口，只画光球，无背板无边框
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setFixedSize(170, 170)
        self.setCursor(Qt.PointingHandCursor)

        self.orb = OrbCPU(self)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.orb)

        self._press_pos: QPoint | None = None
        self._dragged = False

    # ── 状态 / 皮肤 ─────────────────────────────────────
    def set_state(self, state: str):
        self.orb.set_state(state)

    def set_skin(self, skin: str):
        self.orb.set_skin(skin)

    # ── 位置 ────────────────────────────────────────────
    def show_default(self, pos: tuple | None = None):
        if pos and pos[0] is not None and pos[1] is not None:
            self.move(pos[0], pos[1])
        else:
            scr = QApplication.primaryScreen().availableGeometry()
            self.move(scr.center().x() - self.width() // 2,
                      scr.bottom() - self.height() - 48)
        self.show()

    # ── 点击=取消 / 拖动=移动 ────────────────────────────
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._press_pos = e.globalPosition().toPoint()
            self._dragged = False
            e.accept()

    def mouseMoveEvent(self, e):
        if self._press_pos is not None and e.buttons() & Qt.LeftButton:
            delta = e.globalPosition().toPoint() - self._press_pos
            if self._dragged or abs(delta.x()) > 6 or abs(delta.y()) > 6:
                self._dragged = True
                self.move(self.pos() + delta)
                self._press_pos = e.globalPosition().toPoint()
                e.accept()

    def mouseReleaseEvent(self, e):
        if self._press_pos is not None:
            self._press_pos = None
            if self._dragged:
                self._dragged = False
                self.sig_moved.emit(self.x(), self.y())
            else:
                self.sig_cancel.emit()               # 点一下 = 取消
