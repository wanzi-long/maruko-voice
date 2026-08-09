"""settings.py — 设置 / 关于 窗口 v2.1：深色磨砂风，与气泡同质感
设置：热键重录（支持组合键）· 开关/长按模式 · 皮肤（实时预览）· 音效 · 开机自启 · 麦克风 · 个人词库
"""
import math
import sys
from PySide6.QtCore import Qt, QTimer, Signal, QRectF
from PySide6.QtGui import QKeySequence, QPixmap, QPainter, QColor, QPen, QPainterPath, QRegion
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QHBoxLayout, QLabel,
    QKeySequenceEdit, QRadioButton, QCheckBox, QComboBox, QPlainTextEdit,
    QPushButton, QButtonGroup, QFrame,
)

from overlay import SKINS, SKIN_NAMES
from orbcpu import OrbCPU as Orb   # CPU 渲染光球（设置页预览用，同接口）
from recorder import list_input_devices

APP_VERSION = "2.6.1"

DARK_QSS = """
QDialog { background:#0f1117; }
QLabel { color:#d1d5db; }
QLabel#section { color:#9ca3af; font-weight:600; padding-top:4px; }
QKeySequenceEdit, QKeySequenceEdit QLineEdit, QComboBox, QPlainTextEdit, QLineEdit {
  background:rgba(31,34,44,255); border:1px solid rgba(255,255,255,40);
  border-radius:8px; padding:6px 8px; color:#e5e7eb; selection-background-color:#3b82f6;
}
QKeySequenceEdit:focus, QKeySequenceEdit QLineEdit:focus, QPlainTextEdit:focus, QComboBox:focus, QLineEdit:focus { border:1px solid #3b82f6; }
QComboBox QAbstractItemView { background:#1a1d27; color:#e5e7eb;
  selection-background-color:#334155; border:1px solid rgba(255,255,255,30); }
QComboBox::drop-down { border:none; width:22px; }
QCheckBox, QRadioButton { color:#d1d5db; spacing:6px; }
QCheckBox::indicator { width:15px; height:15px; border-radius:4px;
  border:1px solid rgba(255,255,255,80); background:rgba(255,255,255,10); }
QCheckBox::indicator:checked { background:#3b82f6; border:1px solid #3b82f6; }
QPushButton { background:rgba(255,255,255,18); border:1px solid rgba(255,255,255,45);
  border-radius:8px; padding:7px 22px; color:#e5e7eb; }
QPushButton:hover { background:rgba(255,255,255,36); }
QPushButton#save { background:#3b82f6; border:none; color:#fff; font-weight:600; }
QPushButton#save:hover { background:#60a5fa; }
QPushButton#closeBtn { background:transparent; border:none; color:#9ca3af;
  font-size:15px; border-radius:14px; padding:0px; }
QPushButton#closeBtn:hover { background:rgba(255,255,255,32); color:#fff; }
QFrame#divider { background:rgba(255,255,255,22); max-height:1px; border:none; }
QToolTip { background:#1a1d27; color:#e5e7eb; border:1px solid rgba(255,255,255,40); }
"""

# Qt 键名 → keyboard 库键名
_KEY_TO_KB = {"return": "enter", "pgup": "page up", "pgdn": "page down",
              "ins": "insert", "del": "delete", "esc": "esc"}
# keyboard 库键名 → Qt 显示键名
_KEY_TO_QT = {"space": "Space", "enter": "Return", "tab": "Tab",
              "backspace": "Backspace", "delete": "Delete", "insert": "Insert",
              "page up": "PgUp", "page down": "PgDn", "home": "Home", "end": "End",
              "up": "Up", "down": "Down", "left": "Left", "right": "Right",
              "caps lock": "CapsLock"}


def qt_seq_to_keyboard(seq: QKeySequence) -> str:
    s = seq.toString().strip().lower()
    if not s:
        return ""
    return "+".join(_KEY_TO_KB.get(p.strip(), p.strip()) for p in s.split("+"))


def keyboard_to_qt(kb: str) -> str:
    out = []
    for p in (kb or "f9").split("+"):
        lp = p.strip().lower()
        if lp in ("ctrl", "shift", "alt"):
            out.append(lp.capitalize())
        elif lp.startswith("f") and lp[1:].isdigit():
            out.append(lp.upper())
        elif len(lp) == 1:
            out.append(lp.upper())
        else:
            out.append(_KEY_TO_QT.get(lp, lp.capitalize()))
    return "+".join(out)


def _divider() -> QFrame:
    f = QFrame()
    f.setObjectName("divider")
    f.setFrameShape(QFrame.HLine)
    return f


# ── 无边框圆角对话框基座：全不透明 + setMask 物理裁剪，无原生标题栏 ──
class FramelessRounded:
    HEADER_H = 40

    def _init_frameless(self, radius: int = 16):
        self._radius = radius
        self._drag = None
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setModal(True)

    def _header_row(self):
        row = QHBoxLayout()
        row.setContentsMargins(8, 8, 8, 0)
        row.addStretch(1)
        x = QPushButton("✕")
        x.setObjectName("closeBtn")       # 样式走 DARK_QSS，不用独立样式表（会冲突）
        x.setFixedSize(28, 28)
        x.setCursor(Qt.PointingHandCursor)
        x.setToolTip("关闭")
        x.clicked.connect(self.reject)
        row.addWidget(x)
        return row

    def resizeEvent(self, e):
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()), self._radius, self._radius)
        self.setMask(QRegion(path.toFillPolygon().toPolygon()))
        super().resizeEvent(e)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setBrush(QColor(15, 17, 23))
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), self._radius, self._radius)
        p.end()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and e.position().y() < self.HEADER_H:
            self._drag = e.globalPosition().toPoint() - self.frameGeometry().topLeft()
            e.accept()
        else:
            super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if self._drag is not None and e.buttons() & Qt.LeftButton:
            self.move(e.globalPosition().toPoint() - self._drag)
            e.accept()
        else:
            super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        self._drag = None
        super().mouseReleaseEvent(e)


def _section(text: str) -> QLabel:
    lab = QLabel(text)
    lab.setObjectName("section")
    return lab


class SettingsDialog(FramelessRounded, QDialog):
    sig_saved = Signal(dict)

    def __init__(self, cfg: dict, parent=None):
        super().__init__(parent)
        self._init_frameless(16)
        self.setWindowTitle("语音挂件 · 设置")
        self.setMinimumWidth(460)
        self.setStyleSheet(DARK_QSS)

        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        lay.setContentsMargins(20, 6, 20, 16)

        lay.addLayout(self._header_row())   # 无边框窗口：仅右上角 ✕

        # ── 顶部：皮肤实时预览光球 ──
        self.orb_preview = Orb()
        self.orb_preview.setMinimumHeight(120)
        self.orb_preview.setMaximumHeight(120)
        lay.addWidget(self.orb_preview, 0, Qt.AlignHCenter)
        self._demo_phase = 0.0
        self._demo_timer = QTimer(self, timeout=self._demo_tick)
        self._demo_timer.start(50)

        lay.addWidget(_divider())

        # ── 呼出 ──
        lay.addWidget(_section("呼出"))
        form = QFormLayout()
        form.setSpacing(12)
        self.key_edit = QKeySequenceEdit(QKeySequence(keyboard_to_qt(cfg.get("hotkey", "f9"))))
        self.key_edit.setToolTip("点击后按下新热键，支持 Ctrl+… 组合键（Esc 保留为取消键）")
        form.addRow("呼出热键", self.key_edit)

        mode_row = QHBoxLayout()
        self.mode_group = QButtonGroup(self)
        self.rb_toggle = QRadioButton("开关：按一下开始，再按结束")
        self.rb_hold = QRadioButton("长按：按住说话，松开出字")
        self.mode_group.addButton(self.rb_toggle)
        self.mode_group.addButton(self.rb_hold)
        if cfg.get("hotkey_mode", "toggle") == "hold":
            self.rb_hold.setChecked(True)
        else:
            self.rb_toggle.setChecked(True)
        mode_row.addWidget(self.rb_toggle)
        mode_row.addWidget(self.rb_hold)
        mode_row.addStretch(1)
        form.addRow("触发模式", mode_row)
        lay.addLayout(form)

        lay.addWidget(_divider())

        # ── 外观 ──
        lay.addWidget(_section("外观"))
        skin_row = QHBoxLayout()
        self.skin_group = QButtonGroup(self)
        for key, name in SKIN_NAMES.items():
            rb = QRadioButton(name)
            c = SKINS[key]
            rb.setStyleSheet(
                "QRadioButton{padding:2px 6px;color:#d1d5db;}"
                f"QRadioButton::indicator{{width:14px;height:14px;border-radius:7px;"
                f"border:1px solid #888;background:rgb({c.red()},{c.green()},{c.blue()});}}"
                "QRadioButton::indicator:checked{border:2px solid #fff;}"
            )
            rb.setProperty("skin", key)
            rb.toggled.connect(self._on_skin_toggled)
            if cfg.get("skin", "blue") == key:
                rb.setChecked(True)
            self.skin_group.addButton(rb)
            skin_row.addWidget(rb)
        skin_row.addStretch(1)
        lay.addLayout(skin_row)

        lay.addWidget(_divider())

        # ── 识别 ──
        lay.addWidget(_section("识别"))
        self.chk_itn = QCheckBox("数字转阿拉伯：三点→3点 · 一百→100 · 艾特→@ · 百分之七十→70%")
        self.chk_itn.setChecked(bool(cfg.get("itn", True)))
        lay.addWidget(self.chk_itn)

        lay.addWidget(_divider())

        # ── 声音与启动 ──
        lay.addWidget(_section("声音与启动"))
        self.chk_sound = QCheckBox("开始 / 完成 / 取消 时播放提示音")
        self.chk_sound.setChecked(bool(cfg.get("sound", True)))
        lay.addWidget(self.chk_sound)
        self.chk_autostart = QCheckBox("随 Windows 启动（仅 exe 版可用）")
        self.chk_autostart.setChecked(bool(cfg.get("autostart")))
        self.chk_autostart.setEnabled(getattr(sys, "frozen", False))
        lay.addWidget(self.chk_autostart)

        lay.addWidget(_divider())

        # ── 设备 ──
        lay.addWidget(_section("设备"))
        dev_form = QFormLayout()
        self.mic_combo = QComboBox()
        self.mic_combo.addItem("系统默认", None)
        current = cfg.get("mic_device")
        for idx, name in list_input_devices():
            self.mic_combo.addItem(name, idx)
            if current == idx:
                self.mic_combo.setCurrentIndex(self.mic_combo.count() - 1)
        dev_form.addRow("麦克风", self.mic_combo)
        lay.addLayout(dev_form)

        lay.addWidget(_divider())

        # ── 个人词库 ──
        lay.addWidget(_section("个人词库（错词 = 正确写法，每行一条）"))
        self.corrections_edit = QPlainTextEdit()
        self.corrections_edit.setPlaceholderText("机能库=技能skill库\n玛丽=Mary")
        lines = [f"{k}={v}" for k, v in cfg.get("corrections", {}).items()]
        self.corrections_edit.setPlainText("\n".join(lines))
        self.corrections_edit.setMinimumHeight(90)
        lay.addWidget(self.corrections_edit)

        # ── 按钮 ──
        btn_row = QHBoxLayout()
        btn_row.addStretch(1)
        btn_save = QPushButton("保存")
        btn_save.setObjectName("save")
        btn_cancel = QPushButton("取消")
        btn_save.clicked.connect(self._save)
        btn_cancel.clicked.connect(self.reject)
        btn_row.addWidget(btn_save)
        btn_row.addWidget(btn_cancel)
        lay.addLayout(btn_row)

        self._apply_skin_to_preview(cfg.get("skin", "blue"))

    # ── 预览 ────────────────────────────────────────────
    def _demo_tick(self):
        self._demo_phase += 0.08
        self.orb_preview.set_level(0.30 + 0.22 * abs(math.sin(self._demo_phase)))

    def _on_skin_toggled(self, checked: bool):
        if checked:
            btn = self.sender()
            if btn is not None:
                self._apply_skin_to_preview(btn.property("skin"))

    def _apply_skin_to_preview(self, skin: str):
        self.orb_preview.set_state("listening")
        self.orb_preview.set_skin(skin)

    # ── 保存 ────────────────────────────────────────────
    def _save(self):
        new_key = qt_seq_to_keyboard(self.key_edit.keySequence())
        if not new_key or new_key == "esc":
            warn = QLabel("请设置一个有效的热键（Esc 已保留为取消键）。")
            warn.setStyleSheet("color:#f87171;")
            self.layout().addWidget(warn)
            QTimer.singleShot(2500, warn.deleteLater)
            return
        skin_btn = self.skin_group.checkedButton()
        corrections = {}
        for line in self.corrections_edit.toPlainText().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                if k.strip() and v.strip():
                    corrections[k.strip()] = v.strip()
        self.sig_saved.emit({
            "hotkey": new_key,
            "hotkey_mode": "hold" if self.rb_hold.isChecked() else "toggle",
            "skin": skin_btn.property("skin") if skin_btn else "blue",
            "sound": self.chk_sound.isChecked(),
            "itn": self.chk_itn.isChecked(),
            "autostart": self.chk_autostart.isChecked(),
            "mic_device": self.mic_combo.currentData(),
            "corrections": corrections,
        })
        self.accept()


class AboutDialog(FramelessRounded, QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._init_frameless(16)
        self.setWindowTitle("关于 语音挂件")
        self.setStyleSheet(DARK_QSS)
        lay = QVBoxLayout(self)
        lay.setSpacing(10)
        lay.setContentsMargins(24, 6, 24, 18)

        lay.addLayout(self._header_row())   # 无边框窗口：仅右上角 ✕

        row = QHBoxLayout()
        icon = QLabel()
        pix = QPixmap("assets/orb.ico").scaled(56, 56, Qt.KeepAspectRatio, Qt.SmoothTransformation)
        icon.setPixmap(pix)
        title = QLabel(f"<b style='font-size:18px;color:#e5e7eb'>语音挂件</b>"
                       f"<span style='color:#9ca3af'>  v{APP_VERSION}</span><br>"
                       "<span style='color:#9ca3af'>搜狗式桌面语音输入 · ChatGPT 呼吸灯 UI</span>")
        row.addWidget(icon)
        row.addSpacing(12)
        row.addWidget(title, 1)
        lay.addLayout(row)

        lay.addWidget(_divider())
        info = QLabel(
            "<span style='color:#d1d5db'>"
            "<b>识别引擎</b>：sherpa-onnx 流式 Paraformer（中英双语 int8）<br>"
            "<b>标点恢复</b>：CT-Transformer（中英，int8 量化）<br>"
            "<b>运行方式</b>：完全离线 · 本地 CPU · 无任何网络请求<br>"
            "<b>操作</b>：热键呼出（开关/长按可配）· Esc 取消</span><br>"
            "<span style='color:#6b7280'>基于开源项目 Speech_to_Text 演进 · MIT</span>"
        )
        info.setWordWrap(True)
        lay.addWidget(info)

        btn = QPushButton("关闭")
        btn.setObjectName("save")
        btn.clicked.connect(self.accept)
        lay.addWidget(btn, 0, Qt.AlignRight)


def show_about(parent=None):
    AboutDialog(parent).exec()
