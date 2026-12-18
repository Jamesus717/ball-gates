"""Pendulum wave: 14 to 22 balls, each swinging a little faster than the one before. Wait until they line up.

Ball i swings (n0 + i) times in one cycle of T seconds, so they start in one line, drift into snakes and
chaos, form 4, 3 and 2 lines at T/4, T/3, T/2 (and 2T/3, 3T/4), and are back in one line at T.
Closed form (no integration): seed + knobs in the JSON replay it exactly. Each ball ticks as it passes the
middle, pitched by its index, so the wave makes its own music.

Two looks: "rows" (seen from above: one ball per row, swinging left and right) and "spokes" (balls on
spokes round a centre, swinging in and out, which makes spirals). PendWaveShow draws it at 1080x1920.
"""
import math
from math import gcd

from PIL import ImageDraw

from gate_draw import blend, fit, font
from gate_fxshow import FxShow
from gate_sim import DT, W

N_RANGE = (14, 23)
N0_RANGE = (16, 25)            # swings of the slowest ball in one cycle
CYCLE = (24, 32)               # whole seconds
LAYOUTS = ("rows", "spokes")
MAX_TICKS = 3                  # ticks per frame (more just clips)
TRAIL = 6
TITLE = "PENDULUM WAVE"
EXTRA_KEYS = ("theme", "format")
CX, CY = W / 2, 1065           # middle of the arena
ROWS_Y = (640, 1490)
SPOKE_R0, SPOKE_A = 290, 175


def line_moments(T):
    """[(time, lines)]: when the balls stand in k lines (k = 4, 3, 2), in time order."""
    out = [(T * j / k, k) for k in (4, 3, 2) for j in range(1, k) if gcd(j, k) == 1]
    return sorted(out)


class PendWave:
    def __init__(self, seed, knobs, extra=None):
        self.seed, self.knobs = seed, dict(knobs)
        self.extra = dict(extra or {})
        k = self.knobs
        self.n, self.n0, self.T = k["n"], k["n0"], k["T"]
        self.t, self.steps = 0.0, 0
        self.placed, self.done_at = False, None
        self.marks = line_moments(self.T)
        self.lines = 1                      # how many lines the balls stand in right now (shown after a mark)
        self.mark_i = 0

    def pos(self, i, t=None):
        """-1..1: where ball i is in its swing (1 = released side)."""
        t = min(self.T, self.t if t is None else t)          # after the cycle they stay in their line
        return math.cos(2 * math.pi * (self.n0 + i) * t / self.T)

    def swings(self, i, t):
        return math.floor((self.n0 + i) * t / self.T + 0.25)       # +1 each time it crosses the middle going right

    def step(self):
        prev = self.t
        self.steps += 1
        self.t = self.steps * DT
        events = []
        if self.placed:
            return events
        ticks = [i for i in range(self.n) if self.swings(i, self.t) > self.swings(i, prev)]
        for i in ticks[:MAX_TICKS]:
            events.append(("tick", i % 4, i * 6 // self.n))
        while self.mark_i < len(self.marks) and self.t >= self.marks[self.mark_i][0]:
            self.lines = self.marks[self.mark_i][1]
            self.mark_i += 1
            events.append(("lines", self.lines, 0))
            events.append(("crack", 0, 0))
        if self.t >= self.T:
            self.placed, self.done_at, self.lines = True, self.t, 1
            events += [("break", 0, 5), ("burst", 0, 0), ("finish", 0, 0), ("podium", -1, 0)]
        return events

    def to_dict(self):
        d = {"format": "pendwave", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            d["results"] = {"time": round(self.done_at, 3)}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def make_knobs(rng):
    return {"n": rng.randrange(*N_RANGE), "n0": rng.randrange(*N0_RANGE), "T": rng.randrange(CYCLE[0], CYCLE[1] + 1),
            "amp": round(rng.uniform(0.82, 1.0), 3), "layout": rng.choice(LAYOUTS), "spin": rng.choice((-1, 1)),
            "hue": round(rng.random(), 3)}


def find_pendwave(rng):
    """(seed, knobs, info). Every knob set works (closed form), so no search."""
    seed, knobs = rng.randrange(10**9), make_knobs(rng)
    return seed, knobs, {"balls": knobs["n"], "cycle": knobs["T"], "layout": knobs["layout"],
                         "swings": [knobs["n0"], knobs["n0"] + knobs["n"] - 1], "length": knobs["T"]}


class PendWaveShow(FxShow):
    TITLE = TITLE
    ARENA = (70, 580, W - 70, 1560)
    HOOK_Y = 700
    COUNT_Y = 1300

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        super().__init__(sim, intro, theme, beeps)
        n = sim.n
        self.cols = [self.palette(sim.knobs["hue"] + i / n) for i in range(n)]
        self.r = 20 if sim.knobs["layout"] == "rows" else 17

    def xy(self, i, t=None):
        sim, k = self.race, self.race.knobs
        p = sim.pos(i, t) * k["amp"]
        if k["layout"] == "rows":
            y = ROWS_Y[0] + (ROWS_Y[1] - ROWS_Y[0]) * i / (sim.n - 1)
            return CX + 400 * p, y
        a = k["spin"] * 2 * math.pi * i / sim.n - math.pi / 2
        r = SPOKE_R0 + SPOKE_A * p
        return CX + r * math.cos(a), CY + r * math.sin(a)

    def decorate(self, img):
        th, sim, k = self.th, self.race, self.race.knobs
        d = ImageDraw.Draw(img)
        x0, y0, x1, y1 = self.ARENA
        d.rounded_rectangle([x0, y0, x1, y1], radius=60, fill=th["panel"], outline=th["track"], width=4)
        if k["layout"] == "rows":
            d.line([CX, ROWS_Y[0] - 30, CX, ROWS_Y[1] + 30], fill=th["track"], width=3)
            for i in range(sim.n):
                y = ROWS_Y[0] + (ROWS_Y[1] - ROWS_Y[0]) * i / (sim.n - 1)
                d.line([CX - 400 * k["amp"], y, CX + 400 * k["amp"], y], fill=blend(th["panel"], th["track"], 0.8), width=2)
        else:
            for rr in (SPOKE_R0 - SPOKE_A * k["amp"], SPOKE_R0, SPOKE_R0 + SPOKE_A * k["amp"]):
                d.ellipse([CX - rr, CY - rr, CX + rr, CY + rr], outline=th["track"], width=2)
            for i in range(sim.n):
                a = k["spin"] * 2 * math.pi * i / sim.n - math.pi / 2
                ri, ro = SPOKE_R0 - SPOKE_A * k["amp"], SPOKE_R0 + SPOKE_A * k["amp"]
                d.line([CX + ri * math.cos(a), CY + ri * math.sin(a), CX + ro * math.cos(a), CY + ro * math.sin(a)],
                       fill=blend(th["panel"], th["track"], 0.8), width=2)
            d.ellipse([CX - 12, CY - 12, CX + 12, CY + 12], fill=th["track"])

    def on_event(self, kind, i, g):
        th = self.th
        if kind == "lines":
            self.pop(f"{i} LINES!", W / 2, 1650, th["hook"])
            self.kick(shake=3, punch=0.015)
        elif kind == "break":
            self.burst(CX, CY, n=80, cols=self.cols[::2] + [th["spark"] or th["hook"]])
            self.pop("ALL IN LINE!", W / 2, 1650, th["up"])
            self.kick(shake=7, punch=0.035)

    def draw(self, img):
        th, sim = self.th, self.race
        d = ImageDraw.Draw(img)
        t = sim.t
        if self.f > self.intro_frames:
            for j in range(TRAIL, 0, -1):                      # short fading trail behind each ball
                tt = max(0.0, t - j * 2 * DT)
                k = 1 - j / (TRAIL + 1)
                rr = self.r * (0.35 + 0.45 * k)
                for i in range(sim.n):
                    x, y = self.xy(i, tt)
                    d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=blend(th["panel"], self.cols[i], 0.45 * k))
        pts = [self.xy(i) for i in range(sim.n)]
        if sim.knobs["layout"] == "spokes":
            d.line(pts + [pts[0]], fill=blend(th["panel"], th["text"], 0.25), width=2)
        else:
            d.line(pts, fill=blend(th["panel"], th["text"], 0.25), width=2)
        for i, (x, y) in enumerate(pts):
            self.ball(img, x, y, self.cols[i], self.r)

    def header(self, d):
        th, sim = self.th, self.race
        if sim.placed:
            line, col, big = "BACK IN LINE!", th["up"], f"{sim.T} s"
        else:
            line, col = "BACK IN LINE IN", th["hook"]
            big = f"{max(0.0, sim.T - sim.t):.1f} s"
        d.text((W / 2, 310), line, font=font("seguisb.ttf", 48), fill=col, anchor="mm", stroke_width=4,
               stroke_fill=th["ink"])
        self.big(d, W / 2, 420, big, 120, th["text"])
        x0, x1, y = W / 2 - 300, W / 2 + 300, 520
        p = min(1.0, sim.t / sim.T)
        d.rounded_rectangle([x0, y - 9, x1, y + 9], radius=9, fill=th["track"])
        d.rounded_rectangle([x0, y - 9, x0 + max(18, (x1 - x0) * p), y + 9], radius=9, fill=th["up"])
        for tm, k in sim.marks:
            x = x0 + (x1 - x0) * tm / sim.T
            d.text((x, y + 30), str(k), font=font("segoeuib.ttf", 24), fill=th["dim"], anchor="mm")

    def end_card(self, d, t):
        th, sim = self.th, self.race
        z, hw = self.card(d, t, 1600, 125)
        d.text((W / 2, 1522), "BACK IN ONE LINE AFTER", font=font("segoeuib.ttf", int(36 * z)), fill=th["dim"], anchor="mm")
        self.big(d, W / 2, 1600, f"{sim.T} SECONDS", int(96 * z), th["hook"])
        if t > 0.5:
            q = f"Ball 1 swung {sim.n0} times, ball {sim.n} swung {sim.n0 + sim.n - 1} times"
            d.text((W / 2, 1678), q, font=fit(d, q, "segoeuib.ttf", int(32 * z), 2 * hw - 40), fill=th["text"], anchor="mm")

    def hook(self):
        return f"{self.race.n} BALLS, {self.race.n} SPEEDS. WAIT UNTIL THEY LINE UP AGAIN"

    def sub(self):
        return "Each ball swings once more per cycle than the one before"
