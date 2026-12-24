"""Rhythm game videos: a cartoon body part shows the move, coloured notes fall to a beat, and the viewer plays
along with their own face, fingers, toes or glutes. Four levels, each faster and busier than the last.

    python rhythm.py --daily 2                      # 2 different games into queue/ (what run_daily.sh does)
    python rhythm.py --game wink --out samples      # one game, somewhere else
    python rhythm.py --game fingers --seed 7        # the same seed always gives the same video

One chart (make_chart) drives the picture, the music and the notes, so they can't drift apart.
"""
import argparse
import json
import math
import os
import random
import subprocess
from collections import OrderedDict
from datetime import datetime

import imageio_ffmpeg
from PIL import Image, ImageDraw

import rhythm_art as art
import rhythm_cast as cast
import rhythm_sound
from gate_draw import font

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS = 1080, 1920, 60
ART_Y, ROAD_TOP, HIT_Y = 352, 906, 1410          # below HIT_Y + 150 is where the apps put their own text
NOTE_H, OUTRO = 58, 3.2
LEVELS = ("EASY", "MEDIUM", "HARD", "IMPOSSIBLE")
LEVEL_COLOURS = ((60, 215, 130), (255, 205, 50), (255, 140, 40), (255, 70, 90))
BARS_PER_LEVEL = 4
R, B, Y, G = art.RED, art.BLUE, art.YELLOW, art.GREEN

GAMES = {
    "wink": dict(draw=cast.bakugo, title="WINK TO THE BEAT", lanes=("LEFT EYE", "RIGHT EYE"), colours=(R, B),
                 holds=False, both=.3, gap=.25, bpm=(92, 102, 112, 122), looks=[((238, 214, 150), (255, 218, 190))],
                 titles=["Can you out-wink Bakugo? Level 4 is impossible", "Red = left eye, blue = right eye. How far can you get?",
                         "Wink rhythm game: bet you can't pass level 4"],
                 how="Red = wink your left eye. Blue = wink your right eye. Both at once = blink.",
                 tags="Bakugo fan art, not official. #rhythmgame #bakugo #myheroacademia #anime #fyp"),
    "fingers": dict(draw=cast.kaneki, title="THUMB TAP CHALLENGE", lanes=("POINT", "MIDDLE", "RING", "PINKY"), colours=(R, Y, G, B),
                    holds=False, both=0, gap=.24, bpm=(84, 94, 104, 114), looks=[((236, 238, 246), (246, 226, 214))],
                    titles=["Crack your fingers like Kaneki. Can you keep the beat?", "Your ring finger will betray you on level 3",
                            "Thumb tap rhythm game: can you pass level 4?"],
                    how="Tap your thumb on the finger that matches each colour.",
                    tags="Kaneki fan art, not official. #rhythmgame #kaneki #tokyoghoul #anime #fyp"),
    "clap": dict(draw=cast.todo, title="CLAP WITH TODO", lanes=("LEFT KNEE", "RIGHT KNEE"), colours=(R, B),
                 holds=False, both=.6, gap=.25, bpm=(88, 98, 108, 118), looks=[((86, 60, 120), (206, 148, 108))],
                 titles=["Clap like Todo. Level 4 is impossible", "Knee, knee, CLAP. Can you keep up with Todo?",
                         "Todo's clap challenge: how far can you get?"],
                 how="Red = slap your left knee. Blue = slap your right knee. Both at once = CLAP.",
                 tags="Todo fan art, not official. #rhythmgame #todo #jujutsukaisen #anime #fyp"),
    "stomp": dict(draw=cast.hae_in, title="STOMP TO THE BEAT", lanes=("LEFT FOOT", "RIGHT FOOT"), colours=(R, B),
                  holds=False, both=.35, gap=.27, bpm=(88, 98, 108, 118), looks=[((250, 218, 130), (255, 222, 200))],
                  titles=["Stomp with Cha Hae-In. Level 4 is S-rank", "S-rank stomp challenge: can you pass level 4?",
                          "Red = left foot, blue = right foot. Are you S-rank?"],
                  how="Red = stomp your left foot. Blue = stomp your right foot. Both at once = jump.",
                  tags="Cha Hae-In fan art, not official. #rhythmgame #sololeveling #chahaein #anime #fyp"),
    "feet": dict(draw=art.feet, title="TOE GRIP CHALLENGE", lanes=("LEFT FOOT", "RIGHT FOOT"), colours=(R, B),
                 holds=True, both=.35, gap=.27, bpm=(88, 98, 108, 118), looks=[((130, 215, 120), (120, 205, 200)), ((170, 140, 250), (255, 180, 120)), ((255, 170, 110), (130, 170, 240))],
                 titles=["Grip the floor with your toes to the beat", "Toe grip rhythm game: your feet will cramp by level 3",
                         "Red = left foot, blue = right foot. Grip to the beat"],
                 how="Red = grip with your left toes. Blue = right toes. Long note = keep gripping.",
                 tags="#rhythmgame #footworkout #challenge #tryit #fyp"),
    "clench": dict(draw=art.bear, title="CLENCH TO THE BEAT", lanes=("LEFT", "RIGHT"), colours=(R, B),
                   holds=True, both=.35, gap=.27, bpm=(88, 98, 108, 118), looks=[((186, 124, 80), (62, 70, 130)), ((140, 152, 180), (255, 170, 40)), ((240, 228, 214), (40, 130, 120))],
                   titles=["Glute workout rhythm game. Nobody will know you're playing", "Clench to the beat: can you pass level 4?",
                           "The secret glute workout. How far did you get?"],
                   how="Red = squeeze left. Blue = squeeze right. Long note = hold it. Works on the bus.",
                   tags="#rhythmgame #gluteworkout #challenge #gymhumour #fyp"),
}
THEMES = [((22, 18, 52), (74, 38, 120)), ((8, 38, 48), (18, 104, 106)), ((44, 14, 44), (128, 36, 88)), ((18, 26, 66), (36, 84, 160))]

# Where notes can fall in one bar, in beats, for each level.
RHYTHMS = (
    ((0, 2), (0, 2), (0, 2, 3)),
    ((0, 1, 2, 3), (0, 1, 2), (0, 2, 3)),
    ((0, 1, 1.5, 2, 3), (0, .5, 1, 2, 3), (0, 1, 2, 2.5, 3), (0, .5, 1.5, 2, 3)),
    ((0, .5, 1, 1.5, 2, 3, 3.5), (0, .5, 1, 1.5, 2, 2.5, 3, 3.5), (0, .5, 1, 2, 2.5, 3, 3.5), (0, .75, 1.5, 2, 2.5, 3, 3.5)),
)


def make_chart(game, seed):
    """Everything about one video on one clock, in seconds: bars, levels and notes (time, column, hold length)."""
    g, rng = GAMES[game], random.Random(f"{game}-{seed}")
    lanes, bars, levels, notes = len(g["lanes"]), [], [], []
    t = 0.0
    bars.append((t, 60 / g["bpm"][0], 0))
    t += 4 * 60 / g["bpm"][0]
    lane, last = 0, {}
    for lv, bpm in enumerate(g["bpm"], 1):
        spb = 60 / bpm
        a, b, c = (rng.choice(RHYTHMS[lv - 1]) for _ in range(3))
        levels.append((t, lv))
        for i, beats in enumerate((a, b, a, c)):                       # bar 3 repeats bar 1's rhythm: easier to catch
            start = t + i * 4 * spb
            bars.append((start, spb, lv))
            if i == BARS_PER_LEVEL - 1:
                beats = [x for x in beats if x < 3]                    # a beat's breather before the next level
            for n, beat in enumerate(beats):
                at = start + beat * spb
                if lv == 1:
                    lane = (lane + 1) % lanes
                elif lanes == 2:
                    lane = 1 - lane if rng.random() < .68 else lane
                else:
                    lane = rng.choice([x for x in range(lanes) if x != lane])
                if at - last.get(lane, -9) < g["gap"]:
                    lane = (lane + 1) % lanes
                room = (beats[n + 1] if n + 1 < len(beats) else 4) - beat
                hold = .55 * room * spb if g["holds"] and lv > 1 and room >= 1 and rng.random() < .4 else 0.0
                double = lv >= 3 and beat == int(beat) and rng.random() < g["both"] * (1 if lv == 4 else .5)
                for x in range(lanes) if double else (lane,):
                    if at - last.get(x, -9) >= g["gap"]:
                        notes.append((round(at, 4), x, round(hold, 4)))
                        last[x] = at + hold
        t += BARS_PER_LEVEL * 4 * spb
    return dict(game=game, seed=seed, lanes=lanes, bars=bars, levels=levels, notes=notes, end=t, seconds=t + OUTRO)


def pressed(notes, t):
    """How hard one column is squeezed at time t: closes just before the note, fully shut on it, then lets go."""
    k = 0.0
    for at, _, dur in notes:
        if at - .1 > t:
            break
        off = at + dur + .07
        if t < at:
            k = max(k, 1 - (at - t) / .1)
        elif t <= off:
            return 1.0
        elif t < off + .12:
            k = max(k, 1 - (t - off) / .12)
    return k


class Show:
    def __init__(self, chart):
        self.c, self.g = chart, GAMES[chart["game"]]
        rng = random.Random(f"look-{chart['game']}-{chart['seed']}")
        self.look = rng.choice(self.g["looks"])
        self.theme = rng.choice(THEMES)
        self.n = chart["lanes"]
        self.lw = 270 if self.n == 2 else 190
        self.x0 = (W - self.lw * self.n) // 2
        self.by_lane = [[n for n in chart["notes"] if n[1] == i] for i in range(self.n)]
        self.poses, self.texts = OrderedDict(), {}
        self.bg = self.background()
        self.glow = [self.lane_glow(c) for c in self.g["colours"]]

    def background(self):
        a, b = self.theme
        im = Image.new("RGB", (1, H))
        im.putdata([art.mix(b, a, abs(y / H - .32) * 1.45 if abs(y / H - .32) < .69 else 1) for y in range(H)])
        im = im.resize((W, H)).convert("RGBA")
        over = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(over)
        d.ellipse([W // 2 - 420, ART_Y - 90, W // 2 + 420, ART_Y + 750], fill=(255, 255, 255, 20))
        d.rounded_rectangle([self.x0 - 14, ROAD_TOP, self.x0 + self.n * self.lw + 14, HIT_Y + 100], 34, fill=(8, 6, 24, 205))
        for i, c in enumerate(self.g["colours"]):
            x = self.x0 + i * self.lw
            d.rounded_rectangle([x + 5, ROAD_TOP + 10, x + self.lw - 5, HIT_Y + 90], 24, fill=c + (34,))
        im = Image.alpha_composite(im, over).convert("RGB")
        d = ImageDraw.Draw(im)
        for i, name in enumerate(self.g["lanes"]):
            self.centred(d, name, self.x0 + (i + .5) * self.lw, HIT_Y + 66, 38 if self.n == 2 else 34, self.g["colours"][i])
        self.centred(d, self.g["title"], W / 2, 214, 84, (255, 255, 255), 8)
        return im

    def centred(self, d, text, x, y, px, fill, stroke=0):
        d.text((x, y), text, font=font("seguibl.ttf", px), fill=fill, anchor="mm", stroke_width=stroke, stroke_fill=art.INK)

    def lane_glow(self, colour):
        im = Image.new("RGBA", (self.lw - 10, HIT_Y - ROAD_TOP), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        for y in range(im.height):
            d.line([(0, y), (im.width, y)], fill=colour + (int(150 * (y / im.height) ** 2.2),))
        return im

    def text(self, text, px, fill, stroke=8):
        key = (text, px, fill)
        if key not in self.texts:
            f = font("seguibl.ttf", px)
            im = Image.new("RGBA", (int(f.getlength(text)) + 4 * stroke + 8, int(px * 1.5)), (0, 0, 0, 0))
            self.centred(ImageDraw.Draw(im), text, im.width / 2, im.height / 2, px, fill, stroke)
            self.texts[key] = im
        return self.texts[key]

    def put(self, im, sprite, x, y):
        im.paste(sprite, (int(x - sprite.width / 2), int(y - sprite.height / 2)), sprite)

    def pose(self, press):
        key = tuple(round(k * 8) for k in press)
        if key not in self.poses:
            self.poses[key] = self.g["draw"]([k / 8 for k in key], self.look)
            if len(self.poses) > 90:
                self.poses.popitem(last=False)
        self.poses.move_to_end(key)
        return self.poses[key]

    def beat(self, t):
        """(bar start, seconds per beat, level, beats into the bar)."""
        bar = [b for b in self.c["bars"] if b[0] <= t + 1e-6][-1]
        return (*bar, (t - bar[0]) / bar[1])

    def frame(self, t):
        c, im = self.c, self.bg.copy()
        d = ImageDraw.Draw(im)
        _, spb, level, beats = self.beat(t)
        over = t >= c["end"]
        press = [pressed(n, t) for n in self.by_lane]

        d.rounded_rectangle([90, 132, W - 90, 148], 9, fill=(70, 62, 110))
        done = min(1, t / c["end"])
        if done > .02:
            d.rounded_rectangle([90, 132, 90 + (W - 180) * done, 148], 9, fill=LEVEL_COLOURS[max(level, 1) - 1])

        bob = 0 if over else 12 * abs(math.sin(math.pi * beats))
        y = int(ART_Y - bob)
        body = self.pose(press).crop((0, 0, art.SIZE[0], ROAD_TOP - y))   # its bottom edge tucks behind the columns
        im.paste(body, ((W - art.SIZE[0]) // 2, y), body)

        for i, col in enumerate(self.g["colours"]):
            x = self.x0 + i * self.lw
            if press[i] > .5:
                im.paste(self.glow[i], (x + 5, ROAD_TOP), self.glow[i])
            grow = int(6 * press[i])
            d.rounded_rectangle([x + 14 - grow, HIT_Y - 38 - grow, x + self.lw - 14 + grow, HIT_Y + 38 + grow], 26,
                                fill=art.mix((20, 16, 44), col, .85 * press[i]), outline=(255, 255, 255), width=6)

        for at, lane, dur in reversed(c["notes"]):
            approach = 1.75 - .13 * self.level_at(at)                  # later levels fall faster
            if at - approach > t or at + dur < t:
                continue
            speed = (HIT_Y - ROAD_TOP - 40) / approach
            y = HIT_Y - (at - t) * speed
            col, x = self.g["colours"][lane], self.x0 + lane * self.lw
            if dur:
                tail = max(ROAD_TOP + 12, y - dur * speed)
                d.rounded_rectangle([x + self.lw * .3, tail, x + self.lw * .7, min(y, HIT_Y)], 20,
                                    fill=art.mix(col, (255, 255, 255), .25))
            y = min(y, HIT_Y)
            d.rounded_rectangle([x + 22, y - NOTE_H / 2, x + self.lw - 22, y + NOTE_H / 2], 22, fill=col,
                                outline=(255, 255, 255), width=5)

        for i, col in enumerate(self.g["colours"]):                    # a ring bursts out of every hit
            for at, _, _ in self.by_lane[i]:
                k = (t - at) / .28
                if 0 <= k < 1:
                    cx, r, h = self.x0 + (i + .5) * self.lw, self.lw * (.44 + .1 * k), 36 + 30 * k
                    d.rounded_rectangle([cx - r, HIT_Y - h, cx + r, HIT_Y + h], 30,
                                        outline=art.mix((255, 255, 255), col, k), width=max(1, int(11 * (1 - k))))

        if over:
            d.rounded_rectangle([110, ROAD_TOP, W - 110, HIT_Y + 100], 34, fill=(14, 11, 34), outline=(255, 255, 255), width=5)
            self.put(im, self.text("HOW FAR DID YOU GET?", 68, (255, 255, 255)), W / 2, 990)
            for i, name in enumerate(LEVELS):
                self.put(im, self.text(f"{i + 1}  {name}", 58, LEVEL_COLOURS[i]), W / 2, 1100 + i * 80)
            self.put(im, self.text("COMMENT YOUR LEVEL", 50, (255, 255, 255)), W / 2, 1440)
        elif level == 0:
            word = ("3", "2", "1", "GO!")[min(3, int(beats))]
            self.put(im, self.text(word, 200 - 40 * int(beats % 1 * 4) // 4, (255, 255, 255), 12), W / 2, 1080)
        else:
            start = c["levels"][level - 1][0]
            pop = 84 if t - start < .5 * spb else 58
            self.put(im, self.text(f"LEVEL {level}: {LEVELS[level - 1]}", pop, LEVEL_COLOURS[level - 1]), W / 2, 300)
        return im

    def level_at(self, t):
        return sum(1 for s, _ in self.c["levels"] if s <= t + 1e-6)


def render(chart, mp4):
    show, tmp_v, tmp_a = Show(chart), mp4 + ".video.mp4", mp4 + ".audio.wav"
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    enc = subprocess.Popen([ff, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                            "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
                            "-pix_fmt", "yuv420p", tmp_v], stdin=subprocess.PIPE)
    try:
        for f in range(int(chart["seconds"] * FPS)):
            enc.stdin.write(show.frame(f / FPS).tobytes())
    finally:
        enc.stdin.close()
        enc.wait()
    if enc.returncode:
        raise SystemExit("ffmpeg failed encoding the frames")
    rhythm_sound.compose(chart, tmp_a)
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", tmp_v, "-i", tmp_a, "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                    "-shortest", "-movflags", "+faststart", mp4], check=True)
    os.remove(tmp_v)
    os.remove(tmp_a)


def meta_for(chart):
    """What buffer_post.py and the TikTok captions need."""
    g, seed = GAMES[chart["game"]], chart["seed"]
    title = random.Random(seed).choice(g["titles"])
    caption = f"{title}\n\n{g['how']}\n\nComment the level you got to!\n\n{g['tags']}"
    return {"title": f"{title} #shorts", "caption": caption, "description": caption.replace("#fyp", "#shorts"),
            "tags": ["rhythm game", "challenge", "play along", chart["game"]],
            "race": {"format": "rhythm", "game": chart["game"], "seed": seed, "length": round(chart["seconds"], 1)}}


def make(game, seed, out):
    os.makedirs(out, exist_ok=True)
    chart = make_chart(game, seed)
    base = os.path.join(out, f"rhythm_{game}_{datetime.now():%Y-%m-%d}_{seed}")
    render(chart, base + ".mp4")                                       # meta last: buffer_post ignores a video without one
    with open(base + ".meta.json", "w", encoding="utf-8") as f:
        json.dump(meta_for(chart), f, indent=2, ensure_ascii=False)
    print(f"saved {base}.mp4 ({chart['seconds']:.1f}s)", flush=True)


def daily_games(day, count):
    """Takes turns through the games, so each day differs from the one before."""
    names = list(GAMES)
    return [names[(day * count + i) % len(names)] for i in range(count)]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--game", choices=list(GAMES))
    ap.add_argument("--daily", type=int, metavar="N", help="make N videos, each a different game")
    ap.add_argument("--seed", type=int, help="default: today's date and time")
    ap.add_argument("--out", default=os.path.join(HERE, "queue"))
    a = ap.parse_args()
    if not a.game and not a.daily:
        ap.error("say --game or --daily")
    now = datetime.now()
    seed = a.seed if a.seed is not None else int(now.strftime("%y%m%d%H%M"))
    for game in daily_games(now.toordinal(), a.daily) if a.daily else [a.game]:
        make(game, seed, a.out)


if __name__ == "__main__":
    main()
