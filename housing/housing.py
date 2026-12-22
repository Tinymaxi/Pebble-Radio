#!/usr/bin/env python3
"""The radio's housing as a program: it lists the commands that build the housing in SolidCraft.

There are three printed parts, Front, Body and Back, and a simple stand-in for everything that goes
inside (Ref_...), so that collisions can be checked. All sizes are in mm:

    x   the width; 0 is the middle of the speaker
    d   the depth; 0 is the front of the radio
    z   the height; 0 is the middle of the speaker

build.py runs it. On its own it prints the commands as JSON.
"""
import json
import math

from drawing import (box, commands, cylinder_d, cylinder_x, cylinder_z, do, extrude, outline, round_edges,
                     rounded_rectangle)

# ---- Holes ----------------------------------------------------------------------------------

HOLE = 0.5                              # my printer makes holes about this much smaller than drawn

# Ensat-SH 309 M3 inserts cut their own thread into a plain hole. A test bar with six holes showed
# which sizes work best on my printer; they are drawn with the shrinking already in them.
INSERT = 4.6                            # upright holes, in the front of the body
INSERT_DEPTH = 8.3
INSERT_CHAMFER = 0.8                    # at the mouth, so that the insert sits straight at the start
INSERT_LYING = 4.4                      # in the sides of the back: these lie down while printing
INSERT_LYING_MOUTH = 7.0

# ---- From the front to the back -------------------------------------------------------------

GRILLE = 3.4                            # the inside of the front cover, on the speaker's metal frame
FRAME = 1.2                             # thickness of that frame
BODY_FRONT = GRILLE + FRAME
STANDOFFS = GRILLE + 69.5               # the ends of the boards' brass standoffs: 68 mm behind the
                                        # frame as measured, plus 1.5 mm of air behind the magnet
REAR_WALL = 3.0
REAR = STANDOFFS + REAR_WALL

# The front is as big as the speaker, the rear as small as the boards allow. In between the sides
# taper, and the top goes down in one plane.
TAPER_START = BODY_FRONT + 4.4
SIDES_END = STANDOFFS - 34.2
TOP_END = STANDOFFS - 24

# ---- Outlines -------------------------------------------------------------------------------

FRONT_HALF = 41.0                       # the front is a square of 82 mm
FRONT_RADIUS = 24.0
WALL = 2.4
BOARD_X = -0.3                          # middle of the boards: the memory card sticks out on one side
BOARD_BOTTOM = -FRONT_HALF + WALL + 0.8
REAR_TOP = BOARD_BOTTOM + 59.7
REAR_HALF = 36.7
REAR_RADIUS = 6.4
TOP_AT_SIDES_END = FRONT_HALF + (REAR_TOP - FRONT_HALF) * (SIDES_END - TAPER_START) / (TOP_END - TAPER_START)

# ---- Speaker --------------------------------------------------------------------------------

SPEAKER_SCREW = 29.7                    # from the middle; its frame has long holes for 58 to 60 mm
SPEAKER_SCREWS = [(-SPEAKER_SCREW, -SPEAKER_SCREW), (SPEAKER_SCREW, -SPEAKER_SCREW),
                  (-SPEAKER_SCREW, SPEAKER_SCREW), (SPEAKER_SCREW, SPEAKER_SCREW)]
SPEAKER_OPENING = 77.65                 # for a round metal edge of exactly 77 mm
SCREW_HEAD = 1.45                       # depth of the recess for a screw head in the front cover
SKIN = 0.2                              # one printed layer over that recess; the screw goes through it

# ---- Controls, on top at the back -----------------------------------------------------------

BAY = 17.13                             # width of the three bays
SWITCH_BAY, LOUDER_BAY, QUIETER_BAY = 18.93, 0.0, -18.93
NICHE_FRONT = STANDOFFS - 12
NICHE_HALF = 29.3
BUTTON_WALL = 2.1                       # the wall the buttons go through; with 3.5 their nuts didn't fit


def above_boards(z):
    """A height that was measured from the lower edge of the boards."""
    return BOARD_BOTTOM + z


BUTTON_CEILING = above_boards(47.9)
BUTTON_FLOOR = BUTTON_CEILING + BUTTON_WALL
SWITCH_CEILING = above_boards(40.6)
SWITCH_FLOOR = SWITCH_CEILING + 2.0
CONTROLS = [("Switch", 18.6, STANDOFFS - 3.5, 6.3, SWITCH_CEILING),     # name, x, d, diameter, z
            ("ButtonLouder", LOUDER_BAY, STANDOFFS - 4.15, 7.3, BUTTON_CEILING),
            ("ButtonQuieter", QUIETER_BAY, STANDOFFS - 4.15, 7.3, BUTTON_CEILING)]

USB_X = BOARD_X + 20.0
USB_FRONT = STANDOFFS - 22.8
USB_HALF = 7.25

# The two screws that hold the back in the body
SIDE_SCREW_D = STANDOFFS - 3.7
SIDE_SCREW_Z = above_boards(35.4)

STANDOFF_HOLES = [(BOARD_X + side * 29, above_boards(z)) for side in (-1, 1) for z in (3.5, 26.5)]


# ---- Body: the shell, with the eye for a carabiner on top -----------------------------------

def shell(name, inset, inset_front):
    """The outside of the body (inset 0), or the room inside it."""
    f = FRONT_HALF - inset_front
    bottom = -FRONT_HALF + inset
    rounded_rectangle(name + "A", TAPER_START, f, -FRONT_HALF + inset_front, f, FRONT_RADIUS - inset_front)
    rounded_rectangle(name + "M", SIDES_END, REAR_HALF - inset, bottom, TOP_AT_SIDES_END - inset, REAR_RADIUS - inset)
    rounded_rectangle(name + "E", TOP_END, REAR_HALF - inset, bottom, REAR_TOP - inset, REAR_RADIUS - inset)
    do("solid.loft", sections=[{"sketch": name + "A"}, {"sketch": name + "M"}], operation="new",
       name=name + "Taper", body_name=name)
    do("solid.loft", sections=[{"sketch": name + "M"}, {"sketch": name + "E"}], operation="join",
       targets=[name], name=name + "Slope")
    rounded_rectangle(name + "Rear", TOP_END, REAR_HALF - inset, bottom, REAR_TOP - inset, REAR_RADIUS - inset)
    extrude(name + "Rear", REAR + (1 if inset else 0) - TOP_END, "join", name + "Box", name)


def speaker_posts():
    """The plastic around the four inserts. The speaker's round edge needs some of its room."""
    height = INSERT_DEPTH + 1.5
    middle = SPEAKER_SCREW + .4         # a little further out than the insert, where there is more room
    for i, (x, z) in enumerate(SPEAKER_SCREWS, 1):
        cylinder_d(f"SpeakerPost{i}", 10.0, TAPER_START - 1, BODY_FRONT + height,
                   math.copysign(middle, x), math.copysign(middle, z), "new", body=f"SpeakerPost{i}")
        cylinder_d(f"PostTrim{i}", SPEAKER_OPENING - .1, TAPER_START - 2, BODY_FRONT + height + 1, 0, 0,
                   "cut", f"SpeakerPost{i}")
    do("solid.combine", target="Cavity", tools=[f"SpeakerPost{i}" for i in range(1, 5)], operation="cut",
       name="SpeakerPosts")


def eye():
    """A fin on top for a 3.5 mm carabiner. It uses the free wedge behind the front, right above the
    centre of weight. Inside, a beam from wall to wall carries the load to the sides."""
    hole, rim, thickness = 3.75, 4.5, 8.0       # radius of the hole, plastic around it
    top, d = FRONT_HALF - .4, 38.5              # just below the edge of the front; depth of the hole
    outer = hole + rim
    z = top - outer

    def roof(d):
        return FRONT_HALF + (REAR_TOP - FRONT_HALF) * (d - TAPER_START) / (TOP_END - TAPER_START)

    def ceiling(d):
        return (FRONT_HALF - 1.8) + ((TOP_AT_SIDES_END - WALL - FRONT_HALF + 1.8)
                                     * (d - TAPER_START) / (SIDES_END - TAPER_START))

    end, sink, q = d + outer, 1.2, outer * math.sqrt(.5)
    outline("EyeFinSk", "YZ", -thickness / 2,
            [(TAPER_START - 1, top), (d, top), (end, z), (end, roof(end) - sink),
             (TAPER_START + 2, roof(TAPER_START + 2) - sink), (TAPER_START - 1, FRONT_HALF - 2 - sink)],
            arc_from=1, arc_through=(d + q, z + q))
    extrude("EyeFinSk", thickness, "new", "EyeFin", body="EyeFin")
    round_edges("EyeSoft", "EyeFin", 2, *[(s * thickness / 2, 25, top) for s in (-1, 1)])
    cylinder_x("EyeHole", 2 * hole + HOLE, -thickness / 2 - 1, thickness / 2 + 1, 1, d, z, "cut", "EyeFin")
    round_edges("EyeHoleSoft", "EyeFin", 2, *[(s * thickness / 2, d, z + hole + HOLE / 2) for s in (-1, 1)])
    do("solid.combine", target="Body", tools=["EyeFin"], operation="join", name="EyeOnBody")

    start, rear_ceiling, beam_end = 34.0, REAR_TOP - WALL + .2, TOP_END + .6
    outline("EyeBeamSk", "YZ", -FRONT_HALF - 1,
            [(start, ceiling(start)), (start + ceiling(start) - rear_ceiling, rear_ceiling),          # 45 degrees
             (beam_end, rear_ceiling), (beam_end, FRONT_HALF + 2), (start, FRONT_HALF + 2)])
    extrude("EyeBeamSk", 2 * FRONT_HALF + 2, "cut", "EyeBeam", "Cavity")


def body():
    shell("Body", 0, 0)
    rounded_rectangle("BodyFront", BODY_FRONT, FRONT_HALF, -FRONT_HALF, FRONT_HALF, FRONT_RADIUS)
    extrude("BodyFront", TAPER_START - BODY_FRONT, "join", "BodyFront", "Body")
    round_edges("SoftRearEdge", "Body", 1.2, (REAR_HALF, REAR, -10))

    shell("Cavity", WALL, 1.8)
    rounded_rectangle("Rebate", STANDOFFS, REAR_HALF - WALL + .8, -FRONT_HALF + WALL - .8, REAR_TOP - WALL + .8,
                      REAR_RADIUS - WALL + .8)
    extrude("Rebate", REAR_WALL + 1, "join", "RebateForBack", "Cavity")
    speaker_posts()
    cylinder_d("SpeakerOpening", SPEAKER_OPENING, BODY_FRONT - 1, TAPER_START + .5, 0, 0, "join", "Cavity")
    eye()
    box("SdGroove", REAR_HALF - WALL - 1, REAR_HALF - WALL + 1.0, REAR - 13.6, REAR + 1,
        BOARD_BOTTOM + 6.3, BOARD_BOTTOM + 20.7, "join", "Cavity")      # the memory card slides along here
    do("solid.combine", target="Body", tools=["Cavity"], operation="cut", name="Hollow")

    for i, (x, z) in enumerate(SPEAKER_SCREWS, 1):
        cylinder_d(f"SpeakerInsert{i}", INSERT, BODY_FRONT - 1, BODY_FRONT + INSERT_DEPTH, x, z, "cut", "Body")
        cylinder_d(f"InsertMouth{i}", INSERT + 2 * (INSERT_CHAMFER + 1), BODY_FRONT - 1, BODY_FRONT + INSERT_CHAMFER,
                   x, z, "cut", "Body", end_diameter=INSERT)

    box("NicheOpening", -NICHE_HALF, NICHE_HALF, NICHE_FRONT - .2, REAR + 1, REAR_TOP - 8, REAR_TOP + 1, "cut", "Body")
    box("UsbOpening", USB_X - USB_HALF, USB_X + USB_HALF, USB_FRONT, NICHE_FRONT, REAR_TOP - 6, REAR_TOP + 1,
        "cut", "Body")
    round_edges("UsbCorners", "Body", 2, *[(USB_X + s * USB_HALF, USB_FRONT, REAR_TOP - 1) for s in (-1, 1)])

    for name, side in (("Left", -1), ("Right", 1)):
        where = (side, SIDE_SCREW_D, SIDE_SCREW_Z)
        cylinder_x("SideScrew" + name, 3.4 + HOLE, REAR_HALF - 5, REAR_HALF + 1, *where, "cut", "Body")
        cylinder_x("SideScrewHead" + name, 7.2 + HOLE, REAR_HALF - 1.25, REAR_HALF + 1, *where, "cut", "Body")

    height = (REAR_TOP - .6, REAR_TOP + 1)
    for name, x in (("Plus", LOUDER_BAY), ("Minus", QUIETER_BAY)):      # + and - in front of the buttons
        box("Mark" + name, x - 3.2, x + 3.2, STANDOFFS - 21.2, STANDOFFS - 19.6, *height, "cut", "Body")
        if name == "Plus":
            box("MarkPlus2", x - .8, x + .8, STANDOFFS - 23.6, STANDOFFS - 17.2, *height, "cut", "Body")


# ---- Back: carries the boards, the switch and the buttons -----------------------------------

def back():
    rounded_rectangle("BackIn", NICHE_FRONT, REAR_HALF - WALL - .2, -FRONT_HALF + WALL + .2, REAR_TOP - WALL - .2,
                      REAR_RADIUS - WALL - .2)
    extrude("BackIn", STANDOFFS - NICHE_FRONT, "new", "Back", body="Back")
    box("BackTop", -NICHE_HALF + .2, NICHE_HALF - .2, NICHE_FRONT, REAR, REAR_TOP - 9, REAR_TOP, "join", "Back")
    rounded_rectangle("BackPlate", STANDOFFS, REAR_HALF - WALL + .6, -FRONT_HALF + WALL - .6, REAR_TOP - WALL + .6,
                      REAR_RADIUS - WALL + .6)
    extrude("BackPlate", REAR_WALL, "join", "Plate", "Back")

    beside_switch = SWITCH_BAY - BAY / 2 - 1.8
    box("RoomLow", -40, 40, NICHE_FRONT - 1, STANDOFFS, -FRONT_HALF, SWITCH_CEILING, "cut", "Back")
    box("RoomButtons", -40, beside_switch, NICHE_FRONT - 1, STANDOFFS, SWITCH_CEILING - 1, BUTTON_CEILING,
        "cut", "Back")
    box("RoomRear", -24.5, beside_switch, STANDOFFS - .5, STANDOFFS + 1, above_boards(31.6), BUTTON_CEILING,
        "cut", "Back")
    box("RoomRearSwitch", beside_switch + 1.8, 25.6, STANDOFFS - .5, STANDOFFS + 1, above_boards(31.0), SWITCH_CEILING,
        "cut", "Back")
    for name, x, floor in (("Switch", SWITCH_BAY, SWITCH_FLOOR), ("Louder", LOUDER_BAY, BUTTON_FLOOR),
                           ("Quieter", QUIETER_BAY, BUTTON_FLOOR)):
        box("Bay" + name, x - BAY / 2, x + BAY / 2, NICHE_FRONT + 2, REAR + 1, floor, REAR_TOP + 1, "cut", "Back")
    round_edges("SoftFins", "Back", 5, *[(s * (SWITCH_BAY - BAY / 2 - .9), REAR, REAR_TOP) for s in (-1, 1)])
    for name, x, d, diameter, z in CONTROLS:
        cylinder_z(name + "Hole", diameter + HOLE, z - 1, z + 5, x, d, "cut", "Back")

    # Blocks for the two side screws. The holes go right through, so that the chips can fall out.
    for name, side in (("Left", -1), ("Right", 1)):
        top = SWITCH_CEILING + (.5 if side > 0 else 0)
        for part, x0, z0, z1 in (("Block", 25.8, SIDE_SCREW_Z - 3.5, top),
                                 ("BlockLow", 26.8, SIDE_SCREW_Z - 4.6, SIDE_SCREW_Z - 3)):
            left, right = sorted((side * x0, side * 34.1))
            box(part + name, left, right, STANDOFFS - 8.5, STANDOFFS, z0, z1, "join", "Back")
        cylinder_x("CaseInsert" + name, INSERT_LYING, 25, 35, side, SIDE_SCREW_D, SIDE_SCREW_Z, "cut", "Back")
        mouth = [round(q, 4) for q in (side * 34.1, SIDE_SCREW_D, SIDE_SCREW_Z + INSERT_LYING / 2)]
        do("solid.chamfer", edges=[mouth], distance=round((INSERT_LYING_MOUTH - INSERT_LYING) / 2, 4), body="Back",
           name="InsertLeadIn" + name)

    for i, (x, z) in enumerate(STANDOFF_HOLES, 1):
        cylinder_d(f"StandoffHole{i}", 2.9 + HOLE, STANDOFFS - 1, REAR + 1, x, z, "cut", "Back")

    do("sketch.create", plane="XZ", offset=STANDOFFS - 1, name="VentSk")
    for k in range(-2, 3):
        x = BOARD_X + k * 6
        do("sketch.slot.overall", p0=[x, -above_boards(6.5)], p1=[x, -above_boards(23.5)], width=2.2)
    do("sketch.finish")
    extrude("VentSk", REAR_WALL + 2, "cut", "Vents", "Back")


# ---- Front: a flat cover with a spiral of holes ---------------------------------------------

def front():
    f = FRONT_HALF
    rounded_rectangle("GrilleSk0", 0, f, -f, f, FRONT_RADIUS)
    extrude("GrilleSk0", GRILLE + .8, "new", "Front", body="Front")
    do("solid.chamfer", edges=[[f, 0, 0]], distance=1.5, body="Front", name="SoftFrontEdge")
    rounded_rectangle("FlangeRoom", GRILLE, f - 1.5, -f + 1.5, f - 1.5, FRONT_RADIUS - 1.5)
    extrude("FlangeRoom", 2, "cut", "FlangeRoom", "Front")
    cylinder_d("ConeRoom", 76, 1.5, GRILLE + 1, 0, 0, "cut", "Front")   # 1.9 mm for the moving cone
    for i, (x, z) in enumerate(SPEAKER_SCREWS, 1):
        cylinder_d(f"ScrewHole{i}", 3.4, SCREW_HEAD + SKIN, GRILLE + 1, x, z, "cut", "Front")
        cylinder_d(f"ScrewHead{i}", 7.2, -1, SCREW_HEAD, x, z, "cut", "Front")

    # Each hole is turned by the golden angle against the one before, like the seeds of a sunflower.
    golden_angle = math.pi * (3 - math.sqrt(5))
    do("sketch.create", plane="XZ", offset=-1, name="GrilleSk")
    n = 0
    while (r := 2.95 * math.sqrt(n + .5)) <= 33.5:
        angle = n * golden_angle
        do("sketch.circle.center", center=[round(r * math.cos(angle), 4), round(r * math.sin(angle), 4)], radius=1.9)
        n += 1
    do("sketch.finish")
    extrude("GrilleSk", 4, "cut", "SpiralGrille", "Front")


# ---- Stand-ins for the real parts -----------------------------------------------------------

def on_boards(name, x0, x1, d0, d1, z0, z1, target=None):
    """A part on a board; x is measured from the end with the USB socket, z from the lower edge."""
    box(name, BOARD_X + 32.5 - x1, BOARD_X + 32.5 - x0, d0, d1, above_boards(z0), above_boards(z1),
        "join" if target else "new", target, None if target else name)


def board(name, d0, d1, height):
    rounded_rectangle(name + "Sk", d0, 32.5, above_boards(0), above_boards(height), 3, BOARD_X)
    extrude(name + "Sk", d1 - d0, "new", name, body=name)


def speaker():
    """The frame is a square with round sides: its radius at some angles, as measured."""
    measured = [(0, 39.0), (9, 39.2), (18, 40.2), (27, 41.6), (33, 43.0), (39, 45.0), (45, 45.6)]
    points = []
    for i in range(72):
        angle = 360 * i / 72
        a = angle % 90
        a = min(a, 90 - a)
        for (a0, r0), (a1, r1) in zip(measured, measured[1:]):
            if a0 <= a <= a1:
                r = r0 + (r1 - r0) * (a - a0) / (a1 - a0)
        points.append([round(r * math.cos(math.radians(angle)), 4), round(-r * math.sin(math.radians(angle)), 4)])
    do("sketch.create", plane="XZ", offset=GRILLE, name="FlangeSk")
    do("sketch.spline.fit_point", points=points, periodic=True)
    for x, z in SPEAKER_SCREWS:
        do("sketch.circle.center", center=[x, -z], radius=2.2)
    do("sketch.finish")
    extrude("FlangeSk", FRAME, "new", "Ref_Flange", body="Ref_Flange", profiles=[{"point": [0, 0]}])
    cylinder_d("Ref_Basket", 77.0, BODY_FRONT, GRILLE + 5, 0, 0, "new", body="Ref_Basket")
    cylinder_d("Ref_BasketCone", 77.0, GRILLE + 5, GRILLE + 15, 0, 0, "join", "Ref_Basket", end_diameter=46)
    cylinder_d("Ref_Magnet", 46, GRILLE + 15, GRILLE + 25.5, 0, 0, "new", body="Ref_Magnet")
    for i, (x, z) in enumerate(SPEAKER_SCREWS, 1):
        cylinder_d(f"Ref_SpkHead{i}", 6.8, SCREW_HEAD - 1.25, SCREW_HEAD, x, z, "new", body=f"Ref_SpkHead{i}")


def boards():
    """From the back: standoffs 6 mm, Pi Zero, a gap of 11.1, PiJuice, a gap of 10.4, JustBoom."""
    zero, pijuice, justboom = STANDOFFS - 7.5, STANDOFFS - 18.6, STANDOFFS - 30.6

    board("Ref_JustBoom", justboom - 1.6, justboom, 56.5)
    parts = [(6.1, 16.8, 11.2, 42.5, 56.5), (17.8, 23.4, 10.2, 48, 56), (25.6, 36.6, 10.6, 48, 56.2),
             (45.5, 57.4, 10.6, 48, 56.2), (17, 29, 10.4, 31, 43), (36, 48, 10.4, 31, 43), (8, 16, 10.4, 21, 29),
             (55.5, 63.5, 10.4, 21, 29)]
    for i, (x0, x1, height, z0, z1) in enumerate(parts, 1):
        on_boards(f"Ref_JbPart{i}", x0, x1, justboom - 1.6 - height, justboom - 1.6, z0, z1, "Ref_JustBoom")

    board("Ref_PiJuice", pijuice - 1.6, pijuice, 56.5)
    for name, x0, x1, d0, d1, z0, z1 in [
            ("Ref_PjP3", 27.2, 42.4, pijuice - 10.1, pijuice - 1.6, 52.6, 55.1),
            ("Ref_PjJ2", 57.4, 64, pijuice - 10.1, pijuice - 1.6, 20.9, 35),
            ("Ref_PjHeader", 6.8, 58.2, pijuice, pijuice + 8.5, 1.5, 6.5),
            ("Ref_PjDip", 18, 23.1, pijuice, pijuice + 4.2, 42, 49.6),
            ("Ref_PjJ3", 47.5, 52.5, pijuice, pijuice + 3, 41.2, 54.1),
            ("Ref_PjParts", 2, 56, pijuice, pijuice + 1.7, 9, 41),
            ("Ref_UsbSocket", 7.6, 16.4, pijuice, pijuice + 2.7, 51.3, 56.9)]:
        on_boards(name, x0, x1, d0, d1, z0, z1, "Ref_PiJuice")
    on_boards("Ref_Battery", 4, 56, pijuice - 1.6 - 7.5, pijuice - 1.9, 8, 50)

    board("Ref_PiZero", zero, zero + 1.5, 30)
    for name, x0, x1, d0, d1, z0, z1 in [
            ("Ref_ZeroHeader", 6.8, 58.2, zero - 2.5, zero, 1, 6),
            ("Ref_ZeroPorts", 6.5, 58.5, zero - 3.2, zero, 24, 31),
            ("Ref_ZeroPins", 7.5, 57.5, zero + 1.5, zero + 3.2, 1.5, 5.5),
            ("Ref_SdCard", -2.3, 12, zero - 1.6, zero, 7, 20),
            ("Ref_ZeroCamera", 60.5, 65.5, zero - 1.6, zero, 6.5, 23.5)]:
        on_boards(name, x0, x1, d0, d1, z0, z1, "Ref_PiZero")

    for i, (x, z) in enumerate(STANDOFF_HOLES, 1):
        cylinder_d(f"Ref_Standoff{i}", 5.4, STANDOFFS - 6, STANDOFFS, x, z, "new", body=f"Ref_Standoff{i}")
        cylinder_d(f"Ref_StandoffScrew{i}", 4.7, REAR, REAR + 1.8, x, z, "new", body=f"Ref_StandoffScrew{i}")
    for name, side in (("Left", -1), ("Right", 1)):
        cylinder_x("Ref_SideScrew" + name, 6.8, REAR_HALF - 1.25, REAR_HALF, side, SIDE_SCREW_D, SIDE_SCREW_Z, "new",
                   body="Ref_SideScrew" + name)
    # The plug, everywhere it can be: nobody plugs it in exactly the same way twice.
    on_boards("Ref_UsbPlug", 12 - 5.75, 13 + 5.75, STANDOFFS - 22.4, STANDOFFS - 12.1, 60, 82)


def switch_and_buttons():
    _, x, d, _, z = CONTROLS[0]
    box("Ref_Switch", x - 6.45, x + 6.45, d - 4, d + 4, z - 9.6, z, "new", body="Ref_Switch")
    for k in (-4.7, 0, 4.7):
        box(f"Ref_SwPin{int(k * 10) + 50}", x + k - .6, x + k + .6, d - .4, d + .4, z - 14, z - 9.6,
            "join", "Ref_Switch")
    cylinder_z("Ref_SwThread", 5.8, z, z + 4.6, x, d, "join", "Ref_Switch")
    cylinder_z("Ref_SwNut", 9.0, z + 2, z + 4, x, d, "join", "Ref_Switch")
    lean = math.radians(12)
    do("solid.cylinder", diameter=3, height=15.2, base=[x, d, z + 4], axis=[math.sin(lean), 0, math.cos(lean)],
       operation="join", targets=["Ref_Switch"], name="Ref_Lever")

    for name, x, d, _, z in CONTROLS[1:]:
        b = "Ref_" + name
        cylinder_z(b, 7.9, z - 9.4, z, x, d, "new", body=b)
        for part, diameter, z0, z1 in [("Flange", 9.7, -2.5, 0), ("Pin", 3.2, -15.7, -9.4), ("Thread", 6.7, 0, 6.3),
                                       ("Nut", 10.1, BUTTON_WALL, BUTTON_WALL + 1.7), ("Stem", 3.5, 6.3, 9.8),
                                       ("Cap", 7.5, 9.8, 11.8)]:
            cylinder_z(b + part, diameter, z + z0, z + z1, x, d, "join", b)


COLOURS = [
    (["Body"], "#EFEDE6"), (["Back", "Front"], "#46307E"),
    (["Ref_ButtonLouder"], "#D8352A"), (["Ref_ButtonQuieter"], "#2E9E4F"), (["Ref_Switch"], "#C4C8CE"),
    (["Ref_UsbPlug", "Ref_Magnet", "Ref_Basket"], "#2A2A2E"), (["Ref_Battery", "Ref_Flange"], "#9AA0A8"),
    (["Ref_JustBoom"], "#8E2F2F"), (["Ref_PiJuice"], "#6B5A3A"), (["Ref_PiZero"], "#2E7D4F"),
    ([f"Ref_Standoff{i}" for i in range(1, 5)], "#C9A24B"),
    ([f"Ref_StandoffScrew{i}" for i in range(1, 5)] + [f"Ref_SpkHead{i}" for i in range(1, 5)]
     + ["Ref_SideScrewLeft", "Ref_SideScrewRight"], "#8A8F96"),
]


def housing():
    """All commands: the three parts, then the stand-ins and the colours."""
    commands.clear()
    body()
    back()
    front()
    speaker()
    boards()
    switch_and_buttons()
    for bodies, colour in COLOURS:
        do("appearance.assign", bodies=bodies, color=colour)
    return list(commands)


if __name__ == "__main__":
    print(json.dumps(housing()))
