"""Frost race: a crystal grows from the middle one ball at a time. Which wall does it touch first?

Diffusion-limited growth. Balls wander in at random and stick when they touch the crystal (with a
"stickiness" chance), so it grows branching arms. The square has 4 numbered walls; the first arm to touch
one wins. The search keeps seeds where the lead changes and the runner-up arm is a few cells off its
wall at the end: a near miss. Walkers far from the crystal jump in big steps (to the edge of a circle
they can't cross), so a whole crystal takes about a second to grow in pure Python.
Frost grows the whole crystal from seed + knobs when made, so the JSON replays it exactly; step()
reveals it on a slow-fast-slow curve. FrostShow draws it.
"""
import math
import random

from PIL import Image, ImageDraw

from gate_draw import blend, fit, font
from gate_fxshow import FxShow
from gate_sim import DT, W

S, CELL = 119, 8                          # square grid, cells
X0, Y0 = (W - S * CELL) // 2, 620
C = S // 2
LENGTH = (24.0, 30.0)
HOLD = 1.3
TITLE = "FROST RACE"
EXTRA_KEYS = ("theme", "format")
WALLS = ("TOP", "RIGHT", "BOTTOM", "LEFT")
NEAR = 5                                   # runner-up at most this many cells from its wall


def wall_gaps(x, y):
    """Cells between (x, y) and walls 1-4 (top, right, bottom, left)."""
    return (y, S - 1 - x, S - 1 - y, x)


def grow(seed, knobs):
    """[(x, y)] in the order they stuck, ending with the first ball on a wall."""
    rng = random.Random(seed)
    occ = bytearray(S * S)
    order = []
    for x, y in knobs["seeds"]:
        occ[y * S + x] = 1
        order.append((x, y))
    rmax = max(math.hypot(x - C, y - C) for x, y in order) + 1
    stick = knobs["stick"]
    while True:
        a = rng.uniform(0, 2 * math.pi)
        r = rmax + 4
        x, y = int(round(C + r * math.cos(a))), int(round(C + r * math.sin(a)))
        while True:
            d = math.hypot(x - C, y - C)
            if d > 2 * rmax + 30:                                  # lost: start again
                a = rng.uniform(0, 2 * math.pi)
                x, y = int(round(C + r * math.cos(a))), int(round(C + r * math.sin(a)))
                continue
            if d > rmax + 6:                                       # far: jump to the edge of a safe circle
                L = d - rmax - 3
                a = rng.uniform(0, 2 * math.pi)
                x, y = int(round(x + L * math.cos(a))), int(round(y + L * math.sin(a)))
                continue
            if 0 <= x < S and 0 <= y < S:
                i = y * S + x
                near = ((x > 0 and occ[i - 1]) or (x < S - 1 and occ[i + 1]) or (y > 0 and occ[i - S])
                        or (y < S - 1 and occ[i + S]))
                if near and not occ[i] and rng.random() < stick:
                    occ[i] = 1
                    order.append((x, y))
                    rmax = max(rmax, d + 1)
                    if min(wall_gaps(x, y)) == 0:
                        return order
                    break
            m = rng.randrange(4)
            x += (0, 1, 0, -1)[m]
            y += (-1, 0, 1, 0)[m]


def race_of(order):
    """(winner wall 0-3, runner-up gap at the end, lead changes) for a grown crystal."""
    best = [S] * 4
    leader, changes = None, 0
    for x, y in order:
        best = [min(b, g) for b, g in zip(best, wall_gaps(x, y))]
        m = min(best)
        if best.count(m) == 1:
            lead = best.index(m)
            if leader is not None and lead != leader:
                changes += 1
            leader = lead
    win = min(range(4), key=lambda k: best[k])
    second = sorted(best)[1]
    return win, second, changes


class Frost:
    def __init__(self, seed, knobs, extra=None):
        self.seed, self.knobs = seed, dict(knobs)
        self.extra = dict(extra or {})
        self.order = grow(seed, knobs)
        self.N, self.T = len(self.order), knobs["length"]
        self.win = race_of(self.order)[0]
        self.count = len(knobs["seeds"])
        self.best = [S] * 4
        for x, y in self.order[:self.count]:
            self.best = [min(b, g) for b, g in zip(self.best, wall_gaps(x, y))]
        self.leader, self.lead_at = None, -9.0
        self.t, self.steps = 0.0, 0
        self.new = []
        self.touch_at, self.placed, self.done_at = None, False, None
        self.last_tick = -1.0

    def target(self, t):
        u = min(1.0, t / self.T)
        return min(self.N, max(self.count, int(self.N * (3 * u * u - 2 * u ** 3))))

    def step(self):
        self.steps += 1
        self.t = self.steps * DT
        self.new = []
        events = []
        if self.placed:
            return events
        if self.touch_at is not None:
            if self.t >= self.touch_at + HOLD:
                self.placed, self.done_at = True, self.t
                events += [("finish", 0, 0), ("podium", -1, 0)]
            return events
        goal = self.target(self.t) if self.t < self.T else self.N
        while self.count < goal:
            x, y = self.order[self.count]
            self.new.append((x, y, self.count))
            self.count += 1
            self.best = [min(b, g) for b, g in zip(self.best, wall_gaps(x, y))]
        m = min(self.best)
        if self.best.count(m) == 1 and self.best.index(m) != self.leader:
            if self.leader is not None and m > 2 and self.t - self.lead_at >= 1.2:     # (no pop spam, none at the touch)
                events += [("lead", 0, 0), ("leader", self.best.index(m), 0)]
                self.lead_at = self.t
            self.leader = self.best.index(m)
        if self.new and self.t - self.last_tick >= 0.09:
            self.last_tick = self.t
            events.append(("tick", self.count % 4, min(5, int(6 * (S // 2 - m) / (S // 2)))))
        if self.count >= self.N:
            self.touch_at = self.t
            events += [("break", self.win, 5), ("burst", 0, 0)]
        return events

    def to_dict(self):
        d = {"format": "frost", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            d["results"] = {"wall": self.win + 1, "balls": self.N, "gaps": self.best,
                            "time": round(self.done_at, 3)}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def make_knobs(rng):
    n = rng.choice((1, 1, 2, 3))
    seeds = {(C, C)} if n == 1 else {(C + rng.randrange(-9, 10), C + rng.randrange(-9, 10)) for _ in range(n)}
    return {"seeds": [list(p) for p in sorted(seeds)], "stick": round(rng.choice((1.0, rng.uniform(0.35, 0.9))), 3),
            "length": round(rng.uniform(*LENGTH), 2), "hue": round(rng.random(), 3)}


def find_frost(rng, tries=14):
    """(seed, knobs, info): a crystal with a near miss (runner-up within NEAR cells) and a lead change."""
    best = None
    for _ in range(tries):
        seed, knobs = rng.randrange(10**9), make_knobs(rng)
        order = grow(seed, knobs)
        win, second, changes = race_of(order)
        score = (second <= NEAR and changes >= 1, -second, changes)
        if best is None or score > best[0]:
            best = (score, seed, knobs, {"wall": win + 1, "runner_up_gap": second, "lead_changes": changes,
                                         "balls": len(order), "stick": knobs["stick"], "length": knobs["length"]})
        if score[0]:
            break
    return best[1:]


class FrostShow(FxShow):
    TITLE = TITLE
    ARENA = (X0 - 16, Y0 - 16, X0 + S * CELL + 16, Y0 + S * CELL + 16)
    HOOK_Y = 720
    COUNT_Y = 1300

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        super().__init__(sim, intro, theme, beeps)
        self.layer = Image.new("RGB", (S * CELL, S * CELL), self.th["panel"])
        self.ld = ImageDraw.Draw(self.layer)
        self.glow = []                       # [(x, y, colour, age)] newest balls, drawn bright on top
        self.win_flash = None
        for x, y in sim.order[:sim.count]:
            self.paint(x, y, 0)

    def colour(self, n):
        return self.palette(self.race.knobs["hue"] + 0.9 * n / max(1, self.race.N))

    def paint(self, x, y, n):
        px, py = x * CELL + CELL / 2, y * CELL + CELL / 2
        r = CELL * 0.62
        self.ld.ellipse([px - r, py - r, px + r, py + r], fill=self.colour(n))

    def wall_line(self, k):
        x0, y0, x1, y1 = self.ARENA
        return [(x0, y0, x1, y0), (x1, y0, x1, y1), (x0, y1, x1, y1), (x0, y0, x0, y1)][k]

    def badge_xy(self, k):
        x0, y0, x1, y1 = self.ARENA
        return [((x0 + x1) / 2, y0), (x1, (y0 + y1) / 2), ((x0 + x1) / 2, y1), (x0, (y0 + y1) / 2)][k]

    def decorate(self, img):
        th = self.th
        d = ImageDraw.Draw(img)
        d.rectangle(self.ARENA, fill=th["panel"])
        for k in range(4):
            d.line(self.wall_line(k), fill=th["colours"][k], width=8)

    def on_event(self, kind, i, g):
        th = self.th
        if kind == "leader":
            self.pop(f"WALL {i + 1} LEADS!", W / 2, 1700, th["colours"][i])
            self.kick(shake=2, punch=0.012)
        elif kind == "break":
            x, y = self.badge_xy(i)
            self.pops = []
            self.burst(x, y, n=90, cols=[th["colours"][i], th["spark"] or th["hook"]])
            self.pop(f"WALL {i + 1} WINS!", W / 2, 1700, th["colours"][i])
            self.kick(shake=8, punch=0.04)
            self.win_flash = 0.0

    def update_fx(self, dt):
        super().update_fx(dt)
        self.glow = [(x, y, c, a + dt) for x, y, c, a in self.glow if a + dt < 0.45]
        if self.win_flash is not None:
            self.win_flash += dt

    def draw(self, img):
        th, sim = self.th, self.race
        for x, y, n in sim.new:
            self.paint(x, y, n)
            self.glow.append((x, y, self.colour(n), 0.0))
        sim.new = []
        img.paste(self.layer, (X0, Y0))
        d = ImageDraw.Draw(img)
        for x, y, c, a in self.glow[-60:]:
            px, py = X0 + x * CELL + CELL / 2, Y0 + y * CELL + CELL / 2
            r = CELL * (0.62 + 0.9 * (1 - a / 0.45))
            d.ellipse([px - r, py - r, px + r, py + r], fill=blend(c, "#ffffff", 0.6 * (1 - a / 0.45)))
        for k in range(4):                                    # walls glow as an arm gets close
            close = max(0.0, 1 - sim.best[k] / 25)
            if self.win_flash is not None and k == sim.win:
                close = 1.0
            d.line(self.wall_line(k), fill=blend(th["colours"][k], "#ffffff", 0.5 * close), width=int(8 + 10 * close))
        for k in range(4):
            x, y = self.badge_xy(k)
            r = 34 if k != sim.leader else 42
            d.ellipse([x - r, y - r, x + r, y + r], fill=th["colours"][k], outline=th["ink"], width=5)
            d.text((x, y), str(k + 1), font=font("seguibl.ttf", int(r * 1.2)), fill=th["badge_text"], anchor="mm")

    def header(self, d):
        th, sim = self.th, self.race
        line = "BALLS STICK WHERE THEY TOUCH. FIRST WALL HIT WINS"
        d.text((W / 2, 300), line, font=fit(d, line, "seguisb.ttf", 42, W - 100), fill=th["hook"], anchor="mm",
               stroke_width=4, stroke_fill=th["ink"])
        for k in range(4):                                    # how far each arm still is from its wall
            x = W / 2 + (k - 1.5) * 230
            col = th["colours"][k]
            d.rounded_rectangle([x - 100, 360, x + 100, 520], radius=24, fill=th["panel"], outline=col,
                                width=6 if k == sim.leader else 3)
            d.text((x, 395), f"WALL {k + 1}", font=font("segoeuib.ttf", 30), fill=col, anchor="mm")
            self.big(d, x, 465, str(sim.best[k]), 70, th["text"], stroke=4)
        d.text((W / 2, 560), "CELLS TO GO", font=font("segoeuib.ttf", 28), fill=th["dim"], anchor="mm")

    def end_card(self, d, t):
        th, sim = self.th, self.race
        z, hw = self.card(d, t, 1640, 115)
        d.text((W / 2, 1570), f"{sim.N:,} BALLS LATER", font=font("segoeuib.ttf", int(34 * z)), fill=th["dim"], anchor="mm")
        self.big(d, W / 2, 1640, f"WALL {sim.win + 1} WINS!", int(96 * z), th["colours"][sim.win])
        if t > 0.5:
            gaps = sorted((g, k) for k, g in enumerate(sim.best) if k != sim.win)
            g, k = gaps[0]
            q = f"Wall {k + 1} was {g} cell{'s' if g != 1 else ''} away. Did you pick right?"
            d.text((W / 2, 1712), q, font=fit(d, q, "segoeuib.ttf", int(32 * z), 2 * hw - 40), fill=th["text"], anchor="mm")

    def hook(self):
        return "WHICH WALL DOES THE FROST TOUCH FIRST? PICK 1, 2, 3 OR 4"

    def sub(self):
        return "Random balls wander in and stick where they touch"
