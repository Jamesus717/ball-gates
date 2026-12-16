"""The shared part of a "one simulation, one picture" show (mystery drawing, sorting race).

gate_video.render drives a show like RingsShow: advance() = one physics step, frame() = the picture,
plus update_fx(), done, slow, f and race (the sim). A subclass draws its own frame() and reacts to the
sim's events in on_step().
"""
import math
import random

from PIL import Image, ImageDraw, ImageFilter

import gate_draw as gd
from gate_draw import blend, ease_out, fit, font
from gate_sim import DT, H, W


def background(th, seed, title, title_y=190):
    """The theme's gradient, stars and the title with a glow, as in the other formats."""
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    steps = 64
    for i in range(steps):
        d.rectangle([0, H * i / steps, W, H * (i + 1) / steps + 1], fill=blend(th["bg_top"], th["bg_bot"], i / steps))
    if th["stars"]:
        stars = random.Random(seed ^ 0x5EED)
        for _ in range(110):
            x, y, s = stars.uniform(0, W), stars.uniform(0, H), stars.choice((1, 1, 2))
            d.ellipse([x - s, y - s, x + s, y + s], fill=blend(th["bg_top"], "#ffffff", stars.uniform(0.15, 0.45)))
    tf = fit(d, title, "seguibl.ttf", 80, W - 80)
    glow = Image.new("L", (W, 260), 0)
    ImageDraw.Draw(glow).text((W / 2, 130), title, font=tf, fill=150 if th["haze"] == "screen" else 210, anchor="mm",
                              stroke_width=8)
    glow = glow.filter(ImageFilter.GaussianBlur(18))
    img.paste(Image.new("RGB", (W, 260), th["glow"]), (0, title_y - 130), glow)
    ImageDraw.Draw(img).text((W / 2, title_y), title, font=tf, fill=th["text"], anchor="mm")
    return img


class SimShow:
    CENTRE = (W / 2, H / 2)     # where the camera punches in

    def __init__(self, sim, intro=0.0, theme=None, beeps=True):
        self.race = sim
        self.th = gd.THEMES.get(theme or sim.extra.get("theme") or "dark", gd.THEMES["dark"])
        self.intro_frames = round(intro / DT)
        self.beeps = beeps
        self.f = 0
        self.slow, self.done, self.end = None, False, None
        self.clock, self.shake, self.punch, self.punch_t = 0.0, 0.0, 0.0, 1.0
        self.fx = random.Random(sim.seed)
        self.sparks = []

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
        if any(e[0] == "podium" for e in events):
            self.done, self.end = True, 0.0
        self.on_step(events)
        self.update_fx(fx_dt)
        return events

    def on_step(self, events):
        pass

    def update_fx(self, dt):
        self.clock += dt
        self.shake *= math.exp(-dt * 9)
        self.punch_t += dt
        if self.end is not None:
            self.end += dt
        alive = []
        for s in self.sparks:
            s[4] -= dt
            if s[4] > 0:
                s[3] += 900 * dt
                s[0] += s[2] * dt
                s[1] += s[3] * dt
                alive.append(s)
        self.sparks = alive

    def kick(self, shake=0.0, punch=0.0):
        self.shake = max(self.shake, shake)
        if punch:
            self.punch, self.punch_t = max(punch, self.punch * self.punch_env()), 0.0

    def punch_env(self):
        t = self.punch_t
        return ease_out(t / 0.07) if t < 0.07 else math.exp(-(t - 0.07) / 0.22)

    def confetti(self, x, y, n=120):
        for _ in range(n):
            self.sparks.append([x, y, self.fx.uniform(-520, 520), self.fx.uniform(-900, -100),
                                self.fx.uniform(1.6, 2.6), self.fx.choice(gd.CONFETTI)])

    # ---- drawing
    def draw_sparks(self, d):
        for s in self.sparks:
            z = 2 + 3 * min(1.0, s[4] / 0.5)
            d.rectangle([s[0] - z, s[1] - z, s[0] + z, s[1] + z], fill=s[5])

    def intro_text(self, img, question, sub, y):
        """The hook before the start: a veil, the question (2 lines), one line under it and 3-2-1."""
        th = self.th
        left, elapsed = (self.intro_frames - self.f) * DT, self.f * DT
        shade = Image.new("RGBA", (W - 80, 700), th["veil"])
        img.paste(shade, (40, int(y - 120)), shade)
        d = ImageDraw.Draw(img)
        s = gd.ease_back(elapsed / 0.35)
        lines, f = gd.wrap(d, question, "seguibl.ttf", int(92 * max(0.1, s)), W - 160, lines=2)
        ty = y
        for line in lines:
            d.text((W / 2, ty), line, font=f, fill=th["hook"], anchor="mm", stroke_width=7, stroke_fill=th["ink"])
            ty += f.size * 1.15
        if elapsed > 0.5:
            d.text((W / 2, y + 225), sub, font=fit(d, sub, "segoeuib.ttf", 42, W - 140), fill=th["text"], anchor="mm",
                   stroke_width=4, stroke_fill=th["ink"])
        gd.countdown(d, left, y + 410, 270, th)

    def card(self, d, y0, y1, t):
        """An end card that pops in; returns the pop scale for the text inside."""
        th = self.th
        s = gd.ease_back(t / 0.35)
        k = 0.6 + 0.4 * s
        cy, hw, hh = (y0 + y1) / 2, (W / 2 - 60) * k, (y1 - y0) / 2 * k
        d.rounded_rectangle([W / 2 - hw, cy - hh, W / 2 + hw, cy + hh], radius=30, fill=th["panel"],
                            outline=th["hook"], width=6)
        return 0.5 + 0.5 * s

    def big(self, d, y, text, size, colour, width=W - 160):
        d.text((W / 2, y), text, font=fit(d, text, "seguibl.ttf", size, width), fill=colour, anchor="mm",
               stroke_width=6, stroke_fill=self.th["ink"])

    def camera(self, img):
        zoom = self.punch * self.punch_env() if self.punch else 0.0
        if self.shake < 0.4 and zoom < 0.002:
            return img
        k = self.clock * 60
        dx = self.shake * math.sin(k * 1.9 + 0.7) * 0.8
        dy = self.shake * math.sin(k * 2.7 + 2.1) * 0.6
        px, py = self.CENTRE
        z = 1 + zoom + max(abs(dx) / px, abs(dy) / (H - py)) + 0.001
        return img.transform((W, H), Image.AFFINE, (1 / z, 0, px - (px + dx) / z, 0, 1 / z, py - (py + dy) / z),
                             resample=Image.BILINEAR)
