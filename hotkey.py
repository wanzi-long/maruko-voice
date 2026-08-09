"""hotkey.py — 全局热键 v3：组合键 + 开关/长按双模式
长按模式改用原始 hook 手动跟踪「主键按下/松开」，
不再依赖 add_hotkey 的 trigger_on_release（会丢 release 事件）。
空热键兜底 f9。
"""
import keyboard

_handles = []


def register(toggle_cb, cancel_cb, key: str = "f9", mode: str = "toggle",
             hold_start_cb=None, hold_stop_cb=None):
    key = (key or "").strip().lower() or "f9"      # 空值兜底
    unregister_all()

    if mode == "hold" and hold_start_cb and hold_stop_cb:
        parts = [p.strip() for p in key.split("+") if p.strip()]
        main_key = parts[-1]
        mods = parts[:-1]
        state = {"active": False}

        def on_event(e):
            if e.event_type == "down":
                if (not state["active"] and e.name == main_key
                        and all(keyboard.is_pressed(m) for m in mods)):
                    state["active"] = True
                    hold_start_cb()
            elif e.event_type == "up":
                if state["active"] and e.name == main_key:
                    state["active"] = False
                    hold_stop_cb()

        _handles.append(keyboard.hook(on_event))
    else:
        _handles.append(keyboard.add_hotkey(key, toggle_cb, suppress=False))

    _handles.append(keyboard.on_press_key("esc", lambda e: cancel_cb(), suppress=False))


def unregister_all():
    keyboard.unhook_all()
    _handles.clear()
