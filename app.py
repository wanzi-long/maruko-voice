"""app.py — 语音挂件 v2 主程序
状态机：IDLE → (热键) → LISTENING → (热键/✓) → RECOGNIZING → 上屏 → IDLE
        任意状态 (Esc/✕) → IDLE；LISTENING 中 (↺) → 清空重说
托盘：设置 / 历史记录 / 关于 / 开机自启 / 退出
"""
import json
import logging
import os
import sys
import threading
import time
import winsound

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QIcon, QAction
from PySide6.QtWidgets import QApplication, QSystemTrayIcon, QMenu

from engine import StreamingASR
from recorder import MicRecorder
from overlay import Overlay
from settings import SettingsDialog, show_about, APP_VERSION
from itn import apply_itn
import hotkey
import typer

if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
    RES_DIR = sys._MEIPASS
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
    RES_DIR = BASE_DIR

CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
HISTORY_PATH = os.path.join(BASE_DIR, "history.json")
LOG_PATH = os.path.join(BASE_DIR, "app.log")
ICON_PATH = os.path.join(RES_DIR, "assets", "orb.ico")

logging.basicConfig(filename=LOG_PATH, level=logging.INFO,
                    format="%(asctime)s %(levelname)s %(message)s", encoding="utf-8")

MAX_RECORD_SECONDS = 120
HISTORY_LIMIT = 20


def load_json(path: str, default):
    try:
        if os.path.exists(path):
            return json.load(open(path, encoding="utf-8"))
    except Exception as e:
        logging.warning("load %s failed: %s", path, e)
    return default


def save_json(path: str, data):
    try:
        json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    except Exception as e:
        logging.warning("save %s failed: %s", path, e)


DEFAULT_CFG = {
    "hotkey": "f9", "hotkey_mode": "toggle",   # toggle=开关 | hold=长按
    "x": None, "y": None,
    "autostart": False, "skin": "blue", "sound": True,
    "mic_device": None, "corrections": {}, "itn": True,
    "rounded": True,                            # False=直角方板（跨屏黑框究极保底）
}


def set_autostart(enable: bool) -> bool:
    if not getattr(sys, "frozen", False):
        return False
    import winreg
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                             r"Software\Microsoft\Windows\CurrentVersion\Run",
                             0, winreg.KEY_SET_VALUE)
        if enable:
            winreg.SetValueEx(key, "VoiceOrb", 0, winreg.REG_SZ, f'"{sys.executable}"')
        else:
            try:
                winreg.DeleteValue(key, "VoiceOrb")
            except FileNotFoundError:
                pass
        winreg.CloseKey(key)
        return True
    except Exception as e:
        logging.warning("autostart failed: %s", e)
        return False


class VoiceOrbApp(QObject):
    sig_toggle = Signal()
    sig_cancel = Signal()
    sig_ready = Signal()
    sig_hold_start = Signal()
    sig_hold_stop = Signal()

    def __init__(self):
        super().__init__()
        self.cfg = {**DEFAULT_CFG, **load_json(CONFIG_PATH, {})}
        self.history = load_json(HISTORY_PATH, [])
        self.state = "IDLE"
        self.asr = None
        self.stream = None
        self.recorder = MicRecorder()
        self.recorder.device = self.cfg.get("mic_device")
        self.overlay = Overlay(rounded=bool(self.cfg.get("rounded", True)))
        self.overlay.set_skin(self.cfg.get("skin", "blue"))
        self.engine_ready = False

        # ── 托盘 ──
        self.tray = QSystemTrayIcon(QIcon(ICON_PATH))
        self.tray.setToolTip(f"语音挂件 v{APP_VERSION} — 按 {self.cfg['hotkey'].upper()} 说话")
        self._build_menu()
        self.tray.show()

        # ── 信号 ──
        self.sig_toggle.connect(self.toggle)
        self.sig_cancel.connect(self.cancel)
        self.sig_ready.connect(self._on_ready)
        self.sig_hold_start.connect(self.hold_start)
        self.sig_hold_stop.connect(self.hold_stop)
        self.overlay.sig_cancel.connect(self.cancel)
        self.overlay.sig_moved.connect(self._on_moved)

        self.pump = QTimer(self, timeout=self._pump_audio, interval=40)
        self.guard = QTimer(self, singleShot=True, timeout=self.toggle)

        self._register_hotkey()
        threading.Thread(target=self._load_engine, daemon=True).start()

    def _register_hotkey(self):
        hotkey.register(
            self.sig_toggle.emit, self.sig_cancel.emit,
            self.cfg["hotkey"], self.cfg.get("hotkey_mode", "toggle"),
            self.sig_hold_start.emit, self.sig_hold_stop.emit,
        )

    # ── 托盘菜单 ────────────────────────────────────────
    def _build_menu(self):
        menu = QMenu()

        act_settings = QAction("设置…", menu)
        act_settings.triggered.connect(self._open_settings)
        menu.addAction(act_settings)

        self.history_menu = QMenu("历史记录", menu)
        self._rebuild_history_menu()
        menu.addMenu(self.history_menu)

        act_about = QAction("关于…", menu)
        act_about.triggered.connect(lambda: show_about())
        menu.addAction(act_about)

        menu.addSeparator()

        self.act_autostart = QAction("开机自启", menu, checkable=True,
                                     checked=bool(self.cfg.get("autostart")))
        self.act_autostart.setEnabled(getattr(sys, "frozen", False))
        self.act_autostart.toggled.connect(self._on_autostart)
        menu.addAction(self.act_autostart)

        act_quit = QAction("退出", menu)
        act_quit.triggered.connect(QApplication.quit)
        menu.addAction(act_quit)

        self.tray.setContextMenu(menu)

    def _rebuild_history_menu(self):
        self.history_menu.clear()
        if not self.history:
            self.history_menu.addAction(QAction("（空）", self.history_menu, enabled=False))
            return
        for text in self.history[:10]:
            label = text if len(text) <= 30 else text[:30] + "…"
            act = QAction(label, self.history_menu)
            act.setToolTip(text)
            act.triggered.connect(lambda _=False, t=text: self._copy_history(t))
            self.history_menu.addAction(act)
        self.history_menu.addSeparator()
        act_clear = QAction("清空历史", self.history_menu)
        act_clear.triggered.connect(self._clear_history)
        self.history_menu.addAction(act_clear)

    def _copy_history(self, text: str):
        import pyperclip
        pyperclip.copy(text)
        self.tray.showMessage("语音挂件", "已复制到剪贴板", QSystemTrayIcon.Information, 1200)

    def _clear_history(self):
        self.history = []
        save_json(HISTORY_PATH, self.history)
        self._rebuild_history_menu()

    def _add_history(self, text: str):
        self.history.insert(0, text)
        self.history = self.history[:HISTORY_LIMIT]
        save_json(HISTORY_PATH, self.history)
        self._rebuild_history_menu()

    # ── 音效 ────────────────────────────────────────────
    def _ding(self, kind: str):
        if not self.cfg.get("sound", True):
            return
        path = os.path.join(RES_DIR, "assets", f"{kind}.wav")
        if os.path.exists(path):
            try:
                winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC)
            except Exception:
                pass

    # ── 引擎 ────────────────────────────────────────────
    def _load_engine(self):
        try:
            t0 = time.time()
            self.asr = StreamingASR(
                os.path.join(RES_DIR, "model"),
                os.path.join(RES_DIR, "model_punct", "model.int8.onnx"),
            )
            self.engine_ready = True
            logging.info("engine loaded in %.1fs", time.time() - t0)
        except Exception as e:
            logging.exception("engine load failed")
            self.tray.showMessage("语音挂件", f"模型加载失败：{e}",
                                  QSystemTrayIcon.Critical, 5000)
        self.sig_ready.emit()

    def _on_ready(self):
        if self.engine_ready:
            self.tray.showMessage("语音挂件",
                                  f"就绪 — 按 {self.cfg['hotkey'].upper()} 开始说话",
                                  QSystemTrayIcon.Information, 2500)

    # ── 状态机 ──────────────────────────────────────────
    def toggle(self):
        if not self.engine_ready:
            self.tray.showMessage("语音挂件", "模型加载中，请稍候…",
                                  QSystemTrayIcon.Information, 1200)
            return
        if self.state == "IDLE":
            self._start_listening()
        elif self.state == "LISTENING":
            self._finish_and_type()

    def cancel(self):
        if self.state == "IDLE":
            return
        self._teardown()
        self.overlay.hide()
        self.state = "IDLE"
        self._ding("cancel")

    # ── 长按模式 ──
    def hold_start(self):
        if not self.engine_ready or self.state != "IDLE":
            return
        self._start_listening()

    def hold_stop(self):
        if self.state == "LISTENING":
            self._finish_and_type()

    # ── 内部 ────────────────────────────────────────────
    def _start_listening(self):
        try:
            self.stream = self.asr.create_stream()
            self.recorder.start()
        except Exception as e:
            logging.exception("mic start failed")
            self.overlay.show_default((self.cfg["x"], self.cfg["y"]))
            self.overlay.set_state("error")
            self.tray.showMessage("语音挂件", f"麦克风打开失败：{e}",
                                  QSystemTrayIcon.Critical, 4000)
            QTimer.singleShot(700, self.overlay.hide)
            return
        self.state = "LISTENING"
        self.overlay.set_state("listening")
        self.overlay.show_default((self.cfg["x"], self.cfg["y"]))
        self._ding("start")
        self.pump.start()
        self.guard.start(MAX_RECORD_SECONDS * 1000)

    def _finish_and_type(self):
        self.state = "RECOGNIZING"
        self.guard.stop()
        self.pump.stop()
        self.recorder.stop()
        self.overlay.set_state("recognizing")

        for chunk in self.recorder.drain():
            self.asr.accept(self.stream, chunk)
        text = self.asr.finish(self.stream)

        # ITN：数字/邮箱/百分号转书写形式
        if self.cfg.get("itn", True):
            text = apply_itn(text)

        # 个人词库纠错
        for wrong, right in self.cfg.get("corrections", {}).items():
            if wrong in text:
                text = text.replace(wrong, right)
        logging.info("recognized: %s", text)

        self.stream = None
        self.overlay.hide()
        self.state = "IDLE"
        self.overlay.set_state("listening")
        logging.info("session mic: rms=%.4f peak=%.4f",
                     self.recorder.level, self.recorder._peak)

        if not text:
            return
        self._add_history(text)
        self._ding("done")
        time.sleep(0.12)
        if not typer.type_text(text):
            self.tray.showMessage("语音挂件", "上屏失败，文本已保留在剪贴板",
                                  QSystemTrayIcon.Warning, 3000)

    def _teardown(self):
        self.guard.stop()
        self.pump.stop()
        self.recorder.stop()
        self.stream = None
        self.overlay.set_state("listening")

    def _pump_audio(self):
        for chunk in self.recorder.drain():
            if self.stream is not None:
                self.asr.accept(self.stream, chunk)
        self.overlay.orb.set_level(self.recorder.norm_level)

    # ── 设置 ────────────────────────────────────────────
    def _open_settings(self):
        dlg = SettingsDialog(self.cfg)
        dlg.sig_saved.connect(self._apply_settings)
        dlg.exec()

    def _apply_settings(self, d: dict):
        old_key = self.cfg.get("hotkey")
        old_mode = self.cfg.get("hotkey_mode", "toggle")
        self.cfg.update(d)
        save_json(CONFIG_PATH, self.cfg)

        if (d.get("hotkey") and d["hotkey"] != old_key) or \
           (d.get("hotkey_mode") and d["hotkey_mode"] != old_mode):
            self._register_hotkey()
            mode_tip = "长按" if d.get("hotkey_mode") == "hold" else "开关"
            self.tray.setToolTip(
                f"语音挂件 v{APP_VERSION} — {d['hotkey'].upper()}（{mode_tip}）")
        if "skin" in d:
            self.overlay.set_skin(d["skin"])
        if "mic_device" in d:
            self.recorder.device = d["mic_device"]
        if "autostart" in d:
            ok = set_autostart(bool(d["autostart"]))
            self.cfg["autostart"] = bool(d["autostart"] and ok)
            save_json(CONFIG_PATH, self.cfg)
            self.act_autostart.setChecked(self.cfg["autostart"])
        self.tray.showMessage("语音挂件", "设置已保存", QSystemTrayIcon.Information, 1200)

    # ── 杂项 ────────────────────────────────────────────
    def _on_moved(self, x: int, y: int):
        self.cfg["x"], self.cfg["y"] = x, y
        save_json(CONFIG_PATH, self.cfg)

    def _on_autostart(self, checked: bool):
        ok = set_autostart(checked)
        self.cfg["autostart"] = bool(checked and ok)
        save_json(CONFIG_PATH, self.cfg)


def ensure_single_instance() -> bool:
    """Windows 命名互斥体：已存在实例则返回 False（防双开抢热键/麦克风）。"""
    import ctypes
    kernel32 = ctypes.windll.kernel32
    mutex = kernel32.CreateMutexW(None, False, "Local\\MarukoVoiceOrb.Singleton")
    if kernel32.GetLastError() == 183:   # ERROR_ALREADY_EXISTS
        return False
    global _SINGLETON_MUTEX
    _SINGLETON_MUTEX = mutex             # 持有到进程退出（OS 自动回收）
    return True


def main():
    if not ensure_single_instance():
        import ctypes
        ctypes.windll.user32.MessageBoxW(
            0, "maruko 的幻听 已经在运行中了。\n看看右下角托盘里的光球图标 ✨",
            "maruko 的幻听", 0x40)
        sys.exit(0)
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    _app = VoiceOrbApp()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
