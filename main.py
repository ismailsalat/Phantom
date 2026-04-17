"""
main.py
Phantom — Retro GUI Autotyper
Win95 aesthetic. Working menus: File (open txt), Profiles, Help page, Options.
"""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
import os

from typer_engine import TypingEngine
from profiles import (
    save_profile, load_profile, list_profiles,
    delete_profile, DEFAULT_SETTINGS
)

try:
    from pynput import keyboard as pynput_kb
    HOTKEYS_AVAILABLE = True
except ImportError:
    HOTKEYS_AVAILABLE = False

# ─────────────────────────────────────────────
# Palette
# ─────────────────────────────────────────────
WIN_BG       = "#008080"
WIN_FACE     = "#c0c0c0"
WIN_DARK     = "#808080"
WIN_WHITE    = "#ffffff"
WIN_BLACK    = "#000000"
WIN_TITLE_A  = "#000080"
WIN_TITLE_B  = "#1084d0"
WIN_INSET_BG = "#ffffff"
WIN_BTN      = "#c0c0c0"

PF_S  = ("Fixedsys", 9)
PF_B  = ("Fixedsys", 10, "bold")
MONO  = ("Courier New", 9)

ASSETS_DIR = os.path.join(os.path.dirname(__file__), "assets")


# ─────────────────────────────────────────────
# Widget helpers
# ─────────────────────────────────────────────

def sunken(parent, **kw):
    return tk.Frame(parent, bg=WIN_DARK, relief="sunken", bd=2, **kw)

def btn95(parent, text, cmd, width=10, **kw):
    return tk.Button(parent, text=text, command=cmd,
                     bg=WIN_BTN, fg=WIN_BLACK, font=PF_S,
                     relief="raised", bd=2,
                     activebackground=WIN_FACE, cursor="hand2",
                     width=width, **kw)

def lbl95(parent, text, bg=WIN_FACE, fg=WIN_BLACK, **kw):
    return tk.Label(parent, text=text, bg=bg, fg=fg, font=PF_S, **kw)

def secbox(parent, label):
    return tk.LabelFrame(parent, text=f" {label} ",
                         bg=WIN_FACE, fg=WIN_BLACK, font=PF_S,
                         bd=2, relief="groove", labelanchor="nw")

def title_bar(parent, title, icon=None):
    bar = tk.Frame(parent, bg=WIN_TITLE_A, height=22)
    bar.pack(fill="x")
    bar.pack_propagate(False)
    if icon:
        il = tk.Label(bar, image=icon, bg=WIN_TITLE_A, bd=0)
        il.image = icon
        il.pack(side="left", padx=(4, 0), pady=2)
    tk.Label(bar, text=f"  {title}", bg=WIN_TITLE_A, fg=WIN_WHITE,
             font=PF_B).pack(side="left")
    return bar


# ─────────────────────────────────────────────
# App
# ─────────────────────────────────────────────

class PhantomApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Phantom v1.0")
        self.root.configure(bg=WIN_BG)
        self.root.resizable(True, True)
        self.root.minsize(820, 680)

        self.engine  = None
        self._hotkey = None
        self._paused = False

        self._load_icon()
        self._build_ui()
        self._load_defaults()
        self._start_hotkeys()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ── icon ──────────────────────────────────

    def _load_icon(self):
        self._icon16 = None
        self._iconref = None
        path = os.path.join(ASSETS_DIR, "hand_icon.png")
        if not os.path.exists(path):
            return
        try:
            from PIL import Image, ImageTk
            img = Image.open(path).convert("RGBA")
            # 32px for OS taskbar/title bar chrome
            big = ImageTk.PhotoImage(img.resize((32, 32), Image.LANCZOS))
            self._iconref = big
            self.root.iconphoto(True, big)
            # 16px for our custom navy title bar
            small = ImageTk.PhotoImage(img.resize((16, 16), Image.LANCZOS))
            self._icon16 = small
        except ImportError:
            raw = tk.PhotoImage(file=path)
            self._iconref = raw
            self.root.iconphoto(True, raw)
            f = max(1, min(raw.width(), raw.height()) // 16)
            self._icon16 = raw.subsample(f, f)
        except Exception:
            pass

    # ── main window ───────────────────────────

    def _build_ui(self):
        # Page container — we swap between "main" and "help" pages
        self._pages = {}

        desktop = tk.Frame(self.root, bg=WIN_BG, padx=6, pady=6)
        desktop.pack(fill="both", expand=True)

        outer = tk.Frame(desktop, bg=WIN_WHITE, bd=2, relief="raised")
        outer.pack(fill="both", expand=True)

        self.win = tk.Frame(outer, bg=WIN_FACE, bd=2, relief="flat")
        self.win.pack(fill="both", expand=True, padx=2, pady=2)

        title_bar(self.win, "Phantom", icon=self._icon16)
        self._build_menubar(self.win)
        tk.Frame(self.win, bg=WIN_DARK, height=1).pack(fill="x")

        # Page switcher frame
        self.pages_frame = tk.Frame(self.win, bg=WIN_FACE)
        self.pages_frame.pack(fill="both", expand=True)

        self._build_main_page()
        self._build_help_page()
        self._show_page("main")

    # ── menu bar ──────────────────────────────

    def _build_menubar(self, parent):
        bar = tk.Frame(parent, bg=WIN_FACE, pady=2)
        bar.pack(fill="x", padx=2)

        menus = {
            "File":     self._menu_file,
            "Options":  self._menu_options,
            "Profiles": self._menu_profiles,
            "Help":     lambda: self._show_page("help"),
        }
        for name, cmd in menus.items():
            lbl = tk.Label(bar, text=name, bg=WIN_FACE, fg=WIN_BLACK,
                           font=PF_S, padx=8, cursor="hand2")
            lbl.pack(side="left")
            lbl.bind("<Button-1>", lambda e, c=cmd: c())
            lbl.bind("<Enter>", lambda e, w=lbl: w.config(bg=WIN_TITLE_A, fg=WIN_WHITE))
            lbl.bind("<Leave>", lambda e, w=lbl: w.config(bg=WIN_FACE, fg=WIN_BLACK))

        tk.Frame(parent, bg=WIN_DARK, height=1).pack(fill="x")

    # ── pages ─────────────────────────────────

    def _show_page(self, name):
        for p in self._pages.values():
            p.pack_forget()
        self._pages[name].pack(fill="both", expand=True)

    # ── MAIN page ─────────────────────────────

    def _build_main_page(self):
        page = tk.Frame(self.pages_frame, bg=WIN_FACE)
        self._pages["main"] = page

        body = tk.Frame(page, bg=WIN_FACE, padx=6, pady=6)
        body.pack(fill="both", expand=True)

        left = tk.Frame(body, bg=WIN_FACE)
        left.pack(side="left", fill="both", expand=True, padx=(0, 6))

        right = tk.Frame(body, bg=WIN_FACE, width=230)
        right.pack(side="right", fill="y")
        right.pack_propagate(False)

        self._build_text_area(left)
        self._build_options_panel(right)
        self._build_statusbar(page)

    def _build_text_area(self, parent):
        # Mode
        mr = tk.Frame(parent, bg=WIN_FACE)
        mr.pack(fill="x", pady=(0, 4))
        lbl95(mr, "Mode:").pack(side="left", padx=(0, 6))
        self.mode_var = tk.StringVar(value="normal")
        for val, txt in [("normal", "Normal"), ("patch", "Patch / Diff")]:
            tk.Radiobutton(mr, text=txt, variable=self.mode_var, value=val,
                           command=self._on_mode_change,
                           bg=WIN_FACE, fg=WIN_BLACK, font=PF_S,
                           selectcolor=WIN_FACE, activebackground=WIN_FACE
                           ).pack(side="left", padx=4)

        box1 = secbox(parent, "Text to Type  (paste here)")
        box1.pack(fill="both", expand=True, pady=(0, 4))
        sf1 = sunken(box1)
        sf1.pack(fill="both", expand=True, padx=4, pady=4)
        self.text_input = tk.Text(sf1, bg=WIN_INSET_BG, fg=WIN_BLACK,
                                  font=MONO, insertbackground=WIN_BLACK,
                                  relief="flat", wrap="word", undo=True,
                                  padx=4, pady=4, bd=0)
        sb1 = tk.Scrollbar(sf1, command=self.text_input.yview)
        self.text_input.configure(yscrollcommand=sb1.set)
        sb1.pack(side="right", fill="y")
        self.text_input.pack(fill="both", expand=True)

        self.existing_frame = secbox(parent, "Existing Text  (already in target field)")
        sf2 = sunken(self.existing_frame)
        sf2.pack(fill="both", expand=True, padx=4, pady=4)
        self.existing_input = tk.Text(sf2, bg="#fffff0", fg=WIN_DARK,
                                      font=MONO, relief="flat", wrap="word",
                                      padx=4, pady=4, bd=0, height=6)
        sb2 = tk.Scrollbar(sf2, command=self.existing_input.yview)
        self.existing_input.configure(yscrollcommand=sb2.set)
        sb2.pack(side="right", fill="y")
        self.existing_input.pack(fill="both", expand=True)
        self._on_mode_change()

    def _build_options_panel(self, parent):
        canvas = tk.Canvas(parent, bg=WIN_FACE, highlightthickness=0)
        sb = tk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        self.opts = tk.Frame(canvas, bg=WIN_FACE)
        self.opts.bind("<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=self.opts, anchor="nw")
        canvas.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        p = self.opts

        s1 = secbox(p, "Typing Speed")
        s1.pack(fill="x", pady=3, padx=2)
        self.wpm_min = self._slider(s1, "Min WPM", 10, 300, 60)
        self.wpm_max = self._slider(s1, "Max WPM", 10, 300, 100)

        s2 = secbox(p, "Typo Engine")
        s2.pack(fill="x", pady=3, padx=2)
        self.typo_rate = self._slider(s2, "Typo %", 0, 50, 5)
        lbl95(s2, "Fix Style:").pack(anchor="w", padx=6, pady=(4, 0))
        self.typo_fix_var = tk.StringVar(value="fix_after")
        for val, txt in [("none", "Leave mistakes"),
                         ("fix_immediate", "Fix immediately"),
                         ("fix_after", "Type ahead, then fix")]:
            tk.Radiobutton(s2, text=txt, variable=self.typo_fix_var, value=val,
                           bg=WIN_FACE, fg=WIN_BLACK, font=PF_S,
                           selectcolor=WIN_FACE, activebackground=WIN_FACE
                           ).pack(anchor="w", padx=14)

        s3 = secbox(p, "Behaviour")
        s3.pack(fill="x", pady=3, padx=2)
        self.thinking_pauses = self._check(s3, "Thinking pauses",       True)
        self.burst_mode       = self._check(s3, "Burst speed variation", True)
        self.cap_slip         = self._check(s3, "Capitalization slips",  True)
        self.double_tap       = self._check(s3, "Double-tap glitch",     True)
        self.line_by_line     = self._check(s3, "Line-by-line mode",     False)
        self.clipboard_inject = self._check(s3, "Clipboard inject",      False)

        s4 = secbox(p, "Countdown")
        s4.pack(fill="x", pady=3, padx=2)
        self.countdown = self._slider(s4, "Seconds", 1, 15, 5)

        # Profiles mini-panel
        s5 = secbox(p, "Profiles")
        s5.pack(fill="x", pady=3, padx=2)
        self.profile_var = tk.StringVar()
        self.profile_combo = ttk.Combobox(s5, textvariable=self.profile_var,
                                          font=PF_S, state="readonly")
        self.profile_combo.pack(fill="x", padx=6, pady=4)
        self._refresh_profiles()
        br = tk.Frame(s5, bg=WIN_FACE)
        br.pack(fill="x", padx=6, pady=(0, 6))
        btn95(br, "Load",   self._load_profile,   width=6).pack(side="left", padx=2)
        btn95(br, "Save",   self._save_profile,   width=6).pack(side="left", padx=2)
        btn95(br, "Delete", self._delete_profile, width=6).pack(side="left", padx=2)

    def _build_statusbar(self, parent):
        tk.Frame(parent, bg=WIN_DARK, height=1).pack(fill="x", side="bottom")
        bar = tk.Frame(parent, bg=WIN_FACE, pady=4)
        bar.pack(fill="x", side="bottom", padx=4, pady=(2, 4))

        left = tk.Frame(bar, bg=WIN_FACE)
        left.pack(side="left", fill="x", expand=True, padx=4)

        sb = tk.Frame(left, bg=WIN_DARK, bd=1, relief="sunken")
        sb.pack(fill="x", pady=(0, 3))
        self.status_var = tk.StringVar(value="Ready.")
        tk.Label(sb, textvariable=self.status_var, bg=WIN_INSET_BG,
                 fg=WIN_BLACK, font=PF_S, anchor="w", padx=4).pack(fill="x")

        pb = tk.Frame(left, bg=WIN_DARK, bd=1, relief="sunken")
        pb.pack(fill="x")
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("R.Horizontal.TProgressbar",
                        troughcolor=WIN_INSET_BG, background=WIN_TITLE_A,
                        darkcolor=WIN_TITLE_A, lightcolor=WIN_TITLE_B,
                        bordercolor=WIN_DARK)
        self.progress = ttk.Progressbar(pb, style="R.Horizontal.TProgressbar",
                                        mode="determinate")
        self.progress.pack(fill="x", padx=1, pady=1)

        right = tk.Frame(bar, bg=WIN_FACE)
        right.pack(side="right", padx=8)
        tk.Label(right, text="F8 = Pause   |   F9 / ESC = Stop",
                 bg=WIN_FACE, fg=WIN_DARK, font=("Fixedsys", 8)
                 ).pack(anchor="e", pady=(0, 4))
        br = tk.Frame(right, bg=WIN_FACE)
        br.pack()
        self.start_btn = btn95(br, "▶ Start",  self._on_start, width=10)
        self.pause_btn = btn95(br, "⏸ Pause",  self._on_pause, width=10)
        self.stop_btn  = btn95(br, "■ Stop",   self._on_stop,  width=10)
        self.start_btn.pack(side="left", padx=3)
        self.pause_btn.pack(side="left", padx=3)
        self.stop_btn.pack(side="left",  padx=3)
        self.pause_btn.config(state="disabled")
        self.stop_btn.config(state="disabled")

    # ── HELP page ─────────────────────────────

    def _build_help_page(self):
        page = tk.Frame(self.pages_frame, bg=WIN_FACE)
        self._pages["help"] = page

        title_row = tk.Frame(page, bg=WIN_TITLE_A)
        title_row.pack(fill="x")
        tk.Label(title_row, text="  📖  How to use Phantom",
                 bg=WIN_TITLE_A, fg=WIN_WHITE, font=PF_B,
                 pady=6).pack(side="left")
        btn95(title_row, "← Back", lambda: self._show_page("main"),
              width=8).pack(side="right", padx=8, pady=4)

        sf = sunken(page)
        sf.pack(fill="both", expand=True, padx=8, pady=8)

        txt = tk.Text(sf, bg=WIN_INSET_BG, fg=WIN_BLACK,
                      font=MONO, relief="flat", wrap="word",
                      padx=12, pady=10, bd=0, state="normal",
                      cursor="arrow")
        sb = tk.Scrollbar(sf, command=txt.yview)
        txt.configure(yscrollcommand=sb.set)
        sb.pack(side="right", fill="y")
        txt.pack(fill="both", expand=True)

        # Configure heading tag
        txt.tag_configure("h", font=("Fixedsys", 10, "bold"),
                          foreground=WIN_TITLE_A, spacing3=4)
        txt.tag_configure("step", font=("Courier New", 9, "bold"),
                          foreground="#800000")
        txt.tag_configure("body", font=MONO, spacing1=2)

        help_content = [
            ("h",    "QUICK START\n"),
            ("step", "  1.  "),
            ("body", "Paste or type your text into the big box.\n"),
            ("step", "  2.  "),
            ("body", "Set your speed (WPM) and typo options on the right.\n"),
            ("step", "  3.  "),
            ("body", "Click START — you have a countdown to click into your target app.\n"),
            ("step", "  4.  "),
            ("body", "Phantom types for you. It looks human.\n\n"),

            ("h",    "MODES\n"),
            ("step", "  Normal   "),
            ("body", "Types the whole text from scratch.\n"),
            ("step", "  Patch    "),
            ("body", "Paste what's ALREADY in the target field into the bottom box.\n"
                     "            Phantom finds the differences and only types what changed.\n\n"),

            ("h",    "TYPO OPTIONS\n"),
            ("body", "  Typo % — how often a wrong key is hit (0 = never, 50 = chaos).\n\n"
                     "  Leave mistakes   — types the error and keeps going.\n"
                     "  Fix immediately  — types wrong key, backspaces, retypes.\n"
                     "  Type ahead, fix  — types 1-3 more chars THEN goes back to fix.\n"
                     "                     Most human-looking option.\n\n"),

            ("h",    "BEHAVIOUR TOGGLES\n"),
            ("body", "  Thinking pauses  — longer pauses after . ! ? (like real humans).\n"
                     "  Burst variation  — random fast/slow bursts mid-sentence.\n"
                     "  Cap slips        — occasional wrong capitalisation.\n"
                     "  Double-tap       — sometimes types a char twice then fixes it.\n"
                     "  Line-by-line     — pauses after each line (good for chat apps).\n"
                     "  Clipboard inject — pastes instantly instead of typing (fast mode).\n\n"),

            ("h",    "HOTKEYS\n"),
            ("body", "  F8        — Pause / Resume typing.\n"
                     "  F9 / ESC  — Stop typing immediately.\n\n"),

            ("h",    "PROFILES\n"),
            ("body", "  Save your current settings as a named profile.\n"
                     "  Load it back anytime from the Profiles menu or side panel.\n\n"),

            ("h",    "FILE\n"),
            ("body", "  Open a .txt file to load it straight into the text box.\n\n"),

            ("h",    "TIPS\n"),
            ("body", "  • Set countdown to 5+ seconds — you need time to click the target.\n"
                     "  • Move the mouse to the top-left corner to emergency-stop.\n"
                     "  • Clipboard inject bypasses apps that block keystroke simulation.\n"),
        ]

        for tag, text in help_content:
            txt.insert("end", text, tag)

        txt.config(state="disabled")

    # ── MENU ACTIONS ──────────────────────────

    def _menu_file(self):
        """File menu — open txt file or clear."""
        win = tk.Toplevel(self.root)
        win.title("File")
        win.configure(bg=WIN_FACE)
        win.resizable(False, False)
        win.grab_set()

        title_bar(win, "File", icon=self._icon16)

        pad = tk.Frame(win, bg=WIN_FACE, padx=16, pady=12)
        pad.pack(fill="both", expand=True)

        lbl95(pad, "What would you like to do?", bg=WIN_FACE).pack(anchor="w", pady=(0, 10))

        def open_txt():
            path = filedialog.askopenfilename(
                title="Open text file",
                filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
            )
            if path:
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    content = f.read()
                self.text_input.delete("1.0", "end")
                self.text_input.insert("1.0", content)
                self.status_var.set(f"Loaded: {os.path.basename(path)}")
                win.destroy()

        def clear_text():
            if messagebox.askyesno("Clear", "Clear the text box?", parent=win):
                self.text_input.delete("1.0", "end")
                self.status_var.set("Text cleared.")
                win.destroy()

        btn95(pad, "📂  Open .txt file", open_txt,  width=20).pack(fill="x", pady=3)
        btn95(pad, "🗑  Clear text box", clear_text, width=20).pack(fill="x", pady=3)
        btn95(pad, "Cancel",             win.destroy, width=20).pack(fill="x", pady=(10, 0))

    def _menu_options(self):
        """Options menu — toggle always-on-top and theme hint."""
        win = tk.Toplevel(self.root)
        win.title("Options")
        win.configure(bg=WIN_FACE)
        win.resizable(False, False)
        win.grab_set()

        title_bar(win, "Options", icon=self._icon16)

        pad = tk.Frame(win, bg=WIN_FACE, padx=16, pady=12)
        pad.pack(fill="both", expand=True)

        lbl95(pad, "Window Options", bg=WIN_FACE,
              font=("Fixedsys", 9, "bold")).pack(anchor="w", pady=(0, 8))

        # Always on top toggle
        aot_var = tk.BooleanVar(value=self.root.attributes("-topmost"))
        def toggle_aot():
            self.root.attributes("-topmost", aot_var.get())
        tk.Checkbutton(pad, text="Always on top",
                       variable=aot_var, command=toggle_aot,
                       bg=WIN_FACE, fg=WIN_BLACK, font=PF_S,
                       selectcolor=WIN_INSET_BG,
                       activebackground=WIN_FACE).pack(anchor="w", pady=2)

        tk.Frame(pad, bg=WIN_DARK, height=1).pack(fill="x", pady=8)
        btn95(pad, "OK", win.destroy, width=10).pack(anchor="e")

    def _menu_profiles(self):
        """Profiles menu — full popup to manage profiles."""
        win = tk.Toplevel(self.root)
        win.title("Profiles")
        win.configure(bg=WIN_FACE)
        win.resizable(False, False)
        win.grab_set()

        title_bar(win, "Profiles", icon=self._icon16)

        pad = tk.Frame(win, bg=WIN_FACE, padx=16, pady=12)
        pad.pack(fill="both", expand=True)

        lbl95(pad, "Saved Profiles", bg=WIN_FACE,
              font=("Fixedsys", 9, "bold")).pack(anchor="w", pady=(0, 6))

        # Listbox of profiles
        lb_frame = sunken(pad)
        lb_frame.pack(fill="both", expand=True, pady=(0, 8))
        lb = tk.Listbox(lb_frame, bg=WIN_INSET_BG, fg=WIN_BLACK,
                        font=MONO, relief="flat", bd=0,
                        selectbackground=WIN_TITLE_A,
                        selectforeground=WIN_WHITE,
                        height=8, width=30)
        lb_sb = tk.Scrollbar(lb_frame, command=lb.yview)
        lb.configure(yscrollcommand=lb_sb.set)
        lb_sb.pack(side="right", fill="y")
        lb.pack(fill="both", expand=True)

        def refresh_lb():
            lb.delete(0, "end")
            for n in list_profiles():
                lb.insert("end", n)

        refresh_lb()

        def do_load():
            sel = lb.curselection()
            if not sel:
                messagebox.showwarning("No selection", "Select a profile first.", parent=win)
                return
            name = lb.get(sel[0])
            data = load_profile(name)
            if data:
                self._apply_settings(data)
                self.status_var.set(f"Loaded profile: {name}")
            win.destroy()

        def do_save():
            name = simpledialog.askstring("Save Profile", "Profile name:", parent=win)
            if name:
                save_profile(name, self._get_settings())
                refresh_lb()
                self.status_var.set(f"Saved profile: {name}")
                # also refresh side panel combo
                self._refresh_profiles()

        def do_delete():
            sel = lb.curselection()
            if not sel:
                messagebox.showwarning("No selection", "Select a profile first.", parent=win)
                return
            name = lb.get(sel[0])
            if messagebox.askyesno("Delete", f"Delete '{name}'?", parent=win):
                delete_profile(name)
                refresh_lb()
                self._refresh_profiles()
                self.status_var.set(f"Deleted profile: {name}")

        br = tk.Frame(pad, bg=WIN_FACE)
        br.pack(fill="x")
        btn95(br, "Load",   do_load,   width=8).pack(side="left", padx=2)
        btn95(br, "Save",   do_save,   width=8).pack(side="left", padx=2)
        btn95(br, "Delete", do_delete, width=8).pack(side="left", padx=2)
        btn95(br, "Close",  win.destroy, width=8).pack(side="right", padx=2)

    # ── helpers ───────────────────────────────

    def _slider(self, parent, label, from_, to, default):
        row = tk.Frame(parent, bg=WIN_FACE)
        row.pack(fill="x", padx=6, pady=2)
        var = tk.IntVar(value=default)
        lbl = tk.Label(row, text=f"{label}: {default}",
                       bg=WIN_FACE, fg=WIN_BLACK, font=PF_S,
                       width=14, anchor="w")
        lbl.pack(side="left")
        def on_ch(v): lbl.config(text=f"{label}: {int(float(v))}")
        ttk.Scale(row, from_=from_, to=to, variable=var,
                  orient="horizontal", command=on_ch,
                  length=90).pack(side="left", padx=4)
        return var

    def _check(self, parent, label, default):
        var = tk.BooleanVar(value=default)
        tk.Checkbutton(parent, text=label, variable=var,
                       bg=WIN_FACE, fg=WIN_BLACK, font=PF_S,
                       selectcolor=WIN_INSET_BG,
                       activebackground=WIN_FACE
                       ).pack(anchor="w", padx=10, pady=1)
        return var

    def _on_mode_change(self):
        if self.mode_var.get() == "patch":
            self.existing_frame.pack(fill="both", expand=False, pady=(0, 4))
        else:
            self.existing_frame.pack_forget()

    # ── settings ──────────────────────────────

    def _get_settings(self):
        return {
            "wpm_min":          self.wpm_min.get(),
            "wpm_max":          self.wpm_max.get(),
            "typo_rate":        self.typo_rate.get(),
            "typo_fix":         self.typo_fix_var.get(),
            "thinking_pauses":  self.thinking_pauses.get(),
            "burst_mode":       self.burst_mode.get(),
            "cap_slip":         self.cap_slip.get(),
            "double_tap":       self.double_tap.get(),
            "line_by_line":     self.line_by_line.get(),
            "clipboard_inject": self.clipboard_inject.get(),
            "countdown":        self.countdown.get(),
            "mode":             self.mode_var.get(),
        }

    def _apply_settings(self, s):
        self.wpm_min.set(s.get("wpm_min", 60))
        self.wpm_max.set(s.get("wpm_max", 100))
        self.typo_rate.set(s.get("typo_rate", 5))
        self.typo_fix_var.set(s.get("typo_fix", "fix_after"))
        self.thinking_pauses.set(s.get("thinking_pauses", True))
        self.burst_mode.set(s.get("burst_mode", True))
        self.cap_slip.set(s.get("cap_slip", True))
        self.double_tap.set(s.get("double_tap", True))
        self.line_by_line.set(s.get("line_by_line", False))
        self.clipboard_inject.set(s.get("clipboard_inject", False))
        self.countdown.set(s.get("countdown", 5))
        self.mode_var.set(s.get("mode", "normal"))
        self._on_mode_change()

    def _load_defaults(self):
        self._apply_settings(DEFAULT_SETTINGS)

    # ── profiles side panel ───────────────────

    def _refresh_profiles(self):
        names = list_profiles()
        self.profile_combo["values"] = names
        if names:
            self.profile_var.set(names[0])

    def _save_profile(self):
        name = simpledialog.askstring("Save Profile", "Profile name:", parent=self.root)
        if name:
            save_profile(name, self._get_settings())
            self._refresh_profiles()
            self.profile_var.set(name)
            self.status_var.set(f"Saved: {name}")

    def _load_profile(self):
        name = self.profile_var.get()
        if not name:
            return
        data = load_profile(name)
        if data:
            self._apply_settings(data)
            self.status_var.set(f"Loaded: {name}")

    def _delete_profile(self):
        name = self.profile_var.get()
        if not name:
            return
        if messagebox.askyesno("Delete", f"Delete '{name}'?", parent=self.root):
            delete_profile(name)
            self._refresh_profiles()
            self.status_var.set(f"Deleted: {name}")

    # ── start / pause / stop ──────────────────

    def _on_start(self):
        text = self.text_input.get("1.0", "end-1c").strip()
        if not text:
            messagebox.showwarning("No Text", "Paste some text first.", parent=self.root)
            return
        s = self._get_settings()
        if s["wpm_min"] > s["wpm_max"]:
            messagebox.showwarning("WPM", "Min WPM must be ≤ Max WPM.", parent=self.root)
            return
        existing = self.existing_input.get("1.0", "end-1c") if s["mode"] == "patch" else ""
        self.engine = TypingEngine(s,
            on_progress=self._on_progress,
            on_status=self._on_status,
            on_done=self._on_done)
        self.start_btn.config(state="disabled")
        self.pause_btn.config(state="normal")
        self.stop_btn.config(state="normal")
        self.progress["value"] = 0
        self._paused = False
        self.engine.start(text, existing_text=existing)

    def _on_pause(self):
        if not self.engine: return
        if not self._paused:
            self.engine.pause()
            self.pause_btn.config(text="▶ Resume")
            self._paused = True
        else:
            self.engine.resume()
            self.pause_btn.config(text="⏸ Pause")
            self._paused = False

    def _on_stop(self):
        if self.engine: self.engine.stop()
        self._reset_btns()

    def _reset_btns(self):
        self.start_btn.config(state="normal")
        self.pause_btn.config(state="disabled", text="⏸ Pause")
        self.stop_btn.config(state="disabled")
        self._paused = False

    def _on_progress(self, cur, tot):
        pct = (cur / tot * 100) if tot else 0
        self.root.after(0, lambda: self.progress.configure(value=pct))

    def _on_status(self, msg):
        self.root.after(0, lambda: self.status_var.set(msg))

    def _on_done(self, ok, msg):
        def _f():
            self._reset_btns()
            if not ok:
                self.status_var.set(f"ERROR: {msg}")
                messagebox.showerror("Cannot Find Text Box",
                    f"{msg}\n\nClick into a text field before pressing Start.",
                    parent=self.root)
            else:
                self.progress.configure(value=100)
        self.root.after(0, _f)

    # ── hotkeys ───────────────────────────────

    def _start_hotkeys(self):
        if not HOTKEYS_AVAILABLE: return
        def on_press(key):
            try:
                from pynput.keyboard import Key as K
                if key in (K.f9, K.esc):
                    self.root.after(0, self._on_stop)
                elif key == K.f8:
                    self.root.after(0, self._on_pause)
            except Exception:
                pass
        self._hotkey = pynput_kb.Listener(on_press=on_press, daemon=True)
        self._hotkey.start()

    def _on_close(self):
        if self.engine and self.engine.is_running():
            self.engine.stop()
        if self._hotkey:
            self._hotkey.stop()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    PhantomApp(root)
    root.mainloop()