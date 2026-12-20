"""Shark vs swarm: 1 big ball hunts a flock of small ones for 30 seconds. How many survive?

The small balls are boids: they keep apart, match their neighbours' heading, stay together, and flee
the shark when it comes close. The shark chases the nearest ball (it picks a new target 4 times a
second) and gets a little faster and bigger with every catch. The flock splits and flows round it.
The search wants 1 to 14 survivors half the time and a late clean sweep (22 s+) the other half, so the
count stays a real guess. Plain floats and a seeded RNG: seed + knobs in the JSON replay it exactly.
SharkShow draws it.
"""
import math
import random

from PIL import ImageDraw

from gate_draw import blend, fit, font
from gate_fxshow import FxShow
from gate_sim import DT, W

BOX = (70, 610, W - 70, 1600)
R_FISH = 9
SEP, SEE, FLEE = 26.0, 70.0, 210.0
VMAX, VMIN = 330.0, 140.0
MARGIN = 90.0
LIMIT = 30.0
HOLD = 1.2
SURVIVORS = (0, 14)
TITLE = "SHARK VS SWARM"
EXTRA_KEYS = ("theme", "format")


class Shark:
    def __init__(self, seed, knobs, extra=None):
        self.seed, self.knobs = seed, dict(knobs)
        self.extra = dict(extra or {})
        k = self.knobs
        rng = random.Random(seed)
        x0, y0, x1, y1 = BOX
        self.fish = []                                  # [x, y, vx, vy, colour index]
        for i in range(k["n"]):
            a = rng.uniform(0, 2 * math.pi)
            self.fish.append([rng.uniform(x0 + 80, x1 - 80), rng.uniform(y0 + 300, y1 - 80),
                              VMIN * math.cos(a), VMIN * math.sin(a), i % 4])
        self.sx, self.sy = (x0 + x1) / 2, y0 + 90.0
        self.svx, self.svy = 0.0, 60.0
        self.target = None
        self.eaten = 0
        self.t, self.steps = 0.0, 0
        self.ate = []                                   # [(x, y, colour)] this step, for the show
        self.end_at, self.placed, self.done_at = None, False, None

    @property
    def alive(self):
        return len(self.fish)

    def shark_speed(self):
        return self.knobs["speed"] * (1 + self.knobs["grow"] * self.eaten)

    def shark_r(self):
        return min(46.0, 24.0 + 0.22 * self.eaten)

    def move_fish(self):
        k = self.knobs
        x0, y0, x1, y1 = BOX
        cells = {}
        for f in self.fish:
            cells.setdefault((int(f[0] // SEE), int(f[1] // SEE)), []).append(f)
        sx, sy = self.sx, self.sy
        new = []
        for f in self.fish:
            x, y, vx, vy = f[0], f[1], f[2], f[3]
            ax = ay = 0.0
            cx = cy = avx = avy = 0.0
            n = 0
            gx, gy = int(x // SEE), int(y // SEE)
            for i in (gx - 1, gx, gx + 1):
                for j in (gy - 1, gy, gy + 1):
                    for o in cells.get((i, j), ()):
                        if o is f:
                            continue
                        dx, dy = x - o[0], y - o[1]
                        d2 = dx * dx + dy * dy
                        if d2 > SEE * SEE:
                            continue
                        n += 1
                        cx += o[0]
                        cy += o[1]
                        avx += o[2]
                        avy += o[3]
                        if d2 < SEP * SEP:
                            w = (SEP * SEP - d2) / (SEP * SEP) * 9.0
                            ax += dx * w
                            ay += dy * w
            if n:
                ax += (cx / n - x) * k["cohere"] + (avx / n - vx) * k["align"]
                ay += (cy / n - y) * k["cohere"] + (avy / n - vy) * k["align"]
            dx, dy = x - sx, y - sy
            d = math.hypot(dx, dy) or 1.0
            if d < FLEE:
                w = k["fear"] * (1 - d / FLEE) / d
                ax += dx * w
                ay += dy * w
            if x < x0 + MARGIN:
                ax += (x0 + MARGIN - x) * 14
            if x > x1 - MARGIN:
                ax -= (x - x1 + MARGIN) * 14
            if y < y0 + MARGIN:
                ay += (y0 + MARGIN - y) * 14
            if y > y1 - MARGIN:
                ay -= (y - y1 + MARGIN) * 14
            vx += ax * DT
            vy += ay * DT
            s = math.hypot(vx, vy) or 1.0
            if s > VMAX or s < VMIN:
                c = (VMAX if s > VMAX else VMIN) / s
                vx, vy = vx * c, vy * c
            x = min(x1 - R_FISH, max(x0 + R_FISH, x + vx * DT))
            y = min(y1 - R_FISH, max(y0 + R_FISH, y + vy * DT))
            new.append([x, y, vx, vy, f[4]])
        self.fish = new

    def move_shark(self):
        x0, y0, x1, y1 = BOX
        if self.steps % 15 == 1 or self.target is None:
            self.target = min(range(len(self.fish)), key=lambda i: (self.fish[i][0] - self.sx) ** 2
                              + (self.fish[i][1] - self.sy) ** 2)
        f = self.fish[self.target]
        lead = 0.25                                     # aims a little ahead of the ball
        tx, ty = f[0] + f[2] * lead, f[1] + f[3] * lead
        dx, dy = tx - self.sx, ty - self.sy
        d = math.hypot(dx, dy) or 1.0
        sp = self.shark_speed()
        wx, wy = dx / d * sp, dy / d * sp
        turn = min(1.0, self.knobs["turn"] * DT)
        self.svx += (wx - self.svx) * turn
        self.svy += (wy - self.svy) * turn
        r = self.shark_r()
        self.sx = min(x1 - r, max(x0 + r, self.sx + self.svx * DT))
        self.sy = min(y1 - r, max(y0 + r, self.sy + self.svy * DT))

    def step(self):
        self.steps += 1
        self.t = self.steps * DT
        self.ate = []
        events = []
        if self.placed:
            return events
        if self.end_at is not None:
            if self.t >= self.end_at + HOLD:
                self.placed, self.done_at = True, self.t
                events += [("finish", 0, 0), ("podium", -1, 0)]
            return events
        self.move_fish()
        self.move_shark()
        reach = self.shark_r() + R_FISH
        keep = []
        for f in self.fish:
            if (f[0] - self.sx) ** 2 + (f[1] - self.sy) ** 2 < reach * reach:
                self.ate.append((f[0], f[1], f[4]))
            else:
                keep.append(f)
        if self.ate:
            self.fish = keep
            self.target = None
            self.eaten += len(self.ate)
            events.append(("tick", self.eaten % 4, min(5, int(6 * self.eaten / self.knobs["n"]))))
        if not self.fish or self.t >= LIMIT:
            self.end_at = self.t
            events += [("break", 0, 5), ("burst", 0, 0)]
        return events

    def to_dict(self):
        d = {"format": "shark", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            d["results"] = {"survivors": self.alive, "eaten": self.eaten, "end": round(self.end_at, 3),
                            "time": round(self.done_at, 3)}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def make_knobs(rng):
    return {"n": rng.randrange(90, 141), "speed": round(rng.uniform(355, 400), 1), "grow": round(rng.uniform(0.003, 0.005), 4),
            "turn": round(rng.uniform(5.0, 6.5), 2), "fear": round(rng.uniform(1600, 2600), 0),
            "cohere": round(rng.uniform(0.6, 1.4), 2), "align": round(rng.uniform(0.8, 2.0), 2),
            "hue": round(rng.random(), 3)}


def play(seed, knobs):
    sim = Shark(seed, knobs)
    while sim.end_at is None:
        sim.step()
    return sim


def find_shark(rng, tries=10):
    """(seed, knobs, info). Half the time it wants 1 to 14 survivors, half a clean sweep after 22 s or more,
    so regulars can't learn the answer."""
    sweep = rng.random() < 0.5
    best = None
    for _ in range(tries):
        seed, knobs = rng.randrange(10**9), make_knobs(rng)
        sim = play(seed, knobs)
        ok = (sim.alive == 0 and sim.end_at >= 22) if sweep else (1 <= sim.alive <= SURVIVORS[1])
        score = (ok, -abs(sim.alive - 4) - (0 if sim.alive else LIMIT - sim.end_at))
        if best is None or score > best[0]:
            best = (score, seed, knobs, {"balls": knobs["n"], "survivors": sim.alive, "end": round(sim.end_at, 2)})
        if ok:
            break
    return best[1:]


class SharkShow(FxShow):
    TITLE = TITLE
    ARENA = BOX
    HOOK_Y = 720
    COUNT_Y = 1300

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        super().__init__(sim, intro, theme, beeps)
        self.cols = [self.palette(sim.knobs["hue"] + i / 4) for i in range(4)]
        self.shark_col = self.th["down"]

    def decorate(self, img):
        th = self.th
        d = ImageDraw.Draw(img)
        d.rounded_rectangle(BOX, radius=50, fill=th["panel"], outline=th["track"], width=5)

    def on_event(self, kind, i, g):
        th, sim = self.th, self.race
        if kind == "tick":
            for x, y, c in sim.ate:
                self.burst(x, y, n=10, cols=[self.cols[c], th["spark"] or th["hook"]], speed=(120, 380), shock=False)
            self.kick(shake=1.5)
        elif kind == "break":
            if sim.alive:
                self.pop(f"{sim.alive} SURVIVED!", W / 2, 1680, th["up"])
            else:
                self.pop("ALL GONE!", W / 2, 1680, th["down"])
            self.burst(sim.sx, sim.sy, n=60, cols=[self.shark_col, th["spark"] or th["hook"]])
            self.kick(shake=6, punch=0.035)

    def draw(self, img):
        th, sim = self.th, self.race
        d = ImageDraw.Draw(img)
        for x, y, vx, vy, c in sim.fish:                               # a short tail behind each ball
            d.line([x - vx * 0.06, y - vy * 0.06, x, y], fill=blend(th["panel"], self.cols[c], 0.5), width=6)
        if sim.end_at is None or sim.alive:
            for x, y, vx, vy, c in sim.fish:
                self.ball(img, x, y, self.cols[c], R_FISH)
        r = sim.shark_r()
        sp = math.hypot(sim.svx, sim.svy) or 1.0
        ux, uy = sim.svx / sp, sim.svy / sp
        d.line([sim.sx - ux * r * 2.2, sim.sy - uy * r * 2.2, sim.sx, sim.sy],
               fill=blend(th["panel"], self.shark_col, 0.45), width=int(r * 0.9))
        self.ball(img, sim.sx, sim.sy, self.shark_col, int(r))
        d = ImageDraw.Draw(img)
        px, py = -uy, ux                                                # two eyes looking where it swims
        for s in (-1, 1):
            ex, ey = sim.sx + ux * r * 0.45 + px * s * r * 0.38, sim.sy + uy * r * 0.45 + py * s * r * 0.38
            er = max(4, r * 0.2)
            d.ellipse([ex - er, ey - er, ex + er, ey + er], fill="#ffffff")
            d.ellipse([ex + ux * er * 0.4 - er * 0.5, ey + uy * er * 0.4 - er * 0.5,
                       ex + ux * er * 0.4 + er * 0.5, ey + uy * er * 0.4 + er * 0.5], fill="#0b0f1a")

    def header(self, d):
        th, sim = self.th, self.race
        left = max(0.0, LIMIT - sim.t) if sim.end_at is None else max(0.0, LIMIT - sim.end_at)
        line = f"{left:.1f} s LEFT"
        d.text((W / 2, 300), line, font=font("seguisb.ttf", 48), fill=th["hook"], anchor="mm", stroke_width=4,
               stroke_fill=th["ink"])
        self.big(d, W / 2, 420, str(sim.alive), 120, th["text"])
        d.text((W / 2, 515), f"OF {sim.knobs['n']} BALLS STILL ALIVE", font=font("segoeuib.ttf", 34), fill=th["dim"],
               anchor="mm")
        x0, x1, y = W / 2 - 300, W / 2 + 300, 560
        p = min(1.0, (sim.end_at or sim.t) / LIMIT)
        d.rounded_rectangle([x0, y - 8, x1, y + 8], radius=8, fill=th["track"])
        d.rounded_rectangle([x0, y - 8, x0 + max(16, (x1 - x0) * (1 - p)), y + 8], radius=8, fill=th["hook"])

    def end_card(self, d, t):
        th, sim = self.th, self.race
        z, hw = self.card(d, t, 1640, 115)
        if sim.alive:
            top, big, col = "THE SWARM WINS:", f"{sim.alive} SURVIVED", th["up"]
            q = f"The shark ate {sim.eaten} in {LIMIT:.0f} seconds. Did you guess it?"
        else:
            top, big, col = f"ALL {sim.knobs['n']} EATEN IN", f"{sim.end_at:.1f} SECONDS", th["down"]
            q = "Not one ball got away. Did you guess it?"
        d.text((W / 2, 1570), top, font=font("segoeuib.ttf", int(34 * z)), fill=th["dim"], anchor="mm")
        d.text((W / 2, 1640), big, font=fit(d, big, "seguibl.ttf", int(92 * z), 2 * hw - 40), fill=col, anchor="mm",
               stroke_width=6, stroke_fill=th["ink"])
        if t > 0.5:
            d.text((W / 2, 1712), q, font=fit(d, q, "segoeuib.ttf", int(32 * z), 2 * hw - 40), fill=th["text"], anchor="mm")

    def hook(self):
        return f"1 SHARK, {self.race.knobs['n']} BALLS, 30 SECONDS. HOW MANY SURVIVE?"

    def sub(self):
        return "The swarm flees together. The shark speeds up with every catch"
