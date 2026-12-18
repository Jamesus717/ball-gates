"""Lava floor: 10 identical balls bounce on a floor of 12 tiles. One by one a tile (random order, flashing for a
second first) drops into the lava; any ball over the gap falls in. Last ball standing wins.

Fair by construction: every ball is the same size and mass and starts at the same height with the same energy;
only the direction of the first kick (random per seed) and the colour/number slot differ. Which balls are over a tile when it
goes is down to the bounces, so nobody can be sure of the winner until the floor is nearly gone. The seed search
keeps 14 to 32 s runs where the last two balls burn within 3 s. Lava (the simulation) has no drawing: seed + knobs in the JSON replay it exactly.
LavaShow draws it at 1080x1920.
"""
import math
import random

from PIL import ImageDraw

from gate_draw import blend, font
from gate_fxshow import FxShow
from gate_sim import DT, W

BOX = (90, 640, W - 90, 1560)           # arena: x0, y0, x1, y1 (y1 = top of the floor tiles)
N, R, TILES = 10, 32, 12
G, REST, SUB = 1500.0, 0.97, 4          # gravity px/s2, bounce, physics steps per frame
FIRST, WARN = 3.5, 1.1                  # first tile goes at 3.5 s; a tile flashes for 1.1 s before it goes
GAP = (1.2, 1.9)                        # seconds between tiles
PIT = 70                                # a ball this far under the floor line has burned
LEN_RANGE = (14.0, 32.0)
TICK_GAP = 0.09
TITLE = "LAST BALL STANDING"
EXTRA_KEYS = ("theme", "format")


class Lava:
    def __init__(self, seed, knobs, extra=None):
        self.seed, self.knobs, self.extra = seed, dict(knobs), dict(extra or {})
        rng = random.Random(seed)
        x0, y0, x1, _ = BOX
        gap = (x1 - x0 - 2 * R) / (N - 1)
        slots = list(range(N))
        rng.shuffle(slots)                                  # which ball number starts in which place
        self.b = [[x0 + R + gap * slots[i], y0 + R + 8, *self.kick(rng)] for i in range(N)]
        order = list(range(TILES))
        rng.shuffle(order)
        self.drops = [(round(FIRST + k * self.knobs["gap"], 3), order[k]) for k in range(TILES - 1)]   # the last tile stays
        self.tw = (x1 - x0) / TILES
        self.gone, self.next_drop = set(), 0
        self.alive, self.out = list(range(N)), []          # out: (ball, time it burned)
        self.t, self.steps, self.last_tick = 0.0, 0, -1.0
        self.winner, self.placed, self.done_at = None, False, None

    @staticmethod
    def kick(rng):
        """The same speed for every ball, in a random direction."""
        a = rng.uniform(0, 2 * math.pi)
        return 600 * math.cos(a), 600 * math.sin(a)

    def warning(self):
        """{tile: 0..1 how close it is to dropping} for the tiles flashing now."""
        return {tl: 1 - (t - self.t) / WARN for t, tl in self.drops[self.next_drop:] if t - self.t < WARN}

    def step(self):
        self.steps += 1
        self.t = self.steps * DT
        events = []
        if self.placed:
            return events
        x0, y0, x1, y1 = BOX
        if self.next_drop < len(self.drops) and self.t >= self.drops[self.next_drop][0]:
            self.gone.add(self.drops[self.next_drop][1])
            events += [("crack", self.drops[self.next_drop][1], 0), ("vs", 0, 0)]
            self.next_drop += 1
        h, hit = DT / SUB, 0.0
        for _ in range(SUB):
            for i in self.alive:
                b = self.b[i]
                b[3] += G * h
                b[0] += b[2] * h
                b[1] += b[3] * h
                if b[0] < x0 + R or b[0] > x1 + 0 - R:
                    b[0], b[2] = min(max(b[0], x0 + R), x1 - R), -b[2] * REST
                if b[1] < y0 + R:
                    b[1], b[3] = y0 + R, -b[3] * REST
                elif y1 - R < b[1] < y1 - R + 14 and b[3] > 0 and int((b[0] - x0) / self.tw) not in self.gone:
                    b[1], b[3], hit = y1 - R, -b[3] * REST, max(hit, b[3])
            for a in range(len(self.alive)):
                for c in range(a + 1, len(self.alive)):
                    p, q = self.b[self.alive[a]], self.b[self.alive[c]]
                    dx, dy = q[0] - p[0], q[1] - p[1]
                    dist = math.hypot(dx, dy) or 1e-6
                    if dist < 2 * R:
                        nx, ny, push = dx / dist, dy / dist, (2 * R - dist) / 2
                        p[0] -= nx * push; p[1] -= ny * push; q[0] += nx * push; q[1] += ny * push
                        j = (q[2] - p[2]) * nx + (q[3] - p[3]) * ny
                        if j < 0:
                            p[2] += j * nx; p[3] += j * ny; q[2] -= j * nx; q[3] -= j * ny
        if hit > 500 and self.t - self.last_tick >= TICK_GAP:
            self.last_tick = self.t
            events.append(("tick", int(self.t * 7) % 4, min(5, int(hit / 450))))
        for i in [i for i in self.alive if self.b[i][1] > y1 + PIT]:
            self.alive.remove(i)
            self.out.append((i, round(self.t, 3)))
            events += [("break", i, min(5, len(self.out) // 2)), ("burst", i, 0)]
        if len(self.alive) <= 1:
            self.winner = self.alive[0] if self.alive else self.out[-1][0]
            self.placed, self.done_at = True, self.t
            events += [("finish", self.winner, 0), ("podium", self.winner, 0)]
        return events

    def to_dict(self):
        d = {"format": "lava", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            d["results"] = {"winner": self.winner + 1, "burn_times": [t for _, t in self.out], "time": round(self.done_at, 3)}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def find_lava(rng, tries=200):
    """(seed, knobs, info): a 14 to 32 s run."""
    for _ in range(tries):
        seed, knobs = rng.randrange(10**9), {"gap": round(rng.uniform(*GAP), 2)}
        sim = Lava(seed, knobs)
        while not sim.placed and sim.t < LEN_RANGE[1] + 5:
            sim.step()
        if sim.placed and LEN_RANGE[0] <= sim.t <= LEN_RANGE[1] and len(sim.out) > 1 and sim.out[-1][1] - sim.out[-2][1] <= 3.0:
            return seed, knobs, {"balls": N, "winner": sim.winner + 1, "length": round(sim.t, 2), "tiles": TILES,
                                 "last_gap": round(sim.out[-1][1] - sim.out[-2][1], 2)}
    return None


class LavaShow(FxShow):
    TITLE = TITLE
    ARENA = (BOX[0], 560, BOX[2], BOX[3] + 150)
    HOOK_Y = 900
    COUNT_Y = 1330

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        super().__init__(sim, intro, theme, beeps)
        self.cols = [self.palette(i / N * 0.999) for i in range(N)]

    def decorate(self, img):
        x0, y0, x1, y1 = BOX
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([x0 - 10, y0 - 10, x1 + 10, y1 + 150], radius=24, fill=self.th["panel"], outline=self.th["track"], width=6)
        d.rectangle([x0, y1 + 60, x1, y1 + 140], fill="#e8420f")

    def on_event(self, kind, i, g):
        sim, th = self.race, self.th
        if kind == "crack":
            x0, _, _, y1 = BOX
            self.burst(x0 + (i + 0.5) * sim.tw, y1 + 20, n=24, cols=["#ff8a1f", th["dim"], th["spark"]], shock=False)
        elif kind == "burst":
            self.burst(sim.b[i][0], BOX[3] + 50, n=36, cols=[self.cols[i], "#ff8a1f", th["spark"]])
            self.kick(shake=3 if len(sim.alive) > 2 else 8)
            if len(sim.alive) == 2:
                self.pop("FINAL TWO!", W / 2, 960, th["hook"])
        elif kind == "finish":
            self.burst(sim.b[i][0], sim.b[i][1], n=60, cols=[self.cols[i], th["hook"], th["spark"]])
            self.pop(f"#{i + 1} SURVIVES!", W / 2, 1000, self.cols[i])
            self.kick(shake=10, punch=0.04)

    def draw(self, img):
        sim, th = self.race, self.th
        d = ImageDraw.Draw(img)
        x0, _, _, y1 = BOX
        warn = sim.warning()
        for tl in range(TILES):
            if tl in sim.gone:
                continue
            col = blend(th["dim"], "#ff5a1f", warn[tl]) if tl in warn else th["dim"]
            if tl in warn and int(warn[tl] * 9) % 2:
                col = "#ffd54a"
            d.rounded_rectangle([x0 + tl * sim.tw + 3, y1, x0 + (tl + 1) * sim.tw - 3, y1 + 56], radius=8, fill=col)
        wave = [(x, y1 + 70 + 6 * math.sin(x / 40 + self.clock * 3)) for x in range(int(x0), int(BOX[2]) + 1, 15)]
        d.line(wave, fill="#ffb347", width=8)
        for i in sim.alive:
            x, y = sim.b[i][0], sim.b[i][1]
            self.ball(img, x, y, self.cols[i], R)
            d.text((x, y), str(i + 1), font=font("seguibl.ttf", 34), fill=th["text"], anchor="mm", stroke_width=3,
                   stroke_fill=th["ink"])

    def header(self, d):
        th, sim = self.th, self.race
        self.big(d, W / 2, 390, f"{len(sim.alive)} LEFT", 120, th["text"])
        d.text((W / 2, 495), f"{TILES - len(sim.gone)} TILES LEFT", font=font("seguisb.ttf", 40), fill=th["down"], anchor="mm",
               stroke_width=4, stroke_fill=th["ink"])

    def end_card(self, d, t):
        th, sim = self.th, self.race
        z, hw = self.card(d, t, 1090, 190)
        d.text((W / 2, 990), "LAST BALL STANDING", font=font("segoeuib.ttf", int(40 * z)), fill=th["dim"], anchor="mm")
        self.big(d, W / 2, 1100, f"BALL #{sim.winner + 1}", int(150 * z), self.cols[sim.winner])
        if t > 0.5:
            d.text((W / 2, 1200), f"survived {sim.done_at:.1f} s over the lava", font=font("segoeuib.ttf", int(44 * z)),
                   fill=th["text"], anchor="mm")

    def hook(self):
        return f"{N} BALLS, THE FLOOR IS GOING. WHICH ONE SURVIVES?"

    def sub(self):
        return "Pick a number!"
