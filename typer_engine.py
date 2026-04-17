"""
typer_engine.py
Core typing simulation engine.
Handles all human-like typing behaviour: WPM variation, typos, pauses,
burst mode, fix styles, patch/diff mode, clipboard inject, etc.
"""

import time
import random
import threading
import pyautogui
import pyperclip
from pynput.keyboard import Controller, Key

from diff_engine import compute_ops
from textbox_detector import is_textbox_focused

keyboard = Controller()

# Disable pyautogui failsafe corner (we handle our own)
pyautogui.FAILSAFE = False


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

KEYBOARD_LAYOUT = {
    'q': ['w', 'a'],
    'w': ['q', 'e', 's'],
    'e': ['w', 'r', 'd'],
    'r': ['e', 't', 'f'],
    't': ['r', 'y', 'g'],
    'y': ['t', 'u', 'h'],
    'u': ['y', 'i', 'j'],
    'i': ['u', 'o', 'k'],
    'o': ['i', 'p', 'l'],
    'p': ['o', 'l'],
    'a': ['q', 's', 'z'],
    's': ['a', 'd', 'w', 'x'],
    'd': ['s', 'f', 'e', 'c'],
    'f': ['d', 'g', 'r', 'v'],
    'g': ['f', 'h', 't', 'b'],
    'h': ['g', 'j', 'y', 'n'],
    'j': ['h', 'k', 'u', 'm'],
    'k': ['j', 'l', 'i'],
    'l': ['k', 'o', 'p'],
    'z': ['a', 'x'],
    'x': ['z', 'c', 's'],
    'c': ['x', 'v', 'd'],
    'v': ['c', 'b', 'f'],
    'b': ['v', 'n', 'g'],
    'n': ['b', 'm', 'h'],
    'm': ['n', 'j', 'k'],
    ' ': [' '],
}


def nearby_key(char: str) -> str:
    """Return a plausible nearby key for a typo."""
    c = char.lower()
    if c in KEYBOARD_LAYOUT and len(KEYBOARD_LAYOUT[c]) > 0:
        return random.choice(KEYBOARD_LAYOUT[c])
    return char  # fallback: same char


def char_delay(wpm_min: int, wpm_max: int) -> float:
    """Convert WPM to per-character delay in seconds with randomness."""
    wpm = random.uniform(wpm_min, wpm_max)
    # avg word = 5 chars
    cps = (wpm * 5) / 60.0
    base = 1.0 / cps
    # ±30% jitter
    return base * random.uniform(0.7, 1.3)


def thinking_pause(after_char: str) -> float:
    """Return a longer pause after punctuation/newlines."""
    if after_char in '.!?\n':
        return random.uniform(0.3, 1.2)
    if after_char in ',;:':
        return random.uniform(0.1, 0.4)
    return 0.0


# ---------------------------------------------------------------------------
# Type a single character (with optional cap/double-tap)
# ---------------------------------------------------------------------------

def _press_char(char: str):
    keyboard.type(char)


def _backspace(n: int = 1):
    for _ in range(n):
        keyboard.press(Key.backspace)
        keyboard.release(Key.backspace)
        time.sleep(random.uniform(0.03, 0.08))


def _move_right(n: int):
    for _ in range(n):
        keyboard.press(Key.right)
        keyboard.release(Key.right)
        time.sleep(random.uniform(0.02, 0.05))


# ---------------------------------------------------------------------------
# Main engine class
# ---------------------------------------------------------------------------

class TypingEngine:
    def __init__(self, settings: dict, on_progress=None, on_status=None, on_done=None):
        self.settings = settings
        self.on_progress = on_progress   # callback(current, total)
        self.on_status = on_status       # callback(status_str)
        self.on_done = on_done           # callback(success, message)

        self._stop_event = threading.Event()
        self._pause_event = threading.Event()
        self._pause_event.set()  # not paused by default
        self._thread = None

    def start(self, text: str, existing_text: str = ""):
        self._stop_event.clear()
        self._pause_event.set()
        mode = self.settings.get("mode", "normal")
        if mode == "patch":
            self._thread = threading.Thread(
                target=self._run_patch, args=(existing_text, text), daemon=True
            )
        else:
            self._thread = threading.Thread(
                target=self._run_normal, args=(text,), daemon=True
            )
        self._thread.start()

    def stop(self):
        self._stop_event.set()
        self._pause_event.set()  # unblock if paused

    def pause(self):
        self._pause_event.clear()
        self._set_status("Paused")

    def resume(self):
        self._pause_event.set()
        self._set_status("Typing…")

    def is_running(self):
        return self._thread is not None and self._thread.is_alive()

    # -----------------------------------------------------------------------
    # Internal helpers
    # -----------------------------------------------------------------------

    def _set_status(self, msg: str):
        if self.on_status:
            self.on_status(msg)

    def _set_progress(self, current: int, total: int):
        if self.on_progress:
            self.on_progress(current, total)

    def _wait_or_stop(self, delay: float) -> bool:
        """Sleep for delay seconds, respecting pause/stop. Returns False if stopped."""
        end = time.time() + delay
        while time.time() < end:
            if self._stop_event.is_set():
                return False
            self._pause_event.wait(timeout=0.05)
            if not self._pause_event.is_set():
                continue
        return True

    def _countdown(self) -> bool:
        n = self.settings.get("countdown", 5)
        for i in range(n, 0, -1):
            if self._stop_event.is_set():
                return False
            self._set_status(f"Starting in {i}…  (click your target window!)")
            time.sleep(1)
        return True

    def _check_textbox(self) -> bool:
        ok, reason = is_textbox_focused()
        if not ok:
            self._set_status(f"❌ {reason}")
            if self.on_done:
                self.on_done(False, reason)
            return False
        return True

    def _should_typo(self) -> bool:
        rate = self.settings.get("typo_rate", 5) / 100.0
        return random.random() < rate

    def _type_char_human(self, char: str, idx: int, total: int):
        """Type one character with all human simulation applied."""
        s = self.settings

        # --- double-tap glitch ---
        if s.get("double_tap") and char.isalpha() and random.random() < 0.01:
            _press_char(char)
            time.sleep(random.uniform(0.04, 0.1))
            _press_char(char)
            time.sleep(random.uniform(0.08, 0.2))
            _backspace(1)
            time.sleep(random.uniform(0.05, 0.12))

        # --- cap slip ---
        if s.get("cap_slip") and char.isalpha() and random.random() < 0.008:
            char = char.upper() if char.islower() else char.lower()

        # --- typo ---
        typo_fix = s.get("typo_fix", "fix_after")
        if self._should_typo() and char.isalpha():
            wrong = nearby_key(char)

            if typo_fix == "none":
                _press_char(wrong)  # just leave it

            elif typo_fix == "fix_immediate":
                _press_char(wrong)
                time.sleep(random.uniform(0.08, 0.18))
                _backspace(1)
                time.sleep(random.uniform(0.05, 0.12))
                _press_char(char)

            elif typo_fix == "fix_after":
                # type wrong + 1-3 more real chars, then go back
                extra_count = random.randint(1, 3)
                extra_chars = []
                _press_char(wrong)
                time.sleep(char_delay(s.get("wpm_min", 60), s.get("wpm_max", 100)))

                # We'll type extra chars from the upcoming text — caller handles this
                # by returning how many extra chars we consumed; here we just signal
                # Return a "fix_after" marker so _run_normal can handle lookahead
                return ("fix_after", wrong, extra_count)
        else:
            _press_char(char)

        return None  # normal path

    def _burst_pause(self, idx: int) -> float:
        """Occasional burst pause every ~20-40 chars."""
        if self.settings.get("burst_mode") and idx > 0 and idx % random.randint(20, 40) == 0:
            return random.uniform(0.4, 1.5)
        return 0.0

    # -----------------------------------------------------------------------
    # Normal typing mode
    # -----------------------------------------------------------------------

    def _run_normal(self, text: str):
        self._set_status("Counting down…")
        if not self._countdown():
            self._set_status("Stopped")
            return

        if not self._check_textbox():
            return

        self._set_status("Typing…")
        s = self.settings
        total = len(text)
        i = 0

        while i < total:
            if self._stop_event.is_set():
                self._set_status("Stopped")
                return

            self._pause_event.wait()

            # Re-check textbox every 200 chars
            if i > 0 and i % 200 == 0:
                if not self._check_textbox():
                    return

            char = text[i]

            # Line-by-line pause
            if s.get("line_by_line") and char == '\n':
                _press_char(char)
                self._set_progress(i + 1, total)
                i += 1
                if not self._wait_or_stop(random.uniform(0.5, 2.0)):
                    self._set_status("Stopped")
                    return
                continue

            # Clipboard inject mode
            if s.get("clipboard_inject"):
                # Paste whole text at once then done
                pyperclip.copy(text)
                keyboard.press(Key.ctrl)
                keyboard.press('v')
                keyboard.release('v')
                keyboard.release(Key.ctrl)
                self._set_progress(total, total)
                self._set_status("Done ✓")
                if self.on_done:
                    self.on_done(True, "")
                return

            # Type character with human sim
            result = self._type_char_human(char, i, total)

            if result and result[0] == "fix_after":
                _, wrong_char, extra_count = result
                # Type extra_count real chars after the wrong one
                extra_typed = []
                j = i + 1
                for _ in range(min(extra_count, total - j)):
                    if self._stop_event.is_set():
                        self._set_status("Stopped")
                        return
                    ec = text[j]
                    _press_char(ec)
                    extra_typed.append(ec)
                    time.sleep(char_delay(s.get("wpm_min", 60), s.get("wpm_max", 100)))
                    j += 1

                # Now go back and fix
                time.sleep(random.uniform(0.1, 0.3))
                total_back = len(extra_typed) + 1  # +1 for the wrong char
                _backspace(total_back)
                time.sleep(random.uniform(0.05, 0.15))
                _press_char(char)  # correct original
                for ec in extra_typed:
                    time.sleep(char_delay(s.get("wpm_min", 60), s.get("wpm_max", 100)))
                    _press_char(ec)

                self._set_progress(j, total)
                i = j
            else:
                self._set_progress(i + 1, total)
                i += 1

            # Delays
            delay = char_delay(s.get("wpm_min", 60), s.get("wpm_max", 100))
            delay += thinking_pause(char) if s.get("thinking_pauses") else 0
            delay += self._burst_pause(i)

            if not self._wait_or_stop(delay):
                self._set_status("Stopped")
                return

        self._set_status("Done ✓")
        if self.on_done:
            self.on_done(True, "")

    # -----------------------------------------------------------------------
    # Patch / diff mode
    # -----------------------------------------------------------------------

    def _run_patch(self, existing: str, desired: str):
        self._set_status("Counting down…")
        if not self._countdown():
            self._set_status("Stopped")
            return

        if not self._check_textbox():
            return

        ops = compute_ops(existing, desired)
        self._set_status("Patch mode — navigating to changes…")

        s = self.settings
        total_ops = len(ops)
        done_ops = 0

        # Move cursor to start of text first (Ctrl+Home)
        keyboard.press(Key.ctrl)
        keyboard.press(Key.home)
        keyboard.release(Key.home)
        keyboard.release(Key.ctrl)
        time.sleep(0.15)

        for op in ops:
            if self._stop_event.is_set():
                self._set_status("Stopped")
                return

            self._pause_event.wait()

            kind = op[0]

            if kind == 'keep':
                # Move right over n chars
                _move_right(op[1])

            elif kind == 'delete':
                # Select forward and delete
                for _ in range(op[1]):
                    if self._stop_event.is_set():
                        self._set_status("Stopped")
                        return
                    keyboard.press(Key.delete)
                    keyboard.release(Key.delete)
                    time.sleep(random.uniform(0.03, 0.08))

            elif kind == 'insert':
                insert_text = op[1]
                for char in insert_text:
                    if self._stop_event.is_set():
                        self._set_status("Stopped")
                        return
                    self._pause_event.wait()
                    _press_char(char)
                    delay = char_delay(s.get("wpm_min", 60), s.get("wpm_max", 100))
                    delay += thinking_pause(char) if s.get("thinking_pauses") else 0
                    if not self._wait_or_stop(delay):
                        self._set_status("Stopped")
                        return

            done_ops += 1
            self._set_progress(done_ops, total_ops)

        self._set_status("Patch complete ✓")
        if self.on_done:
            self.on_done(True, "")