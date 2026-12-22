"""Sandpile: grains pour onto 1 to 3 spots. How many grains until the sand touches the edge?

The abelian sandpile. A cell holding 4 or more grains spills one to each of its 4 neighbours, which can
spill in turn (an avalanche). Cells end with 0 to 3 grains, drawn as 3 colours, and the pile grows into
a sharp symmetric mandala. Grains come in batches that grow 7% each time (b(k) = 1.07 ** k per spot),
so the first grains drop one at a time and the last batches are hundreds. The edge ring never spills:
the first grain to land there ends the pour. The order grains are added in doesn't change the result
(abelian), but the touch is checked after every batch, so headless and live runs agree exactly.
Sandpile (the simulation) has no drawing: seed + knobs in the JSON replay it exactly. SandpileShow draws it.
"""
import random

from PIL import Image, ImageDraw

from gate_draw import blend, fit, font
from gate_fxshow import FxShow
from gate_sim import DT, W

G, CELL = 121, 7
X0, Y0 = (W - G * CELL) // 2, 640           # top-left of the grid on screen
GROW = 1.07
P = 1.35                                    # batches done by time t = K * (t / T) ** P
LENGTH = (22.0, 28.0)
GRAINS = (6000, 30000)                      # touch counts we accept
HOLD = 2.2
TITLE = "SAND PILE"
EXTRA_KEYS = ("theme", "format")


EDGE = bytearray(1 if x in (0, G - 1) or y in (0, G - 1) else 0 for y in range(G) for x in range(G))


def batch(k):
    return max(1, int(GROW ** k))


class Pile:
    """The grid and its avalanches, shared by the headless search and the live sim."""

    def __init__(self, knobs):
        self.g = [0] * (G * G)
        if knobs.get("fill"):
            self.g = [knobs["fill"]] * (G * G)
        self.spots = [y * G + x for x, y in knobs["spots"]]
        self.k = self.grains = self.topples = 0
        self.touch = None                   # index of the first edge cell to get a grain

    def add_batch(self):
        b = batch(self.k)
        self.k += 1
        g, edge = self.g, EDGE
        for i in self.spots:
            g[i] += b
        self.grains += b * len(self.spots)
        stack = list(self.spots)
        while stack:
            i = stack.pop()
            h = g[i]
            if h < 4:
                continue
            q = h >> 2
            g[i] = h & 3
            self.topples += q
            for j in (i - 1, i + 1, i - G, i + G):
                g[j] += q
                if edge[j]:
                    if self.touch is None:
                        self.touch = j
                elif g[j] >= 4:
                    stack.append(j)
        return b


def run(knobs, limit=GRAINS[1] * 2):
    """Headless: (batches, grains, touch cell) when the sand first reaches the edge, or None."""
    p = Pile(knobs)
    while p.grains < limit:
        p.add_batch()
        if p.touch is not None:
            return p.k, p.grains, p.touch
    return None


class Sandpile:
    def __init__(self, seed, knobs, extra=None):
        self.seed, self.knobs = seed, dict(knobs)
        self.extra = dict(extra or {})
        self.pile = Pile(self.knobs)
        self.K, self.T = self.knobs["batches"], self.knobs["length"]
        self.t, self.steps = 0.0, 0
        self.dropped = 0                    # batches added this step, for the show
        self.touched_at, self.placed, self.done_at = None, False, None
        self.last_tick = -1.0

    @property
    def grains(self):
        return self.pile.grains

    def step(self):
        self.steps += 1
        self.t = self.steps * DT
        self.dropped = 0
        events = []
        if self.placed:
            return events
        if self.touched_at is not None:
            if self.t >= self.touched_at + HOLD:
                self.placed, self.done_at = True, self.t
                events += [("finish", 0, 0), ("podium", -1, 0)]
            return events
        goal = min(self.K, int(self.K * (self.t / self.T) ** P))
        before = self.pile.topples
        while self.pile.k < goal:
            self.pile.add_batch()
            self.dropped += 1
            if self.pile.touch is not None:
                self.touched_at = self.t
                return events + [("break", 0, 5), ("burst", 0, 0)]
        if self.dropped and (self.pile.k < 20 or self.t - self.last_tick >= 0.1):
            self.last_tick = self.t
            big = self.pile.topples - before
            events.append(("tick", self.pile.k % 4, min(5, int(6 * self.pile.k / self.K))))
            if big > 200 * len(self.pile.spots) and self.pile.k < self.K - 3:
                events.append(("crack", 0, 0))
        return events

    def to_dict(self):
        d = {"format": "sandpile", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            d["results"] = {"grains": self.pile.grains, "topples": self.pile.topples, "touch": self.pile.touch,
                            "time": round(self.done_at, 3)}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def make_knobs(rng):
    c = G // 2
    n = rng.choice((1, 1, 2, 2, 3))
    if n == 1:
        spots = [[c + rng.randrange(-6, 7), c + rng.randrange(-6, 7)]]
    elif n == 2:
        dx, dy = rng.choice(((1, 0), (0, 1), (1, 1), (1, -1)))
        d = rng.randrange(10, 26)
        spots = [[c - dx * d, c - dy * d], [c + dx * d, c + dy * d]]
    else:
        r = rng.randrange(14, 26)
        spots = [[c, c - r], [c - round(r * 0.87), c + r // 2], [c + round(r * 0.87), c + r // 2]]
        if rng.random() < 0.5:
            spots = [[x, 2 * c - y] for x, y in spots]
    return {"spots": spots, "fill": rng.choice((0, 0, 0, 1)), "length": round(rng.uniform(*LENGTH), 2),
            "hue": round(rng.random(), 3)}


def find_sandpile(rng, tries=12):
    """(seed, knobs, info): a pour that touches the edge after 6k to 30k grains."""
    for _ in range(tries):
        seed, knobs = rng.randrange(10**9), make_knobs(rng)
        got = run(knobs)
        if got and GRAINS[0] <= got[1] <= GRAINS[1] and got[0] >= 60:
            knobs["batches"] = got[0]
            return seed, knobs, {"grains": got[1], "spots": len(knobs["spots"]), "fill": knobs["fill"],
                                 "batches": got[0], "length": knobs["length"]}
    return None


class SandpileShow(FxShow):
    TITLE = TITLE
    ARENA = (X0 - 20, Y0 - 20, X0 + G * CELL + 20, Y0 + G * CELL + 20)
    HOOK_Y = 700
    COUNT_Y = 1300

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        super().__init__(sim, intro, theme, beeps)
        h = sim.knobs["hue"]
        self.cols = [self.th["panel"]] + [self.palette(h + 0.28 * i) for i in range(3)]
        pal = []
        for c in self.cols:
            c = c.lstrip("#")
            pal += [int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16)]
        self.pal = pal + [0] * (768 - len(pal))
        self.fill = sim.knobs.get("fill", 0)        # the starting fill draws as plain background
        self.falling = []                   # [x, y, vy, colour] grains on their way down

    def decorate(self, img):
        th = self.th
        d = ImageDraw.Draw(img)
        x0, y0, x1, y1 = self.ARENA
        d.rounded_rectangle([x0, y0, x1, y1], radius=24, fill=th["panel"], outline=th["track"], width=6)

    def spot_xy(self, i):
        return X0 + (i % G + 0.5) * CELL, Y0 + (i // G + 0.5) * CELL

    def on_event(self, kind, i, g):
        th = self.th
        if kind == "crack":
            self.kick(shake=2)
        elif kind == "break":
            x, y = self.spot_xy(self.race.pile.touch)
            self.burst(x, y, n=90, cols=self.cols[1:] + [th["spark"] or th["hook"]])
            self.pop("IT TOUCHED!", W / 2, 1660, th["up"])
            self.kick(shake=7, punch=0.035)

    def update_fx(self, dt):
        super().update_fx(dt)
        sim = self.race
        if sim.dropped:
            for s in sim.pile.spots:
                x, y = self.spot_xy(s)
                for j in range(min(sim.dropped, 2)):
                    self.falling.append([x + self.fx.uniform(-3, 3), Y0 - 60 - 40 * j, 0.0, y,
                                         self.cols[1 + (sim.pile.k + j) % 3]])
        for b in self.falling[:]:
            b[2] += 2600 * dt
            b[1] += b[2] * dt
            if b[1] >= b[3]:
                self.falling.remove(b)

    def draw(self, img):
        th, sim = self.th, self.race
        small = Image.frombytes("P", (G, G), bytes((min(3, v) - self.fill) % 4 for v in sim.pile.g))
        small.putpalette(self.pal)
        img.paste(small.convert("RGB").resize((G * CELL, G * CELL), Image.NEAREST), (X0, Y0))
        d = ImageDraw.Draw(img)
        for x, y, vy, ty, c in self.falling:
            if y > Y0 - 20:
                self.ball(img, x, y, c, 9)
        if sim.touched_at is not None:
            x, y = self.spot_xy(sim.pile.touch)
            d.ellipse([x - 22, y - 22, x + 22, y + 22], outline=th["up"], width=5)

    def header(self, d):
        th, sim = self.th, self.race
        line = "4 GRAINS ON A CELL? IT SPILLS 1 TO EACH SIDE"
        d.text((W / 2, 310), line, font=fit(d, line, "seguisb.ttf", 44, W - 100), fill=th["hook"], anchor="mm",
               stroke_width=4, stroke_fill=th["ink"])
        self.big(d, W / 2, 425, f"{sim.grains:,}", 120, th["text"])
        d.text((W / 2, 520), "GRAINS", font=font("segoeuib.ttf", 34), fill=th["dim"], anchor="mm")
        d.text((W / 2, 562), f"{sim.pile.topples:,} spills", font=font("segoeuib.ttf", 28), fill=th["dim"], anchor="mm")

    def end_card(self, d, t):
        th, sim = self.th, self.race
        z, hw = self.card(d, t, 1640, 115)
        d.text((W / 2, 1570), "IT TOUCHED THE EDGE AFTER", font=font("segoeuib.ttf", int(36 * z)), fill=th["dim"],
               anchor="mm")
        self.big(d, W / 2, 1642, f"{sim.grains:,} GRAINS", int(92 * z), th["hook"])
        if t > 0.5:
            q = f"{sim.pile.topples:,} spills. How close was your guess?"
            d.text((W / 2, 1712), q, font=fit(d, q, "segoeuib.ttf", int(32 * z), 2 * hw - 40), fill=th["text"],
                   anchor="mm")

    def hook(self):
        n = len(self.race.pile.spots)
        where = "ONE SPOT" if n == 1 else f"{n} SPOTS"
        return f"SAND POURS ON {where}. HOW MANY GRAINS UNTIL IT TOUCHES THE EDGE?"

    def sub(self):
        return "Any cell with 4 grains spills one to each side."
