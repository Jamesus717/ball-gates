"""The race itself, with no drawing: used by gates.py (live) and gate_video.py (MP4).

Physics runs in fixed 1/60 s steps from a seed, so the same seed, rules and
starting balls always give exactly the same race. That's what lets a race be
saved as a tiny JSON file and turned into a video later.
"""
import math
import random

from gate_rules import DUEL_RULES, RULES

# ---- settings -------------------------------------------------------------
W, H = 1080, 1920    # 9:16, YouTube Shorts size
GATE_HITS = [10, 100, 250, 1000, 25000, 100000]   # hits to break each gate, top to bottom
GATES = len(GATE_HITS)
# Gate variations, shared by all 4 columns so the race stays fair. A race saves its gates in its JSON.
#   hits:   hits needed, times the normal number
#   bounce: bounce speed off the gate. Higher bounce = longer in the air = fewer hits = slower
#   width:  share of the column that counts. Balls landing outside the target bounce but do no damage
GATE_TYPES = {
    "normal": {"hits": 1.0, "bounce": 1.0, "width": 1.0},
    "tough":  {"hits": 1.7, "bounce": 1.0, "width": 1.0},
    "weak":   {"hits": 0.5, "bounce": 1.0, "width": 1.0},
    "bouncy": {"hits": 1.0, "bounce": 1.22, "width": 1.0},
    "rapid":  {"hits": 1.0, "bounce": 0.72, "width": 1.0},
    "narrow": {"hits": 1.0, "bounce": 1.0, "width": 0.55},
}
MAX_VISIBLE = 80     # balls drawn per column (the real count can be huge). Lower = smoother; doesn't change who wins
BALL_R = 7
# 1v1 races (2 wide columns, gate_duels.py): bigger balls and more of them on screen
DUEL_BALL_R = 13
DUEL_MAX_VISIBLE = 140
# 1v1v1 races (3 columns): in between
TRIO_BALL_R = 10
TRIO_MAX_VISIBLE = 110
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
EXTRA_KEYS = ("theme", "format", "duel")   # race JSON keys that only change the look (see Race)
RULE_BY_NAME = {r[0]: r for r in RULES + DUEL_RULES}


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


def make_gate(g, kind="normal"):
    """Settings for gate g (0 = top) of a given GATE_TYPES kind."""
    t = GATE_TYPES[kind]
    return {"type": kind, "hits": max(1, round(GATE_HITS[g] * t["hits"])), "bounce": t["bounce"], "width": t["width"]}


NORMAL_GATES = [make_gate(g) for g in range(GATES)]


def random_gates(rng):
    """2 to 4 of the gates below the first one get a special type."""
    kinds = ["normal"] * GATES
    special = [k for k in GATE_TYPES if k != "normal"]
    for g in rng.sample(range(1, GATES), rng.randint(2, 4)):
        kinds[g] = rng.choice(special)
    return [make_gate(g, k) for g, k in enumerate(kinds)]


def column_x(i, n=4):
    """Left and right edge of column i of n."""
    cw = (W - PAD * (n + 1)) / n
    x0 = PAD + i * (cw + PAD)
    return x0, x0 + cw


class Ball:
    __slots__ = ("x", "y", "vx", "vy", "shade", "item", "px", "py", "sq")   # px, py, sq: drawing only


class Lane:
    """One column: its balls, gates and count."""

    def __init__(self, i, rule_name, start, seed, gates=None, n=4):
        """n: columns in the race. 4 = the normal race, 3 = a 1v1v1, 2 = a 1v1 (wider columns, bigger balls)."""
        self.i, self.name, self.start, self.seed = i, rule_name, start, seed
        self.gates = gates or NORMAL_GATES
        self.rule = RULE_BY_NAME[rule_name][2]
        self.r, self.max_visible = ((BALL_R, MAX_VISIBLE) if n > 3 else (TRIO_BALL_R, TRIO_MAX_VISIBLE) if n == 3
                                    else (DUEL_BALL_R, DUEL_MAX_VISIBLE))
        self.x0, self.x1 = column_x(i, n)
        self.cx = (self.x0 + self.x1) / 2
        self.gate_y = [TOP + SPAN * (g + 1) for g in range(GATES)]
        self.bounce_v = math.sqrt(2 * GRAVITY * SPAN * 0.85)   # bounce about as high as one gate gap
        self.k = k = SPAN / 96.57                                # old layout -> this one (sideways speeds)
        self.rng = random.Random(f"{seed}-{i}")
        self.count = start
        self.hp = [float(g["hits"]) for g in self.gates]
        self.gate = 0                      # index of the first closed gate
        self.done_at = None
        self.balls, self.removed = [], []  # removed: balls the renderer should delete
        self.last_tick = -1.0
        r = self.rng
        for _ in range(min(self.count, self.max_visible)):
            self.add_ball(r.uniform(self.x0 + 10, self.x1 - 10), r.uniform(TOP + 10 * k, TOP + 50 * k),
                          r.uniform(-150, 150) * k, r.uniform(-50, 50) * k)

    def add_ball(self, x, y, vx, vy):
        b = Ball()
        b.x, b.y, b.vx, b.vy = x, y, vx, vy
        b.shade = self.rng.uniform(0, 0.4)
        b.item = None
        b.px, b.py, b.sq = x, y, 0.0
        self.balls.append(b)

    def step(self, t, events):
        r = self.rng
        floor = self.gate_y[self.gate] if self.gate < GATES else BOTTOM - 1
        R = self.r
        lo, hi = self.x0 + R + 3, self.x1 - R - 3
        hits = 0
        gate = self.gates[self.gate] if self.gate < GATES else None
        bounce = self.bounce_v * gate["bounce"] if gate else 0.0
        target = (self.x1 - self.x0) / 2 * gate["width"] if gate else 0.0   # hits count this far from the middle
        for b in self.balls:
            b.vy += GRAVITY * DT
            b.x += b.vx * DT
            b.y += b.vy * DT
            if b.x < lo:
                b.x, b.vx = lo, abs(b.vx)
            elif b.x > hi:
                b.x, b.vx = hi, -abs(b.vx)
            if b.y < TOP + R:
                b.y, b.vy = TOP + R, abs(b.vy)
            if b.y + R > floor:
                b.y = floor - R
                if self.gate < GATES:
                    # keep them bouncing: every landing is a hit on the gate
                    b.vy = -bounce * r.uniform(0.6, 1.0)
                    b.vx = max(-300 * self.k, min(300 * self.k, b.vx + r.uniform(-120, 120) * self.k))
                    if gate["width"] >= 1 or abs(b.x - self.cx) <= target:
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

    def progress(self):
        """How far down this column is, in gates (e.g. 2.4 = past gate 2, 40% through gate 3)."""
        if self.gate >= GATES:
            return float(GATES)
        return self.gate + 1 - self.hp[self.gate] / self.gates[self.gate]["hits"]

    def break_gate(self, t, events):
        g = self.gate
        events.append(("break", self.i, g))
        random.seed(f"{self.seed}-{self.i}-{g}")               # luck rules use random: keep them replayable
        self.count = apply_rule(self.rule, self.count, g + 1)
        target = min(self.count, self.max_visible)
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
    def __init__(self, lanes, seed=None, gates=None, scheme=None, extra=None):
        """lanes: [(rule name, starting balls)] x 4 (or x 2 for a 1v1). gates: settings per gate (None = normal
        gates). scheme: the kind of race batch.py picked; extra: other look settings (theme, format, duel title).
        Neither changes the physics: they're only carried along into the JSON for gate_video.py."""
        self.seed = seed if seed is not None else random.randrange(10**9)
        self.spec = [(n, int(s)) for n, s in lanes]
        self.gates = [dict(g) for g in (gates or NORMAL_GATES)]
        self.scheme = scheme
        self.extra = dict(extra or {})
        n = len(self.spec)
        self.lanes = [Lane(i, name, s, self.seed, self.gates, n) for i, (name, s) in enumerate(self.spec)]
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
        d = {"seed": self.seed, "lanes": [{"rule": n, "start": s} for n, s in self.spec],
             "gates": self.gates}
        if self.scheme:
            d["scheme"] = self.scheme
        d.update(self.extra)
        if self.placed:
            d["results"] = [{"place": p + 1, "rule": l.name, "time": round(l.done_at, 3)}
                            for p, l in enumerate(self.order())]
        return d

    @classmethod
    def from_dict(cls, d):
        extra = {k: d[k] for k in EXTRA_KEYS if k in d}
        return cls([(l["rule"], l["start"]) for l in d["lanes"]], d["seed"], d.get("gates"), d.get("scheme"), extra)
