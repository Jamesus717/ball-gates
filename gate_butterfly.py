"""Butterfly (Lorenz attractor): hundreds of balls start as one dot. Which wing has more at the end?

Every ball follows the same three Lorenz equations (sigma 10, beta 8/3, rho a knob). They start a hair
apart, so at first they fly as one ball round the two wings. Chaos grows the gap, the dot tears into a
thread and then the crowd is spread over both wings. When time is up everything freezes: LEFT or RIGHT?
Butterfly (the simulation) has no drawing: seed + knobs in the JSON replay it exactly. find_butterfly
keeps starts that split 7 to 14 s in, where the lead changes hands and the final count is close.
"""
import math

from PIL import Image, ImageDraw

from gate_draw import fit, font
from gate_fxshow import FxShow
from gate_sim import DT, W

BOX = (60, 620, W - 60, 1560)
SIGMA, BETA = 10.0, 8 / 3
SPEED = 0.55                       # Lorenz time units per second
H_STEP = SPEED * DT
SPLIT = (7.0, 14.0)                # when the first and last ball are torn far apart
AFTER = (10.0, 13.0)               # seconds of fight after the split
MARGIN = (0.02, 0.20)              # winner's lead at the end, as a share of all balls
MIXED = 0.75                       # share of the fight in which both wings hold at least 8% of the balls
HOLD = 0.9                         # freeze before the end card
TITLE = "BUTTERFLY CHAOS"
SIDES = ("LEFT", "RIGHT")
EXTRA_KEYS = ("theme", "format")


def rk4(p, rho, h=H_STEP):
    x, y, z = p
    a1, b1, c1 = SIGMA * (y - x), x * (rho - z) - y, x * y - BETA * z
    u, v, w = x + h / 2 * a1, y + h / 2 * b1, z + h / 2 * c1
    a2, b2, c2 = SIGMA * (v - u), u * (rho - w) - v, u * v - BETA * w
    u, v, w = x + h / 2 * a2, y + h / 2 * b2, z + h / 2 * c2
    a3, b3, c3 = SIGMA * (v - u), u * (rho - w) - v, u * v - BETA * w
    u, v, w = x + h * a3, y + h * b3, z + h * c3
    a4, b4, c4 = SIGMA * (v - u), u * (rho - w) - v, u * v - BETA * w
    return (x + h / 6 * (a1 + 2 * a2 + 2 * a3 + a4), y + h / 6 * (b1 + 2 * b2 + 2 * b3 + b4),
            z + h / 6 * (c1 + 2 * c2 + 2 * c3 + c4))


class Butterfly:
    def __init__(self, seed, knobs, extra=None, only=None):
        self.seed, self.knobs = seed, dict(knobs)
        self.extra = dict(extra or {})
        k = self.knobs
        self.rho, self.n = k["rho"], k["n"]
        self.ids = list(only if only is not None else range(self.n))
        x, y, z = k["start"]
        self.balls = [(x + k["eps"] * i / self.n, y, z) for i in self.ids]
        self.t, self.steps = 0.0, 0
        self.split_at = self.frozen_at = self.done_at = None
        self.placed = False
        self.leader, self.changes = None, 0
        self.fight = self.mixed = 0         # steps since the split, and those with balls on both wings
        self.last_tick, self.last_side = -1.0, self.balls[0][0] > 0

    def counts(self):
        right = sum(b[0] > 0 for b in self.balls)
        return len(self.balls) - right, right

    def step(self):
        self.steps += 1
        self.t = self.steps * DT
        events = []
        if self.placed:
            return events
        if self.frozen_at is not None:
            if self.t >= self.frozen_at + HOLD:
                self.placed, self.done_at = True, self.t
                events += [("finish", 0, 0), ("podium", -1, 0)]
            return events
        rho = self.rho
        self.balls = [rk4(b, rho) for b in self.balls]
        left, right = self.counts()
        side = self.balls[0][0] > 0
        if side != self.last_side and self.t - self.last_tick >= 0.1:      # the first ball changes wing
            self.last_tick = self.t
            events.append(("tick", 0 if side else 2, 0 if self.split_at is None else 3))
        self.last_side = side
        if self.split_at is None:
            a, b = self.balls[0], self.balls[-1]
            if math.dist(a, b) > 12:                                      # the dot is torn apart
                self.split_at = self.t
                events += [("break", 0, 5), ("burst", 0, 0)]
        else:
            self.fight += 1
            self.mixed += min(left, right) >= 0.08 * len(self.balls)
            lead = 0 if left > right else 1 if right > left else self.leader
            if lead != self.leader:
                if self.leader is not None:
                    self.changes += 1
                    if self.t - self.last_tick >= 0.1:
                        self.last_tick = self.t
                        events.append(("tick", 1 + 2 * lead, 5))
                self.leader = lead
            if self.t >= self.split_at + self.knobs["after"]:
                self.frozen_at = self.t
                events.append(("vs", 0, 0))
        return events

    def to_dict(self):
        d = {"format": "butterfly", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            left, right = self.counts()
            d["results"] = {"left": left, "right": right, "split": round(self.split_at, 3),
                            "changes": self.changes, "time": round(self.done_at, 3)}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def find_butterfly(rng, tries=200):
    """(seed, knobs, info) or None. The cheap test (when do two balls split?) comes first."""
    for _ in range(tries):
        rho = round(rng.uniform(27, 31), 2)
        p = (rng.uniform(-10, 10), rng.uniform(-10, 10), rng.uniform(15, 35))
        for _ in range(1500):                                             # settle on to the butterfly
            p = rk4(p, rho)
        n = rng.randrange(200, 301, 10)
        knobs = {"n": n, "rho": rho, "start": [round(v, 6) for v in p], "eps": float(f"{10 ** rng.uniform(-3.5, -1.5):.3g}"),
                 "after": round(rng.uniform(*AFTER), 2), "hue": round(rng.random(), 3)}
        seed = rng.randrange(10**9)
        pair = Butterfly(seed, knobs, only=[0, n - 1])
        while pair.split_at is None and pair.t < SPLIT[1]:
            pair.step()
        if pair.split_at is None or pair.split_at < SPLIT[0]:
            continue
        sim = Butterfly(seed, knobs)
        while not sim.placed:
            sim.step()
        left, right = sim.counts()
        if MARGIN[0] <= abs(left - right) / n <= MARGIN[1] and sim.changes >= 2 \
                and sim.mixed >= MIXED * sim.fight:
            return seed, knobs, {"balls": n, "left": left, "right": right, "winner": SIDES[right > left],
                                 "split": round(sim.split_at, 1), "changes": sim.changes, "time": round(sim.t, 1)}
    return None


class ButterflyShow(FxShow):
    TITLE = TITLE
    ARENA = BOX
    HOOK_Y = 700
    COUNT_Y = 1300
    R = 9
    SX, SY = 21.5, 17.0            # px per Lorenz unit

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        super().__init__(sim, intro, theme, beeps)
        self.size = (BOX[2] - BOX[0], BOX[3] - BOX[1])
        self.blank = Image.new("RGB", self.size, self.th["panel"])
        self.trail = self.blank.copy()
        self.mask = Image.new("L", self.size, 0)
        ImageDraw.Draw(self.mask).rounded_rectangle([4, 4, self.size[0] - 5, self.size[1] - 5], radius=27, fill=255)
        self.cols = [self.palette(sim.knobs["hue"] + 0.75 * i / sim.n) for i in range(sim.n)]
        self.old = [self.xy(b) for b in sim.balls]
        self.drawn = 0

    def xy(self, b):
        return self.size[0] / 2 + b[0] * self.SX, self.size[1] - 25 - b[2] * self.SY

    def decorate(self, img):
        ImageDraw.Draw(img).rounded_rectangle(BOX, radius=30, fill=self.th["panel"], outline=self.th["track"], width=4)

    def on_event(self, kind, i, g):
        if kind == "break":
            x, y = self.xy(self.race.balls[0])
            self.burst(BOX[0] + x, BOX[1] + y, n=80)
            self.pop("THEY SPLIT!", W / 2, 1000, self.th["up"])
            self.kick(shake=6, punch=0.03)
        elif kind == "vs":
            self.pop("FREEZE!", W / 2, 1000, self.th["hook"])
            self.kick(shake=5, punch=0.03)

    def draw(self, img):
        th, sim = self.th, self.race
        if sim.steps != self.drawn and sim.frozen_at is None:
            self.drawn = sim.steps
            if sim.steps % 3 == 0:                                        # old trails fade away
                self.trail = Image.blend(self.trail, self.blank, 0.05)
            d = ImageDraw.Draw(self.trail)
            new = [self.xy(b) for b in sim.balls]
            for a, b, c in zip(self.old, new, self.cols):
                d.line([a, b], fill=c, width=2)
            self.old = new
        img.paste(self.trail, BOX[:2], self.mask)
        d = ImageDraw.Draw(img)
        for y in range(BOX[1] + 24, BOX[3] - 20, 34):                     # the line between the wings
            d.line([W / 2, y, W / 2, y + 16], fill=th["dead"], width=4)
        one = sim.split_at is None
        r = 15 if one and math.dist(self.old[0], self.old[-1]) < 12 else self.R
        for (x, y), c in zip(self.old, self.cols):
            self.ball(img, BOX[0] + x, BOX[1] + y, c, r)

    def header(self, d):
        th, sim = self.th, self.race
        line = f"{sim.n} BALLS START IN THE SAME DOT"
        d.text((W / 2, 300), line, font=fit(d, line, "seguisb.ttf", 46, W - 100), fill=th["hook"], anchor="mm",
               stroke_width=4, stroke_fill=th["ink"])
        for side, n, x in zip(SIDES, sim.counts(), (W * 0.27, W * 0.73)):
            ahead = n * 2 > sim.n
            d.text((x, 385), side, font=font("segoeuib.ttf", 40), fill=th["dim"], anchor="mm")
            self.big(d, x, 475, str(n), 120, th["up"] if ahead else th["text"])
        if sim.split_at is not None:
            left = max(0.0, sim.split_at + sim.knobs["after"] - sim.t)
            d.text((W / 2, 475), f"{left:.0f}" if left > 0.5 else "0", font=font("seguibl.ttf", 60), fill=th["hook"], anchor="mm")
            d.text((W / 2, 530), "seconds", font=font("segoeuib.ttf", 26), fill=th["dim"], anchor="mm")

    def end_card(self, d, t):
        th, sim = self.th, self.race
        z, hw = self.card(d, t, 1680, 110)
        left, right = sim.counts()
        win = SIDES[right > left]
        d.text((W / 2, 1610), f"{max(left, right)} TO {min(left, right)}", font=font("segoeuib.ttf", int(40 * z)),
               fill=th["dim"], anchor="mm")
        self.big(d, W / 2, 1682, f"{win} WING WINS", int(84 * z), th["hook"])
        if t > 0.5:
            q = "They started a hair apart. Did you pick it?"
            d.text((W / 2, 1750), q, font=fit(d, q, "segoeuib.ttf", int(32 * z), 2 * hw - 40), fill=th["text"], anchor="mm")

    def hook(self):
        return f"{self.race.n} BALLS IN 1 DOT. LEFT OR RIGHT WING: WHO GETS MORE?"

    def sub(self):
        return "Same rules for every ball. Pick a side!"
