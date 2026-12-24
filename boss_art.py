"""Bosses, arenas and body moves for the boss battles (boss.py). All original designs: no characters from shows or games."""
import math
import random

from PIL import Image, ImageDraw

from rhythm_art import (BLUE, CX, INK, RED, WHITE, YELLOW, Pen, anime_eye, blush, furry, lerp, light, mix, polar, ring, shaded_limb,
                        shadow, shut_eye, spline)

SIDES = ((-1, 215, RED), (1, 685, BLUE))         # the two columns, where they sit in a 900-wide picture


def eyes(p, y, gap, r, iris, lid, state):
    for side in (-1, 1):
        x = CX + side * gap
        if state == "beaten":
            for a in (-1, 1):
                p.path([(x - r * .7, y - a * r * .7), (x + r * .7, y + a * r * .7)], 12)
        elif state == "hurt":
            shut_eye(p, x, y, r, side, True)
        else:
            glow = (255, 90, 70) if state == "attack" else iris
            p.oval(x, y, r, r, WHITE)
            p.oval(x - side * r * .15, y + r * .15, r * .5, r * .55, glow, 0)
            p.oval(x - side * r * .15, y + r * .15, r * .24, r * .32, INK, 0)
            p.oval(x - r * .3, y - r * .1, r * .16, r * .16, WHITE, 0)
            p.poly([(x - side * r * 1.2, y - r * .1), (x + side * r * 1.2, y - r * .8), (x + side * r * 1.1, y - r * 1.4),
                    (x - side * r * 1.2, y - r * .9)], lid, 6)          # heavy angry lid


def teeth(p, y, w, h, n, inside):
    p.box(CX - w, y, CX + w, y + h, h * .4, inside)
    for i in range(n):
        x0, x1 = CX - w + 10 + i * (2 * w - 20) / n, CX - w + 10 + (i + 1) * (2 * w - 20) / n
        p.poly([(x0, y + 6), (x1, y + 6), ((x0 + x1) / 2, y + h * .6)], WHITE, 3)


def kettlor(state):
    """A furious copper kettle with a furnace for a belly."""
    p, copper, iron = Pen(), (214, 112, 62), (74, 66, 84)
    pop = {"attack": 56, "hurt": 26}.get(state, 0)
    p.path(spline([(290, 190), (330, 50), (450, 10), (570, 50), (610, 190)], False), 34)          # handle
    p.path(spline([(290, 190), (330, 50), (450, 10), (570, 50), (610, 190)], False), 18, iron)
    for side in (-1, 1):                                               # tong arms
        up = -90 if state == "attack" else 0
        shaded_limb(p, [(CX + side * 210, 350), (CX + side * 320, 390 + up / 3), (CX + side * 350, 280 + up)], 46, iron)
        for a in (-1, 1):
            p.poly(spline([(CX + side * 350 + a * 8, 290 + up), (CX + side * 350 + a * 58, 236 + up), (CX + side * 350 + a * 22, 176 + up),
                           (CX + side * 350 + a * 30, 236 + up)]), YELLOW)
    p.poly([(620, 330), (730, 200), (786, 180), (800, 222), (752, 250), (660, 440)], shadow(copper))             # spout
    if state == "attack":
        for i in range(4):
            p.oval(800 + i * 22, 166 - i * 34, 26 + i * 7, 22 + i * 6, (250, 244, 240), 5)
    body = ring(CX, 380, 240, 212)
    p.poly(body, copper)
    p.cel(lambda q: q.poly(body, WHITE, 0), shadow(copper), -26, -18)
    p.stroke(spline([(262, 330), (290, 262), (350, 214)], False), 20, light(copper))
    p.oval(CX, 196 - pop, 128, 34, mix(copper, INK, .15))              # the lid jumps
    p.oval(CX, 150 - pop, 24, 24, YELLOW)
    for a in range(200, 341, 20):
        x, y = polar(CX, 380, 1, a)
        p.oval(CX + (x - CX) * 216, 380 + (y - 380) * 188, 9, 9, YELLOW, 3)
    eyes(p, 312, 92, 46, (255, 170, 30), copper, state)
    p.box(318, 390, 582, 520, 40, (90, 24, 24))                        # furnace mouth
    for i in range(6):
        h = (60, 88, 70, 96, 66, 80)[i] * (1.15 if state == "attack" else .55 if state == "beaten" else 1)
        x = 344 + i * 42
        p.poly([(x - 22, 510), (x - 8, 510 - h * .6), (x, 510 - h), (x + 10, 510 - h * .5), (x + 22, 510)], (255, 130, 30), 0)
        p.poly([(x - 11, 510), (x, 510 - h * .55), (x + 11, 510)], (255, 220, 90), 0)
    for x in range(350, 570, 50):
        p.path([(x, 394), (x, 516)], 10, iron)
    return p.done()


def mothlock(state):
    """A moth ghost that lives in old books: its wings are pages."""
    p, dusk, page = Pen(), (92, 78, 150), (244, 232, 204)
    lift = {"attack": -56, "hurt": 40, "beaten": 90}.get(state, 0)
    for side in (-1, 1):
        for tip, low, col in (((410, 120 + lift), (300, 390), page), ((330, 520 - lift / 3), (120, 560), shadow(page))):
            wing = spline([(CX + side * 50, 270), (CX + side * 200, tip[1] - 50), (CX + side * tip[0], tip[1]),
                           (CX + side * (tip[0] - 40), (tip[1] + low[1]) / 2), (CX + side * low[0], low[1]), (CX + side * 60, 420)])
            p.poly(wing, col)

            def lines(q, side=side):
                for y in range(60, 580, 24):
                    q.path([(CX + side * 90, y), (CX + side * 420, y + lift * .3)], 4, mix(page, INK, .38))
            p.inside(lambda q: q.poly(wing, WHITE, 0), lines)
            p.path(wing + [wing[0]], 7)
        spot = CX + side * 250, 250 + lift * .7                        # false eyes made of ink blots
        p.oval(*spot, 50, 50, dusk)
        p.oval(*spot, 26, 26, (110, 240, 210), 5)
        feeler = spline([(CX + side * 40, 130), (CX + side * 90, 50), (CX + side * 180, 20)], False)
        p.path(feeler, 12)
        for i in range(4, len(feeler) - 1, 3):
            x, y = feeler[i]
            p.stroke([(x, y), (x + side * 6, y + 18), (x + side * 16, y + 34)], 11)
    robe = spline([(CX, 200), (CX + 120, 300), (CX + 130, 480), (CX + 70, 590), (CX, 545), (CX - 70, 590), (CX - 130, 480), (CX - 120, 300)])
    p.poly(furry(robe, 10), dusk)
    p.cel(lambda q: q.poly(robe, WHITE, 0), shadow(dusk), -20, -10)
    head = ring(CX, 210, 128, 110)
    p.poly(furry(head, 12), light(dusk))
    p.cel(lambda q: q.poly(head, WHITE, 0), dusk, -18, -12)
    eyes(p, 206, 56, 42, (40, 200, 180), dusk, state)
    p.poly([(CX - 18, 262), (CX + 18, 262), (CX, 290)], INK, 0)
    for side in (-1, 1):                                               # little hands round a candle
        shaded_limb(p, [(CX + side * 96, 370), (CX + side * 70, 440), (CX + side * 24, 430)], 34, light(dusk))
    p.box(CX - 18, 380, CX + 18, 470, 6, WHITE)
    if state != "beaten":
        big = 1.8 if state == "attack" else 1
        p.poly(spline([(CX, 380 - 74 * big), (CX + 22 * big, 352), (CX, 382), (CX - 22 * big, 352)]), (110, 240, 210), 6)
    return p.done()


def gongzo(state):
    """A wrestler whose whole body is a giant gong."""
    p, bronze, skin = Pen(), (226, 172, 60), (232, 120, 84)
    up = {"attack": -190, "hurt": 20, "beaten": 60}.get(state, -40)
    for side in (-1, 1):
        shaded_limb(p, [(CX + side * 190, 340), (CX + side * 340, 380), (CX + side * 350, 290 + up)], 104, skin)
        p.path([(CX + side * 310, 262 + up), (CX + side * 392, 262 + up)], 30, (60, 60, 120))
        p.oval(CX + side * 350, 210 + up * .9, 74, 66, (190, 50, 70))   # padded mallet fists
        p.stroke([(CX + side * 330, 170 + up * .9), (CX + side * 352, 162 + up * .9), (CX + side * 384, 176 + up * .9)], 12, light(RED))
    for x in (-90, 90):
        p.path([(CX + x, 60), (CX + x * .7, 160)], 22, (120, 50, 60))
    p.poly(spline([(CX - 26, 120), (CX - 34, 70), (CX - 10, 34), (CX + 44, 22), (CX + 26, 62), (CX + 28, 120)]), (60, 60, 120))
    disc = ring(CX, 340, 246, 232, 60)
    p.poly(disc, bronze)
    p.cel(lambda q: q.poly(disc, WHITE, 0), shadow(bronze), -28, -20)
    for r, w in ((206, 12), (186, 6)):
        p.path(ring(CX, 340, r, r * .94, 60) + [ring(CX, 340, r, r * .94, 60)[0]], w, mix(bronze, INK, .3))
    for a in range(0, 360, 24):
        x, y = polar(0, 0, 1, a)
        p.oval(CX + x * 226, 340 + y * 212, 8, 8, light(bronze), 3)
    p.stroke(spline([(280, 320), (300, 240), (360, 190)], False), 18, (255, 240, 180))
    eyes(p, 290, 78, 48, (60, 110, 220), bronze, state)
    if state == "beaten":
        p.path(spline([(CX - 70, 440), (CX - 30, 415), (CX, 440), (CX + 30, 415), (CX + 70, 440)], False), 12)
        p.path([(CX + 40, 130), (CX + 80, 190), (CX + 50, 230), (CX + 110, 280)], 9)                   # cracked
    else:
        teeth(p, 380, 104, 96 if state == "attack" else 66, 8, (120, 30, 50))
    for side in (-1, 1):                                               # curly brass moustache
        p.path(spline([(CX + side * 8, 362), (CX + side * 70, 350), (CX + side * 130, 372), (CX + side * 150, 336), (CX + side * 122, 330)],
                      False), 18)
    return p.done()


def marlina(state):
    """A marlin duelist: her own bill is one sword, and she carries another."""
    p, sea, coat = Pen(), (56, 120, 190), (46, 40, 92)
    silver, coral = (226, 236, 246), (255, 130, 120)
    raise_ = {"attack": -110, "hurt": 40, "beaten": 130}.get(state, 0)
    sail = [(CX - 40, 260), (CX - 90, 70), (CX - 30, 110), (CX, 4), (CX + 40, 90), (CX + 110, 30), (CX + 110, 140), (CX + 190, 130), (CX + 110, 290)]
    p.poly(sail, coral)
    for x, y in (sail[1], sail[3], sail[5], sail[7]):
        p.path([(CX + 30, 250), (x, y)], 6, shadow(coral))
    cape = spline([(CX - 120, 360), (CX - 260, 470), (CX - 290, 600), (CX + 290, 600), (CX + 260, 470), (CX + 120, 360)])
    p.poly(cape, coral)
    p.poly([(CX - 130, 370), (CX + 130, 370), (CX + 170, 600), (CX - 170, 600)], coat)
    p.poly([(CX - 34, 370), (CX + 34, 370), (CX + 24, 600), (CX - 24, 600)], silver)
    for y in (440, 490, 540):
        for side in (-1, 1):
            p.oval(CX + side * 62, y, 11, 11, YELLOW, 4)
    hand = CX + 270, 400 + raise_
    p.poly([(hand[0] - 8, hand[1] - 30), (hand[0] + 90, hand[1] - 330), (hand[0] + 14, hand[1] - 26)], silver, 6)      # her sword
    shaded_limb(p, [(CX + 130, 410), (CX + 220, 480), hand], 54, coat)
    p.oval(*hand, 34, 30, silver)
    p.path(ring(hand[0], hand[1] - 24, 46, 16, 24), 9, YELLOW)
    shaded_limb(p, [(CX - 130, 410), (CX - 230, 480), (CX - 180, 540)], 54, coat)
    for side in (-1, 1):
        p.oval(CX + side * 140, 388, 56, 32, YELLOW)
        for f in (-32, -10, 12, 34):
            p.path([(CX + side * 140 + f, 404), (CX + side * 140 + f, 436)], 8, YELLOW)
    head = spline([(CX - 120, 250), (CX - 90, 160), (CX, 126), (CX + 90, 160), (CX + 120, 250), (CX + 70, 350), (CX, 384), (CX - 70, 350)])
    p.poly(head, sea)
    p.inside(lambda q: q.poly(head, WHITE, 0), lambda q: q.oval(CX, 400, 130, 112, silver, 0))
    p.cel(lambda q: q.poly(head, WHITE, 0), shadow(sea), -18, -6)
    p.path(head + [head[0]], 7)
    for side in (-1, 1):
        for i in range(3):
            p.stroke([(CX + side * (100 - i * 6), 290 + i * 18), (CX + side * (84 - i * 6), 296 + i * 18), (CX + side * (72 - i * 6), 290 + i * 18)], 7)
    eyes(p, 240, 60, 38, (255, 190, 40), sea, state)
    p.poly([(CX - 26, 296), (CX + 26, 296), (CX - 190, 560 + raise_ * .4)], silver)                       # the bill
    p.stroke([(CX, 306), (CX - 80, 410 + raise_ * .15), (CX - 160, 520 + raise_ * .35)], 8, light(sea))
    if state == "attack":
        p.twinkle(hand[0] + 90, hand[1] - 330, 46)
        p.twinkle(CX - 190, 560 + raise_ * .4, 34)
    return p.done()


# ---- arenas: 1080 x 800, behind the boss ------------------------------------------------------------------
def teahouse(d, rng):
    for i in range(5):                                                 # volcano windows between dark beams
        x = 20 + i * 212
        d.rounded_rectangle([x, 330, x + 190, 800], 95, fill=(120, 30, 34))
        d.polygon([(x + 10, 800), (x + 80, 560), (x + 112, 560), (x + 180, 800)], fill=(60, 20, 36))
        d.polygon([(x + 80, 560), (x + 112, 560), (x + 124, 700), (x + 100, 660), (x + 84, 760)], fill=(255, 140, 40))
    for x in (0, 212, 424, 636, 848, 1060):
        d.rectangle([x - 12, 300, x + 18, 800], fill=(44, 16, 28))
    d.rectangle([0, 300, 1080, 334], fill=(44, 16, 28))
    for x in (120, 960):
        d.line([(x, 334), (x, 400)], fill=(20, 8, 16), width=6)
        d.ellipse([x - 44, 396, x + 44, 480], fill=(255, 170, 60))
    for _ in range(60):
        x, y, r = rng.randrange(1080), rng.randrange(800), rng.randrange(2, 6)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 160, 60))


def library(d, rng):
    for shelf in range(5):
        y, x = 250 + shelf * 122, -10
        while x < 1080:
            w, h = rng.randrange(18, 40), rng.randrange(66, 104)
            c = rng.choice([(66, 50, 110), (44, 70, 110), (90, 50, 96), (40, 90, 100), (110, 84, 70)])
            d.rectangle([x, y + 110 - h, x + w - 3, y + 110], fill=c)
            d.rectangle([x, y + 126 - h, x + w - 3, y + 131 - h], fill=(200, 180, 130))
            x += w
        d.rectangle([0, y + 110, 1080, y + 122], fill=(34, 24, 50))
    d.ellipse([380, 60, 700, 380], fill=(220, 236, 226))
    d.ellipse([440, 40, 730, 330], fill=(60, 52, 110))
    for x in (90, 210, 870, 990):
        d.rectangle([x - 10, 560, x + 10, 640], fill=(240, 236, 220))
        d.ellipse([x - 12, 520, x + 12, 566], fill=(110, 240, 210))


def arena(d, rng):
    for i in range(9):
        x, y = i * 135, 250 + (i % 3) * 34
        d.ellipse([x - 130, y - 90, x + 130, y + 90], fill=(66, 62, 120))
    for x in (170, 900):
        d.polygon([(x, 300), (x - 60, 440), (x - 14, 440), (x - 70, 590), (x + 50, 410), (x + 6, 410), (x + 50, 300)], fill=(255, 226, 110))
    for row in range(5):                                               # a crowd of little round heads
        for i in range(24):
            x, y = i * 48 + (row % 2) * 24, 600 + row * 44
            c = 40 + row * 12
            d.ellipse([x - 25, y - 25, x + 25, y + 25], fill=(c, c - 8, c + 50))
    for i in range(8):
        x = 66 + i * 136
        d.polygon([(x - 34, 330), (x + 34, 330), (x, 420)], fill=((226, 80, 80), (240, 180, 60))[i % 2])
    d.line([(0, 330), (1080, 330)], fill=(240, 220, 170), width=6)


def palace(d, rng):
    for i in range(6):
        x = i * 216
        d.rectangle([x - 34, 300, x + 34, 800], fill=(90, 180, 200))
        for q in (-18, 2, 20):
            d.line([(x + q, 330), (x + q, 800)], fill=(60, 140, 175), width=5)
        d.rounded_rectangle([x - 54, 280, x + 54, 330], 16, fill=(140, 214, 220))
    for x in (110, 330, 760, 980):
        for _ in range(7):
            a, h = rng.uniform(-60, 60), rng.randrange(80, 200)
            d.line([(x, 800), (x + a * .5, 800 - h * .6), (x + a, 800 - h)], fill=(250, 120, 130), width=18, joint="curve")
            d.ellipse([x + a - 13, 787 - h, x + a + 13, 813 - h], fill=(255, 160, 150))
    for _ in range(40):
        x, y, r = rng.randrange(1080), rng.randrange(220, 800), rng.randrange(5, 20)
        d.ellipse([x - r, y - r, x + r, y + r], outline=(200, 240, 250), width=3)


# ---- body moves: what the viewer does ---------------------------------------------------------------------
def shoulders(press):
    """You from behind, in a hoodie."""
    p, hood = Pen(), (120, 96, 200)
    l, r = 236 - 84 * press[0], 236 - 84 * press[1]
    body = spline([(130, 460), (128, l + 60), (190, l), (330, lerp(l, 230, .6)), (450, 220), (570, lerp(r, 230, .6)), (710, r), (772, r + 60),
                   (770, 460), (450, 480)])
    p.poly(body, hood)
    p.cel(lambda q: q.poly(body, WHITE, 0), shadow(hood), -20, -8)
    for x in (250, 650):
        p.stroke([(x, 300), (x + (450 - x) * .06, 370), (x, 450)], 10)
    p.oval(450, 146, 106, 116, light(hood))
    p.cel(lambda q: q.oval(450, 146, 106, 116, WHITE, 0), hood, -16, -14)
    p.path(spline([(360, 222), (450, 268), (540, 222)], False), 12)
    p.star(450, 356, 52, YELLOW, 7)
    for (side, cx, col), k, y in zip(SIDES, press, (l, r)):
        p.poly(spline([(cx - 66, y + 46), (cx - 50, y - 8), (cx, y - 26), (cx + 50, y - 8), (cx + 66, y + 46), (cx, y + 64)]), col)
        if k > .8:
            p.bang(cx, y + 20, 92, 140, (228, 256, 284, 312), col, 13)
    return p.done()


def winks(press):
    p, skin, band = Pen(), (240, 196, 160), (250, 120, 70)
    p.box(100, 40, 800, 470, 190, skin)
    p.cel(lambda q: q.box(100, 40, 800, 470, 190, WHITE, 0), shadow(skin), -22, -16)
    p.inside(lambda q: q.box(100, 40, 800, 470, 190, WHITE, 0), lambda q: q.box(60, 0, 840, 112, 0, band))
    hard = min(press) > .75
    for (side, _, col), k in zip(SIDES, press):
        x = CX + side * 180
        blush(p, x + side * 40, 366, 50, skin)
        if k < .8:
            anime_eye(p, x, 244, 104, 92, col, k / .8, side)
        else:
            shut_eye(p, x, 256, 100, side, hard)
            p.bang(x, 250, 130, 176, (200, 180, 160) if side < 0 else (-20, 0, 20), col, 13)
        p.stroke(spline([(x - 84, 138 + 14 * k), (x, 120 + 22 * k), (x + 84, 138 + 14 * k)], False), 22, shadow(band))
    p.stroke([(CX - 6, 300), (CX + 10, 314), (CX - 4, 324)], 9, mix(skin, INK, .6))
    p.path(spline([(CX - 60, 372), (CX, 402), (CX + 60, 372)], False), 12)
    return p.done()


def arena_picture(paint, sky, seed):
    im = Image.new("RGB", (1, 800))
    im.putdata([mix(sky[0], sky[1], y / 800) for y in range(800)])
    im = im.resize((1080, 800))
    paint(ImageDraw.Draw(im), random.Random(seed))
    return im
