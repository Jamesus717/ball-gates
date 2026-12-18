"""Harmonograph: 2 pendulums steer 1 glowing pen ball. Watch what it draws, and count the loops.

x and y are each a sum of two fading sine swings (one may be a rotary swing that adds to both), with
frequency ratios near 1:1, 2:3, 3:4 or 1:2 and a small detune, so the line slowly turns into lace and
spirals in to the middle. Closed form: seed + knobs in the JSON replay it exactly.
Loops = full swings of the x pendulum, counted on screen and on the end card ("how many loops?").
Two driver balls ride rails under and beside the drawing, one for each pendulum. HarmonoShow draws it.
"""
import math

from PIL import Image, ImageDraw

from gate_draw import blend, fit, font
from gate_fxshow import FxShow
from gate_sim import DT, W

RATIOS = ((1, 1), (2, 3), (3, 4), (1, 2), (3, 2), (4, 3))
BASE_HZ = (0.55, 0.95)
LENGTH = (22.0, 30.0)
END_ENV = 0.07                      # the swing is this share of its start size at the end
BOX = (70, 600, W - 70, 1490)       # the drawing
CX, CY = W / 2, 1045
SIZE = 400                          # px of the biggest swing
RAIL_Y, RAIL_X = 1530, 40
SUB = 10                            # line pieces per frame
TITLE = "HARMONOGRAPH"
EXTRA_KEYS = ("theme", "format")


def pen(k, t):
    """(x, y) on screen at time t."""
    x = y = 0.0
    for a, f, p, d in k["x"]:
        x += a * math.sin(2 * math.pi * f * t + p) * math.exp(-d * t)
    for a, f, p, d in k["y"]:
        y += a * math.sin(2 * math.pi * f * t + p) * math.exp(-d * t)
    a, f, p, d = k["rot"]
    if a:
        e = a * math.exp(-d * t)
        x += e * math.sin(2 * math.pi * f * t + p)
        y += e * math.cos(2 * math.pi * f * t + p)
    return CX + SIZE * x, CY + SIZE * y


class Harmono:
    def __init__(self, seed, knobs, extra=None):
        self.seed, self.knobs = seed, dict(knobs)
        self.extra = dict(extra or {})
        self.t, self.steps = 0.0, 0
        self.loops = 0
        self.placed, self.done_at = False, None
        self.prev = pen(self.knobs, 0.0)
        self.segs = []                      # line pieces made this step, for the show: [(x0, y0, x1, y1, t)]

    def loops_at(self, t):
        a, f, p, d = self.knobs["x"][0]
        return math.floor(f * t + p / (2 * math.pi)) - math.floor(p / (2 * math.pi))

    def step(self):
        self.steps += 1
        t0, self.t = self.t, self.steps * DT
        self.segs = []
        events = []
        if self.placed:
            return events
        end = self.knobs["length"]
        t1 = min(self.t, end)
        for j in range(1, SUB + 1):
            tt = t0 + (t1 - t0) * j / SUB
            p = pen(self.knobs, tt)
            self.segs.append((*self.prev, *p, tt))
            self.prev = p
        n = self.loops_at(t1)
        if n > self.loops:
            self.loops = n
            events.append(("tick", n % 4, min(5, int(6 * t1 / end))))
        if self.t >= end:
            self.placed, self.done_at = True, self.t
            events += [("break", 0, 5), ("burst", 0, 0), ("finish", 0, 0), ("podium", -1, 0)]
        return events

    def env(self):
        """Share of the starting swing left (1 -> END_ENV)."""
        return math.exp(-self.knobs["x"][0][3] * min(self.t, self.knobs["length"]))

    def to_dict(self):
        d = {"format": "harmono", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            d["results"] = {"loops": self.loops, "time": round(self.done_at, 3),
                            "end": [round(v, 3) for v in self.prev]}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def make_knobs(rng):
    length = round(rng.uniform(*LENGTH), 2)
    d = math.log(1 / END_ENV) / length
    base = rng.uniform(*BASE_HZ)
    rx, ry = rng.choice(RATIOS)
    fx, fy = base * rx / max(rx, ry) * 1.25, base * ry / max(rx, ry) * 1.25
    det = lambda: rng.uniform(0.004, 0.02) * rng.choice((-1, 1))
    ph = lambda: round(rng.uniform(0, 2 * math.pi), 4)
    rot = rng.random() < 0.4
    main = 0.62 if rot else 0.78
    second = round(rng.uniform(0.12, 0.22), 3)
    k = {"length": length, "ratio": f"{rx}:{ry}", "hue": round(rng.random(), 3),
         "x": [[main, round(fx, 4), ph(), round(d, 5)], [second, round(fx * rng.choice((1, 2)) + det(), 4), ph(), round(d * 1.15, 5)]],
         "y": [[main, round(fy + det(), 4), ph(), round(d, 5)], [second, round(fy * rng.choice((1, 2)) + det(), 4), ph(), round(d * 1.15, 5)]],
         "rot": [round(1 - main - second + 0.02, 3) if rot else 0, round(base * rng.choice((0.5, 1.0)) + det(), 4), ph(),
                 round(d * 0.9, 5)]}
    return k


def find_harmono(rng):
    """(seed, knobs, info): every knob set fits the box (checked) and lasts 22 to 30 s."""
    for _ in range(40):
        seed, knobs = rng.randrange(10**9), make_knobs(rng)
        pts = [pen(knobs, i * 0.02) for i in range(int(knobs["length"] / 0.02))]
        if all(BOX[0] + 30 < x < BOX[2] - 30 and BOX[1] + 30 < y < BOX[3] - 30 for x, y in pts):
            sim = Harmono(seed, knobs)
            return seed, knobs, {"ratio": knobs["ratio"], "rotary": bool(knobs["rot"][0]),
                                 "loops": sim.loops_at(knobs["length"]), "length": knobs["length"]}
    return None


class HarmonoShow(FxShow):
    TITLE = TITLE
    ARENA = (60, 590, W - 60, 1570)
    HOOK_Y = 700
    COUNT_Y = 1300

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        super().__init__(sim, intro, theme, beeps)
        w, h = BOX[2] - BOX[0], BOX[3] - BOX[1]
        self.layer = Image.new("RGB", (w, h))
        self.mask = Image.new("L", (w, h), 0)
        self.ld, self.md = ImageDraw.Draw(self.layer), ImageDraw.Draw(self.mask)

    def colour(self, t):
        return self.palette(self.race.knobs["hue"] + 1.5 * t / self.race.knobs["length"])

    def decorate(self, img):
        th = self.th
        d = ImageDraw.Draw(img)
        d.rounded_rectangle(BOX, radius=50, fill=th["panel"], outline=th["track"], width=4)
        d.rounded_rectangle([BOX[0] + 40, RAIL_Y - 6, BOX[2] - 40, RAIL_Y + 6], radius=6, fill=th["track"])
        d.rounded_rectangle([RAIL_X - 6, BOX[1] + 40, RAIL_X + 6, BOX[3] - 40], radius=6, fill=th["track"])

    def on_event(self, kind, i, g):
        th = self.th
        if kind == "break":
            x, y = self.race.prev
            self.burst(x, y, n=80, cols=[self.colour(t) for t in (0, 5, 10, 15, 20)] + [th["spark"] or th["hook"]])
            self.pop(f"{self.race.loops} LOOPS!", W / 2, 1660, th["hook"])
            self.kick(shake=6, punch=0.035)

    def draw(self, img):
        th, sim = self.th, self.race
        ox, oy = BOX[0], BOX[1]
        for x0, y0, x1, y1, t in sim.segs:
            c = self.colour(t)
            w = max(2, int(5 * sim.env() ** 0.3))
            self.ld.line([x0 - ox, y0 - oy, x1 - ox, y1 - oy], fill=c, width=w, joint="curve")
            self.md.line([x0 - ox, y0 - oy, x1 - ox, y1 - oy], fill=255, width=w, joint="curve")
        sim.segs = []
        img.paste(self.layer, BOX[:2], self.mask)
        d = ImageDraw.Draw(img)
        x, y = sim.prev
        c = self.colour(min(sim.t, sim.knobs["length"]))
        d.line([x, y, x, RAIL_Y], fill=blend(th["panel"], th["text"], 0.18), width=2)
        d.line([x, y, RAIL_X, y], fill=blend(th["panel"], th["text"], 0.18), width=2)
        self.ball(img, x, RAIL_Y, th["colours"][1], 16)
        self.ball(img, RAIL_X, y, th["colours"][0], 16)
        r = 34
        d.ellipse([x - r, y - r, x + r, y + r], fill=blend(th["panel"], c, 0.35))
        self.ball(img, x, y, c, 20)

    def header(self, d):
        th, sim = self.th, self.race
        line = f"RATIO {sim.knobs['ratio']}" + (" + A ROTARY SWING" if sim.knobs["rot"][0] else "")
        d.text((W / 2, 310), line, font=fit(d, line, "seguisb.ttf", 46, W - 100), fill=th["hook"], anchor="mm",
               stroke_width=4, stroke_fill=th["ink"])
        self.big(d, W / 2, 425, str(sim.loops), 120, th["text"])
        d.text((W / 2, 520), "LOOPS", font=font("segoeuib.ttf", 34), fill=th["dim"], anchor="mm")

    def end_card(self, d, t):
        th, sim = self.th, self.race
        z, hw = self.card(d, t, 1640, 115)
        d.text((W / 2, 1568), "THE PEN DREW", font=font("segoeuib.ttf", int(36 * z)), fill=th["dim"], anchor="mm")
        self.big(d, W / 2, 1640, f"{sim.loops} LOOPS", int(96 * z), th["hook"])
        if t > 0.5:
            q = f"2 pendulums, 1 pen, {sim.knobs['length']:.0f} seconds. Did you guess it?"
            d.text((W / 2, 1712), q, font=fit(d, q, "segoeuib.ttf", int(32 * z), 2 * hw - 40), fill=th["text"], anchor="mm")

    def hook(self):
        return "2 PENDULUMS, 1 PEN. HOW MANY LOOPS BEFORE IT STOPS?"

    def sub(self):
        return "Watch what it draws. Guess the loops in the comments!"
