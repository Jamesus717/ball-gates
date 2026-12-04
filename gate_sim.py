"""The race itself, with no drawing: used by gates.py (live) and gate_video.py (MP4).

Physics runs in fixed 1/60 s steps from a seed, so the same seed, rules and
starting balls always give exactly the same race. That's what lets a race be
saved as a tiny JSON file and turned into a video later.
"""
import math
import random

from gate_rules import RULES

# ---- settings -------------------------------------------------------------
W, H = 1080, 1920    # 9:16, YouTube Shorts size
GATE_HITS = [10, 100, 250, 1000, 25000, 100000]   # hits to break each gate, top to bottom
GATES = len(GATE_HITS)
MAX_VISIBLE = 80     # balls drawn per column (the real count can be huge). Lower = smoother; doesn't change who wins
BALL_R = 7
DT = 1 / 60          # physics step (also the video frame time)
TICK_GAP = 0.15      # bounce sound at most this often per column
# ---------------------------------------------------------------------------

TOP, BOTTOM = 560, 1600   # the columns. Above: title + header cards. Below: left clear for the Shorts captions
PAD = 24
GATE_H = 16
SPAN = (BOTTOM - TOP) / (GATES + 1)   # gap between gates
# Gravity grows with the gate gap so a bounce takes as long as it did in the old 1280x860 layout
# (gap 96.6 px, gravity 900). Same bounce rhythm = same race timings, so presets still finish close.
GRAVITY = 900.0 * SPAN / 96.57
CAP = 10**3000
RULE_BY_NAME = {r[0]: r for r in RULES}


def fmt(n):
    if n < 10**9:
        return f"{n:,}"
    d = str(n)
    return f"{d[0]}.{d[1:3]}e{len(d) - 1}"


def short(n):
    n = int(math.ceil(n))
    for div, s in ((10**9, "B"), (10**6, "M"), (10**3, "k")):
        if n >= div:
            v = n / div
            return f"{v:.1f}{s}".replace(".0" + s, s) if v < 100 else f"{int(v)}{s}"
    return str(n)


def apply_rule(rule, n, k):
    try:
        v = int(rule(n, k))
    except (OverflowError, ValueError, ZeroDivisionError):
        v = CAP
    return max(1, min(v, CAP))


def column_x(i):
    cw = (W - PAD * 5) / 4
    x0 = PAD + i * (cw + PAD)
    return x0, x0 + cw


class Ball:
    __slots__ = ("x", "y", "vx", "vy", "shade", "item")


class Lane:
    """One column: its balls, gates and count."""

    def __init__(self, i, rule_name, start, seed):
        self.i, self.name, self.start, self.seed = i, rule_name, start, seed
        self.rule = RULE_BY_NAME[rule_name][2]
        self.x0, self.x1 = column_x(i)
        self.cx = (self.x0 + self.x1) / 2
        self.gate_y = [TOP + SPAN * (g + 1) for g in range(GATES)]
        self.bounce_v = math.sqrt(2 * GRAVITY * SPAN * 0.85)   # bounce about as high as one gate gap
        self.k = k = SPAN / 96.57                                # old layout -> this one (sideways speeds)
        self.rng = random.Random(f"{seed}-{i}")
        self.count = start
        self.hp = [float(h) for h in GATE_HITS]
        self.gate = 0                      # index of the first closed gate
        self.done_at = None
        self.balls, self.removed = [], []  # removed: balls the renderer should delete
        self.last_tick = -1.0
        r = self.rng
        for _ in range(min(self.count, MAX_VISIBLE)):
            self.add_ball(r.uniform(self.x0 + 10, self.x1 - 10), r.uniform(TOP + 10 * k, TOP + 50 * k),
                          r.uniform(-150, 150) * k, r.uniform(-50, 50) * k)

    def add_ball(self, x, y, vx, vy):
        b = Ball()
        b.x, b.y, b.vx, b.vy = x, y, vx, vy
        b.shade = self.rng.uniform(0, 0.4)
        b.item = None
        self.balls.append(b)

    def step(self, t, events):
        r = self.rng
        floor = self.gate_y[self.gate] if self.gate < GATES else BOTTOM - 1
        lo, hi = self.x0 + BALL_R + 3, self.x1 - BALL_R - 3
        hits = 0
        for b in self.balls:
            b.vy += GRAVITY * DT
            b.x += b.vx * DT
            b.y += b.vy * DT
            if b.x < lo:
                b.x, b.vx = lo, abs(b.vx)
            elif b.x > hi:
                b.x, b.vx = hi, -abs(b.vx)
            if b.y < TOP + BALL_R:
                b.y, b.vy = TOP + BALL_R, abs(b.vy)
            if b.y + BALL_R > floor:
                b.y = floor - BALL_R
                if self.gate < GATES:
                    # keep them bouncing: every landing is a hit on the gate
                    b.vy = -self.bounce_v * r.uniform(0.6, 1.0)
                    b.vx = max(-300 * self.k, min(300 * self.k, b.vx + r.uniform(-120, 120) * self.k))
                    hits += 1
                else:
                    b.vy = -b.vy * 0.45 if abs(b.vy) > 60 else 0
                    b.vx *= 0.9

        if self.gate < GATES and hits:
            if t - self.last_tick >= TICK_GAP:
                self.last_tick = t
                events.append(("tick", self.i, self.gate))
            g = self.gate
            # each drawn ball = its share of the real count. Capped at 10^12 so huge counts don't overflow a float:
            # past that one bounce breaks any gate anyway
            weight = min(self.count, 10**12) / len(self.balls) if self.balls else 1
            self.hp[g] = max(0.0, self.hp[g] - hits * weight)
            if self.hp[g] <= 0:
                self.break_gate(t, events)

    def break_gate(self, t, events):
        g = self.gate
        events.append(("break", self.i, g))
        random.seed(f"{self.seed}-{self.i}-{g}")               # luck rules use random: keep them replayable
        self.count = apply_rule(self.rule, self.count, g + 1)
        target = min(self.count, MAX_VISIBLE)
        r = self.rng
        while len(self.balls) > target:                         # fewer balls: remove some
            self.removed.append(self.balls.pop(r.randrange(len(self.balls))))
        while len(self.balls) < target:                         # more balls: clones burst out
            src = r.choice(self.balls)
            ang = r.uniform(0, math.pi)
            self.add_ball(src.x, src.y, math.cos(ang) * 250 * self.k, math.sin(ang) * 250 * self.k)
        self.gate += 1
        if self.gate == GATES:
            self.done_at = t
            events.append(("finish", self.i, g))


class Race:
    def __init__(self, lanes, seed=None):
        """lanes: [(rule name, starting balls)] x 4."""
        self.seed = seed if seed is not None else random.randrange(10**9)
        self.spec = [(n, int(s)) for n, s in lanes]
        self.lanes = [Lane(i, n, s, self.seed) for i, (n, s) in enumerate(self.spec)]
        self.t = 0.0
        self.steps = 0
        self.placed = False
        self.winner = None

    def step(self):
        self.steps += 1
        self.t = self.steps * DT
        events = []
        for lane in self.lanes:
            lane.step(self.t, events)
            if lane.done_at is not None and self.winner is None:
                self.winner = lane
                events.append(("win", lane.i, 0))
        if not self.placed and all(l.done_at is not None for l in self.lanes):
            self.placed = True
            events.append(("podium", -1, 0))
        return events

    def order(self):
        return sorted(self.lanes, key=lambda l: l.done_at)

    def to_dict(self):
        d = {"seed": self.seed, "lanes": [{"rule": n, "start": s} for n, s in self.spec]}
        if self.placed:
            d["results"] = [{"place": p + 1, "rule": l.name, "time": round(l.done_at, 3)}
                            for p, l in enumerate(self.order())]
        return d

    @classmethod
    def from_dict(cls, d):
        return cls([(l["rule"], l["start"]) for l in d["lanes"]], d["seed"])
