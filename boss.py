"""Boss battle videos: play along with your own body while a boss throws notes at you down a 3D road.

    python boss.py --daily 2                        # 2 different bosses into queue/ (what run_daily.sh does)
    python boss.py --boss kettlor --out samples

Two exercises per boss, each shown for one bar with a 3 2 1. Four short rounds: taps, then charge-ups, then a "stay still"
attack, then one side holding while the other taps. Then a finisher. About 35 seconds: people watch a reel for 15 to 20. Like rhythm.py, one chart drives picture, music and notes.
"""
import argparse
import json
import math
import os
import random
from collections import OrderedDict
from datetime import datetime

from PIL import Image, ImageDraw

import boss_art as ba
import rhythm
import rhythm_art as art
from rhythm import H, W, pressed

HORIZON, HIT, FAR = 830, 1270, 4.5
APPROACH, OUTRO = 1.9, 2.6
GAP = .24
COLOURS = {2: (art.RED, art.BLUE), 4: art.FINGERS}
ROUND_COLOURS = ((60, 215, 130), (255, 205, 50), (255, 140, 40), (255, 70, 90))
MOVES = {                                                              # draw, what to do, what to do on a long note, lanes, caption
    "winks": (ba.winks, "WINK", "KEEP IT SHUT", ("LEFT EYE", "RIGHT EYE"),
              "wink (red = left eye, blue = right eye)"),
    "thumb": (lambda k: art.hand(k, ((60, 90, 200), (240, 196, 160))), "THUMB TO FINGER", "KEEP IT PRESSED", ("POINT", "MIDDLE", "RING", "PINKY"),
              "tap your thumb on the finger that matches the colour"),
    "clench": (lambda k: art.bear(k, ((186, 124, 80), (62, 70, 130))), "SQUEEZE YOUR GLUTES", "HOLD THE SQUEEZE", ("LEFT CHEEK", "RIGHT CHEEK"),
               "squeeze your glutes (red = left, blue = right)"),
    "toes": (lambda k: art.toes(k, ((130, 215, 120), (120, 205, 200))), "CURL YOUR TOES", "KEEP THEM CURLED", ("LEFT TOES", "RIGHT TOES"),
             "curl your toes (red = left foot, blue = right foot)"),
}


def lanes_of(move):
    return 4 if move == "thumb" else 2


BOSSES = {
    "kettlor": dict(draw=ba.kettlor, moves=("winks", "thumb"), bpm=(104, 110, 116, 122),
                  beats=(((0, 1, 2), (0, 1, 2, 3), (0, 1, 3)),                       # always speeding up, comes in bursts
                         ((0, 1, 2, 2.5, 3), (0, .5, 1, 2), (0, .5, 1, 2, 3)),
                         ((0, .5, 1, 1.5, 2), (0, 1, 2, 2.5, 3, 3.5), (0, .5, 1, 2, 2.5, 3)),
                         ((0, .5, 1, 1.5, 2, 2.5, 3), (0, .5, 1, 2, 2.5, 3, 3.5), (0, 1, 1.5, 2, 2.5, 3, 3.5))),
                  name="KETTLOR", arena=ba.teahouse, sky=((60, 14, 30), (190, 60, 40)), floor=(58, 20, 30),
                    still="HIS STEAM FEELS YOU MOVE", beaten="KETTLOR IS OFF THE BOIL",
                    titles=["Can you beat Kettlor before he boils over?", "This kettle has never lost a fight"]),
    "mothlock": dict(draw=ba.mothlock, moves=("clench", "toes"), bpm=(88, 94, 100, 106),
                  beats=(((0, 1.5, 3), (0, 2), (0, 1.5, 2)),                         # slow, but lands where you don't expect it
                         ((0, 1.5, 2, 3.5), (0, .5, 2, 3), (0, 1.5, 2.5, 3)),
                         ((0, .5, 1.5, 2.5, 3.5), (0, 1.5, 2, 2.5, 3.5), (0, .5, 1.5, 2, 3)),
                         ((0, .75, 1.5, 2, 2.75, 3.5), (0, .5, 1.5, 2, 2.5, 3.5), (0, .75, 1.5, 2.25, 3, 3.5))),
                  name="MOTHLOCK", arena=ba.library, sky=((22, 18, 54), (60, 52, 110)), floor=(28, 24, 58),
                     still="IT ONLY SEES MOVEMENT", beaten="MOTHLOCK IS SHUT",
                     titles=["Mothlock only sees you if you move", "Can you beat the ghost in the library?"]),
    "gongzo": dict(draw=ba.gongzo, moves=("winks", "clench"), bpm=(96, 102, 108, 114),
                  beats=(((0, .5, 1), (0, .5, 1, 3), (0, 1, 2)),                      # stomp stomp CLAP
                         ((0, .5, 1, 2, 3), (0, .5, 1, 2.5, 3), (0, 1, 2, 2.5, 3)),
                         ((0, .5, 1, 2, 2.5, 3), (0, .5, 1, 1.5, 2, 3), (0, 1, 1.5, 2, 2.5, 3)),
                         ((0, .5, 1, 2, 2.5, 3, 3.5), (0, .5, 1, 1.5, 2, 2.5, 3), (0, .5, 1, 1.5, 2, 3, 3.5))),
                  name="GONGZO", arena=ba.arena, sky=((30, 26, 70), (96, 70, 130)), floor=(40, 32, 70),
                   still="LET THE SHOCKWAVE PASS", beaten="GONGZO GOT RUNG",
                   titles=["Gongzo has 4 rounds. Most people lose in 3", "Can you out-hype Gongzo?"]),
    "marlina": dict(draw=ba.marlina, moves=("thumb", "toes"), bpm=(100, 106, 112, 118),
                  beats=(((0, 1.5, 2), (0, 1, 2, 3), (0, 1.5, 2, 3)),                 # a gallop: long, short-short
                         ((0, 1, 1.5, 2, 3), (0, 1, 2, 3, 3.5), (0, 1, 1.5, 2, 3.5)),
                         ((0, .75, 1, 2, 2.75, 3), (0, .75, 1, 1.75, 2, 3), (0, 1, 1.75, 2, 2.75, 3)),
                         ((0, .75, 1, 1.75, 2, 2.75, 3), (0, .75, 1, 1.5, 2, 2.75, 3, 3.5), (0, .5, 1, 1.75, 2, 2.75, 3, 3.5))),
                  name="MARLINA", arena=ba.palace, sky=((10, 50, 100), (30, 130, 160)), floor=(12, 50, 84),
                    still="ONE TWITCH AND SHE STRIKES", beaten="MARLINA BOWS TO YOU",
                    titles=["Can you out-duel Marlina?", "Marlina: the fastest blade in the sea"]),
    "nimbra": dict(draw=ba.nimbra, moves=("winks", "toes"), bpm=(98, 104, 110, 116),
                   beats=(((0, .5, 2), (0, 2, 2.5), (0, .5, 2, 3)),                    # a flash, a gap, then the thunder
                          ((0, .5, 2, 2.5), (0, .5, 1.5, 2, 3), (0, 1, 1.5, 2, 3)),
                          ((0, .5, 1.5, 2, 3, 3.5), (0, .5, 1, 2, 2.5, 3.5), (0, .5, 1.5, 2, 2.5)),
                          ((0, .5, 1, 2, 2.5, 3, 3.5), (0, .5, 1.5, 2, 2.5, 3, 3.5), (0, .5, 1, 1.5, 2, 2.5))),
                   name="NIMBRA", arena=ba.storm, sky=((24, 20, 66), (92, 84, 160)), floor=(26, 22, 62),
                   still="LIGHTNING HITS WHAT MOVES", beaten="NIMBRA BLEW OVER",
                   titles=["Nimbra conducts lightning. Don't blink on the wrong beat", "Can you outlast the storm conductor?"]),
    "brushido": dict(draw=ba.brushido, moves=("thumb", "clench"), bpm=(92, 98, 104, 110),
                     beats=(((0, 2, 3), (0, 2, 2.5, 3), (0, 1, 3)),                    # one long stroke, then quick flicks
                            ((0, 1, 2, 2.5, 3), (0, 2, 2.5, 3, 3.5), (0, 1, 1.5, 2, 3)),
                            ((0, 1, 2, 2.5, 3, 3.5), (0, 1, 1.5, 2, 3, 3.5), (0, 1, 2, 2.5, 3)),
                            ((0, 1, 1.5, 2, 2.5, 3, 3.5), (0, .5, 1, 2, 2.5, 3, 3.5), (0, 1, 1.5, 2, 2.5, 3))),
                     name="BRUSHIDO", arena=ba.scroll, sky=((120, 92, 110), (238, 214, 186)), floor=(56, 42, 62),
                     still="WET INK. DON'T SMUDGE IT", beaten="BRUSHIDO RAN OUT OF INK",
                     titles=["Brushido paints his enemies out of the story", "Can your fingers beat Brushido's brush?"]),
    "kitsura": dict(draw=ba.kitsura, moves=("thumb", "winks"), bpm=(94, 101, 108, 115),
                    beats=(((0, 1, 2.5), (0, 1.5, 2.5), (0, 1, 2.5, 3)),                # hop, hop, pounce
                           ((0, 1, 1.5, 2.5, 3), (0, .5, 1.5, 2.5), (0, 1, 2, 2.5, 3.5)),
                           ((0, .5, 1.5, 2, 2.5, 3.5), (0, 1, 1.5, 2.5, 3, 3.5), (0, .5, 1, 1.5, 2.5)),
                           ((0, .5, 1, 1.5, 2.5, 3, 3.5), (0, .5, 1.5, 2, 2.5, 3, 3.5), (0, 1, 1.5, 2, 2.5, 3.5))),
                    name="KITSURA", arena=ba.shrine, sky=((14, 22, 56), (60, 70, 130)), floor=(20, 34, 62),
                    still="FOXES CHASE WHAT RUNS", beaten="KITSURA TUCKS HER TAILS",
                    titles=["Can you outfox Kitsura?", "Kitsura has four tails and no patience"]),
    "hexa": dict(draw=ba.hexa, moves=("toes", "clench"), bpm=(108, 113, 118, 124),
                 beats=(((0, 1, 2), (0, 1, 2, 3), (0, 2, 3)),                          # four on the floor, then the offbeats
                        ((0, 1, 2, 3, 3.5), (0, 1, 2, 2.5, 3), (0, .5, 1, 2, 3)),
                        ((0, 1, 1.5, 2, 3, 3.5), (0, .5, 1, 2, 3, 3.5), (0, 1, 1.5, 2, 2.5, 3)),
                        ((0, .5, 1, 1.5, 2, 3, 3.5), (0, 1, 1.5, 2, 2.5, 3, 3.5), (0, .5, 1, 2, 2.5, 3, 3.5))),
                 name="DJ HEXA", arena=ba.club, sky=((20, 12, 46), (74, 34, 110)), floor=(28, 18, 56),
                 still="FREEZE. SHE CUT THE MUSIC", beaten="DJ HEXA GOT UNPLUGGED",
                 titles=["DJ Hexa drops the beat. Don't drop yours", "Can your toes keep up with DJ Hexa?"]),
}


def make_chart(boss, seed):
    rng = random.Random(f"boss-{boss}-{seed}")
    b = BOSSES[boss]
    moves = [b["moves"][0]] * 2 + [b["moves"][1]] * 2                 # two exercises, two rounds each
    bars, rounds, notes, still, t = [], [], [], [], 0.0
    free = [0.0] * 4

    def add(at, lane, hold=0.0):
        notes.append((round(at, 4), lane, round(hold, 4)))
        for x in range(4) if thumb else (lane,):
            free[x] = at + hold + GAP

    for r, bpm in enumerate(b["bpm"]):
        spb, thumb = 60 / bpm, moves[r] == "thumb"
        rounds.append((t, moves[r]))
        if r in (0, 2):                                                # one bar shows the new move and counts 3 2 1 go
            bars.append((t, spb, -2))
            t += 4 * spb
        one, two, three = rng.sample(b["beats"][r], 3)
        plan = (one, three) if r == 0 else (one, two, three)
        for i, beats in enumerate(plan):
            last = i == len(plan) - 1
            if r == 2 and i == 1:                                      # the boss attacks: nobody moves
                bars.append((t, spb, -1))
                still.append((t, t + 4 * spb))
                t += 4 * spb
                continue
            bars.append((t, spb, r + 1))
            held, recent = None, []
            if last:
                beats = [x for x in beats if x < 3]
            if thumb and r and i == (r != 2):                            # one long press, then quick taps
                add(t, rng.randrange(4), 1.5 * spb)
                beats = [2, 2.5, 3]
            elif thumb:
                pass
            elif r == 3 or (r == 2 and i == 0):                          # one side holds, the other taps
                held = rng.randrange(2)
                add(t, held, (2.5 if last else 3) * spb)
            elif r == 1 and i == 1:                               # both charge up together
                for lane in (0, 1):
                    add(t, lane, 1.5 * spb)
                beats = [2, 2.5, 3]
            for beat in beats:
                at = t + beat * spb
                ready = [x for x in range(lanes_of(moves[r])) if free[x] <= at + 1e-6]
                if not ready or (held is not None and beat == 0):
                    continue
                if thumb:                                              # share the taps out so every finger gets a go
                    used = [sum(n[1] == x and n[0] >= rounds[r][0] - .001 for n in notes) for x in range(4)]
                    lane = rng.choice([x for x in ready if used[x] == min(used[y] for y in ready)])
                else:
                    lane = rng.choice([x for x in ready if recent[-2:] != [x, x]] or ready)
                recent.append(lane)
                add(at, lane)
                if held is None and not thumb and len(ready) == 2 and beat == int(beat) and rng.random() < .16 * r:
                    add(at, 1 - lane)
            t += 4 * spb
    finish = t                                                         # charge everything, then three big hits
    order = rng.sample(range(4), 4) if moves[3] == "thumb" else None
    for lane in order[:1] if order else (0, 1):
        add(t, lane, 3 * spb)
    for beat in (4, 5, 6):
        for lane in (order[beat - 3],) if order else (0, 1):
            add(t + beat * spb, lane)
    for _ in range(2):
        bars.append((t, spb, 4))
        t += 4 * spb
    end = t - spb
    notes.sort()
    cuts = [s for s, _ in rounds] + [end]
    claps = [(cuts[r], cuts[r + 1]) for r in range(4) if moves[r] == "clench"]             # clenches clap
    return dict(game=boss, seed=seed, lanes=4, claps=claps, tune=boss, bars=bars, rounds=rounds, still=still, notes=notes, finish=finish, end=end,
                seconds=end + OUTRO)


def health(chart, t):
    """The boss's health, 1 to 0: every note takes a bit, long ones drain as they are held, the finisher takes the most."""
    done = total = 0.0
    for at, _, dur in chart["notes"]:
        worth = (1 + 2 * dur) * (3 if at >= chart["finish"] else 1)
        total += worth
        done += worth * (0 if t < at else 1 if t >= at + dur else (t - at) / dur)
    return max(0.0, 1 - done / total)


def depth(k):
    """0 = at the boss, 1 = at your pads. Evenly spaced in time, squeezed by distance on screen."""
    z = FAR + (1 - FAR) * k
    return (1 / max(z, .35) - 1 / FAR) / (1 - 1 / FAR)


def road(s, x):
    """Screen point: s from depth(), x from -1 (left edge) to 1 (right edge)."""
    return W / 2 + x * art.lerp(76, 470, s), HORIZON + (HIT - HORIZON) * s


class Battle(rhythm.Show):
    def __init__(self, chart):
        self.c, self.b = chart, BOSSES[chart["game"]]
        self.by_lane = [[n for n in chart["notes"] if n[1] == i] for i in range(4)]
        self.poses, self.texts, self.sprites = OrderedDict(), {}, {}
        self.scenes = [self.scene(r, lanes_of(m)) for r, (_, m) in enumerate(chart["rounds"])] + [self.scene(3, 2, True)]
        self.hits = sorted({n[0] for n in chart["notes"]})

    def scene(self, r, lanes, danger=False):
        """The arena gets redder and darker every round."""
        im = Image.new("RGB", (W, H), self.b["floor"])
        im.paste(ba.arena_picture(self.b["arena"], self.b["sky"], self.c["seed"]), (0, 0))
        im = Image.blend(im, Image.new("RGB", (W, H), (150, 0, 24) if danger else (90, 0, 40)), .5 if danger else .08 + .07 * r)
        top = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(top)
        for y in range(0, 420):
            d.line([(0, y), (W, y)], fill=(8, 4, 20, int(190 * (1 - y / 420))))
        d.polygon([road(0, -1), road(0, 1), road(2.6, 1), road(2.6, -1)], fill=(10, 8, 26, 225))
        edges = [2 * i / lanes - 1 for i in range(lanes + 1)]
        for a, b, col in zip(edges, edges[1:], COLOURS[lanes]):
            d.polygon([road(0, a), road(0, b), road(2.6, b), road(2.6, a)], fill=col + (26,))
        for x, col in ((-1, art.RED), (1, art.BLUE)):
            for w, a in ((30, 40), (18, 80), (8, 255)):
                d.line([road(0, x), road(2.6, x)], fill=col + (a,), width=w)
        for x in edges[1:-1]:
            d.line([road(0, x), road(2.6, x)], fill=(255, 255, 255, 90), width=4)
        d.rectangle([0, HORIZON - 7, W, HORIZON + 7], fill=ROUND_COLOURS[r] + (255,))
        return Image.alpha_composite(im.convert("RGBA"), top).convert("RGB")

    def boss(self, state, r):
        if (state, r) not in self.sprites:
            k = .64 + .04 * r                                          # it grows as it gets angrier
            self.sprites[state, r] = self.b["draw"](state).resize((int(900 * k), int(590 * k)), Image.LANCZOS)
        return self.sprites[state, r]

    def move(self, name, press):
        key = (name, *(round(k * 8) for k in press))
        if key not in self.poses:
            self.poses[key] = MOVES[name][0]([k / 8 for k in key[1:]])
            if len(self.poses) > 60:
                self.poses.popitem(last=False)
        self.poses.move_to_end(key)
        return self.poses[key]

    def frame(self, t):
        c = self.c
        start, spb, level, beats = self.beat(t)
        r = sum(1 for s, _ in c["rounds"] if s <= t + 1e-6) - 1
        name = c["rounds"][r][1]
        lanes = lanes_of(name)
        colours, thin = COLOURS[lanes], 1 if lanes == 2 else .74       # four columns need slimmer pads and balls
        mids = [(2 * i + 1) / lanes - 1 for i in range(lanes)]
        over, final = t >= c["end"], c["finish"] <= t < c["end"]
        still = level == -1
        press = [pressed(n, t) for n in self.by_lane[:lanes]]
        if level == -2:                                                # demo: each side in turn, on the beat
            press = [pressed([(start + k * spb, 0, .35 * spb) for k in range(i, 4, lanes)], t) for i in range(lanes)]
        im = self.scenes[4 if still else r].copy()
        d = ImageDraw.Draw(im)

        # the boss: bobs to the beat, flinches when a hit lands, lunges when it attacks
        since = min((t - .16 - h for h in self.hits if h + .16 <= t), default=9)
        state = "beaten" if over else "attack" if still or level == -2 else "hurt" if since < .13 else "idle"
        sprite = self.boss(state, r)
        x, y = W / 2 + 26 * math.sin(math.pi * beats / 2), HORIZON + 4 - sprite.height
        if over:
            y += min(150, 260 * (t - c["end"]))
        elif state == "hurt":
            x += 14 * math.sin(since * 90)
            y -= 10
        else:
            y -= 14 * abs(math.sin(math.pi * beats))
        im.paste(sprite.crop((0, 0, sprite.width, max(1, int(HORIZON - y)))), (int(x - sprite.width / 2), int(y)),
                 sprite.crop((0, 0, sprite.width, max(1, int(HORIZON - y)))))

        for i in range(11):                                            # floor lines rush towards you
            s = depth((i + (beats % 1)) / 9)
            if s <= 2.6:
                d.line([road(s, -1), road(s, 1)], fill=(120, 110, 170), width=max(1, int(4 * s)))
        if still:                                                      # shockwaves you must sit through
            for beat in (1, 2, 3, 4):
                k = 1 - (start + beat * spb - t) / (1.6 * spb)
                if 0 < k < 1.12:
                    a, b = depth(k), depth(max(0, k - .09))
                    d.polygon([road(a, -1), road(a, 1), road(b, 1), road(b, -1)], fill=(255, 60, 60), outline=(255, 220, 200))

        for i, col in enumerate(colours):                              # your pads
            px, py = road(1, mids[i])
            g = thin + .12 * press[i]
            for w, a in ((22, .75), (12, .35), (0, 0)):
                d.ellipse([px - 118 * g - w, py - 44 * g - w / 2, px + 118 * g + w, py + 44 * g + w / 2],
                          fill=art.mix(col, (10, 8, 26), a) if press[i] > .5 or w == 0 else None, outline=art.mix(col, (10, 8, 26), a), width=9)
            d.ellipse([px - 96 * thin, py - 33 * thin, px + 96 * thin, py + 33 * thin], fill=art.mix((10, 8, 26), col, .9 * press[i]))

        for at, lane, dur in reversed(c["notes"]):
            if at - APPROACH > t or at + dur < t or over:
                continue
            col, k = colours[lane], min(1, 1 - (at - t) / APPROACH)
            mid, half = mids[lane], .4 / lanes
            if dur:                                                    # a glowing strip to hold down
                far = max(0, 1 - (at + dur - t) / APPROACH)
                cuts = [depth(art.lerp(far, k, j / 10)) for j in range(11)]
                for j, (a, b) in enumerate(zip(cuts, cuts[1:])):
                    d.polygon([road(a, mid - half), road(a, mid + half), road(b, mid + half), road(b, mid - half)],
                              fill=art.mix(col, art.YELLOW, .15 + .5 * ((j + int(t * 14)) % 3) / 2))
                for q in (-half, half):
                    d.line([road(cuts[0], mid + q), road(cuts[-1], mid + q)], fill=(255, 255, 255), width=5)
            s = depth(k)
            nx, ny = road(s, mid)
            rad = art.lerp(12, 74, s) * thin
            d.ellipse([nx - rad * 1.25, ny - rad * .4, nx + rad * 1.25, ny + rad * .4], fill=art.mix(col, (10, 8, 26), .55))
            cy = ny - rad * .7                                         # a ball rolling along the road
            d.ellipse([nx - rad, cy - rad, nx + rad, cy + rad], fill=(255, 255, 255))
            q = rad * .88
            d.ellipse([nx - q, cy - q, nx + q, cy + q], fill=art.mix(col, art.INK, .25))
            d.ellipse([nx - q * .9, cy - q * .95, nx + q * .75, cy + q * .7], fill=col)
            d.ellipse([nx - q * .55, cy - q * .65, nx - q * .05, cy - q * .2], fill=(255, 255, 255))

        body = self.move(name, press)
        jump = 0 if over or still else int(8 * abs(math.sin(math.pi * beats)))
        im.paste(body, ((W - body.width) // 2, HIT + 26 - jump), body)

        for i, col in enumerate(colours):                              # a hit bounces back up the road at the boss
            px, py = road(1, mids[i])
            for at, _, _ in self.by_lane[i]:
                k = (t - at) / .16
                if 0 <= k < 1:
                    for j in range(5):
                        q = max(0, k - j * .07)
                        sx, sy, sr = art.lerp(px, W / 2, q), art.lerp(py, 600, q), 34 - 5 * j
                        d.ellipse([sx - sr, sy - sr, sx + sr, sy + sr], fill=art.mix((255, 255, 255), col, j / 5))
        if since < .22 and not over:
            k = since / .22
            for a in range(0, 360, 45):
                p0, p1 = art.polar(x, 600, 60 + 110 * k, a + 20), art.polar(x, 600, 100 + 150 * k, a + 20)
                d.line([p0, p1], fill=art.YELLOW, width=max(2, int(18 * (1 - k))))

        hp = health(c, t)
        self.put(im, self.text(self.b["name"], 58, (255, 255, 255)), W / 2, 84)
        d.rounded_rectangle([96, 122, W - 96, 176], 14, fill=(20, 12, 34), outline=(255, 255, 255), width=6)
        if hp > .012:
            d.rectangle([106, 132, 106 + (W - 212) * hp, 166], fill=art.mix((255, 60, 70), (70, 220, 120), hp))
        for q in (.25, .5, .75):
            d.line([(96 + (W - 192) * q, 126), (96 + (W - 192) * q, 172)], fill=(20, 12, 34), width=6)

        one = two = None
        white, col = (255, 255, 255), ROUND_COLOURS[r]
        if over:
            one, two = ("YOU WIN!", art.YELLOW), (self.b["beaten"], white)
        elif still:
            one, two = ("STAY STILL!", (255, 90, 90)), (self.b["still"], white)
        elif level == -2:
            one, two = (MOVES[name][1], white), ("GET READY" if r == 0 else "NEW MOVE", col)
        elif final:
            one, two = (("CHARGE UP!", white) if beats < 4 and t < c["finish"] + 3.4 * spb else ("SMASH!", art.YELLOW)), ("FINISHER", (255, 90, 90))
        elif any(n[2] and n[0] - .5 < t < n[0] + n[2] for n in c["notes"]):
            one, two = (MOVES[name][2], white), (f"ROUND {r + 1}", col)
        else:
            one, two = (MOVES[name][1], white), (f"ROUND {r + 1}", col)
        size = 88 if len(one[0]) < 13 else 70 if len(one[0]) < 18 else 62
        self.put(im, self.text(one[0], size, one[1], 10), W / 2, 238)
        self.put(im, self.text(two[0], 46, two[1]), W / 2, 312)
        combo = sum(1 for h in self.hits if h <= t)
        if combo and not over:
            self.put(im, self.text(str(combo), 84, art.YELLOW), 118, 690)
            self.put(im, self.text("COMBO", 34, white), 118, 748)
        if level == -2:                                                # who does what, in the colour of its lane
            self.put(im, self.text(("3", "2", "1", "GO!")[min(3, int(beats))], 170, white, 12), W / 2, 980)
            for side, x, c1, k in zip(MOVES[name][3], mids, colours, press):
                self.put(im, self.text(side, 58 if lanes == 2 else 42, c1 if k < .5 else white), road(1, x)[0], 1140)
        if over:
            self.put(im, self.text("WHICH ROUND BEAT YOU?", 62, white), W / 2, 960)
            self.put(im, self.text("COMMENT 1, 2, 3 OR 4", 54, art.YELLOW), W / 2, 1050)
        return im


def meta_for(chart):
    b, seed = BOSSES[chart["game"]], chart["seed"]
    title = random.Random(seed).choice(b["titles"])
    first, then = (MOVES[m][4] for m in b["moves"])
    caption = (f"{title}\n\nPlay along with your body, wherever you are. No kit, no standing up: a mini workout for desks, sofas and buses.\n\nFirst {first}. Then {then}. Long note = hold it. "
               "When the road turns red, stay still!\n\nWhich round beat you?\n\n#rhythmgame #bossfight #deskworkout #challenge #fyp")
    return {"title": f"{title} #shorts", "caption": caption, "description": caption.replace("#fyp", "#shorts"),
            "tags": ["rhythm game", "boss fight", "play along", chart["game"]],
            "race": {"format": "rhythm", "game": chart["game"], "seed": seed, "length": round(chart["seconds"], 1)}}


def make(boss, seed, out):
    os.makedirs(out, exist_ok=True)
    chart = make_chart(boss, seed)
    base = os.path.join(out, f"boss_{boss}_{datetime.now():%Y-%m-%d}_{seed}")
    rhythm.render(chart, base + ".mp4", Battle(chart))                 # meta last: buffer_post ignores a video without one
    with open(base + ".meta.json", "w", encoding="utf-8") as f:
        json.dump(meta_for(chart), f, indent=2, ensure_ascii=False)
    print(f"saved {base}.mp4 ({chart['seconds']:.1f}s)", flush=True)


def daily_bosses(day, count):
    names = list(BOSSES)
    return [names[(day * count + i) % len(names)] for i in range(count)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--boss", choices=list(BOSSES))
    ap.add_argument("--daily", type=int, metavar="N", help="make N videos, each a different boss")
    ap.add_argument("--seed", type=int, help="default: today's date and time")
    ap.add_argument("--out", default=os.path.join(rhythm.HERE, "queue"))
    a = ap.parse_args()
    if not a.boss and not a.daily:
        ap.error("say --boss or --daily")
    now = datetime.now()
    seed = a.seed if a.seed is not None else int(now.strftime("%y%m%d%H%M"))
    for boss in daily_bosses(now.toordinal(), a.daily) if a.daily else [a.boss]:
        make(boss, seed, a.out)


if __name__ == "__main__":
    main()
