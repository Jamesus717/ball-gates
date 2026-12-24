"""The anime-style cartoon characters for the rhythm games, drawn in code with Pillow.

Each draw function takes how hard every column is pressed right now (0 = relaxed, 1 = squeezed) and a look
(main colour, second colour), and returns one RGBA picture, SIZE big. The bottom edge runs behind the note
columns. Original characters only, kept goofy: never realistic, never suggestive.
"""
import math

from PIL import Image, ImageChops, ImageDraw

SIZE = (900, 590)
S = 2                                            # drawn at double size, then shrunk: smooth edges
INK = (30, 24, 48)
WHITE = (255, 255, 255)
RED, BLUE = (255, 72, 88), (52, 140, 255)
YELLOW, GREEN = (255, 200, 40), (50, 205, 120)
CX = SIZE[0] // 2


def lerp(a, b, k):
    return a + (b - a) * k


def mix(c, d, k):
    return tuple(int(lerp(a, b, k)) for a, b in zip(c, d))


def shadow(c):
    return mix(c, (70, 30, 110), .30)            # anime shadows lean purple, not grey


def light(c):
    return mix(c, WHITE, .45)


def polar(cx, cy, r, deg):
    return cx + r * math.cos(math.radians(deg)), cy + r * math.sin(math.radians(deg))


def spline(pts, closed=True, n=10):
    """A smooth line through every point (Catmull-Rom)."""
    m, out = len(pts), []
    for i in range(m if closed else m - 1):
        if closed:
            q = [pts[(i + j) % m] for j in (-1, 0, 1, 2)]
        else:
            q = [pts[max(0, min(m - 1, i + j))] for j in (-1, 0, 1, 2)]
        for s in range(n):
            t = s / n
            out.append(tuple(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
                             for a, b, c, d in zip(*q)))
    return out if closed else out + [pts[-1]]


class Pen:
    """ImageDraw in SIZE coordinates, with ink outlines and cel shading. A mask pen draws everything solid white."""
    def __init__(self, mask=False):
        self.mask = mask
        self.im = Image.new("L" if mask else "RGBA", (SIZE[0] * S, SIZE[1] * S), 0 if mask else (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def c(self, colour):
        return 255 if self.mask else colour

    def oval(self, cx, cy, rx, ry, fill, line=7):
        for grow, col in ((0, INK), (line, fill)) if line else ((0, fill),):
            if rx > grow and ry > grow:
                self.d.ellipse([(cx - rx + grow) * S, (cy - ry + grow) * S, (cx + rx - grow) * S, (cy + ry - grow) * S],
                               fill=self.c(col))

    def box(self, x0, y0, x1, y1, r, fill, line=7):
        for grow, col in ((0, INK), (line, fill)) if line else ((0, fill),):
            self.d.rounded_rectangle([(x0 + grow) * S, (y0 + grow) * S, (x1 - grow) * S, (y1 - grow) * S],
                                     max(1, r - grow) * S, fill=self.c(col))

    def path(self, pts, width, fill=INK):
        p = [(x * S, y * S) for x, y in pts]
        self.d.line(p, fill=self.c(fill), width=max(1, int(width * S)), joint="curve")
        r = width * S / 2
        for x, y in (p[0], p[-1]):
            self.d.ellipse([x - r, y - r, x + r, y + r], fill=self.c(fill))

    def stroke(self, pts, width, fill=INK):
        """A brushed line: thick in the middle, thin at both ends."""
        fine = 24                                                      # short steps, so the taper is smooth
        pts = [(lerp(a[0], b[0], j / fine), lerp(a[1], b[1], j / fine)) for a, b in zip(pts, pts[1:])
               for j in range(fine)][::max(1, (len(pts) - 1) // 2)] + [pts[-1]]
        n = len(pts) - 1
        for i in range(n):
            w = width * (.25 + .75 * math.sin(math.pi * (i + .5) / n))
            self.path([pts[i], pts[i + 1]], w, fill)

    def limb(self, pts, width, fill, line=7):
        if line:
            self.path(pts, width, INK)
        self.path(pts, width - 2 * line, fill)

    def poly(self, pts, fill, line=7):
        self.d.polygon([(x * S, y * S) for x, y in pts], fill=self.c(fill))
        if line:
            self.path(list(pts) + [pts[0]], line, INK)

    def cel(self, shape, colour, dx, dy):
        """Hard-edged shadow: the part of shape(pen) that a copy moved by (dx, dy) leaves uncovered."""
        m = Pen(mask=True)
        shape(m)
        self.im.paste(colour, (0, 0), ImageChops.subtract(m.im, ImageChops.offset(m.im, int(dx * S), int(dy * S))))

    def inside(self, shape, paint):
        """paint(pen), kept inside shape(pen)."""
        m, top = Pen(mask=True), Pen()
        shape(m)
        paint(top)
        self.im.paste(top.im, (0, 0), ImageChops.multiply(m.im, top.im.getchannel("A")))

    def star(self, x, y, r, fill, line=5, spin=0):
        self.poly([polar(x, y, r if i % 2 == 0 else r * .42, spin - 90 + i * 36) for i in range(10)], fill, line)

    def twinkle(self, x, y, r, fill=WHITE):
        self.poly([polar(x, y, r if i % 2 == 0 else r * .22, i * 45) for i in range(8)], fill, 0)

    def sweat(self, x, y, r):
        drop = spline([(x, y - 2 * r), (x + r * .55, y - r * .5), (x + r * .8, y + r * .3), (x, y + r),
                       (x - r * .8, y + r * .3), (x - r * .55, y - r * .5)])
        self.poly(drop, (150, 215, 255), 5)
        self.oval(x - r * .25, y + r * .15, r * .2, r * .32, WHITE, 0)

    def vein(self, x, y, r, col=RED):
        """The angry cross-shaped vein."""
        for a in (0, 90, 180, 270):
            c, s = round(math.cos(math.radians(a))), round(math.sin(math.radians(a)))
            pts = [(1, .3), (.42, .42), (.3, 1)]
            self.path([(x + r * (px * c - py * s), y + r * (px * s + py * c)) for px, py in pts], r * .26, col)

    def bang(self, x, y, r0, r1, angles, col, width=9):
        for a in angles:
            self.stroke([polar(x, y, lerp(r0, r1, i / 6), a) for i in range(7)], width, col)

    def done(self):
        return self.im.resize(SIZE, Image.LANCZOS)


def anime_eye(p, x, y, rx, ry, iris, k, side):
    """A big glossy eye, k shut. side = -1 for the left of the screen, so the lashes flick outwards."""
    top, low = y - ry + ry * 1.25 * k, y + ry - ry * .55 * k
    mid = (top + low) / 2
    white = spline([(x - side * rx, mid + ry * .12), (x - side * rx * .72, top + ry * .14), (x, top),
                    (x + side * rx * .78, top + ry * .16), (x + side * rx, mid - ry * .06),
                    (x + side * rx * .66, low - ry * .06), (x, low), (x - side * rx * .66, low - ry * .1)])
    p.poly(white, WHITE, 0)
    ix, irx, iry = x - side * rx * .06, rx * .62, ry * .84

    def paint(q):
        q.oval(ix, y, irx, iry, mix(iris, INK, .62), 0)
        q.oval(ix, y + iry * .08, irx * .86, iry * .84, mix(iris, INK, .22), 0)
        q.oval(ix, y + iry * .34, irx * .74, iry * .56, iris, 0)
        q.oval(ix, y + iry * .58, irx * .50, iry * .28, light(iris), 0)
        q.oval(ix, y, irx * .38, iry * .46, INK, 0)
        q.oval(ix - irx * .36, y - iry * .42, irx * .36, iry * .27, WHITE, 0)
        q.oval(ix + irx * .42, y + iry * .40, irx * .17, iry * .13, WHITE, 0)
        q.path([(x - rx, top + ry * .08), (x + rx, top + ry * .08)], ry * .2, (205, 200, 232))   # lid shadow
    p.inside(lambda q: q.poly(white, WHITE, 0), paint)
    ix0 = x - side * rx * 1.02
    lash = spline([(ix0, mid + ry * .02), (x - side * rx * .7, top + ry * .08), (x, top - ry * .04),
                   (x + side * rx * .8, top + ry * .1), (x + side * rx * 1.14, mid - ry * .1)], False)
    p.path(lash, rx * .15)
    for a, b in ((1.0, -.02), (.82, -.2)):                             # outer lashes
        p.stroke([(x + side * rx * a, lerp(top, mid, .45 + b)), (x + side * rx * (a + .18), lerp(top, mid, .2 + b) - 6),
                  (x + side * rx * (a + .36), lerp(top, mid, b) - 12)], rx * .13)
    p.stroke(spline([(x - side * rx * .5, low - 2), (x, low + 2), (x + side * rx * .68, low - ry * .07)], False), rx * .08)
    if k < .5:
        p.stroke(spline([(x - side * rx * .6, top - ry * .1), (x, top - ry * .22), (x + side * rx * .8, top - ry * .08)], False),
                 rx * .06)


def shut_eye(p, x, y, rx, side, hard):
    """hard: a > or < scrunch. Otherwise the happy arched wink with lashes."""
    if hard:
        p.path([(x + side * rx * .8, y - rx * .5), (x - side * rx * .6, y), (x + side * rx * .8, y + rx * .5)], rx * .17)
        return
    p.path(spline([(x - rx, y + rx * .3), (x - rx * .55, y - rx * .12), (x, y - rx * .26), (x + rx * .55, y - rx * .12),
                   (x + rx, y + rx * .3)], False), rx * .17)
    for a in (.62, .86, 1.04):
        p.stroke([(x + side * rx * a, y - rx * .02 + (a - .6) * rx * .6), (x + side * rx * (a + .16), y - rx * .1 + (a - .6) * rx * .6),
                  (x + side * rx * (a + .32), y - rx * .3 + (a - .6) * rx * .7)], rx * .13)


def blush(p, x, y, rx, skin):
    p.oval(x, y, rx, rx * .46, mix(skin, RED, .32), 0)
    for i in (-1, 0, 1):
        p.path([(x + i * rx * .42 + rx * .12, y - rx * .24), (x + i * rx * .42 - rx * .12, y + rx * .24)], rx * .09, mix(skin, RED, .7))


# ---- wink --------------------------------------------------------------------------------------------------
def face(press, look):
    """A spiky-haired hero. Mirror style: the eye on the left of the screen is the viewer's left eye.
    Columns: left eye, eyebrows, right eye."""
    hair, skin = look
    lift = press[1]
    press = (press[0], press[2])
    p = Pen()
    hdark, hlight = shadow(hair), light(hair)
    back = []                                                          # spikes behind the head
    for i, a in enumerate(range(158, 391, 14)):
        long = (292, 270, 300, 282)[i // 2 % 4]
        x, y = polar(CX, 270, long if i % 2 == 0 else 214, a)
        back.append((x, max(8, y)))
    p.poly(back + [(640, 430), (260, 430)], hdark)
    p.box(404, 440, 496, 640, 20, shadow(skin))                        # neck and jacket collar
    for side in (-1, 1):
        p.poly([(CX + side * 260, 620), (CX + side * 214, 536), (CX + side * 62, 500), (CX + side * 6, 620)], (44, 48, 92))
        p.poly([(CX + side * 76, 498), (CX + side * 116, 520), (CX + side * 36, 610), (CX + side * 4, 610)], (240, 240, 250))
    for side in (-1, 1):
        p.oval(CX + side * 196, 332, 32, 46, skin)
        p.stroke([(CX + side * 204, 312), (CX + side * 190, 326), (CX + side * 202, 350)], 6, shadow(skin))
    jaw = spline([(256, 250), (262, 340), (296, 418), (368, 484), (450, 514), (532, 484), (604, 418), (638, 340), (644, 250),
                  (600, 150), (450, 108), (300, 150)])
    p.poly(jaw, skin)
    p.cel(lambda q: q.poly(jaw, WHITE, 0), shadow(skin), -20, -12)
    fringe = [(236, 330), (226, 214), (278, 116), (366, 62), (450, 46), (540, 62), (624, 116), (674, 214), (664, 330),
              (634, 226), (604, 268), (570, 196), (520, 246), (492, 176), (436, 252), (404, 178), (352, 240), (318, 198),
              (286, 272), (264, 232)]
    p.inside(lambda q: q.poly(jaw, WHITE, 0), lambda q: q.poly([(x, y + 20) for x, y in fringe], shadow(skin), 0))
    p.path(jaw + [jaw[0]], 7)

    hard = min(press) > .75
    for side, k, iris in ((-1, press[0], RED), (1, press[1], BLUE)):
        x = CX + side * 98
        blush(p, CX + side * 136, 414 - 8 * k, 34, skin)
        if k < .8:
            anime_eye(p, x, 328 - 4 * lift, 70, 72 + 8 * lift, iris, k / .8, side)
        else:
            shut_eye(p, x, 340, 68, side, hard)
    p.stroke([(CX - 3, 392), (CX + 7, 400), (CX - 2, 406)], 6, mix(skin, INK, .6))

    fringe_shape = lambda q: q.poly(fringe, WHITE, 0)
    p.poly(fringe, hair)
    p.cel(fringe_shape, hdark, 0, -20)
    band = [(x, 128 + 26 * abs((x - CX) / 210) ** 2 + (16 if i % 2 else -8)) for i, x in enumerate(range(262, 640, 21))]
    p.inside(fringe_shape, lambda q: q.poly(band + [(x, y - 24 + (10 if i % 2 else 0)) for i, (x, y) in
                                                   reversed(list(enumerate(band)))], hlight, 0))
    p.path(fringe + [fringe[0]], 7)
    for a, b in (((404, 178), (420, 92)), ((492, 176), (482, 92)), ((318, 198), (346, 110)), ((570, 196), (556, 108))):
        p.stroke([a, (lerp(a[0], b[0], .5) - 4, lerp(a[1], b[1], .5)), b], 7)
    for side, k in ((-1, press[0]), (1, press[1])):                    # brows show through the fringe, as they do in anime
        y = 232 + 20 * k - 84 * lift
        p.stroke(spline([(CX + side * 48, y + 10 - (0 if hard else 6)), (CX + side * 100, y - 10 - 16 * lift), (CX + side * 156, y + 8)], False), 15,
                 mix(hair, INK, .55))
        if lift > .8:
            p.bang(CX + side * 100, 160, 52, 92, (232, 270, 308), YELLOW, 13)

    tilt = press[1] - press[0]
    if hard:
        p.poly([(CX - 60, 440), (CX - 30, 430), (CX, 440), (CX + 30, 430), (CX + 60, 440), (CX + 48, 466), (CX, 460), (CX - 48, 466)], WHITE, 6)
        p.path([(CX - 50, 450), (CX + 50, 450)], 4)
        p.sweat(660, 150, 26)
    else:
        skew = 10 * tilt
        grin = spline([(CX - 58, 432 + skew), (CX, 442), (CX + 58, 432 - skew)], False) + \
            spline([(CX + 50, 446 - skew), (CX + 26, 474), (CX, 480), (CX - 26, 474), (CX - 50, 446 + skew)], False)
        p.poly(grin, (150, 34, 62), 0)
        p.inside(lambda q: q.poly(grin, WHITE, 0), lambda q: (q.oval(CX, 484, 36, 18, (255, 120, 130), 0),
                                                              q.poly([(CX - 60, 424), (CX + 60, 424), (CX + 50, 448), (CX - 50, 448)], WHITE, 0)))
        p.path(grin + [grin[0]], 6)
    for side, k, col in ((-1, press[0], RED), (1, press[1], BLUE)):
        if k > .8:
            p.star(CX + side * 262, 238, 40, YELLOW, 6, side * 14)
            p.star(CX + side * 306, 322, 22, col, 5, side * -10)
            p.twinkle(CX + side * 322, 176, 22)
    return p.done()


# ---- fingers -----------------------------------------------------------------------------------------------
FINGERS = (RED, YELLOW, GREEN, BLUE)


def shaded_limb(p, pts, width, skin, line=7):
    p.limb(pts, width, skin, line)
    p.cel(lambda q: q.path(pts, width - 2 * line, WHITE), shadow(skin), -width * .2, -width * .06)


def fingertip(p, x, y, col, happy=True):
    """A tiny chibi face in the note's colour on the finger pad."""
    p.oval(x, y, 33, 33, col, 6)
    p.oval(x - 11, y - 15, 9, 6, light(col), 0)
    for s in (-1, 1):
        if happy:
            p.oval(x + s * 12, y - 1, 5, 7, INK, 0)
            p.oval(x + s * 12 - 1.5, y - 4, 2, 2.5, WHITE, 0)
        else:
            p.path([(x + s * 17, y - 7), (x + s * 7, y - 1), (x + s * 17, y + 5)], 4)
    p.path(spline([(x - 7, y + 9), (x, y + 14), (x + 7, y + 9)], False) if happy else [(x - 6, y + 13), (x + 6, y + 13)], 4)


def painted_nail(p, a, tip, col):
    """The back of a folded fingertip: a glossy nail pointing the way the finger points."""
    dx, dy = tip[0] - a[0], tip[1] - a[1]
    n = math.hypot(dx, dy) or 1
    ux, uy = dx / n, dy / n
    p.limb([(tip[0] - ux * 16, tip[1] - uy * 16), (tip[0] + ux * 8, tip[1] + uy * 8)], 46, col, 6)
    p.path([(tip[0] - ux * 14 - uy * 8, tip[1] - uy * 14 + ux * 8), (tip[0] - uy * 8, tip[1] + ux * 8)], 7, light(col))


def hand(press, look):
    """Your left hand, palm towards you: thumb on the left, then pointing finger to little finger."""
    cloth, skin = look
    p = Pen()
    base = [(368, 312), (458, 294), (548, 304), (632, 334)]
    tips = [(322, 84), (446, 44), (570, 66), (704, 142)]
    meet = [(352, 280), (424, 284), (478, 314), (516, 358)]
    crease = mix(skin, INK, .38)
    active = max(range(4), key=lambda i: press[i])
    k_all = press[active]
    p.box(412, 440, 598, 640, 26, shadow(skin))
    folded = []
    for i in range(4):
        k = press[i]
        (bx, by), (tx, ty), (mx, my) = base[i], tips[i], meet[i]
        knuckle = lerp(bx, tx, lerp(.55, .40, k)), lerp(by, ty, lerp(.55, .40, k))
        tip = lerp(tx, mx, k), lerp(ty, my, k)
        if k < .35:
            shaded_limb(p, [(bx, by), knuckle, tip], 80, skin)
            for q in (.42, .70):
                x, y = lerp(bx, tip[0], q), lerp(by, tip[1], q)
                p.stroke([(x - 18, y + 3), (x, y - 3), (x + 18, y + 2)], 6, crease)
            fingertip(p, *tip, FINGERS[i])
        else:
            shaded_limb(p, [(bx, by), knuckle], 80, mix(skin, shadow(skin), .6))
            folded.append((knuckle, tip, FINGERS[i]))
    palm = spline([(334, 330), (332, 420), (380, 500), (450, 522), (560, 520), (640, 478), (674, 400), (672, 330), (600, 304), (500, 290), (400, 300)])
    outline = [q for q in palm if q[1] > 318]
    p.poly(palm, skin, 0)
    p.cel(lambda q: q.poly(palm, WHITE, 0), shadow(skin), -20, -14)
    cut = max(range(len(outline) - 1), key=lambda i: math.dist(outline[i], outline[i + 1]))
    p.path(outline[cut + 1:] + outline[:cut + 1], 7)
    p.stroke(spline([(440, 500), (410, 430), (440, 380), (520, 366)], False), 8, crease)
    p.stroke(spline([(622, 432), (570, 398), (500, 392)], False), 7, crease)
    p.stroke(spline([(640, 376), (580, 352), (530, 346)], False), 7, crease)
    p.poly([(384, 520), (626, 520), (650, 640), (360, 640)], cloth)     # jacket cuff
    p.poly([(384, 520), (626, 520), (631, 548), (379, 548)], WHITE)
    p.oval(596, 574, 13, 13, YELLOW, 5)
    rest = (188, 268)
    mx, my = meet[active]
    aim = lerp(rest[0], mx - 22, k_all), lerp(rest[1], my + 36, k_all)
    joint = lerp(244, lerp(300, mx, .25), k_all), lerp(362, lerp(410, my + 90, .4), k_all)
    root = (396, 458)
    shaded_limb(p, [root, joint, aim], 86, skin)
    p.path([root, (424, 440)], 66, skin)
    p.stroke([(joint[0] - 16, joint[1] - 10), joint, (joint[0] + 14, joint[1] + 14)], 6, crease)
    for knuckle, tip, col in folded:
        shaded_limb(p, [knuckle, tip], 80, skin)
        painted_nail(p, knuckle, tip, col)
    if k_all > .85:
        col = FINGERS[active]
        p.bang(mx, my, 60, 104, range(18, 378, 40), col, 13)
        p.star(mx - 96, my - 92, 26, YELLOW, 5, -12)
        p.twinkle(mx + 104, my - 76, 24)
    return p.done()


# ---- feet --------------------------------------------------------------------------------------------------
def feet(press, look):
    """Two monster feet with faces, seen from above, toes on a towel. Gripping curls the toes and scrunches it."""
    skin, cloth = look
    p = Pen()
    p.box(56, 36, 844, 204, 20, (250, 246, 232))
    p.cel(lambda q: q.box(63, 43, 837, 197, 14, WHITE, 0), (214, 206, 226), 0, -18)
    for x in range(96, 830, 46):                                       # stripes drag towards a gripping foot
        k = press[0] if x < CX else press[1]
        foot = CX - 190 if x < CX else CX + 190
        pull = k * 26 * math.exp(-((x - foot) / 110) ** 2)
        p.stroke(spline([(x, 54), (x + (foot - x) * .12 * k, 116 + pull), (x + (foot - x) * .2 * k, 188)], False), 20, cloth)
    for side, k, col in ((-1, press[0], RED), (1, press[1], BLUE)):
        cx, y = CX + side * 190, 14 * k
        if k > .3:                                                     # wrinkles pulled into the towel
            for a in (-60, -28, 0, 28, 60):
                p.stroke([(cx + a * 2.1, 66), (cx + a * 1.9, 92), (cx + a * 1.6, 120 + 10 * k)], 9 * k, mix(cloth, INK, .45))
        body = spline([(cx - 134, 244 + y), (cx - 118, 322 + y), (cx - 84, 420 + y), (cx - 72, 520), (cx - 76, 680), (cx + 76, 680), (cx + 72, 520),
                       (cx + 84, 420 + y), (cx + 118, 322 + y), (cx + 134, 244 + y), (cx + 70, 206 + y), (cx - 70, 206 + y)])
        p.poly(body, skin)
        p.cel(lambda q: q.poly(body, WHITE, 0), shadow(skin), -22, 0)
        p.path(body + [body[0]], 7)
        for i in range(5):                                             # big toe on the inside
            r = (47, 34, 31, 28, 25)[i]
            tx = cx - side * (100 - (0, 73, 127, 173, 213)[i])
            long = (126, 122, 110, 92, 72)[i] * (1 - .58 * k)
            root = 232 + y + i * 5
            shaded_limb(p, [(tx, root), (tx, root - long)], 2 * r, mix(skin, shadow(skin), .35 * k), 6)
            for q in (.3, .55) if k > .45 else (.34,):
                p.stroke([(tx - r * .5, root - long * q + 3), (tx, root - long * q - 3), (tx + r * .5, root - long * q + 3)], 6, mix(skin, INK, .5))
            ny = root - long - 3 + 8 * k
            p.oval(tx, ny, r * .64, r * .66 * (1 - .4 * k), col, 5)
            p.oval(tx - r * .2, ny - r * .22 * (1 - k * .5), r * .2, r * .13, light(col), 0)
        def top_of_foot(q):                                            # skin over the toe roots
            q.poly(body, skin, 0)
            q.cel(lambda m: m.poly(body, WHITE, 0), shadow(skin), -22, 0)
        p.inside(lambda q: q.box(cx - 150, 244 + y, cx + 150, 300 + y, 1, WHITE, 0), top_of_foot)
        p.path([b for b in body if 244 + y < b[1] < 330 + y and b[0] < cx], 7)
        p.path([b for b in body if 244 + y < b[1] < 330 + y and b[0] > cx], 7)
        for e in (-1, 1):                                              # each foot has a face, because of course
            blush(p, cx + e * 62, 384 + y, 19, skin)
            if k > .6:
                shut_eye(p, cx + e * 40, 342 + y, 27, e, True)
            else:
                anime_eye(p, cx + e * 40, 342 + y, 30, 35, col, 0, e)
        if k > .6:
            p.box(cx - 32, 388 + y, cx + 32, 418 + y, 12, WHITE, 5)
            for q in (-14, 0, 14):
                p.path([(cx + q, 392 + y), (cx + q, 414 + y)], 3)
            p.path([(cx - 28, 403 + y), (cx + 28, 403 + y)], 3)
            p.vein(cx + side * 84, 300 + y, 22)
            p.sweat(cx + side * 150, 330, 20)
        else:
            mouth = spline([(cx - 22, 390 + y), (cx, 396 + y), (cx + 22, 390 + y), (cx, 418 + y)])
            p.poly(mouth, (150, 34, 62), 5)
        for q in range(3):                                             # sports bandage round the ankle
            p.poly([(cx - 78, 482 + q * 32), (cx + 78, 470 + q * 32), (cx + 78, 500 + q * 32), (cx - 78, 512 + q * 32)],
                   ((250, 246, 240), (232, 226, 238))[q % 2], 5)
        if k > .8:
            p.bang(cx, 236, 168, 218, (188, 204, 336, 352), col, 12)
    return p.done()


# ---- toes --------------------------------------------------------------------------------------------------
def toes(press, look):
    """A goofy monster tucked up in bed with its big feet sticking out of the duvet, soles to the viewer."""
    skin, cloth = look
    p = Pen()
    k_all, both = max(press), min(press) > .75
    wood = (150, 96, 70)
    p.box(120, 26, 780, 300, 40, wood)                                 # headboard
    for x in (210, 330, 570, 690):
        p.stroke([(x, 56), (x + 4, 130), (x, 220)], 8, shadow(wood))
    p.box(250, 66, 650, 250, 60, (246, 244, 255))                      # pillow
    p.cel(lambda q: q.box(257, 73, 643, 243, 54, WHITE, 0), (212, 208, 234), -12, -14)
    for side in (-1, 1):                                               # horns and ears
        p.poly([(CX + side * 44, 78), (CX + side * 92, 8), (CX + side * 92, 92)], (250, 236, 200))
        p.poly(furry(ring(CX + side * 112, 140, 34, 24, 20), 6), skin)
    head = ring(CX, 152, 112, 96)
    p.poly(furry(head, 9), skin)
    p.cel(lambda q: q.poly(head, WHITE, 0), shadow(skin), -18, -8)
    for side, k, col in ((-1, press[0], RED), (1, press[1], BLUE)):
        blush(p, CX + side * 74, 178, 18, skin)
        if both or k > .6:
            shut_eye(p, CX + side * 42, 140, 27, side, True)
        else:
            anime_eye(p, CX + side * 42, 136, 29, 32, col, 0, side)
    if k_all > .6:
        p.box(CX - 36, 184, CX + 36, 214, 12, WHITE, 5)
        for q in (-16, 0, 16):
            p.path([(CX + q, 188), (CX + q, 210)], 3)
        p.sweat(CX + 128, 84, 18)
    else:
        p.path(spline([(CX - 34, 188), (CX, 204), (CX + 34, 188)], False), 7)
        for side in (-1, 1):                                           # little fangs
            p.poly([(CX + side * 26, 193), (CX + side * 14, 199), (CX + side * 20, 214)], WHITE, 4)
    duvet = [(96, 256), (804, 256), (838, 640), (62, 640)]
    p.poly(duvet, cloth)

    def quilt(q):
        for i in range(-1, 10):
            q.path([(96 + i * 92, 240), (62 + i * 100, 650)], 7, shadow(cloth))
        for y in (346, 436, 526):
            q.path([(40, y), (860, y)], 7, shadow(cloth))
        for i in range(8):
            q.star(120 + i * 94, (392, 304, 482)[i % 3], 15, light(cloth), 0)
    p.inside(lambda q: q.poly(duvet, WHITE, 0), quilt)
    p.path(duvet + [duvet[0]], 7)
    p.box(80, 234, 820, 286, 24, (246, 244, 255))                      # turned-down edge, held by two paws
    for side in (-1, 1):
        p.oval(CX + side * 176, 244, 42, 32, skin)
        for f in (-15, 0, 15):
            p.stroke([(CX + side * 176 + f, 248), (CX + side * 176 + f, 260), (CX + side * 176 + f, 270)], 6)
    for side, k, col in ((-1, press[0], RED), (1, press[1], BLUE)):
        cx = CX + side * 186
        ball = 402 + 6 * k
        sole = spline([(cx - 104, ball), (cx - 92, 470), (cx - 68, 560), (cx - 60, 660), (cx + 60, 660), (cx + 68, 560), (cx + 92, 470),
                       (cx + 104, ball), (cx + 62, ball - 48), (cx - 62, ball - 48)])
        p.poly(sole, skin)
        p.cel(lambda q: q.poly(sole, WHITE, 0), shadow(skin), -18, 0)
        p.path(sole + [sole[0]], 7)
        pad = mix(col, WHITE, .35)
        p.poly(spline([(cx - 62, 446), (cx, 424), (cx + 62, 446), (cx + 46, 488), (cx, 476), (cx - 46, 488)]), pad, 5)
        if k > .4:                                                     # the sole scrunches
            for i, y in enumerate((508, 528, 546)):
                w = 46 - 8 * i
                p.stroke(spline([(cx - w, y), (cx, y - 9), (cx + w, y)], False), 9 * k, mix(skin, INK, .5))
        for i in range(5):                                             # big toe on the inside
            r = (40, 29, 27, 24, 21)[i]
            tx = cx - side * (72 - (0, 64, 113, 156, 194)[i])
            root = ball - 14 + (4, -8, -6, 4, 16)[i]
            tall = (92, 96, 86, 70, 52)[i]
            tip = root - lerp(tall, -10, k)                            # curling folds the tip down over the sole
            knuckle = root - tall * lerp(.5, .34, k)
            shaded_limb(p, [(tx, root), (tx, knuckle), (tx, tip)], 2 * r, skin, 6)
            p.oval(tx, tip, r * .62, r * lerp(.62, .5, k), pad, 5)
            p.oval(tx - r * .18, tip - r * .2, r * .2, r * .13, WHITE, 0)
            if k > .5:
                p.stroke([(tx - r * .5, knuckle + 2), (tx, knuckle - 5), (tx + r * .5, knuckle + 2)], 6, mix(skin, INK, .5))
        if k > .8:
            p.bang(cx, 380, 126, 172, (196, 218, 322, 344), col, 13)
            p.star(cx + side * 122, 306, 24, YELLOW, 5, side * 12)
    return p.done()


# ---- clench ------------------------------------------------------------------------------------------------
def furry(pts, depth, every=3):
    """Turns a smooth outline into tufts of fur."""
    cx, cy = sum(x for x, _ in pts) / len(pts), sum(y for _, y in pts) / len(pts)
    out = []
    for i, (x, y) in enumerate(pts):
        r = math.hypot(x - cx, y - cy) or 1
        d = depth if i % every == 0 else 0
        out.append((x + (x - cx) / r * d, y + (y - cy) / r * d))
    return out


def ring(cx, cy, rx, ry, n=48):
    return [(cx + rx * math.cos(2 * math.pi * i / n), cy + ry * math.sin(2 * math.pi * i / n)) for i in range(n)]


def bear(press, look):
    """A gym-hero bear from behind in baggy sports shorts, headband tails flying. Clenching bunches that side of
    the shorts, lifts that foot on to tiptoe, throws a dumbbell up and sets off a power-up aura."""
    fur, shorts = look
    p = Pen()
    dark = shadow(fur)
    for side, k, col in ((-1, press[0], RED), (1, press[1], BLUE)):    # aura behind that half
        if k > .35:
            for grow, c in ((1, mix(col, WHITE, .1)), (.86, mix(col, WHITE, .5)), (.72, mix(YELLOW, WHITE, .6))):
                pts = [(CX, 570)]
                for i, a in enumerate(range(92, -93, -11)):
                    r = (330 if i % 2 else 262) * grow * (.72 + .28 * k)
                    x, y = polar(0, 300, r, a)
                    pts.append((CX + side * abs(x), max(8, min(580, y * 1.04 - 12))))
                p.poly(pts, c, 0)
    for side, k, col in ((-1, press[0], RED), (1, press[1], BLUE)):
        hx, hy = CX + side * lerp(272, 246, k), lerp(288, 84, k)       # arm and dumbbell
        arm = [(CX + side * 134, 196), (CX + side * lerp(228, 252, k), lerp(250, 204, k)), (hx, hy)]
        shaded_limb(p, arm, 80, fur)
        p.path([(hx - 60, hy), (hx + 60, hy)], 18, INK)
        p.path([(hx - 60, hy), (hx + 60, hy)], 7, (190, 196, 214))
        for e in (-1, 1):
            p.box(hx + e * 80 - 13, hy - 32, hx + e * 80 + 13, hy + 32, 8, mix(col, INK, .3), 6)
            p.box(hx + e * 58 - 17, hy - 46, hx + e * 58 + 17, hy + 46, 10, col, 6)
            p.path([(hx + e * 58 - 5, hy - 32), (hx + e * 58 - 5, hy + 4)], 6, light(col))
        p.oval(hx, hy, 40, 37, fur)
        for f in (-16, 0, 16):
            p.stroke([(hx + f, hy - 20), (hx + f, hy - 4), (hx + f, hy + 8)], 6)
        lift = 24 * k                                                  # leg, sock and trainer
        shaded_limb(p, [(CX + side * 84, 420), (CX + side * 90, 512 - lift)], 94, fur)
        p.box(CX + side * 90 - 48, 490 - lift, CX + side * 90 + 48, 530 - lift, 10, WHITE, 6)
        p.path([(CX + side * 90 - 40, 505 - lift), (CX + side * 90 + 40, 505 - lift)], 7, col)
        p.box(CX + side * 96 - 60, 520 - lift, CX + side * 96 + 60, 564 - lift * .35, 22, col, 7)
        p.box(CX + side * 96 - 64, 552 - lift * .6, CX + side * 96 + 64, 572 - lift * .3, 9, WHITE, 6)
    torso = ring(CX, 268, 176, 172)
    p.poly(furry(torso, 11), fur)
    p.cel(lambda q: q.poly(torso, WHITE, 0), dark, -26, -10)
    for side in (-1, 1):                                               # shoulder blades
        k = press[side > 0]
        p.stroke(spline([(CX + side * 112, 206), (CX + side * (66 - 14 * k), 226), (CX + side * (58 - 14 * k), 270)], False), 9, mix(fur, INK, .5))
    p.stroke([(CX, 214), (CX - 3, 244), (CX, 276)], 8, mix(fur, INK, .5))
    for side in (-1, 1):
        ear = CX + side * 92
        p.poly(furry(ring(ear, 52, 40, 38, 24), 5), fur)
        p.oval(ear, 56, 20, 20, dark, 0)
    head = ring(CX, 116, 126, 94)
    p.poly(furry(head, 12), fur)
    p.cel(lambda q: q.poly(head, WHITE, 0), dark, -20, -8)
    p.poly([(CX - 58, 40), (CX - 74, 8), (CX - 34, 22), (CX - 14, 4), (CX + 8, 22), (CX + 44, 6), (CX + 40, 26), (CX + 72, 20), (CX + 56, 44)], fur)
    p.path([(CX - 58, 44), (CX + 56, 46)], 10, fur)
    fly = max(press) * 34                                              # headband, knot and its two tails
    lean = (press[0] - press[1]) * 60
    for i, (dx, dy) in enumerate(((96, 92), (52, 122))):
        end = CX + lean + dx * (1 if i else -1), 110 + dy - fly
        tail = spline([(CX, 104), (lerp(CX, end[0], .5), lerp(104, end[1], .5) - 16), end], False)
        p.path(tail, 32, INK)
        p.path(tail, 19, (RED, mix(RED, INK, .22))[i])
    p.path(spline([(CX - 122, 86), (CX, 104), (CX + 122, 86)], False), 36, INK)
    p.path(spline([(CX - 122, 86), (CX, 104), (CX + 122, 86)], False), 23, RED)
    p.path(spline([(CX - 110, 82), (CX - 60, 92), (CX - 30, 95)], False), 6, light(RED))
    p.oval(CX, 104, 25, 22, RED)

    def leg_of_shorts(side, k):
        w, up = lerp(192, 168, k), 24 * k
        return [(CX, 306), (CX + side * 172, 306), (CX + side * w, 452 - up), (CX + side * (w * .5), 464 - up),
                (CX + side * 14, 456 - up), (CX, 412)], w, up
    for side, k, col in ((-1, press[0], RED), (1, press[1], BLUE)):
        shape, w, up = leg_of_shorts(side, k)
        p.poly(shape, shorts)
        p.cel(lambda q: q.poly(shape, WHITE, 0), shadow(shorts), -20, -16)
        p.path([(CX + side * 156, 322), (CX + side * (w - 20), 440 - up)], 24, WHITE)
        p.path([(CX + side * 156, 322), (CX + side * (w - 20), 440 - up)], 12, col)
        p.path([(CX + side * (w - 5), 440 - up), (CX + side * (w * .5), 452 - up), (CX + side * 18, 444 - up)], 12, WHITE)
        p.path(shape + [shape[0]], 7)
        for j, (a, b) in enumerate(((30, 64), (44, 92), (30, 70))):    # folds, tight when it clenches
            y = 336 + j * 30 - up * .4
            if k > .3 or j != 1:
                p.stroke(spline([(CX + side * a, y), (CX + side * (a + b) / 1.3, y + 6 + 12 * k), (CX + side * (a + b), y - 2)], False),
                         5 + 5 * k, mix(shorts, INK, .55))
        if k > .8:
            p.bang(CX + side * 176, 380, 34, 84, [90 - side * 90 + a for a in (-34, 0, 34)], WHITE, 14)
    p.path([(CX - 168, 304), (CX + 168, 304)], 34, INK)                # waistband
    p.path([(CX - 168, 304), (CX + 168, 304)], 20, WHITE)
    p.path([(CX - 168, 309), (CX + 168, 309)], 7, (206, 200, 224))
    p.poly(furry(ring(CX, 284, 37, 33, 36), 4, 2), mix(fur, WHITE, .3))            # stubby tail over the waistband
    if min(press) > .8:
        p.sweat(CX + 158, 96, 22)
        p.vein(CX - 150, 60, 24)
    return p.done()
