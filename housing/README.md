# The housing

![The radio cut in half: front cover, speaker, amplifier, battery, PiJuice and Pi Zero W, one close behind the other, with a button and the eye on top](../images/cut.png)

82 × 82 × 76 mm, as small as the parts allow. The boards, the switch and the buttons all hang on the
back, which slides in from behind as one unit. The front cover and the speaker share the same four
screws.

## Printing

| File | On the bed | Time | PLA |
|---|---|---|---|
| [`front.stl`](print/front.stl) | Face down | 1 h 15 min | 11 g |
| [`body.stl`](print/body.stl) | Speaker opening down | 4 h 48 min | 54 g |
| [`back.stl`](print/back.stl) | Rear wall down | 1 h 27 min | 17 g |
| [`nut-keys.stl`](print/nut-keys.stl) | Heads down | 56 min | 8 g |

Nothing needs supports, and the files already lie the right way round. Mine are PLA from a 0.4 mm
nozzle at 215 °C, in 0.2 mm layers with 25 % gyroid infill, and slow: 70 mm/s at most. The body and
the back have nine walls, so that the plastic around the inserts and in the eye comes out solid. Two
are enough for the front.

**Holes.** My printer makes them about half a millimetre too small, so they are drawn half a
millimetre bigger. For another printer that is one number, `HOLE` at the top of
[`housing.py`](housing.py). The holes for the inserts have their own, found with a test bar.

**The skin over the front's four screw holes** is there on purpose. The recess for the screw head is
wider than the hole and lies on the bed, so the printer needs something to start the hole on. Push the
screw through it.

## Screws and inserts

| Where | Screw | Goes into |
|---|---|---|
| Cover and speaker, onto the body | 4 × M3 × 7 | Ensat-SH 309 M3 inserts in the front of the body |
| Back, one on each side | 2 × M3, 5 to 7 mm | The same inserts, in the sides of the back |
| Boards, onto the back | 4 × M2.5 | The boards' brass standoffs |

These inserts cut their own thread into a plain hole, so there is no soldering iron involved. Between
the front ones and the speaker's opening there is only about 1.2 mm of plastic: turn them in slowly.

## Putting it together

1. Turn the six inserts in.
2. Mount the switch and the buttons in the back, wires first.
3. Screw the boards onto the back.
4. Stick insulating tape between the amplifier and the speaker's magnet. There is only about 1.5 mm
   of air.
5. Slide the back into the body and fasten it with the two screws at the sides.
6. Connect the speaker through the front opening, then screw on the speaker and the cover together.

**Keys for the nuts.** The nuts of the switch and the buttons sit so deep in their bays that no
spanner gets there, so step 2 needs tools of its own. They are turned with a 13 mm spanner. Two sizes
of each are included, because nobody can say beforehand how much a printed hexagon shrinks: try the
one with one dot first.

![Two tall keys for the switch and two short ones for the buttons, open at the front](../images/nut-keys.png)

## Hanging it up

The eye is 8 mm thick and made for a small carabiner. The sums for a pull of 10 kg, many times what
the radio weighs: at most 11 MPa in the eye, and in the housing around it 25 MPa along the layers and
16 MPa across them. PLA takes roughly 50 along and 25 to 30 across. That is arithmetic, though.
Nobody has hung 10 kg on it.

## Changing it

The design is a program. [`housing.py`](housing.py) and [`nut_keys.py`](nut_keys.py) hold the
dimensions, [`drawing.py`](drawing.py) the drawing commands, and

```bash
python3 housing/build.py
```

builds everything with SolidCraft's command line tool and checks it:

```
pebble-radio: collisions: none
  front     82.0 x 82.0 x 4.2 mm, open edges: none
  body      82.0 x 82.0 x 71.3 mm, open edges: none
  back      69.8 x 61.1 x 15.0 mm, open edges: none
nut-keys: collisions: none
  nut-keys  69.1 x 14.1 x 25.4 mm, open edges: none
pulling out the back: nothing catches
```

The speaker, the boards, the battery, the switch and the buttons are in there as simple stand-ins,
which is what makes the collision check worth something. For any other CAD program there are STEP files
in [`cad/`](cad).

The spiral of holes in the front comes from the same place as the one in a sunflower: every hole is
turned by the golden angle against the one before.
