"""Galton board: hundreds of balls bounce down 12 rows of pegs into 9 bins. Which bin gets the most?

Each ball goes left or right at every peg (a seeded coin with bias p); balls come from one or two funnels,
so the middle bin doesn't always win. The search (find_galton) only keeps boards where the race between
bins is close: the winner by 1 to 4 balls and a lead change late on. At the end the expected curve
(the binomial mix the coins make) is drawn over the bins.

Galton (the simulation) has no drawing: everything comes from the seed and the knobs in the JSON, so a
re-render is identical. GaltonShow draws it at 1080x1920. formats/galton.py makes one.
"""
import math
import random

from PIL import ImageDraw

from gate_draw import blend, font
from gate_fxshow import FxShow
from gate_sim import DT, W

BINS, ROWS = 9, 12
S = 108                                  # peg spacing (one bin wide)
X0 = (W - BINS * S) / 2                  # board's left edge
PEG_Y0, DY = 650, 44                     # first peg row, row spacing
BIN_TOP, FLOOR = PEG_Y0 + ROWS * DY + 20, 1770
BALL_R, PEG_R = 9, 6
PER_LAYER = 5                            # balls side by side in a bin
LAYER = 19                               # px per layer
CAP = int((FLOOR - BIN_TOP) / LAYER) * PER_LAYER
DROP, HOP, FALL = 0.22, 0.11, 0.38       # seconds: funnel -> first peg, peg -> peg, last peg -> bin
FUNNELS = [(9,), (9,), (7,), (11,), (5, 13), (7, 13), (5, 11), (3, 13)]   # half-spacing columns (odd)
N_RANGE = (380, 620)
SPAWN_RANGE = (15.0, 24.0)               # seconds the balls keep coming
TICK_GAP = 0.05
TITLE = "WHICH BIN WINS?"
EXTRA_KEYS = ("theme", "format")


def ux(u):
    return X0 + u * S / 2


def peg_y(r):
    return PEG_Y0 + r * DY


def path(rng, u0, p):
    """The u (half-spacing column) at each peg row, then the bin. Walls bounce a ball back in."""
    us, u = [u0], u0
    for _ in range(ROWS):
        u += 1 if rng.random() < p else -1
        if u < 1:
            u = 2
        elif u > 2 * BINS - 1:
            u = 2 * BINS - 2
        us.append(u)
    return us, (us[-1] - 1) // 2


class Galton:
    def __init__(self, seed, knobs, extra=None):
        self.seed, self.knobs = seed, dict(knobs)
        self.extra = dict(extra or {})
        k = self.knobs
        rng = random.Random(seed)
        n, funnels = k["n"], k["funnels"]
        gap = k["spawn"] / n
        self.balls = []                  # (spawn time, [u per row], bin, slot in bin)
        filled = [0] * BINS
        for i in range(n):
            us, b = path(rng, funnels[i % len(funnels)], k["p"])
            self.balls.append((i * gap, us, b, filled[b]))
            filled[b] += 1
        self.flight = DROP + (ROWS - 1) * HOP + FALL
        self.counts = [0] * BINS
        self.leader, self.lead_changes = None, 0
        self.landed = 0                  # balls 0..landed-1 are in their bins (they land in spawn order)
        self.t, self.steps = 0.0, 0
        self.last_tick = -1.0
        self.placed, self.done_at, self.podium_at = False, None, None
        self.hits = []                   # (row, u) of pegs hit this step (drawing: they flash)

    def winner(self):
        best = max(self.counts)
        return self.counts.index(best)

    def margin(self):
        top = sorted(self.counts, reverse=True)
        return top[0] - top[1]

    def step(self):
        self.steps += 1
        before, self.t = self.t, self.steps * DT
        events, self.hits = [], []
        if self.podium_at is not None:
            if self.t >= self.podium_at and not self.placed:
                self.placed = True
                events.append(("podium", self.winner(), 0))
            return events
        n = len(self.balls)
        lo = self.landed
        while lo < n and self.balls[lo][0] + self.flight <= self.t:   # landings
            b = self.balls[lo][2]
            self.counts[b] += 1
            lo += 1
            top = max(self.counts)
            if self.counts[b] == top and self.counts.count(top) == 1 and b != self.leader:
                if self.leader is not None:
                    self.lead_changes += 1
                    events.append(("lead", b, 0))
                self.leader = b
        self.landed = lo
        for i in range(lo, n):                                        # peg hits
            t0 = self.balls[i][0]
            if t0 > self.t:
                break
            for r in range(ROWS):
                th = t0 + DROP + r * HOP
                if before < th <= self.t:
                    self.hits.append((r, self.balls[i][1][r]))
        if self.hits and self.t - self.last_tick >= TICK_GAP:
            self.last_tick = self.t
            r, u = self.hits[0]
            events.append(("tick", u % 4, min(5, r * 6 // ROWS)))
        if self.landed == n:
            self.done_at, self.podium_at = self.t, self.t + 0.9
            events.append(("finish", 0, 0))
        return events

    def ball_xy(self, i):
        """Where ball i is now (screen px), or None if it isn't in the air or in a bin yet."""
        t0, us, b, slot = self.balls[i]
        a = self.t - t0
        if a < 0:
            return None
        if a < DROP:                                                  # out of the funnel to the first peg
            e = a / DROP
            return ux(us[0]), peg_y(0) - 90 + (90 - BALL_R - PEG_R) * e * e
        a -= DROP
        r = int(a / HOP)
        if r < ROWS - 1:                                              # hop peg r -> peg r+1
            e = a / HOP - r
            y0, y1 = peg_y(r) - BALL_R - PEG_R, peg_y(r + 1) - BALL_R - PEG_R
            return ux(us[r]) + (ux(us[r + 1]) - ux(us[r])) * e, y0 + (y1 - y0) * e * e - 60 * e * (1 - e)
        e = min(1.0, (a - (ROWS - 1) * HOP) / FALL)                   # last peg -> its slot in the bin
        sx, sy = self.slot_xy(b, slot)
        x0, y0 = ux(us[ROWS - 1]), peg_y(ROWS - 1) - BALL_R - PEG_R
        return x0 + (sx - x0) * min(1.0, e * 2.2), y0 + (sy - y0) * e * e - 40 * e * (1 - e)

    @staticmethod
    def slot_xy(b, slot):
        layer, k = divmod(slot, PER_LAYER)
        x = X0 + b * S + (S - PER_LAYER * LAYER) / 2 + LAYER / 2 + k * LAYER + (LAYER / 4 if layer % 2 else -LAYER / 4)
        return x, FLOOR - BALL_R - 1 - layer * (LAYER - 1.5)

    def expected(self):
        """Expected share of balls in each bin (exact: walks every left/right with its chance)."""
        k, out = self.knobs, [0.0] * BINS
        for u0 in k["funnels"]:
            dist = {u0: 1.0}
            for _ in range(ROWS):
                nxt = {}
                for u, q in dist.items():
                    for du, w in ((1, k["p"]), (-1, 1 - k["p"])):
                        v = u + du
                        v = 2 if v < 1 else (2 * BINS - 2 if v > 2 * BINS - 1 else v)
                        nxt[v] = nxt.get(v, 0.0) + q * w
                dist = nxt
            for u, q in dist.items():
                out[(u - 1) // 2] += q / len(k["funnels"])
        return out

    def to_dict(self):
        d = {"format": "galton", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            d["results"] = {"winner": self.winner() + 1, "counts": self.counts, "margin": self.margin(),
                            "lead_changes": self.lead_changes, "time": round(self.done_at, 3)}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def make_knobs(rng):
    funnels = rng.choice(FUNNELS)
    p = 0.5 if len(funnels) == 2 and rng.random() < 0.5 else round(rng.uniform(0.38, 0.62), 3)
    return {"n": rng.randrange(*N_RANGE), "funnels": list(funnels), "p": p,
            "spawn": round(rng.uniform(*SPAWN_RANGE), 2)}


def judge(seed, knobs):
    """(winner, margin, late lead changes, biggest bin) without running the clock."""
    sim = Galton(seed, knobs)
    counts, leader, late = [0] * BINS, None, 0
    n = len(sim.balls)
    for i, (_, _, b, _) in enumerate(sim.balls):
        counts[b] += 1
        top = max(counts)
        if counts[b] == top and counts.count(top) == 1 and b != leader:
            if leader is not None and i > 0.6 * n:
                late += 1
            leader = b
    top = sorted(counts, reverse=True)
    return counts.index(top[0]), top[0] - top[1], late, top[0]


def find_galton(rng, tries=400):
    """(seed, knobs, info): a board whose winner is close (1 to 4 balls) with a lead change late on."""
    for _ in range(tries):
        seed, knobs = rng.randrange(10**9), make_knobs(rng)
        win, margin, late, top = judge(seed, knobs)
        if top <= CAP and 1 <= margin <= 4 and late >= 1:
            return seed, knobs, {"balls": knobs["n"], "winner": win + 1, "margin": margin,
                                 "funnels": len(knobs["funnels"]), "length": round(knobs["spawn"] + 1.5, 2)}
    return None


class GaltonShow(FxShow):
    TITLE = TITLE
    ARENA = (X0, PEG_Y0 - 120, X0 + BINS * S, FLOOR)
    HOOK_Y = 760
    COUNT_Y = 1330

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        self.lit = {}                                                  # (row, u) -> glow left
        self.lead_t = 9.0
        super().__init__(sim, intro, theme, beeps)
        self.bin_cols = [self.palette(b / BINS) for b in range(BINS)]

    def decorate(self, img):
        th, sim = self.th, self.race
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([X0 - 14, PEG_Y0 - 70, X0 + BINS * S + 14, FLOOR + 12], radius=24, fill=th["panel"])
        for u0 in set(sim.knobs["funnels"]):                          # funnels
            x = ux(u0)
            d.polygon([(x - 60, PEG_Y0 - 135), (x + 60, PEG_Y0 - 135), (x + 16, PEG_Y0 - 92), (x - 16, PEG_Y0 - 92)],
                      fill=blend(th["panel"], th["hook"], 0.7))
        peg = blend(th["panel"], th["text"], 0.45)
        for r in range(ROWS):
            for u in range(1, 2 * BINS):
                if (u - sim.knobs["funnels"][0] - r) % 2 == 0:
                    x, y = ux(u), peg_y(r)
                    d.ellipse([x - PEG_R, y - PEG_R, x + PEG_R, y + PEG_R], fill=peg)
        wall = blend(th["panel"], th["text"], 0.3)
        for b in range(BINS + 1):
            x = X0 + b * S
            d.rounded_rectangle([x - 3, BIN_TOP, x + 3, FLOOR + 4], radius=3, fill=wall)
        d.rounded_rectangle([X0 - 6, FLOOR + 2, X0 + BINS * S + 6, FLOOR + 10], radius=4, fill=wall)
        for b in range(BINS):
            x = X0 + b * S + S / 2
            col = self.palette(b / BINS)
            d.ellipse([x - 24, BIN_TOP - 2, x + 24, BIN_TOP + 46], fill=col)
            d.text((x, BIN_TOP + 22), str(b + 1), font=font("seguibl.ttf", 34), fill=th["badge_text"], anchor="mm")

    def on_event(self, kind, i, g):
        th = self.th
        if kind == "lead":
            self.lead_t = 0.0
            x = X0 + i * S + S / 2
            self.pop(f"BIN {i + 1} LEADS!", W / 2, PEG_Y0 + 140, th["hook"])
            self.burst(x, BIN_TOP + 22, n=24, cols=[self.bin_cols[i], th["spark"]], speed=(150, 450))
            self.kick(shake=2, punch=0.012)
        elif kind == "finish":
            self.pop("LAST BALL IN!", W / 2, PEG_Y0 + 140, th["up"])
        elif kind == "podium":
            x, y = Galton.slot_xy(i, max(0, self.race.counts[i] - 1))
            self.burst(x, y, n=60, cols=[self.bin_cols[i], th["spark"], th["hook"]])
            self.kick(shake=6, punch=0.03)

    def update_fx(self, dt):
        super().update_fx(dt)
        self.lead_t += dt
        for key in list(self.lit):
            self.lit[key] -= dt
            if self.lit[key] <= 0:
                del self.lit[key]
        for key in self.race.hits:
            self.lit[key] = 0.25

    def draw(self, img):
        th, sim = self.th, self.race
        d = ImageDraw.Draw(img)
        for (r, u), left in self.lit.items():
            x, y = ux(u), peg_y(r)
            rr = PEG_R + 4 * left / 0.25
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=blend(th["panel"], th["flash"], 0.4 + 2.4 * left))
        if sim.leader is not None:                                     # leading bin glows
            x = X0 + sim.leader * S
            k = 0.25 + 0.2 * math.sin(self.clock * 8) + 0.4 * max(0.0, 1 - self.lead_t / 0.6)
            d.rectangle([x + 4, BIN_TOP + 50, x + S - 4, FLOOR], fill=blend(th["panel"], self.bin_cols[sim.leader], 0.25 * k))
        for i in range(sim.landed):
            b, slot = sim.balls[i][2], sim.balls[i][3]
            self.ball(img, *Galton.slot_xy(b, slot), self.bin_cols[b], BALL_R)
        for i in range(sim.landed, len(sim.balls)):
            xy = sim.ball_xy(i)
            if xy is None:
                break
            self.ball(img, *xy, self.bin_cols[sim.balls[i][2]], BALL_R)
        if sim.placed or sim.podium_at is not None:
            self.curve(d)

    def curve(self, d):
        """The expected bell (or two-hump) curve, scaled to the balls, drawn over the bins."""
        sim, th = self.race, self.th
        exp = sim.expected()
        n = len(sim.balls)
        pts = []
        for j in range(0, BINS * 12 + 1):
            fb = j / 12 - 0.5
            i0 = max(0, min(BINS - 1, math.floor(fb)))
            i1 = max(0, min(BINS - 1, i0 + 1))
            e = fb - math.floor(fb)
            e = e * e * (3 - 2 * e)
            v = exp[i0] + (exp[i1] - exp[i0]) * e if 0 <= fb <= BINS - 1 else exp[0 if fb < 0 else BINS - 1]
            layers = v * n / PER_LAYER
            pts.append((X0 + (fb + 0.5) * S, FLOOR - BALL_R - layers * (LAYER - 1.5) - 6))
        d.line(pts, fill=th["ink"], width=12, joint="curve")
        d.line(pts, fill=th["hook"], width=6, joint="curve")

    def header(self, d):
        th, sim = self.th, self.race
        left = len(sim.balls) - sim.landed
        if sim.leader is None:
            line, big = "BALLS DROPPING", f"{left}"
        else:
            line, big = f"BIN {sim.leader + 1} LEADS", f"{sim.counts[sim.leader]}"
        d.text((W / 2, 300), line, font=font("seguisb.ttf", 46), fill=th["hook"], anchor="mm", stroke_width=4,
               stroke_fill=th["ink"])
        self.big(d, W / 2, 395, big, 110, self.bin_cols[sim.leader] if sim.leader is not None else th["text"])
        d.text((W / 2, 470), f"{left} BALLS LEFT" if left else "ALL BALLS IN", font=font("segoeuib.ttf", 34),
               fill=th["dim"], anchor="mm")

    def end_card(self, d, t):
        th, sim = self.th, self.race
        w = sim.winner()
        z, hw = self.card(d, t, 960, 190)
        d.text((W / 2, 830), "THE WINNER", font=font("segoeuib.ttf", int(40 * z)), fill=th["dim"], anchor="mm")
        self.big(d, W / 2, 935, f"BIN {w + 1}", int(130 * z), self.bin_cols[w])
        m = sim.margin()
        d.text((W / 2, 1045), f"{sim.counts[w]} balls, by just {m}" if m <= 2 else f"{sim.counts[w]} balls, by {m}",
               font=font("segoeuib.ttf", int(44 * z)), fill=th["text"], anchor="mm")

    def hook(self):
        return f"WHICH BIN GETS THE MOST? PICK 1 TO {BINS}!"

    def sub(self):
        sim = self.race
        two = len(sim.knobs["funnels"]) == 2
        return f"{len(sim.balls)} balls, {ROWS} rows of pegs" + (", 2 funnels" if two else "")
