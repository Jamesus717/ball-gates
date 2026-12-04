"""Ball gates: 4 columns race to the bottom.

Balls bounce on the gate below them. Every bounce knocks hits off the gate;
at 0 the gate breaks, the balls fall through and the column's rule changes
how many balls there are. First column through all gates wins.

Only MAX_VISIBLE balls are drawn per column, but every one stands in for its
share of the real count, so a column with 1 million balls hits 1 million
times harder than a column with 1.

The race is drawn as a 9:16 Shorts frame (gate_draw.py, same as the video),
scaled down to fit your screen. Controls are in the panel on the right.

Every finished race is saved to races/ as a small .json (rules, starting
balls, seed). V saves the current race as a 1080x1920 MP4 (made in the
background by gate_video.py, which replays it exactly).

P = next preset.  M = mute.  V = save video.  Space / R = restart.  Esc = quit.
"""
import json
import os
import subprocess
import sys
import time
import tkinter as tk
from datetime import datetime
from tkinter import ttk

from PIL import Image, ImageTk

from gate_draw import BG_TOP, COLOURS, DIM, PANEL, TEXT, TRACK, Show, sound_name
from gate_rules import RULES
from gate_sim import DT, H, W, Race
from gate_sounds import Sounds

HERE = os.path.dirname(os.path.abspath(__file__))
RACES = os.path.join(HERE, "races")
NAMES = [r[0] for r in RULES]

# (preset name, [(rule name from gate_rules.py, starting balls or None for the rule's default) x 4])
PRESETS = [
    # all four finish within about a second of each other (simulated); the lead changes hands on the way:
    # Halves storms the first 5 gates, x gate! is 20s behind until its last gate, Square then root stalls at gate 5
    ("Photo finish", [("Halves", 88710), ("x gate!", 10), ("x3 then /2", 646), ("Square then root", 623)]),
    ("Classic", [("Doubles", None), ("Halves", None), ("Factorial (x2, x3, x4...)", None), ("Squared", None)]),
]


class Pick:
    """One column's controls: rule dropdown + starting balls."""

    def __init__(self, parent, i, on_pick, on_start):
        self.i = i
        row = tk.Frame(parent, bg=PANEL)
        row.pack(fill="x", pady=(0, 10))
        tk.Frame(row, bg=COLOURS[i], width=6).pack(side="left", fill="y")
        inner = tk.Frame(row, bg=PANEL, padx=10, pady=8)
        inner.pack(side="left", fill="x", expand=True)
        tk.Label(inner, text=f"COLUMN {i + 1}", bg=PANEL, fg=COLOURS[i], font=("Segoe UI", 8, "bold")).pack(anchor="w")
        self.pick = ttk.Combobox(inner, values=NAMES, state="readonly", height=25, font=("Segoe UI", 10),
                                 style="Gate.TCombobox", width=30)
        self.pick.pack(fill="x", pady=(2, 6))
        self.pick.bind("<<ComboboxSelected>>", lambda e: on_pick(self, self.pick.current()))
        line = tk.Frame(inner, bg=PANEL)
        line.pack(fill="x")
        tk.Label(line, text="START BALLS", bg=PANEL, fg=DIM, font=("Segoe UI", 8, "bold")).pack(side="left")
        self.start_var = tk.StringVar()
        self.start_box = ttk.Spinbox(line, from_=1, to=10**9, textvariable=self.start_var, font=("Consolas", 10),
                                     style="Gate.TSpinbox", width=12, command=lambda: on_start(self))
        self.start_box.pack(side="right")
        for ev in ("<Return>", "<FocusOut>"):
            self.start_box.bind(ev, lambda e: on_start(self))

    def set_rule(self, idx, start=None):
        self.name, default, _ = RULES[idx]
        self.start = start or default
        self.pick.current(idx)
        self.start_var.set(str(self.start))

    def read_start(self):
        try:
            self.start = max(1, min(int(float(self.start_var.get().replace(",", ""))), 10**9))
        except ValueError:
            pass
        self.start_var.set(str(self.start))


class App:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Ball gates")
        self.root.configure(bg=BG_TOP)
        self.sfx = Sounds()
        self.style_widgets()

        # the race, scaled to fit the screen height
        scale = min(1.0, (self.root.winfo_screenheight() - 110) / H)
        self.view = (round(W * scale), round(H * scale))
        self.screen = tk.Label(self.root, bg=BG_TOP, bd=0)
        self.screen.pack(side="left", padx=(12, 0), pady=12)

        side = tk.Frame(self.root, bg=BG_TOP, padx=14, pady=12)
        side.pack(side="left", fill="y")
        tk.Label(side, text="BALL GATES", bg=BG_TOP, fg=TEXT, font=("Segoe UI Black", 16)).pack(anchor="w")
        self.preset_txt = tk.Label(side, bg=BG_TOP, fg=DIM, font=("Segoe UI", 9))
        self.preset_txt.pack(anchor="w", pady=(0, 12))
        self.picks = [Pick(side, i, self.pick, self.start_changed) for i in range(4)]

        vol_row = tk.Frame(side, bg=BG_TOP)
        vol_row.pack(fill="x", pady=(6, 0))
        self.vol_txt = tk.Label(vol_row, bg=BG_TOP, fg=DIM, font=("Segoe UI", 8, "bold"), width=8, anchor="w")
        self.vol_txt.pack(side="left")
        self.vol_var = tk.DoubleVar(value=self.sfx.volume * 100)
        vol = ttk.Scale(vol_row, from_=0, to=100, variable=self.vol_var, style="Gate.Horizontal.TScale",
                        command=lambda v: self.volume_changed(float(v)))
        vol.pack(side="left", fill="x", expand=True)
        vol.bind("<ButtonRelease-1>", lambda e: self.root.focus_set())   # keep the keys working
        self.volume_changed(self.vol_var.get())

        self.video_txt = tk.Label(side, bg=BG_TOP, fg=DIM, font=("Segoe UI", 9), wraplength=260, justify="left")
        self.video_txt.pack(anchor="w", pady=(12, 0))
        tk.Label(side, bg=BG_TOP, fg=DIM, font=("Segoe UI", 9), justify="left",
                 text="P  next preset\nM  mute\nV  save video (1080x1920)\nSpace / R  restart\nEsc  quit"
                 ).pack(side="bottom", anchor="w")

        self.videos = []                                        # [(process, mp4 path)]
        self.preset = 0
        self.load_preset()
        self.root.bind("<space>", lambda e: self.restart())
        self.root.bind("<r>", lambda e: self.restart())
        self.root.bind("<Escape>", lambda e: self.root.destroy())
        self.root.bind("<m>", lambda e: self.sfx.toggle())
        self.root.bind("<p>", lambda e: self.next_preset())
        self.root.bind("<v>", lambda e: self.save_video())
        self.root.bind("<Destroy>", lambda e: self.sfx.close() if e.widget is self.root else None)
        self.restart()
        self.tick()
        self.root.mainloop()

    def style_widgets(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        flat = dict(fieldbackground=TRACK, background=TRACK, foreground=TEXT, arrowcolor=TEXT, bordercolor=TRACK,
                    lightcolor=TRACK, darkcolor=TRACK)
        style.configure("Gate.TCombobox", **flat)
        style.map("Gate.TCombobox", fieldbackground=[("readonly", TRACK)], foreground=[("readonly", TEXT)],
                  selectbackground=[("readonly", TRACK)], selectforeground=[("readonly", TEXT)])
        style.configure("Gate.TSpinbox", insertcolor=TEXT, **flat)
        style.configure("Gate.Horizontal.TScale", background=BG_TOP, troughcolor=TRACK, bordercolor=BG_TOP,
                        lightcolor=TEXT, darkcolor=TEXT)
        self.root.option_add("*TCombobox*Listbox.background", PANEL)
        self.root.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.root.option_add("*TCombobox*Listbox.selectBackground", "#2c3a50")
        self.root.option_add("*TCombobox*Listbox.font", ("Segoe UI", 10))

    # ---- controls -----------------------------------------------------------
    def volume_changed(self, v):
        self.vol_txt.configure(text=f"VOL {int(v)}")
        if abs(v / 100 - self.sfx.volume) >= 0.01:
            self.sfx.set_volume(v / 100)

    def typing(self):
        return isinstance(self.root.focus_get(), ttk.Spinbox)

    def load_preset(self):
        name, lanes = PRESETS[self.preset]
        for p, (n, st) in zip(self.picks, lanes):
            p.set_rule(NAMES.index(n), st)
        self.preset_txt.configure(text=f"Preset: {name}  (P for next)")

    def next_preset(self):
        if self.typing():
            return
        self.preset = (self.preset + 1) % len(PRESETS)
        self.load_preset()
        self.restart()

    def start_changed(self, p):
        old = p.start
        p.read_start()
        if p.start != old:
            self.root.focus_set()
            self.restart()

    def pick(self, p, idx):
        p.set_rule(idx)
        self.root.focus_set()   # so Space restarts instead of opening the list
        self.restart()

    # ---- saving -------------------------------------------------------------
    def race_file(self):
        """Write this race's .json (once) and return its path."""
        if not self.race_path:
            os.makedirs(RACES, exist_ok=True)
            self.race_path = os.path.join(RACES, datetime.now().strftime("race_%Y-%m-%d_%H%M%S") + ".json")
        with open(self.race_path, "w", encoding="utf-8") as f:
            json.dump(self.race.to_dict(), f, indent=2)
        return self.race_path

    def save_video(self):
        if self.typing():
            return
        import importlib.util
        if importlib.util.find_spec("imageio_ffmpeg") is None:  # this Python hasn't got the video package
            self.video_txt.configure(fg="#ff5c7a",
                                     text=f"Needs: {os.path.basename(sys.executable)} -m pip install imageio-ffmpeg")
            return
        path = self.race_file()
        mp4 = path[:-5] + ".mp4"
        if any(m == mp4 for _, m in self.videos):
            return
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        log = open(path[:-5] + "_video.log", "w")
        proc = subprocess.Popen([sys.executable, os.path.join(HERE, "gate_video.py"), path], creationflags=flags,
                                stdout=subprocess.DEVNULL, stderr=log)
        proc.log = log
        self.videos.append((proc, mp4))
        self.check_videos()

    def check_videos(self):
        still = []
        for proc, mp4 in self.videos:
            code = proc.poll()
            if code is None:
                still.append((proc, mp4))
                continue
            proc.log.close()
            if code == 0:
                os.remove(proc.log.name)                       # keep the log only when something went wrong
                self.video_txt.configure(text="Video saved in races folder", fg="#5cf2a4")
            else:
                self.video_txt.configure(text="Video failed: see the _video.log in races\\", fg="#ff5c7a")
        self.videos = still
        if still:
            self.video_txt.configure(text=f"Saving {len(still)} video{'s' if len(still) > 1 else ''}...",
                                     fg="#ffcf4a")
            self.root.after(500, self.check_videos)

    # ---- race loop ----------------------------------------------------------
    def restart(self):
        for p in self.picks:
            p.read_start()
        self.race = Race([(p.name, p.start) for p in self.picks])
        self.show = Show(self.race)
        self.race_path = None
        self.last, self.acc = time.perf_counter(), 0.0
        self.sfx.play("go")

    def tick(self):
        now = time.perf_counter()
        self.acc += min(now - self.last, 0.25)
        self.last = now
        n = 0
        while self.acc >= DT and n < 6:                        # fixed physics steps: same race as the video
            self.acc -= DT
            n += 1
            for kind, i, g in self.show.advance():
                name = sound_name(kind, i, g)
                if name:
                    self.sfx.play(name)
                if kind == "podium":
                    self.race_file()                           # every finished race is kept
        if n == 6:
            self.acc = 0.0                                     # too far behind: slow down rather than spiral
        img = self.show.frame().resize(self.view, Image.BILINEAR)
        self.photo = ImageTk.PhotoImage(img)                   # keep a reference or Tk drops it
        self.screen.configure(image=self.photo)
        self.root.after(max(1, int(1000 / 60 - (time.perf_counter() - now) * 1000)), self.tick)


if __name__ == "__main__":
    App()
