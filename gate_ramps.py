"""Ramp race: 4 balls roll (no friction) down 4 different ramps from the same start to the same finish.
Which ramp wins? Never the straight one: steep early speed beats a short path. Act 2, the magic bowl:
5 balls let go at 5 different heights in a cycloid bowl all reach the bottom at the same instant,
again and again.

Physics: speed only depends on how far a ball has dropped, v = sqrt(2 g h), so each ramp is a polyline
with the time to reach every point worked out once (trapezoids). In the cycloid bowl the distance along
the curve from the bottom is s0 * cos(w t) for every ball (simple harmonic), so they meet exactly.
Ramps (the simulation) has no drawing; seed + knobs in the JSON replay it exactly. RampsShow draws it.
"""
import bisect
import math
import random

from PIL import ImageDraw

from gate_draw import blend, fit, font
from gate_fxshow import FxShow
from gate_sim import DT, W

AX, AY = 120, 690                         # start of every ramp (screen px)
BX_RANGE, BY_RANGE = (900, 960), (1120, 1300)
N = 4
POINTS = 600
WIN_RANGE = (5.0, 6.8)                    # seconds the winning ball takes
RESULTS = 2.4                             # seconds between act 1's last ball and act 2's drop
BOWL_R = 148                              # cycloid circle radius: the bowl is 2*pi*R wide and 2R deep
BOWL_TOP = 1080
BOWL_QUARTER = (1.5, 2.0)                 # seconds from let-go to the bottom
BOWL_BALLS = 5
MEETS = (3, 4)
BALL_R = 22
RAMP_MAX_Y = 1400                         # keep ramps above the results list
TICK_GAP = 0.06
TITLE = "WHICH RAMP WINS?"
EXTRA_KEYS = ("theme", "format")

# Ramp shapes: u from 0 to 1 -> (x, y) as fractions of the start-to-finish box. y grows downwards.
SHAPES = {
    "STRAIGHT": lambda u, k: (u, u),
    "PARABOLA": lambda u, k: (u, 1 - (1 - u) ** 2),
    "CLIFF": lambda u, k: (u, 1 - (1 - u) ** 4),
    "QUARTER PIPE": lambda u, k: (1 - math.cos(u * math.pi / 2), math.sin(u * math.pi / 2)),
    "DEEP DIVE": lambda u, k: (u, u + k * math.sin(math.pi * u)),
    "LATE DROP": lambda u, k: (u, u ** 1.6),
    "WAVE": lambda u, k: (u, u + k * math.sin(2 * math.pi * u) * 0.8 + 0.12 * math.sin(math.pi * u)),
}


def cycloid_fit(dx, dy):
    """(r, theta_end) of the cycloid x = r(t - sin t), y = r(1 - cos t) through (dx, dy)."""
    lo, hi = 1e-6, 2 * math.pi - 1e-6
    for _ in range(80):
        mid = (lo + hi) / 2
        if (mid - math.sin(mid)) / (1 - math.cos(mid)) < dx / dy:
            lo = mid
        else:
            hi = mid
    th = (lo + hi) / 2
    return dy / (1 - math.cos(th)), th


def ramp_points(name, k, bx, by):
    dx, dy = bx - AX, by - AY
    if name == "CYCLOID":
        r, te = cycloid_fit(dx, dy)
        return [(AX + r * (t - math.sin(t)), AY + r * (1 - math.cos(t))) for t in (te * i / POINTS for i in range(POINTS + 1))]
    f = SHAPES[name]
    return [(AX + dx * f(i / POINTS, k)[0], AY + dy * f(i / POINTS, k)[1]) for i in range(POINTS + 1)]


def times_along(pts, g=1.0):
    """Seconds to reach each point from rest at pts[0]; None if the ramp ever climbs above the start."""
    out = [0.0]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        h = (y0 + y1) / 2 - pts[0][1]
        if h <= 1e-9:
            return None
        out.append(out[-1] + math.hypot(x1 - x0, y1 - y0) / math.sqrt(2 * g * h))
    return out


class Ramps:
    def __init__(self, seed, knobs, extra=None):
        self.seed, self.knobs = seed, dict(knobs)
        self.extra = dict(extra or {})
        k = self.knobs
        self.pts = [ramp_points(name, kk, k["bx"], k["by"]) for name, kk in k["ramps"]]
        raw = [times_along(p) for p in self.pts]
        scale = k["win"] / min(r[-1] for r in raw)                    # same as picking g
        self.tt = [[t * scale for t in r] for r in raw]
        self.finish = [r[-1] for r in self.tt]
        self.order = sorted(range(N), key=lambda i: self.finish[i])
        self.arrived = []                                              # lanes in finishing order
        self.leader, self.lead_changes = None, 0
        self.marks = [0] * N                                           # quarter-way marks passed
        self.phase = "race"                                            # race -> results -> bowl -> done
        self.phase_t = 0.0
        self.t, self.steps = 0.0, 0
        self.last_tick = -1.0
        self.meets = 0
        self.w = math.pi / 2 / k["quarter"]
        self.s0 = [4 * BOWL_R * f for f in k["heights"]]               # signed: + right of the bottom, - left
        self.placed, self.done_at = False, None

    def pos(self, i, t=None):
        """Ball i on its ramp at race time t: (x, y, progress 0..1)."""
        t = self.phase_t if t is None else t
        tt = self.tt[i]
        if t >= tt[-1]:
            x, y = self.pts[i][-1]
            return x, y, 1.0
        j = bisect.bisect_right(tt, t) - 1
        e = (t - tt[j]) / (tt[j + 1] - tt[j])
        (x0, y0), (x1, y1) = self.pts[i][j], self.pts[i][j + 1]
        return x0 + (x1 - x0) * e, y0 + (y1 - y0) * e, (j + e) / POINTS

    def bowl_xy(self, s):
        """Point in the bowl at signed distance s along the curve from the bottom."""
        s = max(-4 * BOWL_R, min(4 * BOWL_R, s))
        th = 2 * math.acos(abs(s) / (4 * BOWL_R))                     # 0 at the rim, pi at the bottom
        x = BOWL_R * (th - math.sin(th)) - BOWL_R * math.pi
        y = BOWL_R * (1 - math.cos(th))
        return W / 2 - x if s >= 0 else W / 2 + x, BOWL_TOP + y

    def bowl_s(self, b):
        return self.s0[b] * math.cos(self.w * self.phase_t)

    def step(self):
        self.steps += 1
        self.t = self.steps * DT
        events = []
        if self.phase == "done":
            return events
        before = self.phase_t
        self.phase_t += DT
        if self.phase == "race":
            xs = [self.pos(i)[0] for i in range(N)]
            moving = [i for i in range(N) if i not in self.arrived]
            lead = max(range(N), key=lambda i: xs[i])
            if self.leader is None:
                if xs[lead] > AX + 4:
                    self.leader = lead
            elif lead != self.leader and xs[lead] > xs[self.leader] + 2:
                if lead in moving:
                    self.lead_changes += 1
                    events.append(("lead", lead, 0))
                self.leader = lead
            for i in moving:
                q = int(self.pos(i)[2] * 4)
                if q > self.marks[i] and q < 4 and self.t - self.last_tick >= TICK_GAP:
                    self.last_tick = self.t
                    events.append(("tick", i, min(5, q + 1)))
                self.marks[i] = max(self.marks[i], q)
                if before < self.finish[i] <= self.phase_t:
                    self.arrived.append(i)
                    place = len(self.arrived)
                    events.append(("break", i, 5 - min(4, place)) if place > 1 else ("finish", i, 0))
            if len(self.arrived) == N:
                self.phase, self.phase_t = "results", 0.0
        elif self.phase == "results":
            if self.phase_t >= RESULTS:
                self.phase, self.phase_t = "bowl", 0.0
                events.append(("vs", 0, 0))
        elif self.phase == "bowl":
            q = self.knobs["quarter"]
            if self.phase_t > 0.6:                                     # the balls hang for 0.6 s, then go
                t0, t1 = before - 0.6, self.phase_t - 0.6
                if t0 >= 0 and int((t1 / q + 1) / 2) > int((t0 / q + 1) / 2):   # odd quarters = the bottom
                    self.meets += 1
                    events += [("break", 0, min(5, self.meets + 1)), ("burst", 0, self.meets)]
                    if self.meets >= self.knobs["meets"]:
                        self.phase, self.placed, self.done_at = "done", True, self.t
                        events += [("finish", 0, 0), ("podium", self.order[0], 0)]
        return events

    def bowl_time(self):
        return max(0.0, self.phase_t - 0.6) if self.phase in ("bowl", "done") else 0.0

    def to_dict(self):
        d = {"format": "ramps", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            d["results"] = {"order": [i + 1 for i in self.order], "times": [round(f, 3) for f in self.finish],
                            "winner": self.knobs["ramps"][self.order[0]][0], "lead_changes": self.lead_changes,
                            "bowl_meetings": self.meets, "time": round(self.done_at, 3)}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def make_knobs(rng):
    names = ["STRAIGHT"] + rng.sample([n for n in SHAPES if n != "STRAIGHT"] + ["CYCLOID"] * 2, 3)
    while len(set(names)) < N:
        names = ["STRAIGHT"] + rng.sample([n for n in SHAPES if n != "STRAIGHT"] + ["CYCLOID"], 3)
    rng.shuffle(names)
    ramps = [[n, round(rng.uniform(0.12, 0.3), 3) if n in ("DEEP DIVE", "WAVE") else 0] for n in names]
    hs = [0.95, 0.75, 0.55, 0.38, 0.2]
    rng.shuffle(hs)
    heights = [round(h * (1 if i % 2 else -1), 3) for i, h in enumerate(hs)]
    return {"bx": rng.randrange(*BX_RANGE), "by": rng.randrange(*BY_RANGE), "ramps": ramps,
            "win": round(rng.uniform(*WIN_RANGE), 2), "quarter": round(rng.uniform(*BOWL_QUARTER), 2),
            "meets": rng.choice(MEETS), "heights": heights}


def judge(seed, knobs):
    """None if a ramp leaves the screen or climbs, else the Ramps sim (not yet run)."""
    for name, k in knobs["ramps"]:
        pts = ramp_points(name, k, knobs["bx"], knobs["by"])
        if max(y for _, y in pts) > RAMP_MAX_Y or times_along(pts) is None:
            return None
    return Ramps(seed, knobs)


def find_ramps(rng, tries=300):
    """(seed, knobs, info): a race with a lead change, 1st and 2nd 0.05 to 0.6 s apart, no near ties."""
    for _ in range(tries):
        seed, knobs = rng.randrange(10**9), make_knobs(rng)
        sim = judge(seed, knobs)
        if not sim:
            continue
        f = sorted(sim.finish)
        if not (0.05 <= f[1] - f[0] <= 0.6 and min(b - a for a, b in zip(f, f[1:])) >= 0.05
                and f[-1] <= 1.5 * f[0]):
            continue
        while sim.phase == "race":
            sim.step()
        if sim.lead_changes < 1:
            continue
        q = knobs["quarter"]
        length = f[-1] + RESULTS + 0.6 + q * (2 * knobs["meets"] - 1)
        if 15 <= length + 6.5 <= 45:
            return seed, knobs, {"winner": knobs["ramps"][sim.order[0]][0], "lane": sim.order[0] + 1,
                                 "ramps": [n for n, _ in knobs["ramps"]], "length": round(length, 2)}
    return None


class RampsShow(FxShow):
    TITLE = TITLE
    ARENA = (60, 620, W - 60, 1720)
    HOOK_Y = 760
    COUNT_Y = 1360

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        self.trails = [[] for _ in range(N)]
        self.flash = [0.0] * N
        super().__init__(sim, intro, theme, beeps)
        self.cols = list(self.th["colours"])

    def decorate(self, img):
        th, sim = self.th, self.race
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([50, 600, W - 50, 1740], radius=30, fill=th["panel"])
        self.ramp_layer(d, 1.0)

    def ramp_layer(self, d, k):
        th, sim = self.th, self.race
        for i, pts in enumerate(sim.pts):
            col = blend(th["panel"], th["colours"][i], 0.85 * k)
            d.line(pts[::4] + [pts[-1]], fill=blend(th["panel"], th["ink"], 0.6 * k), width=14, joint="curve")
            d.line(pts[::4] + [pts[-1]], fill=col, width=8, joint="curve")
        if k < 0.5:
            return
        for i, pts in enumerate(sim.pts):                               # number badges part way down
            x, y = pts[int(POINTS * (0.45 + 0.1 * i))]
            d.ellipse([x - 26, y - 26, x + 26, y + 26], fill=th["colours"][i], outline=th["badge_ring"], width=3)
            d.text((x, y), str(i + 1), font=font("seguibl.ttf", 32), fill=th["badge_text"], anchor="mm")
        bx, by = sim.knobs["bx"], sim.knobs["by"]
        d.rectangle([bx - 6, by - 70, bx + 6, by + 40], fill=th["hook"])          # finish post
        for j in range(4):
            d.rectangle([bx + 6, by - 70 + j * 14, bx + 56, by - 56 + j * 14],
                        fill=th["text"] if j % 2 == 0 else th["ink"])
        d.ellipse([AX - 16, AY - 16, AX + 16, AY + 16], fill=th["dim"])

    def on_event(self, kind, i, g):
        th, sim = self.th, self.race
        if kind == "lead":
            x, y, _ = sim.pos(i)
            self.pop(f"#{i + 1} TAKES THE LEAD!", W / 2, 1500, th["colours"][i])
            self.kick(shake=2, punch=0.012)
        elif kind in ("finish", "break") and sim.phase in ("race", "results"):
            self.flash[i] = 1.0
            if kind == "finish":
                self.pop(f"#{i + 1} WINS!", W / 2, 1000, th["colours"][i])
                self.burst(sim.knobs["bx"], sim.knobs["by"], n=50, cols=[th["colours"][i], th["spark"], th["hook"]])
                self.kick(shake=5, punch=0.03)
        elif kind == "vs":
            self.trails = [[] for _ in range(N)]
            self.pop("NOW THE MAGIC BOWL...", W / 2, 1520, th["hook"])
            self.kick(shake=5, punch=0.02)
        elif kind == "break" and sim.phase in ("bowl", "done"):
            x, y = sim.bowl_xy(0)
            self.burst(x, y, n=40, cols=[self.palette(b / BOWL_BALLS) for b in range(BOWL_BALLS)])
            self.pop("TOGETHER!" if sim.meets < 2 else f"AGAIN! x{sim.meets}", W / 2, y - 140, th["up"])
            self.kick(shake=3 + sim.meets, punch=0.02 + 0.006 * sim.meets)

    def update_fx(self, dt):
        super().update_fx(dt)
        self.flash = [max(0.0, f - dt * 2.5) for f in self.flash]

    def draw(self, img):
        th, sim = self.th, self.race
        d = ImageDraw.Draw(img)
        if sim.phase in ("race", "results"):
            for i in range(N):
                x, y, _ = sim.pos(i)
                tr = self.trails[i]
                if sim.phase == "race" and self.f > self.intro_frames:
                    tr.append((x, y))
                    del tr[:-10]
                for j in range(1, len(tr)):
                    k = j / len(tr)
                    d.line([tr[j - 1], tr[j]], fill=blend(th["panel"], th["colours"][i], 0.6 * k), width=int(6 + 18 * k))
            for i in sorted(range(N), key=lambda i: -sim.pos(i)[0]):    # leader on top
                x, y, _ = sim.pos(i)
                if self.flash[i]:
                    rr = BALL_R + 18 * self.flash[i]
                    d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=blend(th["panel"], th["flash"], self.flash[i]))
                self.ball(img, x, y, th["colours"][i], BALL_R)
                d = ImageDraw.Draw(img)
                d.text((x, y), str(i + 1), font=font("seguibl.ttf", 26), fill=th["badge_text"], anchor="mm")
            if sim.phase == "results" or sim.arrived:
                self.results(d)
        else:                                                           # fade the ramps out behind the bowl
            d.rounded_rectangle([50, 600, W - 50, 1740], radius=30, fill=th["panel"])
            self.ramp_layer(d, max(0.15, 1 - sim.phase_t / 0.4) if sim.phase == "bowl" else 0.15)
            self.bowl(img)

    def results(self, d):
        th, sim = self.th, self.race
        y = 1460
        for place, i in enumerate(sim.arrived):
            name = sim.knobs["ramps"][i][0]
            col = th["colours"][i]
            yy = y + place * 58
            d.text((170, yy), f"{place + 1}.", font=font("seguibl.ttf", 44), fill=th["hook"] if place == 0 else th["dim"],
                   anchor="rm")
            d.ellipse([200, yy - 20, 240, yy + 20], fill=col)
            d.text((220, yy), str(i + 1), font=font("seguibl.ttf", 24), fill=th["badge_text"], anchor="mm")
            d.text((265, yy), name, font=font("segoeuib.ttf", 42), fill=th["text"], anchor="lm")
            d.text((W - 150, yy), f"{sim.finish[i]:.2f}s", font=font("segoeuib.ttf", 40), fill=th["dim"], anchor="rm")

    def bowl(self, img):
        th, sim = self.th, self.race
        d = ImageDraw.Draw(img)
        pts = [sim.bowl_xy(4 * BOWL_R * (j / 100 - 1)) for j in range(201)]
        d.line(pts, fill=th["ink"], width=20, joint="curve")
        d.line(pts, fill=blend(th["panel"], th["colours"][1], 0.8), width=10, joint="curve")
        bx, by = sim.bowl_xy(0)
        d.line([bx, by + 18, bx, by + 60], fill=th["hook"], width=6)
        t = sim.bowl_time()
        for b in range(BOWL_BALLS):
            s = sim.s0[b] * math.cos(sim.w * t)
            x, y = sim.bowl_xy(s)
            hx, hy = sim.bowl_xy(sim.s0[b])
            if sim.phase_t < 0.6:                                        # pins holding them before the drop
                d.line([hx, hy - 40, hx, hy - 18], fill=th["dim"], width=4)
            self.ball(img, x, y - 14, self.palette(b / BOWL_BALLS), 16)

    def header(self, d):
        th, sim = self.th, self.race
        if sim.phase in ("race", "results"):
            if sim.arrived:
                line, big, col = "WINNER", f"#{sim.arrived[0] + 1}", th["colours"][sim.arrived[0]]
            elif sim.leader is not None:
                line, big, col = "LEADING", f"#{sim.leader + 1}", th["colours"][sim.leader]
            else:
                line, big, col = "4 RAMPS, SAME START AND FINISH", "GO", th["text"]
            d.text((W / 2, 300), line, font=font("seguisb.ttf", 46), fill=th["hook"], anchor="mm", stroke_width=4,
                   stroke_fill=th["ink"])
            self.big(d, W / 2, 400, big, 110, col)
            d.text((W / 2, 480), f"{sim.phase_t if sim.phase == 'race' else max(sim.finish):.2f} s",
                   font=font("segoeuib.ttf", 38), fill=th["dim"], anchor="mm")
        else:
            d.text((W / 2, 300), "5 BALLS, 5 HEIGHTS", font=font("seguisb.ttf", 46), fill=th["hook"], anchor="mm",
                   stroke_width=4, stroke_fill=th["ink"])
            self.big(d, W / 2, 400, "WHO'S FIRST?" if sim.meets == 0 else f"{sim.meets}", 100 if sim.meets == 0 else 120,
                     th["text"])
            d.text((W / 2, 480), "ARRIVE AT THE BOTTOM" if sim.meets == 0 else "TIES IN A ROW",
                   font=font("segoeuib.ttf", 34), fill=th["dim"], anchor="mm")

    def end_card(self, d, t):
        th, sim = self.th, self.race
        w = sim.order[0]
        z, hw = self.card(d, t, 760, 170)
        d.text((W / 2, 650), "FASTEST RAMP", font=font("segoeuib.ttf", int(38 * z)), fill=th["dim"], anchor="mm")
        name = sim.knobs["ramps"][w][0]
        d.text((W / 2, 740), f"#{w + 1} {name}", font=fit(d, f"#{w + 1} {name}", "seguibl.ttf", int(100 * z), 2 * hw - 60),
               fill=th["colours"][w], anchor="mm", stroke_width=6, stroke_fill=th["ink"])
        if t > 0.5:
            q = "The straight line is shortest, never fastest."
            d.text((W / 2, 840), q, font=fit(d, q, "segoeuib.ttf", 36, 2 * hw - 60), fill=th["text"], anchor="mm")

    def hook(self):
        return "WHICH RAMP WINS? PICK 1, 2, 3 OR 4!"

    def sub(self):
        return "Same start, same finish, no friction."
