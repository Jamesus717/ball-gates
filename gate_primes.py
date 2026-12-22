"""Prime spiral (Ulam): a ball walks a square spiral; only primes keep their ball. How many are left?

The numbers start in the middle and spiral out (start number s: 1, or 41, 17, 11...). The ball walks
the spiral cell by cell; a prime leaves a coloured ball, any other number only a faint dot. The first
numbers go one at a time, then faster and faster (a power curve that lands on the last cell at the
planned time). Then the longest diagonal line of primes in a row lights up: primes like to line up on
diagonals, and with s = 41 one diagonal holds 40 in a row (Euler's n^2 + n + 41).
Primes (the simulation) has no drawing: seed + knobs in the JSON replay it exactly. PrimesShow draws it.
"""
import math

from PIL import Image, ImageDraw

from gate_draw import blend, fit, font
from gate_fxshow import FxShow
from gate_sim import DT, W

BOX = (70, 620, W - 70, 1560)      # the spiral's square (940 px)
SLOW = 14                          # numbers shown one at a time
HOP0, HOP_K, HOP_MIN = 0.42, 0.88, 0.12
P = 2.4
LENGTH = (22.0, 27.0)
LINE_AT = 0.7                      # seconds after the last cell when the longest line lights up
HOLD = 2.6
STARTS = (1, 1, 41, 41, 17, 11, 5)
TITLE = "PRIME SPIRAL"
EXTRA_KEYS = ("theme", "format")


def sieve(n):
    ok = bytearray([1]) * (n + 1)
    ok[0:2] = b"\x00\x00"
    for i in range(2, int(n ** 0.5) + 1):
        if ok[i]:
            ok[i * i::i] = bytearray(len(range(i * i, n + 1, i)))
    return ok


def spiral(n, turn=0, mirror=False):
    """The n*n cells (col, row) in spiral order from the middle."""
    x = y = n // 2
    out = [(x, y)]
    dirs = ((1, 0), (0, -1), (-1, 0), (0, 1))
    leg, d = 1, 0
    while len(out) < n * n:
        for _ in range(2):
            dx, dy = dirs[(d + turn) % 4]
            for _ in range(leg):
                x, y = x + dx, y + dy
                if len(out) < n * n:
                    out.append((n - 1 - x if mirror else x, y))
            d += 1
        leg += 1
    return out


def longest_line(n, cells, prime):
    """(length, first cell, last cell) of the longest diagonal run of primes."""
    grid = {c: prime[i] for i, c in enumerate(cells)}
    best = (0, None, None)
    for dx, dy in ((1, 1), (1, -1)):
        for c, p in grid.items():
            if not p or grid.get((c[0] - dx, c[1] - dy)):
                continue                                  # only start at the first cell of a run
            k, e = 1, c
            while grid.get((e[0] + dx, e[1] + dy)):
                e = (e[0] + dx, e[1] + dy)
                k += 1
            if k > best[0]:
                best = (k, c, e)
    return best


class Primes:
    def __init__(self, seed, knobs, extra=None):
        self.seed, self.knobs = seed, dict(knobs)
        self.extra = dict(extra or {})
        k = self.knobs
        self.n, self.s = k["n"], k["start"]
        self.N = self.n * self.n
        ok = sieve(self.s + self.N)
        self.prime = [ok[self.s + i] for i in range(self.N)]
        self.cells = spiral(self.n, k["turn"], k["mirror"])
        self.line = longest_line(self.n, self.cells, self.prime)
        self.T = k["length"]
        self.slow_end = sum(max(HOP_MIN, HOP0 * HOP_K ** i) for i in range(SLOW))
        self.t, self.steps = 0.0, 0
        self.count = self.primes = 0
        self.new = []                       # indexes placed this step, for the show
        self.full_at, self.line_at, self.placed, self.done_at = None, None, False, None
        self.last_tick = -1.0

    def target(self, t):
        if t < self.slow_end:
            c, acc = 0, 0.0
            while c < SLOW and acc + max(HOP_MIN, HOP0 * HOP_K ** c) <= t:
                acc += max(HOP_MIN, HOP0 * HOP_K ** c)
                c += 1
            return c
        u = min(1.0, (t - self.slow_end) / (self.T - self.slow_end))
        return SLOW + int((self.N - SLOW) * u ** P)

    def hop_share(self):
        """How far the ball is from the last placed cell to the next (slow part only)."""
        if self.count >= SLOW:
            return 0.0
        acc = sum(max(HOP_MIN, HOP0 * HOP_K ** i) for i in range(self.count))
        ln = max(HOP_MIN, HOP0 * HOP_K ** self.count)
        return max(0.0, min(1.0, (self.t - acc) / ln))

    def step(self):
        self.steps += 1
        self.t = self.steps * DT
        self.new = []
        events = []
        if self.placed:
            return events
        if self.full_at is not None:
            if self.line_at is None and self.t >= self.full_at + LINE_AT:
                self.line_at = self.t
                events += [("break", 0, 5), ("burst", 0, 0)]
            elif self.line_at is not None and self.t >= self.line_at + HOLD:
                self.placed, self.done_at = True, self.t
                events += [("finish", 0, 0), ("podium", -1, 0)]
            return events
        goal = min(self.N, self.target(self.t))
        while self.count < goal:
            if self.prime[self.count]:
                self.primes += 1
            self.new.append(self.count)
            if self.count < SLOW:
                events.append(("tick", self.count % 4, 4 if self.prime[self.count] else 0))
                if self.prime[self.count]:
                    events.append(("prime", self.count, 0))
            self.count += 1
        if self.count > SLOW and self.new and self.t - self.last_tick >= 0.1:
            self.last_tick = self.t
            events.append(("tick", self.count % 4, min(5, int(6 * self.count / self.N))))
        if self.count >= self.N:
            self.full_at = self.t
            events.append(("crack", 0, 0))
        return events

    def to_dict(self):
        d = {"format": "primes", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            d["results"] = {"primes": self.primes, "numbers": self.N, "line": self.line[0],
                            "time": round(self.done_at, 3)}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def find_primes(rng, avoid=()):
    """(seed, knobs, info). Every start works; avoid = starts used lately (where there's another)."""
    starts = [s for s in STARTS if s not in avoid] or list(STARTS)
    knobs = {"start": rng.choice(starts), "n": rng.choice((61, 71, 81, 91)), "turn": rng.randrange(4),
             "mirror": rng.random() < 0.5, "length": round(rng.uniform(*LENGTH), 2), "hue": round(rng.random(), 3)}
    seed = rng.randrange(10**9)
    sim = Primes(seed, knobs)
    return seed, knobs, {"start": knobs["start"], "numbers": sim.N, "primes": sum(sim.prime), "line": sim.line[0]}


class PrimesShow(FxShow):
    TITLE = TITLE
    ARENA = BOX
    HOOK_Y = 700
    COUNT_Y = 1300

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        super().__init__(sim, intro, theme, beeps)
        self.c = (BOX[2] - BOX[0] - 20) / sim.n
        w, h = BOX[2] - BOX[0], BOX[3] - BOX[1]
        self.layer = Image.new("RGB", (w, h), self.th["panel"])
        self.ld = ImageDraw.Draw(self.layer)
        self.dot = blend(self.th["panel"], self.th["dim"], 0.35)
        self.verdict = None                 # (text, colour, age) of the latest slow number

    def xy(self, i):
        x, y = self.race.cells[i]
        return BOX[0] + 10 + (x + 0.5) * self.c, BOX[1] + 10 + (y + 0.5) * self.c

    def colour(self, i):
        return self.palette(self.race.knobs["hue"] + 0.75 * math.sqrt(i / self.race.N))

    def decorate(self, img):
        d = ImageDraw.Draw(img)
        d.rounded_rectangle(BOX, radius=30, fill=self.th["panel"], outline=self.th["track"], width=4)

    def on_event(self, kind, i, g):
        th, sim = self.th, self.race
        if kind == "prime":
            x, y = self.xy(i)
            self.burst(x, y, n=14, cols=[self.colour(i)], speed=(120, 360), shock=False)
        elif kind == "crack":
            self.kick(shake=2, punch=0.012)
        elif kind == "break":
            n, a, b = sim.line
            (x0, y0), (x1, y1) = self.cell_xy(a), self.cell_xy(b)
            self.burst((x0 + x1) / 2, (y0 + y1) / 2, n=90, cols=th["colours"] + [th["spark"] or th["hook"]])
            self.pop(f"{n} PRIMES IN A LINE!", W / 2, 1650, th["up"])
            self.kick(shake=6, punch=0.03)

    def cell_xy(self, c):
        return BOX[0] + 10 + (c[0] + 0.5) * self.c, BOX[1] + 10 + (c[1] + 0.5) * self.c

    def draw(self, img):
        th, sim = self.th, self.race
        r = self.c * 0.44
        rd = max(1.0, self.c * 0.12)
        for i in sim.new:
            x, y = self.xy(i)
            x, y = x - BOX[0], y - BOX[1]
            if sim.prime[i]:
                self.ld.ellipse([x - r, y - r, x + r, y + r], fill=self.colour(i))
            else:
                self.ld.ellipse([x - rd, y - rd, x + rd, y + rd], fill=self.dot)
            if i < SLOW:
                self.verdict = (f"{sim.s + i}", self.colour(i) if sim.prime[i] else th["dim"],
                                "PRIME!" if sim.prime[i] else "not prime")
        sim.new = []
        img.paste(self.layer, BOX[:2])
        d = ImageDraw.Draw(img)
        if sim.line_at is not None:                                   # the longest diagonal, glowing
            n, a, b = sim.line
            (x0, y0), (x1, y1) = self.cell_xy(a), self.cell_xy(b)
            pulse = 0.5 + 0.5 * math.sin((sim.t - sim.line_at) * 9)
            d.line([x0, y0, x1, y1], fill=th["hook"], width=int(self.c * 0.9 + 4 * pulse))
            for p in (a, b):
                x, y = self.cell_xy(p)
                d.ellipse([x - self.c, y - self.c, x + self.c, y + self.c], outline=th["up"], width=4)
        if sim.full_at is None and sim.count < sim.N:
            i = max(0, sim.count - 1)
            x, y = self.xy(i)
            if sim.count < SLOW:
                nx, ny = self.xy(sim.count)
                u = sim.hop_share()
                e = u * u * (3 - 2 * u)
                x, y = x + (nx - x) * e, y + (ny - y) * e - 30 * 4 * u * (1 - u)
            self.ball(img, x, y, th["text"], max(9, int(self.c * 0.7)))

    def header(self, d):
        th, sim = self.th, self.race
        line = "ONLY PRIME NUMBERS KEEP THEIR BALL"
        d.text((W / 2, 300), line, font=fit(d, line, "seguisb.ttf", 46, W - 100), fill=th["hook"], anchor="mm",
               stroke_width=4, stroke_fill=th["ink"])
        if sim.count <= SLOW and self.verdict:
            num, col, word = self.verdict
            self.big(d, W / 2, 415, num, 120, col)
            d.text((W / 2, 510), word, font=font("seguibl.ttf", 44), fill=col, anchor="mm", stroke_width=4,
                   stroke_fill=th["ink"])
        else:
            self.big(d, W / 2, 415, f"{sim.primes:,}", 120, th["text"])
            d.text((W / 2, 505), "PRIMES", font=font("segoeuib.ttf", 34), fill=th["dim"], anchor="mm")
            d.text((W / 2, 550), f"in {sim.count:,} numbers", font=font("segoeuib.ttf", 30), fill=th["dim"], anchor="mm")

    def end_card(self, d, t):
        th, sim = self.th, self.race
        z, hw = self.card(d, t, 1680, 110)
        d.text((W / 2, 1610), f"OUT OF {sim.N:,} NUMBERS", font=font("segoeuib.ttf", int(36 * z)), fill=th["dim"],
               anchor="mm")
        self.big(d, W / 2, 1682, f"{sim.primes:,} PRIMES", int(92 * z), th["hook"])
        if t > 0.5:
            q = f"Longest line: {sim.line[0]} in a row. How close was your guess?"
            d.text((W / 2, 1750), q, font=fit(d, q, "segoeuib.ttf", int(32 * z), 2 * hw - 40), fill=th["text"],
                   anchor="mm")

    def hook(self):
        return f"ONLY PRIMES KEEP THEIR BALL. HOW MANY OUT OF {self.race.N:,}?"

    def sub(self):
        s = self.race.s
        return f"Numbers {s:,} to {s + self.race.N - 1:,} spiral out from the middle."
