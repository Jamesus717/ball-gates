"""Flood: water pours into a wall of rocks from the top. Will it reach the bottom?

A grid of cells, each open with chance p (close to 0.593, the tipping point where a path across
appears about half the time). Water enters every open cell on the top row and spreads one cell per
level (up, down, left, right) into open cells, drawn as beads popping in. The seed search picks either
a late breakthrough (it does reach the bottom, at the end) or a near miss (stuck 1 to 3 rows short),
about half and half, so the question stays open.

No drawing in the simulation (Flood): the grid comes from the seed and p, the timing from the knobs, so the
same JSON always plays the same video. FloodShow draws it at 1080x1920 with the shared themes and sounds.
formats/flood.py makes one; gate_video.py renders it.
"""
import collections
import math
import random

from PIL import Image, ImageDraw, ImageFilter

import gate_draw as gd
from gate_draw import blend, ease_back, ease_out, fit, font
from gate_sim import DT, H, W

TOP = 610                          # grid top, px
GRID_W, GRID_H = 960, 990          # grid size, px (rows and columns come from the cell size)
CELLS = (30, 32, 34, 36)           # cell sizes, px
P_RANGE = (0.575, 0.615)
FLOW = 20.0                        # target seconds of flooding
SPL = (0.06, 0.24)                 # seconds per level, min and max
SLOW_ROWS = 5                      # the last rows: levels that go deeper there take twice as long
LEN_RANGE = (14.0, 30.0)
TICK_GAP = 0.08
TITLE = "WILL IT REACH THE BOTTOM?"
EXTRA_KEYS = ("theme", "format")


def grid(seed, cols, rows, p):
    rng = random.Random(seed)
    return [[rng.random() < p for _ in range(cols)] for _ in range(rows)]


def flood_levels(open_, cols, rows):
    """{(row, col): level} for every cell the water reaches from the top row."""
    lvl = {}
    q = collections.deque()
    for c in range(cols):
        if open_[0][c]:
            lvl[(0, c)] = 0
            q.append((0, c))
    while q:
        r, c = q.popleft()
        for dr, dc in ((1, 0), (0, -1), (0, 1), (-1, 0)):
            rr, cc = r + dr, c + dc
            if 0 <= rr < rows and 0 <= cc < cols and open_[rr][cc] and (rr, cc) not in lvl:
                lvl[(rr, cc)] = lvl[(r, c)] + 1
                q.append((rr, cc))
    return lvl


def plan(cols, rows, lvl, spl):
    """(levels shown, start time of each level, made it?). Stops at the level that first reaches the bottom."""
    bottom = [v for (r, c), v in lvl.items() if r == rows - 1]
    last = min(bottom) if bottom else max(lvl.values())
    deepest = collections.defaultdict(int)
    for (r, c), v in lvl.items():
        deepest[v] = max(deepest[v], r)
    times, t, best = [], 0.0, 0
    for k in range(last + 1):
        times.append(round(t, 4))
        best = max(best, deepest[k])
        t += spl * (2 if best >= rows - SLOW_ROWS else 1)
    return last, times, bool(bottom)


class Flood:
    """The simulation. step() = one 1/60 s; events are (kind, i, g) like the ball gates' events."""

    def __init__(self, seed, knobs, extra=None):
        self.seed, self.knobs = seed, dict(knobs)
        self.extra = dict(extra or {})
        k = self.knobs
        self.cell = k["cell"]
        self.cols, self.rows = GRID_W // self.cell, GRID_H // self.cell
        self.x0 = (W - self.cols * self.cell) / 2
        self.open = grid(seed, self.cols, self.rows, k["p"])
        lvl = flood_levels(self.open, self.cols, self.rows)
        self.last, self.times, self.made_it = plan(self.cols, self.rows, lvl, k["spl"])
        self.by_level = collections.defaultdict(list)
        for cell, v in lvl.items():
            if v <= self.last:
                self.by_level[v].append(cell)
        self.level = -1                                  # last level shown
        self.wet = {}                                    # (row, col) -> time it filled
        self.deepest = -1
        self.t, self.steps = 0.0, 0
        self.last_tick = -1.0
        self.placed, self.done_at = False, None

    def step(self):
        self.steps += 1
        self.t = self.steps * DT
        events = []
        if self.placed:
            return events
        while self.level < self.last and self.times[self.level + 1] <= self.t:
            self.level += 1
            before = self.deepest
            for cell in self.by_level[self.level]:
                self.wet[cell] = self.t
                self.deepest = max(self.deepest, cell[0])
            if self.deepest > before and self.deepest >= self.rows - 4 and self.level < self.last:
                events.append(("crack", 0, 0))
        if self.level >= 0 and self.t - self.last_tick >= TICK_GAP and self.level < self.last:
            self.last_tick = self.t
            events.append(("tick", 1, min(5, int(6 * self.deepest / self.rows))))
        if self.level >= self.last and self.t >= self.times[self.last] + (0.0 if self.made_it else 1.0):
            self.placed, self.done_at = True, self.t
            if self.made_it:
                events += [("break", 0, 5), ("burst", 0, 0), ("finish", 0, 0), ("podium", -1, 0)]
            else:
                events += [("vs", 0, 0), ("podium", -1, 0)]
        return events

    def rows_short(self):
        return self.rows - 1 - self.deepest

    def to_dict(self):
        d = {"format": "flood", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            d["results"] = {"made_it": self.made_it, "rows_short": self.rows_short(), "time": round(self.done_at, 3)}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def find_flood(rng, want_yes=None, tries=600):
    """A late breakthrough (want_yes) or a near miss. Returns (seed, knobs, info) or None."""
    if want_yes is None:
        want_yes = rng.random() < 0.5
    for _ in range(tries):
        seed, cell, p = rng.randrange(10**9), rng.choice(CELLS), round(rng.uniform(*P_RANGE), 4)
        cols, rows = GRID_W // cell, GRID_H // cell
        lvl = flood_levels(grid(seed, cols, rows, p), cols, rows)
        if not lvl:
            continue
        bottom = [v for (r, c), v in lvl.items() if r == rows - 1]
        if want_yes:
            if not bottom:
                continue
            last = min(bottom)
            near = min(v for (r, c), v in lvl.items() if r >= rows - 6)
            if last < 50 or near < 0.6 * last:            # a long winding path, deep rows only near the end
                continue
        else:
            if bottom:
                continue
            deep = max(r for r, c in lvl)
            last = max(lvl.values())
            if not rows - 4 <= deep <= rows - 2 or last < 50:
                continue
            if min(v for (r, c), v in lvl.items() if r == deep) < 0.5 * last:
                continue
        spl = round(min(SPL[1], max(SPL[0], FLOW / last)), 4)
        knobs = {"cell": cell, "p": p, "spl": spl}
        sim = Flood(seed, knobs)
        length = sim.times[sim.last]
        if not LEN_RANGE[0] <= length <= LEN_RANGE[1]:
            continue
        return seed, knobs, {"made_it": sim.made_it, "rows": rows, "cols": cols, "open": round(p * 100, 1),
                             "levels": sim.last, "length": round(length, 2),
                             "rows_short": rows - 1 - max(r for r, c in lvl if lvl[(r, c)] <= sim.last)}
    return None


# ---- drawing ---------------------------------------------------------------------------------------------
class FloodShow:
    """A Flood sim plus everything needed to draw it. advance() = one physics step, frame() = the picture."""
    POP = 0.28                                           # seconds a new bead takes to pop in

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        self.race = sim
        self.th = gd.THEMES.get(theme or sim.extra.get("theme") or "dark", gd.THEMES["dark"])
        self.intro_frames = round(intro / DT)
        self.beeps = beeps
        self.f = 0
        self.slow, self.done, self.end = None, False, None
        self.clock, self.shake, self.punch, self.punch_t = 0.0, 0.0, 0.0, 1.0
        self.fx = random.Random(sim.seed)
        self.sparks, self.pops = [], []
        self.pulse = 0.0
        self.sprites = {}
        self.base = self.make_base()
        self.settled = self.base.copy()                   # the base plus every bead that has finished popping in
        self.pending = []                                 # beads still popping in: (row, col)
        self.seen = set()

    def water(self, row):
        """Bead colour by depth: theme colour 1 at the top into colour 2 at the bottom."""
        c = self.th["colours"]
        return blend(c[1], c[2], row / max(1, self.race.rows - 1))

    def sprite(self, row, scale):
        key = (row, round(scale, 2))
        if key not in self.sprites:
            r = max(1.0, self.race.cell * 0.44 * scale)
            self.sprites[key] = gd.make_sprite(self.water(row), r, 1.0, 1.0, self.th["ball_white"], self.th["rim"])
        return self.sprites[key]

    def xy(self, row, col):
        s = self.race
        return s.x0 + (col + 0.5) * s.cell, TOP + (row + 0.5) * s.cell

    def make_base(self):
        th, sim = self.th, self.race
        img = Image.new("RGB", (W, H))
        d = ImageDraw.Draw(img)
        steps = 64
        for i in range(steps):
            d.rectangle([0, H * i / steps, W, H * (i + 1) / steps + 1], fill=blend(th["bg_top"], th["bg_bot"], i / steps))
        gw, gh = sim.cols * sim.cell, sim.rows * sim.cell
        x0, y1 = sim.x0, TOP + gh
        glow = Image.new("L", (W, H), 0)
        ImageDraw.Draw(glow).rectangle([x0 - 30, TOP - 60, x0 + gw + 30, y1 + 50], fill=120 if th["haze"] == "screen" else 180)
        glow = glow.filter(ImageFilter.GaussianBlur(50))
        img.paste(Image.new("RGB", (W, H), th["glow"]), (0, 0), glow)
        d = ImageDraw.Draw(img)
        d.rounded_rectangle([x0 - 12, TOP - 12, x0 + gw + 12, y1 + 12], radius=16, fill=th["panel"],
                            outline=blend(th["panel"], th["text"], 0.3), width=4)
        rock = blend(th["panel"], th["dead"], 0.9)
        rock_hi = blend(rock, "#ffffff", 0.12)
        hole = blend(th["panel"], th["track"], 0.8)
        c, g = sim.cell, max(2, sim.cell // 12)
        for r in range(sim.rows):
            for col in range(sim.cols):
                x, y = x0 + col * c, TOP + r * c
                if sim.open[r][col]:
                    cx, cy = x + c / 2, y + c / 2
                    d.ellipse([cx - 3, cy - 3, cx + 3, cy + 3], fill=hole)
                else:
                    d.rounded_rectangle([x + g, y + g, x + c - g, y + c - g], radius=c // 5, fill=rock)
                    d.line([x + g + 3, y + g + 2, x + c - g - 4, y + g + 2], fill=rock_hi, width=2)
        # the water tank above and the goal strip below
        water = self.th["colours"][1]
        d.rounded_rectangle([x0 - 12, TOP - 44, x0 + gw + 12, TOP - 16], radius=10, fill=water)
        goal = th["up"]
        d.rounded_rectangle([x0 - 12, y1 + 18, x0 + gw + 12, y1 + 30], radius=6, fill=goal)
        tf = fit(d, TITLE, "seguibl.ttf", 80, W - 2 * 40)
        g2 = Image.new("L", (W, 320), 0)
        ImageDraw.Draw(g2).text((W / 2, 190), TITLE, font=tf, fill=150 if th["haze"] == "screen" else 210, anchor="mm",
                                stroke_width=8)
        g2 = g2.filter(ImageFilter.GaussianBlur(18))
        img.paste(Image.new("RGB", (W, 320), th["glow"]), (0, 0), g2)
        d = ImageDraw.Draw(img)
        d.text((W / 2, 190), TITLE, font=tf, fill=th["text"], anchor="mm")
        return img

    # ---- stepping
    def kick(self, shake=0.0, punch=0.0):
        self.shake = max(self.shake, shake)
        if punch:
            self.punch, self.punch_t = max(punch, self.punch * self.punch_env()), 0.0

    def punch_env(self):
        t = self.punch_t
        return ease_out(t / 0.07) if t < 0.07 else math.exp(-(t - 0.07) / 0.22)

    def advance(self, fx_dt=DT):
        sim = self.race
        if self.f < self.intro_frames:
            per = round(1 / DT)
            left = self.intro_frames - self.f
            events = []
            if self.beeps and (left % per == 0 or self.f == 0) and left <= 3 * per:
                events.append(("count", -1, 0))
            self.f += 1
            if self.f == self.intro_frames:
                events.append(("go", -1, 0))
            return events
        self.f += 1
        events = sim.step()
        th = self.th
        for cell in sim.wet:
            if cell not in self.seen:
                self.seen.add(cell)
                self.pending.append(cell)
        for kind, i, g in events:
            if kind == "crack":
                left = sim.rows - 1 - sim.deepest
                self.pops = [q for q in self.pops if "LEFT" not in q[0]]     # one "rows left" at a time
                self.pops.append([f"{left} ROW{'S' if left != 1 else ''} LEFT!", W / 2, TOP + sim.deepest * sim.cell - 40,
                                  0.0, th["hook"]])
                self.pulse = 1.0
                self.kick(shake=2.5)
            elif kind == "finish":
                gy = TOP + sim.rows * sim.cell
                for (r, c) in [cell for cell in sim.wet if cell[0] == sim.rows - 1]:
                    x, _ = self.xy(r, c)
                    for _ in range(30):
                        a = self.fx.uniform(0.15 * math.pi, 0.85 * math.pi)
                        sp = self.fx.uniform(200, 700)
                        self.sparks.append([x, gy, sp * math.cos(a), sp * math.sin(a) - 500, self.fx.uniform(0.6, 1.3),
                                            self.fx.choice((self.water(sim.rows - 1), th["up"], "#ffffff"))])
                self.pops.append(["IT MADE IT!", W / 2, gy - 160, 0.0, th["up"]])
                self.kick(shake=10, punch=0.04)
            elif kind == "vs":
                self.pops.append(["STUCK!", W / 2, TOP + sim.deepest * sim.cell - 60, 0.0, th["down"]])
                self.kick(shake=8, punch=0.03)
            elif kind == "podium":
                self.done, self.end = True, 0.0
                if sim.made_it:
                    for _ in range(120):
                        self.sparks.append([W / 2, 700, self.fx.uniform(-520, 520), self.fx.uniform(-900, -100),
                                            self.fx.uniform(1.6, 2.6), self.fx.choice(gd.CONFETTI)])
        self.update_fx(fx_dt)
        return events

    def update_fx(self, dt):
        self.clock += dt
        self.shake *= math.exp(-dt * 9)
        self.punch_t += dt
        self.pulse = max(0.0, self.pulse - dt * 2.5)
        if self.end is not None:
            self.end += dt
        for s in self.sparks[:]:
            s[4] -= dt
            if s[4] <= 0:
                self.sparks.remove(s)
                continue
            s[3] += 1400 * dt
            s[0] += s[2] * dt
            s[1] += s[3] * dt
        for q in self.pops[:]:
            q[3] += dt
            if q[3] > 1.2:
                self.pops.remove(q)

    # ---- drawing
    def frame(self, alpha=1.0):
        th, sim = self.th, self.race
        still = []
        for cell in self.pending:                         # beads done popping in go onto the settled layer for good
            age = sim.t - sim.wet[cell]
            if age >= self.POP:
                spr = self.sprite(cell[0], 1.0)
                x, y = self.xy(*cell)
                self.settled.paste(spr, (int(x - spr.width / 2), int(y - spr.height / 2)), spr)
            else:
                still.append(cell)
        self.pending = still
        img = self.settled.copy()
        for cell in self.pending:
            age = sim.t - sim.wet[cell]
            s = max(0.1, ease_back(age / self.POP))
            spr = self.sprite(cell[0], round(s * 10) / 10)
            x, y = self.xy(*cell)
            img.paste(spr, (int(x - spr.width / 2), int(y - spr.height / 2)), spr)
        d = ImageDraw.Draw(img)
        if sim.deepest >= 0 and not sim.placed:           # the flood front line
            y = TOP + (sim.deepest + 1) * sim.cell
            gw = sim.cols * sim.cell
            d.line([sim.x0 - 24, y, sim.x0 - 6, y], fill=th["hook"], width=6)
            d.line([sim.x0 + gw + 6, y, sim.x0 + gw + 24, y], fill=th["hook"], width=6)
        for s in self.sparks:
            z = 2 + 3 * min(1.0, s[4] / 0.5)
            d.rectangle([s[0] - z, s[1] - z, s[0] + z, s[1] + z], fill=s[5])
        for txt, x, y, age, col in self.pops:
            size = 110 * (1 + 0.5 * (1 - ease_out(age / 0.18)))
            d.text((x, max(320, y - 120 * ease_out(age / 1.0))), txt, font=fit(d, txt, "seguibl.ttf", int(size), W - 80),
                   fill=blend(col, th["panel"], max(0.0, age - 0.9) * 3), anchor="mm", stroke_width=8, stroke_fill=th["ink"])
        self.header(d, sim)
        if self.end is not None and self.end > 0.8:
            self.end_card(d, sim, self.end - 0.8)
        if self.f < self.intro_frames:
            self.intro(img, (self.intro_frames - self.f) * DT, self.f * DT)
        return self.camera(img)

    def header(self, d, sim):
        th = self.th
        deep = max(0, sim.deepest + 1)
        pulse = 1 + 0.2 * ease_out(self.pulse)
        d.text((W / 2, 370), f"{deep} / {sim.rows}", font=font("seguibl.ttf", int(118 * pulse)), fill=th["text"],
               anchor="mm", stroke_width=6, stroke_fill=th["ink"])
        d.text((W / 2, 450), "ROWS DEEP", font=font("segoeuib.ttf", 34), fill=th["dim"], anchor="mm")
        x0, x1, y = W / 2 - 300, W / 2 + 300, 505
        d.rounded_rectangle([x0, y - 9, x1, y + 9], radius=9, fill=th["track"])
        d.rounded_rectangle([x0, y - 9, x0 + max(18, (x1 - x0) * deep / sim.rows), y + 9], radius=9,
                            fill=self.water(max(0, sim.deepest)))
        sub = f"{len(sim.wet)} BEADS OF WATER"
        d.text((W / 2, 548), sub, font=font("seguisb.ttf", 30), fill=th["hook"], anchor="mm", stroke_width=3,
               stroke_fill=th["ink"])

    def end_card(self, d, sim, t):
        th = self.th
        s = ease_back(t / 0.35)
        cy = TOP + sim.rows * sim.cell / 2
        hw, hh = (W / 2 - 60) * (0.6 + 0.4 * s), 175 * (0.6 + 0.4 * s)
        d.rounded_rectangle([W / 2 - hw, cy - hh, W / 2 + hw, cy + hh], radius=30, fill=th["panel"], outline=th["hook"], width=6)
        z = 0.5 + 0.5 * s
        if sim.made_it:
            big, col, line = "YES!", th["up"], f"through {len(sim.wet)} cells of water"
        else:
            n = sim.rows_short()
            big, col, line = "NO!", th["down"], f"stuck {n} row{'s' if n != 1 else ''} short"
        d.text((W / 2, cy - 100), "DID IT REACH THE BOTTOM?", font=font("segoeuib.ttf", int(38 * z)), fill=th["dim"], anchor="mm")
        d.text((W / 2, cy - 5), big, font=font("seguibl.ttf", int(150 * z)), fill=col, anchor="mm", stroke_width=6,
               stroke_fill=th["ink"])
        d.text((W / 2, cy + 85), line, font=font("segoeuib.ttf", int(44 * z)), fill=th["text"], anchor="mm")
        if t > 0.6:
            q = "Did you guess right? Comment YES or NO!"
            d.text((W / 2, cy + 142), q, font=fit(d, q, "segoeuib.ttf", 32, 2 * hw - 40), fill=th["dim"], anchor="mm")

    def intro(self, img, left, elapsed):
        th, sim = self.th, self.race
        shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(shade).rectangle([0, 240, W, H], fill=th["veil"])
        img.paste(shade, (0, 0), shade)
        d = ImageDraw.Draw(img)
        s = ease_back(elapsed / 0.35)
        hook = "WILL THE WATER REACH THE BOTTOM?"
        lines, f = gd.wrap(d, hook, "seguibl.ttf", int(104 * max(0.1, s)), W - 140, lines=2)
        y = 760
        for ln in lines:
            d.text((W / 2, y), ln, font=f, fill=th["hook"], anchor="mm", stroke_width=7, stroke_fill=th["ink"])
            y += f.size * 1.1
        if elapsed > 0.5:
            sub = f"{round(sim.knobs['p'] * 100)}% of the cells are open. Yes or no?"
            d.text((W / 2, 1010), sub, font=fit(d, sub, "segoeuib.ttf", 42, W - 140), fill=th["text"], anchor="mm",
                   stroke_width=4, stroke_fill=th["ink"])
        gd.countdown(d, left, 1260, 300, th)

    def camera(self, img):
        zoom = self.punch * self.punch_env() if self.punch else 0.0
        if self.shake < 0.4 and zoom < 0.002:
            return img
        k = self.clock * 60
        dx = self.shake * math.sin(k * 1.9 + 0.7) * 0.8
        dy = self.shake * math.sin(k * 2.7 + 2.1) * 0.6
        px, py = W / 2, H / 2
        z = 1 + zoom + max(abs(dx) / px, abs(dy) / (H - py)) + 0.001
        return img.transform((W, H), Image.AFFINE, (1 / z, 0, px - (px + dx) / z, 0, 1 / z, py - (py + dy) / z),
                             resample=Image.BILINEAR)
