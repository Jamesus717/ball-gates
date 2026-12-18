"""Plinko race: 4 identical balls drop through the same field of pegs. First one past the line wins.

Fair by construction: the pegs are a regular staggered grid, all four balls are the same size and weight, they
drop from the same height, and which colour starts in which slot is shuffled by the seed. The path is chaos
(every peg knock is amplified by the next), so only a close finish can be called at the end. The seed search keeps
runs of 9 to 22 s where first and second are within 0.35 s.
Plinko (the simulation) has no drawing: seed + knobs in the JSON replay it exactly. PlinkoShow draws it at 1080x1920.
"""
import math
import random

from PIL import ImageDraw

import gate_draw as gd
from gate_draw import blend, font
from gate_fxshow import FxShow
from gate_sim import DT, W

N, R, PR = 4, 21, 12                        # balls, ball radius, peg radius
X0, X1, Y0, Y1 = 90, W - 90, 690, 1610      # board: pegs in here, finish line at Y1
DX, DY, ROWS = 90, 62, 14
G, DRAG, E_PEG, E_WALL, SUB = 380.0, 0.45, 0.5, 0.4, 4
AFTER = 1.6                                 # seconds the others get to finish after the winner
LEN_RANGE, CLOSE = (9.0, 22.0), 0.35
TICK_GAP = 0.05
TITLE = "WHICH BALL WINS?"
EXTRA_KEYS = ("theme", "format")


def pegs():
    return [(X0 + DX / 2 + (DX / 2 if r % 2 else 0) + c * DX, Y0 + 80 + r * DY) for r in range(ROWS)
            for c in range(10 if r % 2 == 0 else 9)]


PEGS = pegs()
BY_ROW = [[(j, *PEGS[j]) for j in range(len(PEGS)) if abs(PEGS[j][1] - (Y0 + 80 + r * DY)) < 1] for r in range(ROWS)]


class Plinko:
    def __init__(self, seed, knobs, extra=None):
        self.seed, self.knobs, self.extra = seed, dict(knobs), dict(extra or {})
        self.rng = random.Random(seed)
        slots = list(range(N))
        self.rng.shuffle(slots)                          # slot -> which colour starts there
        step = (X1 - X0) / N
        self.b = [[X0 + step * (slots[i] + 0.5) + self.rng.uniform(-3, 3), Y0 - 10, 0.0, 0.0] for i in range(N)]
        self.hit = {}                                    # peg index -> time it was last knocked
        self.finish = {}                                 # ball -> time it crossed the line
        self.t, self.steps, self.last_tick = 0.0, 0, -1.0
        self.winner, self.placed, self.done_at = None, False, None

    def order(self):
        """Balls from first to last: finishers by time, then the rest by how far down they are."""
        return sorted(range(N), key=lambda i: (self.finish.get(i, 1e9), -self.b[i][1]))

    def step(self):
        self.steps += 1
        self.t = self.steps * DT
        events = []
        if self.placed:
            return events
        h, hit = DT / SUB, -1
        for _ in range(SUB):
            for i in range(N):
                if i in self.finish:
                    continue
                b = self.b[i]
                b[3] += G * h
                k = max(0.0, 1 - DRAG * h)
                b[2], b[3] = b[2] * k, b[3] * k
                b[0] += b[2] * h
                b[1] += b[3] * h
                if b[0] < X0 + R or b[0] > X1 - R:
                    b[0], b[2] = min(max(b[0], X0 + R), X1 - R), -b[2] * E_WALL
                r0 = round((b[1] - Y0 - 80) / DY)
                for j, px, py in (p for r in range(max(0, r0 - 1), min(ROWS, r0 + 2)) for p in BY_ROW[r]):
                    dx, dy = b[0] - px, b[1] - py
                    dist = math.hypot(dx, dy) or 1e-6
                    if dist < R + PR:
                        nx, ny = dx / dist, dy / dist
                        b[0], b[1] = px + nx * (R + PR), py + ny * (R + PR)
                        vn = b[2] * nx + b[3] * ny
                        if vn < 0:
                            b[2] -= (1 + E_PEG) * vn * nx
                            b[3] -= (1 + E_PEG) * vn * ny
                            b[2] += self.rng.uniform(-6, 6)             # a speck of roughness: nothing balances on a peg
                            if vn < -120 and self.t - self.hit.get(j, -9) > 0.15:
                                hit = max(hit, j)
                            self.hit[j] = self.t
            for i in range(N):
                for c in range(i + 1, N):
                    p, q = self.b[i], self.b[c]
                    dx, dy = q[0] - p[0], q[1] - p[1]
                    dist = math.hypot(dx, dy) or 1e-6
                    if dist < 2 * R:
                        nx, ny, push = dx / dist, dy / dist, (2 * R - dist) / 2
                        p[0] -= nx * push; p[1] -= ny * push; q[0] += nx * push; q[1] += ny * push
                        j = (q[2] - p[2]) * nx + (q[3] - p[3]) * ny
                        if j < 0:
                            p[2] += j * nx; p[3] += j * ny; q[2] -= j * nx; q[3] -= j * ny
        if hit >= 0 and self.t - self.last_tick >= TICK_GAP:
            self.last_tick = self.t
            events.append(("tick", hit % 4, min(5, hit // 25)))
        for i in range(N):
            if i not in self.finish and self.b[i][1] >= Y1:
                self.finish[i] = round(self.t, 3)
                events.append(("finish", i, 0) if len(self.finish) == 1 else ("break", i, 5 - min(4, len(self.finish))))
        if self.finish and self.winner is None:
            self.winner = min(self.finish, key=self.finish.get)
        if self.winner is not None and (len(self.finish) == N or self.t - self.finish[self.winner] >= AFTER):
            self.placed, self.done_at = True, self.t
            events.append(("podium", self.winner, 0))
        return events

    def to_dict(self):
        d = {"format": "plinko", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            d["results"] = {"winner": self.winner + 1, "finish": {str(i + 1): t for i, t in sorted(self.finish.items())},
                            "time": round(self.done_at, 3)}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def find_plinko(rng, tries=300):
    """(seed, knobs, info): the winner lands within 0.35 s of 2nd, after 9 to 22 s."""
    for _ in range(tries):
        seed = rng.randrange(10**9)
        sim = Plinko(seed, {})
        while len(sim.finish) < 2 and sim.t < LEN_RANGE[1]:
            sim.step()
        if len(sim.finish) >= 2:
            ts = sorted(sim.finish.values())
            if LEN_RANGE[0] <= ts[0] and ts[1] - ts[0] <= CLOSE:
                return seed, {}, {"balls": N, "winner": min(sim.finish, key=sim.finish.get) + 1, "length": round(ts[0], 2),
                                  "margin": round(ts[1] - ts[0], 2)}
    return None


class PlinkoShow(FxShow):
    TITLE = TITLE
    ARENA = (X0 - 20, Y0 - 100, X1 + 20, Y1 + 30)
    HOOK_Y = 900
    COUNT_Y = 1330

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        self.trails = [[] for _ in range(N)]
        super().__init__(sim, intro, theme, beeps)
        self.cols = list(self.th["colours"])

    def decorate(self, img):
        th = self.th
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([X0 - 16, Y0 - 100, X1 + 16, Y1 + 20], radius=24, fill=th["panel"], outline=th["track"], width=6)
        for px, py in PEGS:
            d.ellipse([px - PR, py - PR, px + PR, py + PR], fill=th["dead"], outline=th["track"], width=3)
        for k in range(int((X1 - X0) / 30)):
            d.rectangle([X0 + k * 30, Y1, X0 + k * 30 + 30, Y1 + 14], fill=th["text"] if k % 2 else th["ink"])

    def on_event(self, kind, i, g):
        sim, th = self.race, self.th
        if kind in ("finish", "break"):
            x = sim.b[i][0]
            self.burst(x, Y1, n=50 if kind == "finish" else 14, cols=[self.cols[i], th["hook"], th["spark"]])
            if kind == "finish":
                self.pop(f"#{i + 1} WINS!", W / 2, 1000, self.cols[i])
                self.kick(shake=9, punch=0.04)

    def draw(self, img):
        sim, th = self.race, self.th
        d = ImageDraw.Draw(img)
        for j, t0 in sim.hit.items():
            a = 1 - (sim.t - t0) / 0.4
            if a > 0:
                px, py = PEGS[j]
                rr = PR + 10 * a
                d.ellipse([px - rr, py - rr, px + rr, py + rr], fill=blend(th["dead"], th["hook"], a))
        if self.f > self.intro_frames:
            for i in range(N):
                self.trails[i].append((sim.b[i][0], sim.b[i][1]))
                del self.trails[i][:-12]
        for i in range(N):
            tr = self.trails[i]
            for k in range(1, len(tr)):
                d.line([tr[k - 1], tr[k]], fill=blend(th["panel"], self.cols[i], 0.6 * k / len(tr)), width=int(4 + 10 * k / len(tr)))
        for i in range(N):
            x, y = sim.b[i][0], min(sim.b[i][1], Y1 + 20)
            self.ball(img, x, y, self.cols[i], R)
            d.text((x, y), str(i + 1), font=font("seguibl.ttf", 28), fill=th["text"], anchor="mm", stroke_width=3, stroke_fill=th["ink"])

    def header(self, d):
        th, sim = self.th, self.race
        lead = sim.order()[0]
        self.big(d, W / 2, 390, f"#{lead + 1} LEADS", 110, self.cols[lead])
        d.text((W / 2, 495), f"{sim.t:.1f} s" if self.f > self.intro_frames else "PICK 1, 2, 3 OR 4!", font=font("seguisb.ttf", 44),
               fill=th["hook"], anchor="mm", stroke_width=4, stroke_fill=th["ink"])

    def end_card(self, d, t):
        th, sim = self.th, self.race
        z, hw = self.card(d, t, 1150, 190)
        d.text((W / 2, 1050), "FIRST PAST THE LINE", font=font("segoeuib.ttf", int(40 * z)), fill=th["dim"], anchor="mm")
        self.big(d, W / 2, 1160, f"BALL #{sim.winner + 1}", int(150 * z), self.cols[sim.winner])
        if t > 0.5:
            ts = sorted(sim.finish.values())
            d.text((W / 2, 1260), f"won by {(ts[1] - ts[0]) if len(ts) > 1 else 0:.2f} s", font=font("segoeuib.ttf", int(44 * z)),
                   fill=th["text"], anchor="mm")

    def hook(self):
        return "4 BALLS, 1 PEG BOARD. WHICH ONE WINS?"

    def sub(self):
        return gd.PICK
