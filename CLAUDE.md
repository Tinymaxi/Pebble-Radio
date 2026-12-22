# CLAUDE.md

Pebble Radio: a Raspberry Pi Zero W with a JustBoom Amp HAT and a PiJuice HAT that plays MP3s a few
seconds after power-on. The [README](README.md) tells the whole story.

## Commands

```bash
make                         # builds build/pebble-control and build/sounds
make test                    # both test files, about half a minute, on any computer
python3 tests/break_it.py    # breaks the programs on purpose, checks that the tests notice
python3 housing/build.py     # builds and checks the housing (needs solidcraft-cli)
```

## Rules

- **The fast start is the whole point.** Nothing may run before the chime except what the chime needs.
  `pebble-init` must always reach `exec /sbin/init`, however badly the sound goes.
- `pebble-control.c` uses nothing but libc and the kernel's headers; `pebble-upload` nothing but
  Python's standard library.
- Every change in behaviour gets a situation in `tests/test_control.py` or a test in
  `tests/test_song_page.py`, and a line in `tests/break_it.py`, which has to stay at 100 %.
- Times come from the radio's own notes in `/run/pebble/times`, in seconds since the kernel started.
  Read those before suspecting the hardware.
- P2 on the JustBoom has 3.3 V and 5 V right next to the signals. Measure with `pi/tools/blink-pins.sh`
  before anything is plugged in.
- The files in `housing/print` and `housing/cad` come from `housing/build.py`. Change the program, not
  the files.
- No home Wi-Fi names, passwords, addresses or real songs in this repository.
- Plain, short British English, in comments too.
