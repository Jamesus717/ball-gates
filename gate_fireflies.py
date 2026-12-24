"""Fireflies (coupled oscillators): 100+ balls blink at random. When do they all blink together?

Every ball has its own clock (all within a few percent of the same speed) and only sees its neighbours;
it speeds up or slows down a little to match them (Kuramoto's model). Patches agree first, waves roll
across, and then the whole crowd locks into one beat. A ball's colour is how far its clock is from the
crowd's average, so a rainbow slowly turns into one colour.
Fireflies (the simulation) has no drawing: seed + knobs in the JSON replay it exactly. find_fireflies
keeps starts that are a mess at 5 s and in step 12 to 22 s in.
"""
import math
import random

from PIL import ImageDraw

from gate_draw import blend, fit, font
from gate_fxshow import FxShow
from gate_sim import DT, W

TAU = 2 * math.pi
CX, CY, R = W / 2, 1090, 450
LAYOUTS = ("sunflower", "honeycomb", "scatter", "rings")
SYNC = 0.97                        # order (0 = random, 1 = one clock) that counts as together
SYNC_RANGE = (12.0, 22.0)
MESSY = (5.0, 0.45)                # at 5 s the order must still be under this
BEATS = 5                          # blinks together before the end card
TITLE = "FIREFLIES"
EXTRA_KEYS = ("theme", "format")


def places(layout, n, rng):
    """n spots in the round field."""
    if layout == "sunflower":
        return [(CX + R * math.sqrt((i + 0.5) / n) * math.cos(i * 2.399963), CY + R * math.sqrt((i + 0.5) / n) * math.sin(i * 2.399963))
                for i in range(n)]
    if layout == "rings":
        out, k = [(CX, CY)], 1
        gap = R / max(1, round(math.sqrt(n / 3)))
        while len(out) < n and k * gap <= R + 1:
            m = 6 * k
            out += [(CX + k * gap * math.cos(TAU * j / m + k * 0.3), CY + k * gap * math.sin(TAU * j / m + k * 0.3)) for j in range(m)]
            k += 1
        return out
    if layout == "honeycomb":
        g = R * math.sqrt(math.pi / n * 2 / math.sqrt(3))
        out = []
        for a in range(-20, 21):
            for b in range(-20, 21):
                x, y = g * (a + b / 2), g * b * math.sqrt(3) / 2
                if x * x + y * y <= R * R:
                    out.append((CX + x, CY + y))
        return out
    out, gap = [], 1.45 * R / math.sqrt(n)
    while len(out) < n:                                                   # scattered, but never touching
        for _ in range(200):
            a, q = rng.uniform(0, TAU), R * math.sqrt(rng.random())
            p = (CX + q * math.cos(a), CY + q * math.sin(a))
            if all(math.dist(p, o) >= gap for o in out):
                out.append(p)
                break
        else:
            gap *= 0.95
    return out


class Fireflies:
    def __init__(self, seed, knobs, extra=None):
        self.seed, self.knobs = seed, dict(knobs)
        self.extra = dict(extra or {})
        rng = random.Random(seed)
        self.spots = places(knobs["layout"], knobs["n"], rng)
        self.n = len(self.spots)
        reach = knobs["reach"] * R / math.sqrt(self.n)
        self.near = [[j for j in range(self.n) if j != i and math.dist(self.spots[i], self.spots[j]) <= reach]
                     for i in range(self.n)]
        self.phase = [rng.uniform(0, TAU) for _ in range(self.n)]
        self.speed = [TAU / knobs["beat"] * (1 + rng.uniform(-1, 1) * knobs["spread"]) for _ in range(self.n)]
        self.t, self.steps = 0.0, 0
        self.last_tick, self.flashes = -1.0, 0
        self.synced_at, self.beats, self.placed, self.done_at = None, 0, False, None
        self.measure()
        self.last_mean = self.mean

    def measure(self):
        c = sum(math.cos(p) for p in self.phase) / self.n
        s = sum(math.sin(p) for p in self.phase) / self.n
        self.order, self.mean = math.hypot(c, s), math.atan2(s, c) % TAU

    def step(self):
        self.steps += 1
        self.t = self.steps * DT
        events = []
        if self.placed:
            return events
        sn, cs = [math.sin(p) for p in self.phase], [math.cos(p) for p in self.phase]
        k, flashed = self.knobs["pull"], 0
        for i, nb in enumerate(self.near):
            pull = 0.0
            if nb:
                pull = (sum([sn[j] for j in nb]) * cs[i] - sum([cs[j] for j in nb]) * sn[i]) / len(nb)
            p = self.phase[i] + DT * (self.speed[i] + k * pull)
            if p >= TAU:
                p -= TAU
                flashed += 1
            self.phase[i] = p
        self.measure()
        self.flashes += flashed
        beat = self.last_mean > 5 and self.mean < 1.3                     # the crowd's average clock blinks
        self.last_mean = self.mean
        if self.synced_at is None:
            if flashed and self.t - self.last_tick >= 0.07:
                self.last_tick = self.t
                events.append(("tick", self.flashes % 4, min(5, int(self.order * 6))))
            if beat and self.order >= SYNC:
                self.synced_at = self.t
                events += [("break", 0, 5), ("burst", 0, 0)]
        elif beat:
            self.beats += 1
            events += [("vs", 0, 0), ("tick", 3, 5)]
        elif self.beats >= BEATS and max(self.phase) < math.pi:           # stop with every ball lit
            self.placed, self.done_at = True, self.t
            events += [("finish", 0, 0), ("podium", -1, 0)]
        return events

    def to_dict(self):
        d = {"format": "fireflies", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            d["results"] = {"balls": self.n, "synced": round(self.synced_at, 3), "time": round(self.done_at, 3)}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def find_fireflies(rng, avoid=(), tries=150):
    """(seed, knobs, info) or None. avoid = layouts used lately (where there's another)."""
    layouts = [l for l in LAYOUTS if l not in avoid] or list(LAYOUTS)
    for _ in range(tries):
        knobs = {"layout": rng.choice(layouts), "n": rng.randrange(100, 151), "beat": round(rng.uniform(0.95, 1.2), 3),
                 "spread": round(rng.uniform(0.01, 0.03), 4), "pull": round(rng.uniform(1.5, 4.5), 3),
                 "reach": round(rng.uniform(2.7, 4.2), 2), "hue": round(rng.random(), 3)}
        seed = rng.randrange(10**9)
        sim = Fireflies(seed, knobs)
        while sim.synced_at is None and sim.t < SYNC_RANGE[1]:
            sim.step()
            if sim.t <= MESSY[0] and sim.order > MESSY[1]:
                break
        if sim.synced_at is None or sim.synced_at < SYNC_RANGE[0]:
            continue
        at = sim.synced_at
        while not sim.placed and sim.order >= 0.95 and sim.t < at + 10:   # and it has to stay together
            sim.step()
        if sim.placed:
            return seed, knobs, {"balls": sim.n, "layout": knobs["layout"], "synced": round(at, 1), "time": round(sim.t, 1)}
    return None


class FirefliesShow(FxShow):
    TITLE = TITLE
    ARENA = (int(CX - R - 50), int(CY - R - 50), int(CX + R + 50), int(CY + R + 50))
    HOOK_Y = 720
    COUNT_Y = 1300
    HUES, LEVELS = 48, 10

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        super().__init__(sim, intro, theme, beeps)
        self.r = 0.62 * R / math.sqrt(sim.n)
        off = blend(self.th["panel"], self.th["dead"], 0.6)
        self.cols = [[blend(off, self.palette(sim.knobs["hue"] + h / self.HUES), 0.16 + 0.84 * l / (self.LEVELS - 1))
                      for l in range(self.LEVELS)] for h in range(self.HUES)]

    def decorate(self, img):
        q = R + 48
        ImageDraw.Draw(img).ellipse([CX - q, CY - q, CX + q, CY + q], fill=self.th["panel"], outline=self.th["track"], width=5)

    def on_event(self, kind, i, g):
        if kind == "break":
            self.burst(CX, CY, n=120, speed=(300, 1000))
            self.pop("ALL TOGETHER!", W / 2, 1090, self.th["up"])
            self.kick(shake=7, punch=0.04)
        elif kind == "vs":
            self.shocks.append([CX, CY, 0.0])
            self.kick(shake=2, punch=0.02)

    def draw(self, img):
        sim = self.race
        for (x, y), p in zip(sim.spots, sim.phase):
            glow = math.exp(-max(0.0, p - 1.0))                           # bright at the blink, then it fades
            h = int(((p - sim.mean) / TAU % 1.0) * self.HUES) % self.HUES
            r = max(4, round(self.r * (0.72 + 0.42 * glow)))
            self.ball(img, x, y, self.cols[h][min(self.LEVELS - 1, int(glow * self.LEVELS))], r)

    def header(self, d):
        th, sim = self.th, self.race
        line = "EACH BALL ONLY COPIES ITS NEIGHBOURS"
        d.text((W / 2, 300), line, font=fit(d, line, "seguisb.ttf", 46, W - 100), fill=th["hook"], anchor="mm",
               stroke_width=4, stroke_fill=th["ink"])
        t = sim.synced_at if sim.synced_at is not None else sim.t
        self.big(d, W / 2, 400, f"{t:.1f}s", 100, th["up"] if sim.synced_at is not None else th["text"])
        x0, x1, y = 190, W - 190, 480
        d.rounded_rectangle([x0, y, x1, y + 26], radius=13, fill=th["track"])
        w = max(26, (x1 - x0) * sim.order)
        d.rounded_rectangle([x0, y, x0 + w, y + 26], radius=13, fill=th["up"] if sim.order >= SYNC else th["hook"])
        d.text((W / 2, 535), f"{100 * sim.order:.0f}% IN STEP", font=font("segoeuib.ttf", 32), fill=th["dim"], anchor="mm")

    def end_card(self, d, t):
        th, sim = self.th, self.race
        z, hw = self.card(d, t, 1700, 110)
        d.text((W / 2, 1630), f"{sim.n} BALLS, ONE BEAT", font=font("segoeuib.ttf", int(36 * z)), fill=th["dim"], anchor="mm")
        self.big(d, W / 2, 1702, f"IN STEP AT {sim.synced_at:.1f}s", int(84 * z), th["hook"])
        if t > 0.5:
            q = "Nobody is in charge. How close was your guess?"
            d.text((W / 2, 1770), q, font=fit(d, q, "segoeuib.ttf", int(32 * z), 2 * hw - 40), fill=th["text"], anchor="mm")

    def hook(self):
        return f"{self.race.n} BALLS BLINK AT RANDOM. WHEN DO THEY ALL BLINK TOGETHER?"

    def sub(self):
        return "Guess the second!"
