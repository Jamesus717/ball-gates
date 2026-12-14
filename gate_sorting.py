"""Sorting race: 4 sorting algorithms sort the same balls, one per lane. Which finishes first?

Every lane gets the same number of operations per second (one compare, swap or write each), so the
result is the algorithms' own. What the balls start like (random, nearly sorted, few values) changes who wins.

The simulation (Sorting) is fixed 1/60 s steps from a seed, the input kind, the 4 algorithms and the
speed, so the same JSON always plays the same video. SortingShow draws it. batch.py --format sorting
uses find_sorting(); gate_video.py renders it.
"""
import colorsys
import math
import random

from PIL import Image, ImageDraw

from gate_draw import blend, ease_out, fit, font
from gate_show import SimShow, background
from gate_sim import DT, H, W

N = 44                                  # balls per lane
SLOWEST = 23.0                          # the last lane finishes about then (seconds)
FIRST_MIN = 10.5                        # ... and the first one no sooner than this
MARGIN = (0.25, 3.0)                    # seconds between 1st and 2nd
KINDS = {"random": "RANDOM ORDER", "nearly": "NEARLY SORTED", "few": "ONLY 5 SIZES"}
# no back-to-front start: the algorithms finish in the same order every time, so there is nothing to guess
TICK_GAP = 0.07
TITLE = "SORTING RACE"
HOOK = "WHICH SORT FINISHES FIRST?"
EXTRA_KEYS = ("theme", "format")
PLACES = ["1ST", "2ND", "3RD", "4TH"]


# ---- the algorithms. a = ball ids in their places, key(i) = the size of the ball in place i.
# Each one yields once per operation: (i, j) for the two places it touched, moved = True if balls moved.
def bubble(a, key):
    for end in range(len(a) - 1, 0, -1):
        swapped = False
        for i in range(end):
            yield i, i + 1, False
            if key(i) > key(i + 1):
                a[i], a[i + 1] = a[i + 1], a[i]
                swapped = True
                yield i, i + 1, True
        if not swapped:
            return


def cocktail(a, key):
    lo, hi = 0, len(a) - 1
    while lo < hi:
        for order in (range(lo, hi), range(hi - 1, lo - 1, -1)):
            swapped = False
            for i in order:
                yield i, i + 1, False
                if key(i) > key(i + 1):
                    a[i], a[i + 1] = a[i + 1], a[i]
                    swapped = True
                    yield i, i + 1, True
            if not swapped:
                return
        lo, hi = lo + 1, hi - 1


def insertion(a, key, lo=0, gap=1):
    for i in range(lo + gap, len(a), gap):
        j = i
        while j - gap >= lo:
            yield j - gap, j, False
            if key(j - gap) <= key(j):
                break
            a[j - gap], a[j] = a[j], a[j - gap]
            yield j - gap, j, True
            j -= gap


def shell(a, key):
    for gap in (19, 8, 3, 1):
        for lo in range(gap):
            yield from insertion(a, key, lo, gap)


def selection(a, key):
    for i in range(len(a) - 1):
        low = i
        for j in range(i + 1, len(a)):
            yield low, j, False
            if key(j) < key(low):
                low = j
        if low != i:
            a[i], a[low] = a[low], a[i]
            yield i, low, True


def comb(a, key):
    gap, swapped = len(a), True
    while gap > 1 or swapped:
        gap = max(1, int(gap / 1.3))
        swapped = False
        for i in range(len(a) - gap):
            yield i, i + gap, False
            if key(i) > key(i + gap):
                a[i], a[i + gap] = a[i + gap], a[i]
                swapped = True
                yield i, i + gap, True


def heap(a, key):
    def sift(i, n):
        while 2 * i + 1 < n:
            c = 2 * i + 1
            if c + 1 < n:
                yield c, c + 1, False
                if key(c + 1) > key(c):
                    c += 1
            yield i, c, False
            if key(i) >= key(c):
                return
            a[i], a[c] = a[c], a[i]
            yield i, c, True
            i = c

    for i in range(len(a) // 2 - 1, -1, -1):
        yield from sift(i, len(a))
    for end in range(len(a) - 1, 0, -1):
        a[0], a[end] = a[end], a[0]
        yield 0, end, True
        yield from sift(0, end)


def quick(a, key):
    stack = [(0, len(a) - 1)]
    while stack:
        lo, hi = stack.pop()
        if lo >= hi:
            continue
        mid = (lo + hi) // 2                 # median of 3 as the pivot, so sorted input is no trap
        for i, j in ((lo, mid), (lo, hi), (mid, hi)):
            yield i, j, False
            if key(j) < key(i):
                a[i], a[j] = a[j], a[i]
                yield i, j, True
        pivot, i, j = key(mid), lo, hi
        while i <= j:
            while key(i) < pivot:
                yield i, mid, False
                i += 1
            while key(j) > pivot:
                yield j, mid, False
                j -= 1
            if i <= j:
                if i != j:
                    a[i], a[j] = a[j], a[i]
                    yield i, j, True
                i, j = i + 1, j - 1
        stack += [(lo, j), (i, hi)]


def merge(a, key):
    """Merge sort, shown in place: the ball taken from the right half hops to its spot. Every ball
    placed is one write, as in the real one."""
    def sort(lo, hi):
        if hi - lo < 2:
            return
        m = (lo + hi) // 2
        yield from sort(lo, m)
        yield from sort(m, hi)
        i, j = lo, m
        while i < hi:
            if i < j < hi:
                yield i, j, False
            if j < hi and (i >= j or key(j) < key(i)):
                a.insert(i, a.pop(j))
                yield i, j, True
                j += 1
            else:
                yield i, i, False
            i += 1

    yield from sort(0, len(a))


ALGOS = {"bubble": ("BUBBLE SORT", bubble), "cocktail": ("SHAKER SORT", cocktail),
         "insertion": ("INSERTION SORT", insertion), "selection": ("SELECTION SORT", selection),
         "shell": ("SHELL SORT", shell), "comb": ("COMB SORT", comb), "heap": ("HEAP SORT", heap),
         "quick": ("QUICK SORT", quick), "merge": ("MERGE SORT", merge)}


def make_values(seed, kind):
    """The sizes (1..N) in their starting places: the same for all 4 lanes."""
    rng = random.Random(f"{seed}-{kind}")
    v = list(range(1, N + 1))
    if kind == "random":
        rng.shuffle(v)
    elif kind == "nearly":
        for _ in range(16):
            i = rng.randrange(N - 7)
            j = i + rng.randint(2, 7)
            v[i], v[j] = v[j], v[i]
    else:
        v = [N * (1 + i % 5) // 5 for i in range(N)]
        rng.shuffle(v)
    return v


def count_ops(values, algo):
    a = list(range(len(values)))
    return sum(1 for _ in ALGOS[algo][1](a, lambda i: values[a[i]]))


class Sorting:
    """The simulation. step() = one 1/60 s; events are (kind, lane, level) like the other formats'."""

    def __init__(self, seed, knobs, extra=None):
        self.seed, self.knobs = seed, dict(knobs)
        self.extra = dict(extra or {})
        self.values = make_values(seed, self.knobs["kind"])
        self.names = [ALGOS[k][0] for k in self.knobs["algos"]]
        self.lanes = [list(range(N)) for _ in self.knobs["algos"]]
        self.gens = [ALGOS[k][1](a, lambda i, a=a: self.values[a[i]]) for k, a in zip(self.knobs["algos"], self.lanes)]
        self.touch = [None] * len(self.lanes)        # the 2 places a lane is looking at
        self.done = [None] * len(self.lanes)         # finish time per lane
        self.order = []                              # lanes in finishing order
        self.budget = 0.0
        self.t, self.steps = 0.0, 0
        self.last_tick = -1.0
        self.placed, self.done_at = False, None

    def step(self):
        self.steps += 1
        self.t = self.steps * DT
        if self.placed:
            return []
        events, moved = [], []
        self.budget += self.knobs["rate"] * DT
        todo = int(self.budget)
        self.budget -= todo
        for n, gen in enumerate(self.gens):
            if self.done[n] is not None:
                continue
            for _ in range(todo):
                op = next(gen, None)
                if op is None:
                    self.done[n], self.touch[n] = self.t, None
                    self.order.append(n)
                    events.append(("finish", n, 0) if len(self.order) == 1 else ("break", 0, len(self.order)))
                    events.append(("burst", 0, 0))
                    break
                self.touch[n] = op[:2]
                if op[2]:
                    moved.append((n, self.values[self.lanes[n][op[0]]]))
        if moved and self.t - self.last_tick >= TICK_GAP:
            self.last_tick = self.t
            n, value = moved[self.steps % len(moved)]
            events.append(("tick", n, min(5, (value - 1) * 6 // N)))        # bigger ball, higher note
        if len(self.order) == len(self.lanes):
            self.placed, self.done_at = True, self.t
            events.append(("podium", -1, 0))
        return events

    def to_dict(self):
        d = {"format": "sorting", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            d["results"] = [{"algo": self.knobs["algos"][n], "time": round(self.done[n], 3)} for n in self.order]
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def find_sorting(rng, last_kind=None, tries=600):
    """A close enough race: a clear winner, but nobody finished in the first few seconds.
    last_kind: the previous video's input, not used again. Returns (seed, knobs, info) or None."""
    kind = rng.choice([k for k in KINDS if k != last_kind])
    for _ in range(tries):
        seed = rng.randrange(10**9)
        algos = rng.sample(list(ALGOS), 4)
        values = make_values(seed, kind)
        ops = [count_ops(values, a) for a in algos]
        first, second = sorted(ops)[:2]
        rate = round(max(ops) / SLOWEST, 2)
        if first / rate < FIRST_MIN or not MARGIN[0] <= (second - first) / rate <= MARGIN[1]:
            continue
        knobs = {"kind": kind, "algos": algos, "rate": rate}
        return seed, knobs, {"input": kind, "algos": algos, "winner": algos[ops.index(first)],
                             "length": round(max(ops) / rate, 2)}
    return None


# ---- drawing ---------------------------------------------------------------------------------------------
LANE_TOP, LANE_H = 290, 340
LEFT, RIGHT = 56, W - 56
SLOT = (RIGHT - LEFT) / N
BALL_R = SLOT / 2 - 0.5
BAR = 196                               # height of the biggest ball above the lane's floor
HOP = 0.14                              # seconds a ball takes to jump to its new place
SWEEP = 0.7                             # seconds of the finishing wave


class SortingShow(SimShow):
    CENTRE = (W / 2, LANE_TOP + 2 * LANE_H)

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        super().__init__(sim, intro, theme, beeps)
        th = self.th
        light = th["haze"] == "multiply"
        self.colour = []
        for v in range(N + 1):
            r, g, b = colorsys.hsv_to_rgb(0.83 * (v - 1) / (N - 1), 0.85 if light else 0.68, 0.88 if light else 1.0)
            self.colour.append(f"#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}")
        self.sprites = [self.sprite(c) for c in self.colour]
        self.base = self.make_base()
        n = len(sim.lanes)
        self.slot = [list(range(N)) for _ in range(n)]                  # where each ball was last seen
        self.hops = [{} for _ in range(n)]                              # ball -> [from x, to x, age]
        self.finished = [None] * n                                      # seconds since the lane finished

    def sprite(self, colour):
        s = 4
        d_px = int(math.ceil(BALL_R * 2)) + 2
        big = Image.new("RGBA", (d_px * s, d_px * s), (0, 0, 0, 0))
        d = ImageDraw.Draw(big)
        d.ellipse([s, s, (d_px - 1) * s, (d_px - 1) * s], fill=colour)
        r = d_px * s
        d.ellipse([r * 0.22, r * 0.2, r * 0.48, r * 0.44], fill=blend(colour, "#ffffff", 0.7))
        return big.resize((d_px, d_px), Image.LANCZOS)

    def make_base(self):
        th, sim = self.th, self.race
        img = background(th, sim.seed, TITLE, title_y=130)
        d = ImageDraw.Draw(img)
        for n, name in enumerate(sim.names):
            y = LANE_TOP + n * LANE_H
            c = th["colours"][n]
            d.rounded_rectangle([30, y + 8, W - 30, y + LANE_H - 8], radius=26, fill=th["panel"],
                                outline=blend(th["panel"], c, 0.75), width=4)
            d.ellipse([52, y + 22, 112, y + 82], fill=c, outline=th["badge_ring"], width=3)
            d.text((82, y + 50), str(n + 1), font=font("seguibl.ttf", 40), fill=th["badge_text"], anchor="mm")
            d.text((132, y + 52), name, font=fit(d, name, "seguibl.ttf", 44, 620), fill=th["text"], anchor="lm")
        line = f"START: {KINDS[sim.knobs['kind']]}"
        d.text((W / 2, 232), line, font=fit(d, line, "seguisb.ttf", 40, W - 80), fill=th["hook"], anchor="mm",
               stroke_width=4, stroke_fill=th["ink"])
        return img

    def on_step(self, events):
        sim = self.race
        for n, lane in enumerate(sim.lanes):
            for place, ball in enumerate(lane):
                if self.slot[n][ball] != place:
                    self.hops[n][ball] = [self.x_of(n, ball), place, 0.0]
                    self.slot[n][ball] = place
            if sim.done[n] is not None and self.finished[n] is None:
                self.finished[n] = 0.0
                first = sim.order[0] == n
                self.kick(shake=9 if first else 3, punch=0.035 if first else 0.0)
                if first:
                    self.confetti(W / 2, LANE_TOP + n * LANE_H + 100, 90)

    def update_fx(self, dt):
        super().update_fx(dt)
        for n, hops in enumerate(self.hops):
            for ball in list(hops):
                hops[ball][2] += dt
                if hops[ball][2] >= HOP:
                    del hops[ball]
            if self.finished[n] is not None:
                self.finished[n] += dt

    def x_of(self, n, ball):
        """Where a ball is now, in places (it may be half way through a hop)."""
        hop = self.hops[n].get(ball)
        if not hop:
            return self.slot[n][ball]
        a, b, age = hop
        return a + (b - a) * ease_out(age / HOP)

    def frame(self, alpha=1.0):
        th, sim = self.th, self.race
        img = self.base.copy()
        d = ImageDraw.Draw(img)
        for n, lane in enumerate(sim.lanes):
            y = LANE_TOP + n * LANE_H
            floor = y + LANE_H - 34
            since = self.finished[n]
            touched = sim.touch[n] or ()
            for place, ball in enumerate(lane):                          # the stems first, then the balls on top
                x = LEFT + (self.x_of(n, ball) + 0.5) * SLOT
                h = 14 + BAR * sim.values[ball] / N
                col = blend(th["panel"], self.colour[sim.values[ball]], 0.45)
                if place in touched:
                    col = th["text"]
                d.rectangle([x - 5, floor - h, x + 5, floor], fill=col)
            for place, ball in enumerate(lane):
                at = self.x_of(n, ball)
                x = LEFT + (at + 0.5) * SLOT
                h = 14 + BAR * sim.values[ball] / N
                jump = 0.0
                hop = self.hops[n].get(ball)
                if hop:
                    jump = math.sin(math.pi * min(1.0, hop[2] / HOP)) * min(46, 12 + 3 * abs(hop[1] - hop[0]))
                lit = False
                if since is not None:                                    # a wave runs along a finished lane
                    w = (since - SWEEP * place / N) / 0.22
                    if 0 < w < 1:
                        jump, lit = 34 * math.sin(math.pi * w), True
                spr = self.sprites[sim.values[ball]]
                img.paste(spr, (int(x - spr.width / 2), int(floor - h - spr.height / 2 - jump)), spr)
                if lit:
                    r = BALL_R * 0.6
                    d.ellipse([x - r, floor - h - jump - r, x + r, floor - h - jump + r], fill="#ffffff")
            if since is not None:
                place = sim.order.index(n)
                s = 1 + 0.5 * (1 - ease_out(since / 0.2))
                d.text((W - 56, y + 52), f"{PLACES[place]}  {sim.done[n]:.1f}s", font=font("seguibl.ttf", int(48 * s)),
                       fill=th["hook"] if place == 0 else th["dim"], anchor="rm", stroke_width=4, stroke_fill=th["ink"])
        self.draw_sparks(d)
        if self.end is not None and self.end > 0.9:
            self.end_card(d, self.end - 0.9)
        if self.f < self.intro_frames:
            self.intro_text(img, HOOK, "PICK 1, 2, 3 OR 4!  Same speed for all.", 700)
        return self.camera(img)

    def end_card(self, d, t):
        th, sim = self.th, self.race
        k = self.card(d, 700, 1240, t)
        first = sim.order[0]
        self.big(d, 800, f"{sim.names[first]}", int(96 * k), th["hook"])
        self.big(d, 900, "WINS!", int(96 * k), th["hook"])
        for place, n in enumerate(sim.order[1:], 1):
            line = f"{PLACES[place]}   {sim.names[n]}   {sim.done[n]:.1f}s"
            d.text((W / 2, 920 + 70 * place), line, font=fit(d, line, "segoeuib.ttf", int(44 * k), W - 180),
                   fill=th["text"], anchor="mm")
        if t > 0.5:
            q = "Did you pick it? Comment below!"
            d.text((W / 2, 1190), q, font=fit(d, q, "segoeuib.ttf", 34, W - 180), fill=th["dim"], anchor="mm")
