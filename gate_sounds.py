"""Sounds for gates.py. No installs: tones are synthesised into WAV files in a
temp folder and played through Windows MCI, which can play several at once.
If that fails it falls back to winsound (one sound at a time).
"""
import ctypes
import math
import os
import queue
import threading
import random
import struct
import tempfile
import time
import wave

RATE = 22050
VERSION = 4   # bump after changing a sound so the cached files are rebuilt
FOLDER = os.path.join(tempfile.gettempdir(), f"ball_gates_sounds_v{VERSION}")

# pentatonic notes so everything sounds fine together
PENTA = [261.6, 293.7, 329.6, 392.0, 440.0, 523.3, 587.3, 659.3, 784.0, 880.0, 1046.5, 1174.7, 1318.5]


# ---- synth ----------------------------------------------------------------
def _env(i, n, attack=0.005, decay=8.0):
    t = i / RATE
    a = min(1.0, t / attack) if attack else 1.0
    return a * math.exp(-decay * t) * min(1.0, (n - i) / (RATE * 0.01))   # tiny fade-out, no click


def tone(freq, dur, vol=0.5, decay=8.0, harmonics=(1.0, 0.3, 0.12), slide=0.0):
    n = int(RATE * dur)
    out = []
    phase = 0.0
    for i in range(n):
        f = freq * (1 + slide * i / n)
        phase += 2 * math.pi * f / RATE
        s = sum(h * math.sin(phase * (k + 1)) for k, h in enumerate(harmonics))
        out.append(s * vol * _env(i, n, decay=decay) / sum(harmonics))
    return out


def noise(dur, vol=0.4, decay=25.0, lowpass=0.5):
    n = int(RATE * dur)
    out, last = [], 0.0
    for i in range(n):
        last = last + lowpass * (random.uniform(-1, 1) - last)
        out.append(last * vol * _env(i, n, attack=0.001, decay=decay))
    return out


def mix(*parts, offsets=None):
    offsets = offsets or [0] * len(parts)
    n = max(int(o * RATE) + len(p) for p, o in zip(parts, offsets))
    out = [0.0] * n
    for p, o in zip(parts, offsets):
        o = int(o * RATE)
        for i, s in enumerate(p):
            out[o + i] += s
    return out


def save(name, samples):
    path = os.path.join(FOLDER, name + ".wav")
    peak = max(1e-9, max(abs(s) for s in samples))
    scale = 32000 / peak if peak > 1 else 32000
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, s)) * scale)) for s in samples))
    return path


NAMES = [f"tick{c}" for c in range(4)] + [f"break{g}" for g in range(6)] +     ["finish", "podium", "go", "count", "lead", "crack", "boom", "burst"]


def thump(freq=70, dur=0.35, vol=0.7):
    """A low body hit: a sine that drops in pitch fast. Gives gate breaks weight."""
    return tone(freq * 1.8, dur, vol=vol, decay=11, harmonics=(1.0, 0.2), slide=-0.55)


def build():
    cached = {n: os.path.join(FOLDER, n + ".wav") for n in NAMES}
    if all(os.path.exists(f) for f in cached.values()):
        return cached                                          # built on an earlier run
    os.makedirs(FOLDER, exist_ok=True)
    files = {}
    # soft plucks for bounces, one pitch per column (low and quiet so 4 columns don't get shrill)
    for c, f in enumerate((PENTA[0], PENTA[2], PENTA[3], PENTA[4])):
        files[f"tick{c}"] = save(f"tick{c}", tone(f, 0.09, vol=0.18, decay=45, harmonics=(1.0, 0.5, 0.2)))
    # gate break: thump + glassy crunch + chime that climbs with each gate (deeper gates hit harder)
    for g in range(6):
        base = PENTA[2 + g]
        files[f"break{g}"] = save(f"break{g}", mix(
            thump(60 + 4 * g, 0.32, vol=0.45 + 0.07 * g),
            noise(0.25, vol=0.55, decay=18, lowpass=0.35),
            noise(0.12, vol=0.25, decay=40, lowpass=0.9),
            tone(base / 2, 0.30, vol=0.40, decay=12, slide=-0.3),
            tone(base, 0.45, vol=0.40, decay=7),
            tone(base * 1.5, 0.45, vol=0.25, decay=7),
            tone(base * 2, 0.30, vol=0.12, decay=10),
            offsets=[0, 0, 0, 0, 0.03, 0.06, 0.09]))
    # column finished: quick rising arpeggio
    arp = [PENTA[5], PENTA[7], PENTA[8], PENTA[10]]
    files["finish"] = save("finish", mix(*[tone(f, 0.35, vol=0.4, decay=6) for f in arp],
                                         offsets=[i * 0.07 for i in range(4)]))
    # all done: fanfare chord
    fan = [PENTA[0], PENTA[2], PENTA[3], PENTA[5], PENTA[7], PENTA[10]]
    files["podium"] = save("podium", mix(
        *[tone(f, 1.4, vol=0.3, decay=2.2, harmonics=(1.0, 0.5, 0.25, 0.1)) for f in fan],
        offsets=[0, 0.05, 0.10, 0.15, 0.20, 0.30]))
    # race start blip
    files["go"] = save("go", mix(tone(PENTA[5], 0.12, vol=0.35, decay=20), tone(PENTA[10], 0.25, vol=0.35, decay=10),
                                 offsets=[0, 0.12]))
    # countdown beep (3, 2, 1)
    files["count"] = save("count", tone(PENTA[3], 0.22, vol=0.4, decay=9, harmonics=(1.0, 0.4, 0.15)))
    # lead change: short rising swoosh + blip
    files["lead"] = save("lead", mix(noise(0.18, vol=0.22, decay=14, lowpass=0.2),
                                     tone(PENTA[4], 0.18, vol=0.28, decay=14, slide=0.5),
                                     tone(PENTA[9], 0.16, vol=0.22, decay=16), offsets=[0, 0, 0.08]))
    # gate cracking under the hits: short dry snap
    files["crack"] = save("crack", mix(noise(0.07, vol=0.5, decay=60, lowpass=0.8),
                                       tone(PENTA[6], 0.06, vol=0.15, decay=60, harmonics=(1.0, 0.6, 0.4)),
                                       offsets=[0, 0.004]))
    # 1v1 title card "VS": deep boom
    files["boom"] = save("boom", mix(thump(48, 0.8, vol=0.9), noise(0.4, vol=0.35, decay=9, lowpass=0.12),
                                     tone(PENTA[0] / 2, 0.7, vol=0.3, decay=5)))
    # escape the rings: the balls multiply, a quick rising sparkle
    files["burst"] = save("burst", mix(noise(0.2, vol=0.2, decay=16, lowpass=0.25),
                                       *[tone(PENTA[i], 0.22, vol=0.2, decay=10) for i in (5, 7, 9, 11)],
                                       offsets=[0, 0.0, 0.04, 0.08, 0.12]))
    return files


# ---- playback -------------------------------------------------------------
VOICES = {"tick": 6, "break": 3, "finish": 3, "podium": 1, "go": 1, "count": 1, "lead": 1, "crack": 2, "boom": 1, "burst": 2}


class Sounds:
    """Plays on a background thread so a slow sound call never stalls the game."""

    def __init__(self):
        self.on = True
        self.volume = 0.7
        self.last_tick = {}
        self.q = queue.Queue()
        try:
            self.files = build()
        except Exception as e:
            print("sounds off:", e)
            self.files, self.on = {}, False
            return
        threading.Thread(target=self._worker, daemon=True).start()
        self.set_volume(self.volume)

    def _worker(self):
        mode, next_voice = "mci", {}
        try:
            mci = ctypes.windll.winmm.mciSendStringW
            buf = ctypes.create_unicode_buffer(128)
            for name, path in self.files.items():
                for v in range(VOICES[name.rstrip("0123456789")]):
                    if mci(f'open "{path}" type mpegvideo alias bg_{name}_{v}', buf, 128, 0):
                        raise OSError("MCI open failed")
        except Exception:
            import winsound
            mode = "winsound"
        aliases = [f"bg_{n}_{v}" for n in self.files for v in range(VOICES[n.rstrip("0123456789")])]
        while True:
            name = self.q.get()
            if name is None:
                if mode == "mci":
                    mci("close all", None, 0, 0)
                return
            if isinstance(name, tuple):                        # ("vol", 0..1)
                if mode == "mci":
                    for a in aliases:
                        mci(f"setaudio {a} volume to {int(name[1] * 1000)}", None, 0, 0)
                continue
            if self.q.qsize() > 8 and name.startswith("tick"):
                continue                                       # falling behind: drop ticks, keep the big sounds
            if mode == "mci":
                kind = name.rstrip("0123456789")
                v = next_voice.get(name, 0)
                next_voice[name] = (v + 1) % VOICES[kind]
                mci(f"play bg_{name}_{v} from 0", None, 0, 0)
            elif not name.startswith("tick"):                  # winsound can't overlap: skip ticks
                winsound.PlaySound(self.files[name], winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)

    def play(self, name):
        if self.on and name in self.files:
            self.q.put(name)

    def tick(self, col):
        now = time.perf_counter()
        if now - self.last_tick.get(col, 0) > 0.15:            # about 6 ticks a second per column
            self.last_tick[col] = now
            self.play(f"tick{col}")

    def set_volume(self, v):
        """v from 0 to 1. Only the latest value matters, so drop stale ones."""
        self.volume = max(0.0, min(1.0, v))
        self.q.put(("vol", self.volume))

    def toggle(self):
        self.on = not self.on
        return self.on

    def close(self):
        self.q.put(None)
