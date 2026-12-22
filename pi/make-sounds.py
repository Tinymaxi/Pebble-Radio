#!/usr/bin/python3
"""Makes the radio's own sounds: the start-up chime, the song page's signals and the test mode's beeps.

usage:   python3 make-sounds.py <folder>
"""
import math
import struct
import sys
import wave

RATE = 48000
PEAK = 10000                           # loudness of the beeps, of 32767 at most


def tone(frequency, seconds):
    """A sine tone. It fades in and out within 6 ms, otherwise it would click."""
    n, fade = int(RATE * seconds), int(RATE * 0.006)
    return [PEAK * min(1, i / fade, (n - i) / fade) * math.sin(2 * math.pi * frequency * i / RATE)
            for i in range(n)]


def notes(*tones, gap=0.0):
    """Several tones (frequency, seconds) after each other, with a short pause in between."""
    out = []
    for i, (frequency, seconds) in enumerate(tones):
        out += ([0] * int(RATE * gap) if i else []) + tone(frequency, seconds)
    return out


def chime():
    """Four bell-like notes, C E G C, which ring on over each other for 1.5 seconds."""
    n = int(RATE * 1.5)
    out = [0.0] * n
    for frequency, start in ((523.25, 0), (659.25, 0.16), (783.99, 0.32), (1046.5, 0.48)):
        first = int(start * RATE)
        for i in range(first, n):
            t = (i - first) / RATE
            swell = min(1, t / 0.008) * math.exp(-t * 4.5)
            out[i] += swell * (math.sin(2 * math.pi * frequency * t) + 0.25 * math.sin(4 * math.pi * frequency * t))
    loudest = max(map(abs, out))
    return [v / loudest * 20000 * min(1, (n - i) / 2400) for i, v in enumerate(out)]


SOUNDS = {
    "chime": chime(),
    # The song page: it opens, it has closed, a song has arrived (or its WiFi is on).
    "upload-on": notes((784, 0.07), (988, 0.07), (1175, 0.07), (1568, 0.16), gap=0.02),
    "upload-off": notes((1568, 0.07), (1175, 0.07), (988, 0.07), (784, 0.16), gap=0.02),
    "song": notes((1568, 0.06), (2093, 0.1), gap=0.04),
    # Test mode: one for each button, for both together, and for the switch.
    "louder": tone(1320, 0.12),
    "quieter": tone(660, 0.12),
    "both": notes((660, 0.1), (1320, 0.1), gap=0.05),
    "on": notes((523, 0.09), (659, 0.09), (784, 0.12)),
    "off": notes((784, 0.09), (659, 0.09), (523, 0.12)),
}

for name, samples in SOUNDS.items():
    with wave.open("%s/%s.wav" % (sys.argv[1], name), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<hh", int(v), int(v)) for v in samples))
