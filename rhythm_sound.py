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
    lanes = LANE_NOTES[chart["lanes"]]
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
