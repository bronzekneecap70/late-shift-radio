"""Make test DJ audio with the local Kokoro model (stand-in for ElevenLabs / edge-tts).
Each segment is spoken alone, then joined with natural pauses."""
import sys, numpy as np, soundfile as sf
from kokoro_onnx import Kokoro

M = "/home/claude/models/"
k = Kokoro(M + "kokoro-v1.0.onnx", M + "voices-v1.0.bin")

OPENING = [
    ("Well... good evening, Middle Georgia.", 0.45),
    ("It's just after eleven o'clock, and you're on the Late Shift.", 0.35),
    ("I'm Ray Dean.", 0.30),
    ("The coffee's hot, and the phone lines are open.", 0.50),
    ("Now, if you're driving I seventy-five tonight,", 0.20),
    ("if you're working the night shift,", 0.20),
    ("or if you just can't sleep,", 0.25),
    ("pull up a chair. Stay a while.", 0.40),
    ("Here's Alan Jackson.", 0.0),
]

def render(segments, voice, speed, out):
    parts = []
    sr = 24000
    for text, pause in segments:
        audio, sr = k.create(text, voice=voice, speed=speed, lang="en-us")
        parts.append(audio)
        parts.append(np.zeros(int(sr * pause), dtype=audio.dtype))
    sf.write(out, np.concatenate(parts), sr)

if __name__ == "__main__":
    voice, speed, out = sys.argv[1], float(sys.argv[2]), sys.argv[3]
    which = sys.argv[4] if len(sys.argv) > 4 else "opening"
    if which == "opening":
        render(OPENING, voice, speed, out)
    else:
        render([(which, 0.0)], voice, speed, out)
