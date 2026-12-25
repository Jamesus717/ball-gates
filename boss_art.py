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


def glare(p, y, gap, rx, iris, skin, brow, state):
    """Anime villain eyes: big and glossy, half shut under angry brows."""
    for side in (-1, 1):
        x = CX + side * gap
        if state == "beaten":
            for a in (-1, 1):
                p.path([(x - rx * .6, y - a * rx * .6), (x + rx * .6, y + a * rx * .6)], 11)
        elif state == "hurt":
            shut_eye(p, x, y, rx * .9, side, True)
        else:
            anime_eye(p, x, y, rx, rx * 1.12, (255, 80, 60) if state == "attack" else iris, .06 if state == "attack" else .24, side)
        low = {"hurt": 6, "beaten": -16}.get(state, 16)                # inner end dips when angry, lifts when beaten
        p.stroke([(x - side * rx * .95, y - rx * 1.2 + low), (x, y - rx * 1.32), (x + side * rx * 1.15, y - rx * 1.5 - low * .6)], 17, brow)
        blush(p, x + side * rx * .5, y + rx * 1.35, rx * .42, skin)


def smirk(p, y, state, skin):
    if state == "attack":
        jaws = spline([(CX - 50, y - 8), (CX, y + 2), (CX + 50, y - 14), (CX + 30, y + 34), (CX, y + 42), (CX - 30, y + 34)])
        p.poly(jaws, (140, 30, 60), 6)
        for side in (-1, 1):
            p.poly([(CX + side * 38, y - 4), (CX + side * 18, y), (CX + side * 27, y + 20)], WHITE, 3)
    elif state in ("hurt", "beaten"):
        p.path(spline([(CX - 36, y + 12), (CX - 12, y), (CX + 12, y + 12), (CX + 36, y)], False), 8)
    else:
        p.stroke(spline([(CX - 44, y + 4), (CX - 4, y + 12), (CX + 46, y - 14)], False), 11)
        p.poly([(CX + 14, y + 8), (CX + 32, y), (CX + 26, y + 22)], WHITE, 3)
    p.stroke([(CX - 3, y - 42), (CX + 6, y - 34), (CX - 2, y - 28)], 6, mix(skin, INK, .6))


def jaw_of(y):
    return spline([(CX - 118, y - 70), (CX - 116, y + 20), (CX - 84, y + 92), (CX, y + 142), (CX + 84, y + 92), (CX + 116, y + 20),
                   (CX + 118, y - 70), (CX + 70, y - 126), (CX, y - 142), (CX - 70, y - 126)])


def head(p, y, skin, fringe):
    """The face, with the fringe's shadow on the forehead. Eyes go on next, then hair_front()."""
    jaw = jaw_of(y)
    p.poly(jaw, skin)
    p.cel(lambda q: q.poly(jaw, WHITE, 0), shadow(skin), -16, -10)
    p.inside(lambda q: q.poly(jaw, WHITE, 0), lambda q: q.poly([(x, v + 16) for x, v in fringe], shadow(skin), 0))
    p.path(jaw + [jaw[0]], 7)


def hair_front(p, fringe, hair, shine_y):
    """The fringe, with a zigzag band of shine."""
    shape = lambda q: q.poly(fringe, WHITE, 0)
    p.poly(fringe, hair)
    p.cel(shape, shadow(hair), 0, -16)
    band = [(x, shine_y + ((x - CX) / 26) ** 2 + (12 if i % 2 else -6)) for i, x in enumerate(range(CX - 130, CX + 131, 20))]
    p.inside(shape, lambda q: q.poly(band + [(x, y - 18) for x, y in reversed(band)], light(hair), 0))
    p.path(list(fringe) + [fringe[0]], 7)


def bolt(p, x, y, size, lean=0, col=YELLOW, line=6):
    pts = ((.1, -1), (-.45, .12), (-.06, .08), (-.3, 1), (.46, -.2), (.08, -.16), (.42, -1))
    p.poly([(x + size * (a - lean * b), y + size * b) for a, b in pts], col, line)


def nimbra(state):
    """The storm conductor: cloud hair, a long coat, and an orchestra of lightning."""
    p, cloud, skin, coat = Pen(), (206, 214, 248), (246, 206, 178), (52, 44, 116)
    gold, lining = (255, 206, 70), (112, 78, 200)
    up = {"attack": -150, "hurt": 30, "beaten": 120}.get(state, -30)
    puffs = [(-196, 250, 66), (-226, 170, 74), (-176, 112, 78), (-92, 88, 76), (4, 84, 78), (100, 90, 76), (184, 118, 76), (226, 184, 72),
             (190, 262, 64)]
    for x, y, r in puffs:                                              # her hair is a thundercloud
        p.oval(CX + x, y + 12, r + 8, r + 4, shadow(cloud))
    for x, y, r in puffs:
        p.oval(CX + x - 6, y + 2, r - 12, r - 14, cloud, 0)
    if state != "beaten":
        for side in (-1, 1):
            bolt(p, CX + side * 262, 300 if state == "attack" else 286, 74 if state == "attack" else 50, side * .2)
    for side in (-1, 1):                                               # coat tails, blown open
        tail = spline([(CX + side * 90, 400), (CX + side * 230, 452), (CX + side * 318, 600), (CX + side * 60, 600)])
        p.poly(tail, lining)
    chest = [(CX - 132, 418), (CX - 52, 384), (CX + 52, 384), (CX + 132, 418), (CX + 150, 600), (CX - 150, 600)]
    p.poly(chest, coat)
    p.cel(lambda q: q.poly(chest, WHITE, 0), shadow(coat), -24, 0)
    p.poly([(CX - 40, 386), (CX + 40, 386), (CX, 500)], WHITE, 6)
    p.poly([(CX - 40, 408), (CX, 426), (CX - 40, 450)], gold, 5)       # bow tie
    p.poly([(CX + 40, 408), (CX, 426), (CX + 40, 450)], gold, 5)
    p.oval(CX, 428, 13, 13, gold, 5)
    for y in (520, 564):
        for side in (-1, 1):
            p.oval(CX + side * 46, y, 12, 12, gold, 4)
    for side in (-1, 1):                                               # both arms conduct
        lift = up if side > 0 else up * .55 + 40
        elbow, hand = (CX + side * 236, 470 + lift * .25), (CX + side * 306, 390 + lift)
        shaded_limb(p, [(CX + side * 120, 440), elbow, hand], 62, coat)
        p.path([(hand[0] - 30, hand[1] + 14), (hand[0] + 30, hand[1] + 14)], 30)
        p.path([(hand[0] - 28, hand[1] + 14), (hand[0] + 28, hand[1] + 14)], 17, gold)
        if side > 0:                                                   # the baton
            p.path([(hand[0] - 8, hand[1] - 6), (hand[0] + 50, hand[1] - 150)], 15)
            p.path([(hand[0] - 8, hand[1] - 6), (hand[0] + 50, hand[1] - 150)], 5, WHITE)
            if state != "beaten":
                p.twinkle(hand[0] + 50, hand[1] - 150, 46 if state == "attack" else 30, gold)
        p.oval(hand[0], hand[1] - 18, 32, 30, WHITE)
        for f in (-13, 2, 17):
            p.path([(hand[0] + f, hand[1] - 26), (hand[0] + f, hand[1] - 10)], 5)
    p.poly([(CX - 100, 414), (CX - 128, 322), (CX - 40, 390)], coat)     # high collar
    p.poly([(CX + 100, 414), (CX + 128, 322), (CX + 40, 390)], coat)
    fringe = spline([(CX - 134, 262), (CX - 146, 170), (CX - 96, 96), (CX, 76), (CX + 96, 96), (CX + 146, 170), (CX + 134, 262),
                     (CX + 104, 196), (CX + 64, 172), (CX + 30, 206), (CX - 12, 168), (CX - 52, 202), (CX - 96, 178), (CX - 112, 212)])
    head(p, 246, skin, fringe)
    glare(p, 262, 56, 42, (150, 90, 255), skin, mix(cloud, INK, .6), state)
    smirk(p, 344, state, skin)
    hair_front(p, fringe, cloud, 112)
    bolt(p, CX + 92, 134, 44, .1, gold, 5)                             # hair clip
    return p.done()


def brushido(state):
    """An ink swordsman. The sword is a brush, and it is taller than he is."""
    p, hair, skin, robe = Pen(), (54, 50, 84), (238, 190, 150), (232, 226, 214)
    red, wood, ink = (214, 58, 62), (176, 112, 66), (36, 32, 62)
    swing = {"attack": 1, "hurt": -.25, "beaten": -.6}.get(state, 0)
    tail = [(CX + 10, 96), (CX + 90, 20), (CX + 210, 14), (CX + 170, 52), (CX + 292, 78), (CX + 206, 104), (CX + 280, 176),
            (CX + 170, 152), (CX + 90, 170)]
    p.poly(tail, hair)                                                 # ponytail, flying
    p.cel(lambda q: q.poly(tail, WHITE, 0), shadow(hair), -6, -18)
    scarf = spline([(CX - 70, 398), (CX - 220, 372 - 20 * swing), (CX - 330, 420 - 60 * swing), (CX - 428, 372 - 60 * swing), (CX - 396, 452 - 50 * swing),
                    (CX - 300, 486 - 30 * swing), (CX - 180, 440)])
    p.poly(scarf, red)
    p.cel(lambda q: q.poly(scarf, WHITE, 0), shadow(red), 0, -16)
    p.path(scarf + [scarf[0]], 7)
    body = [(CX - 142, 424), (CX - 50, 392), (CX + 50, 392), (CX + 142, 424), (CX + 172, 600), (CX - 172, 600)]
    p.poly(body, robe)
    p.cel(lambda q: q.poly(body, WHITE, 0), shadow(robe), -24, 0)
    p.inside(lambda q: q.poly(body, WHITE, 0), lambda q: [q.oval(CX + x, y, r, r * .8, ink, 0) for x, y, r in
             ((-120, 590, 62), (-70, 560, 24), (128, 520, 20), (150, 580, 44), (96, 570, 13), (-140, 500, 12))])   # ink splashes
    p.poly([(CX - 50, 392), (CX + 6, 500), (CX + 50, 392)], shadow(skin), 6)
    p.path([(CX + 62, 398), (CX - 34, 560)], 20)
    p.path([(CX + 62, 398), (CX - 34, 560)], 8, red)
    p.box(CX - 176, 556, CX + 176, 620, 6, ink)
    # the brush: held across him, swung overhead when he attacks
    ang = -34 - 34 * swing
    mid = (CX + 150, 452 - 70 * max(0, swing) + 60 * max(0, -swing))
    at = lambda r, off=0: (mid[0] + r * math.cos(math.radians(ang)) - off * math.sin(math.radians(ang)),
                           mid[1] + r * math.sin(math.radians(ang)) + off * math.cos(math.radians(ang)))
    p.path([at(-330), at(150)], 34)
    p.path([at(-330), at(150)], 20, wood)
    p.path([at(-320, -4), at(140, -4)], 5, light(wood))
    p.path([at(110), at(156)], 46)
    p.path([at(112), at(154)], 32, YELLOW)
    tip = spline([at(150, -22), at(196, -42), at(250, -26), at(316, 6), at(250, 30), at(196, 42), at(150, 22)])
    p.poly(tip, WHITE)
    p.inside(lambda q: q.poly(tip, WHITE, 0), lambda q: q.poly([at(214, -60), at(230, -14), at(212, 10), at(232, 60), at(340, 60), at(340, -60)], ink, 0))
    p.path(tip + [tip[0]], 7)
    if state == "attack":
        for r, off, size in ((348, -34, 17), (372, 16, 24), (340, 58, 13), (300, -72, 11)):
            p.oval(*at(r, off), size, size, ink, 0)
    for side, grip in ((-1, -190), (1, 30)):
        hand = at(grip)
        shaded_limb(p, [(CX + side * 126, 446), (CX + side * (170 if side < 0 else 220), 520 - 40 * max(0, swing)), hand], 66, robe)
        p.oval(*hand, 34, 32, skin)
        for f in (-12, 3, 17):
            p.path([(hand[0] + f, hand[1] - 10), (hand[0] + f, hand[1] + 8)], 5)
    y = 236
    for side in (-1, 1):
        p.oval(CX + side * 122, y + 22, 24, 36, skin)
    fringe = [(CX - 126, 288), (CX - 150, 190), (CX - 116, 106), (CX - 40, 66), (CX + 50, 66), (CX + 120, 108), (CX + 150, 190), (CX + 126, 288),
              (CX + 108, 204), (CX + 84, 232), (CX + 58, 160), (CX + 14, 226), (CX - 8, 154), (CX - 56, 222), (CX - 72, 162), (CX - 100, 232),
              (CX - 110, 206)]
    head(p, y, skin, fringe)
    glare(p, 246, 56, 41, (240, 170, 40), skin, hair, state)
    p.inside(lambda q: q.poly(jaw_of(y), WHITE, 0), lambda q: q.poly(
        [(CX - 130, 296), (CX - 60, 284), (CX - 10, 304), (CX + 40, 290), (CX + 130, 300), (CX + 100, 400), (CX - 100, 400)], red, 0))  # scarf over mouth
    p.path(spline([(CX - 114, 296), (CX - 60, 286), (CX - 10, 304), (CX + 40, 292), (CX + 114, 298)], False), 7)
    for a, b in (((CX - 70, 320), (CX - 20, 344)), ((CX + 78, 318), (CX + 26, 348))):
        p.stroke([a, ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2 + 6), b], 8, shadow(red))
    wrap = spline([(CX - 124, 366), (CX, 398), (CX + 124, 366), (CX + 140, 412), (CX, 446), (CX - 140, 412)])
    p.poly(wrap, red)
    p.cel(lambda q: q.poly(wrap, WHITE, 0), shadow(red), 0, -14)
    p.path(wrap + [wrap[0]], 7)
    hair_front(p, fringe, hair, 104)
    p.path([(CX - 14, 72), (CX + 48, 72)], 30)
    p.path([(CX - 14, 72), (CX + 48, 72)], 16, red)                    # hair tie
    return p.done()


def kitsura(state):
    """A fox spirit with a fan and a temper. Her tails give away her mood."""
    p, hair, skin, robe = Pen(), (250, 168, 84), (252, 218, 190), (30, 120, 130)
    cream, sash, fire = (255, 244, 224), (206, 48, 84), (110, 236, 226)
    lift = {"attack": 1, "hurt": -.3, "beaten": -.8}.get(state, 0)
    for a in (-62, 62, -34, 34):                                       # four tails, fanned out; they droop when she loses
        a = a * (1.12 + .28 * max(0, -lift))
        far, up = 330 + 30 * max(0, lift), math.radians(a)
        at = lambda r, off: (CX + r * math.sin(up) + off * math.cos(up), 470 - r * math.cos(up) + off * math.sin(up))
        tail = spline([at(40, -26), at(far * .55, -66), at(far * .88, -52), at(far + 62, 10), at(far * .88, 52), at(far * .55, 62), at(40, 26)])
        p.poly(tail, hair)
        p.cel(lambda q: q.poly(tail, WHITE, 0), shadow(hair), -14, -12)
        p.inside(lambda q: q.poly(tail, WHITE, 0), lambda q: q.poly(
            [at(far * .74, -90), at(far * .84, -34), at(far * .74, 0), at(far * .84, 36), at(far * .74, 90), at(far + 120, 90), at(far + 120, -90)], cream, 0))
        p.path(tail + [tail[0]], 7)
    body = [(CX - 126, 424), (CX - 46, 390), (CX + 46, 390), (CX + 126, 424), (CX + 156, 600), (CX - 156, 600)]
    p.poly(body, robe)
    p.cel(lambda q: q.poly(body, WHITE, 0), shadow(robe), -24, 0)
    p.poly([(CX - 46, 390), (CX, 486), (CX + 46, 390)], shadow(skin), 6)
    p.path([(CX + 58, 396), (CX - 30, 546)], 24)
    p.path([(CX + 58, 396), (CX - 30, 546)], 12, cream)
    p.path([(CX - 58, 396), (CX - 6, 486)], 24)
    p.path([(CX - 58, 396), (CX - 6, 486)], 12, cream)
    p.box(CX - 158, 534, CX + 158, 620, 6, sash)
    p.box(CX - 158, 560, CX + 158, 576, 4, YELLOW, 4)
    for side in (-1, 1):                                               # wide sleeves
        hand = (CX + side * (250 if side > 0 else 214), (410 if side > 0 else 500) - 90 * lift)
        cuff = [(CX + side * 104, 432), (hand[0] - side * 6, hand[1] - 26), (hand[0] + side * 22, hand[1] + 40), (hand[0] - side * 14, hand[1] + 124),
                (CX + side * 118, 520)]
        if side > 0:                                                   # the fan, behind her hand
            ribs = [(hand[0] + 190 * math.cos(math.radians(a)), hand[1] - 20 + 190 * math.sin(math.radians(a))) for a in range(-128, 13, 20)]
            p.poly([(hand[0], hand[1] - 16)] + ribs, sash)
            inner = [(hand[0] + (x - hand[0]) * .62, hand[1] - 20 + (y - hand[1] + 20) * .62) for x, y in ribs]
            p.poly([(hand[0], hand[1] - 16)] + inner, cream, 5)
            for x, y in ribs:
                p.path([(hand[0], hand[1] - 16), (x, y)], 5)
            p.oval(hand[0] + 90, hand[1] - 118, 26, 26, YELLOW, 5)
        p.poly(cuff, robe)
        p.cel(lambda q: q.poly(cuff, WHITE, 0), shadow(robe), -10, -16)
        p.path([cuff[2], cuff[3]], 22)
        p.path([cuff[2], cuff[3]], 10, cream)
        p.oval(hand[0], hand[1], 31, 30, skin)
        for f in (-12, 2, 16):
            p.path([(hand[0] + f, hand[1] - 9), (hand[0] + f, hand[1] + 8)], 5)
        if side < 0 and state != "beaten":                             # foxfire over the other hand
            r = 58 if state == "attack" else 40
            flame = lambda k: spline([(hand[0] - r * .7 * k, hand[1] - 62), (hand[0] - r * .5 * k, hand[1] - 62 - r * k), (hand[0] + r * .1, hand[1] - 62 - r * 2 * k),
                                      (hand[0] + r * .6 * k, hand[1] - 62 - r * .8 * k), (hand[0] + r * .6 * k, hand[1] - 54), (hand[0], hand[1] - 40)])
            p.poly(flame(1), fire)
            p.poly(flame(.5), WHITE, 0)
    y = 246
    for side in (-1, 1):                                               # long side locks and fox ears
        lock = spline([(CX + side * 104, 170), (CX + side * 158, 270), (CX + side * 150, 400), (CX + side * 178, 486), (CX + side * 112, 440), (CX + side * 92, 330)])
        p.poly(lock, hair)
        p.cel(lambda q: q.poly(lock, WHITE, 0), shadow(hair), -12, 0)
        p.path(lock + [lock[0]], 7)
        tip = (CX + side * (162 if lift >= 0 else 226), 0 if lift >= 0 else 66)      # ears fold when hurt
        p.poly([(CX + side * 34, 96), tip, (CX + side * 148, 178)], hair)
        p.poly([(CX + side * 70, 104), (tip[0] - side * 14, tip[1] + 34), (CX + side * 130, 158)], (255, 206, 196), 5)
    fringe = spline([(CX - 132, 292), (CX - 148, 184), (CX - 104, 100), (CX, 72), (CX + 104, 100), (CX + 148, 184), (CX + 132, 292), (CX + 112, 216),
                     (CX + 74, 190), (CX + 34, 212), (CX, 186), (CX - 34, 212), (CX - 74, 190), (CX - 112, 216)])
    head(p, y, skin, fringe)
    glare(p, 268, 56, 42, (30, 180, 160), skin, shadow(hair), state)
    if state not in ("hurt", "beaten"):
        for side in (-1, 1):                                           # red eye paint
            p.stroke(spline([(CX + side * 92, 262), (CX + side * 108, 246), (CX + side * 112, 226)], False), 9, sash)
    smirk(p, 348, state, skin)
    for side in (-1, 1):                                               # whisker marks
        for dy in (0, 18):
            p.stroke([(CX + side * 84, 326 + dy), (CX + side * 106, 320 + dy * 1.2)], 6, mix(skin, sash, .6))
    hair_front(p, fringe, hair, 112)
    p.poly(spline([(CX, 116), (CX + 16, 142), (CX, 166), (CX - 16, 142)]), sash, 5)              # forehead gem
    return p.done()


def hexa(state):
    """A little demon DJ. The decks are the biggest thing about her."""
    p, hair, skin, coat = Pen(), (240, 84, 170), (250, 212, 196), (44, 38, 72)
    neon, horn, metal = (90, 240, 230), (92, 60, 130), (70, 66, 100)
    lift = {"attack": 1, "hurt": -.2, "beaten": -.7}.get(state, 0)
    for side in (-1, 1):                                               # twin tails, thrown up by the bass
        tail = [(CX + side * 116, 130), (CX + side * 230, 70 - 46 * lift), (CX + side * 330, 110 - 80 * lift), (CX + side * 372, 230 - 110 * lift),
                (CX + side * 356, 356 - 90 * lift), (CX + side * 318, 262 - 60 * lift), (CX + side * 286, 330 - 60 * lift),
                (CX + side * 250, 230 - 30 * lift), (CX + side * 190, 250), (CX + side * 126, 206)]
        p.poly(tail, hair)
        p.cel(lambda q: q.poly(tail, WHITE, 0), shadow(hair), -10, -20)
        p.inside(lambda q: q.poly(tail, WHITE, 0), lambda q: q.poly(
            [(CX + side * 262, 0), (CX + side * 296, 420), (CX + side * 460, 420), (CX + side * 460, 0)], neon, 0) if state == "attack" else None)
        p.path(tail + [tail[0]], 7)
        p.box(CX + side * 134 - 20, 124, CX + side * 134 + 20, 206, 14, neon)
    body = [(CX - 118, 424), (CX - 44, 390), (CX + 44, 390), (CX + 118, 424), (CX + 140, 600), (CX - 140, 600)]
    p.poly(body, coat)
    p.cel(lambda q: q.poly(body, WHITE, 0), shadow(coat), -22, 0)
    p.poly([(CX - 44, 390), (CX + 44, 390), (CX + 30, 520), (CX - 30, 520)], (250, 246, 255), 6)
    bolt(p, CX, 452, 34, .1, hair, 4)
    for side in (-1, 1):
        p.path([(CX + side * 48, 394), (CX + side * 34, 520)], 16)
        p.path([(CX + side * 48, 394), (CX + side * 34, 520)], 7, neon)
    p.box(CX - 330, 496, CX + 330, 640, 22, metal)                     # the decks
    p.box(CX - 330, 496, CX + 330, 512, 8, light(metal), 4)
    for side in (-1, 1):
        p.oval(CX + side * 214, 552, 100, 36, INK)
        p.oval(CX + side * 214, 552, 76, 26, (58, 52, 84), 4)
        p.oval(CX + side * 214, 552, 34, 13, neon if side < 0 else hair, 4)
    for i, h in enumerate((30, 48, 22, 56, 36)):                       # level lights
        for q in range(int(h * (1.25 if state == "attack" else .4 if state == "beaten" else .9) / 12) + 1):
            p.box(CX - 74 + i * 32, 578 - q * 13, CX - 52 + i * 32, 587 - q * 13, 2, ((60, 220, 130), YELLOW, RED)[min(2, q // 2)], 0)
    for side in (-1, 1):                                               # one hand scratches, the other goes up on the attack
        up = side > 0 and state == "attack"
        hand = (CX + 236, 300) if up else (CX + side * 210, 524)
        elbow = (CX + side * 214, 430) if up else (CX + side * 226, 446)
        shaded_limb(p, [(CX + side * 108, 440), elbow, hand], 56, coat)
        p.path([(hand[0] - 26, hand[1] - 22 + 50 * up), (hand[0] + 26, hand[1] - 22 + 50 * up)], 14, neon)
        if up:                                                         # pointing at you
            p.path([(hand[0] + 4, hand[1] - 8), (hand[0] + 16, hand[1] - 68)], 30)
            p.path([(hand[0] + 4, hand[1] - 8), (hand[0] + 16, hand[1] - 68)], 17, skin)
        p.oval(*hand, 30, 28, skin)
        for f in (-11, 3, 16):
            p.path([(hand[0] + f, hand[1] - 6), (hand[0] + f, hand[1] + 10)], 5)
    fringe = [(CX - 128, 288), (CX - 148, 190), (CX - 112, 106), (CX, 72), (CX + 112, 106), (CX + 148, 190), (CX + 128, 288), (CX + 110, 210),
              (CX + 66, 226), (CX + 52, 176), (CX - 6, 222), (CX - 30, 172), (CX - 74, 224), (CX - 106, 206)]
    head(p, 246, skin, fringe)
    glare(p, 264, 56, 43, (230, 60, 160), skin, shadow(hair), state)
    smirk(p, 346, state, skin)
    hair_front(p, fringe, hair, 114)
    p.path(spline([(CX - 146, 230), (CX - 128, 104), (CX, 54), (CX + 128, 104), (CX + 146, 230)], False), 30)      # headphones
    p.path(spline([(CX - 146, 230), (CX - 128, 104), (CX, 54), (CX + 128, 104), (CX + 146, 230)], False), 16, metal)
    for side in (-1, 1):
        p.box(CX + side * 150 - 30, 206, CX + side * 150 + 30, 314, 24, metal)
        p.box(CX + side * 156 - 15, 226, CX + side * 156 + 15, 294, 12, neon, 5)
    for side in (-1, 1):                                               # horns
        spike = spline([(CX + side * 40, 74), (CX + side * 58, 30), (CX + side * 116, 4), (CX + side * 130, 10), (CX + side * 116, 50), (CX + side * 112, 100), (CX + side * 76, 88)])
        p.poly(spike, horn)
        p.cel(lambda q: q.poly(spike, WHITE, 0), shadow(horn), -8, -4)
        p.path(spike + [spike[0]], 7)
        p.path([(CX + side * 66, 54), (CX + side * 104, 66)], 5)
        p.path([(CX + side * 82, 30), (CX + side * 114, 40)], 5)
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


def storm(d, rng):
    """A bandstand above the clouds."""
    for x, y, lean in ((150, 200, 1), (905, 180, -1)):
        pts = [(x, y)]
        for i in range(7):
            pts.append((pts[-1][0] + lean * rng.randrange(-44, 58), pts[-1][1] + rng.randrange(44, 74)))
        d.line(pts, fill=(150, 130, 240), width=22, joint="curve")
        d.line(pts, fill=(255, 246, 190), width=9, joint="curve")
    for row, c in enumerate(((58, 56, 116), (78, 78, 146), (108, 108, 180))):
        for i in range(10):
            x, y, r = i * 126 + row * 44 - 40, 640 + row * 66 + rng.randrange(-26, 26), rng.randrange(84, 128)
            d.ellipse([x - r, y - r * .7, x + r, y + r * .7], fill=c)
    for i in range(4):                                                 # music stands with glowing scores
        for side in (-1, 1):
            x, y = 540 + side * (250 + i * 74), 700 - i * 34
            d.line([(x, y), (x, 800)], fill=(30, 26, 60), width=8)
            d.polygon([(x - 34, y - 40), (x + 34, y - 40), (x + 28, y + 8), (x - 28, y + 8)], fill=(255, 214, 110))
            for q in (-26, -14):
                d.line([(x - 22, y + q), (x + 22, y + q)], fill=(120, 80, 90), width=4)
    for _ in range(90):
        x, y = rng.randrange(1080), rng.randrange(800)
        d.line([(x, y), (x - 8, y + 30)], fill=(130, 140, 210), width=3)


def scroll(d, rng):
    """An ink painting: red sun, brush mountains, bamboo."""
    d.ellipse([330, 250, 750, 670], fill=(206, 62, 56))
    for base, tall, c in ((640, 230, (176, 160, 158)), (720, 200, (128, 114, 128)), (800, 170, (80, 72, 98))):
        x, pts = -40, [(-40, 820)]
        while x < 1140:
            pts.append((x, base - rng.randrange(tall // 3, tall)))
            x += rng.randrange(60, 120)
            pts.append((x, base - rng.randrange(0, tall // 4)))
            x += rng.randrange(50, 90)
        d.polygon(pts + [(1160, 820)], fill=c)
    for x in (60, 128, 950, 1024):
        for y in range(230, 800, 92):
            d.rounded_rectangle([x - 14, y, x + 14, y + 86], 8, fill=(52, 48, 74))
        for y in (300, 420, 560):
            for side in (-1, 1):
                d.polygon([(x, y), (x + side * 52, y - 26), (x + side * 96, y + 14), (x + side * 46, y + 4)], fill=(52, 48, 74))
    for _ in range(26):
        x, y, r = rng.randrange(1080), rng.randrange(230, 800), rng.randrange(2, 9)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(52, 48, 74))


def shrine(d, rng):
    """A gate on a hill at night, with paper lanterns and foxfire."""
    d.ellipse([360, 210, 720, 570], fill=(240, 226, 190))
    for base, c in ((610, (34, 58, 92)), (690, (26, 44, 74))):
        d.polygon([(-20, 820)] + [(x, base - rng.randrange(0, 90)) for x in range(-20, 1120, 90)] + [(1100, 820)], fill=c)
    red, dark = (196, 56, 60), (120, 30, 50)
    for x in (150, 870):
        d.polygon([(x + 6, 380), (x + 54, 380), (x + 62, 800), (x - 2, 800)], fill=red)
        d.polygon([(x + 42, 380), (x + 54, 380), (x + 62, 800), (x + 46, 800)], fill=dark)
        d.rectangle([x - 10, 760, x + 70, 800], fill=(40, 30, 50))
    d.polygon([(40, 296), (540, 326), (1040, 296), (1020, 366), (540, 384), (60, 366)], fill=red)
    d.polygon([(30, 276), (540, 306), (1050, 276), (1040, 312), (540, 336), (40, 312)], fill=(50, 32, 54))
    d.rectangle([130, 436, 950, 470], fill=red)
    d.rectangle([130, 462, 950, 474], fill=dark)
    for x, y in ((60, 500), (276, 540), (804, 540), (1020, 500)):
        d.line([(x, y - 80), (x, y)], fill=(30, 20, 40), width=5)
        d.ellipse([x - 62, y - 26, x + 62, y + 98], fill=(130, 70, 80))
        d.ellipse([x - 42, y - 4, x + 42, y + 84], fill=(255, 176, 90))
        for q in (18, 40, 62):
            d.line([(x - 40, y + q), (x + 40, y + q)], fill=(220, 120, 70), width=4)
        d.rectangle([x - 20, y - 12, x + 20, y], fill=(40, 26, 44))
        d.rectangle([x - 20, y + 80, x + 20, y + 92], fill=(40, 26, 44))
    for _ in range(34):
        x, y, r = rng.randrange(1080), rng.randrange(220, 800), rng.randrange(3, 9)
        d.ellipse([x - r, y - r, x + r, y + r], fill=(130, 236, 224))


def club(d, rng):
    """Speaker stacks, spotlights and a wall of level lights."""
    for x, lean, c in ((120, 330, (86, 40, 130)), (400, -190, (36, 86, 140)), (680, 190, (120, 36, 110)), (960, -330, (36, 100, 130))):
        d.polygon([(x - 12, 200), (x + 12, 200), (x + lean + 110, 800), (x + lean - 110, 800)], fill=c)
        d.rounded_rectangle([x - 34, 176, x + 34, 222], 10, fill=(20, 16, 40))
    for i in range(15):
        x, tall = 36 + i * 72, rng.randrange(3, 10)
        for q in range(tall):
            c = ((60, 200, 190), (240, 90, 170), (255, 206, 80))[min(2, q // 4)]
            d.rounded_rectangle([x - 26, 760 - q * 34, x + 26, 784 - q * 34], 6, fill=mix(c, (30, 20, 60), .45))
    for x in (0, 860):
        for y in (330, 566):
            d.rounded_rectangle([x, y, x + 220, y + 224], 18, fill=(24, 20, 46))
            d.rounded_rectangle([x + 8, y + 8, x + 212, y + 216], 14, outline=(90, 230, 224), width=5)
            for r, c in ((88, (60, 54, 96)), (66, (36, 32, 62)), (28, (240, 90, 170))):
                d.ellipse([x + 110 - r, y + 112 - r, x + 110 + r, y + 112 + r], fill=c)
    for _ in range(44):                                                # confetti
        x, y = rng.randrange(1080), rng.randrange(220, 800)
        d.rectangle([x, y, x + 10, y + 16], fill=rng.choice([(255, 206, 80), (90, 240, 230), (240, 90, 170), (240, 240, 255)]))


# ---- body moves: what the viewer does ---------------------------------------------------------------------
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
