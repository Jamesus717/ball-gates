"""Collatz coral: 4 numbered balls slide down a coral to 1. Which number takes the most steps?

The Collatz rule: even, halve it; odd, times 3 plus 1. Every number seems to reach 1. Drawn as a coral:
1 is the root, and each number hangs off the number it turns into, turning one way when it's even and
the other way when it's odd, so every number has its own spot and paths merge into shared branches.
First the coral of 1..M grows from the root, then 4 balls start at their numbers and hop one step at a
time (all at the same pace) down to the root. The one that takes the most steps finishes last; numbers
are picked so the longest isn't the biggest and the last two finish 1 to 5 steps apart.
Collatz (the simulation) has no drawing: seed + knobs in the JSON replay it exactly. CollatzShow draws it.
"""
import math

from PIL import Image, ImageDraw

from gate_draw import blend, fit, font
from gate_fxshow import FxShow
from gate_sim import DT, W

GROW = 2.6                    # seconds the coral takes to grow before the balls go
LENGTH = (20.0, 26.0)         # seconds from the balls' start to the last one reaching 1
LONGEST = (60, 140)           # step count of the longest number
HOLD = 1.4
BOX = (70, 610, W - 70, 1610)
TITLE = "COLLATZ CORAL"
LABEL = ((-38, -34), (38, -34), (-38, 34), (38, 34))   # where each ball's value sits, so merged balls stay readable
EXTRA_KEYS = ("theme", "format")


def nxt(n):
    return n // 2 if n % 2 == 0 else 3 * n + 1


def path(n):
    out = [n]
    while n != 1:
        n = nxt(n)
        out.append(n)
    return out


def layout(knobs):
    """{value: (x, y)} on screen, plus {value: depth}, for 1..M and the 4 numbers' paths."""
    ae, ao = knobs["even"], knobs["odd"]
    pos, depth = {1: (0.0, 0.0, -math.pi / 2)}, {1: 0}
    for n in list(range(2, knobs["M"] + 1)) + knobs["nums"]:
        chain, v = [], n
        while v not in pos:
            chain.append(v)
            v = nxt(v)
        for u in reversed(chain):
            x, y, a = pos[nxt(u)]
            a += ae if u % 2 == 0 else -ao
            pos[u] = (x + math.cos(a), y + math.sin(a), a)
            depth[u] = depth[nxt(u)] + 1
    cx = sum(p[0] for p in pos.values()) / len(pos)               # turn it so the coral stands up from its root
    cy = sum(p[1] for p in pos.values()) / len(pos)
    rot = -math.pi / 2 - math.atan2(cy, cx)
    c, s = math.cos(rot), math.sin(rot)
    m = -1 if knobs["mirror"] else 1
    pts = {v: (m * (x * c - y * s), x * s + y * c) for v, (x, y, a) in pos.items()}
    xs, ys = [p[0] for p in pts.values()], [p[1] for p in pts.values()]
    k = min((BOX[2] - BOX[0] - 80) / (max(xs) - min(xs)), (BOX[3] - BOX[1] - 80) / (max(ys) - min(ys)))
    ox = (BOX[0] + BOX[2]) / 2 - (max(xs) + min(xs)) / 2 * k
    oy = BOX[3] - 40 - max(ys) * k
    return {v: (ox + x * k, oy + y * k) for v, (x, y) in pts.items()}, depth


class Collatz:
    def __init__(self, seed, knobs, extra=None):
        self.seed, self.knobs = seed, dict(knobs)
        self.extra = dict(extra or {})
        self.paths = [path(n) for n in self.knobs["nums"]]
        self.hop = self.knobs["hop"]
        self.t, self.steps = 0.0, 0
        self.k = 0                          # hops done by every ball still going
        self.order = []                     # racer indexes in the order they reach 1
        self.last_at, self.placed, self.done_at = None, False, None

    def where(self, i):
        """(value now, next value or None, share of the hop done) for racer i."""
        p = self.paths[i]
        if self.t < GROW:
            return p[0], None, 0.0
        u = (self.t - GROW) / self.hop
        j = int(u)
        if j >= len(p) - 1:
            return 1, None, 0.0
        return p[j], p[j + 1], u - j

    def value(self, i):
        return self.paths[i][min(self.k, len(self.paths[i]) - 1)]

    def step(self):
        self.steps += 1
        self.t = self.steps * DT
        events = []
        if self.placed:
            return events
        if self.last_at is not None:
            if self.t >= self.last_at + HOLD:
                self.placed, self.done_at = True, self.t
                events += [("finish", 0, 0), ("podium", -1, 0)]
            return events
        if self.t < GROW:
            if self.steps % 9 == 0:
                events.append(("tick", (self.steps // 9) % 4, int(5 * self.t / GROW)))
            return events
        if self.steps == round(GROW / DT) + 1:
            events.append(("go", -1, 0))
        k = int((self.t - GROW) / self.hop)
        while self.k < k:
            self.k += 1
            going = [i for i in range(4) if i not in self.order]
            up = [i for i in going if self.paths[i][self.k - 1] % 2]
            for i in going:
                if self.k == len(self.paths[i]) - 1:
                    self.order.append(i)
                    events.append(("break", i, len(self.order) + 1))
                    if len(self.order) == 4:
                        self.last_at = self.t
                        events.append(("burst", i, 0))
                        return events
            if going:
                events.append(("tick", (up or going)[0], 4 if up else 1))
        return events

    def to_dict(self):
        d = {"format": "collatz", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            d["results"] = {"order": [self.knobs["nums"][i] for i in self.order],
                            "steps": [len(p) - 1 for p in self.paths], "time": round(self.done_at, 3)}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def pick_nums(rng, tries=4000):
    """4 numbers: different step counts, the longest 60-140 steps but not the biggest number,
    the top two 1-5 steps apart."""
    for _ in range(tries):
        nums = rng.sample(range(7, 1000), 4)
        st = [len(path(n)) - 1 for n in nums]
        if len(set(st)) < 4 or min(st) < 25:
            continue
        top = sorted(st)
        lng = nums[st.index(top[-1])]
        if LONGEST[0] <= top[-1] <= LONGEST[1] and 1 <= top[-1] - top[-2] <= 5 and lng != max(nums):
            return nums, st
    return None


def find_collatz(rng):
    """(seed, knobs, info)."""
    seed = rng.randrange(10**9)
    nums, st = pick_nums(rng)
    even = round(rng.uniform(0.11, 0.17), 3)
    knobs = {"nums": nums, "even": even, "odd": round(even * rng.uniform(1.7, 2.3), 3), "mirror": rng.random() < 0.5,
             "M": rng.randrange(500, 1300), "hop": round(rng.uniform(*LENGTH) / max(st), 4), "hue": round(rng.random(), 3)}
    lng = nums[st.index(max(st))]
    return seed, knobs, {"nums": nums, "steps": st, "longest": lng, "length": round(knobs["hop"] * max(st), 1)}


class CollatzShow(FxShow):
    TITLE = TITLE
    ARENA = BOX
    HOOK_Y = 700
    COUNT_Y = 1300

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        super().__init__(sim, intro, theme, beeps)
        self.pos, depth = layout(sim.knobs)
        self.cols = [self.palette(sim.knobs["hue"] + i / 4) for i in range(4)]
        w, h = BOX[2] - BOX[0], BOX[3] - BOX[1]
        self.layer = Image.new("RGB", (w, h), self.th["panel"])
        self.ld = ImageDraw.Draw(self.layer)
        self.top = max(depth.values())
        self.by_depth = {}
        for v, dp in depth.items():
            if v != 1:
                self.by_depth.setdefault(dp, []).append(v)
        self.grown = 0
        self.trail = [0, 0, 0, 0]          # hops already drawn as a bright trail, per racer
        self.big_font = font("seguibl.ttf", 30)

    def xy(self, v):
        x, y = self.pos[v]
        return x - BOX[0], y - BOX[1]

    def decorate(self, img):
        d = ImageDraw.Draw(img)
        d.rounded_rectangle(BOX, radius=40, fill=self.th["panel"], outline=self.th["track"], width=4)

    def grow(self, upto):
        th = self.th
        while self.grown < upto:
            self.grown += 1
            col = blend(th["panel"], self.palette(self.race.knobs["hue"] + 0.6 * self.grown / self.top), 0.62)
            for v in self.by_depth.get(self.grown, ()):
                self.ld.line([self.xy(nxt(v)), self.xy(v)], fill=col, width=2)

    def on_event(self, kind, i, g):
        th, sim = self.th, self.race
        if kind == "go":
            self.pop("GO!", W / 2, 1660, th["hook"])
        elif kind == "break":
            x, y = self.pos[1]
            self.burst(x, y, n=40 if g < 5 else 100, cols=[self.cols[i], th["spark"] or th["hook"]])
            n = sim.knobs["nums"][i]
            if g < 5:
                self.pop(f"{n}: {len(sim.paths[i]) - 1} STEPS", W / 2, 1660, self.cols[i])
                self.kick(shake=2)
            else:
                self.pop(f"{n} IS LAST!", W / 2, 1660, th["up"])
                self.kick(shake=7, punch=0.035)

    def draw(self, img):
        th, sim = self.th, self.race
        self.grow(self.top if sim.t >= GROW else int(self.top * (sim.t / GROW) ** 1.4))
        for i, p in enumerate(sim.paths):                             # the bright trail behind each ball
            done = min(sim.k, len(p) - 1)
            while self.trail[i] < done:
                a, b = p[self.trail[i]], p[self.trail[i] + 1]
                self.ld.line([self.xy(a), self.xy(b)], fill=blend(th["panel"], self.cols[i], 0.8), width=5)
                self.trail[i] += 1
        img.paste(self.layer, BOX[:2])
        d = ImageDraw.Draw(img)
        x1, y1 = self.pos[1]
        d.ellipse([x1 - 16, y1 - 16, x1 + 16, y1 + 16], outline=th["hook"], width=5)
        d.text((x1, y1 + 36), "1", font=self.big_font, fill=th["hook"], anchor="mm", stroke_width=4, stroke_fill=th["ink"])
        for i in range(4):
            if i in sim.order and self.end is not None:
                continue
            a, b, u = sim.where(i)
            (xa, ya), (xb, yb) = self.pos[a], self.pos[b] if b else self.pos[a]
            e = u * u * (3 - 2 * u)
            x, y = xa + (xb - xa) * e, ya + (yb - ya) * e - 18 * 4 * u * (1 - u)
            if i in sim.order:
                continue
            self.ball(img, x, y, self.cols[i], 19)
            lx, ly = LABEL[i]
            d.text((x + lx, y + ly), f"{sim.value(i):,}", font=self.big_font, fill=self.cols[i], anchor="mm",
                   stroke_width=4, stroke_fill=th["ink"])

    def header(self, d):
        th, sim = self.th, self.race
        line = "EVEN: HALVE IT.  ODD: TIMES 3, PLUS 1."
        d.text((W / 2, 300), line, font=fit(d, line, "seguisb.ttf", 44, W - 100), fill=th["hook"], anchor="mm",
               stroke_width=4, stroke_fill=th["ink"])
        for i, n in enumerate(sim.knobs["nums"]):
            x = W * (i + 0.5) / 4
            self.big(d, x, 400, f"{n}", 76, self.cols[i])
            if i in sim.order:
                txt, col = f"{len(sim.paths[i]) - 1} steps", th["up"]
            else:
                txt, col = f"now {sim.value(i):,}", th["text"]
            d.text((x, 470), txt, font=fit(d, txt, "segoeuib.ttf", 34, W / 4 - 16), fill=col, anchor="mm")
            d.text((x, 515), f"step {min(sim.k, len(sim.paths[i]) - 1)}", font=font("segoeuib.ttf", 26),
                   fill=th["dim"], anchor="mm")

    def end_card(self, d, t):
        th, sim = self.th, self.race
        i = sim.order[-1]
        z, hw = self.card(d, t, 1700, 105)
        d.text((W / 2, 1632), "THE LONGEST WAY TO 1", font=font("segoeuib.ttf", int(34 * z)), fill=th["dim"], anchor="mm")
        self.big(d, W / 2, 1700, f"{sim.knobs['nums'][i]}: {len(sim.paths[i]) - 1} STEPS", int(84 * z), self.cols[i])
        if t > 0.5:
            peak = max(sim.paths[i])
            q = f"It climbed as high as {peak:,} on the way. Did you pick it?"
            d.text((W / 2, 1765), q, font=fit(d, q, "segoeuib.ttf", int(30 * z), 2 * hw - 40), fill=th["text"],
                   anchor="mm")

    def hook(self):
        return "WHICH NUMBER TAKES THE MOST STEPS TO REACH 1?"

    def sub(self):
        return "Even: halve it. Odd: times 3, plus 1. " + ", ".join(map(str, self.race.knobs["nums"])) + "?"
