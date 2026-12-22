#!/usr/bin/env python3
"""Are the tests any good? Breaks the programs on purpose, one place at a time, and checks that the
tests notice every single one.

usage:   python3 tests/break_it.py
"""
import concurrent.futures
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
PI = os.path.join(HERE, "..", "pi")

# what is broken, the right line, the wrong line
CONTROL = [
    ("the song page opens after 2 s", "#define HOLD 3.0", "#define HOLD 2.0"),
    ("bigger volume steps", "#define STEP 6", "#define STEP 12"),
    ("too loud for the speaker", "#define LOUD 167", "#define LOUD 207"),
    ("never quite silent", "return v <= FAINT ? 0 : v - step;", "return v <= FAINT ? FAINT : v - step;"),
    ("shuts down after half a minute", "#define SLEEP_AFTER 300.0", "#define SLEEP_AFTER 30.0"),
    ("shuts down although plugged in", "&& (s >> 4 & 3) == 0", "&& 1"),
    ("shuts down with the switch on the JustBoom, too", "state == OFF && switch_place == ON_PIJUICE", "state == OFF"),
    ("louder and quieter swapped", "#define LOUDER_PIN 15\n#define QUIETER_PIN 14", "#define LOUDER_PIN 14\n#define QUIETER_PIN 15"),
    ("the switch works the wrong way round", "gnd & SWITCHED_ON ? ON : OFF", "gnd & SWITCHED_ON ? OFF : ON"),
    ("a flicker of the switch counts", "if (same >= 1)", "if (same >= 0)"),
    ("switches off when the pins can't be read", "if (s < 0)\n                s = state;", "if (s < 0)\n                s = OFF;"),
    ("plays although it is switched off", "        if (s >= 0)\n            state = s;", "        if (s >= 0)\n            state = ON;"),
    ("plays in workshop mode", "state = forced = OFF;", "forced = OFF;"),
    ("switched off means stopped, not paused", "kill(music, SIGSTOP);", "kill(music, SIGKILL);"),
    ("the next song also after the 3 s", "if (!volume_done && !hold_done)", "if (!volume_done)"),
    ("two signals to the player within a second", "&& now() > next_allowed", ""),
    ("both buttons are heard as louder", "if (held != BOTH && (ticks == 4", "if ((ticks == 4"),
    ("the buttons work while switched off", "if (turn && state != OFF && !page)", "if (turn && !page)"),
    ("the volume buttons work while the page is open", "if (turn && state != OFF && !page)", "if (turn && state != OFF)"),
    ("the music plays on while the page is open", "    stop_music();\n    if (volume", "    if (volume"),
    ("the music comes back while the page is open", "music == 0 && !no_songs && !page", "music == 0 && !no_songs"),
    ("the page's sounds as quiet as the music", "        set_volume(START);\n    sound(", "        ;\n    sound("),
    ("the volume stays up after the page", "    if (volume < START)\n        set_volume(volume);\n    return 1;", "    return 1;"),
    ("new songs only after a restart", "    list_songs();\n    if (system", "    if (system"),
    ("the first song on an empty card is ignored", "            no_songs = access(\"/run/pebble/list\", R_OK);\n", ""),
    ("the player is started again and again", "now() - started > 2", "now() - started > 0"),
    ("tries to play without songs", "if (state != OFF && !no_songs) {", "if (state != OFF) {"),
    ("songs in test mode", "        test_mode();", "        note(\"test\");"),
    ("a flicker makes a sound in test mode", "if (read_switch() == s) {", "if (s >= 0) {"),
    ("no sound for both buttons in test mode", "held == BOTH ? \"both\" : ", ""),
]
SONG_PAGE = [
    ("half songs stay on the card", "if n.startswith(\".upload-\") and n.endswith(\".part\"):", "if False:", "Songs"),
    ("songs land outside the music folder", ".split(\"/\")[-1]", "", "Songs"),
    ("anything can be uploaded", "or not name.lower().endswith(\".mp3\")", "", "Songs"),
    ("the content isn't checked", "if got == 0 and not is_mp3(b):", "if False:", "Songs"),
    ("names can be too long for the card", ".encode()) > 200:", ".encode()) > 2000:", "Songs"),
    ("a cut-off upload counts as complete", "if why is None and got == size:", "if why is None:", "Songs"),
    ("a cut-off upload leaves half a song", "            if os.path.exists(tmp):\n", "            if False:\n", "Songs"),
    ("fills the card to the last byte", "if size + KEEP_FREE > free:", "if False:", "Songs"),
    ("no ping for a new song", "bytes\")\n        sound(\"song\")", "bytes\")", "Songs"),
    ("other files can be deleted", "if not raw or clean(raw) != raw or not", "if not", "Songs"),
    ("the list is in the wrong order", "for n in sorted(os.listdir(MUSIC)):", "for n in sorted(os.listdir(MUSIC))[::-1]:", "Songs"),
    ("hidden files are listed", "if not n.startswith(\".\") and n", "if n", "Songs"),
    ("only IPv4", "Server.address_family = socket.AF_INET6\n        server = Server((\"::\", PORT), Page)", "raise OSError", "Songs"),
    ("\"Done\" does nothing", "            log(\"Done on the page\")\n            stop()", "            log(\"Done on the page\")", "Ending"),
    ("the buttons don't close it", "(log(\"told to stop\"), stop())", "log(\"told to stop\")", "Ending"),
    ("it never ends by itself", "t - last > IDLE)", "t - last > 1e9)", "Ending"),
    ("it ends too early", "t - last > IDLE)", "t - last > 0)", "Ending"),
    ("a slow upload is cut off", "if (not uploading and t - last > IDLE)", "if (t - last > IDLE)", "Ending"),
    ("the WiFi goes off before the page is closed", "    page_gone(wait=True)\n", "", "OwnWifi"),
    ("the WiFi may stay on", "for i in range(3):                 # it must", "for i in range(1):                 # it must", "OwnWifi"),
    ("it doesn't go back to the home WiFi", "    if home:  ", "    if False:  ", "OwnWifi"),
    ("only one try", "    for i in range(3):\n        if i:", "    for i in range(1):\n        if i:", "OwnWifi"),
    ("the last try is no different", "fresh_wifi(everything=i == 2)", "fresh_wifi(everything=False)", "OwnWifi"),
    ("the logbook doesn't say why", "            evidence()\n", "            pass\n", "OwnWifi"),
    ("the page stays open without a WiFi", "        end_page()                     # no WiFi", "        pass                           # no WiFi", "OwnWifi"),
    ("a ping although the WiFi isn't on", "    if ok and not page_gone():\n", "    if True:\n", "OwnWifi"),
    ("without a password the WiFi is repaired in vain", "no_profile = \"unknown connection\" in out", "no_profile = False", "OwnWifi"),
    ("everybody can read the logbook", "os.chmod(LOGBOOK, 0o600)", "os.chmod(LOGBOOK, 0o644)", "OwnWifi"),
    ("the logbook grows for ever", "> 400000:", "> 1 << 40:", "OwnWifi"),
    ("everybody can read the WiFi password", "os.fchmod(fd, 0o600)", "os.fchmod(fd, 0o644)", "WifiPassword"),
    ("the own WiFi starts by itself", "autoconnect=false", "autoconnect=true", "WifiPassword"),
    ("short passwords are accepted", "if not (8 <= len(pw) <= 63", "if not (1 <= len(pw) <= 63", "WifiPassword"),
    ("mistyped passwords are accepted", "if getpass.getpass(\"Once more: \") == pw:", "if getpass.getpass(\"Once more: \"):", "WifiPassword"),
    ("a backslash in the password breaks it", "pw.replace(\"\\\\\", \"\\\\\\\\\")", "pw", "WifiPassword"),
    ("a new password makes a second profile", "uid or uuid.uuid4()", "uuid.uuid4()", "WifiPassword"),
]


def noticed(program, variable, tests, right, wrong):
    """Runs the tests on a broken copy of the program. True if they fail, as they should."""
    with open(os.path.join(PI, program)) as f:
        text = f.read()
    if text.count(right) < 1:
        sys.exit("This line is no longer in %s, please update break_it.py: %s" % (program, right))
    with tempfile.TemporaryDirectory() as folder:
        broken = os.path.join(folder, program)
        with open(broken, "w") as f:
            f.write(text.replace(right, wrong, 1))
        run = subprocess.run([sys.executable, os.path.join(HERE, tests[0]), "-f", *tests[1:]], capture_output=True,
                             text=True, env=dict(os.environ, WARNINGS="-w", **{variable: broken}), timeout=300)
    if "error: " in run.stderr and "pebble-control.c:" in run.stderr:
        sys.exit("This broken version does not even compile:\n" + run.stderr)
    return run.returncode != 0


def main():
    jobs = [(what, ("pebble-control.c", "PEBBLE_CONTROL", ["test_control.py"], right, wrong))
            for what, right, wrong in CONTROL]
    jobs += [(what, ("pebble-upload", "PEBBLE_UPLOAD", ["test_song_page.py", tests], right, wrong))
             for what, right, wrong, tests in SONG_PAGE]
    missed = 0
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for (what, _), result in zip(jobs, pool.map(lambda job: noticed(*job[1]), jobs)):
            missed += not result
            print("noticed" if result else "MISSED ", what, flush=True)
    print("\n%d of %d broken versions noticed" % (len(jobs) - missed, len(jobs)))
    sys.exit(missed > 0)


if __name__ == "__main__":
    main()
