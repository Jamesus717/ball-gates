"""Turn a saved race (races/*.json) into a 1080x1920 MP4 with sound (YouTube Shorts size).

    python gate_video.py races/race_2026-12-04_153012.json

gates.py runs this in the background when you press V. It replays the race
exactly (same seed, fixed steps), draws every frame at 60 fps with the same
renderer as the game (gate_draw.py), mixes the game's sounds in at the right
moments and encodes with ffmpeg (from the imageio-ffmpeg package).
Screen lag can't get into the video.

Slow-mo finishes run at half speed with a real in-between frame for every step
(the balls drawn half way), so they stay a smooth 60 fps. A 1v1 race (gate_duels.py)
opens with its title card read out by gate_voice.py (silent if no voice is available).
"""
import array
import json
import os
import subprocess
import sys
import wave

import imageio_ffmpeg

import gate_voice
from gate_draw import Show, sound_name
from gate_sim import DT, H, W, Race
from gate_sounds import RATE, build as build_sounds

FPS = round(1 / DT)
TAIL = 3.5            # seconds to keep filming after the placings appear
MAX_SECONDS = 600     # give up on races longer than this
INTRO = 3.0           # seconds of "pick 1, 2, 3 or 4" + 3-2-1 countdown before the drop
VOLUME = 0.8
SLOW_GAP = 0.6        # 1st and 2nd finishing closer than this get a slow-mo finish
SLOW_BEFORE = 1.2     # race seconds of slow-mo before the first finish...
SLOW_AFTER = 0.3      # ...and after the second
PHOTO = 0.2           # gaps up to this are called a photo finish on screen
TICK_STEPS = [0, 2, 4, 7, 9, 12]   # semitones the bounce ticks rise by on each gate down: the race climbs in pitch
VOICE_AT = 0.15       # seconds into a 1v1 when the voice starts
VOICE_GAIN = 1.0


def load_wav(path):
    with wave.open(path) as w:
        a = array.array("h")
        a.frombytes(w.readframes(w.getnframes()))
    return a


def pitched(clip, p):
    """clip played p times faster (higher), by resampling."""
    return array.array("h", (clip[int(i * p)] for i in range(int(len(clip) / p))))


def mix_audio(sound_events, seconds, out_path, voice=None):
    """sound_events: [(seconds, sound name, pitch)]. voice: a WAV to lay in at VOICE_AT."""
    files = build_sounds()
    clips = {(n, 1.0): load_wav(p) for n, p in files.items()}
    n = int(seconds * RATE) + 1
    track = array.array("f", bytes(4 * n))
    events = [(t, name, p, VOLUME) for t, name, p in sound_events]
    if voice:
        clips[("voice", 1.0)] = load_wav(voice)
        events.append((VOICE_AT, "voice", 1.0, VOICE_GAIN))
    for t, name, p, gain in events:
        if (name, p) not in clips:
            clips[(name, p)] = pitched(clips[(name, 1.0)], p)
        clip, start = clips[(name, p)], int(t * RATE)
        end = min(n, start + len(clip))
        for i in range(start, end):
            track[i] += clip[i - start] * gain
    pcm = array.array("h", (max(-32767, min(32767, int(s))) for s in track))
    with wave.open(out_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm.tobytes())


def finish_times(data):
    """Race seconds of the first two finishes. Races are deterministic, so a quick headless run
    tells us in advance (or the saved results do)."""
    if "results" in data:
        return sorted(r["time"] for r in data["results"])[:2]
    race = Race.from_dict(data)
    while not race.placed and race.t < MAX_SECONDS:
        race.step()
    return sorted(l.done_at for l in race.lanes if l.done_at is not None)[:2]


def slow_window(data):
    """(start, end, label) in race seconds for the slow-mo finish, or None if the finish isn't close."""
    times = finish_times(data)
    if len(times) < 2 or times[1] - times[0] > SLOW_GAP:
        return None
    label = "PHOTO FINISH!" if times[1] - times[0] <= PHOTO else "SLOW MO"
    return times[0] - SLOW_BEFORE, times[1] + SLOW_AFTER, label


def sound_of(kind, i, g):
    """(sound name, pitch) for a race event, or None."""
    name = sound_name(kind, i, g)
    if not name:
        return None
    return name, 2 ** (TICK_STEPS[min(g, 5)] / 12) if kind == "tick" else 1.0


# formats with their own simulation and drawing: format -> (module, sim class, show class)
SIMS = {"rings": ("gate_rings", "Rings", "RingsShow"),
        "mystery": ("gate_mystery", "Mystery", "MysteryShow"),
        "sorting": ("gate_sorting", "Sorting", "SortingShow"),
        "floatrings": ("gate_rings", "FloatRings", "FloatRingsShow"),
        "focus": ("gate_focus", "Focus", "FocusShow"),
        "flood": ("gate_flood", "Flood", "FloodShow"),
        "galton": ("gate_galton", "Galton", "GaltonShow"),
        "ramps": ("gate_ramps", "Ramps", "RampsShow"),
        "chaos": ("gate_chaos", "Chaos", "ChaosShow"),
        "pendwave": ("gate_pendwave", "PendWave", "PendWaveShow"),
        "jumps": ("gate_jumps", "Jumps", "JumpsShow"),
        "harmono": ("gate_harmono", "Harmono", "HarmonoShow"),
        "ants": ("gate_ants", "Ants", "AntsShow"),
        "frost": ("gate_frost", "Frost", "FrostShow"),
        "shark": ("gate_shark", "Shark", "SharkShow"),
        "sandpile": ("gate_sandpile", "Sandpile", "SandpileShow"),
        "collatz": ("gate_collatz", "Collatz", "CollatzShow"),
        "primes": ("gate_primes", "Primes", "PrimesShow"),
        "butterfly": ("gate_butterfly", "Butterfly", "ButterflyShow"),
        "forks": ("gate_forks", "Forks", "ForksShow"),
        "fireflies": ("gate_fireflies", "Fireflies", "FirefliesShow")}


def render(json_path, intro=INTRO):
    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)
    own = SIMS.get(data.get("format"))
    if own:
        import importlib
        mod = importlib.import_module(own[0])
        race, slow = getattr(mod, own[1]).from_dict(data), None
    else:
        race = Race.from_dict(data)
        slow = slow_window(data)
    mp4 = json_path[:-5] + ".mp4"
    tmp_video, tmp_audio = mp4 + ".video.mp4", mp4 + ".audio.wav"
    duel, voice = None if own else race.extra.get("duel"), None
    if duel and intro:                                   # the title card lasts as long as the voice reading it
        spoken = gate_voice.speak(duel["voice"])
        if spoken:
            voice = spoken[0]
            intro = max(intro, VOICE_AT + spoken[1] + 0.5)
            print(f"voice-over: {spoken[2]}, {spoken[1]:.1f}s")
        else:
            intro = max(intro, 3.5)                      # silent: a little longer to read it
    show = getattr(mod, own[2])(race, intro) if own else Show(race, intro, beeps=not duel)
    sounds = [] if intro else [(0.0, "go", 1.0)]
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    enc = subprocess.Popen([ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                            tmp_video], stdin=subprocess.PIPE, creationflags=flags)
    frames, end_frame = 0, None
    try:
        while True:
            show.slow = slow[2] if slow and slow[0] <= race.t <= slow[1] else None
            enc.stdin.write(show.frame().tobytes())
            frames += 1
            if end_frame is not None and frames >= end_frame:
                break
            if race.t > MAX_SECONDS:
                print(f"race still going after {MAX_SECONDS}s: video stops there")
                break
            if show.slow:                                        # half speed: step, then draw the half-way frame first
                events = show.advance(fx_dt=DT / 2)
                enc.stdin.write(show.frame(alpha=0.5).tobytes())
                frames += 1
                show.update_fx(DT / 2)
                at = (frames - 1) * DT                           # the half-way frame is where the hit shows
            else:
                events = show.advance()
                at = frames * DT
            for kind, i, g in events:
                s = sound_of(kind, i, g)
                if s:
                    sounds.append((at, *s))
            if show.done and end_frame is None:
                end_frame = frames + int(TAIL * FPS)
            if frames % (FPS * 5) == 0:
                print(f"{race.t:.0f}s rendered", flush=True)
    finally:
        enc.stdin.close()
        enc.wait()
    if enc.returncode:
        raise SystemExit("ffmpeg failed encoding the frames")
    seconds = frames / FPS
    mix_audio(sounds, seconds, tmp_audio, voice)
    r = subprocess.run([ffmpeg, "-y", "-loglevel", "error", "-i", tmp_video, "-i", tmp_audio, "-c:v", "copy",
                        "-c:a", "aac", "-b:a", "160k", "-shortest", mp4], creationflags=flags)
    for p in (tmp_video, tmp_audio):
        if os.path.exists(p):
            os.remove(p)
    if r.returncode:
        raise SystemExit("ffmpeg failed adding the sound")
    with open(json_path, encoding="utf-8") as f:                # add results if the game hadn't finished yet
        data = json.load(f)
    if "results" not in data and race.placed:               # (same for formats with their own sim)
        data = race.to_dict()
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    print(f"saved {mp4} ({seconds:.1f}s)")


if __name__ == "__main__":
    if len(sys.argv) != 2 or not sys.argv[1].endswith(".json"):
        raise SystemExit(__doc__)
    render(os.path.abspath(sys.argv[1]))
