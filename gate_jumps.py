"""Random jumps: a ball hops part of the way to a random corner, again and again. What shape appears?

The chaos game. Every jump picks a corner at random and goes a fixed share of the way there, leaving a
dot. The first jumps are slow and look like noise; then thousands a frame fill in a sharp fractal, and
the end card names it (the title never does). Dots take their corner's colour.

Shapes: triangle (1/2 the way), square + side midpoints (2/3, a carpet), square + centre (2/3, a box
fractal), pentagon (61.8%, a pentaflake), hexagon (2/3, a hexaflake with a snowflake inside).
Jumps (the simulation) has no drawing: seed + knobs in the JSON replay it exactly. JumpsShow draws it.
"""
import math
import random

from PIL import Image, ImageDraw

from gate_draw import blend, fit, font
from gate_fxshow import FxShow
from gate_sim import DT, W

SHAPES = {
    "triangle": {"corners": 3, "mids": False, "centre": False, "share": 1 / 2, "name": "SIERPINSKI TRIANGLE",
                 "words": "HALFWAY"},
    "carpet": {"corners": 4, "mids": True, "centre": False, "share": 2 / 3, "name": "SIERPINSKI CARPET",
               "words": "2/3 OF THE WAY"},
    "box": {"corners": 4, "mids": False, "centre": True, "share": 2 / 3, "name": "BOX FRACTAL",
            "words": "2/3 OF THE WAY"},
    "pentagon": {"corners": 5, "mids": False, "centre": False, "share": 0.618, "name": "PENTAFLAKE",
                 "words": "61.8% OF THE WAY"},
    "hexagon": {"corners": 6, "mids": False, "centre": False, "share": 2 / 3, "name": "HEXAFLAKE",
                "words": "2/3 OF THE WAY"},
}
BOX = (60, 600, W - 60, 1560)       # where the dots go (960 x 960)
CX, CY = W / 2, 1080
RADIUS = 450
SLOW_JUMPS = 26                     # jumps shown one at a time (a hop each)
HOP0, HOP_MIN, HOP_K = 0.55, 0.09, 0.84
RAMP = 1.45                         # dots per frame double every RAMP seconds after the slow part
MAX_PER_FRAME = 3000
TOTAL = (70000, 100000)
HOLD = 1.2                          # seconds to admire it before the end card
TITLE = "RANDOM JUMPS"
EXTRA_KEYS = ("theme", "format")


def corners(shape, rot):
    s = SHAPES[shape]
    n = s["corners"]
    a0 = math.radians(rot) - math.pi / 2
    if n == 4:
        a0 += math.pi / 4
    pts = [(CX + RADIUS * math.cos(a0 + 2 * math.pi * i / n), CY + RADIUS * math.sin(a0 + 2 * math.pi * i / n))
           for i in range(n)]
    if s["mids"]:
        pts = [p for i in range(n) for p in (pts[i], ((pts[i][0] + pts[(i + 1) % n][0]) / 2,
                                                      (pts[i][1] + pts[(i + 1) % n][1]) / 2))]
    if s["centre"]:
        pts.append((CX, CY))
    return pts


def fit_corners(shape, rot):
    """Corners scaled and centred so the shape fills the box (a triangle's middle isn't its box's middle)."""
    pts = corners(shape, rot)
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    k = min((BOX[2] - BOX[0] - 60) / w, (BOX[3] - BOX[1] - 60) / h)
    mx, my = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    bx, by = (BOX[0] + BOX[2]) / 2, (BOX[1] + BOX[3]) / 2
    return [(round(bx + (x - mx) * k, 2), round(by + (y - my) * k, 2)) for x, y in pts]


class Jumps:
    def __init__(self, seed, knobs, extra=None):
        self.seed, self.knobs = seed, dict(knobs)
        self.extra = dict(extra or {})
        k = self.knobs
        self.shape = SHAPES[k["shape"]]
        self.corners = fit_corners(k["shape"], k["rot"])
        self.share = self.shape["share"]
        self.rng = random.Random(seed)
        self.p = (CX + self.rng.uniform(-200, 200), CY + self.rng.uniform(-200, 200))
        self.t, self.steps = 0.0, 0
        self.count = 0                     # dots so far
        self.hop = None                    # slow part: (from, to, corner, start time, length)
        self.slow_dots = []                # [(x, y, corner)] of the slow jumps (drawn big)
        self.new = []                      # dots made this step, for the show: [(x, y, corner)]
        self.bulk_at = None
        self.full_at, self.placed, self.done_at = None, False, None
        self.last_tick = -1.0
        self.next_hop()

    def jump(self):
        c = self.rng.randrange(len(self.corners))
        cx, cy = self.corners[c]
        x, y = self.p
        self.p = (x + (cx - x) * self.share, y + (cy - y) * self.share)
        self.count += 1
        return c

    def next_hop(self):
        start = self.p
        c = self.jump()
        n = len(self.slow_dots)
        self.hop = (start, self.p, c, self.t, max(HOP_MIN, HOP0 * HOP_K ** n))

    def step(self):
        self.steps += 1
        self.t = self.steps * DT
        self.new = []
        events = []
        if self.placed:
            return events
        if self.bulk_at is None:
            (x0, y0), (x1, y1), c, t0, ln = self.hop
            if self.t >= t0 + ln:
                self.slow_dots.append((x1, y1, c))
                self.new.append((x1, y1, c))
                events.append(("tick", c % 4, min(5, len(self.slow_dots) * 6 // SLOW_JUMPS)))
                if len(self.slow_dots) >= SLOW_JUMPS:
                    self.bulk_at, self.hop = self.t, None
                    events.append(("vs", 0, 0))
                else:
                    self.next_hop()
            return events
        if self.full_at is None:
            per = min(MAX_PER_FRAME, int(2 ** ((self.t - self.bulk_at) / RAMP)))
            per = min(per, self.knobs["total"] - self.count)
            for _ in range(per):
                c = self.jump()
                self.new.append((self.p[0], self.p[1], c))
            if self.t - self.last_tick >= 0.12:
                self.last_tick = self.t
                events.append(("tick", self.count % 4, min(5, int(6 * self.count / self.knobs["total"]))))
            if self.count >= self.knobs["total"]:
                self.full_at = self.t
                events += [("break", 0, 5), ("burst", 0, 0)]
            return events
        if self.t >= self.full_at + HOLD:
            self.placed, self.done_at = True, self.t
            events += [("finish", 0, 0), ("podium", -1, 0)]
        return events

    def hop_xy(self):
        """Where the ball is now: mid-hop in the slow part (with a little lift), else on the last dot."""
        if self.hop is None:
            return self.p, None
        (x0, y0), (x1, y1), c, t0, ln = self.hop
        u = max(0.0, min(1.0, (self.t - t0) / ln))
        e = u * u * (3 - 2 * u)
        lift = 4 * u * (1 - u) * min(120, 0.35 * math.hypot(x1 - x0, y1 - y0))
        return (x0 + (x1 - x0) * e, y0 + (y1 - y0) * e - lift), c

    def to_dict(self):
        d = {"format": "jumps", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            d["results"] = {"dots": self.count, "full": round(self.full_at, 3), "time": round(self.done_at, 3),
                            "end": [round(v, 3) for v in self.p]}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def make_knobs(rng, avoid=()):
    shapes = [s for s in SHAPES if s not in avoid] or list(SHAPES)
    shape = rng.choice(shapes)
    rot = rng.choice((0, 0, 180)) if SHAPES[shape]["corners"] in (3, 5) else rng.choice((0, 45)) if SHAPES[shape]["corners"] == 4 else rng.choice((0, 30))
    return {"shape": shape, "rot": rot, "total": rng.randrange(*TOTAL), "hue": round(rng.random(), 3)}


def find_jumps(rng, avoid=()):
    """(seed, knobs, info). Every shape works; avoid = shapes used lately."""
    seed, knobs = rng.randrange(10**9), make_knobs(rng, avoid)
    return seed, knobs, {"shape": knobs["shape"], "dots": knobs["total"], "name": SHAPES[knobs["shape"]]["name"]}


class JumpsShow(FxShow):
    TITLE = TITLE
    ARENA = BOX
    HOOK_Y = 700
    COUNT_Y = 1300

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        super().__init__(sim, intro, theme, beeps)
        n = len(sim.corners)
        self.cols = [self.palette(sim.knobs["hue"] + i / n) for i in range(n)]
        w, h = BOX[2] - BOX[0], BOX[3] - BOX[1]
        self.layer = Image.new("RGB", (w, h))
        self.mask = Image.new("L", (w, h), 0)
        self.ld, self.md = ImageDraw.Draw(self.layer), ImageDraw.Draw(self.mask)
        self.flash = None

    def decorate(self, img):
        th = self.th
        d = ImageDraw.Draw(img)
        d.rounded_rectangle(BOX, radius=50, fill=th["panel"], outline=th["track"], width=4)

    def paint(self, dots):
        """Dots onto the kept layer: 2x2 px, grouped by colour."""
        by = {}
        ox, oy = BOX[0], BOX[1]
        for x, y, c in dots:
            xi, yi = int(x - ox), int(y - oy)
            by.setdefault(c, []).extend(((xi, yi), (xi + 1, yi), (xi, yi + 1), (xi + 1, yi + 1)))
        for c, pts in by.items():
            self.ld.point(pts, fill=self.cols[c])
            self.md.point(pts, fill=255)

    def on_event(self, kind, i, g):
        th = self.th
        if kind == "vs":
            self.pop("FASTER!", W / 2, 1660, th["hook"])
            self.kick(shake=3, punch=0.015)
        elif kind == "break":
            self.flash = 0.0
            self.burst(CX, CY, n=90, cols=self.cols + [th["spark"] or th["hook"]])
            self.kick(shake=6, punch=0.035)

    def update_fx(self, dt):
        super().update_fx(dt)
        if self.flash is not None:
            self.flash += dt

    def draw(self, img):
        th, sim = self.th, self.race
        if sim.new:
            self.paint(sim.new if sim.bulk_at is not None else [])
            sim.new = []
        d = ImageDraw.Draw(img)
        fade = 1.0 if sim.bulk_at is None else max(0.0, 1 - (sim.t - sim.bulk_at) / 3.0)
        for i, (x, y) in enumerate(sim.corners):                       # the corners: rings that pulse when picked
            hot = sim.hop is not None and sim.hop[2] == i
            r = 30 if hot else 22
            d.ellipse([x - r, y - r, x + r, y + r], outline=self.cols[i], width=6 if hot else 4)
        img.paste(self.layer, BOX[:2], self.mask)
        d = ImageDraw.Draw(img)
        if fade > 0:
            for j, (x, y, c) in enumerate(sim.slow_dots):
                r = 9 * fade
                d.ellipse([x - r, y - r, x + r, y + r], fill=blend(th["panel"], self.cols[c], fade))
        (bx, by), c = sim.hop_xy()
        if sim.hop is not None:
            tx, ty = sim.corners[c]
            d.line([bx, by, tx, ty], fill=blend(th["panel"], self.cols[c], 0.5), width=3)
        if sim.full_at is None:
            self.ball(img, bx, by, self.cols[c] if c is not None else th["text"], 18)
        if self.flash is not None and self.flash < 0.5:                 # a quick white flash over the finished shape
            veil = Image.new("RGB", (BOX[2] - BOX[0], BOX[3] - BOX[1]), th["flash"])
            img.paste(veil, BOX[:2], self.mask.point(lambda v, a=int(180 * (1 - self.flash / 0.5)): min(v, a)))

    def header(self, d):
        th, sim = self.th, self.race
        line = f"EACH JUMP: {sim.shape['words']} TO A RANDOM CORNER"
        d.text((W / 2, 310), line, font=fit(d, line, "seguisb.ttf", 44, W - 100), fill=th["hook"], anchor="mm",
               stroke_width=4, stroke_fill=th["ink"])
        self.big(d, W / 2, 425, f"{sim.count:,}", 120, th["text"])
        d.text((W / 2, 520), "JUMPS", font=font("segoeuib.ttf", 34), fill=th["dim"], anchor="mm")

    def end_card(self, d, t):
        th, sim = self.th, self.race
        z, hw = self.card(d, t, 1620, 120)
        d.text((W / 2, 1545), "IT'S A", font=font("segoeuib.ttf", int(36 * z)), fill=th["dim"], anchor="mm")
        name = sim.shape["name"]
        d.text((W / 2, 1620), name, font=fit(d, name, "seguibl.ttf", int(90 * z), 2 * hw - 50), fill=th["hook"],
               anchor="mm", stroke_width=6, stroke_fill=th["ink"])
        if t > 0.5:
            q = f"{sim.count:,} random jumps. Did you guess it?"
            d.text((W / 2, 1695), q, font=fit(d, q, "segoeuib.ttf", int(32 * z), 2 * hw - 40), fill=th["text"], anchor="mm")

    def hook(self):
        return "A BALL JUMPS TO RANDOM CORNERS. WHAT SHAPE APPEARS?"

    def sub(self):
        return f"Each jump goes {self.race.shape['words'].lower()} there. Guess before the end!"
