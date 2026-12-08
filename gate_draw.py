"""Draws the race as 1080x1920 (9:16) frames with Pillow.

One renderer for both the live game (gates.py, scaled down to fit the screen)
and the MP4 (gate_video.py, full size), so they always look the same.
Change the look here.
"""
import math
import os
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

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
HOOK = "ONLY ONE BREAKS ALL 6 GATES FIRST"
LEAD_HOLD = 0.3          # seconds a column must stay in front before it counts as the new leader
LEAD_MIN = 0.15          # gates of progress before anyone counts as leading
CONFETTI = ["#ffd54a", "#ffffff", "#ff5c7a", "#3ec5ff", "#5cf2a4", "#d59bff"]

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
            "count": "count", "go": "go", "lead": "lead"}.get(kind)


class LaneLook:
    """What a column looks like beyond the physics: sparks, flash, crown, placing."""

    def __init__(self, lane):
        self.lane, self.colour = lane, COLOURS[lane.i]
        self.gate_y = [TOP + SPAN * (g + 1) for g in range(GATES)]
        self.sparks, self.flash, self.crowned, self.place = [], 0.0, False, None
        self.rings, self.pops, self.confetti = [], [], []     # gate-break shockwaves, "+1.2k" popups, win confetti
        self.lead = False
        self.last_count = lane.count
        self.shades = {}
        self.trail = blend(PANEL, self.colour, 0.35)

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


def pop_scale(t):
    """0.6 -> 1.15 -> 1 over the first ~0.3 s: badges punch in from frame 0 (never invisible)."""
    if t <= 0:
        return 0.6
    if t < 0.15:
        return 0.6 + 0.55 * t / 0.15
    return 1.0 + 0.15 * max(0.0, 1 - (t - 0.15) / 0.15)


_SHADE = None


def draw_intro(img, race, left, elapsed=1.0):
    """The hook before the drop: big 1 2 3 4, 'pick one', and a 3-2-1 countdown. left = seconds to go,
    elapsed = seconds since the video started (drives the pop-in and pulse)."""
    global _SHADE
    if _SHADE is None:
        _SHADE = Image.new("RGBA", (W, int(BOTTOM - TOP)), (6, 8, 14, 175))
    img.paste(_SHADE, (0, int(TOP)), _SHADE)
    d = ImageDraw.Draw(img)
    d.text((W / 2, TOP + 35), HOOK, font=fit(d, HOOK, "seguibl.ttf", 54, W - 2 * PAD), fill="#ffd54a", anchor="mm",
           stroke_width=5, stroke_fill="#0b0f1a")
    for lane in race.lanes:
        x0, x1 = column_x(lane.i)
        cx = (x0 + x1) / 2
        t = elapsed - 0.08 * lane.i
        pulse = 1 + 0.05 * math.sin(elapsed * 2 * math.pi * 1.5 + lane.i) if t > 0.3 else 1
        r = 92 * pop_scale(t) * pulse
        c = COLOURS[lane.i]
        for g, k in ((18, 0.18), (11, 0.32), (5, 0.5)):              # soft glow ring
            d.ellipse([cx - r - g, TOP + 210 - r - g, cx + r + g, TOP + 210 + r + g], fill=blend("#0b0f1a", c, k))
        badge(d, cx, TOP + 210, r, lane.i, c)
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
    # soft colour haze behind each column + a few faint stars: depth without moving anything
    haze = Image.new("RGB", (W, H), (0, 0, 0))
    hd = ImageDraw.Draw(haze)
    for lane in race.lanes:
        x0, x1 = column_x(lane.i)
        cx = (x0 + x1) / 2
        r = [int(COLOURS[lane.i][k:k + 2], 16) for k in (1, 3, 5)]
        hd.ellipse([cx - 200, TOP + 150 + 180 * (lane.i % 2), cx + 200, BOTTOM - 150], fill=tuple(v // 5 for v in r))
    haze = haze.filter(ImageFilter.GaussianBlur(120))
    img = ImageChops.screen(img, haze)
    d = ImageDraw.Draw(img)
    stars = random.Random(race.seed ^ 0x5EED)
    for _ in range(90):
        x, y = stars.uniform(0, W), stars.uniform(0, H)
        if TOP - 20 < y < BOTTOM + 20 and any(column_x(i)[0] - 12 < x < column_x(i)[1] + 12 for i in range(4)):
            continue
        s = stars.choice((1, 1, 2))
        d.ellipse([x - s, y - s, x + s, y + s], fill=blend(BG_TOP, "#ffffff", stars.uniform(0.15, 0.45)))
    # title with a warm glow
    tf = fit(d, TITLE, "seguibl.ttf", 76, W - 2 * PAD)
    glow = Image.new("L", (W, 320), 0)
    ImageDraw.Draw(glow).text((W / 2, 190), TITLE, font=tf, fill=150, anchor="mm", stroke_width=8)
    glow = glow.filter(ImageFilter.GaussianBlur(18))
    img.paste(Image.new("RGB", (W, 320), "#ffb347"), (0, 0), glow)
    d = ImageDraw.Draw(img)
    d.text((W / 2, 190), TITLE, font=tf, fill=TEXT, anchor="mm")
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


def draw_frame(base, race, looks, banner=None):
    """banner: (text, colour) shown under the title instead of the clock until someone wins."""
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
        elif lk.lead:                                              # pulsing frame round the leader
            p = 0.5 + 0.5 * math.sin(race.t * 2 * math.pi * 2)
            d.rectangle([x0 - 6, TOP - 6, x1 + 6, BOTTOM + 6], outline=blend(c, "#ffffff", 0.5 * p), width=4)
        # header: live count, status, progress pips
        num = count_text(ln.count)
        d.text((cx, 458), num, font=fit(d, num, "seguisb.ttf", 58, cw - 20), fill=TEXT, anchor="mm")
        if ln.done_at is None and lk.lead:
            d.text((cx, 500), "LEADING", font=font("segoeuib.ttf", 20), fill=c, anchor="mm")
        elif ln.done_at is None:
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
        tr = BALL_R - 2
        for b in ln.balls:                                         # motion trail behind each ball
            tx, ty = b.x - b.vx * 0.035, b.y - b.vy * 0.035
            d.ellipse([tx - tr, ty - tr, tx + tr, ty + tr], fill=lk.trail)
        for b in ln.balls:
            d.ellipse([b.x - BALL_R, b.y - BALL_R, b.x + BALL_R, b.y + BALL_R], fill=lk.shade(b.shade))
            d.ellipse([b.x - 4, b.y - 4, b.x - 1, b.y - 1], fill=lk.shade(min(1.0, b.shade + 0.65)))
        for g in range(ln.gate, GATES):                            # labels on top of the balls
            gy, gate = lk.gate_y[g], ln.gates[g]
            frac = ln.hp[g] / gate["hits"]
            tag, tag_colour = GATE_TAGS.get(gate["type"], (f"GATE {g + 1}", DIM))
            d.text((x0 + 10, gy - 16), tag, font=font("segoeuib.ttf", 17), fill=tag_colour, anchor="lm",
                   stroke_width=3, stroke_fill=PANEL)
            hp = f"{short(ln.hp[g])}/{short(gate['hits'])}" if g == ln.gate and frac < 1 else short(gate["hits"])
            d.text((x1 - 10, gy - 16), hp, font=font("consolab.ttf", 20), fill=TEXT, anchor="rm",
                   stroke_width=3, stroke_fill=PANEL)
        for x, y, age in lk.rings:                                 # shockwave where a gate broke
            k = age / 0.45
            rx = cw * (0.15 + 0.6 * k)
            d.ellipse([x - rx, y - rx * 0.3, x + rx, y + rx * 0.3], outline=blend("#ffffff", c, k), width=max(1, int(8 * (1 - k))))
        for s in lk.sparks:
            if s[1] < BOTTOM - 4:
                z = 2 + 3 * min(1.0, s[4] / 0.5)
                d.rectangle([s[0] - z, s[1] - z, s[0] + z, s[1] + z], fill=s[5])
        for q in lk.confetti:
            if TOP < q[1] < BOTTOM - 4:
                w = 7 * abs(math.cos(q[6]))
                d.rectangle([q[0] - w - 1, q[1] - 4, q[0] + w + 1, q[1] + 4], fill=q[5])
        for txt, y, age, col in lk.pops:                           # what the rule just did to the count
            f = fit(d, txt, "seguibl.ttf", 44, cw - 10)
            d.text((cx, y - 70 * age), txt, font=f, fill=blend(col, PANEL, max(0.0, age - 0.6) * 2), anchor="mm",
                   stroke_width=4, stroke_fill="#0b0f1a")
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
    if race.winner is None and banner:
        txt, c = banner
        f = fit(d, txt, "seguibl.ttf", 34, W - 2 * PAD - 40)
        x0, y0, x1, y1 = d.textbbox((W / 2, 250), txt, font=f, anchor="mm")
        d.rounded_rectangle([x0 - 22, y0 - 7, x1 + 22, y1 + 7], radius=12, fill=PANEL, outline=c, width=3)
        d.text((W / 2, 250), txt, font=f, fill=c, anchor="mm")
    elif race.winner is None:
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
        self.slow = None                                         # gate_video sets a label ("PHOTO FINISH!") in slow-mo
        self.leader, self.cand, self.cand_t = None, None, 0.0    # leader with hysteresis, so close races don't flicker
        self.lead_flash = 0.0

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
                cols = (lk.colour, "#ffffff", lk.shade(0.5))
                for _ in range(26):
                    ang, sp = self.fx.uniform(0, 2 * math.pi), self.fx.uniform(120, 620)
                    lk.sparks.append([self.fx.uniform(lk.lane.x0 + 8, lk.lane.x1 - 8), gy,
                                      sp * math.cos(ang), sp * math.sin(ang) - 180, self.fx.uniform(0.4, 0.9),
                                      self.fx.choice(cols)])
                lk.rings.append([lk.lane.cx, gy, 0.0])
                old, new = lk.last_count, lk.lane.count
                lk.last_count = new
                if new != old:
                    diff = count_text(abs(new - old))
                    up = new > old
                    lk.pops.append([("+" if up else "-") + diff, gy - 20, 0.0, "#5cf2a4" if up else "#ff6b6b"])
            elif kind == "win":
                self.looks[i].crowned = True
                lk = self.looks[i]
                for _ in range(70):                                  # confetti burst from the top of the column
                    lk.confetti.append([self.fx.uniform(lk.lane.x0 + 6, lk.lane.x1 - 6), TOP + self.fx.uniform(5, 60),
                                        self.fx.uniform(-160, 160), self.fx.uniform(-200, 120), self.fx.uniform(2.0, 3.2),
                                        self.fx.choice(CONFETTI), self.fx.uniform(0, 6.3)])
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
            for r in lk.rings[:]:
                r[2] += DT
                if r[2] > 0.45:
                    lk.rings.remove(r)
            for q in lk.pops[:]:
                q[2] += DT
                if q[2] > 1.1:
                    lk.pops.remove(q)
            for q in lk.confetti[:]:
                q[4] -= DT
                if q[4] <= 0:
                    lk.confetti.remove(q)
                    continue
                q[3] = min(260.0, q[3] + 500 * DT)                  # flutters down slower than the sparks
                q[0] = max(lk.lane.x0 + 6, min(lk.lane.x1 - 6, q[0] + q[2] * DT))
                q[1] += q[3] * DT
                q[6] += 9 * DT
        events += self.track_leader()
        self.lead_flash = max(0.0, self.lead_flash - DT)
        return events

    def track_leader(self):
        """Who's in front, switching only after LEAD_HOLD seconds so a close race doesn't flicker."""
        race = self.race
        if race.winner is not None:
            for lk in self.looks:
                lk.lead = False
            return []
        ranked = sorted(race.lanes, key=lambda l: -l.progress())
        best = ranked[0] if ranked[0].progress() >= LEAD_MIN and ranked[0].progress() > ranked[1].progress() else None
        if best is None or best is self.leader:
            self.cand = None
            return []
        if best is not self.cand:
            self.cand, self.cand_t = best, race.t
        if race.t - self.cand_t < LEAD_HOLD and self.leader is not None:
            return []
        changed = self.leader is not None
        self.leader, self.cand = best, None
        for lk in self.looks:
            lk.lead = lk.lane is best
        if changed:
            self.lead_flash = 1.0
            return [("lead", best.i, 0)]
        return []

    def banner(self):
        if self.slow:
            return self.slow, "#ffd54a" if int(self.race.t * 6) % 2 else "#ff5c7a"
        if self.lead_flash > 0 and self.leader is not None:
            return f"#{self.leader.i + 1} TAKES THE LEAD!", COLOURS[self.leader.i]
        return None

    def frame(self):
        img = draw_frame(self.base, self.race, self.looks, self.banner())
        if self.f < self.intro_frames:
            img = draw_intro(img, self.race, (self.intro_frames - self.f) * DT, self.f * DT)
        return img
