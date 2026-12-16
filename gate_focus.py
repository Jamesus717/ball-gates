"""Focus burst: a few hundred balls burst from one point inside an ellipse. Will they ever meet again?

Act 1, the ellipse: every ball starts at one focus with the same speed. Any path focus -> wall -> other
focus is the same length (the long diameter, 2a), so all the balls arrive at the other focus at the same
instant, again and again: chaos snaps back into one dot. Act 2, a stadium (two half circles joined by
straight sides) of the same size: the same burst never comes back together.

No drawing in the simulation (Focus): no gravity, constant speed, exact ray-wall hits, fixed 1/60 s steps
from a seed and a few knobs saved in the JSON, so a re-render is identical. FocusShow draws it at
1080x1920 with the shared themes and sounds. formats/focus.py makes one; gate_video.py renders it.
"""
import math
import random

from PIL import Image, ImageDraw, ImageFilter

import gate_draw as gd
from gate_draw import blend, ease_back, ease_out, fit, font
from gate_sim import DT, H, W

CX, CY = W / 2, 1110             # middle of the arena
A = 470                           # half height (the long axis is vertical)
B_RANGE = (300, 400)              # half width
N_RANGE = (180, 320)              # balls
LEG_RANGE = (2.3, 3.1)            # seconds from one focus to the other
MEETS = (4, 5)                    # meetings shown in the ellipse
STADIUM_LEGS = 3                  # "meeting times" the stadium misses
MORPH = 1.6                       # seconds the ellipse takes to turn into a stadium (balls hold still)
BALL_R = 9
TICK_GAP = 0.07
TITLE = "ELLIPSE vs STADIUM"
EXTRA_KEYS = ("theme", "format")


class Focus:
    """The simulation. step() = one 1/60 s; events are (kind, i, g) like the ball gates' events."""

    def __init__(self, seed, knobs, extra=None):
        self.seed, self.knobs = seed, dict(knobs)
        self.extra = dict(extra or {})
        k = self.knobs
        self.a, self.b = A, k["b"]
        self.c = math.sqrt(self.a ** 2 - self.b ** 2)
        self.L = self.a - self.b                       # stadium: half length of the straight sides
        self.v = 2 * self.a / k["leg"]
        self.leg = k["leg"]
        self.t, self.steps = 0.0, 0
        self.phase = "ellipse"                         # ellipse -> morph -> stadium -> done
        self.phase_t = 0.0                             # seconds since this phase began
        self.meets = 0                                 # ellipse meetings so far
        self.misses = 0                                # stadium meeting times passed with no meeting
        self.placed, self.done_at = False, None
        self.last_tick = -1.0
        self.hits = 0                                  # wall hits this step (drawing: the wall glows)
        self.burst(-self.c)

    def burst(self, y0):
        """Every ball at (0, y0) in arena coordinates, same speed, angles all round."""
        n, rng = self.knobs["n"], random.Random(self.seed)
        off = rng.uniform(0, 2 * math.pi)
        self.balls = []                                # [x, y, dx, dy, colour index 0..1]
        for i in range(n):
            ang = off + 2 * math.pi * i / n
            self.balls.append([0.0, y0, math.cos(ang), math.sin(ang), i / n])
        self.origin = y0

    # ---- walls
    def inside(self, x, y):
        if self.phase == "ellipse":
            return x * x / self.b ** 2 + y * y / self.a ** 2 <= 1.0
        if abs(y) <= self.L:
            return abs(x) <= self.b
        cy = self.L if y > 0 else -self.L
        return x * x + (y - cy) ** 2 <= self.b ** 2

    def hit(self, x, y, dx, dy, dist):
        """(s, nx, ny): how far along the ray (x, y) + s*(dx, dy) it meets the wall (s <= dist), or None."""
        if self.phase == "ellipse":
            a2, b2 = self.a ** 2, self.b ** 2
            qa = dx * dx / b2 + dy * dy / a2
            qb = 2 * (x * dx / b2 + y * dy / a2)
            qc = x * x / b2 + y * y / a2 - 1
            disc = qb * qb - 4 * qa * qc
            if disc < 0:
                return None
            s = (-qb + math.sqrt(disc)) / (2 * qa)
            if not 1e-9 < s <= dist:
                return None
            hx, hy = x + s * dx, y + s * dy
            nx, ny = hx / b2, hy / a2
            m = math.hypot(nx, ny)
            return s, nx / m, ny / m
        best = None
        for side in (-1, 1):                           # straight sides
            if dx * side > 0:
                s = (side * self.b - x) / dx
                if 1e-9 < s <= dist and abs(y + s * dy) <= self.L and (best is None or s < best[0]):
                    best = (s, float(side), 0.0)
        for cy in (-self.L, self.L):                   # half circles
            px, py = x, y - cy
            qb = 2 * (px * dx + py * dy)
            qc = px * px + py * py - self.b ** 2
            disc = qb * qb - 4 * qc
            if disc < 0:
                continue
            s = (-qb + math.sqrt(disc)) / 2
            hy = y + s * dy
            if 1e-9 < s <= dist and (hy - cy) * cy > 0 and (best is None or s < best[0]):
                hx = x + s * dx
                best = (s, hx / self.b, (hy - cy) / self.b)
        return best

    def move(self, dist):
        hits = 0
        for ball in self.balls:
            x, y, dx, dy = ball[0], ball[1], ball[2], ball[3]
            left = dist
            for _ in range(4):
                h = self.hit(x, y, dx, dy, left)
                if h is None:
                    x, y = x + dx * left, y + dy * left
                    break
                s, nx, ny = h
                x, y = x + dx * s, y + dy * s
                dot = dx * nx + dy * ny
                dx, dy = dx - 2 * dot * nx, dy - 2 * dot * ny
                left -= s
                hits += 1
            ball[0], ball[1], ball[2], ball[3] = x, y, dx, dy
        return hits

    def step(self):
        self.steps += 1
        self.t = self.steps * DT
        events = []
        if self.phase == "done":
            return events
        before = self.phase_t
        self.phase_t += DT
        if self.phase == "morph":
            if self.phase_t >= MORPH:
                self.phase, self.phase_t = "stadium", 0.0
                self.burst(self.origin)
                events.append(("burst", 0, 0))
            return events
        self.hits = self.move(self.v * DT)
        if self.hits and self.t - self.last_tick >= TICK_GAP:
            self.last_tick = self.t
            events.append(("tick", (self.meets + self.misses) % 4, min(5, self.meets + self.misses)))
        k = int(self.phase_t / self.leg + 1e-9)
        if k > int(before / self.leg + 1e-9):           # a meeting time passed during this step
            if self.phase == "ellipse":
                self.meets += 1
                events += [("break", 0, min(5, self.meets)), ("burst", 0, self.meets)]
                if self.meets >= self.knobs["meets"]:
                    y = self.c if self.meets % 2 else -self.c
                    for ball in self.balls:            # they're all there: hold them while the wall changes
                        ball[0], ball[1] = 0.0, y
                    self.origin = y
                    self.phase, self.phase_t = "morph", 0.0
                    events.append(("vs", 0, 0))
            else:
                self.misses += 1
                events.append(("crack", 0, 0))
                if self.misses >= STADIUM_LEGS:
                    self.phase, self.placed, self.done_at = "done", True, self.t
                    events += [("finish", 0, 0), ("podium", -1, 0)]
        return events

    def spread(self):
        """How scattered the balls are: 0 = one dot, about 1 = all over the arena."""
        n = len(self.balls)
        mx = sum(b[0] for b in self.balls) / n
        my = sum(b[1] for b in self.balls) / n
        return min(1.0, sum(math.hypot(b[0] - mx, b[1] - my) for b in self.balls) / n / (self.b * 0.7))

    def to_dict(self):
        d = {"format": "focus", "seed": self.seed, "knobs": self.knobs}
        d.update(self.extra)
        if self.placed:
            d["results"] = {"meetings": self.meets, "stadium_meetings": 0, "time": round(self.done_at, 3)}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["knobs"], {k: d[k] for k in EXTRA_KEYS if k in d})


def make_knobs(rng):
    return {"b": rng.randrange(*B_RANGE), "n": rng.randrange(*N_RANGE), "leg": round(rng.uniform(*LEG_RANGE), 2),
            "meets": rng.choice(MEETS)}


def find_focus(rng):
    """(seed, knobs, info). Every layout works (it's geometry), so this only checks the length."""
    while True:
        seed, knobs = rng.randrange(10**9), make_knobs(rng)
        length = knobs["leg"] * (knobs["meets"] + STADIUM_LEGS) + MORPH
        if 15 <= length + 6.5 <= 45:                   # + intro and the end card
            return seed, knobs, {"balls": knobs["n"], "meetings": knobs["meets"], "length": round(length, 2),
                                 "width": knobs["b"] * 2}


# ---- drawing ---------------------------------------------------------------------------------------------
def outline_points(sim, morph, n=240):
    """The wall as n points: the ellipse turning into the stadium (morph 0 -> 1)."""
    pts = []
    for i in range(n):
        th = 2 * math.pi * i / n
        ex, ey = sim.b * math.cos(th), sim.a * math.sin(th)
        sy = sim.L * (1 if math.sin(th) > 0 else -1) + sim.b * math.sin(th)
        sx = sim.b * math.cos(th)
        pts.append((CX + ex + (sx - ex) * morph, CY + ey + (sy - ey) * morph))
    return pts


class FocusShow:
    """A Focus sim plus everything needed to draw it. advance() = one physics step, frame() = the picture."""

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        self.race = sim
        self.th = gd.THEMES.get(theme or sim.extra.get("theme") or "dark", gd.THEMES["dark"])
        self.intro_frames = round(intro / DT)
        self.beeps = beeps
        self.f = 0
        self.slow, self.done, self.end = None, False, None
        self.clock, self.shake, self.punch, self.punch_t = 0.0, 0.0, 0.0, 1.0
        self.fx = random.Random(sim.seed)
        self.sparks, self.shocks, self.pops = [], [], []
        self.glow = 0.0
        self.trails = []
        c = self.th["colours"]
        self.cols = [self.palette(i / 24) for i in range(24)]
        self.sprites = {}
        self.base = self.make_base()
        self.walls = {}

    def palette(self, x):
        """Colour round the theme's 4 colours (cyclic), x from 0 to 1."""
        c = self.th["colours"] + [self.th["colours"][0]]
        p = (x % 1.0) * (len(c) - 1)
        i = min(len(c) - 2, int(p))
        return blend(c[i], c[i + 1], p - i)

    def sprite(self, ci):
        if ci not in self.sprites:
            self.sprites[ci] = gd.make_sprite(self.cols[ci], BALL_R, 1.0, 1.0, self.th["ball_white"], self.th["rim"])
        return self.sprites[ci]

    def make_base(self):
        th, sim = self.th, self.race
        img = Image.new("RGB", (W, H))
        d = ImageDraw.Draw(img)
        steps = 64
        for i in range(steps):
            d.rectangle([0, H * i / steps, W, H * (i + 1) / steps + 1], fill=blend(th["bg_top"], th["bg_bot"], i / steps))
        if th["stars"]:
            stars = random.Random(sim.seed ^ 0x5EED)
            for _ in range(110):
                x, y = stars.uniform(0, W), stars.uniform(0, H)
                if abs(x - CX) < sim.b + 40 and abs(y - CY) < sim.a + 40:
                    continue
                s = stars.choice((1, 1, 2))
                d.ellipse([x - s, y - s, x + s, y + s], fill=blend(th["bg_top"], "#ffffff", stars.uniform(0.15, 0.45)))
        glow = Image.new("L", (W, H), 0)
        ImageDraw.Draw(glow).ellipse([CX - sim.b - 40, CY - sim.a - 40, CX + sim.b + 40, CY + sim.a + 40],
                                     fill=130 if th["haze"] == "screen" else 190)
        glow = glow.filter(ImageFilter.GaussianBlur(60))
        img.paste(Image.new("RGB", (W, H), th["glow"]), (0, 0), glow)
        d = ImageDraw.Draw(img)
        tf = fit(d, TITLE, "seguibl.ttf", 86, W - 2 * 40)
        g2 = Image.new("L", (W, 320), 0)
        ImageDraw.Draw(g2).text((W / 2, 190), TITLE, font=tf, fill=150 if th["haze"] == "screen" else 210, anchor="mm",
                                stroke_width=8)
        g2 = g2.filter(ImageFilter.GaussianBlur(18))
        img.paste(Image.new("RGB", (W, 320), th["glow"]), (0, 0), g2)
        d = ImageDraw.Draw(img)
        d.text((W / 2, 190), TITLE, font=tf, fill=th["text"], anchor="mm")
        return img

    def wall_mask(self, morph):
        """Anti-aliased (fill mask, outline mask) for the arena at this morph amount. Cached for 0 and 1."""
        key = round(morph, 3)
        if key in self.walls:
            return self.walls[key]
        S = 2
        pts = [(x * S, y * S) for x, y in outline_points(self.race, morph)]
        fill = Image.new("L", (W * S, H * S), 0)
        ImageDraw.Draw(fill).polygon(pts, fill=255)
        line = Image.new("L", (W * S, H * S), 0)
        ImageDraw.Draw(line).line(pts + [pts[0]], fill=255, width=10 * S, joint="curve")
        out = (fill.resize((W, H), Image.LANCZOS), line.resize((W, H), Image.LANCZOS))
        if key in (0.0, 1.0):
            self.walls[key] = out
        return out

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
        self.trails.append([(b[0], b[1]) for b in sim.balls])
        self.trails = self.trails[-7:]
        if sim.hits:
            self.glow = min(1.0, self.glow + 0.02 * sim.hits)
        for kind, i, g in events:
            if kind == "break":
                x, y = CX + sim.balls[0][0], CY + sim.balls[0][1]
                self.shocks.append([x, y, 0.0])
                for _ in range(40):
                    a, sp = self.fx.uniform(0, 2 * math.pi), self.fx.uniform(200, 760)
                    self.sparks.append([x, y, sp * math.cos(a), sp * math.sin(a), self.fx.uniform(0.35, 0.8),
                                        self.fx.choice(self.cols)])
                self.pops.append(["TOGETHER!" if g < 3 else f"AGAIN! x{g}", x, y - 90, 0.0, th["up"]])
                self.kick(shake=3 + g, punch=0.02 + 0.006 * g)
            elif kind == "vs":
                self.trails = []
                self.pops.append(["NOW A STADIUM...", CX, CY, 0.0, th["hook"]])
                self.kick(shake=6, punch=0.03)
            elif kind == "burst" and sim.phase == "stadium":
                self.trails = []
            elif kind == "crack":
                x, y = CX, CY + sim.origin * (1 if sim.misses % 2 == 0 else -1)
                self.pops.append(["NOPE", x, y, 0.0, th["down"]])
                self.kick(shake=2)
            elif kind == "podium":
                self.done, self.end = True, 0.0
                for _ in range(120):
                    self.sparks.append([CX, CY - 300, self.fx.uniform(-520, 520), self.fx.uniform(-900, -100),
                                        self.fx.uniform(1.6, 2.6), self.fx.choice(gd.CONFETTI)])
        self.update_fx(fx_dt)
        return events

    def update_fx(self, dt):
        self.clock += dt
        self.shake *= math.exp(-dt * 9)
        self.punch_t += dt
        self.glow *= math.exp(-dt * 5)
        if self.end is not None:
            self.end += dt
        for s in self.sparks[:]:
            s[4] -= dt
            if s[4] <= 0:
                self.sparks.remove(s)
                continue
            s[3] += 700 * dt
            s[0] += s[2] * dt
            s[1] += s[3] * dt
        for q in self.shocks[:]:
            q[2] += dt
            if q[2] > 0.6:
                self.shocks.remove(q)
        for q in self.pops[:]:
            q[3] += dt
            if q[3] > 1.1:
                self.pops.remove(q)

    # ---- drawing
    def frame(self, alpha=1.0):
        th, sim = self.th, self.race
        img = self.base.copy()
        morph = 0.0 if sim.phase == "ellipse" else 1.0
        if sim.phase == "morph":
            morph = ease_out(sim.phase_t / (MORPH * 0.8))
        fill, line = self.wall_mask(morph)
        img.paste(Image.new("RGB", (W, H), th["panel"]), (0, 0), fill)
        wall_col = blend(blend(th["panel"], th["colours"][1], 0.75), "#ffffff", 0.5 * self.glow)
        img.paste(Image.new("RGB", (W, H), wall_col), (0, 0), line)
        d = ImageDraw.Draw(img)
        if sim.phase == "ellipse" or (sim.phase == "morph" and morph < 0.6):
            fade = 1 - morph / 0.6
            for fy in (-sim.c, sim.c):                 # the two foci
                x, y = CX, CY + fy
                col = blend(th["panel"], th["hook"], 0.8 * fade)
                d.line([x - 14, y - 14, x + 14, y + 14], fill=col, width=4)
                d.line([x - 14, y + 14, x + 14, y - 14], fill=col, width=4)
        # trails, oldest faintest
        n = len(self.trails)
        if n > 1 and sim.phase in ("ellipse", "stadium"):
            for j in range(n - 1):
                k = (j + 1) / n
                p0, p1 = self.trails[j], self.trails[j + 1]
                for bi in range(0, len(p0), 1):
                    x0, y0 = p0[bi]
                    x1, y1 = p1[bi]
                    if abs(x1 - x0) + abs(y1 - y0) > 40:
                        continue
                    col = blend(th["panel"], self.cols[int(sim.balls[bi][4] * 24) % 24], 0.55 * k)
                    d.line([CX + x0, CY + y0, CX + x1, CY + y1], fill=col, width=max(2, int(8 * k)))
        for b in sim.balls:
            spr = self.sprite(int(b[4] * 24) % 24)
            img.paste(spr, (int(CX + b[0] - spr.width / 2), int(CY + b[1] - spr.height / 2)), spr)
        d = ImageDraw.Draw(img)
        for x, y, age in self.shocks:
            e = ease_out(age / 0.6)
            rr = 20 + 200 * e
            d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=blend(th["flash"], th["panel"], e), width=max(1, int(10 * (1 - e))))
        for s in self.sparks:
            z = 2 + 3 * min(1.0, s[4] / 0.5)
            d.rectangle([s[0] - z, s[1] - z, s[0] + z, s[1] + z], fill=s[5])
        for txt, x, y, age, col in self.pops:
            size = 86 * (1 + 0.5 * (1 - ease_out(age / 0.18)))
            d.text((x, max(CY - A + 90, y - 120 * ease_out(age / 1.0))), txt, font=fit(d, txt, "seguibl.ttf", int(size), W - 80),
                   fill=blend(col, th["panel"], max(0.0, age - 0.8) * 3), anchor="mm", stroke_width=7,
                   stroke_fill=th["ink"])
        self.header(d, sim)
        if self.end is not None and self.end > 0.4:
            self.end_card(d, sim, self.end - 0.4)
        if self.f < self.intro_frames:
            self.intro(img, (self.intro_frames - self.f) * DT, self.f * DT)
        return self.camera(img)

    def header(self, d, sim):
        th = self.th
        if sim.phase == "ellipse":
            line, big = "ELLIPSE", f"{sim.meets}"
            sub = "MEETING" if sim.meets == 1 else "MEETINGS"
        else:
            line, big, sub = "STADIUM", "0", "MEETINGS"
            if sim.phase == "morph":
                line, big = "ELLIPSE", f"{sim.meets}"
        d.text((W / 2, 290), line, font=font("seguisb.ttf", 46), fill=th["hook"], anchor="mm", stroke_width=4,
               stroke_fill=th["ink"])
        d.text((W / 2, 390), big, font=font("seguibl.ttf", 120), fill=th["text"], anchor="mm", stroke_width=6,
               stroke_fill=th["ink"])
        d.text((W / 2, 468), sub, font=font("segoeuib.ttf", 34), fill=th["dim"], anchor="mm")
        # spread meter: how scattered the balls are right now
        sp = sim.spread()
        x0, x1, y = W / 2 - 260, W / 2 + 260, 530
        d.rounded_rectangle([x0, y - 9, x1, y + 9], radius=9, fill=th["track"])
        d.rounded_rectangle([x0, y - 9, x0 + max(18, (x1 - x0) * sp), y + 9], radius=9,
                            fill=blend(th["up"], th["down"], sp))
        d.text((x0, y + 34), "TOGETHER", font=font("segoeuib.ttf", 26), fill=th["dim"], anchor="lm")
        d.text((x1, y + 34), "SCATTERED", font=font("segoeuib.ttf", 26), fill=th["dim"], anchor="rm")

    def end_card(self, d, sim, t):
        th = self.th
        s = ease_back(t / 0.35)
        cy = CY
        hw, hh = (W / 2 - 60) * (0.6 + 0.4 * s), 210 * (0.6 + 0.4 * s)
        d.rounded_rectangle([W / 2 - hw, cy - hh, W / 2 + hw, cy + hh], radius=30, fill=th["panel"], outline=th["hook"], width=6)
        z = 0.5 + 0.5 * s
        d.text((W / 2, cy - 140), "TIMES THEY MET AGAIN", font=font("segoeuib.ttf", int(38 * z)), fill=th["dim"], anchor="mm")
        d.text((W / 2 - 190, cy - 30), f"{sim.meets}", font=font("seguibl.ttf", int(140 * z)), fill=th["up"], anchor="mm",
               stroke_width=6, stroke_fill=th["ink"])
        d.text((W / 2 + 190, cy - 30), "0", font=font("seguibl.ttf", int(140 * z)), fill=th["down"], anchor="mm",
               stroke_width=6, stroke_fill=th["ink"])
        d.text((W / 2 - 190, cy + 70), "ELLIPSE", font=font("segoeuib.ttf", int(40 * z)), fill=th["text"], anchor="mm")
        d.text((W / 2 + 190, cy + 70), "STADIUM", font=font("segoeuib.ttf", int(40 * z)), fill=th["text"], anchor="mm")
        if t > 0.6:
            q = "Every path focus to focus is the same length. Did you know?"
            d.text((W / 2, cy + 150), q, font=fit(d, q, "segoeuib.ttf", 30, 2 * hw - 40), fill=th["dim"], anchor="mm")

    def intro(self, img, left, elapsed):
        th, sim = self.th, self.race
        shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(shade).rectangle([0, 240, W, H], fill=th["veil"])
        img.paste(shade, (0, 0), shade)
        d = ImageDraw.Draw(img)
        s = ease_back(elapsed / 0.35)
        hook = f"{len(sim.balls)} BALLS EXPLODE. WILL THEY EVER MEET AGAIN?"
        lines, f = gd.wrap(d, hook, "seguibl.ttf", int(96 * max(0.1, s)), W - 140, lines=3)
        y = CY - 420
        for ln in lines:
            d.text((W / 2, y), ln, font=f, fill=th["hook"], anchor="mm", stroke_width=7, stroke_fill=th["ink"])
            y += f.size * 1.1
        if elapsed > 0.5:
            sub = "Same speed, every direction. Ellipse first, then a stadium."
            d.text((W / 2, CY - 70), sub, font=fit(d, sub, "segoeuib.ttf", 40, W - 140), fill=th["text"], anchor="mm",
                   stroke_width=4, stroke_fill=th["ink"])
        gd.countdown(d, left, CY + 170, 300, th)

    def camera(self, img):
        zoom = self.punch * self.punch_env() if self.punch else 0.0
        if self.shake < 0.4 and zoom < 0.002:
            return img
        k = self.clock * 60
        dx = self.shake * math.sin(k * 1.9 + 0.7) * 0.8
        dy = self.shake * math.sin(k * 2.7 + 2.1) * 0.6
        px, py = W / 2, CY
        z = 1 + zoom + max(abs(dx) / px, abs(dy) / (H - py)) + 0.001
        return img.transform((W, H), Image.AFFINE, (1 / z, 0, px - (px + dx) / z, 0, 1 / z, py - (py + dy) / z),
                             resample=Image.BILINEAR)
