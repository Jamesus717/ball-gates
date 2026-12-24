"""Fan-art hosts for the rhythm games, drawn in code with rhythm_art's pen: Bakugo winks, Kaneki taps fingers,
Todo claps, Cha Hae-In stomps in full armour. Same contract as rhythm_art: draw(press, look) -> one RGBA picture.

Keep it that way: clothed, goofy, faces and hands. The clench and bare-feet games stay with the bear and the monsters.
"""
import math

from PIL import Image, ImageChops

from rhythm_art import (BLUE, CX, INK, RED, SIZE, WHITE, YELLOW, Pen, anime_eye, blush, hand, lerp, light, mix, polar, ring,
                        shaded_limb, shadow, shut_eye, spline)

ORANGE = (255, 140, 40)


def spikes(cx, cy, start, stop, step, inner, outers):
    """A fan of hair spikes from one angle to another."""
    out = []
    for i, a in enumerate(range(start, stop + 1, step)):
        out.append(polar(cx, cy, outers[i // 2 % len(outers)] if i % 2 else inner, a))
    return [(x, max(6, y)) for x, y in out]


def head_shape(cx, cy, w, h):
    return spline([(cx + w * x, cy + h * y) for x, y in
                   ((-1, -.35), (-.98, .15), (-.78, .58), (-.38, .9), (0, 1), (.38, .9), (.78, .58), (.98, .15), (1, -.35), (.6, -.9), (0, -1), (-.6, -.9))])


def draw_head(p, jaw, skin):
    p.poly(jaw, skin)
    p.cel(lambda q: q.poly(jaw, WHITE, 0), shadow(skin), -16, -10)
    p.path(jaw + [jaw[0]], 7)


def boom(p, x, y, r, col):
    """A comic explosion."""
    for grow, c, spin in ((1, col, 0), (.72, YELLOW, 9), (.42, WHITE, 0)):
        p.poly([polar(x, y, r * grow * (1 if i % 2 else .58), i * 18 + spin) for i in range(20)], c, 6 if grow == 1 else 0)


def bakugo(press, look):
    hair, skin = look
    p = Pen()
    hard = min(press) > .75
    for side, k, col in ((-1, press[0], RED), (1, press[1], BLUE)):
        if k > .5:
            boom(p, CX + side * 318, 300, 118 * k, col)
    p.poly(spikes(CX, 290, 148, 392, 11, 196, (290, 262, 300, 272)) + [(640, 440), (260, 440)], shadow(hair))
    p.box(396, 440, 504, 640, 20, shadow(skin))
    p.poly([(150, 620), (196, 548), (352, 506), (450, 560), (548, 506), (704, 548), (750, 620)], (38, 38, 46))   # black hero top
    for side in (-1, 1):
        p.limb([(CX + side * 150, 536), (CX - side * 40, 640)], 34, ORANGE, 6)
    p.box(362, 492, 538, 532, 14, (120, 126, 138))
    for x in (400, 450, 500):
        p.path([(x, 502), (x, 522)], 6)
    for side in (-1, 1):
        p.oval(CX + side * 190, 336, 28, 42, skin)
    jaw = head_shape(CX, 322, 188, 188)
    draw_head(p, jaw, skin)
    for side, k in ((-1, press[0]), (1, press[1])):
        x = CX + side * 92
        if k < .8:
            anime_eye(p, x, 330, 64, 50, (226, 40, 44), k / .8, side)
        else:
            shut_eye(p, x, 338, 60, side, hard)
        drop = 12 * k                                                  # furious brows, always
        p.poly([(CX + side * 26, 306 + drop), (CX + side * 34, 284 + drop), (CX + side * 164, 250 + drop), (CX + side * 156, 276 + drop)],
               mix(hair, INK, .45), 5)
    for a in (-10, 10):
        p.stroke([(CX + a, 290), (CX + a * .6, 304), (CX + a, 318)], 6, mix(skin, INK, .55))
    p.stroke([(CX - 4, 378), (CX + 8, 392), (CX - 4, 396)], 6, mix(skin, INK, .6))
    tilt = 12 * (press[1] - press[0])
    grin = [(CX - 84, 424 + tilt), (CX, 432), (CX + 84, 424 - tilt), (CX + 58, 470), (CX, 482), (CX - 58, 470)]
    p.poly(grin, WHITE, 0)
    p.inside(lambda q: q.poly(grin, WHITE, 0), lambda q: [q.path([(CX + x, 416), (CX + x, 490)], 4) for x in range(-60, 61, 24)])
    p.path([(CX - 74, 446 + tilt * .6), (CX + 74, 446 - tilt * .6)], 5)
    p.path(grin + [grin[0]], 7)
    fringe = [(246, 350), (214, 262), (170, 250), (222, 196), (184, 128), (266, 136), (262, 56), (340, 96), (376, 16), (436, 78),
              (496, 10), (536, 84), (624, 36), (632, 124), (716, 118), (680, 194), (734, 246), (686, 262), (654, 350), (630, 262),
              (598, 304), (574, 222), (522, 286), (494, 206), (444, 296), (408, 208), (356, 280), (326, 224), (294, 304), (272, 262)]
    p.inside(lambda q: q.poly(jaw, WHITE, 0), lambda q: q.poly([(x, y + 16) for x, y in fringe], shadow(skin), 0))
    p.poly(fringe, hair)
    p.cel(lambda q: q.poly(fringe, WHITE, 0), shadow(hair), -10, -20)
    p.path(fringe + [fringe[0]], 7)
    for a, b in (((408, 208), (392, 104)), ((494, 206), (500, 96)), ((326, 224), (290, 128)), ((574, 222), (606, 118))):
        p.stroke([a, (lerp(a[0], b[0], .5) - 5, lerp(a[1], b[1], .5)), b], 8)
    p.stroke([(300, 170), (334, 140), (372, 128)], 12, light(hair))
    if hard:
        p.vein(646, 176, 30)
    return p.done()


def kaneki(press, look):
    """The mask, the eyepatch, the one red eye. The thumb presses a finger, knuckle-crack style."""
    hair, skin = look
    p = Pen()
    k = max(press)
    cx, cy = 716, 262
    for bend, y in ((46, 150), (-30, 330), (30, 500)):                 # red tendrils swaying behind
        arm = spline([(cx + 20, 440), (cx + 110, y + 60), (cx + 150 - 20 * k, y), (cx + 96 + bend * .6, y - 70 - 22 * k)], False)
        p.limb(arm, 46, (190, 24, 44))
        p.path(arm, 9, (255, 96, 104))
    p.poly(spikes(cx, cy, 160, 380, 11, 134, (168, 158, 174)) + [(cx + 120, 380), (cx - 120, 380)], shadow(hair))
    p.poly([(cx - 190, 620), (cx - 150, 470), (cx - 50, 424), (cx + 50, 424), (cx + 150, 470), (cx + 190, 620)], (40, 40, 50))
    p.stroke([(cx, 440), (cx + 4, 520), (cx, 610)], 7, (110, 112, 128))
    jaw = head_shape(cx, cy + 14, 124, 134)
    draw_head(p, jaw, skin)
    black = (34, 32, 40)

    def mask(q):
        q.poly([(cx - 140, cy + 42), (cx - 60, cy + 34), (cx, cy + 22), (cx + 60, cy + 34), (cx + 140, cy + 42), (cx + 140, cy + 170), (cx - 140, cy + 170)], black, 6)
        teeth = spline([(cx - 92, cy + 66), (cx - 46, cy + 86), (cx, cy + 92), (cx + 46, cy + 86), (cx + 92, cy + 66)], False)
        q.path(teeth, 42, (214, 60, 70))
        q.path(teeth, 34, WHITE)
        for i in range(-4, 5):
            y = cy + 92 - (i / 4) ** 2 * 26
            q.path([(cx + i * 21, y - 18), (cx + i * 21, y + 18)], 4)
        q.path(teeth, 5)
        q.path([(cx - 150, cy - 62), (cx + 40, cy - 100)], 12, black)  # eyepatch strap
        q.oval(cx - 52, cy - 6, 44, 38, black, 0)
        q.stroke([(cx - 80, cy - 20), (cx - 62, cy - 32), (cx - 40, cy - 34)], 7, (110, 108, 124))
    p.inside(lambda q: q.poly(jaw, WHITE, 0), mask)
    p.path(jaw + [jaw[0]], 7)
    ex, ey = cx + 52, cy - 6                                           # the one red eye on black
    for a in (150, 200, 330, 20, 80, 110):
        p.stroke([polar(ex, ey, r, a + (r % 3) * 5) for r in (34, 46, 58)], 5, (190, 24, 44))
    p.oval(ex, ey, 42, 34 * (1 - .45 * k), INK, 0)
    p.oval(ex, ey, 20, 22 * (1 - .4 * k), (240, 30, 50), 0)
    p.oval(ex, ey, 8, 10, INK, 0)
    p.oval(ex - 9, ey - 9, 6, 5, WHITE, 0)
    fringe = [(cx - 132, 300), (cx - 160, 210), (cx - 128, 130), (cx - 60, 82), (cx + 6, 72), (cx + 74, 86), (cx + 134, 134), (cx + 158, 212),
              (cx + 130, 300), (cx + 112, 214), (cx + 86, 236), (cx + 60, 178), (cx + 24, 246), (cx, 184), (cx - 36, 240), (cx - 56, 186), (cx - 96, 236), (cx - 108, 212)]
    p.poly(fringe, hair)
    p.cel(lambda q: q.poly(fringe, WHITE, 0), shadow(hair), -8, -14)
    p.path(fringe + [fringe[0]], 7)
    for a, b in (((cx, 184), (cx + 4, 104)), ((cx + 60, 178), (cx + 46, 108)), ((cx - 56, 186), (cx - 40, 110))):
        p.stroke([a, (lerp(a[0], b[0], .5) - 4, lerp(a[1], b[1], .5)), b], 6)
    im = p.done()
    front = ImageChops.offset(hand(press, ((40, 40, 50), skin)), -116, 0)
    return Image.alpha_composite(im, front)


def palm(p, x, y, skin, side, tilt):
    """An open cartoon hand; tilt turns the fingers (degrees)."""
    for i, a in enumerate((-24, -8, 8, 24)):
        shaded_limb(p, [(x, y), polar(x, y, 72 - 5 * (i in (0, 3)), a + tilt - 90)], 30, skin, 6)
    shaded_limb(p, [(x, y), polar(x, y, 54, tilt - 90 - side * 72)], 32, skin, 6)
    p.oval(x, y, 42, 40, skin)
    p.path([polar(x, y, 30, tilt - 90 + a) for a in (-24, 0, 24)], 30, skin)
    p.stroke([(x - 18, y + 8), (x, y + 14), (x + 18, y + 6)], 5, mix(skin, INK, .45))


def todo(press, look):
    """Slap the left knee, slap the right knee, both together = the famous clap."""
    shirt, skin = look
    p = Pen()
    k = max(press)
    clap = k if k > 0 and min(press) / k > .9 else 0
    hair = (44, 36, 46)
    if clap > .8:
        for a in range(0, 360, 20):
            p.poly([polar(CX, 396, 120, a - 4), polar(CX, 396, 470, a), polar(CX, 396, 120, a + 4)], mix(YELLOW, WHITE, .4), 0)
    for i, a in enumerate((-46, -24, 0, 24, 46)):                      # dreads tied up on top
        p.limb(spline([(CX, 74), polar(CX, 74, 40, a - 90), polar(CX + a * .5, 78, 72 - abs(a) * .3, a * 1.4 - 90)], False), 30, hair)
    body = spline([(CX - 90, 262), (CX - 214, 300), (CX - 250, 390), (CX - 176, 470), (CX - 168, 640), (CX + 168, 640), (CX + 176, 470), (CX + 250, 390), (CX + 214, 300), (CX + 90, 262)])
    p.poly(body, shirt)
    p.cel(lambda q: q.poly(body, WHITE, 0), shadow(shirt), -24, -8)
    p.path(body + [body[0]], 7)
    p.box(CX - 66, 210, CX + 66, 320, 40, shadow(skin))
    p.path(spline([(CX - 84, 282), (CX, 334), (CX + 84, 282)], False), 14, mix(shirt, INK, .4))
    for side in (-1, 1):
        p.stroke([(CX + side * 30, 400), (CX + side * 90, 412), (CX + side * 146, 380)], 9, mix(shirt, INK, .45))
        knee = [(CX + side * 120, 640), (CX + side * 232, 548), (CX + side * 330, 640)]
        shaded_limb(p, knee, 118, (48, 50, 78))
        p.oval(CX + side * 126, 166, 24, 34, skin)
    jaw = head_shape(CX, 164, 124, 128)
    draw_head(p, jaw, skin)

    def hairline(q):
        q.poly([(CX - 140, 20), (CX + 140, 20), (CX + 140, 120), (CX + 112, 130), (CX + 92, 92), (CX, 84), (CX - 92, 92), (CX - 112, 130), (CX - 140, 120)], hair, 0)
        for x in (-80, -48, -16, 16, 48, 80):
            q.stroke([(CX + x, 92), (CX + x * .7, 66), (CX + x * .3, 40)], 6, light(hair))
    p.inside(lambda q: q.poly(jaw, WHITE, 0), hairline)
    p.path(jaw + [jaw[0]], 7)
    p.box(CX - 34, 28, CX + 34, 54, 12, RED, 6)
    for side in (-1, 1):
        if clap > .8:
            shut_eye(p, CX + side * 54, 166, 32, side, False)
        else:
            anime_eye(p, CX + side * 54, 166, 32, 24, (96, 64, 48), .1, side)
        p.poly([(CX + side * 18, 144), (CX + side * 22, 126), (CX + side * 96, 116), (CX + side * 92, 134)], hair, 0)
    p.path([(CX + 72, 106), (CX + 60, 150)], 7, mix(skin, RED, .5))    # the scar across that eye
    p.path([(CX + 56, 192), (CX + 48, 226)], 7, mix(skin, RED, .5))
    p.stroke([(CX - 14, 206), (CX, 214), (CX + 14, 206)], 7, mix(skin, INK, .6))
    grin = spline([(CX - 48, 232), (CX, 240), (CX + 48, 232)], False) + spline([(CX + 30, 258), (CX, 268), (CX - 30, 258)], False)
    p.poly(grin, WHITE, 5)
    p.path([(CX - 38, 248), (CX + 38, 248)], 4)
    for side, press_k, col in ((-1, press[0], RED), (1, press[1], BLUE)):
        rest = (CX + side * 316, 330)
        goal = (CX + side * 24, 400) if clap else (CX + side * 236, 482)
        hx, hy = lerp(rest[0], goal[0], press_k), lerp(rest[1], goal[1], press_k)
        elbow = (CX + side * lerp(330, 262 if clap else 336, press_k), lerp(440, 462 if clap else 400, press_k))
        shaded_limb(p, [(CX + side * 214, 344), elbow, (hx, hy)], 82, skin)
        shaded_limb(p, [(CX + side * 200, 330), (lerp(CX + side * 214, elbow[0], .45), lerp(344, elbow[1], .45))], 104, shirt)
        palm(p, hx, hy, skin, side, side * (lerp(8, -10, press_k) if clap else lerp(8, 150, press_k)))
        if press_k > .8 and not clap:
            p.bang(hx, hy + 20, 74, 122, (180, 210, 330, 0), col, 15)
            p.star(CX + side * 366, 398, 30, YELLOW, 5, side * 12)
    if clap > .8:
        p.bang(CX, 396, 92, 158, range(2, 362, 36), WHITE, 17)
        for side, col in ((-1, RED), (1, BLUE)):
            p.star(CX + side * 190, 262, 34, col, 6, side * 14)
    return p.done()


def hae_in(press, look):
    """Chibi knight on two stomp pads: steel boots, long trousers, breastplate and sword."""
    hair, skin = look
    p = Pen()
    steel, navy, crimson = (226, 230, 242), (52, 54, 86), (206, 44, 62)
    both = min(press) > .75
    dip = 16 * max(press)
    for side, k, col in ((-1, press[0], RED), (1, press[1], BLUE)):    # pads
        x = CX + side * 128
        p.box(x - 118, 512, x + 118, 572, 22, mix(mix(col, INK, .5), col, k))
        if k > .8:
            p.bang(x, 500, 124, 186, (186, 206, 334, 354), YELLOW, 15)
    p.limb([(CX + 262, 130 + dip), (CX + 262, 378 + dip)], 34, steel)  # sword, held upright
    p.path([(CX + 262, 128 + dip), (CX + 262, 364 + dip)], 5, mix(steel, INK, .35))
    p.poly([(CX + 245, 134 + dip), (CX + 262, 84 + dip), (CX + 279, 134 + dip)], steel)
    p.box(CX + 212, 370 + dip, CX + 312, 394 + dip, 10, YELLOW)
    p.box(CX + 250, 390 + dip, CX + 274, 456 + dip, 8, crimson)
    for side in (-1, 1):                                               # coat tails
        p.poly([(CX + side * 30, 330 + dip), (CX + side * 90, 330 + dip), (CX + side * 168, 462 + dip * .5), (CX + side * 96, 448 + dip * .5)], crimson)
    for side, k, col in ((-1, press[0], RED), (1, press[1], BLUE)):
        foot = 478 + 34 * k                                            # boots hover, then slam down on the note
        x = CX + side * 118
        shaded_limb(p, [(CX + side * 42, 356 + dip), (CX + side * 104, 412 + dip * .4), (x, foot - 40)], 62, navy)
        p.box(x - 42, foot - 82, x + 42, foot - 8, 16, steel)
        p.box(x - 48, foot - 90, x + 48, foot - 64, 12, col)
        wide = 62 + 10 * k
        p.box(x - wide + side * 12, foot - 40, x + wide + side * 12, foot + 14, 22, steel)
        p.path([(x - wide + 16 + side * 12, foot + 2), (x + wide - 16 + side * 12, foot + 2)], 9, mix(steel, INK, .4))
        p.path([(x - 24, foot - 26), (x + 24, foot - 26)], 6, WHITE)
    chest = spline([(CX - 78, 250 + dip), (CX - 66, 306 + dip), (CX - 78, 362 + dip), (CX, 374 + dip), (CX + 78, 362 + dip), (CX + 66, 306 + dip), (CX + 78, 250 + dip), (CX, 238 + dip)])
    p.poly(chest, steel)
    p.cel(lambda q: q.poly(chest, WHITE, 0), shadow(steel), -16, -6)
    p.path(chest + [chest[0]], 7)
    p.path([(CX - 70, 334 + dip), (CX + 70, 334 + dip)], 22, crimson)
    p.star(CX, 334 + dip, 17, YELLOW, 4)
    shaded_limb(p, [(CX - 78, 270 + dip), (CX - 142, 306 + dip), (CX - 176, 262 + dip - 40 * press[0])], 46, navy)
    p.oval(CX - 176, 256 + dip - 40 * press[0], 28, 28, steel)
    shaded_limb(p, [(CX + 78, 270 + dip), (CX + 160, 350 + dip), (CX + 258, 420 + dip)], 46, navy)
    p.oval(CX + 262, 422 + dip, 28, 28, steel)
    for side in (-1, 1):
        p.oval(CX + side * 88, 264 + dip, 38, 32, steel)
        p.path([(CX + side * 70, 272 + dip), (CX + side * 108, 272 + dip)], 7, crimson)
    y0 = 148 + dip
    bob = spline([(CX - 128, y0 + 86), (CX - 146, y0), (CX - 110, y0 - 92), (CX, y0 - 128), (CX + 110, y0 - 92), (CX + 146, y0), (CX + 128, y0 + 86), (CX + 70, y0 + 98), (CX - 70, y0 + 98)])
    p.poly(bob, shadow(hair))
    jaw = head_shape(CX, y0 + 8, 114, 104)
    draw_head(p, jaw, skin)
    for side in (-1, 1):
        blush(p, CX + side * 74, y0 + 58, 19, skin)
        if both:
            shut_eye(p, CX + side * 50, y0 + 26, 32, side, True)
        else:
            anime_eye(p, CX + side * 50, y0 + 22, 34, 34, (120, 120, 226), .12, side)
        p.stroke([(CX + side * 24, y0 - 20), (CX + side * 50, y0 - 27), (CX + side * 80, y0 - 18)], 7, mix(hair, INK, .5))
    if max(press) > .6:
        p.poly(spline([(CX - 20, y0 + 72), (CX, y0 + 66), (CX + 20, y0 + 72), (CX, y0 + 94)]), (150, 34, 62), 5)
    else:
        p.stroke([(CX - 18, y0 + 74), (CX, y0 + 80), (CX + 18, y0 + 72)], 7)
    fringe = spline([(CX - 124, y0 + 76), (CX - 144, y0 - 6), (CX - 108, y0 - 92), (CX, y0 - 128), (CX + 108, y0 - 92), (CX + 144, y0 - 6), (CX + 124, y0 + 76)], False) + \
        [(CX + 104, y0 + 60), (CX + 100, y0 - 14), (CX + 66, y0 - 36), (CX + 34, y0 - 8), (CX + 8, y0 - 46), (CX - 34, y0 - 4), (CX - 62, y0 - 40), (CX - 100, y0 - 10), (CX - 104, y0 + 60)]
    p.poly(fringe, hair)
    p.cel(lambda q: q.poly(fringe, WHITE, 0), shadow(hair), -8, -14)
    p.path(fringe + [fringe[0]], 7)
    p.stroke(spline([(CX - 96, y0 - 58), (CX - 40, y0 - 84), (CX + 30, y0 - 88)], False), 13, light(hair))
    p.stroke([(CX + 8, y0 - 46), (CX + 16, y0 - 80), (CX + 10, y0 - 112)], 6)
    return p.done()
