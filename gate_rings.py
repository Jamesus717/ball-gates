"""Escape the rings: one ball drops inside a stack of rotating rings. Break them all, how many balls at the end?

Balls fall under gravity inside concentric rings. Each ring has a gap and turns. The first ball to
slip through the gap of the innermost ring breaks it (pop + sound) and every ball splits into
more (x2, x3 ...), then the crowd falls into the next ring, and so on until the last ring breaks.
The number of balls at the end is the question the video asks: "HOW MANY BALLS AT THE END?"

No drawing in the simulation (Rings): fixed 1/60 s steps from a seed and a saved layout, so the same
JSON always plays the same video. RingsShow draws it (1080x1920 like the other formats, same themes,
sounds and audio mixer). batch.py --format rings uses find_rings(); gate_video.py renders it.
"""
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter

import gate_draw as gd
from gate_draw import blend, ease_back, ease_out, fit, font
from gate_sim import DT, H, W

CX, CY = W / 2, 1050            # middle of the rings
R0, RING_W = 112, 14            # inner radius of the first ring, ring thickness
OUTER = 456                     # radius of the last ring (more rings = tighter spacing)
WALL_GAP = 52                   # the bowl round the last ring
GRAVITY = 1800.0
HEAP_W = 340.0                  # half width of the heap at the end
VMIN = 760.0                    # balls always bounce off a ring at least this fast: they never settle
SUB = 3                         # physics sub-steps per frame (fast balls can't tunnel through a ring)
MAX_BALLS = 1500
ARC0, ARC_STEP = 58, 6          # gap length in px for the first ring, and how much longer each ring out is
SPEED = (0.8, 1.7)              # ring turn speed range, radians per second
LEN_RANGE = (16.0, 34.0)        # seconds from the drop to the last ring breaking
FINAL_RANGE = (200, 1300)
TICK_GAP = 0.09
TITLE = "ESCAPE THE RINGS"
HOOK = "HOW MANY BALLS AT THE END?"
EXTRA_KEYS = ("theme", "format", "gravity")
SHAKE_BREAK = [2.5, 3.5, 4.5, 5.5, 6.5, 8, 9.5, 11]


def ball_radius(count):
    return max(7.0, 19.0 - 1.25 * math.log2(max(1, count)))


class Ball:
    __slots__ = ("x", "y", "vx", "vy", "gen", "layer")


def make_layout(rng):
    """Ring settings from a random generator: radius, turn speed, gap, and what breaking it multiplies by."""
    n = rng.choice([6, 7, 7, 8])
    while True:
        mults = [rng.choice([2, 2, 2, 3]) for _ in range(n - 1)] + [rng.choice([3, 4, 5])]
        if FINAL_RANGE[0] <= math.prod(mults) <= FINAL_RANGE[1]:
            break
    sp = (OUTER - R0) / (n - 1)
    rings = []
    for k in range(n):
        r = R0 + sp * k
        arc = ARC0 + ARC_STEP * k                                  # gap length in px: wider arcs for the outer rings
        speed = rng.uniform(SPEED[0], SPEED[1]) * (1 if k % 2 == 0 else -1) * (1 if rng.random() < 0.85 else -1)
        rings.append({"r": round(r, 1), "speed": round(speed, 3), "phase": round(rng.uniform(0, 2 * math.pi), 3),
                      "gap": round(arc / r, 3), "mult": mults[k]})
    return rings


class Rings:
    """The simulation. step() = one 1/60 s; events are (kind, ring, ring) like the ball gates' events."""
    FORMAT = "rings"

    def __init__(self, seed, rings, extra=None):
        self.seed, self.rings = seed, [dict(r) for r in rings]
        self.extra = dict(extra or {})
        self.rng = random.Random(seed)
        self.wall = self.rings[-1]["r"] + WALL_GAP
        self.broken = 0                       # rings broken so far: ring `broken` is the one in play
        self.broke_at = [None] * len(self.rings)
        self.t, self.steps = 0.0, 0
        self.last_tick = -1.0
        self.placed, self.done_at = False, None
        self.r = ball_radius(1)
        self.gravity = float(self.extra.get("gravity", GRAVITY))   # while rings are left; the bowl always has full gravity
        self.balls = []
        if self.gravity < GRAVITY * 0.5:                  # floaty: the first ball needs a push to get going
            a = self.rng.uniform(0, 2 * math.pi)
            self.add(CX, CY, VMIN * math.cos(a), VMIN * math.sin(a))
        else:
            self.add(CX, CY - 8, self.rng.uniform(-60, 60), 0.0)
        self.hit = 0.0                        # drawing: how hard the ring was just hit

    def add(self, x, y, vx, vy):
        b = Ball()
        b.x, b.y, b.vx, b.vy, b.gen = x, y, vx, vy, self.broken
        b.layer = self.rng.uniform(0.1, 1.0)                  # how high up the heap this ball comes to rest
        self.balls.append(b)

    def angle(self, k, t):
        ring = self.rings[k]
        return ring["phase"] + ring["speed"] * t

    def in_gap(self, k, dx, dy, margin):
        ring = self.rings[k]
        d = math.atan2(dy, dx) - self.angle(k, self.t)
        d = (d + math.pi) % (2 * math.pi) - math.pi
        return abs(d) < ring["gap"] / 2 - margin

    def step(self):
        self.steps += 1
        self.t = self.steps * DT
        events = []
        dt = DT / SUB
        rng = self.rng
        r = self.r
        for _ in range(SUB):
            k = self.broken
            ring = self.rings[k] if k < len(self.rings) else None
            lim = (ring["r"] - RING_W / 2 if ring else self.wall) - r
            hit = 0.0
            crossed = None
            heap = min(260.0, r * 1.7 * math.sqrt(len(self.balls)))
            g = self.gravity if ring else GRAVITY
            for b in self.balls:
                b.vy += g * dt
                b.x += b.vx * dt
                b.y += b.vy * dt
                dx, dy = b.x - CX, b.y - CY
                dist = math.hypot(dx, dy)
                lim_b = lim
                if ring is None and dy > 0:                  # the bowl at the end: the balls pile up in a heap
                    lim_b = lim - b.layer * heap * max(0.0, 1 - (dx / HEAP_W) ** 2)
                if dist <= lim_b:
                    continue
                if ring:
                    margin = r / ring["r"] * 0.6
                    if self.in_gap(k, dx, dy, margin):
                        if dist > ring["r"] and crossed is None:
                            crossed = b
                        continue
                nx, ny = dx / dist, dy / dist
                vn = b.vx * nx + b.vy * ny
                b.x, b.y = CX + nx * lim_b, CY + ny * lim_b
                if vn > 0:
                    if ring:
                        out = max(VMIN * rng.uniform(0.8, 1.15), vn * 0.95)
                        spin = ring["speed"] * ring["r"] * 0.22
                        tx, ty = -ny, nx
                        vt = b.vx * tx + b.vy * ty
                        vt += (spin - vt) * 0.18 + rng.uniform(-170, 170)
                        b.vx, b.vy = -nx * out + tx * vt, -ny * out + ty * vt
                        hit = max(hit, min(1.0, vn / 1500))
                    else:                                   # the bowl at the end: the pile settles
                        b.vx, b.vy = b.vx - 1.5 * vn * nx, b.vy - 1.5 * vn * ny
                        b.vx *= 0.9
            if hit and self.t - self.last_tick >= TICK_GAP:
                self.last_tick = self.t
                events.append(("tick", 0, min(k, 5)))
            self.hit = max(self.hit * 0.9, hit)
            if crossed is not None and ring:
                events += self.break_ring(crossed)
        return events

    def break_ring(self, escaper):
        k = self.broken
        ring = self.rings[k]
        self.broke_at[k] = self.t
        self.broken += 1
        events = [("break", 0, k), ("burst", 0, k)]
        self.hit = 1.0
        before = len(self.balls)
        want = min(MAX_BALLS, before * ring["mult"])
        src = list(self.balls)
        while len(self.balls) < want:
            p = self.rng.choice(src)
            ang = self.rng.uniform(0, 2 * math.pi)
            sp = self.rng.uniform(120, 380)
            self.add(p.x + self.rng.uniform(-3, 3), p.y + self.rng.uniform(-3, 3), p.vx * 0.5 + math.cos(ang) * sp,
                     p.vy * 0.5 + math.sin(ang) * sp)
        self.r = ball_radius(len(self.balls))
        if self.broken == len(self.rings):
            self.placed, self.done_at = True, self.t
            events.append(("finish", 0, k))
            events.append(("podium", -1, 0))
        return events

    def to_dict(self):
        d = {"format": self.FORMAT, "seed": self.seed, "rings": self.rings}
        d.update(self.extra)
        if self.placed:
            d["results"] = {"balls": len(self.balls), "time": round(self.done_at, 3)}
        return d

    @classmethod
    def from_dict(cls, d):
        return cls(d["seed"], d["rings"], {k: d[k] for k in EXTRA_KEYS if k in d})


def run(seed, rings, cap=60.0, cls=None, extra=None):
    """Headless: play the whole thing. Returns (seconds to the last break, final balls, break times) or None."""
    sim = (cls or Rings)(seed, rings, extra)
    while not sim.placed:
        sim.step()
        if sim.t > cap:
            return None
    return sim.done_at, len(sim.balls), list(sim.broke_at)


def find_rings(rng, tries=24, cls=None, extra=None):
    """A layout whose race lasts LEN_RANGE seconds with no ring taking forever. Returns (seed, rings, info) or None."""
    best = None
    for _ in range(tries):
        seed = rng.randrange(10**9)
        rings = make_layout(rng)
        out = run(seed, rings, LEN_RANGE[1] + 2, cls, extra)
        if not out:
            continue
        length, balls, times = out
        if not LEN_RANGE[0] <= length <= LEN_RANGE[1]:
            continue
        gaps = [b - a for a, b in zip([0.0] + times[:-1], times)]
        # best: the first ring takes a moment (tension), the middle ones keep a steady beat, none drag
        score = -abs(length - 26) / 10 - max(gaps) / 8
        if best is None or score > best[0]:
            best = (score, seed, rings, {"length": round(length, 2), "balls": balls, "rings": len(rings),
                                         "slowest_ring": round(max(gaps), 2),
                                         "mults": [r["mult"] for r in rings]})
        if score > -0.8:
            break
    return best[1:] if best else None


# ---- drawing ---------------------------------------------------------------------------------------------
class RingsShow:
    """A Rings sim plus everything needed to draw it. advance() = one physics step, frame() = the picture."""
    TITLE, HOOK = TITLE, HOOK

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        self.race = sim
        self.th = gd.THEMES.get(theme or sim.extra.get("theme") or "dark", gd.THEMES["dark"])
        self.intro_frames = round(intro / DT)
        self.beeps = beeps
        self.f = 0
        self.slow, self.done, self.end = None, False, None
        self.clock, self.shake, self.punch, self.punch_t = 0.0, 0.0, 0.0, 1.0
        self.fx = random.Random(sim.seed)
        self.sparks, self.shocks, self.ghosts, self.pops = [], [], [], []
        self.count_pulse = 0.0
        self.sprites = {}
        n = len(sim.rings)
        c = self.th["colours"]
        self.ring_col = [self.palette(k / max(1, n - 1)) for k in range(n)]
        self.masks = [self.make_mask(r) for r in sim.rings]
        self.solid = {}
        self.base = self.make_base()

    # ---- helpers
    def palette(self, x):
        """Colour along the theme's 4 colours, x from 0 to 1."""
        c = self.th["colours"]
        p = x * (len(c) - 1)
        i = min(len(c) - 2, int(p))
        return blend(c[i], c[i + 1], p - i)

    def make_mask(self, ring):
        """The ring as an anti-aliased mask with its gap centred on angle 0 (3 o'clock). Rotated every frame.
        Returns (mask, halo mask, half size)."""
        R = ring["r"]
        half = int(R + RING_W / 2 + 34)
        S = 4
        big = Image.new("L", (half * 2 * S, half * 2 * S), 0)
        d = ImageDraw.Draw(big)
        gap = math.degrees(ring["gap"]) / 2
        c = half * S
        box = [c - R * S, c - R * S, c + R * S, c + R * S]
        d.arc(box, gap, 360 - gap, fill=255, width=int(RING_W * S))
        for a in (gap, -gap):                                 # rounded ends
            ex, ey = c + R * S * math.cos(math.radians(a)), c + R * S * math.sin(math.radians(a))
            d.ellipse([ex - RING_W * S / 2, ey - RING_W * S / 2, ex + RING_W * S / 2, ey + RING_W * S / 2], fill=255)
        mask = big.resize((half * 2, half * 2), Image.LANCZOS)
        halo = mask.filter(ImageFilter.GaussianBlur(14)).point(lambda v: min(255, v * 2))
        return mask, halo, half

    def solid_of(self, k, colour, size):
        key = (k, colour)
        if key not in self.solid:
            self.solid[key] = Image.new("RGB", (size, size), colour)
        return self.solid[key]

    def sprite(self, gen, r):
        key = (gen % 4, round(r))
        if key not in self.sprites:
            self.sprites[key] = gd.make_sprite(self.th["colours"][gen % 4], r, 1.0, 1.0, self.th["ball_white"],
                                               self.th["rim"])
        return self.sprites[key]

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
                if math.hypot(x - CX, y - CY) < sim.wall + 20:
                    continue
                s = stars.choice((1, 1, 2))
                d.ellipse([x - s, y - s, x + s, y + s], fill=blend(th["bg_top"], "#ffffff", stars.uniform(0.15, 0.45)))
        # soft glow behind the arena
        glow = Image.new("L", (W, H), 0)
        ImageDraw.Draw(glow).ellipse([CX - sim.wall - 30, CY - sim.wall - 30, CX + sim.wall + 30, CY + sim.wall + 30],
                                     fill=130 if th["haze"] == "screen" else 190)
        glow = glow.filter(ImageFilter.GaussianBlur(60))
        img.paste(Image.new("RGB", (W, H), th["glow"]), (0, 0), glow)
        d = ImageDraw.Draw(img)
        if th["shadow"]:
            sh = Image.new("L", (W, H), 0)
            ImageDraw.Draw(sh).ellipse([CX - sim.wall + 6, CY - sim.wall + 14, CX + sim.wall + 6, CY + sim.wall + 14], fill=70)
            sh = sh.filter(ImageFilter.GaussianBlur(16))
            img.paste(Image.new("RGB", (W, H), th.get("shadow_col", "#5a6a8a")), (0, 0), sh)
        # the arena: a dark disc with faint guide circles where the rings sit, and the bowl round it
        wall = sim.wall
        d.ellipse([CX - wall, CY - wall, CX + wall, CY + wall], fill=th["panel"], outline=blend(th["panel"], th["text"], 0.35),
                  width=5)
        for ring in sim.rings:
            R = ring["r"]
            d.ellipse([CX - R, CY - R, CX + R, CY + R], outline=th["grid"], width=2)
        # title with a glow, like the other formats
        TITLE = self.title_text()
        tf = fit(d, TITLE, "seguibl.ttf", 80, W - 2 * 40)
        glow = Image.new("L", (W, 320), 0)
        ImageDraw.Draw(glow).text((W / 2, 190), TITLE, font=tf, fill=150 if th["haze"] == "screen" else 210, anchor="mm",
                                  stroke_width=8)
        glow = glow.filter(ImageFilter.GaussianBlur(18))
        img.paste(Image.new("RGB", (W, 320), th["glow"]), (0, 0), glow)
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
        for kind, i, k in events:
            if kind == "break":
                ring = sim.rings[k]
                col = self.ring_col[k]
                ang = sim.angle(k, sim.t)
                self.ghosts.append([k, ang, 0.0])
                self.shocks.append([ring["r"], 0.0, col])
                gx, gy = CX + ring["r"] * math.cos(ang), CY + ring["r"] * math.sin(ang)
                for _ in range(36):
                    a, sp = self.fx.uniform(0, 2 * math.pi), self.fx.uniform(150, 720)
                    self.sparks.append([gx + self.fx.uniform(-20, 20), gy + self.fx.uniform(-20, 20),
                                        sp * math.cos(a), sp * math.sin(a) - 120, self.fx.uniform(0.4, 0.95),
                                        self.fx.choice((col, blend(col, "#ffffff", 0.5), th["spark"] or blend(col, "#000000", 0.25)))])
                self.pops.append([f"x{ring['mult']}", CX, CY - 40, 0.0, th["up"]])
                self.count_pulse = 1.0
                self.kick(shake=SHAKE_BREAK[min(k, 7)], punch=0.02 + 0.004 * k)
            elif kind == "finish":
                self.kick(shake=12, punch=0.05)
            elif kind == "podium":
                self.done, self.end = True, 0.0
                for _ in range(120):
                    a = self.fx.uniform(0, 2 * math.pi)
                    self.sparks.append([CX, CY - 200, self.fx.uniform(-520, 520), self.fx.uniform(-900, -100),
                                        self.fx.uniform(1.6, 2.6), self.fx.choice(gd.CONFETTI)])
        self.update_fx(fx_dt)
        return events

    def update_fx(self, dt):
        self.clock += dt
        self.shake *= math.exp(-dt * 9)
        self.punch_t += dt
        self.count_pulse = max(0.0, self.count_pulse - dt * 2.5)
        if self.end is not None:
            self.end += dt
        for s in self.sparks[:]:
            s[4] -= dt
            if s[4] <= 0:
                self.sparks.remove(s)
                continue
            s[3] += 900 * dt
            s[0] += s[2] * dt
            s[1] += s[3] * dt
        for q in self.shocks[:]:
            q[1] += dt
            if q[1] > 0.55:
                self.shocks.remove(q)
        for q in self.ghosts[:]:
            q[2] += dt
            if q[2] > 0.4:
                self.ghosts.remove(q)
        for q in self.pops[:]:
            q[3] += dt
            if q[3] > 1.0:
                self.pops.remove(q)

    # ---- drawing
    def paste_ring(self, img, k, angle, colour, scale=1.0, fade=1.0, halo=False):
        mask, hmask, half = self.masks[k]
        m = (hmask if halo else mask).rotate(-math.degrees(angle), resample=Image.BILINEAR)
        if scale != 1.0:
            size = int(half * 2 * scale)
            m = m.resize((size, size), Image.BILINEAR)
            half = size // 2
        if fade < 1.0:
            m = m.point(lambda v: int(v * fade))
        x, y = int(CX - half), int(CY - half)
        img.paste(Image.new("RGB", m.size, colour), (x, y), m)

    def frame(self, alpha=1.0):
        th, sim = self.th, self.race
        img = self.base.copy()
        d = ImageDraw.Draw(img)
        k_now = sim.broken
        n = len(sim.rings)
        for k in range(n - 1, k_now - 1, -1):                    # outer rings first; broken ones are gone
            ang = sim.angle(k, sim.t)
            active = k == k_now
            col = self.ring_col[k]
            if active:
                self.paste_ring(img, k, ang, blend(th["panel"], col, 0.7), halo=True)
                col = blend(col, "#ffffff", 0.45 * sim.hit)
            else:
                col = blend(th["panel"], col, 0.55)
            self.paste_ring(img, k, ang, col)
        for k, ang, age in self.ghosts:                          # the broken ring pops outwards and fades
            e = ease_out(age / 0.4)
            self.paste_ring(img, k, ang, blend(self.ring_col[k], "#ffffff", 0.6), scale=1 + 0.22 * e, fade=1 - e)
        d = ImageDraw.Draw(img)
        for R, age, col in self.shocks:
            e = ease_out(age / 0.55)
            rr = R + 70 * e
            d.ellipse([CX - rr, CY - rr, CX + rr, CY + rr], outline=blend(th["flash"], col, e), width=max(1, int(9 * (1 - e))))
        r = sim.r
        for b in sim.balls:
            spr = self.sprite(b.gen, r)
            img.paste(spr, (int(b.x - spr.width / 2), int(b.y - spr.height / 2)), spr)
        d = ImageDraw.Draw(img)
        for s in self.sparks:
            z = 2 + 3 * min(1.0, s[4] / 0.5)
            d.rectangle([s[0] - z, s[1] - z, s[0] + z, s[1] + z], fill=s[5])
        for txt, x, y, age, col in self.pops:
            size = 150 * (1 + 0.5 * (1 - ease_out(age / 0.18)))
            d.text((x, y - 170 * ease_out(age / 0.9)), txt, font=font("seguibl.ttf", size),
                   fill=blend(col, th["panel"], max(0.0, age - 0.7) * 3), anchor="mm", stroke_width=8, stroke_fill=th["ink"])
        self.header(d, sim)
        if self.end is not None and self.end > 0.4:
            self.end_card(d, sim, self.end - 0.4)
        if self.f < self.intro_frames:
            self.intro(img, (self.intro_frames - self.f) * DT, self.f * DT)
        return self.camera(img)

    def header(self, d, sim):
        th = self.th
        n = len(sim.rings)
        shown = len(sim.balls)
        pulse = 1 + 0.22 * ease_out(self.count_pulse)
        num = f"{shown:,}"
        d.text((W / 2, 400), num, font=font("seguibl.ttf", int(124 * pulse)), fill=th["text"], anchor="mm",
               stroke_width=6, stroke_fill=th["ink"])
        d.text((W / 2, 480), "BALL" if shown == 1 else "BALLS", font=font("segoeuib.ttf", 34), fill=th["dim"], anchor="mm")
        # ring pips and what the next break does
        pw = 46
        x0 = W / 2 - n * pw / 2
        for k in range(n):
            c = self.ring_col[k]
            d.rounded_rectangle([x0 + k * pw + 4, 512, x0 + (k + 1) * pw - 4, 528], radius=6,
                                fill=c if k < sim.broken else th["track"], outline=blend(th["panel"], c, 0.6), width=2)
        if sim.broken < n:
            d.text((W / 2, 262), f"RING {sim.broken + 1}/{n}  -  BREAK IT FOR x{sim.rings[sim.broken]['mult']}",
                   font=fit(d, "RING 8/8  -  BREAK IT FOR x5", "seguisb.ttf", 38, W - 80), fill=th["hook"], anchor="mm",
                   stroke_width=4, stroke_fill=th["ink"])
        else:
            d.text((W / 2, 262), "ALL RINGS BROKEN!", font=font("seguisb.ttf", 40), fill=th["hook"], anchor="mm",
                   stroke_width=4, stroke_fill=th["ink"])

    def end_card(self, d, sim, t):
        th = self.th
        s = ease_back(t / 0.35)
        final = len(sim.balls)
        shown = int(final * ease_out(t / 1.1))
        cy = CY + 40
        hw, hh = (W / 2 - 60) * (0.6 + 0.4 * s), 175 * (0.6 + 0.4 * s)
        d.rounded_rectangle([W / 2 - hw, cy - hh, W / 2 + hw, cy + hh], radius=30, fill=th["panel"], outline=th["hook"], width=6)
        d.text((W / 2, cy - 100), "FINAL COUNT", font=font("segoeuib.ttf", int(40 * (0.5 + 0.5 * s))), fill=th["dim"], anchor="mm")
        d.text((W / 2, cy - 10), f"{shown:,}", font=font("seguibl.ttf", int(150 * (0.5 + 0.5 * s))), fill=th["hook"],
               anchor="mm", stroke_width=6, stroke_fill=th["ink"])
        d.text((W / 2, cy + 85), "balls from just 1", font=font("segoeuib.ttf", int(44 * (0.5 + 0.5 * s))), fill=th["text"], anchor="mm")
        if t > 0.6:
            q = "How close was your guess? Comment below!"
            d.text((W / 2, cy + 142), q, font=fit(d, q, "segoeuib.ttf", 32, 2 * hw - 40), fill=th["dim"], anchor="mm")

    def intro(self, img, left, elapsed):
        """The hook before the drop: the question, '1 ball', and a 3-2-1 countdown over the rings."""
        th = self.th
        wall = self.race.wall
        shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(shade).ellipse([CX - wall + 6, CY - wall + 6, CX + wall - 6, CY + wall - 6], fill=th["veil"])
        img.paste(shade, (0, 0), shade)
        d = ImageDraw.Draw(img)
        s = ease_back(elapsed / 0.35)
        lines, f = gd.wrap(d, self.HOOK, "seguibl.ttf", int(100 * max(0.1, s)), 2 * wall - 160, lines=2)
        y = CY - 280
        for line in lines:
            d.text((W / 2, y), line, font=f, fill=th["hook"], anchor="mm", stroke_width=7, stroke_fill=th["ink"])
            y += f.size * 1.1
        if elapsed > 0.5:
            sub = self.sub_text()
            d.text((W / 2, CY - 60), sub, font=fit(d, sub, "segoeuib.ttf", 40, 2 * wall - 160), fill=th["text"], anchor="mm",
                   stroke_width=4, stroke_fill=th["ink"])
        gd.countdown(d, left, CY + 150, 300, th)

    def title_text(self):
        return self.TITLE

    def sub_text(self):
        return f"{len(self.race.rings)} rings. Every ring multiplies the balls."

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


# ---- low / zero gravity ----------------------------------------------------------------------------------
FLOAT_GRAVITY = (0.0, 0.0, 0.06, 0.12)      # share of normal gravity while rings are left (0 = zero gravity)


class FloatRings(Rings):
    """The same rings with (almost) no gravity: the balls fly in straight lines and ricochet round the ring
    until one slips out. When the last ring breaks, gravity switches back on and the whole crowd rains down."""
    FORMAT = "floatrings"

    def __init__(self, seed, rings, extra=None):
        extra = dict(extra or {})
        extra.setdefault("gravity", 0.0)
        super().__init__(seed, rings, extra)


class FloatRingsShow(RingsShow):
    HOOK = "NO GRAVITY. HOW MANY BALLS AT THE END?"

    def title_text(self):
        return "ZERO GRAVITY RINGS" if self.race.gravity == 0 else "LOW GRAVITY RINGS"

    def sub_text(self):
        g = self.race.gravity / GRAVITY
        what = "zero gravity" if g == 0 else f"{round(g * 100)}% gravity"
        return f"{len(self.race.rings)} rings, {what}. Every ring multiplies the balls."

    def header(self, d, sim):
        super().header(d, sim)
        th = self.th
        if sim.broken < len(sim.rings):
            g = sim.gravity / GRAVITY
            txt = "GRAVITY: OFF" if g == 0 else f"GRAVITY: {round(g * 100)}%"
            col = th["dim"]
        else:
            txt, col = "GRAVITY: ON!", th["down"]
        d.text((W / 2, 566), txt, font=font("segoeuib.ttf", 34), fill=col, anchor="mm", stroke_width=3,
               stroke_fill=th["ink"])
