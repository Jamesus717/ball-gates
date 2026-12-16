"""Chaos fan: 100+ double pendulums let go from (almost) the same spot. When do they split?

The start angles differ by a tiny step (about a millionth of a degree each), so for a while they swing
as one. Chaos grows the gap until, all at once, the one pendulum bursts into a rainbow fan.

Physics: the standard double pendulum (equal masses, lengths in metres, g = 9.81), RK4 with 8 sub-steps
per frame. Chaos (the simulation) has no drawing: seed + knobs in the JSON replay it exactly.
find_chaos only keeps starts that split between 7 and 16 s (it runs just the two outermost pendulums).
ChaosShow draws it at 1080x1920.
"""
import math
import random

from PIL import ImageDraw

from gate_draw import blend, fit, font
from gate_fxshow import FxShow
from gate_sim import DT, W

PX, PY = W / 2, 980                     # pivot on screen
SCALE = 215                             # px per metre
SUB = 8
G = 9.81
N_RANGE = (90, 150)
SPLIT_PX = 60                           # outer tips this far apart = split
SPLIT_RANGE = (7.0, 16.0)
AFTER = (6.0, 8.0)                      # seconds of fan after the split
BALL_R = 11
TICK_GAP = 0.12
TITLE = "CHAOS PENDULUMS"
EXTRA_KEYS = ("theme", "format")


def deriv(a1, a2, w1, w2, l1, l2):
    d = a1 - a2
    den = 3 - math.cos(2 * d)                                          # 2*m1 + m2 - m2*cos(2d) with m = 1
    s, c = math.sin(d), math.cos(d)
    dw1 = (-3 * G * math.sin(a1) - G * math.sin(a1 - 2 * a2) - 2 * s * (w2 * w2 * l2 + w1 * w1 * l1 * c)) / (l1 * den)
    dw2 = 2 * s * (w1 * w1 * l1 * 2 + 2 * G * math.cos(a1) + w2 * w2 * l2 * c) / (l2 * den)
    return w1, w2, dw1, dw2


def rk4(st, l1, l2, h):
    a1, a2, w1, w2 = st
    k1 = deriv(a1, a2, w1, w2, l1, l2)
    k2 = deriv(a1 + h / 2 * k1[0], a2 + h / 2 * k1[1], w1 + h / 2 * k1[2], w2 + h / 2 * k1[3], l1, l2)
    k3 = deriv(a1 + h / 2 * k2[0], a2 + h / 2 * k2[1], w1 + h / 2 * k2[2], w2 + h / 2 * k2[3], l1, l2)
    k4 = deriv(a1 + h * k3[0], a2 + h * k3[1], w1 + h * k3[2], w2 + h * k3[3], l1, l2)
    return [a1 + h / 6 * (k1[0] + 2 * k2[0] + 2 * k3[0] + k4[0]), a2 + h / 6 * (k1[1] + 2 * k2[1] + 2 * k3[1] + k4[1]),
            w1 + h / 6 * (k1[2] + 2 * k2[2] + 2 * k3[2] + k4[2]), w2 + h / 6 * (k1[3] + 2 * k2[3] + 2 * k3[3] + k4[3])]


def tip(st, l1, l2):
    """(elbow x, elbow y, tip x, tip y) on screen."""
    ex, ey = PX + SCALE * l1 * math.sin(st[0]), PY + SCALE * l1 * math.cos(st[0])
    return ex, ey, ex + SCALE * l2 * math.sin(st[1]), ey + SCALE * l2 * math.cos(st[1])


class Chaos:
    def __init__(self, seed, knobs, extra=None, only=None):
        self.seed, self.knobs = seed, dict(knobs)
        self.extra = dict(extra or {})
        k = self.knobs
        self.l1, self.l2 = k["l1"], k["l2"]
        idx = only if only is not None else range(k["n"])
        a1, a2 = math.radians(k["a1"]), math.radians(k["a2"])
        self.ids = list(idx)
        self.states = [[a1, a2 + math.radians(k["eps"]) * i, 0.0, 0.0] for i in self.ids]
        self.t, self.steps = 0.0, 0
        self.split_at, self.placed, self.done_at = None, False, None
        self.last_tick, self.last_side = -1.0, None
        self.end_at = None

    def tips(self):
        return [tip(s, self.l1, self.l2) for s in self.states]

    def gap(self):
        """px between the outermost two tips (the first and last pendulum)."""
        a, b = tip(self.states[0], self.l1, self.l2), tip(self.states[-1], self.l1, self.l2)
        return math.hypot(a[2] - b[2], a[3] - b[3])

    def spread(self):
        """0 = one pendulum, 1 = fully fanned out (mean tip distance from the middle pendulum's)."""
        ts = self.tips()
        mx, my = ts[len(ts) // 2][2], ts[len(ts) // 2][3]
        return min(1.0, sum(math.hypot(x - mx, y - my) for _, _, x, y in ts) / len(ts) / (SCALE * 1.2))

    def step(self):
        self.steps += 1
        self.t = self.steps * DT
        events = []
        if self.placed:
            return events
        h = DT / SUB
        l1, l2 = self.l1, self.l2
        for j, st in enumerate(self.states):
            for _ in range(SUB):
                st = rk4(st, l1, l2, h)
            self.states[j] = st
        side = math.sin(self.states[0][1]) > 0                         # first pendulum's lower arm crosses the middle
        if side != self.last_side and self.last_side is not None and self.t - self.last_tick >= TICK_GAP:
            self.last_tick = self.t
            g = 0 if self.split_at is None else min(5, 1 + int((self.t - self.split_at) / 1.5))
            events.append(("tick", int(self.t * 3) % 4, g))
        self.last_side = side
        if self.split_at is None and self.gap() >= SPLIT_PX:
            self.split_at = self.t
            self.end_at = self.t + self.knobs["after"]
            events += [("break", 0, 5), ("burst", 0, 0), ("vs", 0, 0)]
        if self.end_at is not None and self.t >= self.end_at:
            self.placed, self.done_at = True, self.t
            events += [("finish", 0, 0), ("podium", -1, 0)]
        return events

    def to_dict(self):
        d = {"format": "chaos", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            d["results"] = {"split": round(self.split_at, 3), "time": round(self.done_at, 3)}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def make_knobs(rng):
    n = rng.randrange(*N_RANGE)
    return {"n": n, "a1": round(rng.uniform(100, 165) * rng.choice((-1, 1)), 3), "a2": round(rng.uniform(60, 180), 3),
            "l1": round(rng.uniform(0.95, 1.15), 3), "l2": round(rng.uniform(0.85, 1.1), 3),
            "eps": float(f"{10 ** rng.uniform(-8.5, -6) / n:.3g}"), "after": round(rng.uniform(*AFTER), 2)}


def split_time(knobs, cap):
    """When the outermost two pendulums split (s), or None before cap. Only runs those two."""
    sim = Chaos(0, knobs, only=[0, knobs["n"] - 1])
    while sim.t < cap:
        sim.step()
        if sim.split_at is not None:
            return sim.split_at
    return None


def find_chaos(rng, tries=60):
    """(seed, knobs, info): a start whose pendulums split 7 to 16 s in."""
    for _ in range(tries):
        seed, knobs = rng.randrange(10**9), make_knobs(rng)
        s = split_time(knobs, SPLIT_RANGE[1])
        if s is not None and s >= SPLIT_RANGE[0]:
            return seed, knobs, {"pendulums": knobs["n"], "split": round(s, 2), "length": round(s + knobs["after"], 2),
                                 "eps_deg": knobs["eps"]}
    return None


class ChaosShow(FxShow):
    TITLE = TITLE
    ARENA = (90, 560, W - 90, 1560)
    HOOK_Y = 700
    COUNT_Y = 1300

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        self.trails = []
        self.split_t = None
        super().__init__(sim, intro, theme, beeps)
        n = sim.knobs["n"]
        self.cols = [self.palette(i / n * 0.999) for i in range(n)]

    def decorate(self, img):
        th = self.th
        d = ImageDraw.Draw(img)
        r = SCALE * (self.race.l1 + self.race.l2) + 40
        d.ellipse([PX - r, PY - r, PX + r, PY + r], fill=th["panel"])
        d.ellipse([PX - r, PY - r, PX + r, PY + r], outline=th["track"], width=4)

    def on_event(self, kind, i, g):
        th = self.th
        if kind == "break":
            self.split_t = 0.0
            ts = self.race.tips()
            x, y = ts[len(ts) // 2][2], ts[len(ts) // 2][3]
            self.burst(x, y, n=70, cols=self.cols[::7] + [th["spark"]])
            self.pop(f"SPLIT! {self.race.split_at:.1f} s", W / 2, 1640, th["hook"])
            self.kick(shake=7, punch=0.035)

    def update_fx(self, dt):
        super().update_fx(dt)
        if self.split_t is not None:
            self.split_t += dt

    def draw(self, img):
        th, sim = self.th, self.race
        d = ImageDraw.Draw(img)
        ts = sim.tips()
        if self.f > self.intro_frames:
            self.trails.append([(x, y) for _, _, x, y in ts])
            del self.trails[:-14]
        n = len(self.trails)
        step = 1 if sim.split_at is not None else max(1, len(ts) // 6)
        for j in range(1, n):
            k = j / n
            p0, p1 = self.trails[j - 1], self.trails[j]
            for i in range(0, len(ts), step):
                d.line([p0[i], p1[i]], fill=blend(th["panel"], self.cols[i], 0.7 * k), width=max(1, int(7 * k)))
        arm = 0.55 if sim.split_at is not None else 0.9
        for i, (ex, ey, x, y) in enumerate(ts):
            col = blend(th["panel"], self.cols[i], arm)
            d.line([PX, PY, ex, ey, x, y], fill=col, width=3, joint="curve")
        d.ellipse([PX - 14, PY - 14, PX + 14, PY + 14], fill=th["text"], outline=th["ink"], width=3)
        order = range(len(ts)) if sim.split_at is not None else (0, len(ts) // 2, len(ts) - 1)
        for i in order:
            self.ball(img, ts[i][2], ts[i][3], self.cols[i], BALL_R)

    def header(self, d):
        th, sim = self.th, self.race
        if sim.split_at is None:
            line, col = "STILL TOGETHER", th["up"]
            big = f"{sim.t:.1f} s"
        else:
            line, col = f"SPLIT AT {sim.split_at:.1f} s", th["down"]
            big = f"{sim.t:.1f} s"
        d.text((W / 2, 300), line, font=font("seguisb.ttf", 48), fill=col, anchor="mm", stroke_width=4,
               stroke_fill=th["ink"])
        self.big(d, W / 2, 400, big, 110, th["text"])
        sp = sim.spread()
        x0, x1, y = W / 2 - 260, W / 2 + 260, 485
        d.rounded_rectangle([x0, y - 9, x1, y + 9], radius=9, fill=th["track"])
        d.rounded_rectangle([x0, y - 9, x0 + max(18, (x1 - x0) * sp), y + 9], radius=9, fill=blend(th["up"], th["down"], sp))
        d.text((x0, y + 32), "TOGETHER", font=font("segoeuib.ttf", 26), fill=th["dim"], anchor="lm")
        d.text((x1, y + 32), "CHAOS", font=font("segoeuib.ttf", 26), fill=th["dim"], anchor="rm")

    def end_card(self, d, t):
        th, sim = self.th, self.race
        z, hw = self.card(d, t, 1585, 130)
        d.text((W / 2, 1505), "THEY SPLIT AFTER", font=font("segoeuib.ttf", int(36 * z)), fill=th["dim"], anchor="mm")
        self.big(d, W / 2, 1585, f"{sim.split_at:.1f} SECONDS", int(96 * z), th["hook"])
        if t > 0.5:
            g = sim.knobs["eps"] * (sim.knobs["n"] - 1)
            gap = f"{g:.{max(1, 1 - math.floor(math.log10(g)))}f}"         # 2 significant digits, no 1e-07
            q = f"Start gap: {gap} degrees. Did you guess it?"
            d.text((W / 2, 1665), q, font=fit(d, q, "segoeuib.ttf", int(32 * z), 2 * hw - 40), fill=th["text"], anchor="mm")

    def hook(self):
        return f"{self.race.knobs['n']} PENDULUMS, SAME START. WHEN DO THEY SPLIT?"

    def sub(self):
        return "Less than a millionth of a degree apart. Guess the second!"
