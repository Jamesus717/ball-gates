"""Funnel race: 4 identical balls spiral down a funnel (seen from above). First one down the hole wins.

Fair by construction: the balls are the same size and weight and start the same distance from the middle, evenly
spaced round the rim; each gets a different sideways push drawn from the same range, and which colour gets which
push is shuffled by the seed. The funnel pulls every ball in (constant pull + a little drag) but a ball with more
spin takes a wider path, so the winner is not the one that looks the fastest. The seed search keeps runs of 9 to
22 s where first and second drop within 0.4 s. Funnel (the simulation) has no drawing: seed + knobs in the JSON
replay it exactly. FunnelShow draws it at 1080x1920.
"""
import math
import random

from PIL import ImageDraw

import gate_draw as gd
from gate_draw import blend, font
from gate_fxshow import FxShow
from gate_sim import DT, W

N, R = 4, 30
CX, CY, RO, RH = W / 2, 1160, 440, 52        # funnel centre, rim radius, hole radius (px)
START = 400                                  # every ball starts this far from the middle
PULL, DRAG, SUB = 330.0, 0.07, 4             # pull to the middle px/s2, drag per s
SPIN = (150, 300)                            # sideways push range, px/s
AFTER = 1.6
LEN_RANGE, CLOSE = (9.0, 22.0), 0.4
TICK_GAP = 0.2
TITLE = "WHICH BALL DROPS FIRST?"
EXTRA_KEYS = ("theme", "format")


class Funnel:
    def __init__(self, seed, knobs, extra=None):
        self.seed, self.knobs, self.extra = seed, dict(knobs), dict(extra or {})
        a0 = random.Random(seed).uniform(0, 2 * math.pi)
        self.b = []
        for i in range(N):
            a = a0 + i * 2 * math.pi / N
            v = self.knobs["spin"][i]
            self.b.append([CX + START * math.cos(a), CY + START * math.sin(a), -v * math.sin(a), v * math.cos(a)])
        self.finish = {}
        self.t, self.steps, self.last_tick = 0.0, 0, -1.0
        self.winner, self.placed, self.done_at = None, False, None

    def radius(self, i):
        return math.hypot(self.b[i][0] - CX, self.b[i][1] - CY)

    def order(self):
        return sorted(range(N), key=lambda i: (self.finish.get(i, 1e9), self.radius(i)))

    def step(self):
        self.steps += 1
        self.t = self.steps * DT
        events = []
        if self.placed:
            return events
        h = DT / SUB
        for _ in range(SUB):
            for i in range(N):
                if i in self.finish:
                    continue
                b = self.b[i]
                dx, dy = b[0] - CX, b[1] - CY
                r = math.hypot(dx, dy) or 1e-6
                k = 1 - DRAG * h
                b[2], b[3] = (b[2] - PULL * dx / r * h) * k, (b[3] - PULL * dy / r * h) * k
                b[0] += b[2] * h
                b[1] += b[3] * h
            live = [i for i in range(N) if i not in self.finish]
            for a in range(len(live)):
                for c in range(a + 1, len(live)):
                    p, q = self.b[live[a]], self.b[live[c]]
                    dx, dy = q[0] - p[0], q[1] - p[1]
                    dist = math.hypot(dx, dy) or 1e-6
                    if dist < 2 * R:
                        nx, ny, push = dx / dist, dy / dist, (2 * R - dist) / 2
                        p[0] -= nx * push; p[1] -= ny * push; q[0] += nx * push; q[1] += ny * push
                        j = (q[2] - p[2]) * nx + (q[3] - p[3]) * ny
                        if j < 0:
                            p[2] += j * nx; p[3] += j * ny; q[2] -= j * nx; q[3] -= j * ny
        if self.t - self.last_tick >= TICK_GAP:
            self.last_tick = self.t
            lowest = min(self.radius(i) for i in range(N) if i not in self.finish) if len(self.finish) < N else RO
            events.append(("tick", int(self.t / TICK_GAP) % 4, min(5, int(6 * (1 - lowest / START)))))
        for i in range(N):
            if i not in self.finish and self.radius(i) < RH:
                self.finish[i] = round(self.t, 3)
                events.append(("finish", i, 0) if len(self.finish) == 1 else ("break", i, 5 - min(4, len(self.finish))))
        if self.finish and self.winner is None:
            self.winner = min(self.finish, key=self.finish.get)
        if self.winner is not None and (len(self.finish) == N or self.t - self.finish[self.winner] >= AFTER):
            self.placed, self.done_at = True, self.t
            events.append(("podium", self.winner, 0))
        return events

    def to_dict(self):
        d = {"format": "funnel", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            d["results"] = {"winner": self.winner + 1, "finish": {str(i + 1): t for i, t in sorted(self.finish.items())},
                            "time": round(self.done_at, 3)}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def find_funnel(rng, tries=300):
    """(seed, knobs, info): first and second drop within 0.4 s, first after 9 to 22 s."""
    for _ in range(tries):
        seed = rng.randrange(10**9)
        knobs = {"spin": [round(rng.uniform(*SPIN)) for _ in range(N)]}
        sim = Funnel(seed, knobs)
        while len(sim.finish) < 2 and sim.t < LEN_RANGE[1]:
            sim.step()
        if len(sim.finish) >= 2:
            ts = sorted(sim.finish.values())
            if LEN_RANGE[0] <= ts[0] and ts[1] - ts[0] <= CLOSE:
                return seed, knobs, {"balls": N, "winner": min(sim.finish, key=sim.finish.get) + 1, "length": round(ts[0], 2),
                                     "margin": round(ts[1] - ts[0], 2)}
    return None


class FunnelShow(FxShow):
    TITLE = TITLE
    ARENA = (CX - RO - 40, CY - RO - 40, CX + RO + 40, CY + RO + 40)
    HOOK_Y = 900
    COUNT_Y = 1450

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        self.trails = [[] for _ in range(N)]
        super().__init__(sim, intro, theme, beeps)
        self.cols = list(self.th["colours"])

    def decorate(self, img):
        th = self.th
        d = ImageDraw.Draw(img)
        for k in range(16):                                    # rings get darker towards the hole: the funnel's depth
            r = RO * (1 - k / 16) + 0
            d.ellipse([CX - r, CY - r, CX + r, CY + r], fill=blend(th["panel"], th["ink"], 0.6 * k / 16),
                      outline=blend(th["track"], th["panel"], k / 16), width=3)
        d.ellipse([CX - RH, CY - RH, CX + RH, CY + RH], fill=th["ink"], outline=th["hook"], width=8)
        d.ellipse([CX - RO, CY - RO, CX + RO, CY + RO], outline=th["dim"], width=8)

    def on_event(self, kind, i, g):
        th = self.th
        if kind in ("finish", "break"):
            self.burst(CX, CY, n=50 if kind == "finish" else 14, cols=[self.cols[i], th["hook"], th["spark"]])
            if kind == "finish":
                self.pop(f"#{i + 1} DROPS FIRST!", W / 2, 1000, self.cols[i])
                self.kick(shake=9, punch=0.04)

    def draw(self, img):
        sim, th = self.race, self.th
        d = ImageDraw.Draw(img)
        if self.f > self.intro_frames:
            for i in range(N):
                if i not in sim.finish:
                    self.trails[i].append((sim.b[i][0], sim.b[i][1]))
                    del self.trails[i][:-30]
        for i in range(N):
            tr = self.trails[i]
            for k in range(1, len(tr)):
                d.line([tr[k - 1], tr[k]], fill=blend(th["panel"], self.cols[i], 0.55 * k / len(tr)), width=int(3 + 9 * k / len(tr)))
        for i in range(N):
            if i in sim.finish:
                continue
            r = max(8, int(R * (0.6 + 0.4 * min(1.0, sim.radius(i) / START))))        # smaller the deeper it is
            self.ball(img, sim.b[i][0], sim.b[i][1], self.cols[i], r)
            d.text((sim.b[i][0], sim.b[i][1]), str(i + 1), font=font("seguibl.ttf", int(r * 1.0)), fill=th["text"], anchor="mm",
                   stroke_width=3, stroke_fill=th["ink"])

    def header(self, d):
        th, sim = self.th, self.race
        lead = sim.order()[0]
        self.big(d, W / 2, 390, f"#{lead + 1} IS DEEPEST", 96, self.cols[lead])
        d.text((W / 2, 495), f"{sim.t:.1f} s" if self.f > self.intro_frames else "PICK 1, 2, 3 OR 4!", font=font("seguisb.ttf", 44),
               fill=th["hook"], anchor="mm", stroke_width=4, stroke_fill=th["ink"])

    def end_card(self, d, t):
        th, sim = self.th, self.race
        z, hw = self.card(d, t, 1620, 130)
        d.text((W / 2, 1555), "FIRST DOWN THE HOLE", font=font("segoeuib.ttf", int(34 * z)), fill=th["dim"], anchor="mm")
        self.big(d, W / 2, 1625, f"BALL #{sim.winner + 1}", int(100 * z), self.cols[sim.winner])
        if t > 0.5:
            ts = sorted(sim.finish.values())
            d.text((W / 2, 1695), f"by {(ts[1] - ts[0]) if len(ts) > 1 else 0:.2f} s", font=font("segoeuib.ttf", int(36 * z)),
                   fill=th["text"], anchor="mm")

    def hook(self):
        return "4 BALLS SPIRAL DOWN A FUNNEL. WHICH DROPS FIRST?"

    def sub(self):
        return gd.PICK
