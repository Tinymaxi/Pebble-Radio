#!/usr/bin/env python3
"""Tests the real pebble-control in a pretend radio: what does it do, and when?

The program is compiled unchanged, but the pins, the PiJuice, the sound card, the other programs and
the clock are pretended by pretend_radio/radio.c. There, time only passes while the program sleeps,
so even "switched off for 3 hours" takes only a moment.

usage:   python3 tests/test_control.py [-v]
"""
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
RADIO = os.path.join(HERE, "pretend_radio")
PROGRAM = os.environ.get("PEBBLE_CONTROL", os.path.join(HERE, "..", "pi", "pebble-control.c"))


# ---- What happens to the radio: lists of (time, what, value) ---------------------------------

def on(time, where="switch"):
    return [(time, where, 1)]


def off(time, where="switch"):
    return [(time, where, 0)]


def press(button, time, seconds=0.1):
    return [(time, button, 1), (time + seconds, button, 0)]


def both(time, seconds):
    return press("louder", time, seconds) + press("quieter", time, seconds)


def command(time, word):
    return [(time, "command", word)]


def music_ends(time):
    return [(time, "music_ends", 1)]


def page_ends(time):
    return [(time, "page_ends", 1)]


# ---- What the radio should do: lists of (action, earliest, latest) ---------------------------

def at(time, *actions, within=0.3):
    return [(action, time, time + within) for action in actions]


START = at(4, "volume 149", "chime", "play")
SILENT_START = at(4, "volume 149")
TEST_MODE_START = at(4, "volume 149", "chime")

PAGE_OPENS = at(13, "sound upload-on", "page opens")                     # both held from second 10 on
PAGE_OPENS_MUSIC_STOPS = at(13, "stop music") + PAGE_OPENS

# "Quieter" held from second 10 on: 3 dB per step, from -44 dB on 6 dB, then silence.
DOWN_TO_SILENCE = at(10, "volume 143") + [
    step for i, volume in enumerate((137, 131, 125, 119, 107, 95, 83, 0))
    for step in at(10.6 + 0.3 * i, "volume %d" % volume, within=0.5)]


def page_closes(time):
    return at(time, "new list", "sound upload-off", within=0.2)


# ---- The situations --------------------------------------------------------------------------

NO_SETTING = "-"                        # /etc/pebble-switch does not exist
ON_JUSTBOOM = ""                        # it exists: the switch is on the JustBoom
ON_PIJUICE = "IO2"
QUIET, TEST_MODE = "q", "b"

# name, what happens, what the radio should do; and if needed: setting, modes, end (seconds)
SITUATIONS = [
    # The switch
    ("no switch set up yet: just plays, whatever the switch pin does",
     off(0) + on(10) + off(20), START, NO_SETTING),
    ("on at the start, off and on again",
     on(0) + off(10) + on(20), START + at(10, "pause") + at(20, "go on")),
    ("the same with an empty line in the settings file",
     on(0) + off(10) + on(20), START + at(10, "pause") + at(20, "go on"), "\n"),
    ("off at the start: silent until it is switched on",
     off(0) + on(10), SILENT_START + at(10, "play")),
    ("off for 3 hours on battery: stays awake and comes back",
     on(0) + off(10) + on(10810), START + at(10, "pause") + at(10810, "go on"), ON_JUSTBOOM, "", 12000),
    ("the PiJuice's pin does not matter",
     on(0) + off(0, "io2") + on(10, "io2") + off(20) + off(25, "io2") + on(30, "io2"), START + at(20, "pause")),
    ("a flicker of 50 ms does not count",
     on(0) + off(10) + on(10.05), START),
    ("the pins can't be read for 5 seconds: nothing changes",
     on(0) + on(10, "broken") + off(15, "broken") + off(20), START + at(20, "pause")),

    # The switch on the PiJuice instead, where it can wake the Pi
    ("switch on the PiJuice, off for 5 minutes on battery: shuts down",
     on(0, "io2") + off(10, "io2"), START + at(10, "pause") + at(310, "sleep", within=1), ON_PIJUICE, "", 1000),
    ("the same with a line end in the settings file",
     on(0, "io2") + off(10, "io2"), START + at(10, "pause") + at(310, "sleep", within=1), "IO2\n", "", 1000),
    ("switch on the PiJuice with the plug in: never shuts down",
     on(0, "io2") + on(0, "plug") + off(10, "io2") + on(10810, "io2"),
     START + at(10, "pause") + at(10810, "go on"), ON_PIJUICE, "", 12000),
    ("switch on the PiJuice: the JustBoom's pin does not matter",
     on(0, "io2") + on(10) + off(20), START, ON_PIJUICE),
    ("switch on the PiJuice: off and on, both volume buttons, then off for good",
     on(0, "io2") + off(10, "io2") + on(20, "io2") + press("louder", 30) + press("quieter", 32) + off(50, "io2"),
     START + at(10, "pause") + at(20, "go on") + at(30, "volume 155") + at(32, "volume 149") + at(50, "pause")
     + at(350, "sleep", within=1), ON_PIJUICE, "", 1000),

    # The buttons
    ("louder, one press", on(0) + press("louder", 10), START + at(10, "volume 155")),
    ("quieter, one press", on(0) + press("quieter", 10), START + at(10, "volume 143")),
    ("louder held for 5 s: stops at the limit",
     on(0) + press("louder", 10, 5),
     START + at(10, "volume 155") + at(10.5, "volume 161", within=1) + at(10.8, "volume 167", within=1.2)),
    ("both buttons: next song when they are let go, no change in volume",
     on(0) + press("louder", 10, 0.5) + press("quieter", 10.08, 0.52), START + at(10.6, "next")),
    ("both pressed twice within a second: one song further, because two signals would end the player",
     on(0) + both(10, 0.3) + both(10.7, 0.2), START + at(10.3, "next")),
    ("switched off: the buttons do nothing",
     off(0) + press("louder", 10) + both(12, 1), SILENT_START),
    ("quieter held: down in steps to silence, and nothing more after that",
     on(0) + press("quieter", 10, 6) + press("quieter", 20), START + DOWN_TO_SILENCE),
    ("louder again out of silence, press by press, up to the limit",
     on(0) + press("quieter", 10, 6) + [event for i in range(16) for event in press("louder", 20 + i)],
     START + DOWN_TO_SILENCE + [step for i, volume in enumerate((83, 95, 107, 119, 125, 131, 137, 143, 149, 155, 161, 167))
                                for step in at(20 + i, "volume %d" % volume)], ON_JUSTBOOM, "", 60),
    ("silent, switched off and on again: stays silent and goes on",
     on(0) + press("quieter", 10, 6) + off(20) + on(30),
     START + DOWN_TO_SILENCE + at(20, "pause") + at(30, "go on")),

    # The music
    ("the last song is over: starts again from the top",
     on(0) + music_ends(20), START + at(20, "play")),
    ("the player gives up at once: tried again only after 2 seconds",
     on(0) + music_ends(20) + music_ends(20.3), START + at(20, "play") + at(22, "play", within=0.4)),
    ("no songs on the card: only the chime",
     on(0) + off(0, "songs"), at(4, "volume 149", "chime")),

    # The song page
    ("both held for 3.5 s: the song page opens, the music stops, no next song",
     on(0) + press("louder", 10, 3.6) + press("quieter", 10.05, 3.55), START + PAGE_OPENS_MUSIC_STOPS),
    ("the page closes by itself: new list, closing sound, music again 2 s later",
     on(0) + both(10, 3.5) + page_ends(30),
     START + PAGE_OPENS_MUSIC_STOPS + page_closes(30) + at(32, "play", within=0.4)),
    ("both held again: the page closes",
     on(0) + both(10, 3.5) + both(20, 3.5),
     START + PAGE_OPENS_MUSIC_STOPS + at(23, "page told to stop") + at(23, "new list", "sound upload-off", within=0.4)
     + at(25, "play", within=0.5)),
    ("held for 6 s to close the page: the music is back before they are let go, and no song is skipped",
     on(0) + both(10, 3.5) + both(20, 6),
     START + PAGE_OPENS_MUSIC_STOPS + at(23, "page told to stop") + at(23, "new list", "sound upload-off", within=0.4)
     + at(25, "play", within=0.5)),
    ("the page while switched off: no music afterwards",
     off(0) + both(10, 3.5) + page_ends(20), SILENT_START + PAGE_OPENS + page_closes(20)),
    ("switched on while the page is open: music only after it has closed",
     off(0) + both(10, 3.5) + on(15) + page_ends(30),
     SILENT_START + PAGE_OPENS + page_closes(30) + at(32, "play", within=0.4)),
    ("the first song arrives on an empty card: the music starts when the page has closed",
     on(0) + off(0, "songs") + both(10, 3.5) + on(25, "songs") + page_ends(30),
     at(4, "volume 149", "chime") + PAGE_OPENS + page_closes(30) + at(32, "play", within=0.4)),
    ("louder held, then quieter too for 3 s: volume first, then the page",
     on(0) + press("louder", 10, 4.5) + press("quieter", 11, 3.5),
     START + at(10, "volume 155") + at(10.7, "volume 161", within=0.4)
     + at(14, "stop music", "sound upload-on", "page opens")),
    ("both held for 2.5 s: only the next song, no page",
     on(0) + both(10, 2.5), START + at(12.5, "next")),
    ("silent, then the page: its sounds at normal volume, the music silent again afterwards",
     on(0) + press("quieter", 10, 6) + both(20, 3.5) + page_ends(40),
     START + DOWN_TO_SILENCE + at(23, "stop music", "volume 149", "sound upload-on", "page opens")
     + page_closes(40) + at(40, "volume 0", within=0.2) + at(42, "play", within=0.4), ON_JUSTBOOM, "", 60),
    ("one step quieter, then the page opened and closed with the buttons: both sounds at normal volume",
     on(0) + press("quieter", 8) + both(10, 3.5) + both(20, 3.5),
     START + at(8, "volume 143") + at(13, "stop music", "volume 149", "sound upload-on", "page opens")
     + at(23, "page told to stop") + at(23, "new list", "sound upload-off", "volume 143", within=0.4)
     + at(25, "play", within=0.5), ON_JUSTBOOM, "", 60),
    ("the volume buttons while the page is open: nothing happens",
     on(0) + both(10, 3.5) + press("louder", 20) + press("quieter", 22, 3) + page_ends(30),
     START + PAGE_OPENS_MUSIC_STOPS + page_closes(30) + at(32, "play", within=0.4), ON_JUSTBOOM, "", 60),

    # Workshop mode and test mode
    ("workshop mode: silent although switched on, until it is told 'auto'",
     on(0) + command(10, "auto"), SILENT_START + at(10, "play"), ON_JUSTBOOM, QUIET),
    ("workshop mode for 3 hours on battery: stays awake and silent",
     on(0), SILENT_START, ON_JUSTBOOM, QUIET, 12000),
    ("commands instead of buttons: louder, next, off, auto",
     on(0) + command(10, "louder") + command(12, "next") + command(14, "off") + command(20, "auto"),
     START + at(10, "volume 155") + at(12, "next") + at(14, "pause") + at(20, "go on")),
    ("test mode: the chime although quiet, a sound for each button and the switch, never a song",
     off(0) + press("louder", 10, 0.3) + press("quieter", 12, 0.3) + press("louder", 14, 0.6)
     + press("quieter", 14.05, 0.55) + on(20) + off(25),
     TEST_MODE_START + at(10.3, "sound louder") + at(12.3, "sound quieter") + at(14.6, "sound both")
     + at(20, "sound on", within=0.1) + at(25, "sound off", within=0.1), NO_SETTING, QUIET + TEST_MODE),
    ("test mode with the switch on the PiJuice: only that one counts",
     off(0, "io2") + on(10, "io2") + off(15, "io2") + on(20),
     TEST_MODE_START + at(10, "sound on", within=0.1) + at(15, "sound off", within=0.1), ON_PIJUICE, QUIET + TEST_MODE),
    ("test mode: a flicker of 25 ms makes no sound",
     off(0) + on(10) + off(10.025), TEST_MODE_START, ON_JUSTBOOM, TEST_MODE),
    ("test mode: a button held for 3 s makes one sound, when it is let go",
     press("louder", 10, 3), TEST_MODE_START + at(13, "sound louder"), ON_JUSTBOOM, TEST_MODE),
    ("test mode: already switched on at the start: no sound until the switch changes",
     on(0), TEST_MODE_START, ON_JUSTBOOM, TEST_MODE),
    ("test mode: both held for 3 s opens the song page, without the sound for both",
     both(10, 3.5) + page_ends(20),
     TEST_MODE_START + at(13, "sound upload-on", "page opens", within=0.2) + at(20, "new list", "sound upload-off", within=0.1),
     NO_SETTING, TEST_MODE),
]


class PretendRadio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.radio = os.path.join(folder.name, "pretend-radio")
        warnings = os.environ.get("WARNINGS", "-Wall -Wextra -Werror").split()
        build = [os.environ.get("CC", "cc"), "-O1", *warnings, "-I", RADIO]
        if not sys.platform.startswith("linux"):
            build += ["-I", os.path.join(RADIO, "linux_headers")]
        program = os.path.join(folder.name, "program.o")
        subprocess.run(build + ["-include", "redirect.h", "-c", PROGRAM, "-o", program], check=True)
        subprocess.run(build + [os.path.join(RADIO, "radio.c"), program, "-o", cls.radio], check=True)

    def check(self, name, events, expected, setting=ON_JUSTBOOM, modes="", end=40):
        events = "; ".join("%.3f %s %s" % event for event in sorted(events, key=lambda event: event[0]))
        run = subprocess.run([self.radio, setting, modes, str(end), events], capture_output=True, text=True, timeout=20)
        self.assertEqual((run.returncode, run.stderr), (0, ""))
        done = [(float(line.split(" ", 1)[0]), line.split(" ", 1)[1]) for line in run.stdout.splitlines()]
        self.assertEqual([action for _, action in done], [action for action, _, _ in expected], "\n" + run.stdout)
        for (time, action), (_, earliest, latest) in zip(done, expected):
            self.assertTrue(earliest <= time <= latest, "%r at %.2f instead of %.2f to %.2f\n%s"
                            % (action, time, earliest, latest, run.stdout))


def as_test(situation):
    def test(self):
        self.check(*situation)
    test.__doc__ = situation[0]
    return test


for number, situation in enumerate(SITUATIONS, 1):
    setattr(PretendRadio, "test_%02d" % number, as_test(situation))

if __name__ == "__main__":
    unittest.main()
