"""typer.py — 剪贴板上屏（中英文通吃，全应用兼容）"""
import time
import pyautogui
import pyperclip

pyautogui.FAILSAFE = False


def type_text(text: str) -> bool:
    """把文本通过剪贴板粘贴进当前焦点输入框。成功返回 True。"""
    try:
        pyperclip.copy(text)
        time.sleep(0.03)          # 等剪贴板就绪
        pyautogui.hotkey("ctrl", "v")
        return True
    except Exception:
        return False
