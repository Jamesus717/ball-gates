"""Draws the race as 1080x1920 (9:16) frames with Pillow.

One renderer for both the live game (gates.py, scaled down to fit the screen)
and the MP4 (gate_video.py, full size), so they always look the same.
Change the look here.
"""
import math
import os
import random

from PIL import Image, ImageDraw, ImageFont

from gate_sim import BALL_R, BOTTOM, GATE_H, GATES, H, PAD, SPAN, TOP, W, DT, column_x, fmt, short

COLOURS = ["#ff5c7a", "#3ec5ff", "#5cf2a4", "#ffcf4a"]
BG_TOP, BG_BOT = "#0b0f1a", "#161226"
PANEL, TRACK, TEXT, DIM = "#121a26", "#1d2736", "#eef2f7", "#6b7a8f"
MEDALS = ["#ffd54a", "#d7dde5", "#e0915a", "#7d8a9c"]
PLACES = ["1st", "2nd", "3rd", "4th"]
GATE_TAGS = {"tough": ("TOUGH", "#ff9d5c"), "weak": ("WEAK", "#9fb4cc"), "bouncy": ("BOUNCY", "#8dff6a"),
             "rapid": ("RAPID", "#d59bff"), "narrow": ("NARROW", "#ffe066")}
TITLE = "WHICH NUMBER WINS?"
PICK = "PICK 1, 2, 3 OR 4!"

CARD_TOP = 300           # header cards sit between here and TOP
FONTS = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
_fonts = {}


def blend(a, b, t):
    t = max(0.0, min(1.0, t))
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ca, cb))


def font(file, px):
    key = (file, px)
    if key not in _fonts:
        _fonts[key] = ImageFont.truetype(os.path.join(FONTS, file), px)
    return _fonts[key]


def fit(d, text, file, px, width, smallest=14):
    """Biggest font (up to px) that fits text in width."""
    while px > smallest and d.textlength(text, font=font(file, px)) > width:
        px -= 2
    return font(file, px)


def wrap(d, text, file, px, width, lines=2, smallest=16):
    """Split text into at most `lines` lines that fit width, shrinking the font if needed."""
    while True:
        f = font(file, px)
        out, cur = [], ""
        for word in text.split():
            test = f"{cur} {word}".strip()
            if d.textlength(test, font=f) <= width:
                cur = test
            else:
                out.append(cur)
                cur = word
        out.append(cur)
        out = [l for l in out if l]
        too_wide = any(d.textlength(l, font=f) > width for l in out)
        if (len(out) <= lines and not too_wide) or px <= smallest:
            return out[:lines], f
        px -= 2


def count_text(n):
    """Ball count, short enough for a narrow column."""
    if n < 10**6:
        return f"{n:,}"
    if n < 10**12:
        return short(n)
    return fmt(n)


def sound_name(kind, i, g):
    """The gate_sounds name for a race event, or None."""
    return {"tick": f"tick{i}", "break": f"break{min(g, 5)}", "finish": "finish", "podium": "podium",
            "count": "count", "go": "go"}.get(kind)


class LaneLook:
    """What a column looks like beyond the physics: sparks, flash, crown, placing."""

    def __init__(self, lane):
        self.lane, self.colour = lane, COLOURS[lane.i]
        self.gate_y = [TOP + SPAN * (g + 1) for g in range(GATES)]
        self.sparks, self.flash, self.crowned, self.place = [], 0.0, False, None
        self.shades = {}

    def shade(self, s):
        s = round(s, 2)
        if s not in self.shades:
            self.shades[s] = blend(self.colour, "#ffffff", s)
        return self.shades[s]


def grid(d, x0, x1):
    for y in range(int(TOP) + 40, int(BOTTOM), 40):
        d.line([x0 + 4, y, x1 - 4, y], fill="#161f2c", width=2)


def badge(d, cx, cy, r, i, c):
    """Round number badge: the number viewers pick."""
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=c, outline=TEXT, width=3)
    d.text((cx, cy - 2), str(i + 1), font=font("seguibl.ttf", int(r * 1.3)), fill="#0b0f1a", anchor="mm")


def draw_intro(img, race, left):
    """The hook before the drop: big 1 2 3 4, 'pick one', and a 3-2-1 countdown. left = seconds to go."""
    shade = Image.new("RGBA", (W, int(BOTTOM - TOP)), (6, 8, 14, 175))
    img.paste(shade, (0, int(TOP)), shade)
    d = ImageDraw.Draw(img)
    for lane in race.lanes:
        x0, x1 = column_x(lane.i)
        cx = (x0 + x1) / 2
        badge(d, cx, TOP + 190, 92, lane.i, COLOURS[lane.i])
    d.text((W / 2, TOP + 400), PICK, font=fit(d, PICK, "seguibl.ttf", 84, W - 2 * PAD), fill=TEXT, anchor="mm",
           stroke_width=6, stroke_fill="#0b0f1a")
    n = math.ceil(left - 1e-9)
    frac = n - left                                            # 0 at the start of each second, -> 1
    size = int(330 * (1.3 - 0.3 * min(1.0, frac * 4)))         # punches in, then settles
    col = blend("#ffffff", "#ffd54a", frac)
    d.text((W / 2, TOP + 700), str(n), font=font("seguibl.ttf", size), fill=col, anchor="mm",
           stroke_width=10, stroke_fill="#0b0f1a")
    return img


def make_base(race):
    """Everything that doesn't move: background, title, panels, rule names."""
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    steps = 64
    for i in range(steps):
        y0, y1 = H * i / steps, H * (i + 1) / steps + 1
        d.rectangle([0, y0, W, y1], fill=blend(BG_TOP, BG_BOT, i / steps))
    d.text((W / 2, 190), TITLE, font=fit(d, TITLE, "seguibl.ttf", 76, W - 2 * PAD), fill=TEXT, anchor="mm")
    for lane in race.lanes:
        c = COLOURS[lane.i]
        x0, x1 = column_x(lane.i)
        cx, cw = (x0 + x1) / 2, x1 - x0
        for g in (9, 6, 3):                                        # glow
            d.rectangle([x0 - g, TOP - g, x1 + g, BOTTOM + g], outline=blend(BG_TOP, c, 1.0 / g), width=2)
        d.rectangle([x0, TOP, x1, BOTTOM], fill=PANEL, outline=blend(PANEL, c, 0.55), width=3)
        grid(d, x0, x1)
        # header card
        d.rectangle([x0, CARD_TOP, x1, TOP - 14], fill=PANEL, outline=blend(PANEL, c, 0.4), width=2)
        d.rectangle([x0, CARD_TOP, x1, CARD_TOP + 7], fill=c)
        badge(d, cx, CARD_TOP, 30, lane.i, c)
        lines, f = wrap(d, lane.name, "segoeuib.ttf", 30, cw - 24)
        lh = f.size * 1.15
        y = 362 - lh * (len(lines) - 1) / 2
        for line in lines:
            d.text((cx, y), line, font=f, fill=TEXT, anchor="mm")
            y += lh
        start = f"START {count_text(lane.start)}"
        d.text((cx, 408), start, font=fit(d, start, "consolab.ttf", 22, cw - 24), fill=DIM, anchor="mm")
    return img


def draw_frame(base, race, looks):
    img = base.copy()
    d = ImageDraw.Draw(img)
    for lk in looks:
        ln, c = lk.lane, lk.colour
        x0, x1, cx = ln.x0, ln.x1, ln.cx
        cw = x1 - x0
        if lk.flash > 0:
            d.rectangle([x0 + 3, TOP + 3, x1 - 3, BOTTOM - 3], fill=blend(PANEL, c, lk.flash * 0.25))
            grid(d, x0, x1)
        if lk.crowned:
            d.rectangle([x0, TOP, x1, BOTTOM], outline=c, width=6)
        # header: live count, status, progress pips
        num = count_text(ln.count)
        d.text((cx, 458), num, font=fit(d, num, "seguisb.ttf", 58, cw - 20), fill=TEXT, anchor="mm")
        if ln.done_at is None:
            d.text((cx, 500), "balls", font=font("segoeui.ttf", 20), fill=DIM, anchor="mm")
        else:
            d.text((cx, 500), f"done in {ln.done_at:.1f}s", font=font("segoeuib.ttf", 20), fill=c, anchor="mm")
        pw = (cw - 40) / GATES
        for p in range(GATES):
            d.rectangle([x0 + 20 + p * pw + 3, 522, x0 + 20 + (p + 1) * pw - 3, 530], fill=c if p < ln.gate else TRACK)
        # gates still standing
        for g in range(ln.gate, GATES):
            gy, gate = lk.gate_y[g], ln.gates[g]
            d.rectangle([x0 + 4, gy, x1 - 4, gy + GATE_H], fill=TRACK)
            frac = ln.hp[g] / gate["hits"]
            full = min((cw - 8) / 2, cw / 2 * gate["width"])         # narrow gates: only the middle counts
            half = full * frac
            if half > 0.5:
                d.rectangle([cx - half, gy, cx + half, gy + GATE_H], fill=blend("#ffffff", c, 0.3 + 0.7 * frac))
            if gate["width"] < 1:                                    # dead zones either side of the target
                for a, b in ((x0 + 4, cx - full), (cx + full, x1 - 4)):
                    d.rectangle([a, gy, b, gy + GATE_H], fill="#3a4557")
                    for sx in range(int(a) + 4, int(b) - 8, 12):
                        d.line([sx, gy + GATE_H - 2, sx + 8, gy + 2], fill=PANEL, width=3)
                for sx in (cx - full, cx + full):
                    d.rectangle([sx - 3, gy - 5, sx + 3, gy + GATE_H + 5], fill=GATE_TAGS["narrow"][1])
            if gate["type"] in GATE_TAGS:                            # coloured edge so the type shows at a glance
                d.rectangle([x0 + 4, gy + GATE_H + 1, x1 - 4, gy + GATE_H + 4], fill=GATE_TAGS[gate["type"]][1])
        for b in ln.balls:
            d.ellipse([b.x - BALL_R, b.y - BALL_R, b.x + BALL_R, b.y + BALL_R], fill=lk.shade(b.shade))
        for g in range(ln.gate, GATES):                            # labels on top of the balls
            gy, gate = lk.gate_y[g], ln.gates[g]
            frac = ln.hp[g] / gate["hits"]
            tag, tag_colour = GATE_TAGS.get(gate["type"], (f"GATE {g + 1}", DIM))
            d.text((x0 + 10, gy - 16), tag, font=font("segoeuib.ttf", 17), fill=tag_colour, anchor="lm",
                   stroke_width=3, stroke_fill=PANEL)
            hp = f"{short(ln.hp[g])}/{short(gate['hits'])}" if g == ln.gate and frac < 1 else short(gate["hits"])
            d.text((x1 - 10, gy - 16), hp, font=font("consolab.ttf", 20), fill=TEXT, anchor="rm",
                   stroke_width=3, stroke_fill=PANEL)
        for s in lk.sparks:
            d.rectangle([s[0] - 3, s[1] - 3, s[0] + 3, s[1] + 3], fill="#ffffff")
        if lk.place is not None:
            rank, gap = lk.place
            medal = MEDALS[rank]
            my = (TOP + BOTTOM) / 2 - 60
            r = min(100, cw / 2 - 10)
            d.ellipse([cx - r, my - r, cx + r, my + r], fill=blend(PANEL, medal, 0.18), outline=medal, width=6)
            d.text((cx, my - 10), PLACES[rank], font=font("seguibl.ttf", 64), fill=medal, anchor="mm")
            d.text((cx, my + 50), f"{ln.done_at:.2f}s" if rank == 0 else f"+{gap:.2f}s",
                   font=font("segoeuib.ttf", 24), fill=medal, anchor="mm")
    # under the title: clock while racing, winner once someone finishes
    if race.winner is None:
        d.text((W / 2, 262), f"{race.t:.1f}s", font=font("consolab.ttf", 40), fill=DIM, anchor="mm")
    else:
        w = race.winner
        c = COLOURS[w.i]
        txt = f"#{w.i + 1} {w.name} wins!"
        f = fit(d, txt, "seguisb.ttf", 40, W - 2 * PAD - 40)
        x0, y0, x1, y1 = d.textbbox((W / 2, 262), txt, font=f, anchor="mm")
        d.rectangle([x0 - 20, y0 - 8, x1 + 20, y1 + 8], fill=PANEL, outline=c, width=3)
        d.text((W / 2, 262), txt, font=f, fill=c, anchor="mm")
    return img


class Show:
    """A race plus everything needed to draw it. advance() = one physics step, frame() = the picture."""

    def __init__(self, race, intro=0.0):
        """intro: seconds of 'pick a number' + countdown before the balls drop (0 = straight in)."""
        self.race = race
        self.intro_frames = round(intro / DT)
        self.f = 0
        self.looks = [LaneLook(l) for l in race.lanes]
        self.fx = random.Random(race.seed)                       # sparks only: keeps videos repeatable
        self.base = make_base(race)
        self.done = False                                        # True once every column has a placing

    def advance(self):
        """Step the race once. Returns its events: [(kind, column, gate)]."""
        race = self.race
        if self.f < self.intro_frames:                           # countdown: the race waits
            per = round(1 / DT)
            left = self.intro_frames - self.f
            events = [("count", -1, 0)] if left % per == 0 or self.f == 0 else []
            self.f += 1
            if self.f == self.intro_frames:
                events.append(("go", -1, 0))
            return events
        self.f += 1
        events = race.step()
        for kind, i, g in events:
            if kind == "break":
                lk = self.looks[i]
                lk.flash = 1.0
                gy = lk.gate_y[g] + GATE_H / 2
                for _ in range(18):
                    ang, sp = self.fx.uniform(0, 2 * math.pi), self.fx.uniform(120, 560)
                    lk.sparks.append([self.fx.uniform(lk.lane.x0 + 8, lk.lane.x1 - 8), gy,
                                      sp * math.cos(ang), sp * math.sin(ang) - 180, self.fx.uniform(0.4, 0.9)])
            elif kind == "win":
                self.looks[i].crowned = True
            elif kind == "podium":
                order = race.order()
                for rank, lane in enumerate(order):
                    self.looks[lane.i].place = (rank, lane.done_at - order[0].done_at)
                self.done = True
        for lk in self.looks:
            for s in lk.sparks[:]:
                s[4] -= DT
                if s[4] <= 0:
                    lk.sparks.remove(s)
                    continue
                s[3] += 800 * DT
                s[0] += s[2] * DT
                s[1] += s[3] * DT
            lk.flash = max(0.0, lk.flash - DT * 3)
        return events

    def frame(self):
        img = draw_frame(self.base, self.race, self.looks)
        if self.f < self.intro_frames:
            img = draw_intro(img, self.race, (self.intro_frames - self.f) * DT)
        return img
