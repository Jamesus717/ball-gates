"""Draws the race as 1080x1920 (9:16) frames with Pillow.

One renderer for both the live game (gates.py, scaled down to fit the screen)
and the MP4 (gate_video.py, full size), so they always look the same.
Change the look here.

Themes (THEMES): "dark" (the original look), "light", and three trial looks: "sunset",
"neon" and "candy". A race's JSON says which one it uses ("theme"), so a re-render looks the
same. 1v1 races (gate_duels.py) have 2 wide columns and their own title card.
"""
import math
import os
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

from gate_rules import DUEL_OPS
from gate_sim import BOTTOM, GATE_H, GATES, H, PAD, SPAN, TOP, W, DT, column_x, fmt, short

THEMES = {
    "dark": {
        "bg_top": "#0b0f1a", "bg_bot": "#161226", "panel": "#121a26", "track": "#1d2736",
        "text": "#eef2f7", "dim": "#6b7a8f", "ink": "#0b0f1a", "grid": "#161f2c", "dead": "#3a4557",
        "colours": ["#ff5c7a", "#3ec5ff", "#5cf2a4", "#ffcf4a"],
        "medals": ["#ffd54a", "#d7dde5", "#e0915a", "#7d8a9c"],
        "glow": "#ffb347", "haze": "screen", "stars": True, "shadow": False,
        "veil": (6, 8, 14, 175), "up": "#5cf2a4", "down": "#ff6b6b", "hook": "#ffd54a",
        "badge_text": "#0b0f1a", "badge_ring": "#eef2f7", "ball_white": 0.4, "rim": 0.25,
        "spark": "#ffffff", "flash": "#ffffff", "crack": "#0b0f1a", "gate_min": 0.3, "text_dark": 0.0,
        "tags": {"tough": "#ff9d5c", "weak": "#9fb4cc", "bouncy": "#8dff6a", "rapid": "#d59bff", "narrow": "#ffe066"},
    },
    "light": {
        "bg_top": "#fff7ea", "bg_bot": "#e6efff", "panel": "#ffffff", "track": "#e2e8f1",
        "text": "#141a2b", "dim": "#68738a", "ink": "#ffffff", "grid": "#f1f4f9", "dead": "#c7cfdc",
        "colours": ["#f0325c", "#1689e6", "#0aa866", "#ff8a00"],
        "medals": ["#b07800", "#5f6b7e", "#a8571c", "#6c788b"],
        "glow": "#ffc46b", "haze": "multiply", "stars": False, "shadow": True,
        "veil": (255, 255, 255, 205), "up": "#0a9a55", "down": "#e0333c", "hook": "#f0325c",
        "badge_text": "#ffffff", "badge_ring": "#ffffff", "ball_white": 0.22, "rim": 0.35,
        "spark": None, "flash": "#141a2b", "crack": "#3a4152", "gate_min": 0.45, "text_dark": 0.28,
        "tags": {"tough": "#e8671a", "weak": "#5a6f8c", "bouncy": "#3aa312", "rapid": "#9a4ddb", "narrow": "#d4a000"},
    },
    # 3 more looks for the colour-scheme trial (themes.json says which ones run when)
    "sunset": {     # warm gradient: dusk purple into ember orange, plum cards
        "bg_top": "#2a1047", "bg_bot": "#c2452d", "panel": "#26112e", "track": "#3d2340",
        "text": "#fff1de", "dim": "#c79a9a", "ink": "#1a0a1f", "grid": "#2f1838", "dead": "#5a3a55",
        "colours": ["#ff5470", "#ffc93c", "#34d8c8", "#c08bff"],
        "medals": ["#ffcc33", "#e6dce6", "#f09858", "#a58a9e"],
        "glow": "#ff8a3d", "haze": "screen", "stars": False, "shadow": False,
        "veil": (26, 10, 31, 180), "up": "#34d8c8", "down": "#ff6b6b", "hook": "#ffc93c",
        "badge_text": "#1a0a1f", "badge_ring": "#fff1de", "ball_white": 0.38, "rim": 0.25,
        "spark": "#fff1de", "flash": "#fff1de", "crack": "#1a0a1f", "gate_min": 0.3, "text_dark": 0.0,
        "tags": {"tough": "#ff9248", "weak": "#c7a5b8", "bouncy": "#9dff6a", "rapid": "#e09bff", "narrow": "#ffe066"},
    },
    "neon": {       # neon tubes on deep navy
        "bg_top": "#03061a", "bg_bot": "#0b1446", "panel": "#070c2b", "track": "#141d4a",
        "text": "#f2f6ff", "dim": "#7f8bc4", "ink": "#03061a", "grid": "#0d1438", "dead": "#2a3468",
        "colours": ["#ff2fd2", "#00eaff", "#b4ff1f", "#ff9a1f"],
        "medals": ["#ffe23d", "#dfe6ff", "#ff9e5e", "#8a94c4"],
        "glow": "#ff2fd2", "haze": "screen", "stars": True, "shadow": False,
        "veil": (3, 6, 26, 180), "up": "#b4ff1f", "down": "#ff4d6d", "hook": "#00eaff",
        "badge_text": "#03061a", "badge_ring": "#f2f6ff", "ball_white": 0.45, "rim": 0.2,
        "spark": "#ffffff", "flash": "#ffffff", "crack": "#03061a", "gate_min": 0.3, "text_dark": 0.0,
        "tags": {"tough": "#ff8a3d", "weak": "#8fa0e0", "bouncy": "#b4ff1f", "rapid": "#c77dff", "narrow": "#ffe23d"},
    },
    "candy": {      # pastel candy: pink to sky background, white cards, sweet but strong ball colours
        "bg_top": "#ffd9ec", "bg_bot": "#d6ecff", "panel": "#fffbfe", "track": "#f0e4f0",
        "text": "#3a2147", "dim": "#7c6688", "ink": "#ffffff", "grid": "#f8f0f8", "dead": "#dccbdc",
        "colours": ["#ff4f9a", "#7a5cff", "#14b894", "#ff9a1a"],
        "medals": ["#a87400", "#5f6278", "#a8571c", "#6f6b80"],
        "glow": "#ffb3d6", "haze": "multiply", "stars": False, "shadow": True, "shadow_col": "#9a6a9a",
        "veil": (255, 250, 253, 205), "up": "#0a9a72", "down": "#e0336a", "hook": "#c41c70",
        "badge_text": "#ffffff", "badge_ring": "#ffffff", "ball_white": 0.24, "rim": 0.35,
        "spark": None, "flash": "#3a2147", "crack": "#4a3352", "gate_min": 0.45, "text_dark": 0.3,
        "tags": {"tough": "#e8671a", "weak": "#7a6a90", "bouncy": "#3aa312", "rapid": "#9a4ddb", "narrow": "#c99a00"},
    },
}
TAG_NAMES = {"tough": "TOUGH", "weak": "WEAK", "bouncy": "BOUNCY", "rapid": "RAPID", "narrow": "NARROW"}

# the dark theme's colours under their old names (gates.py styles its Tk panel with them)
_D = THEMES["dark"]
COLOURS = _D["colours"]
BG_TOP, BG_BOT = _D["bg_top"], _D["bg_bot"]
PANEL, TRACK, TEXT, DIM = _D["panel"], _D["track"], _D["text"], _D["dim"]
MEDALS = _D["medals"]
GATE_TAGS = {k: (TAG_NAMES[k], c) for k, c in _D["tags"].items()}

PLACES = ["1st", "2nd", "3rd", "4th"]
TITLE = "WHICH NUMBER WINS?"
PICK = "PICK 1, 2, 3 OR 4!"
HOOK = "ONLY ONE BREAKS ALL 6 GATES FIRST"
DUEL_TAG = "1V1 MATHS RACE"
TRIO_TAG = "1V1V1 MATHS RACE"
LEAD_HOLD = 0.3          # seconds a column must stay in front before it counts as the new leader
LEAD_MIN = 0.15          # gates of progress before anyone counts as leading
CONFETTI = ["#ffd54a", "#ffffff", "#ff5c7a", "#3ec5ff", "#5cf2a4", "#d59bff"]
CRACKS = (0.5, 0.2)      # a gate cracks (sound + crack lines) when its hits left drop below these shares

# camera: shake in px and punch-in (zoom) on the big moments. Small: it's a nudge, not an earthquake
SHAKE_BREAK = [0, 0, 1.5, 2.5, 4, 6]   # per gate broken
SHAKE_FINISH, PUNCH_FINISH = 7.0, 0.025
PUNCH_WIN = 0.045
SHAKE_LEAD = 2.0

CARD_TOP = 300           # header cards sit between here and TOP
FONTS = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
# Linux (no Segoe/Consolas, which we never copy): the Noto variable fonts, with the weight set per name
NOTO = "/usr/share/fonts/google-noto-vf"
NOTO_FONTS = {"seguibl.ttf": ("NotoSans[wght].ttf", 900), "segoeuib.ttf": ("NotoSans[wght].ttf", 700),
              "seguisb.ttf": ("NotoSans[wght].ttf", 600), "segoeui.ttf": ("NotoSans[wght].ttf", 400),
              "consolab.ttf": ("NotoSansMono[wght].ttf", 700)}
_fonts = {}


def blend(a, b, t):
    t = max(0.0, min(1.0, t))
    ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
    cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(ca, cb))


def ink_of(th, c):
    """A lane colour dark enough to read as text on this theme's panels (light theme: darkened)."""
    return blend(c, "#000000", th["text_dark"]) if th["text_dark"] else c


def rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def ease_out(t):
    t = max(0.0, min(1.0, t))
    return 1 - (1 - t) ** 3


def ease_back(t):
    """0 -> overshoots past 1 -> settles at 1: the 'pop' curve."""
    t = max(0.0, min(1.0, t))
    c = 1.9
    return 1 + (c + 1) * (t - 1) ** 3 + c * (t - 1) ** 2


def load_font(file, px):
    """The Windows font if it's installed, else the Noto variable font that stands in for it."""
    path = os.path.join(FONTS, file)
    if os.path.exists(path) or file not in NOTO_FONTS:
        return ImageFont.truetype(path, px)
    noto, weight = NOTO_FONTS[file]
    f = ImageFont.truetype(os.path.join(NOTO, noto), px)
    f.set_variation_by_axes([weight])
    return f


def font(file, px):
    px = max(8, int(px) // 2 * 2)                      # even sizes only, so animated text doesn't make 100s of fonts
    key = (file, px)
    if key not in _fonts:
        _fonts[key] = load_font(file, px)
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
            "count": "count", "go": "go", "lead": "lead", "crack": "crack", "vs": "boom", "burst": "burst"}.get(kind)


def lane_name(race, i):
    """What a column is called on screen: the rule, or for a 1v1 'Factorial Ball'."""
    duel = race.extra.get("duel")
    return duel["names"][i] if duel else race.lanes[i].name


def make_sprite(colour, r, sx, sy, white, rim):
    """An anti-aliased shaded ball, stretched sx by sy. Drawn 4x big and shrunk, so edges are smooth."""
    S = 4
    w, h = math.ceil(2 * r * sx) + 4, math.ceil(2 * r * sy) + 4
    big = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    box = [2 * S, 2 * S, (w - 2) * S, (h - 2) * S]
    d.ellipse(box, fill=blend(colour, "#000000", rim))
    e = 1.4 * S
    body = blend(colour, "#ffffff", white)
    d.ellipse([box[0] + e, box[1] + e, box[2] - e, box[3] - e], fill=body)
    bw, bh = box[2] - box[0], box[3] - box[1]
    hx, hy = box[0] + bw * 0.34, box[1] + bh * 0.32            # shine, top left
    d.ellipse([hx - bw * 0.17, hy - bh * 0.15, hx + bw * 0.17, hy + bh * 0.15], fill=blend(body, "#ffffff", 0.75))
    return big.resize((w, h), Image.LANCZOS)


class LaneLook:
    """What a column looks like beyond the physics: sparks, flash, crown, placing."""

    def __init__(self, lane, th):
        self.lane, self.th = lane, th
        self.colour = th["colours"][lane.i]
        self.gate_y = [TOP + SPAN * (g + 1) for g in range(GATES)]
        self.sparks, self.flash, self.crowned, self.place = [], 0.0, False, None
        self.rings, self.pops, self.confetti, self.debris = [], [], [], []
        self.lead = False
        self.last_count = lane.count
        self.trail = blend(th["panel"], self.colour, 0.35)
        self.trail2 = blend(th["panel"], self.colour, 0.18)
        self.sprites = {}
        self.jolt = 0.0                                    # gate pushed down by the hits, springs back
        self.last_hp = None
        self.cracked = 0                                   # crack stages reached on the current gate
        rng = random.Random(f"cracks-{lane.i}")
        self.crack_lines = [[self.zigzag(rng, g, k) for k in range(3)] for g in range(GATES)]

    def zigzag(self, rng, g, k):
        x0, x1 = self.lane.x0 + 4, self.lane.x1 - 4
        x = rng.uniform(x0 + (x1 - x0) * (0.15 + 0.25 * k), x0 + (x1 - x0) * (0.3 + 0.25 * k))
        pts, y = [], 0.0
        while y < GATE_H:
            pts.append((x - self.lane.cx, y))               # relative to the column middle and the gate top
            x += rng.uniform(-9, 9)
            y += rng.uniform(3, 6)
        pts.append((x - self.lane.cx, GATE_H))
        return pts

    def sprite(self, shade, sx, sy):
        level = min(3, int(shade / 0.4 * 4))
        key = (level, sx, sy)
        if key not in self.sprites:
            self.sprites[key] = make_sprite(self.colour, self.lane.r, sx, sy,
                                            self.th["ball_white"] * level / 3, self.th["rim"])
        return self.sprites[key]


def grid(d, x0, x1, colour):
    for y in range(int(TOP) + 40, int(BOTTOM), 40):
        d.line([x0 + 4, y, x1 - 4, y], fill=colour, width=2)


def badge(d, cx, cy, r, i, c, th):
    """Round number badge: the number viewers pick."""
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=c, outline=th["badge_ring"], width=3)
    d.text((cx, cy - 2), str(i + 1), font=font("seguibl.ttf", int(r * 1.3)), fill=th["badge_text"], anchor="mm",
           stroke_width=2 if th["badge_text"] == "#ffffff" else 0, stroke_fill=blend(c, "#000000", 0.3))


def pop_scale(t):
    """0.6 -> 1.15 -> 1 over the first ~0.3 s: badges punch in from frame 0 (never invisible)."""
    if t <= 0:
        return 0.6
    if t < 0.15:
        return 0.6 + 0.55 * t / 0.15
    return 1.0 + 0.15 * max(0.0, 1 - (t - 0.15) / 0.15)


_VEILS = {}


def veil(img, th):
    """Dim the columns behind the intro (one cached overlay per theme)."""
    key = th["veil"]
    if key not in _VEILS:
        _VEILS[key] = Image.new("RGBA", (W, int(BOTTOM - TOP)), key)
    img.paste(_VEILS[key], (0, int(TOP)), _VEILS[key])


def countdown(d, left, y, size0, th):
    n = math.ceil(left - 1e-9)
    frac = n - left                                            # 0 at the start of each second, -> 1
    size = int(size0 * (1.3 - 0.3 * min(1.0, frac * 4)))       # punches in, then settles
    col = blend(th["text"], th["hook"], frac)
    d.text((W / 2, y), str(n), font=font("seguibl.ttf", size), fill=col, anchor="mm",
           stroke_width=10, stroke_fill=th["ink"])


def draw_intro(img, race, left, elapsed, th):
    """The hook before the drop: big 1 2 3 4, 'pick one', and a 3-2-1 countdown. left = seconds to go,
    elapsed = seconds since the video started (drives the pop-in and pulse)."""
    veil(img, th)
    d = ImageDraw.Draw(img)
    d.text((W / 2, TOP + 35), HOOK, font=fit(d, HOOK, "seguibl.ttf", 54, W - 2 * PAD), fill=th["hook"], anchor="mm",
           stroke_width=5, stroke_fill=th["ink"])
    n = len(race.lanes)
    for lane in race.lanes:
        x0, x1 = column_x(lane.i, n)
        cx = (x0 + x1) / 2
        t = elapsed - 0.08 * lane.i
        pulse = 1 + 0.05 * math.sin(elapsed * 2 * math.pi * 1.5 + lane.i) if t > 0.3 else 1
        r = 92 * pop_scale(t) * pulse
        c = th["colours"][lane.i]
        for g, k in ((18, 0.18), (11, 0.32), (5, 0.5)):              # soft glow ring
            d.ellipse([cx - r - g, TOP + 210 - r - g, cx + r + g, TOP + 210 + r + g], fill=blend(th["bg_top"], c, k))
        badge(d, cx, TOP + 210, r, lane.i, c, th)
    d.text((W / 2, TOP + 400), PICK, font=fit(d, PICK, "seguibl.ttf", 84, W - 2 * PAD), fill=th["text"], anchor="mm",
           stroke_width=6, stroke_fill=th["ink"])
    countdown(d, left, TOP + 700, 330, th)
    return img


def duel_intro(img, race, left, elapsed, total, th):
    """The 1v1 title card: 'FACTORIAL BALL / VS / 20 FIBONACCI BALLS', in step with the voice-over."""
    veil(img, th)
    d = ImageDraw.Draw(img)
    duel = race.extra["duel"]
    d.text((W / 2, TOP + 50), DUEL_TAG, font=font("seguibl.ttf", 44), fill=th["hook"], anchor="mm",
           stroke_width=5, stroke_fill=th["ink"])
    beats = (0.0, total * 0.28, total * 0.42)                  # name 1, VS, name 2 (roughly when the voice says them)
    for k, (y, i) in enumerate(((TOP + 230, 0), (TOP + 560, 1))):
        t = elapsed - beats[0 if k == 0 else 2]
        if t < 0:
            continue
        s = ease_back(t / 0.3)
        c = th["colours"][i]
        name = duel["names"][i].upper()
        f = fit(d, name, "seguibl.ttf", int(104 * s), W - 2 * PAD - 20)
        d.text((W / 2, y), name, font=f, fill=ink_of(th, c), anchor="mm", stroke_width=8, stroke_fill=th["ink"])
        rule = duel["rules"][i]
        d.text((W / 2, y + 85), rule, font=fit(d, rule, "segoeuib.ttf", int(40 * s), W - 2 * PAD), fill=th["text"],
               anchor="mm", stroke_width=4, stroke_fill=th["ink"])
    t = elapsed - beats[1]
    if t >= 0:
        s = ease_back(t / 0.25) * (1 + 0.04 * math.sin(elapsed * 2 * math.pi * 1.5))
        d.text((W / 2, TOP + 405), "VS", font=font("seguibl.ttf", int(150 * s)), fill=th["hook"], anchor="mm",
               stroke_width=10, stroke_fill=th["ink"])
    if elapsed > beats[2] + 0.4:
        q = "WHO WINS?"
        d.text((W / 2, TOP + 780), q, font=font("seguibl.ttf", int(76 * ease_back((elapsed - beats[2] - 0.4) / 0.3))),
               fill=th["text"], anchor="mm", stroke_width=6, stroke_fill=th["ink"])
    if left <= 3:
        countdown(d, left, TOP + 930, 190, th)
    return img


def trio_intro(img, race, left, elapsed, total, th):
    """The 1v1v1 title card: three names with VS between them, in step with the voice-over."""
    veil(img, th)
    d = ImageDraw.Draw(img)
    duel = race.extra["duel"]
    d.text((W / 2, TOP + 50), TRIO_TAG, font=font("seguibl.ttf", 44), fill=th["hook"], anchor="mm",
           stroke_width=5, stroke_fill=th["ink"])
    beats = (0.0, total * 0.30, total * 0.58)                  # names 1, 2, 3 (roughly when the voice says them)
    for i in range(3):
        y = TOP + 170 + 230 * i
        t = elapsed - beats[i]
        if t < 0:
            continue
        s = ease_back(t / 0.3)
        c = th["colours"][i]
        name = duel["names"][i].upper()
        d.text((W / 2, y), name, font=fit(d, name, "seguibl.ttf", int(92 * s), W - 2 * PAD - 20), fill=ink_of(th, c),
               anchor="mm", stroke_width=8, stroke_fill=th["ink"])
        rule = duel["rules"][i]
        d.text((W / 2, y + 72), rule, font=fit(d, rule, "segoeuib.ttf", int(36 * s), W - 2 * PAD), fill=th["text"],
               anchor="mm", stroke_width=4, stroke_fill=th["ink"])
        if i:
            s2 = ease_back(t / 0.25) * (1 + 0.04 * math.sin(elapsed * 2 * math.pi * 1.5))
            d.text((W / 2, y - 115), "VS", font=font("seguibl.ttf", int(84 * s2)), fill=th["hook"], anchor="mm",
                   stroke_width=7, stroke_fill=th["ink"])
    if elapsed > beats[2] + 0.4:
        q = "WHO WINS?"
        d.text((W / 2, TOP + 830), q, font=font("seguibl.ttf", int(76 * ease_back((elapsed - beats[2] - 0.4) / 0.3))),
               fill=th["text"], anchor="mm", stroke_width=6, stroke_fill=th["ink"])
    if left <= 3:
        countdown(d, left, TOP + 960, 170, th)
    return img


def make_base(race, th):
    """Everything that doesn't move: background, title, panels, rule names."""
    n = len(race.lanes)
    duel = race.extra.get("duel")
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    steps = 64
    for i in range(steps):
        y0, y1 = H * i / steps, H * (i + 1) / steps + 1
        d.rectangle([0, y0, W, y1], fill=blend(th["bg_top"], th["bg_bot"], i / steps))
    # soft colour haze behind each column: depth without moving anything. Dark: light added. Light: tint
    if th["haze"] == "screen":
        haze = Image.new("RGB", (W, H), (0, 0, 0))
    else:
        haze = Image.new("RGB", (W, H), (255, 255, 255))
    hd = ImageDraw.Draw(haze)
    for lane in race.lanes:
        x0, x1 = column_x(lane.i, n)
        cx = (x0 + x1) / 2
        c = th["colours"][lane.i]
        fill = tuple(v // 5 for v in rgb(c)) if th["haze"] == "screen" else rgb(blend("#ffffff", c, 0.16))
        hd.ellipse([cx - 200 * 4 / n, TOP + 150 + 180 * (lane.i % 2), cx + 200 * 4 / n, BOTTOM - 150], fill=fill)
    haze = haze.filter(ImageFilter.GaussianBlur(120))
    img = ImageChops.screen(img, haze) if th["haze"] == "screen" else ImageChops.multiply(img, haze)
    if th["shadow"]:                                            # light theme: soft drop shadow under the cards
        sh = Image.new("L", (W, H), 0)
        sd = ImageDraw.Draw(sh)
        for i in range(n):
            x0, x1 = column_x(i, n)
            sd.rectangle([x0 + 4, CARD_TOP + 10, x1 + 4, TOP - 4], fill=70)
            sd.rectangle([x0 + 4, TOP + 10, x1 + 4, BOTTOM + 10], fill=70)
        sh = sh.filter(ImageFilter.GaussianBlur(14))
        img.paste(Image.new("RGB", (W, H), th.get("shadow_col", "#5a6a8a")), (0, 0), sh)
    d = ImageDraw.Draw(img)
    if th["stars"]:
        stars = random.Random(race.seed ^ 0x5EED)
        for _ in range(90):
            x, y = stars.uniform(0, W), stars.uniform(0, H)
            if TOP - 20 < y < BOTTOM + 20 and any(column_x(i, n)[0] - 12 < x < column_x(i, n)[1] + 12 for i in range(n)):
                continue
            s = stars.choice((1, 1, 2))
            d.ellipse([x - s, y - s, x + s, y + s], fill=blend(th["bg_top"], "#ffffff", stars.uniform(0.15, 0.45)))
    # title with a warm glow
    title = duel["short"] if duel else TITLE
    tf = fit(d, title, "seguibl.ttf", 76, W - 2 * PAD)
    glow = Image.new("L", (W, 320), 0)
    ImageDraw.Draw(glow).text((W / 2, 190), title, font=tf, fill=150 if th["haze"] == "screen" else 210, anchor="mm",
                              stroke_width=8)
    glow = glow.filter(ImageFilter.GaussianBlur(18))
    img.paste(Image.new("RGB", (W, 320), th["glow"]), (0, 0), glow)
    d = ImageDraw.Draw(img)
    d.text((W / 2, 190), title, font=tf, fill=th["text"], anchor="mm")
    for lane in race.lanes:
        c = th["colours"][lane.i]
        x0, x1 = column_x(lane.i, n)
        cx, cw = (x0 + x1) / 2, x1 - x0
        if not th["shadow"]:
            for g in (9, 6, 3):                                    # glow
                d.rectangle([x0 - g, TOP - g, x1 + g, BOTTOM + g], outline=blend(th["bg_top"], c, 1.0 / g), width=2)
        d.rectangle([x0, TOP, x1, BOTTOM], fill=th["panel"], outline=blend(th["panel"], c, 0.55), width=3)
        grid(d, x0, x1, th["grid"])
        # header card
        d.rectangle([x0, CARD_TOP, x1, TOP - 14], fill=th["panel"], outline=blend(th["panel"], c, 0.4), width=2)
        d.rectangle([x0, CARD_TOP, x1, CARD_TOP + 7], fill=c)
        badge(d, cx, CARD_TOP, 30, lane.i, c, th)
        if duel:
            name = duel["names"][lane.i]
            d.text((cx, 356), name, font=fit(d, name, "seguibl.ttf", 42, cw - 30), fill=ink_of(th, c), anchor="mm")
            rule = duel["rules"][lane.i]
            d.text((cx, 400), rule, font=fit(d, rule, "segoeuib.ttf", 24, cw - 30), fill=th["dim"], anchor="mm")
            continue
        lines, f = wrap(d, lane.name, "segoeuib.ttf", 30, cw - 24)
        lh = f.size * 1.15
        y = 362 - lh * (len(lines) - 1) / 2
        for line in lines:
            d.text((cx, y), line, font=f, fill=th["text"], anchor="mm")
            y += lh
        start = f"START {count_text(lane.start)}"
        d.text((cx, 408), start, font=fit(d, start, "consolab.ttf", 22, cw - 24), fill=th["dim"], anchor="mm")
    return img


def dim_box(img, box, colour, alpha):
    """Lay colour over box at alpha (0-1)."""
    x0, y0, x1, y1 = (int(v) for v in box)
    img.paste(Image.new("RGB", (x1 - x0, y1 - y0), colour), (x0, y0), Image.new("L", (x1 - x0, y1 - y0), int(255 * alpha)))


def draw_balls(img, d, lk, alpha):
    """Balls at their in-between position (alpha 0 = last step, 1 = this step), squashed on a bounce and
    stretched by their speed, with a short motion trail."""
    ln = lk.lane
    r = ln.r
    pos = []
    for b in ln.balls:
        x, y = b.px + (b.x - b.px) * alpha, b.py + (b.y - b.py) * alpha
        if b.sq > 0:                                           # just bounced: wide and flat, sitting on the gate
            sy = round(1 - 0.32 * b.sq, 2)
            sx = round(1 + 0.26 * b.sq, 2)
            y += r * (1 - sy)
        else:                                                  # in the air: stretched along the fall
            s = min(0.24, abs(b.vy) / 2600)
            sy, sx = round(1 + s, 2), round(1 - s * 0.55, 2)
        sx, sy = round(sx * 20) / 20, round(sy * 20) / 20       # 0.05 steps keep the sprite cache small
        pos.append((x, y, sx, sy, b))
    tr = r - 2
    lo, hi = ln.x0 + tr + 3, ln.x1 - tr - 3
    for x, y, _, _, b in pos:                                  # two fading ghosts behind each ball
        if abs(b.vy) > 120:
            for k, fill, e in ((0.05, lk.trail2, 1), (0.025, lk.trail, 0)):
                tx, ty = min(hi, max(lo, x - b.vx * k)), y - b.vy * k
                d.ellipse([tx - tr + e, ty - tr + e, tx + tr - e, ty + tr - e], fill=fill)
    for x, y, sx, sy, b in pos:
        spr = lk.sprite(b.shade, sx, sy)
        img.paste(spr, (int(round(x - spr.width / 2)), int(round(y - spr.height / 2))), spr)


def draw_frame(base, race, looks, th, banner=None, alpha=1.0, end=None):
    """banner: (text, colour) shown under the title instead of the clock until someone wins.
    alpha: where the balls are between the last physics step and this one (slow-mo in-betweens).
    end: seconds since every column got its placing (the finish fades the others back)."""
    img = base.copy()
    d = ImageDraw.Draw(img)
    duel = race.extra.get("duel")
    for lk in looks:
        ln, c = lk.lane, lk.colour
        x0, x1, cx = ln.x0, ln.x1, ln.cx
        cw = x1 - x0
        if lk.flash > 0:
            d.rectangle([x0 + 3, TOP + 3, x1 - 3, BOTTOM - 3], fill=blend(th["panel"], c, lk.flash * 0.25))
            grid(d, x0, x1, th["grid"])
        if lk.crowned:
            d.rectangle([x0, TOP, x1, BOTTOM], outline=c, width=6)
        elif lk.lead:                                              # pulsing frame round the leader
            p = 0.5 + 0.5 * math.sin(race.t * 2 * math.pi * 2)
            d.rectangle([x0 - 6, TOP - 6, x1 + 6, BOTTOM], outline=blend(c, th["flash"], 0.5 * p), width=4)
        # header: live count, status, progress pips
        num = count_text(ln.count)
        d.text((cx, 458), num, font=fit(d, num, "seguisb.ttf", 72 if duel else 58, cw - 20), fill=th["text"], anchor="mm")
        if ln.done_at is None and lk.lead:
            d.text((cx, 500), "LEADING", font=font("segoeuib.ttf", 20), fill=ink_of(th, c), anchor="mm")
        elif ln.done_at is None:
            d.text((cx, 500), "balls", font=font("segoeui.ttf", 20), fill=th["dim"], anchor="mm")
        else:
            d.text((cx, 500), f"done in {ln.done_at:.1f}s", font=font("segoeuib.ttf", 20), fill=ink_of(th, c), anchor="mm")
        pw = (cw - 40) / GATES
        for p in range(GATES):
            d.rectangle([x0 + 20 + p * pw + 3, 522, x0 + 20 + (p + 1) * pw - 3, 530], fill=c if p < ln.gate else th["track"])
        # gates still standing
        for g in range(ln.gate, GATES):
            gy, gate = lk.gate_y[g], ln.gates[g]
            if g == ln.gate:
                gy += lk.jolt                                      # the gate under fire gives a little
            d.rectangle([x0 + 4, gy, x1 - 4, gy + GATE_H], fill=th["track"])
            frac = ln.hp[g] / gate["hits"]
            full = min((cw - 8) / 2, cw / 2 * gate["width"])         # narrow gates: only the middle counts
            half = full * frac
            if half > 0.5:
                lo = th["gate_min"]
                d.rectangle([cx - half, gy, cx + half, gy + GATE_H], fill=blend("#ffffff", c, lo + (1 - lo) * frac))
            if g == ln.gate:                                         # cracks as it weakens
                stages = sum(frac < k for k in CRACKS)
                for pts in lk.crack_lines[g][:stages + (stages > 1)]:
                    d.line([(cx + px, gy + py) for px, py in pts], fill=th["crack"],
                           width=2)
            if gate["width"] < 1:                                    # dead zones either side of the target
                for a, b in ((x0 + 4, cx - full), (cx + full, x1 - 4)):
                    d.rectangle([a, gy, b, gy + GATE_H], fill=th["dead"])
                    for sx in range(int(a) + 4, int(b) - 8, 12):
                        d.line([sx, gy + GATE_H - 2, sx + 8, gy + 2], fill=th["panel"], width=3)
                for sx in (cx - full, cx + full):
                    d.rectangle([sx - 3, gy - 5, sx + 3, gy + GATE_H + 5], fill=th["tags"]["narrow"])
            if gate["type"] in th["tags"]:                           # coloured edge so the type shows at a glance
                d.rectangle([x0 + 4, gy + GATE_H + 1, x1 - 4, gy + GATE_H + 4], fill=th["tags"][gate["type"]])
        for q in lk.debris:                                        # pieces of the broken gate, tumbling
            x, y, a, w2, h2 = q[0], q[1], q[6], q[8], q[9]
            if y < BOTTOM - 6:
                ca, sa = math.cos(a), math.sin(a)
                pts = [(x + px * ca - py * sa, y + px * sa + py * ca) for px, py in ((-w2, -h2), (w2, -h2), (w2, h2), (-w2, h2))]
                d.polygon(pts, fill=blend(q[10], th["panel"], max(0.0, 1 - q[4] / 0.35)))
        draw_balls(img, d, lk, alpha)
        for g in range(ln.gate, GATES):                            # labels on top of the balls
            gy, gate = lk.gate_y[g], ln.gates[g]
            frac = ln.hp[g] / gate["hits"]
            tag, tag_colour = (TAG_NAMES[gate["type"]], th["tags"][gate["type"]]) if gate["type"] in TAG_NAMES \
                else (f"GATE {g + 1}", th["dim"])
            d.text((x0 + 10, gy - 16), tag, font=font("segoeuib.ttf", 17), fill=tag_colour, anchor="lm",
                   stroke_width=3, stroke_fill=th["panel"])
            hp = f"{short(ln.hp[g])}/{short(gate['hits'])}" if g == ln.gate and frac < 1 else short(gate["hits"])
            d.text((x1 - 10, gy - 16), hp, font=font("consolab.ttf", 24 if duel else 20), fill=th["text"], anchor="rm",
                   stroke_width=3, stroke_fill=th["panel"])
        for x, y, age in lk.rings:                                 # shockwave where a gate broke
            k = ease_out(age / 0.45)
            rx = cw * (0.15 + 0.6 * k)
            d.ellipse([x - rx, y - rx * 0.3, x + rx, y + rx * 0.3], outline=blend(th["flash"], c, k),
                      width=max(1, int(8 * (1 - k))))
        for s in lk.sparks:
            if s[1] < BOTTOM - 4:
                z = 2 + 3 * min(1.0, s[4] / 0.5)
                if z > 3:                                          # soft halo round the bigger sparks
                    d.ellipse([s[0] - z * 2, s[1] - z * 2, s[0] + z * 2, s[1] + z * 2], fill=blend(th["panel"], s[5], 0.35))
                d.rectangle([s[0] - z, s[1] - z, s[0] + z, s[1] + z], fill=s[5])
        for q in lk.confetti:
            if TOP < q[1] < BOTTOM - 4:
                w = 7 * abs(math.cos(q[6]))
                d.rectangle([q[0] - w - 1, q[1] - 4, q[0] + w + 1, q[1] + 4], fill=q[5])
        for txt, y, age, col in lk.pops:                           # what the rule just did to the count
            size = (60 if duel else 44) * (1 + 0.45 * (1 - ease_out(age / 0.2)))
            f = fit(d, txt, "seguibl.ttf", size, cw - 10)
            d.text((cx, y - 85 * ease_out(age / 0.8)), txt, font=f, fill=blend(col, th["panel"], max(0.0, age - 0.75) * 3),
                   anchor="mm", stroke_width=4, stroke_fill=th["ink"])
        if end is not None and race.winner is not lk.lane:         # finish: the others fade back
            dim_box(img, (x0 + 3, TOP + 3, x1 - 3, BOTTOM - 3), th["panel"], 0.5 * ease_out(end / 0.6))
        if lk.place is not None:
            rank, gap = lk.place
            medal = th["medals"][rank]
            my = (TOP + BOTTOM) / 2 - 60
            r = min(100, cw / 2 - 10)
            d.ellipse([cx - r, my - r, cx + r, my + r], fill=blend(th["panel"], medal, 0.18), outline=medal, width=6)
            d.text((cx, my - 10), PLACES[rank], font=font("seguibl.ttf", 64), fill=medal, anchor="mm")
            d.text((cx, my + 50), f"{ln.done_at:.2f}s" if rank == 0 else f"+{gap:.2f}s",
                   font=font("segoeuib.ttf", 24), fill=medal, anchor="mm")
    # under the title: clock while racing, winner once someone finishes
    if race.winner is None and banner:
        txt, c = banner
        f = fit(d, txt, "seguibl.ttf", 34, W - 2 * PAD - 40)
        x0, y0, x1, y1 = d.textbbox((W / 2, 250), txt, font=f, anchor="mm")
        d.rounded_rectangle([x0 - 22, y0 - 7, x1 + 22, y1 + 7], radius=12, fill=th["panel"], outline=c, width=3)
        d.text((W / 2, 250), txt, font=f, fill=ink_of(th, c), anchor="mm")
    elif race.winner is None:
        d.text((W / 2, 262), f"{race.t:.1f}s", font=font("consolab.ttf", 40), fill=th["dim"], anchor="mm")
    else:
        w = race.winner
        c = th["colours"][w.i]
        txt = f"{lane_name(race, w.i)} wins!" if duel else f"#{w.i + 1} {w.name} wins!"
        f = fit(d, txt, "seguisb.ttf", 40, W - 2 * PAD - 40)
        x0, y0, x1, y1 = d.textbbox((W / 2, 262), txt, font=f, anchor="mm")
        d.rectangle([x0 - 20, y0 - 8, x1 + 20, y1 + 8], fill=th["panel"], outline=c, width=3)
        d.text((W / 2, 262), txt, font=f, fill=ink_of(th, c), anchor="mm")
    if end is not None and end > 0.5:
        winner_card(d, race, th, end - 0.5)
    return img


def winner_card(d, race, th, t):
    """The end card: '#3 WINS!' popping in over the bottom of the columns."""
    w = race.winner
    c = th["colours"][w.i]
    s = ease_back(t / 0.35)
    duel = race.extra.get("duel")
    big = f"{lane_name(race, w.i).upper()} WINS!" if duel else f"#{w.i + 1} WINS!"
    small = "Called it? Comment below!" if duel else "Did you pick it? Comment below!"
    cy = BOTTOM - 190
    hw, hh = (W / 2 - PAD - 30) * (0.6 + 0.4 * s), 105 * (0.6 + 0.4 * s)
    d.rounded_rectangle([W / 2 - hw, cy - hh, W / 2 + hw, cy + hh], radius=28, fill=th["panel"], outline=c, width=6)
    f = fit(d, big, "seguibl.ttf", int(96 * (0.55 + 0.45 * s)), 2 * hw - 50)
    d.text((W / 2, cy - 28), big, font=f, fill=ink_of(th, c), anchor="mm", stroke_width=5, stroke_fill=th["ink"])
    if t > 0.15:
        d.text((W / 2, cy + 58), small, font=fit(d, small, "segoeuib.ttf", 38, 2 * hw - 50), fill=th["text"], anchor="mm")


class Show:
    """A race plus everything needed to draw it. advance() = one physics step, frame() = the picture."""

    def __init__(self, race, intro=0.0, theme=None, beeps=True):
        """intro: seconds of 'pick a number' (or the 1v1 title card) + countdown before the balls drop (0 = straight in).
        theme: 'dark' or 'light' (default: the race's own, else dark). beeps: countdown beeps (off under a voice-over)."""
        self.race = race
        self.th = THEMES.get(theme or race.extra.get("theme") or "dark", THEMES["dark"])
        self.intro_frames = round(intro / DT)
        self.beeps = beeps
        self.f = 0
        self.looks = [LaneLook(l, self.th) for l in race.lanes]
        self.fx = random.Random(race.seed)                       # sparks only: keeps videos repeatable
        self.base = make_base(race, self.th)
        self.done = False                                        # True once every column has a placing
        self.end = None                                          # seconds since then (drives the finish)
        self.slow = None                                         # gate_video sets a label ("PHOTO FINISH!") in slow-mo
        self.leader, self.cand, self.cand_t = None, None, 0.0    # leader with hysteresis, so close races don't flicker
        self.lead_flash = 0.0
        self.shake, self.punch, self.punch_t, self.clock = 0.0, 0.0, 1.0, 0.0

    def kick(self, shake=0.0, punch=0.0):
        """Camera: a shake (px) and/or a punch-in (zoom share) starting now."""
        self.shake = max(self.shake, shake)
        if punch:
            self.punch, self.punch_t = max(punch, self.punch * self.punch_env()), 0.0

    def punch_env(self):
        t = self.punch_t
        return ease_out(t / 0.07) if t < 0.07 else math.exp(-(t - 0.07) / 0.22)

    def advance(self, fx_dt=DT):
        """Step the race once. Returns its events: [(kind, column, gate)].
        fx_dt: how far the effects move (less than DT when gate_video adds slow-mo in-between frames)."""
        race = self.race
        if self.f < self.intro_frames:                           # countdown: the race waits
            per = round(1 / DT)
            left = self.intro_frames - self.f
            duel = race.extra.get("duel")
            events = []
            if self.beeps and (left % per == 0 or self.f == 0) and left <= 3 * per:
                events.append(("count", -1, 0))
            if duel and (self.f == round(self.intro_frames * 0.28) or
                         len(race.lanes) == 3 and self.f == round(self.intro_frames * 0.55)):
                events.append(("vs", -1, 0))
            self.f += 1
            if self.f == self.intro_frames:
                events.append(("go", -1, 0))
            return events
        self.f += 1
        for ln in race.lanes:                                    # where every ball was: for in-between frames + squash
            for b in ln.balls:
                b.px, b.py = b.x, b.y
        events = race.step()
        duel = race.extra.get("duel")
        for kind, i, g in events:
            if kind == "break":
                lk = self.looks[i]
                lk.flash = 1.0
                lk.cracked, lk.last_hp = 0, None
                gy = lk.gate_y[g] + GATE_H / 2
                cols = (lk.colour, self.th["spark"] or blend(lk.colour, "#000000", 0.25), blend(lk.colour, "#ffffff", 0.5))
                for _ in range(30):
                    ang, sp = self.fx.uniform(0, 2 * math.pi), self.fx.uniform(120, 660)
                    lk.sparks.append([self.fx.uniform(lk.lane.x0 + 8, lk.lane.x1 - 8), gy,
                                      sp * math.cos(ang), sp * math.sin(ang) - 180, self.fx.uniform(0.4, 0.9),
                                      self.fx.choice(cols)])
                gate_col = blend("#ffffff", lk.colour, 0.55)
                pieces = 12 if len(race.lanes) > 2 else 18
                step = (lk.lane.x1 - lk.lane.x0 - 8) / pieces
                for p in range(pieces):                          # the gate itself shatters into tumbling chunks
                    x = lk.lane.x0 + 4 + step * (p + 0.5)
                    out = (x - lk.lane.cx) / ((lk.lane.x1 - lk.lane.x0) / 2)
                    lk.debris.append([x, gy, out * self.fx.uniform(150, 380) + self.fx.uniform(-60, 60),
                                      -self.fx.uniform(180, 460), self.fx.uniform(0.7, 1.1), 0,
                                      self.fx.uniform(0, 3.14), self.fx.uniform(-14, 14),
                                      step / 2 - 1, GATE_H / 2 * self.fx.uniform(0.6, 1.0), gate_col])
                lk.rings.append([lk.lane.cx, gy, 0.0])
                old, new = lk.last_count, lk.lane.count
                lk.last_count = new
                if new != old:
                    op = DUEL_OPS.get(lk.lane.name)
                    if duel:                                     # show the maths: "x5 = 120"
                        sign = op(g + 1) if op else ("+" if new > old else "-") + count_text(abs(new - old))
                        txt = f"{sign} = {count_text(new)}"
                    else:
                        txt = ("+" if new > old else "-") + count_text(abs(new - old))
                    lk.pops.append([txt, gy - 24, 0.0, self.th["up"] if new > old else self.th["down"]])
                self.kick(shake=SHAKE_BREAK[g] * (1.4 if duel else 1.0))
            elif kind == "finish":
                self.kick(shake=SHAKE_FINISH, punch=PUNCH_FINISH)
            elif kind == "win":
                self.looks[i].crowned = True
                lk = self.looks[i]
                self.kick(punch=PUNCH_WIN)
                for _ in range(80):                                  # confetti burst from the top of the column
                    lk.confetti.append([self.fx.uniform(lk.lane.x0 + 6, lk.lane.x1 - 6), TOP + self.fx.uniform(5, 60),
                                        self.fx.uniform(-160, 160), self.fx.uniform(-200, 120), self.fx.uniform(2.0, 3.2),
                                        self.fx.choice(CONFETTI), self.fx.uniform(0, 6.3)])
            elif kind == "podium":
                order = race.order()
                for rank, lane in enumerate(order):
                    self.looks[lane.i].place = (rank, lane.done_at - order[0].done_at)
                self.done = True
                self.end = 0.0
        for lk in self.looks:                                    # bounces (squash), hits (gate jolt), cracks
            ln = lk.lane
            for b in ln.balls:
                if b.vy < -60 and b.y >= b.py:                   # moving up but didn't rise: it bounced this step
                    b.sq = 1.0
            if ln.gate < GATES:
                hp = ln.hp[ln.gate]
                if lk.last_hp is not None and hp < lk.last_hp:
                    lk.jolt = min(4.0, lk.jolt + 1.5)
                lk.last_hp = hp
                frac = hp / ln.gates[ln.gate]["hits"]
                stage = sum(frac < k for k in CRACKS)
                if stage > lk.cracked:
                    lk.cracked = stage
                    events.append(("crack", ln.i, ln.gate))
        events += self.track_leader()
        self.update_fx(fx_dt)
        return events

    def update_fx(self, dt):
        """Move the effects on by dt seconds (gate_video calls this on its own between slow-mo frames)."""
        self.clock += dt
        self.shake *= math.exp(-dt * 9)
        self.punch_t += dt
        if self.end is not None:
            self.end += dt
        self.lead_flash = max(0.0, self.lead_flash - dt)
        for lk in self.looks:
            lk.jolt *= math.exp(-dt * 25)
            for b in lk.lane.balls:
                if b.sq > 0:
                    b.sq = max(0.0, b.sq - dt * 9)
            for s in lk.sparks[:]:
                s[4] -= dt
                if s[4] <= 0:
                    lk.sparks.remove(s)
                    continue
                s[3] += 800 * dt
                s[0] += s[2] * dt
                s[1] += s[3] * dt
            for q in lk.debris[:]:
                q[4] -= dt
                if q[4] <= 0:
                    lk.debris.remove(q)
                    continue
                q[3] += 1300 * dt
                q[2] *= math.exp(-dt * 1.5)
                q[0] = max(lk.lane.x0 + 6, min(lk.lane.x1 - 6, q[0] + q[2] * dt))
                q[1] += q[3] * dt
                q[6] += q[7] * dt
            lk.flash = max(0.0, lk.flash - dt * 3)
            for r in lk.rings[:]:
                r[2] += dt
                if r[2] > 0.45:
                    lk.rings.remove(r)
            for q in lk.pops[:]:
                q[2] += dt
                if q[2] > 1.1:
                    lk.pops.remove(q)
            for q in lk.confetti[:]:
                q[4] -= dt
                if q[4] <= 0:
                    lk.confetti.remove(q)
                    continue
                q[3] = min(260.0, q[3] + 500 * dt)                  # flutters down slower than the sparks
                q[0] = max(lk.lane.x0 + 6, min(lk.lane.x1 - 6, q[0] + q[2] * dt))
                q[1] += q[3] * dt
                q[6] += 9 * dt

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
            self.kick(shake=SHAKE_LEAD)
            return [("lead", best.i, 0)]
        return []

    def banner(self):
        if self.slow:
            return self.slow, self.th["hook"] if int(self.race.t * 6) % 2 else self.th["colours"][0]
        if self.lead_flash > 0 and self.leader is not None:
            name = lane_name(self.race, self.leader.i) if self.race.extra.get("duel") else f"#{self.leader.i + 1}"
            return f"{name.upper()} TAKES THE LEAD!", self.th["colours"][self.leader.i]
        return None

    def camera(self, img):
        """Shake and punch-in, about the middle of the columns. Zooms in just enough that no edge shows."""
        zoom = self.punch * self.punch_env() if self.punch else 0.0
        if self.shake < 0.4 and zoom < 0.002:
            return img
        k = self.clock * 60
        dx = self.shake * math.sin(k * 1.9 + 0.7) * 0.8
        dy = self.shake * math.sin(k * 2.7 + 2.1) * 0.6
        px, py = W / 2, (TOP + BOTTOM) / 2
        z = 1 + zoom + max(abs(dx) / px, abs(dy) / (H - py)) + 0.001
        return img.transform((W, H), Image.AFFINE, (1 / z, 0, px - (px + dx) / z, 0, 1 / z, py - (py + dy) / z),
                             resample=Image.BILINEAR)

    def frame(self, alpha=1.0):
        """The picture now. alpha < 1: balls part way from the last physics step (slow-mo in-betweens)."""
        img = draw_frame(self.base, self.race, self.looks, self.th, self.banner(), alpha, self.end)
        if self.f < self.intro_frames:
            left, elapsed = (self.intro_frames - self.f) * DT, self.f * DT
            if self.race.extra.get("duel") and len(self.race.lanes) == 3:
                img = trio_intro(img, self.race, left, elapsed, self.intro_frames * DT, self.th)
            elif self.race.extra.get("duel"):
                img = duel_intro(img, self.race, left, elapsed, self.intro_frames * DT, self.th)
            else:
                img = draw_intro(img, self.race, left, elapsed, self.th)
        return self.camera(img)
