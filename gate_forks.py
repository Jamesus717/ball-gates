"""Forking road (bifurcation diagram): 1 ball splits into 2, 4, 8, 16, then chaos... then suddenly 3.

One tiny formula says where the ball lands next: x -> r x (1 - x) (or its sine twin, x -> r sin(pi x)).
A dial r turns up slowly from left to right. At first the ball always lands in 1 spot; then it alternates
between 2, then 4, 8, 16; then it never repeats; and in the middle of the mess it settles on exactly 3.
The dial is warped so every stage gets screen time (the real stages shrink about 4.67x each time).
Every landing plays a note by its height, so you hear the pattern double and then fall apart.
Forks (the simulation) has no drawing: seed + knobs in the JSON replay it exactly. ForksShow draws it.
"""
import math

from PIL import Image, ImageDraw

from gate_draw import blend, fit, font
from gate_fxshow import FxShow
from gate_sim import DT, W

BOX = (60, 620, W - 60, 1560)
# dial values where the number of spots changes; the last stretch is chaos again
MAPS = {"logistic": (2.80, 3.0, 3.44949, 3.54409, 3.56441, 3.56995, 3.82843, 3.84150, 3.85680, 4.0),
        "sine": (0.640, 0.71996, 0.83326, 0.85859, 0.86408, 0.86558, 0.93782, 0.94230, 0.94780, 1.0)}
SPOTS = (1, 2, 4, 8, 16, 0, 3, 6, 0)         # per stretch; 0 = chaos
SHARE = (0.13, 0.19, 0.17, 0.13, 0.07, 0.13, 0.08, 0.03, 0.07)      # of the video's length
LENGTH = (24.0, 29.0)
SETTLE = 1500                                # landings skipped before we look
SAMPLE = 900                                 # landings drawn per column in chaos
HOP = 0.14                                   # seconds between landings you hear
HOLD = 1.2
CROWD = 18                                   # balls shown in chaos
TITLE = "THE ROAD FORKS"
EXTRA_KEYS = ("theme", "format")


def mapping(name):
    if name == "sine":
        return lambda r, x: r * math.sin(math.pi * x)
    return lambda r, x: r * x * (1 - x)


class Forks:
    def __init__(self, seed, knobs, extra=None):
        self.seed, self.knobs = seed, dict(knobs)
        self.extra = dict(extra or {})
        self.f, self.marks = mapping(knobs["map"]), MAPS[knobs["map"]]
        self.T = knobs["length"]
        self.edges = [0.0]
        for s in SHARE:
            self.edges.append(self.edges[-1] + s)
        self.edges[-1] = 1.0
        self.t, self.steps, self.stage = 0.0, 0, 0
        self.x = 0.4
        self.u, self.orbit = 0.0, []         # orbit: this frame's landings, in order
        self.hops, self.next_hop = 0, HOP
        self.full_at, self.placed, self.done_at = None, False, None
        self.look()

    @property
    def spots(self):
        return SPOTS[self.stage]

    def look(self):
        """Where does the ball land at this dial setting?"""
        e, m = self.edges, self.marks
        while self.stage < len(SPOTS) - 1 and self.u >= e[self.stage + 1]:
            self.stage += 1
        i = self.stage
        r = m[i] + (m[i + 1] - m[i]) * (self.u - e[i]) / (e[i + 1] - e[i])
        f, x = self.f, self.x
        if not 0.02 < x < 0.98:
            x = 0.4
        for _ in range(SETTLE):
            x = f(r, x)
        out = []
        for _ in range(self.spots or SAMPLE):
            x = f(r, x)
            out.append(x)
        self.x, self.orbit = x, out

    def step(self):
        self.steps += 1
        self.t = self.steps * DT
        events = []
        if self.placed:
            return events
        if self.full_at is not None:
            if self.t >= self.full_at + HOLD:
                self.placed, self.done_at = True, self.t
                events += [("finish", 0, 0), ("podium", -1, 0)]
            return events
        before = self.stage
        self.u = min(1.0, self.t / self.T)
        self.look()
        if self.stage != before:
            events.append(("fork", self.spots, 0))
            events.append(("break", 0, min(5, self.stage)))
            if self.spots in (0, 3):
                events.append(("burst", 0, 0))
        if self.t >= self.next_hop:
            self.next_hop += HOP
            self.hops += 1
            y = self.landing()
            note = min(11, max(0, int(y * 12)))
            events.append(("tick", note % 4, note // 4 * 2))
        if self.u >= 1.0:
            self.full_at = self.t
            events.append(("crack", 0, 0))
        return events

    def landing(self):
        """The spot of the latest hop. Spots are taken low to high to low, so the tune repeats."""
        if not self.spots:
            return self.orbit[self.hops % SAMPLE]
        return sorted(self.orbit)[self.hops % self.spots]

    def to_dict(self):
        d = {"format": "forks", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            d["results"] = {"stages": list(SPOTS), "time": round(self.done_at, 3)}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def find_forks(rng, avoid=()):
    """(seed, knobs, info). avoid = (map, flip) looks used lately (where there's another)."""
    looks = [(m, f) for m in MAPS for f in (False, True)]
    m, flip = rng.choice([l for l in looks if l not in avoid] or looks)
    knobs = {"map": m, "flip": flip, "length": round(rng.uniform(*LENGTH), 2), "hue": round(rng.random(), 3)}
    return rng.randrange(10**9), knobs, {"map": m, "flip": flip, "length": knobs["length"]}


class ForksShow(FxShow):
    TITLE = TITLE
    ARENA = BOX
    HOOK_Y = 700
    COUNT_Y = 1300
    PAD = 34

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        super().__init__(sim, intro, theme, beeps)
        self.w, self.h = BOX[2] - BOX[0], BOX[3] - BOX[1]
        self.layer = Image.new("RGB", (self.w, self.h), self.th["panel"])
        self.ld = ImageDraw.Draw(self.layer)
        self.mask = Image.new("L", (self.w, self.h), 0)
        ImageDraw.Draw(self.mask).rounded_rectangle([4, 4, self.w - 5, self.h - 5], radius=27, fill=255)
        self.col, self.last, self.drawn = self.PAD - 1, None, -1
        self.crowd, self.goals = [0.5] * CROWD, [0.5] * CROWD

    def px(self, u):
        return self.PAD + u * (self.w - 2 * self.PAD)

    def py(self, v):
        v = v if self.race.knobs["flip"] else 1 - v
        return self.PAD + v * (self.h - 2 * self.PAD)

    def colour(self, v):
        return self.palette(self.race.knobs["hue"] + 0.7 * v)

    def decorate(self, img):
        ImageDraw.Draw(img).rounded_rectangle(BOX, radius=30, fill=self.th["panel"], outline=self.th["track"], width=4)

    def on_event(self, kind, i, g):
        if kind != "fork":
            return
        x = BOX[0] + self.px(self.race.u)
        for v in self.race.orbit[:8]:
            self.burst(x, BOX[1] + self.py(v), n=10, cols=[self.colour(v)], speed=(120, 420), shock=False)
        if i == 6:                                                        # too short a stage for its own word
            return
        text = {0: "CHAOS!", 3: "ONLY 3?!"}.get(i, f"{i}!")
        self.pop(text, W / 2, 1090 if i in (0, 3) else 800, self.th["down"] if i == 0 else self.th["up"])
        self.kick(shake=7 if i in (0, 3) else 3, punch=0.03 if i in (0, 3) else 0.015)

    def paint(self):
        """Fill the picture's columns up to where the dial is."""
        sim, d = self.race, self.ld
        x1 = int(self.px(sim.u))
        if sim.spots:
            now = sorted(sim.orbit)
            old = self.last or now
            for v in now:
                p = min(old, key=lambda q: abs(q - v))
                d.line([self.col, self.py(p), x1, self.py(v)], fill=self.colour(v), width=5 if sim.spots <= 4 else 3)
            self.last = now
        elif x1 > self.col:
            hits = {}
            for v in sim.orbit:
                y = int(self.py(v))
                hits[y] = hits.get(y, 0) + 1
            for y, n in hits.items():
                v = (y - self.PAD) / (self.h - 2 * self.PAD)
                c = blend(self.th["panel"], self.colour(v if sim.knobs["flip"] else 1 - v), 0.25 + 0.25 * n)
                d.line([self.col + 1, y, x1, y], fill=c)
            self.last = None
        self.col = max(self.col, x1)

    def draw(self, img):
        sim = self.race
        if sim.steps != self.drawn and sim.full_at is None:
            self.drawn = sim.steps
            self.paint()
        img.paste(self.layer, BOX[:2], self.mask)
        if sim.full_at is not None:
            return
        x = BOX[0] + self.px(sim.u)
        d = ImageDraw.Draw(img)
        d.line([x, BOX[1] + 6, x, BOX[3] - 6], fill=self.th["track"], width=3)
        if sim.spots:
            hit = sim.landing()
            base = {1: 20, 2: 18, 3: 18, 4: 15, 6: 13, 8: 11}.get(sim.spots, 8)
            for v in sorted(sim.orbit):
                beat = max(0.0, 1 - (sim.t - sim.next_hop + HOP) / HOP) if v == hit else 0.0
                self.ball(img, x, BOX[1] + self.py(v), self.colour(v), int(base * (1 + 0.45 * beat)))
            self.crowd = [sim.orbit[i % sim.spots] for i in range(CROWD)]
            self.goals = list(self.crowd)
        else:
            if sim.steps % 9 == 0:
                self.goals = [sim.orbit[(i * 37) % SAMPLE] for i in range(CROWD)]
            for i in range(CROWD):                                        # each ball glides to its next landing
                self.crowd[i] += (self.goals[i] - self.crowd[i]) * 0.3
                self.ball(img, x, BOX[1] + self.py(self.crowd[i]), self.colour(self.crowd[i]), 11)

    def header(self, d):
        th, sim = self.th, self.race
        line = "HOW MANY PATHS CAN 1 BALL TAKE?"
        d.text((W / 2, 300), line, font=fit(d, line, "seguisb.ttf", 46, W - 100), fill=th["hook"], anchor="mm",
               stroke_width=4, stroke_fill=th["ink"])
        n = sim.spots
        if n:
            self.big(d, W / 2, 425, str(n), 150, th["up"] if n == 3 else th["text"])
            d.text((W / 2, 535), "PATH" if n == 1 else "PATHS", font=font("segoeuib.ttf", 38), fill=th["dim"], anchor="mm")
        else:
            self.big(d, W / 2, 425, "CHAOS", 130, th["down"])
            d.text((W / 2, 535), "it never repeats", font=font("segoeuib.ttf", 38), fill=th["dim"], anchor="mm")

    def end_card(self, d, t):
        th = self.th
        z, hw = self.card(d, t, 1680, 110)
        d.text((W / 2, 1610), "ONE TINY FORMULA", font=font("segoeuib.ttf", int(36 * z)), fill=th["dim"], anchor="mm")
        s = "1, 2, 4, 8, 16, CHAOS... 3!"
        f = fit(d, s, "seguibl.ttf", int(70 * z), 2 * hw - 50)
        d.text((W / 2, 1682), s, font=f, fill=th["hook"], anchor="mm", stroke_width=5, stroke_fill=th["ink"])
        if t > 0.5:
            q = "Did you see the 3 coming?"
            d.text((W / 2, 1750), q, font=font("segoeuib.ttf", int(32 * z)), fill=th["text"], anchor="mm")

    def hook(self):
        return "1 BALL SPLITS INTO 2, 4, 8... WHAT COMES AFTER 16?"

    def sub(self):
        return "Listen: every landing plays a note."
