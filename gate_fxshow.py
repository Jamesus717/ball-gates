"""Shared drawing for the formats with their own simulation (Galton board, ramp race, chaos pendulums).

FxShow holds everything that isn't the sim's own picture: the themed background and title, the hook +
3-2-1 countdown, sparks, shock rings, pop-up words, screen shake / punch zoom, confetti and the end-card
box. A format subclasses it and fills in decorate() (static art on the base image), draw() (the sim each
frame), on_event() (effects for the sim's events), header(), end_card() and hook()/sub().
Shape the same as RingsShow / FocusShow: advance(), frame(), update_fx(), done, slow, f.
"""
import math
import random

from PIL import Image, ImageDraw, ImageFilter

import gate_draw as gd
from gate_draw import blend, ease_back, ease_out, fit, font
from gate_sim import DT, H, W


class FxShow:
    TITLE = ""
    ARENA = (60, 600, W - 60, 1760)     # box that gets the soft glow (and no stars)
    COUNT_Y = 1250                       # where the 3-2-1 sits
    HOOK_Y = 720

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
        self.sprites = {}
        self.base = self.make_base()

    # ---- colours and sprites
    def palette(self, x):
        """Colour round the theme's 4 colours (cyclic), x from 0 to 1."""
        c = self.th["colours"] + [self.th["colours"][0]]
        p = (x % 1.0) * (len(c) - 1)
        i = min(len(c) - 2, int(p))
        return blend(c[i], c[i + 1], p - i)

    def sprite(self, colour, r):
        key = (colour, r)
        if key not in self.sprites:
            self.sprites[key] = gd.make_sprite(colour, r, 1.0, 1.0, self.th["ball_white"], self.th["rim"])
        return self.sprites[key]

    def ball(self, img, x, y, colour, r):
        spr = self.sprite(colour, r)
        img.paste(spr, (int(x - spr.width / 2), int(y - spr.height / 2)), spr)

    # ---- the still background
    def make_base(self):
        th = self.th
        img = Image.new("RGB", (W, H))
        d = ImageDraw.Draw(img)
        for i in range(64):
            d.rectangle([0, H * i / 64, W, H * (i + 1) / 64 + 1], fill=blend(th["bg_top"], th["bg_bot"], i / 64))
        x0, y0, x1, y1 = self.ARENA
        if th["stars"]:
            stars = random.Random(self.race.seed ^ 0x5EED)
            for _ in range(110):
                x, y = stars.uniform(0, W), stars.uniform(0, H)
                if x0 - 30 < x < x1 + 30 and y0 - 30 < y < y1 + 30:
                    continue
                s = stars.choice((1, 1, 2))
                d.ellipse([x - s, y - s, x + s, y + s], fill=blend(th["bg_top"], "#ffffff", stars.uniform(0.15, 0.45)))
        glow = Image.new("L", (W, H), 0)
        ImageDraw.Draw(glow).rounded_rectangle([x0, y0, x1, y1], radius=80, fill=110 if th["haze"] == "screen" else 170)
        glow = glow.filter(ImageFilter.GaussianBlur(70))
        img.paste(Image.new("RGB", (W, H), th["glow"]), (0, 0), glow)
        d = ImageDraw.Draw(img)
        tf = fit(d, self.TITLE, "seguibl.ttf", 86, W - 80)
        g2 = Image.new("L", (W, 320), 0)
        ImageDraw.Draw(g2).text((W / 2, 190), self.TITLE, font=tf, fill=150 if th["haze"] == "screen" else 210,
                                anchor="mm", stroke_width=8)
        g2 = g2.filter(ImageFilter.GaussianBlur(18))
        img.paste(Image.new("RGB", (W, 320), th["glow"]), (0, 0), g2)
        d = ImageDraw.Draw(img)
        d.text((W / 2, 190), self.TITLE, font=tf, fill=th["text"], anchor="mm")
        self.decorate(img)
        return img

    def decorate(self, img):
        pass

    # ---- effects
    def kick(self, shake=0.0, punch=0.0):
        self.shake = max(self.shake, shake)
        if punch:
            self.punch, self.punch_t = max(punch, self.punch * self.punch_env()), 0.0

    def punch_env(self):
        t = self.punch_t
        return ease_out(t / 0.07) if t < 0.07 else math.exp(-(t - 0.07) / 0.22)

    def burst(self, x, y, n=40, cols=None, speed=(200, 760), shock=True):
        cols = cols or self.th["colours"]
        if shock:
            self.shocks.append([x, y, 0.0])
        for _ in range(n):
            a, sp = self.fx.uniform(0, 2 * math.pi), self.fx.uniform(*speed)
            self.sparks.append([x, y, sp * math.cos(a), sp * math.sin(a), self.fx.uniform(0.35, 0.8), self.fx.choice(cols)])

    def pop(self, text, x, y, col=None):
        self.pops.append([text, x, y, 0.0, col or self.th["up"]])

    def confetti(self, y=700):
        for _ in range(120):
            self.sparks.append([W / 2, y, self.fx.uniform(-520, 520), self.fx.uniform(-900, -100),
                                self.fx.uniform(1.6, 2.6), self.fx.choice(gd.CONFETTI)])

    # ---- stepping
    def advance(self, fx_dt=DT):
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
        events = self.race.step()
        for ev in events:
            if ev[0] == "podium":
                self.done, self.end = True, 0.0
                self.confetti()
            self.on_event(*ev)
        self.update_fx(fx_dt)
        return events

    def on_event(self, kind, i, g):
        pass

    def update_fx(self, dt):
        self.clock += dt
        self.shake *= math.exp(-dt * 9)
        self.punch_t += dt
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
        th = self.th
        img = self.base.copy()
        self.draw(img)
        d = ImageDraw.Draw(img)
        for x, y, age in self.shocks:
            e = ease_out(age / 0.6)
            rr = 20 + 200 * e
            d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=blend(th["flash"], th["panel"], e),
                      width=max(1, int(10 * (1 - e))))
        for s in self.sparks:
            z = 2 + 3 * min(1.0, s[4] / 0.5)
            d.rectangle([s[0] - z, s[1] - z, s[0] + z, s[1] + z], fill=s[5])
        for txt, x, y, age, col in self.pops:
            size = 80 * (1 + 0.5 * (1 - ease_out(age / 0.18)))
            d.text((x, max(640, y - 120 * ease_out(age / 1.0))), txt, font=fit(d, txt, "seguibl.ttf", int(size), W - 80),
                   fill=blend(col, th["panel"], max(0.0, age - 0.8) * 3), anchor="mm", stroke_width=7,
                   stroke_fill=th["ink"])
        self.header(d)
        if self.end is not None and self.end > 0.4:
            self.end_card(d, self.end - 0.4)
        if self.f < self.intro_frames:
            self.intro(img, (self.intro_frames - self.f) * DT, self.f * DT)
        return self.camera(img)

    def draw(self, img):
        pass

    def header(self, d):
        pass

    def end_card(self, d, t):
        pass

    def card(self, d, t, cy, hh):
        """The pop-in end-card box. Returns (z, half width) for sizing the text inside."""
        s = ease_back(t / 0.35)
        hw, h2 = (W / 2 - 60) * (0.6 + 0.4 * s), hh * (0.6 + 0.4 * s)
        d.rounded_rectangle([W / 2 - hw, cy - h2, W / 2 + hw, cy + h2], radius=30, fill=self.th["panel"],
                            outline=self.th["hook"], width=6)
        return 0.5 + 0.5 * s, hw

    def big(self, d, x, y, text, px, col, file="seguibl.ttf", stroke=6):
        d.text((x, y), text, font=font(file, px), fill=col, anchor="mm", stroke_width=stroke, stroke_fill=self.th["ink"])

    def hook(self):
        return self.TITLE

    def sub(self):
        return ""

    def intro(self, img, left, elapsed):
        th = self.th
        shade = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(shade).rectangle([0, 240, W, H], fill=th["veil"])
        img.paste(shade, (0, 0), shade)
        d = ImageDraw.Draw(img)
        s = ease_back(elapsed / 0.35)
        lines, f = gd.wrap(d, self.hook(), "seguibl.ttf", int(96 * max(0.1, s)), W - 140, lines=3)
        y = self.HOOK_Y
        for ln in lines:
            d.text((W / 2, y), ln, font=f, fill=th["hook"], anchor="mm", stroke_width=7, stroke_fill=th["ink"])
            y += f.size * 1.1
        sub = self.sub()
        if elapsed > 0.5 and sub:
            d.text((W / 2, y + 40), sub, font=fit(d, sub, "segoeuib.ttf", 40, W - 140), fill=th["text"], anchor="mm",
                   stroke_width=4, stroke_fill=th["ink"])
        gd.countdown(d, left, self.COUNT_Y, 300, th)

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
