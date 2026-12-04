"""Ball gates: 4 columns race to the bottom.

Balls bounce on the gate below them. Every bounce knocks hits off the gate;
at 0 the gate breaks, the balls fall through and the column's rule changes
how many balls there are. First column through all gates wins.

Only MAX_VISIBLE balls are drawn per column, but every one stands in for its
share of the real count, so a column with 1 million balls hits 1 million
times harder than a column with 1.

Every finished race is saved to races/ as a small .json (rules, starting
balls, seed). V saves the current race as an MP4 (made in the background by
gate_video.py, which replays it exactly).

Pick each column's rule from its dropdown (about 100 in gate_rules.py).
Each column has its own START BALLS box (type a number, Enter).
P = next preset.  M = mute.  V = save video.  Space / R = restart.  Esc = quit.
"""
import json
import math
import os
import random
import subprocess
import sys
import time
import tkinter as tk
from datetime import datetime
from tkinter import ttk

from gate_rules import RULES
from gate_sim import (BALL_R, BOTTOM, DT, GATE_H, GATE_HITS, GATES, H, PAD, TOP, W, Race, column_x, fmt,
                      short)
from gate_sounds import Sounds

SFX = None   # set by App
HERE = os.path.dirname(os.path.abspath(__file__))
RACES = os.path.join(HERE, "races")

COLOURS = ["#ff5c7a", "#3ec5ff", "#5cf2a4", "#ffcf4a"]
# (preset name, [(rule name from gate_rules.py, starting balls or None for the rule's default) x 4])
PRESETS = [
    # all four finish within about a second of each other (simulated); the lead changes hands on the way:
    # Halves storms the first 5 gates, x gate! is 20s behind until its last gate, Square then root stalls at gate 5
    ("Photo finish", [("Halves", 88710), ("x gate!", 10), ("x3 then /2", 646), ("Square then root", 623)]),
    ("Classic", [("Doubles", None), ("Halves", None), ("Factorial (x2, x3, x4...)", None), ("Squared", None)]),
]

BG_TOP, BG_BOT = "#0b0f1a", "#161226"
PANEL, TRACK, TEXT, DIM = "#121a26", "#1d2736", "#eef2f7", "#6b7a8f"
MEDALS = ["#ffd54a", "#d7dde5", "#e0915a", "#7d8a9c"]
PLACES = ["1st", "2nd", "3rd", "4th"]


def blend(a, b, t):
    t = max(0.0, min(1.0, t))
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ca, cb))


class Spark:
    __slots__ = ("x", "y", "vx", "vy", "life", "item")


class Column:
    """Draws one lane of the race and holds its rule picker / start box."""

    def __init__(self, cv, i, colour, rule_idx, start, on_pick, on_start):
        self.cv, self.colour, self.i = cv, colour, i
        self.set_rule(rule_idx)
        if start:
            self.start = start
        self.x0, self.x1 = column_x(i)
        cw = self.x1 - self.x0
        self.cx = (self.x0 + self.x1) / 2
        span = (BOTTOM - TOP) / (GATES + 1)
        self.gate_y = [TOP + span * (g + 1) for g in range(GATES)]
        self.sparks, self.flash, self.lane = [], 0.0, None

        # glow + panel + faint grid
        for d in (6, 4, 2):
            cv.create_rectangle(self.x0 - d, TOP - d, self.x1 + d, BOTTOM + d,
                                outline=blend(BG_TOP, colour, 0.7 / d), width=1)
        self.panel = cv.create_rectangle(self.x0, TOP, self.x1, BOTTOM, outline=blend(PANEL, colour, 0.55),
                                         width=2, fill=PANEL)
        for y in range(int(TOP) + 24, int(BOTTOM), 24):
            cv.create_line(self.x0 + 3, y, self.x1 - 3, y, fill="#161f2c")

        # header card
        cv.create_rectangle(self.x0, 10, self.x1, TOP - 12, fill=PANEL, outline=blend(PANEL, colour, 0.4))
        cv.create_rectangle(self.x0, 10, self.x1, 14, fill=colour, outline="")
        self.pick = ttk.Combobox(cv, values=[r[0] for r in RULES], state="readonly", height=25,
                                 font=("Segoe UI", 11), style="Gate.TCombobox")
        self.pick.current(rule_idx)
        self.pick.bind("<<ComboboxSelected>>", lambda e: on_pick(self, self.pick.current()))
        sw = 88                                                # starting-balls box on the right
        cv.create_window(self.x0 + 12, 36, window=self.pick, width=cw - sw - 30, anchor="w")
        self.start_var = tk.StringVar(value=str(self.start))
        self.start_box = ttk.Spinbox(cv, from_=1, to=10**9, textvariable=self.start_var, font=("Consolas", 11),
                                     style="Gate.TSpinbox", command=lambda: on_start(self))
        for ev in ("<Return>", "<FocusOut>"):
            self.start_box.bind(ev, lambda e: on_start(self))
        cv.create_window(self.x1 - 12, 36, window=self.start_box, width=sw, anchor="e")
        cv.create_text(self.x1 - 12 - sw / 2, 18, text="START BALLS", fill=DIM, font=("Segoe UI", 7, "bold"))
        self.count_txt = cv.create_text(self.cx, 72, fill=TEXT, font=("Segoe UI Semibold", 20))
        self.info_txt = cv.create_text(self.cx, 98, fill=DIM, font=("Segoe UI", 9))
        pw = (cw - 40) / GATES                                 # progress pips: one per gate
        self.pips = [cv.create_rectangle(self.x0 + 20 + p * pw + 2, 112, self.x0 + 20 + (p + 1) * pw - 2, 117,
                                         fill=TRACK, outline="") for p in range(GATES)]

        # gates: dark track, coloured fill that shrinks, labels above
        self.track_items, self.gate_items, self.label_items, self.hp_items = [], [], [], []
        for g, gy in enumerate(self.gate_y):
            self.track_items.append(cv.create_rectangle(self.x0 + 3, gy, self.x1 - 3, gy + GATE_H, fill=TRACK, outline=""))
            self.gate_items.append(cv.create_rectangle(self.x0 + 3, gy, self.x1 - 3, gy + GATE_H, fill=colour, outline=""))
            self.label_items.append(cv.create_text(self.x0 + 8, gy - 9, anchor="w", fill=DIM,
                                                   font=("Segoe UI", 8, "bold"), text=f"GATE {g + 1}"))
            self.hp_items.append(cv.create_text(self.x1 - 8, gy - 9, anchor="e", fill=TEXT, font=("Consolas", 10, "bold")))
        # placing badge, shown once every column has finished
        my = (TOP + BOTTOM) / 2 - 40
        self.place_bg = cv.create_oval(self.cx - 70, my - 70, self.cx + 70, my + 70, width=4, state="hidden")
        self.place_txt = cv.create_text(self.cx, my - 6, font=("Segoe UI Black", 44), state="hidden")
        self.place_sub = cv.create_text(self.cx, my + 42, font=("Segoe UI", 11, "bold"), state="hidden")

    def set_rule(self, idx, start=None):
        self.name, default, _ = RULES[idx]
        self.start = start or default
        if hasattr(self, "start_var"):
            self.pick.current(idx)
            self.start_var.set(str(self.start))

    def read_start(self):
        try:
            self.start = max(1, min(int(float(self.start_var.get().replace(",", ""))), 10**9))
        except ValueError:
            pass
        self.start_var.set(str(self.start))

    # ---- bind to a new race -------------------------------------------------
    def attach(self, lane):
        if self.lane:
            for b in self.lane.balls + self.lane.removed:
                if b.item:
                    self.cv.delete(b.item)
        for s in self.sparks:
            self.cv.delete(s.item)
        self.lane, self.sparks, self.flash, self.hp_txt, self.drawn_frac = lane, [], 0.0, "", None
        self.cv.itemconfigure(self.panel, fill=PANEL, width=2, outline=blend(PANEL, self.colour, 0.55))
        for item in (self.place_bg, self.place_txt, self.place_sub):
            self.cv.itemconfigure(item, state="hidden")
        for g in range(GATES):
            for item in (self.track_items[g], self.gate_items[g], self.label_items[g], self.hp_items[g]):
                self.cv.itemconfigure(item, state="normal")
            self.cv.itemconfigure(self.gate_items[g], fill=self.colour)
            self.cv.coords(self.gate_items[g], self.x0 + 3, self.gate_y[g], self.x1 - 3, self.gate_y[g] + GATE_H)
            self.cv.itemconfigure(self.hp_items[g], text=short(GATE_HITS[g]))
            self.cv.itemconfigure(self.pips[g], fill=TRACK)
        self.update_text()

    def update_text(self):
        ln = self.lane
        self.cv.itemconfigure(self.count_txt, text=fmt(ln.count) + " balls")
        if ln.done_at is None:
            info = f"gate {ln.gate + 1} of {GATES}  ·  needs {short(GATE_HITS[ln.gate])} hits"
        else:
            info = f"✔ FINISHED in {ln.done_at:.1f}s"
        if len(ln.balls) < ln.count:
            info += f"  ·  showing {len(ln.balls)}"
        self.cv.itemconfigure(self.info_txt, text=info, fill=self.colour if ln.done_at else DIM)

    # ---- race events --------------------------------------------------------
    def on_event(self, kind, g):
        if kind == "tick":
            SFX.play(f"tick{self.i}")
        elif kind == "break":
            for item in (self.track_items[g], self.gate_items[g], self.label_items[g], self.hp_items[g]):
                self.cv.itemconfigure(item, state="hidden")
            self.cv.itemconfigure(self.pips[g], fill=self.colour)
            self.burst(self.gate_y[g])
            self.flash, self.hp_txt, self.drawn_frac = 1.0, "", None
            SFX.play(f"break{min(g, 5)}")
            self.update_text()
        elif kind == "finish":
            SFX.play("finish")
            self.update_text()

    def burst(self, gy):
        for _ in range(16):
            s = Spark()
            s.x = random.uniform(self.x0 + 6, self.x1 - 6)
            s.y = gy + GATE_H / 2
            ang = random.uniform(0, 6.283)
            sp = random.uniform(80, 380)
            s.vx, s.vy = sp * math.cos(ang), sp * math.sin(ang) - 120
            s.life = random.uniform(0.4, 0.9)
            s.item = self.cv.create_rectangle(s.x - 2, s.y - 2, s.x + 2, s.y + 2, fill="#ffffff", outline="")
            self.sparks.append(s)

    # ---- draw once per frame ------------------------------------------------
    def draw(self, dt):
        ln, cv = self.lane, self.cv
        for b in ln.removed:
            if b.item:
                cv.delete(b.item)
        ln.removed.clear()
        for b in ln.balls:
            if b.item is None:
                b.item = cv.create_oval(0, 0, 0, 0, fill=blend(self.colour, "#ffffff", b.shade), outline="")
            cv.coords(b.item, b.x - BALL_R, b.y - BALL_R, b.x + BALL_R, b.y + BALL_R)

        if ln.gate < GATES:
            g = ln.gate
            frac = ln.hp[g] / GATE_HITS[g]
            if frac != self.drawn_frac:
                self.drawn_frac = frac
                gy = self.gate_y[g]
                half = (self.x1 - self.x0 - 6) / 2 * frac      # bar shrinks in from both ends
                cv.coords(self.gate_items[g], self.cx - half, gy, self.cx + half, gy + GATE_H)
                txt = f"{short(ln.hp[g])} / {short(GATE_HITS[g])}"
                if txt != self.hp_txt:                         # only touch text/colour when it changes
                    self.hp_txt = txt
                    cv.itemconfigure(self.hp_items[g], text=txt)
                    cv.itemconfigure(self.gate_items[g], fill=blend("#ffffff", self.colour, 0.3 + 0.7 * frac))

        for s in self.sparks[:]:
            s.life -= dt
            if s.life <= 0:
                cv.delete(s.item)
                self.sparks.remove(s)
                continue
            s.vy += 540 * dt
            s.x += s.vx * dt
            s.y += s.vy * dt
            cv.coords(s.item, s.x - 2, s.y - 2, s.x + 2, s.y + 2)

        if self.flash > 0:
            self.flash = max(0.0, self.flash - dt * 3)
            cv.itemconfigure(self.panel, fill=blend(PANEL, self.colour, self.flash * 0.25))

    def crown(self):
        self.cv.itemconfigure(self.panel, width=4, outline=self.colour)

    def show_place(self, rank, gap):
        medal = MEDALS[rank]
        sub = f"{self.lane.done_at:.2f}s" if rank == 0 else f"+{gap:.2f}s"
        self.cv.itemconfigure(self.place_bg, state="normal", fill=blend(PANEL, medal, 0.18), outline=medal)
        self.cv.itemconfigure(self.place_txt, state="normal", text=PLACES[rank], fill=medal)
        self.cv.itemconfigure(self.place_sub, state="normal", text=sub, fill=medal)
        for item in (self.place_bg, self.place_txt, self.place_sub):
            self.cv.tag_raise(item)


class App:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Ball gates")
        self.root.configure(bg=BG_TOP)
        global SFX
        SFX = Sounds()
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("Gate.TCombobox", fieldbackground=TRACK, background=TRACK, foreground=TEXT,
                        arrowcolor=TEXT, bordercolor=TRACK, lightcolor=TRACK, darkcolor=TRACK)
        style.map("Gate.TCombobox", fieldbackground=[("readonly", TRACK)], foreground=[("readonly", TEXT)],
                  selectbackground=[("readonly", TRACK)], selectforeground=[("readonly", TEXT)])
        style.configure("Gate.TSpinbox", fieldbackground=TRACK, background=TRACK, foreground=TEXT,
                        arrowcolor=TEXT, bordercolor=TRACK, lightcolor=TRACK, darkcolor=TRACK,
                        insertcolor=TEXT)
        self.root.option_add("*TCombobox*Listbox.background", PANEL)
        self.root.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.root.option_add("*TCombobox*Listbox.selectBackground", "#2c3a50")
        self.root.option_add("*TCombobox*Listbox.font", ("Segoe UI", 10))

        self.cv = tk.Canvas(self.root, width=W, height=H, bg=BG_TOP, highlightthickness=0)
        self.cv.pack()
        steps = 48
        for i in range(steps):                                 # background gradient
            y0, y1 = H * i / steps, H * (i + 1) / steps + 1
            self.cv.create_rectangle(0, y0, W, y1, fill=blend(BG_TOP, BG_BOT, i / steps), outline="")

        names = [r[0] for r in RULES]
        self.preset = 0
        self.cols = [Column(self.cv, i, COLOURS[i], names.index(n), st, self.pick, self.start_changed)
                     for i, (n, st) in enumerate(PRESETS[0][1])]
        self.banner_bg = self.cv.create_rectangle(0, 0, 0, 0, fill=PANEL, outline="", state="hidden")
        self.winner_txt = self.cv.create_text(W / 2 - 60, H - 20, fill=DIM, font=("Segoe UI", 10))
        # volume slider, bottom right
        style.configure("Gate.Horizontal.TScale", background=BG_BOT, troughcolor=TRACK, bordercolor=BG_BOT,
                        lightcolor=TEXT, darkcolor=TEXT)
        self.vol_var = tk.DoubleVar(value=SFX.volume * 100)
        self.vol_txt = self.cv.create_text(W - 176, H - 20, anchor="e", fill=DIM, font=("Segoe UI", 8, "bold"))
        vol = ttk.Scale(self.cv, from_=0, to=100, variable=self.vol_var, style="Gate.Horizontal.TScale",
                        command=lambda v: self.volume_changed(float(v)))
        vol.bind("<ButtonRelease-1>", lambda e: self.root.focus_set())   # keep the keys working
        self.cv.create_window(W - 20, H - 20, window=vol, width=150, anchor="e")
        self.volume_changed(self.vol_var.get())
        # video status, bottom left
        self.video_txt = self.cv.create_text(PAD, H - 20, anchor="w", fill=DIM, font=("Segoe UI", 9))
        self.videos = []                                        # [(process, mp4 path)]
        self.root.bind("<space>", lambda e: self.restart())
        self.root.bind("<r>", lambda e: self.restart())
        self.root.bind("<Escape>", lambda e: self.root.destroy())
        self.root.bind("<m>", lambda e: self.toggle_sound())
        self.root.bind("<p>", lambda e: self.next_preset())
        self.root.bind("<v>", lambda e: self.save_video())
        self.root.bind("<Destroy>", lambda e: SFX.close() if e.widget is self.root else None)
        self.restart()
        self.root.mainloop()

    # ---- controls -----------------------------------------------------------
    def volume_changed(self, v):
        self.cv.itemconfigure(self.vol_txt, text=f"VOL {int(v)}")
        if abs(v / 100 - SFX.volume) >= 0.01:
            SFX.set_volume(v / 100)

    def typing(self):
        return isinstance(self.root.focus_get(), ttk.Spinbox)

    def toggle_sound(self):
        SFX.toggle()
        self.last_tenth = None

    def next_preset(self):
        if self.typing():
            return
        self.preset = (self.preset + 1) % len(PRESETS)
        names = [r[0] for r in RULES]
        for c, (n, st) in zip(self.cols, PRESETS[self.preset][1]):
            c.set_rule(names.index(n), st)
        self.restart()

    def start_changed(self, col):
        old = col.start
        col.read_start()
        if col.start != old:
            self.root.focus_set()
            self.restart()

    def pick(self, col, idx):
        col.set_rule(idx)
        self.root.focus_set()   # so Space restarts instead of opening the list
        self.restart()

    def hint(self):
        snd = "on" if SFX.on else "off"
        return f"{PRESETS[self.preset][0]} (P)  ·  Sound {snd} (M)  ·  V = save video  ·  Space = restart  ·  Esc = quit"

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
        missing = [m for m in ("PIL", "imageio_ffmpeg") if importlib.util.find_spec(m) is None]
        if missing:                                            # this Python hasn't got the video packages
            self.cv.itemconfigure(self.video_txt, fill="#ff5c7a",
                                  text=f"✖ Needs: {os.path.basename(sys.executable)} -m pip install pillow imageio-ffmpeg")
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
                self.cv.itemconfigure(self.video_txt, text="✔ Video saved in races folder", fill="#5cf2a4")
            else:
                self.cv.itemconfigure(self.video_txt, text="✖ Video failed: see the _video.log in races\\", fill="#ff5c7a")
        self.videos = still
        if still:
            self.cv.itemconfigure(self.video_txt, text=f"● Saving {len(still)} video{'s' if len(still) > 1 else ''}…",
                                  fill="#ffcf4a")
            self.root.after(500, self.check_videos)

    # ---- race loop ----------------------------------------------------------
    def restart(self):
        for c in self.cols:
            c.read_start()
        self.race = Race([(c.name, c.start) for c in self.cols])
        self.race_path = None
        for c, lane in zip(self.cols, self.race.lanes):
            c.attach(lane)
        self.last, self.acc, self.last_tenth = time.perf_counter(), 0.0, None
        SFX.play("go")
        self.cv.itemconfigure(self.banner_bg, state="hidden")
        self.cv.itemconfigure(self.winner_txt, text=self.hint(), fill=DIM, font=("Segoe UI", 10))
        if not hasattr(self, "running"):
            self.running = True
            self.tick()

    def tick(self):
        now = time.perf_counter()
        frame_dt = min(now - self.last, 0.25)
        self.last = now
        self.acc += frame_dt
        race = self.race
        n = 0
        while self.acc >= DT and n < 6:                        # fixed physics steps: same race as the video
            self.acc -= DT
            n += 1
            for kind, i, g in race.step():
                if kind == "win":
                    self.show_winner(self.cols[i])
                elif kind == "podium":
                    order = race.order()
                    for rank, lane in enumerate(order):
                        self.cols[lane.i].show_place(rank, lane.done_at - order[0].done_at)
                    SFX.play("podium")
                    self.race_file()                           # every finished race is kept
                else:
                    self.cols[i].on_event(kind, g)
        if n == 6:
            self.acc = 0.0                                     # too far behind: slow down rather than spiral
        for c in self.cols:
            c.draw(frame_dt)
        if race.winner is None:
            tenth = int(race.t * 10)
            if tenth != self.last_tenth:
                self.last_tenth = tenth
                self.cv.itemconfigure(self.winner_txt, text=f"{race.t:5.1f}s  ·  " + self.hint())
        self.root.after(max(1, int(1000 / 60 - (time.perf_counter() - now) * 1000)), self.tick)

    def show_winner(self, c):
        c.crown()
        self.cv.itemconfigure(self.winner_txt, fill=c.colour, font=("Segoe UI Semibold", 13),
                              text=f"🏆  {c.name} wins in {c.lane.done_at:.1f}s with {fmt(c.lane.count)} balls  ·  Space = again")
        x0, y0, x1, y1 = self.cv.bbox(self.winner_txt)
        self.cv.coords(self.banner_bg, x0 - 16, y0 - 4, x1 + 16, y1 + 4)
        self.cv.itemconfigure(self.banner_bg, state="normal", outline=c.colour)
        self.cv.tag_raise(self.winner_txt)


if __name__ == "__main__":
    App()
