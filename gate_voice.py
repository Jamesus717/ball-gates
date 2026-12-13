"""Short voice-over for the 1v1 title card ("Factorial Ball, versus 20 Fibonacci Balls! Who wins?").

Free, no accounts, no keys. Tries in order:
    edge-tts   Microsoft's online neural voices (pip install edge-tts; needs the internet, no sign-up)
    SAPI       the voices built into Windows (offline, always there on Windows 10/11)
and if both fail the video just has no voice (the title card still shows the text).
Set BALLGATES_TTS=edge, sapi or off to force one.

The result is a mono 22050 Hz WAV (what gate_video.mix_audio wants), cached in the temp folder
by text, so re-rendering a race doesn't speak it again.
"""
import asyncio
import hashlib
import os
import subprocess
import tempfile
import time
import wave

import imageio_ffmpeg

RATE = 22050
VERSION = 2              # bump after changing a voice setting so cached clips are remade
FOLDER = os.path.join(tempfile.gettempdir(), "ball_gates_voice")
EDGE_VOICE = "en-US-AndrewNeural"
SAPI_VOICES = ["Microsoft Zira Desktop", "Microsoft David Desktop", "Microsoft Hazel Desktop"]
TRIM = "silenceremove=start_periods=1:start_threshold=-45dB"
FLAGS = getattr(subprocess, "CREATE_NO_WINDOW", 0)

SAPI_SCRIPT = r"""
Add-Type -AssemblyName System.Speech
$s = New-Object System.Speech.Synthesis.SpeechSynthesizer
foreach ($v in $env:BG_VOICE_NAMES.Split('|')) { try { $s.SelectVoice($v); break } catch {} }
$s.Rate = 2
$f = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(22050, [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen, [System.Speech.AudioFormat.AudioChannel]::Mono)
$s.SetOutputToWaveFile($env:BG_VOICE_OUT, $f)
$s.Speak($env:BG_VOICE_TEXT)
$s.Dispose()
"""


def seconds(path):
    with wave.open(path) as w:
        return w.getnframes() / w.getframerate()


def to_wav(src, dst):
    """Any audio file -> mono 22050 Hz 16-bit WAV, trimmed of silence at both ends."""
    r = subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", src,
                        "-af", f"{TRIM},areverse,{TRIM},areverse",
                        "-ac", "1", "-ar", str(RATE), "-sample_fmt", "s16", dst],
                       creationflags=FLAGS, timeout=60)
    return r.returncode == 0 and os.path.exists(dst)


def edge(text, out):
    import edge_tts                                         # optional: only needed for this engine
    mp3 = out + ".mp3"
    for attempt in range(3):                                # the online service fails now and then: retry
        try:
            asyncio.run(asyncio.wait_for(edge_tts.Communicate(text, EDGE_VOICE, rate="+8%").save(mp3), 30))
            break
        except Exception:
            if attempt == 2:
                raise
            time.sleep(3)
    ok = to_wav(mp3, out)
    os.remove(mp3)
    return ok


def sapi(text, out):
    raw = out + ".raw.wav"
    env = dict(os.environ, BG_VOICE_TEXT=text, BG_VOICE_OUT=raw, BG_VOICE_NAMES="|".join(SAPI_VOICES))
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", SAPI_SCRIPT],
                       env=env, creationflags=FLAGS, timeout=60, capture_output=True)
    ok = r.returncode == 0 and os.path.exists(raw) and to_wav(raw, out)
    if os.path.exists(raw):
        os.remove(raw)
    return ok


ENGINES = {"edge": edge, "sapi": sapi}


def speak(text):
    """(wav path, seconds, engine name) for text, or None if no engine works."""
    want = os.environ.get("BALLGATES_TTS", "").lower()
    if want == "off":
        return None
    os.makedirs(FOLDER, exist_ok=True)
    for name in ([want] if want in ENGINES else list(ENGINES)):
        out = os.path.join(FOLDER, hashlib.sha1(f"{VERSION}|{name}|{text}".encode()).hexdigest()[:16] + ".wav")
        try:
            if os.path.exists(out) or ENGINES[name](text, out):
                return out, seconds(out), name
        except Exception as e:                              # no package, no internet, no voices: try the next
            print(f"voice: {name} failed ({type(e).__name__}: {str(e)[:80]})")
        if os.path.exists(out) and os.path.getsize(out) < 1000:
            os.remove(out)
    print("voice: no text-to-speech available, the title card stays silent")
    return None


if __name__ == "__main__":
    import sys
    print(speak(" ".join(sys.argv[1:]) or "Factorial Ball, versus 20 Fibonacci Balls! Who wins?"))
