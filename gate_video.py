"""Turn a saved race (races/*.json) into an MP4 with sound.

    python gate_video.py races/race_2026-12-04_153012.json

gates.py runs this in the background when you press V. It replays the race
exactly (same seed, fixed steps), draws every frame at 60 fps with Pillow,
mixes the game's sounds in at the right moments and encodes with ffmpeg
(from the imageio-ffmpeg package). Screen lag can't get into the video.
"""
import array
import json
import math
import os
import random
import subprocess
import sys
import wave

import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFont

from gate_sim import (BALL_R, BOTTOM, DT, GATE_H, GATE_HITS, GATES, H, PAD, TOP, W, Race, column_x, fmt, short)
from gate_sounds import RATE, build as build_sounds
from gates import BG_BOT, BG_TOP, COLOURS, DIM, MEDALS, PANEL, PLACES, TEXT, TRACK, blend

FPS = round(1 / DT)
TAIL = 3.5            # seconds to keep filming after the placings appear
MAX_SECONDS = 600     # give up on races longer than this
VOLUME = 0.8
FONTS = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")


def font(file, pt):
    return ImageFont.truetype(os.path.join(FONTS, file), round(pt * 96 / 72))   # Tk sizes are points


F_RULE, F_COUNT, F_INFO = font("segoeui.ttf", 11), font("seguisb.ttf", 20), font("segoeui.ttf", 9)
F_LABEL, F_HP, F_SMALL = font("segoeuib.ttf", 8), font("consolab.ttf", 10), font("segoeuib.ttf", 7)
F_START, F_PLACE, F_SUB = font("consolab.ttf", 11), font("seguibl.ttf", 44), font("segoeuib.ttf", 11)
F_FOOT, F_WIN = font("segoeui.ttf", 10), font("seguisb.ttf", 13)


class LaneLook:
    """What a column looks like beyond the physics: sparks, flash, crown, placing."""

    def __init__(self, lane):
        self.lane, self.colour = lane, COLOURS[lane.i]
        span = (BOTTOM - TOP) / (GATES + 1)
        self.gate_y = [TOP + span * (g + 1) for g in range(GATES)]
        self.sparks, self.flash, self.crowned, self.place = [], 0.0, False, None
        self.shades = {}

    def shade(self, s):
        if s not in self.shades:
            self.shades[s] = blend(self.colour, "#ffffff", s)
        return self.shades[s]


def make_base(race):
    img = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(img)
    steps = 48
    for i in range(steps):
        y0, y1 = H * i / steps, H * (i + 1) / steps + 1
        d.rectangle([0, y0, W, y1], fill=blend(BG_TOP, BG_BOT, i / steps))
    for lane in race.lanes:
        c = COLOURS[lane.i]
        x0, x1 = column_x(lane.i)
        for g in (6, 4, 2):
            d.rectangle([x0 - g, TOP - g, x1 + g, BOTTOM + g], outline=blend(BG_TOP, c, 0.7 / g))
        d.rectangle([x0, TOP, x1, BOTTOM], fill=PANEL, outline=blend(PANEL, c, 0.55), width=2)
        grid(d, x0, x1)
        d.rectangle([x0, 10, x1, TOP - 12], fill=PANEL, outline=blend(PANEL, c, 0.4))
        d.rectangle([x0, 10, x1, 14], fill=c)
        sw = 88
        d.rectangle([x0 + 12, 24, x1 - sw - 18, 48], fill=TRACK)
        d.text((x0 + 20, 36), lane.name, font=F_RULE, fill=TEXT, anchor="lm")
        d.rectangle([x1 - 12 - sw, 24, x1 - 12, 48], fill=TRACK)
        d.text((x1 - 12 - sw / 2, 36), fmt(lane.start), font=F_START, fill=TEXT, anchor="mm")
        d.text((x1 - 12 - sw / 2, 18), "START BALLS", font=F_SMALL, fill=DIM, anchor="mm")
    return img


def grid(d, x0, x1):
    for y in range(int(TOP) + 24, int(BOTTOM), 24):
        d.line([x0 + 3, y, x1 - 3, y], fill="#161f2c")


def draw_frame(base, race, looks):
    img = base.copy()
    d = ImageDraw.Draw(img)
    for lk in looks:
        ln, c = lk.lane, lk.colour
        x0, x1, cx = ln.x0, ln.x1, ln.cx
        cw = x1 - x0
        if lk.flash > 0:
            d.rectangle([x0 + 2, TOP + 2, x1 - 2, BOTTOM - 2], fill=blend(PANEL, c, lk.flash * 0.25))
            grid(d, x0, x1)
        if lk.crowned:
            d.rectangle([x0, TOP, x1, BOTTOM], outline=c, width=4)
        # header text
        d.text((cx, 72), fmt(ln.count) + " balls", font=F_COUNT, fill=TEXT, anchor="mm")
        if ln.done_at is None:
            info = f"gate {ln.gate + 1} of {GATES}  ·  needs {short(GATE_HITS[ln.gate])} hits"
        else:
            info = f"FINISHED in {ln.done_at:.1f}s"
        if len(ln.balls) < ln.count:
            info += f"  ·  showing {len(ln.balls)}"
        d.text((cx, 98), info, font=F_INFO, fill=c if ln.done_at else DIM, anchor="mm")
        pw = (cw - 40) / GATES
        for p in range(GATES):
            d.rectangle([x0 + 20 + p * pw + 2, 112, x0 + 20 + (p + 1) * pw - 2, 117], fill=c if p < ln.gate else TRACK)
        # gates still standing
        for g in range(ln.gate, GATES):
            gy = lk.gate_y[g]
            d.rectangle([x0 + 3, gy, x1 - 3, gy + GATE_H], fill=TRACK)
            frac = ln.hp[g] / GATE_HITS[g]
            half = (cw - 6) / 2 * frac
            if half > 0.5:
                d.rectangle([cx - half, gy, cx + half, gy + GATE_H], fill=blend("#ffffff", c, 0.3 + 0.7 * frac))
            d.text((x0 + 8, gy - 9), f"GATE {g + 1}", font=F_LABEL, fill=DIM, anchor="lm")
            hp = f"{short(ln.hp[g])} / {short(GATE_HITS[g])}" if g == ln.gate and frac < 1 else short(GATE_HITS[g])
            d.text((x1 - 8, gy - 9), hp, font=F_HP, fill=TEXT, anchor="rm")
        for b in ln.balls:
            d.ellipse([b.x - BALL_R, b.y - BALL_R, b.x + BALL_R, b.y + BALL_R], fill=lk.shade(b.shade))
        for s in lk.sparks:
            d.rectangle([s[0] - 2, s[1] - 2, s[0] + 2, s[1] + 2], fill="#ffffff")
        if lk.place is not None:
            rank, gap = lk.place
            medal = MEDALS[rank]
            my = (TOP + BOTTOM) / 2 - 40
            d.ellipse([cx - 70, my - 70, cx + 70, my + 70], fill=blend(PANEL, medal, 0.18), outline=medal, width=4)
            d.text((cx, my - 6), PLACES[rank], font=F_PLACE, fill=medal, anchor="mm")
            d.text((cx, my + 42), f"{ln.done_at:.2f}s" if rank == 0 else f"+{gap:.2f}s", font=F_SUB, fill=medal,
                   anchor="mm")
    # footer
    if race.winner is None:
        d.text((W / 2, H - 20), f"{race.t:5.1f}s  ·  Ball gates", font=F_FOOT, fill=DIM, anchor="mm")
    else:
        w = race.winner
        c = COLOURS[w.i]
        txt = f"{w.name} wins in {w.done_at:.1f}s with {fmt(w.count)} balls"
        x0, y0, x1, y1 = d.textbbox((W / 2, H - 20), txt, font=F_WIN, anchor="mm")
        d.rectangle([x0 - 16, y0 - 4, x1 + 16, y1 + 4], fill=PANEL, outline=c)
        d.text((W / 2, H - 20), txt, font=F_WIN, fill=c, anchor="mm")
    return img


def load_wav(path):
    with wave.open(path) as w:
        a = array.array("h")
        a.frombytes(w.readframes(w.getnframes()))
    return a


def mix_audio(sound_events, seconds, out_path):
    files = build_sounds()
    clips = {n: load_wav(p) for n, p in files.items()}
    n = int(seconds * RATE) + 1
    track = array.array("f", bytes(4 * n))
    for t, name in sound_events:
        clip, start = clips[name], int(t * RATE)
        end = min(n, start + len(clip))
        for i in range(start, end):
            track[i] += clip[i - start] * VOLUME
    pcm = array.array("h", (max(-32767, min(32767, int(s))) for s in track))
    with wave.open(out_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())


def render(json_path):
    with open(json_path, encoding="utf-8") as f:
        race = Race.from_dict(json.load(f))
    mp4 = json_path[:-5] + ".mp4"
    tmp_video, tmp_audio = mp4 + ".video.mp4", mp4 + ".audio.wav"
    looks = [LaneLook(l) for l in race.lanes]
    fx = random.Random(race.seed)                            # sparks only
    base = make_base(race)
    sounds = [(0.0, "go")]
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    enc = subprocess.Popen([ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                            tmp_video], stdin=subprocess.PIPE, creationflags=flags)
    frames, end_frame = 0, None
    try:
        while True:
            enc.stdin.write(draw_frame(base, race, looks).tobytes())
            frames += 1
            if end_frame is not None and frames >= end_frame:
                break
            if race.t > MAX_SECONDS:
                print(f"race still going after {MAX_SECONDS}s: video stops there")
                break
            # advance one frame
            for kind, i, g in race.step():
                t = race.t
                if kind == "tick":
                    sounds.append((t, f"tick{i}"))
                elif kind == "break":
                    lk = looks[i]
                    lk.flash = 1.0
                    gy = lk.gate_y[g] + GATE_H / 2
                    for _ in range(16):
                        ang, sp = fx.uniform(0, 2 * math.pi), fx.uniform(80, 380)
                        lk.sparks.append([fx.uniform(lk.lane.x0 + 6, lk.lane.x1 - 6), gy,
                                          sp * math.cos(ang), sp * math.sin(ang) - 120, fx.uniform(0.4, 0.9)])
                    sounds.append((t, f"break{min(g, 5)}"))
                elif kind == "finish":
                    sounds.append((t, "finish"))
                elif kind == "win":
                    looks[i].crowned = True
                elif kind == "podium":
                    order = race.order()
                    for rank, lane in enumerate(order):
                        looks[lane.i].place = (rank, lane.done_at - order[0].done_at)
                    sounds.append((t, "podium"))
                    end_frame = frames + int(TAIL * FPS)
            for lk in looks:
                for s in lk.sparks[:]:
                    s[4] -= DT
                    if s[4] <= 0:
                        lk.sparks.remove(s)
                        continue
                    s[3] += 540 * DT
                    s[0] += s[2] * DT
                    s[1] += s[3] * DT
                lk.flash = max(0.0, lk.flash - DT * 3)
            if frames % (FPS * 5) == 0:
                print(f"{race.t:.0f}s rendered", flush=True)
    finally:
        enc.stdin.close()
        enc.wait()
    if enc.returncode:
        raise SystemExit("ffmpeg failed encoding the frames")
    seconds = frames / FPS
    mix_audio(sounds, seconds, tmp_audio)
    r = subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", tmp_video, "-i", tmp_audio, "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "160k", "-shortest", mp4], creationflags=flags)
    for p in (tmp_video, tmp_audio):
        if os.path.exists(p):
            os.remove(p)
    if r.returncode:
        raise SystemExit("ffmpeg failed adding the sound")
    with open(json_path, encoding="utf-8") as f:                # add results if the game hadn't finished yet
        data = json.load(f)
    if "results" not in data and race.placed:
        data = race.to_dict()
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    print(f"saved {mp4} ({seconds:.1f}s)")


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].endswith(".json"):
        raise SystemExit(__doc__)
    render(os.path.abspath(sys.argv[1]))
