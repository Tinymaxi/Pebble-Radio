# Pebble Radio

A music player the size of a fist. Plug it in and it plays: no screen, no app, no account, just a
switch, two buttons and a speaker, in a housing from my own 3D printer.

Inside is a Raspberry Pi Zero W, a computer that normally takes a minute and a half to start. This
one plays its first note **4.7 seconds** after the Linux kernel wakes up, and the first song two
seconds later. The rest of the system loads behind the music, where nobody notices.

<p align="center">
  <img src="images/radio-front.jpg" width="49%" alt="The radio from the front: a purple cover with a spiral of holes, a white body, and a carabiner in the eye on top">
  <img src="images/radio-back.jpg" width="49%" alt="The radio from behind: a switch, a red and a green button, each in its own bay, and slots for the warm air">
</p>

*The finished radio, front and back. The eye on top takes a carabiner, so it can hang on a bag.*

[![tests](https://github.com/Tinymaxi/Pebble-Radio/actions/workflows/tests.yml/badge.svg)](https://github.com/Tinymaxi/Pebble-Radio/actions/workflows/tests.yml)

| Switch or button | What happens |
|---|---|
| Switch | Music on, music paused |
| Louder, quieter | 3 dB per press; hold to keep going, all the way down to silence |
| Both buttons, briefly | Next song |
| Both buttons, 3 seconds | The radio opens its own Wi-Fi, with a page for adding songs from a phone |

---

## Starting fast

![Seconds until the first sound: 46.0 with the player as an ordinary service, 54.5 with the player started first, 4.7 with the missing driver loaded as well](images/start-time.svg)

The Pi isn't slow because playing music is hard. It's slow because the music has to wait for
everybody else: Bluetooth, the disk manager, the network, the daily updates. So the job was to let
it jump the queue.

1. **Switch off what a radio doesn't need**, and start the player as an ordinary service. The
   untouched system took 1 min 32 s to get ready; now the first sound came after 46 seconds.
2. **Move the player to the front.** [`pebble-init`](pi/pebble-init) is now the very first program
   the kernel starts, before systemd. It loads the amplifier's drivers, starts the player in the
   background and only then hands over to the normal system. The result: 54.5 seconds. *Slower.*
3. **Read the kernel's log.** The amplifier's driver was waiting for its power supply. To the
   kernel that is a device of its own, with a driver called `fixed`, and the normal system only
   gets round to that one near the end. One more word in one line of the script, and the first
   sound comes after 4.7 seconds.

If the sound ever fails, nothing else does: after about 8 seconds at the latest the normal system
starts, whatever the music is doing.

---

## How it works

```mermaid
flowchart LR
    kernel([Linux kernel]) --> init["<b>pebble-init</b><br/>loads the drivers"]
    init -- "at once" --> player["<b>pebble-player</b><br/>lists the songs"]
    init -- "once the chime plays" --> systemd["<b>systemd</b><br/>the normal system"]
    player --> control["<b>pebble-control</b><br/>switch, buttons, volume"]
    control --> mpg123["<b>mpg123</b><br/>plays the songs"]
    control -- "both buttons, 3 s" --> upload["<b>pebble-upload</b><br/>own Wi-Fi, song page"]
```

[`pebble-control`](pi/pebble-control.c) is the radio itself. It is one file of C that runs before
almost anything else is there, so it needs nothing but the kernel, ALSA's command line tools and
`mpg123`. [`pebble-upload`](pi/pebble-upload) is Python, with nothing but the standard library, and
only runs while somebody adds songs.

A few details that took some thought:

- **Two buttons, three meanings.** Nobody presses two buttons at exactly the same moment. So a
  single one only counts after 0.2 seconds, or when it is let go, and pressing both never makes the
  volume jump first.
- **No half songs.** An upload goes into a hidden file and gets its real name only once it is
  complete and safely on the card. A lost connection or a pulled plug leaves nothing behind in the list.
- **As little root as possible.** Port 80 needs root, the page doesn't: right after opening the port
  it carries on as the owner of the music folder. Only the part that switches the Wi-Fi stays root.
- **Three chances for the Wi-Fi.** If it doesn't start, the radio restarts its driver, then the
  network manager as well, and writes down what it saw, so that I can read later what went wrong.
- **A limit for the enthusiastic.** The speaker takes 3 W, so the volume stops at −20 dB.

---

## Adding songs

Hold both buttons for three seconds. Four rising notes, and after five to ten seconds a ping: the
Wi-Fi *Pebble Radio* is on. Join it with a phone (it has a password), open `http://pebble.local`, and
add or delete songs. The radio pings for each one that has arrived.

<p align="center">
  <img src="images/song-page.png" width="270" alt="The song page on a phone: a list of songs with their sizes, a button to add more, and two uploads with progress bars">
</p>

*(The songs in the picture are made up. Any resemblance to real hits would be nice.)*

*Done*, both buttons again, or ten minutes without use, and the page and its Wi-Fi are gone. The
radio makes its list anew and plays on. For the rest of the day nothing of all this is running, so
it costs no start-up time either.

The first version used the Wi-Fi at home. That was less to build, but the Pi's tiny antenna sits
underneath two other boards, and in my room the page didn't load. With its own Wi-Fi the phone only
has to be near the radio, not the radio near the router.

---

## Hardware

| Part | Job |
|---|---|
| Raspberry Pi Zero W v1.1 | The computer |
| JustBoom Amp HAT v1.1 | The amplifier, running from the Pi's 5 V |
| PiJuice HAT | Takes the micro USB plug, and has room for a battery |
| Speaker, 78 mm, 4 Ω, 3 W | There is only one, so everything is mixed to mono |
| Toggle switch, two push-buttons | On and off, louder and quieter |
| Four brass standoffs | Not optional. Without them the amplifier board bent down and shorted the Pi. Twice. |

### Wiring

<p align="center"><img src="images/wiring.svg" width="620" alt="Where the switch and the two buttons plug into the JustBoom's 12 pins"></p>

The switch and the buttons plug into the JustBoom's 12-pin header, P2. Each one simply connects its
pin to earth, and the Pi's own pull-up resistors do the rest, so there isn't a single extra part.

| P2, seen with the 40 pins at the top | Signal | Goes to |
|---|---|---|
| Upper row, 1st from the left | GPIO23 | Switch, one outer leg |
| Upper row, 2nd | GND | Both buttons |
| Upper row, 4th | GPIO14 (TX) | Quieter |
| Upper row, 5th | GPIO15 (RX) | Louder |
| Lower row, 5th | GND | Switch, middle leg |
| Lower row, 2nd and 6th | 3.3 V and 5 V | **Nothing, ever** |

> **Measure before you plug.** The first pin table was the wrong way round, so the switch neatly
> connected 5 V to earth. The PiJuice cut the power, the Pi survived, and I now ask the hardware
> instead: [`blink-pins.sh`](pi/tools/blink-pins.sh) moves the three inputs up and down, and a
> multimeter shows which pins they really are. [`check-buttons.py`](pi/tools/check-buttons.py) then
> shows live what every press does.

---

## The housing

![Exploded view: front cover, speaker, body with the eye, amplifier, PiJuice with battery, Raspberry Pi Zero W, and the back with the switch and the buttons](images/exploded.png)

82 × 82 × 76 mm, three parts, printed without supports. It is the seventh version, and 40 % smaller
than the sixth.

It wasn't drawn with a mouse, it is a program: [`housing.py`](housing/housing.py) holds every
dimension, the CAD program SolidCraft builds it, and [`build.py`](housing/build.py) checks that
nothing collides and that the back, with all the boards on it, slides out without catching anywhere.
The STL, STEP and SolidCraft files are in [`housing/`](housing), together with print settings,
screws and assembly.

---

## Tests

```bash
make test
```

The radio's program normally needs a Pi, an amplifier, a PiJuice and somebody who presses buttons.
[`tests/pretend_radio`](tests/pretend_radio) stands in for all four: the real program is compiled
against a pretend clock, pretend pins and a pretend sound card. Waiting five minutes for something
to happen then takes no time at all, and the tests run on any computer.

- **46 situations for the radio**, from "a flicker of 50 ms does not count" to "the pins can't be
  read for 5 seconds: nothing changes".
- **32 tests for the song page**, with real uploads: odd file names, cut-off connections, a full
  card, and a Wi-Fi that refuses to start.
- **65 deliberate mistakes.** [`break_it.py`](tests/break_it.py) tests the tests: it breaks the
  programs one place at a time and checks that somebody complains. The first round found two gaps
  in the tests. They are closed.

---

## What went wrong

The pins and the 54.5 seconds you know already. Two more:

- **The Wi-Fi that wasn't guilty.** The radio's own Wi-Fi didn't show up, so the Wi-Fi chip was the
  suspect. The radio notes down everything that happens, and those notes had the answer all along:
  not one button press had ever arrived. Reading them first would have been quicker.
- **The front with missing lines.** On its first print a quarter of the lines simply weren't there.
  Counting in the G-code showed why: on 3,532 of 3,917 trips the nozzle travelled without pulling
  the plastic back first, leaked on the way and arrived empty. Now it's 0 trips, and the front is
  the one in the photo.

---

## Layout

```
Pebble-Radio/
├── pi/                     What runs on the radio
│   ├── pebble-init         The first program the kernel starts
│   ├── pebble-player       Waits for the amplifier, lists the songs
│   ├── pebble-control.c    Music, switch, buttons, volume
│   ├── pebble-upload       The radio's own Wi-Fi and the song page
│   ├── make-sounds.py      Makes the chime and all the other sounds
│   ├── boot/               The Pi's start-up settings
│   └── tools/              Finding pins with a meter, watching the buttons
├── tests/                  Run on any computer, without the radio
├── housing/                The printed parts, as a program and as files
└── docs/setup.md           From an empty card to the first chime
```

To build one yourself, start with [docs/setup.md](docs/setup.md) and [housing/](housing).

## Still to do

- [ ] Fit the battery. It's ordered, and the housing already has room for it.
- [ ] Write-protect the memory card, so that pulling the plug can never hurt it.
- [ ] Play more than MP3.

## How it was made

The idea, the choice of parts, the wiring, the measuring, the printing and the assembly are mine, and
so is every decision about what the radio does and how it looks. The programs, the tests and the CAD
scripts were written by [Claude Code](https://claude.com/claude-code), to my instructions: I said what
I wanted, tried it on the real thing, and came back with what was wrong with it, multimeter in hand.

## License

MIT — see [LICENSE](LICENSE).
