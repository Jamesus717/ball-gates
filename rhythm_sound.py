"""Music for the rhythm games, made from scratch in plain Python (no samples, so nothing to license).

compose(chart) lays drums, bass, chords and one pluck per note onto the same clock the picture uses.
"""
import array
import math
import random
import wave

RATE = 44100
KEYS = [45, 47, 48, 50, 52]                      # A, B, C, D, E (MIDI, bass octave)
PROGS = [(0, 8, 3, 10), (0, 3, 8, 10), (0, 10, 8, 7), (0, 5, 8, 10)]     # chord roots, semitones, minor key
MAJOR = {3, 8, 10, 5}                            # roots that carry a major chord here
LANE_NOTES = {2: (12, 19), 3: (12, 24, 19), 4: (12, 15, 19, 22)}  # pluck pitch per column, semitones over the key

# One tune per boss. hook: (beat over two bars, semitones over the key). Drums are beats in a bar.
TUNES = {
    "kettlor": dict(key=52, prog=(0, 0, 8, 10), bass=(0, .5, 1, 1.5, 2, 2.5, 3, 3.5), kick=(0, 1, 2, 3), snare=(1, 3), hat=(.5, 1.5, 2.5, 3.5),
                    chords=(1.5, 3.5), lead=(1, .6, .45, .35, .25, .2), fade=9, up=12, lanes=(12, 15, 19, 22),
                    hook=((0, 0), (.5, 0), (1, 3), (1.5, 0), (2, 5), (2.5, 3), (3, 0), (4, 0), (4.5, 0), (5, 3), (5.5, 7), (6, 5), (6.5, 3), (7, -2))),
    "mothlock": dict(key=45, prog=(0, 8, 5, 7), bass=(0, 2.5), kick=(0, 2.5), snare=(2,), hat=(1, 3), chords=(0,),
                     lead=(1, 0, .5, 0, .3), fade=3, up=36, lanes=(24, 27, 31, 32),
                     hook=((0, 0), (1.5, 7), (2, 8), (3, 7), (4, 5), (5.5, 3), (6, 2), (7, -1))),
    "gongzo": dict(key=43, prog=(0, 10, 8, 10), bass=(0, .5, 2, 2.5), kick=(0, .5, 2, 2.5), snare=(1, 3), hat=(), chords=(1, 3), gong=True,
                   lead=(1, .9, .7, .4, .2), fade=5, up=24, lanes=(12, 17, 19, 24),
                   hook=((0, 0), (.5, 0), (1, 7), (2, 5), (2.5, 3), (3, 5), (4, 0), (4.5, 0), (5, 10), (6, 7), (7, 5))),
    "marlina": dict(key=50, prog=(0, 5, 0, 10), bass=(0, .75, 1, 1.75, 2, 2.75, 3, 3.75), kick=(0, 2), snare=(1, 3), hat=(.75, 1.75, 2.75, 3.75),
                    chords=(0, 2), lead=(1, .8, .9, .5, .6, .3), fade=11, up=24, lanes=(12, 14, 19, 21),
                    hook=((0, 0), (.75, 2), (1, 3), (1.75, 5), (2, 7), (2.75, 5), (3, 3), (4, 5), (4.75, 7), (5, 9), (5.75, 7), (6, 5), (6.75, 2), (7, 0))),
    "nimbra": dict(key=48, prog=(0, 3, 10, 8), bass=(0, .5, 2, 3), kick=(0, .5, 2), snare=(1, 3), hat=(0, .5, 1, 1.5, 2, 2.5, 3, 3.5), chords=(0, 1.5),
                   lead=(1, .3, .6, .15, .3), fade=6, up=24, lanes=(19, 24, 27, 31),
                   hook=((0, 12), (.5, 7), (1, 3), (2, 10), (2.5, 7), (3, 3), (4, 12), (4.5, 14), (5, 15), (6, 14), (6.5, 10), (7, 7))),
    "brushido": dict(key=47, prog=(0, 8, 5, 10), bass=(0, 2, 3), kick=(0, 2, 2.5), snare=(3,), hat=(1.5, 2.5), chords=(0, 3),
                     lead=(1, .85, .75, .65, .5, .4, .3), fade=7, up=24, lanes=(12, 13, 17, 19),
                     hook=((0, 0), (1, 1), (2, 5), (2.5, 7), (3, 5), (4, 8), (5, 7), (6, 5), (6.5, 1), (7, 0))),
    "kitsura": dict(key=49, prog=(0, 5, 8, 7), bass=(0, 1, 2.5), kick=(0, 2.5), snare=(1.5, 3), hat=(.5, 1, 2, 3.5), chords=(0, 2.5),
                    lead=(1, .1, .55, .1, .25, .05, .15), fade=8, up=36, lanes=(12, 14, 15, 19),
                    hook=((0, 7), (1, 8), (1.5, 7), (2.5, 3), (3, 2), (4, 0), (5, 2), (5.5, 3), (6.5, 7), (7, 8))),
    "hexa": dict(key=41, prog=(0, 8, 10, 3), bass=(.5, 1, 1.5, 2.5, 3, 3.5), kick=(0, 1, 2, 3), snare=(1, 3), hat=(.5, 1.5, 2.5, 3.5), chords=(.5, 2, 3.5),
                 lead=(1, .75, .6, .5, .45, .4, .35, .3), fade=10, up=36, lanes=(12, 19, 22, 24),
                 hook=((0, 0), (.5, 12), (1, 10), (2, 7), (3, 3), (3.5, 5), (4, 0), (4.5, 12), (5, 10), (6, 15), (6.5, 14), (7, 10))),
}


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def shape(samples, attack=0.004, release=0.01):
    a, r, n = max(1, int(attack * RATE)), max(1, int(release * RATE)), len(samples)
    for i in range(min(a, n)):
        samples[i] *= i / a
    for i in range(min(r, n)):
        samples[n - 1 - i] *= i / r
    return samples


def tone(freq, dur, vol, decay, harmonics):
    n, w = int(dur * RATE), 2 * math.pi * freq / RATE
    total = sum(harmonics)
    return shape([vol * math.exp(-decay * i / RATE) / total
                  * sum(h * math.sin(w * i * (k + 1)) for k, h in enumerate(harmonics)) for i in range(n)])


def kick():
    out, phase = [], 0.0
    for i in range(int(0.28 * RATE)):
        t = i / RATE
        phase += 2 * math.pi * (48 + 120 * math.exp(-t * 32)) / RATE
        out.append(0.95 * math.exp(-t * 11) * math.sin(phase))
    return shape(out, 0.001)


def noise(rng, dur, vol, decay, bright):
    """Noise hit; bright = 1 keeps only the fizz (hats), lower lets body through (claps)."""
    out, last = [], 0.0
    for i in range(int(dur * RATE)):
        x = rng.uniform(-1, 1)
        out.append(vol * math.exp(-decay * i / RATE) * (x - bright * last))
        last = x
    return shape(out, 0.001)


def hand_clap(rng):
    """Three quick smacks and a short room tail, like one real clap."""
    out = [0.0] * int(.2 * RATE)
    for at, vol, decay in ((0, .7, 260), (.009, .8, 260), (.019, 1.0, 34)):
        low = band = 0.0
        for i in range(int(at * RATE), len(out)):                      # noise through a band-pass round 1.3 kHz
            low += .19 * band
            band += .19 * (rng.uniform(-1, 1) - low - .9 * band)
            out[i] += vol * math.exp(-decay * (i / RATE - at)) * band
    return shape(out, 0.0005)


def compose(chart, path):
    rng = random.Random(chart["seed"] * 7 + 1)
    key, prog = rng.choice(KEYS), rng.choice(PROGS)
    bass_steps = rng.choice([(0, 1.5, 2, 3.5), (0, .5, 1.5, 2.5, 3), (0, 1, 1.5, 3, 3.5)])
    tune = TUNES.get(chart.get("tune"))
    if tune:
        key, prog = tune["key"], tune["prog"]
    n = int(chart["seconds"] * RATE) + 1
    track = array.array("f", bytes(4 * n))
    cache = {}

    def put(t, name, make, gain=1.0):
        if name not in cache:
            cache[name] = make()
        start = int(round(t * RATE))
        for i, s in enumerate(cache[name][:max(0, n - start)], start):
            track[i] += s * gain

    def claps(t):                                 # these notes clap, so the backing doesn't
        return chart.get("sound") == "clap" or any(a <= t < b for a, b in chart.get("claps", ()))

    def backing(b, t0, spb, level, root, third):
        """A bar of a boss's own tune. The round intro (level -2) is just the hook and the hats."""
        for s in tune["hat"] + ((.25, 1.25, 2.25, 3.25) if level >= 3 else ()):
            put(t0 + s * spb, "hat", lambda: noise(rng, .07, .16, 60, .95))
        for s, up in tune["hook"]:
            if int(s // 4) == b % 2:
                put(t0 + (s % 4) * spb, f"hook{up}", lambda up=up: tone(hz(key + tune["up"] + up), 1.2 if tune["fade"] < 4 else .4, .22,
                                                                      tune["fade"], tune["lead"]))
        if level < 0:                             # the demo bar also counts 3 2 1 go
            for k in range(4):
                put(t0 + k * spb, f"count{k == 3}", lambda k=k: tone(hz(81 if k == 3 else 76), .16, .35, 18, (1, .3)))
                put(t0 + k * spb, "kick", kick, .7)
            return
        for s in tune["kick"]:
            put(t0 + s * spb, "kick", kick)
        for s in tune["snare"]:
            if not claps(t0):
                put(t0 + s * spb, "clap", lambda: noise(rng, .16, .32, 24, .4))
        for s in tune["bass"]:
            put(t0 + s * spb, f"bass{root}", lambda: tone(hz(root - 12 if root > 52 else root), .3, .42, 7, (1, .55, .3, .12)))
        for s in tune["chords"]:
            for iv in (12, 12 + third, 19):
                put(t0 + s * spb, f"chord{root + iv}", lambda iv=iv: tone(hz(root + iv), .4, .1, 6, (1, .5, .33, .25)))
        if tune.get("gong") and b % 2 == 0:
            put(t0, "gong", lambda: [sum(x) for x in zip(*(tone(f, 2.2, .16, d, (1,)) for f, d in ((98, 1.2), (147, 1.8), (233, 2.4), (311, 3), (467, 4))))])

    bars = chart["bars"]                          # [(start, seconds per beat, level)], level 0 = count-in
    for b, (t0, spb, level) in enumerate(bars):
        root = key + prog[b % 4]
        third = 4 if prog[b % 4] in MAJOR else 3
        if level == -1:                           # boss attack: the band drops out, only a heartbeat
            for k in range(4):
                put(t0 + k * spb, "kick", kick, .8)
                put(t0 + (k + .25) * spb, "kick", kick, .45)
            put(t0, f"drone{key}-{spb}", lambda: tone(hz(key - 5), 4 * spb, .3, .3, (1, .7, .5, .3)))
            continue
        if level == 0:
            for k in range(4):
                put(t0 + k * spb, f"count{k == 3}", lambda k=k: tone(hz(81 if k == 3 else 76), .16, .35, 18, (1, .3)))
                put(t0 + k * spb, "kick", kick, .7)
            continue
        if tune:
            backing(b, t0, spb, level, root, 4 if prog[b % 4] in MAJOR or prog[b % 4] == 7 else 3)
            continue
        for k in range(4):
            put(t0 + k * spb, "kick", kick)
            put(t0 + (k + .5) * spb, "hat", lambda: noise(rng, .07, .16, 60, .95))
            if level >= 3:
                for q in (.25, .75):
                    put(t0 + (k + q) * spb, "tick", lambda: noise(rng, .03, .08, 110, .95))
            if k % 2 and not claps(t0):
                put(t0 + k * spb, "clap", lambda: noise(rng, .16, .32, 24, .4))
        for s in bass_steps:
            put(t0 + s * spb, f"bass{root}", lambda: tone(hz(root - 12), .3, .5, 6, (1, .55, .3, .12)))
        for s in (.5, 1.5, 2.5, 3.5) if level >= 2 else (0, 2):
            for iv in (12, 12 + third, 19):
                put(t0 + s * spb, f"chord{root + iv}", lambda iv=iv: tone(hz(root + iv), .24, .11, 9, (1, .5, .33, .25)))
    lanes = tune["lanes"] if tune else LANE_NOTES[chart["lanes"]]
    for t, lane, dur in chart["notes"]:
        length = round(max(.32, dur + .2), 2)
        smack = claps(t)
        if smack:
            put(t, f"smack{lane}", lambda: hand_clap(rng), 1.25)
        put(t, f"pluck{lane}-{length}", lambda: tone(hz(key + 12 + lanes[lane]), length, .5,
                                                     2.2 if dur else 8, (1, .45, .2, .1)), .45 if smack else 1.0)
    end = chart["end"]                            # a last chord to land on
    for iv in (0, 12, 15, 19, 24):
        put(end, f"end{iv}", lambda iv=iv: tone(hz(key + iv), 2.4, .24, 1.8, (1, .4, .2)))
    put(end, "kick", kick)

    peak = max(max(track), -min(track), 1e-6)
    pcm = array.array("h", (int(30000 * math.tanh(1.5 * s / peak) / math.tanh(1.5)) for s in track))
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())
