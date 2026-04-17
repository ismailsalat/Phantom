"""
textbox_detector.py
Detects whether the currently focused element is a typeable text field.
Works cross-platform using accessibility APIs and fallback heuristics.
"""

import sys
import subprocess

def is_textbox_focused() -> tuple[bool, str]:
    """
    Returns (True, "") if a text input is focused, or (False, reason) if not.
    """
    if sys.platform == "win32":
        return _check_windows()
    elif sys.platform == "darwin":
        return _check_mac()
    else:
        return _check_linux()


def _check_windows():
    try:
        import ctypes
        import ctypes.wintypes

        user32 = ctypes.windll.user32

        # Get focused window handle
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return False, "No window is focused."

        # Get focused control within window
        thread_id = user32.GetWindowThreadProcessId(hwnd, None)
        gui_info = ctypes.create_string_buffer(64)

        class GUITHREADINFO(ctypes.Structure):
            _fields_ = [
                ("cbSize", ctypes.wintypes.DWORD),
                ("flags", ctypes.wintypes.DWORD),
                ("hwndActive", ctypes.wintypes.HWND),
                ("hwndFocus", ctypes.wintypes.HWND),
                ("hwndCapture", ctypes.wintypes.HWND),
                ("hwndMenuOwner", ctypes.wintypes.HWND),
                ("hwndMoveSize", ctypes.wintypes.HWND),
                ("hwndCaret", ctypes.wintypes.HWND),
                ("rcCaret", ctypes.wintypes.RECT),
            ]

        gti = GUITHREADINFO()
        gti.cbSize = ctypes.sizeof(GUITHREADINFO)
        success = user32.GetGUIThreadInfo(thread_id, ctypes.byref(gti))

        if not success or not gti.hwndFocus:
            return False, "Cannot find a focused text box. Click into a text field first."

        # Get class name of focused control
        class_name = ctypes.create_unicode_buffer(256)
        user32.GetClassNameW(gti.hwndFocus, class_name, 256)
        cn = class_name.value.lower()

        TEXTBOX_CLASSES = [
            "edit", "richedit", "richedit20a", "richedit20w", "richedit50w",
            "textbox", "chrome_widgetwin", "mozillawindowclass",  # browser fallbacks
            "internetexplorer_server", "shell_docobjectview"
        ]

        if any(tc in cn for tc in TEXTBOX_CLASSES):
            return True, ""

        # Caret presence check — if Windows is tracking a caret, something is editable
        if gti.hwndCaret:
            return True, ""

        return False, f"Focused element (class: '{class_name.value}') does not appear to be a text box. Click into a text field first."

    except Exception as e:
        # Fallback: allow typing and hope for the best
        return True, ""


def _check_mac():
    try:
        script = '''
        tell application "System Events"
            set frontApp to name of first application process whose frontmost is true
            set focused to focused UI element of window 1 of application process frontApp
            set role to role of focused
            return role
        end tell
        '''
        result = subprocess.run(
            ["osascript", "-e", script],
            capture_output=True, text=True, timeout=3
        )
        role = result.stdout.strip().lower()
        if "textfield" in role or "textarea" in role or "combobox" in role:
            return True, ""
        elif role:
            return False, f"Focused element is '{role}', not a text box. Click into a text field first."
        else:
            return False, "Cannot detect focused element. Click into a text field first."
    except Exception:
        return True, ""  # Fallback: allow


def _check_linux():
    try:
        result = subprocess.run(
            ["xdotool", "getactivewindow", "getwindowname"],
            capture_output=True, text=True, timeout=3
        )
        if result.returncode == 0:
            # xdotool can't check element type easily, so we use heuristics
            # If we got a window, assume something is focusable and allow
            return True, ""
        return False, "Cannot detect focused window. Click into a text field first."
    except FileNotFoundError:
        return True, ""  # xdotool not installed, allow anyway
    except Exception:
        return True, ""