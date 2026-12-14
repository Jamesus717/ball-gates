"""Mystery drawing: a chain of spinning circles draws one of our own outlines (gate_shapes.py).

The outline is split into circles (a Fourier series). It is drawn 3 times: with a few circles (a
blob), with more, then with many, so the answer comes late. The end card names it.

The simulation (Mystery) is fixed 1/60 s steps from a saved shape, turn, mirror and start point, so
the same JSON always plays the same video. MysteryShow draws it. batch.py --format mystery uses
find_mystery(); gate_video.py renders it.
"""
import cmath
import math

from PIL import Image, ImageDraw, ImageFilter

from gate_draw import blend, ease_out, fit, font
from gate_shapes import SHAPES
from gate_show import SimShow, background
from gate_sim import DT, H, W

N = 256                          # points on the outline
CX, CY = W / 2, 990              # middle of the drawing
SIZE = 780.0                     # the longer side of a shape, px
BOX = 1000                       # the square the circles and the pen are drawn in
STAGES = ((4, 5.5), (12, 6.5), (90, 9.0))   # (circles, seconds for one loop)
PAUSE = 0.9                      # between two loops
TICK_GAP = 0.16
TITLE = "MYSTERY DRAWING"
HOOK = "WHAT ARE THE CIRCLES DRAWING?"
EXTRA_KEYS = ("theme", "format")


def outline(shape, rot=0.0, mirror=False):
    """N points evenly spaced along the outline, as complex numbers centred on 0, SIZE px across."""
    pts = [complex(x, y) for x, y in SHAPES[shape][1]]
    lengths = [abs(pts[(i + 1) % len(pts)] - p) for i, p in enumerate(pts)]
    total = sum(lengths)
    out, i, before = [], 0, 0.0
    for n in range(N):
        s = total * n / N
        while before + lengths[i] < s:
            before += lengths[i]
            i += 1
        a, b = pts[i], pts[(i + 1) % len(pts)]
        out.append(a + (b - a) * ((s - before) / lengths[i] if lengths[i] else 0.0))
    turn = cmath.exp(1j * math.radians(rot))
    out = [(complex(-p.real, p.imag) if mirror else p) * turn for p in out]
    left, right = min(p.real for p in out), max(p.real for p in out)
    top, bottom = min(p.imag for p in out), max(p.imag for p in out)
    mid = complex((left + right) / 2, (top + bottom) / 2)            # centred after the turn
    return [(p - mid) * (SIZE / max(right - left, bottom - top)) for p in out]


def series(points):
    """(the centre, [(turns per loop, circle vector)] biggest circle first): a plain DFT."""
    n = len(points)
    roots = [cmath.exp(-2j * math.pi * k / n) for k in range(n)]
    terms = []
    for k in range(-n // 2 + 1, n // 2):
        c = sum(p * roots[(k * i) % n] for i, p in enumerate(points)) / n
        terms.append((k, c))
    centre = next(c for k, c in terms if k == 0)
    return centre, sorted((t for t in terms if t[0]), key=lambda t: (-abs(t[1]), t[0]))


class Mystery:
    """The simulation. step() = one 1/60 s; events are (kind, 0, level) like the other formats'."""

    def __init__(self, seed, knobs, extra=None):
        self.seed, self.knobs = seed, dict(knobs)
        self.extra = dict(extra or {})
        self.name = SHAPES[self.knobs["shape"]][0]
        self.points = outline(self.knobs["shape"], self.knobs["rot"], self.knobs["mirror"])
        self.centre, self.terms = series(self.points)
        self.t, self.steps = 0.0, 0
        self.stage, self.progress = 0, 0.0       # which loop, and how far round it (0..1)
        self.stage_at = 0.0                      # when this loop's pen started
        self.last_tick = -1.0
        self.placed, self.done_at = False, None

    def circles(self):
        return STAGES[self.stage][0]

    def chain(self, progress):
        """The joints of the circle chain: centre first, the pen last."""
        tau = 2j * math.pi * (self.knobs["start"] + progress)
        p = self.centre
        out = [p]
        for k, c in self.terms[:self.circles()]:
            p = p + c * cmath.exp(k * tau)
            out.append(p)
        return out

    def pen(self, progress):
        return self.chain(progress)[-1]

    def step(self):
        self.steps += 1
        self.t = self.steps * DT
        if self.placed:
            return []
        events = []
        seconds = STAGES[self.stage][1]
        self.progress = max(0.0, min(1.0, (self.t - self.stage_at) / seconds))
        if self.stage_at <= self.t < self.stage_at + seconds and self.t - self.last_tick >= TICK_GAP:
            self.last_tick = self.t
            height = 0.5 - self.pen(self.progress).imag / SIZE          # the pen's height sets the pitch
            events.append(("tick", 1, max(0, min(5, int(height * 6)))))
        if self.t >= self.stage_at + seconds:
            if self.stage + 1 < len(STAGES):
                self.stage += 1
                self.progress = 0.0
                self.stage_at = self.t + PAUSE
                events += [("break", 0, self.stage * 2), ("burst", 0, 0)]
            else:
                self.placed, self.done_at = True, self.t
                events += [("finish", 0, 0), ("podium", -1, 0)]
        return events

    def to_dict(self):
        d = {"format": "mystery", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            d["results"] = {"shape": self.knobs["shape"], "time": round(self.done_at, 3)}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def find_mystery(rng, used=()):
    """(seed, knobs, info). used: shapes to skip if there are others left (the last week's)."""
    pool = [s for s in SHAPES if s not in set(used)] or list(SHAPES)
    seed = rng.randrange(10**9)
    knobs = {"shape": rng.choice(pool), "rot": round(rng.uniform(-10, 10), 1), "mirror": rng.random() < 0.5,
             "start": round(rng.random(), 3)}
    length = sum(s for _, s in STAGES) + PAUSE * (len(STAGES) - 1)
    return seed, knobs, {"shape": knobs["shape"], "circles": STAGES[-1][0], "length": round(length, 2)}


# ---- drawing ---------------------------------------------------------------------------------------------
class MysteryShow(SimShow):
    CENTRE = (CX, CY)
    S = 2                                        # drawn twice as big and shrunk, so lines are smooth

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        super().__init__(sim, intro, theme, beeps)
        th = self.th
        self.base = background(th, sim.seed, TITLE)
        d = ImageDraw.Draw(self.base)
        self.board = [CX - BOX / 2 + 20, CY - 470, CX + BOX / 2 - 20, CY + 440]
        d.rounded_rectangle(self.board, radius=40, fill=th["panel"], outline=blend(th["panel"], th["text"], 0.3), width=4)
        self.gradient = self.make_gradient()
        self.trail = Image.new("L", (BOX * self.S, BOX * self.S), 0)   # this loop's line
        self.old = None                                                # the loop before it, faded
        self.last = None
        self.stage = 0
        self.pop = None

    def make_gradient(self):
        """The theme's colours running across the drawing box."""
        c = self.th["colours"]
        strip = Image.new("RGB", (len(c), 1))
        for i, col in enumerate(c):
            strip.putpixel((i, 0), tuple(int(col[j:j + 2], 16) for j in (1, 3, 5)))
        return strip.resize((int(BOX * 1.4), int(BOX * 1.4)), Image.BILINEAR).rotate(35).crop((200, 200, 200 + BOX, 200 + BOX))

    def local(self, p):
        """A point of the drawing (complex, centred) in the 2x box."""
        return ((p.real + BOX / 2) * self.S, (p.imag + BOX / 2) * self.S)

    def on_step(self, events):
        sim = self.race
        if sim.stage != self.stage:
            self.stage = sim.stage
            self.old = self.trail.point(lambda v: int(v * 0.3))
            self.trail = Image.new("L", self.trail.size, 0)
            self.last = None
            self.pop = [f"{sim.circles()} CIRCLES!", 0.0]
            self.kick(shake=4, punch=0.02)
        if not sim.placed and sim.stage_at <= sim.t:
            d = ImageDraw.Draw(self.trail)
            now = sim.progress
            if self.last is None:
                self.last = 0.0
            pts = [self.local(sim.pen(self.last + (now - self.last) * i / 4)) for i in range(5)]
            d.line(pts, fill=255, width=9 * self.S, joint="curve")
            r = 4.5 * self.S
            d.ellipse([pts[-1][0] - r, pts[-1][1] - r, pts[-1][0] + r, pts[-1][1] + r], fill=255)
            self.last = now
        if any(e[0] == "finish" for e in events):
            self.kick(shake=10, punch=0.05)
            self.confetti(CX, CY - 100)

    def update_fx(self, dt):
        super().update_fx(dt)
        if self.pop:
            self.pop[1] += dt
            if self.pop[1] > PAUSE:
                self.pop = None

    def paste_box(self, img, mask, fill):
        small = mask.reduce(self.S)
        box = (int(CX - BOX / 2), int(CY - BOX / 2))
        if isinstance(fill, str):
            fill = Image.new("RGB", small.size, fill)
        img.paste(fill, box, small)

    def frame(self, alpha=1.0):
        th, sim, S = self.th, self.race, self.S
        img = self.base.copy()
        reveal = 0.0 if self.end is None else ease_out(self.end / 0.6)
        if reveal:                                                     # the answer fills in with colour
            fill = Image.new("L", self.trail.size, 0)
            ImageDraw.Draw(fill).polygon([self.local(p) for p in sim.points], fill=int(150 * reveal))
            self.paste_box(img, fill, self.gradient)
        if self.old is not None and not sim.placed:
            self.paste_box(img, self.old, self.gradient)
        self.paste_box(img, self.trail, self.gradient)
        if reveal < 1:
            self.draw_chain(img, 1 - reveal)
        d = ImageDraw.Draw(img)
        if self.pop:
            text, age = self.pop
            d.text((CX, CY - 410), text, font=font("seguibl.ttf", int(70 * (1 + 0.4 * (1 - ease_out(age / 0.2))))),
                   fill=th["up"], anchor="mm", stroke_width=7, stroke_fill=th["ink"])
        self.draw_sparks(d)
        self.header(d)
        if self.end is not None and self.end > 0.5:
            self.end_card(d, self.end - 0.5)
        if self.f < self.intro_frames:
            self.intro_text(img, HOOK, "3 tries: 4 circles, then 12, then 90.", CY - 270)
        return self.camera(img)

    def draw_chain(self, img, fade):
        """The circles and the arms, with a glowing ball at the tip."""
        th, sim, S = self.th, self.race, self.S
        chain = sim.chain(sim.progress)
        rings = Image.new("L", self.trail.size, 0)
        arms = Image.new("L", self.trail.size, 0)
        dr, da = ImageDraw.Draw(rings), ImageDraw.Draw(arms)
        for a, b in zip(chain, chain[1:]):
            R = abs(b - a) * S
            if R > 5 * S:
                x, y = self.local(a)
                dr.ellipse([x - R, y - R, x + R, y + R], outline=int(150 * fade), width=2 * S)
        da.line([self.local(p) for p in chain], fill=int(210 * fade), width=3 * S)
        self.paste_box(img, rings, th["text"])
        self.paste_box(img, arms, th["text"])
        tip = chain[-1]
        x, y = CX + tip.real, CY + tip.imag
        glow = Image.new("L", (90, 90), 0)
        ImageDraw.Draw(glow).ellipse([20, 20, 70, 70], fill=int(220 * fade))
        img.paste(Image.new("RGB", (90, 90), th["glow"]), (int(x) - 45, int(y) - 45), glow.filter(ImageFilter.GaussianBlur(10)))
        if fade > 0.5:
            ImageDraw.Draw(img).ellipse([x - 13, y - 13, x + 13, y + 13], fill=th["hook"], outline=th["ink"], width=3)

    def header(self, d):
        th, sim = self.th, self.race
        line = "THE ANSWER" if sim.placed else f"TRY {sim.stage + 1} OF {len(STAGES)}  -  GUESS IN THE COMMENTS"
        d.text((W / 2, 268), line, font=fit(d, line, "seguisb.ttf", 38, W - 80), fill=th["hook"], anchor="mm",
               stroke_width=4, stroke_fill=th["ink"])
        d.text((W / 2, 370), str(sim.circles()), font=font("seguibl.ttf", 110), fill=th["text"], anchor="mm",
               stroke_width=6, stroke_fill=th["ink"])
        d.text((W / 2, 448), "CIRCLES", font=font("segoeuib.ttf", 34), fill=th["dim"], anchor="mm")

    def end_card(self, d, t):
        th = self.th
        k = self.card(d, 1445, 1645, t)
        self.big(d, 1515, f"IT'S {self.race.name}!", int(96 * k), th["hook"])
        if t > 0.5:
            q = "Did you get it? Which try? Comment below!"
            d.text((W / 2, 1595), q, font=fit(d, q, "segoeuib.ttf", 36, W - 180), fill=th["dim"], anchor="mm")
