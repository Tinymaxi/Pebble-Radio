#!/usr/bin/env python3
"""Keys for the nuts of the switch and the two buttons, which sit so deep in their bays that no
normal spanner gets there.

    switch    the nut is 8.3 mm across its flats. The key is a closed ring and turns all the way
              round; inside there is room for the lever, which leans to one side.
    buttons   the nut is 9 mm across its flats, and the wall in front of it is only 5.85 mm away.
              A closed ring doesn't fit in between, so this key is open at the front. It swings by
              33 degrees to each side, then it is lifted and put on again 60 degrees further round.

The head takes a 13 mm spanner. There are two of each, because nobody knew how much a printed
hexagon shrinks: 1 dot is 0.3 mm wider than the nut, 2 dots 0.55 mm.

build.py runs it. On its own it prints the commands as JSON.
"""
import json
import math

from drawing import box, commands, cylinder_z, do, extrude, outline

HEAD = 7.0                              # height of the head
HEAD_HALF = (13 - .2) / 2
WIDER = (.3, .55)
PITCH = 18.0                            # from one key to the next on the printer's bed

SWITCH_NUT, SWITCH_BAY = 8.3, 17.1      # across the flats; from the nut to the top of its bay
BUTTON_NUT, BUTTON_BAY = 9.0, 9.7


def around(angle, radius, x=0):
    """A point at this angle; 0 is the front."""
    a = math.radians(angle)
    return x + radius * math.sin(a), -radius * math.cos(a)


def hexagon(name, z, height, half, x, operation, target=None, body=None, **more):
    """half: from the middle to a flat side."""
    corner = half / math.cos(math.radians(30))
    outline(name + "Sk", "XY", z, [around(30 + 60 * k, corner, x) for k in range(6)])
    extrude(name + "Sk", height, operation, name, target, body, **more)


def finish(key, x, height, half, dots, line=False, open_front=False):
    """Soft edges, and marks on the end of the head, which you see while you turn the key."""
    mouth = [[*around(60 * k, half, x), height] for k in range(6) if not (open_front and k == 0)]
    head = [[*around(60 * k, HEAD_HALF, x), 0] for k in range(6)]
    for name, edges, distance in (("Mouth", mouth, .3), ("HeadEdge", head, .5)):
        do("solid.chamfer", edges=[[round(q, 4) for q in p] for p in edges], distance=distance, body=key,
           name=key + name)
    for k in range(dots):
        cylinder_z(f"{key}Dot{k + 1}", 2.2, -1, .6, x + (k - (dots - 1) / 2) * 3.4, 2.6, "cut", key)
    if line:
        box(key + "Line", x - .7, x + .7, -HEAD_HALF - 1, 0, -1, .6, "cut", key)


def switch_key(key, x, dots, wider):
    bore, neck, socket = 10.2, 8.7, 3.0
    height = HEAD + SWITCH_BAY + 1.3
    half = (SWITCH_NUT + wider) / 2
    hexagon(key + "Head", 0, HEAD, HEAD_HALF, x, "new", body=key)
    cylinder_z(key + "Tube", 12, HEAD - 1, height, x, 0, "join", key)
    nut = height - socket               # narrow right above the nut, wider where the lever leans
    cylinder_z(key + "Room", bore, HEAD, nut - 7, x, 0, "cut", key)
    cylinder_z(key + "Neck", bore, nut - 7, nut, x, 0, "cut", key, end_diameter=neck)
    hexagon(key + "Socket", nut, socket + 1, half, x, "cut", key)
    finish(key, x, height, half, dots)


def button_key(key, x, dots, wider):
    outside, front, socket, swing, opening = 7.7, 5.4, 2.4, 33, 3.2
    height = HEAD + BUTTON_BAY + 1.3
    half = (BUTTON_NUT + wider) / 2
    slope = outside - HEAD_HALF         # 45 degrees, so that it prints without supports
    cylinder_z(key + "Slope", 2 * HEAD_HALF, HEAD, HEAD + slope, x, 0, "new", body=key, end_diameter=2 * outside)
    cylinder_z(key + "Shank", 2 * outside, HEAD + slope, height, x, 0, "join", key)

    # Flattened at the front: an arc around the nut, then straight lines, so that nothing touches
    # the wall while the key swings.
    end = swing + math.degrees(math.acos(front / outside)) + 6
    far = front / math.cos(math.radians(end - swing))
    outline(key + "FrontSk", "XY", HEAD - 1,
            [around(-swing, front, x), around(swing, front, x), around(end, far, x), (x + 12, -12), (x - 12, -12),
             around(-end, far, x)], arc_from=0, arc_through=around(0, front, x))
    extrude(key + "FrontSk", height - HEAD + 2, "cut", key + "Front", key)

    hexagon(key + "Head", 0, HEAD, HEAD_HALF, x, "join", key)
    cylinder_z(key + "Room", 8.4, HEAD, height + 1, x, 0, "cut", key)
    floor, edge = height - socket, .4   # a sloped edge at the bottom: a sharp corner would crack first
    hexagon(key + "SocketFloor", floor, edge, half - edge, x, "cut", key, taper="45 deg")
    hexagon(key + "Socket", floor + edge, socket - edge + 1, half, x, "cut", key)
    outline(key + "OpenSk", "YZ", x - 9,
            [(-9, floor), (-opening - .6, floor), (-opening, floor + .6), (-opening, height + 1), (-9, height + 1)])
    extrude(key + "OpenSk", 18, "cut", key + "Open", key)
    finish(key, x, height, half, dots, line=True, open_front=True)


def nut_keys():
    """All commands. The keys stand the way they are printed: head on the bed."""
    commands.clear()
    names = []
    for number, (name, draw) in enumerate((("SwitchKey", switch_key), ("ButtonKey", button_key))):
        for i, wider in enumerate(WIDER):
            names.append(f"{name}{i + 1}")
            draw(names[-1], PITCH * (2 * number + i), i + 1, wider)
    do("appearance.assign", bodies=names, color="#46307E")
    return list(commands)


if __name__ == "__main__":
    print(json.dumps(nut_keys()))
