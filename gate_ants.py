"""Ant rules: 1 ball, 2 rules. It walks a grid for thousands of steps, then suddenly builds a road out.

Langton's ant. On a blank cell the ball turns right, on a coloured cell it turns left; it flips the cell
and steps forward. For about 10,000 steps it makes a messy blob, then it starts repeating a 104-step
pattern (a "highway") that marches diagonally until it breaks through the wall. A few coloured cells
sprinkled at the start (seeded) change when the highway comes and which way it goes.
The video speeds up as it goes (steps done by time t = N * (t / T) ** P), so the first steps are one at
a time and the escape lands at the end. Seed + knobs in the JSON replay it exactly. AntsShow draws it.
"""
import math
import random

from PIL import Image, ImageDraw

from gate_draw import blend, fit, font
from gate_fxshow import FxShow
from gate_sim import DT, W

GW, GH, CELL = 66, 70, 14
X0, Y0 = (W - GW * CELL) // 2, 600         # top-left of the grid on screen
DX, DY = (0, 1, 0, -1), (-1, 0, 1, 0)      # up, right, down, left
P = 2.6
LENGTH = (24.0, 30.0)
STEPS = (5500, 17000)                       # escape step range we accept
HOLD = 1.0
ROAD_AT = 0.74                 # share of the video before the road starts
TITLE = "2 RULES"
EXTRA_KEYS = ("theme", "format")
HIGHWAY = 104


def run(knobs, limit=26000):
    """Headless: (escape step or None, highway step or None, wall)."""
    grid = bytearray(GW * GH)
    for x, y in knobs["sprinkle"]:
        grid[y * GW + x] = 1
    x, y, d = knobs["x"], knobs["y"], knobs["dir"]
    hist = []
    highway = None
    for s in range(1, limit + 1):
        i = y * GW + x
        d = (d + 1) % 4 if not grid[i] else (d + 3) % 4
        grid[i] ^= 1
        x, y = x + DX[d], y + DY[d]
        hist.append((x, y))
        if highway is None and s >= 4 * HIGHWAY and s % 8 == 0:
            moves = [(hist[-1 - k * HIGHWAY][0] - hist[-1 - (k + 1) * HIGHWAY][0],
                      hist[-1 - k * HIGHWAY][1] - hist[-1 - (k + 1) * HIGHWAY][1]) for k in range(3)]
            if moves[0] == moves[1] == moves[2] and abs(moves[0][0]) == abs(moves[0][1]) == 2:
                highway = s - 3 * HIGHWAY
        if not (0 <= x < GW and 0 <= y < GH):
            return s, highway, wall_of(x, y)
    return None, highway, None


def wall_of(x, y):
    return "top" if y < 0 else "bottom" if y >= GH else "left" if x < 0 else "right"


class Ants:
    def __init__(self, seed, knobs, extra=None):
        self.seed, self.knobs = seed, dict(knobs)
        self.extra = dict(extra or {})
        k = self.knobs
        self.grid = bytearray(GW * GH)
        for x, y in k["sprinkle"]:
            self.grid[y * GW + x] = 1
        self.x, self.y, self.d = k["x"], k["y"], k["dir"]
        self.N, self.T, self.H = k["steps"], k["length"], k["road"]
        self.count = 0
        self.t, self.steps = 0.0, 0
        self.changed = []                  # [(x, y, on, step)] flipped this frame, for the show
        self.hist = []
        self.highway_at = None
        self.escaped_at, self.placed, self.done_at, self.wall = None, False, None, None
        self.last_tick = -1.0

    def target(self, t):
        """Steps done by time t: speeding up (power curve) until the road starts at ROAD_AT of the video,
        then a steady pace so the road can be watched marching to the wall."""
        th = ROAD_AT * self.T
        if t <= th:
            return int(self.H * (t / th) ** P)
        return min(self.N, self.H + int((self.N - self.H) * (t - th) / (self.T - th)))

    def walk(self):
        i = self.y * GW + self.x
        self.d = (self.d + 1) % 4 if not self.grid[i] else (self.d + 3) % 4
        self.grid[i] ^= 1
        self.changed.append((self.x, self.y, self.grid[i], self.count))
        self.x += DX[self.d]
        self.y += DY[self.d]
        self.count += 1
        self.hist.append((self.x, self.y))

    def step(self):
        self.steps += 1
        self.t = self.steps * DT
        self.changed = []
        events = []
        if self.placed:
            return events
        if self.escaped_at is not None:
            if self.t >= self.escaped_at + HOLD:
                self.placed, self.done_at = True, self.t
                events += [("finish", 0, 0), ("podium", -1, 0)]
            return events
        goal = self.target(self.t)
        slow = goal - self.count <= 2
        while self.count < goal:
            self.walk()
            if slow:
                events.append(("tick", self.grid[(self.y - DY[self.d]) * GW + self.x - DX[self.d]] * 2, 1))
            if self.highway_at is None and self.count >= 4 * HIGHWAY and self.count % 8 == 0:
                h = self.hist
                moves = [(h[-1 - k * HIGHWAY][0] - h[-1 - (k + 1) * HIGHWAY][0],
                          h[-1 - k * HIGHWAY][1] - h[-1 - (k + 1) * HIGHWAY][1]) for k in range(3)]
                if moves[0] == moves[1] == moves[2] and abs(moves[0][0]) == 2 == abs(moves[0][1]):
                    self.highway_at = self.count
                    events += [("lead", 0, 0), ("highway", 0, 0)]
            if not (0 <= self.x < GW and 0 <= self.y < GH):
                self.escaped_at, self.wall = self.t, wall_of(self.x, self.y)
                events += [("break", 0, 5), ("burst", 0, 0)]
                return events
        if not slow and self.t - self.last_tick >= 0.1:
            self.last_tick = self.t
            events.append(("tick", self.count % 4, min(5, int(6 * self.count / self.N))))
        return events

    def to_dict(self):
        d = {"format": "ants", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            d["results"] = {"steps": self.count, "wall": self.wall, "highway": self.highway_at,
                            "time": round(self.done_at, 3)}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def make_knobs(rng):
    x, y = GW // 2 + rng.randrange(-8, 9), GH // 2 + rng.randrange(-8, 9)
    n = 0 if rng.random() < 0.1 else rng.randrange(4, 40)
    sprinkle = sorted({(x + rng.randrange(-7, 8), y + rng.randrange(-7, 8)) for _ in range(n)} - {(x, y)})
    return {"x": x, "y": y, "dir": rng.randrange(4), "sprinkle": [list(p) for p in sprinkle],
            "length": round(rng.uniform(*LENGTH), 2), "hue": round(rng.random(), 3)}


def find_ants(rng, tries=40):
    """(seed, knobs, info): a start whose ball escapes in 5.5k-17k steps after a highway."""
    for _ in range(tries):
        seed, knobs = rng.randrange(10**9), make_knobs(rng)
        esc, hw, wall = run(knobs)
        if esc and hw and STEPS[0] <= esc <= STEPS[1] and esc - hw >= 600:
            knobs["steps"], knobs["road"] = esc, hw
            return seed, knobs, {"steps": esc, "highway": hw, "wall": wall, "sprinkle": len(knobs["sprinkle"]),
                                 "length": knobs["length"]}
    return None


class AntsShow(FxShow):
    TITLE = TITLE
    ARENA = (X0 - 20, Y0 - 20, X0 + GW * CELL + 20, Y0 + GH * CELL + 20)
    HOOK_Y = 700
    COUNT_Y = 1300

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        super().__init__(sim, intro, theme, beeps)
        self.layer = Image.new("RGB", (GW * CELL, GH * CELL), self.th["panel"])
        self.ld = ImageDraw.Draw(self.layer)
        for x, y in sim.knobs["sprinkle"]:
            self.paint(x, y, 1, 0)
        self.trail = []

    def colour(self, step):
        return self.palette(self.race.knobs["hue"] + 0.85 * step / max(1, self.race.N))

    def paint(self, x, y, on, step):
        px, py = x * CELL, y * CELL
        self.ld.rectangle([px, py, px + CELL - 1, py + CELL - 1], fill=self.th["panel"])
        if on:
            self.ld.ellipse([px + 0.5, py + 0.5, px + CELL - 1.5, py + CELL - 1.5], fill=self.colour(step))

    def decorate(self, img):
        th = self.th
        d = ImageDraw.Draw(img)
        x0, y0, x1, y1 = self.ARENA
        d.rounded_rectangle([x0, y0, x1, y1], radius=30, fill=th["panel"], outline=th["track"], width=6)

    def wall_xy(self):
        sim = self.race
        x = min(GW - 0.5, max(-0.5, sim.x)) * CELL + X0 + CELL / 2
        y = min(GH - 0.5, max(-0.5, sim.y)) * CELL + Y0 + CELL / 2
        return x, y

    def on_event(self, kind, i, g):
        th = self.th
        if kind == "highway":
            self.pop("IT BUILDS A ROAD!", W / 2, 1660, th["hook"])
            self.kick(shake=3, punch=0.02)
        elif kind == "break":
            x, y = self.wall_xy()
            self.burst(x, y, n=90, cols=th["colours"] + [th["spark"] or th["hook"]])
            self.pop("ESCAPED!", W / 2, 1660, th["up"])
            self.kick(shake=8, punch=0.04)

    def draw(self, img):
        th, sim = self.th, self.race
        for x, y, on, s in sim.changed:
            if 0 <= x < GW and 0 <= y < GH:
                self.paint(x, y, on, s)
        sim.changed = []
        img.paste(self.layer, (X0, Y0))
        d = ImageDraw.Draw(img)
        if sim.escaped_at is not None:                         # the hole in the wall
            x, y = self.wall_xy()
            d.ellipse([x - 26, y - 26, x + 26, y + 26], fill=th["bg_top"], outline=th["up"], width=5)
        bx = X0 + (sim.x + 0.5) * CELL
        by = Y0 + (sim.y + 0.5) * CELL
        self.trail = (self.trail + [(bx, by)])[-8:]
        if len(self.trail) > 1:
            d.line(self.trail, fill=blend(th["panel"], th["text"], 0.5), width=4)
        if sim.escaped_at is None or self.end is None:
            self.ball(img, bx, by, th["text"] if sim.highway_at is None else th["hook"], 13)

    def header(self, d):
        th, sim = self.th, self.race
        line = "BLANK: TURN RIGHT.  COLOURED: TURN LEFT."
        d.text((W / 2, 310), line, font=fit(d, line, "seguisb.ttf", 44, W - 100), fill=th["hook"], anchor="mm",
               stroke_width=4, stroke_fill=th["ink"])
        self.big(d, W / 2, 425, f"{sim.count:,}", 120, th["text"])
        d.text((W / 2, 520), "STEPS", font=font("segoeuib.ttf", 34), fill=th["dim"], anchor="mm")

    def end_card(self, d, t):
        th, sim = self.th, self.race
        z, hw = self.card(d, t, 1600, 120)
        d.text((W / 2, 1525), "IT BROKE OUT AFTER", font=font("segoeuib.ttf", int(36 * z)), fill=th["dim"], anchor="mm")
        self.big(d, W / 2, 1600, f"{sim.count:,} STEPS", int(96 * z), th["hook"])
        if t > 0.5 and sim.highway_at:
            q = f"Chaos for {sim.highway_at:,} steps, then a road. Did you guess?"
            d.text((W / 2, 1675), q, font=fit(d, q, "segoeuib.ttf", int(32 * z), 2 * hw - 40), fill=th["text"], anchor="mm")

    def hook(self):
        return "1 BALL, 2 RULES. HOW MANY STEPS UNTIL IT ESCAPES?"

    def sub(self):
        return "Blank cell: turn right. Coloured cell: turn left. Flip it, step."
