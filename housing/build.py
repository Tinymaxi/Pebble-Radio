#!/usr/bin/env python3
"""Builds the housing and the nut keys in SolidCraft, checks them and writes the files.

It checks that nothing collides, that every part is a closed solid, and that the back, with all the
boards on it, can be pulled out of the body without catching anywhere.

usage:   python3 housing/build.py [folder for the files, normally build/housing]

It needs SolidCraft's command line tool, solidcraft-cli.
"""
import collections
import concurrent.futures
import json
import math
import os
import struct
import subprocess
import sys

from housing import housing
from nut_keys import nut_keys

# The files for the printer: which bodies go in, and how they lie on the bed,
# from (x, depth, height) to (x, y, up).
HOUSING = {
    "front": (["Front"], lambda x, d, z: (x, -z, d)),       # face down
    "body": (["Body"], lambda x, d, z: (x, -z, d)),         # the speaker's opening on the bed
    "back": (["Back"], lambda x, d, z: (x, z, -d)),         # the rear wall on the bed
}
NUT_KEYS = {
    "nut-keys": (["SwitchKey1", "SwitchKey2", "ButtonKey1", "ButtonKey2"], lambda x, d, z: (x, d, z)),
}

ON_THE_BACK = ["Back", "Ref_JustBoom", "Ref_PiJuice", "Ref_Battery", "Ref_PiZero", "Ref_Switch", "Ref_ButtonLouder",
               "Ref_ButtonQuieter"] + ["Ref_Standoff%d" % i for i in range(1, 5)]


def solidcraft(folder, name, commands, *arguments):
    """Runs the commands and returns their results."""
    script, results = os.path.join(folder, name + ".json"), os.path.join(folder, name + "-results.json")
    with open(script, "w") as f:
        json.dump(commands, f)
    run = subprocess.run(["solidcraft-cli", "run", script, "--results", "--json-out", results, *arguments],
                         capture_output=True, text=True)
    if run.returncode:
        sys.exit("SolidCraft: " + run.stderr[-800:])
    with open(results) as f:
        answer = json.load(f)
    os.remove(script)
    os.remove(results)
    return answer["results"] if isinstance(answer, dict) else answer


def collisions(result):
    result = result.get("result", result)
    return ["%s and %s (%.2f mm3)" % (i["a"], i["b"], i.get("volume_mm3", i.get("volume", 0)))
            for i in result["interferences"]]


def read_stl(path):
    with open(path, "rb") as f:
        data = f.read()
    count = struct.unpack_from("<I", data, 80)[0]
    return [[struct.unpack_from("<3f", data, 84 + 50 * i + 12 + 12 * k) for k in range(3)] for i in range(count)]


def write_stl(path, triangles):
    out = bytearray(b"Pebble Radio".ljust(80) + struct.pack("<I", len(triangles)))
    for a, b, c in triangles:
        u, v = [b[k] - a[k] for k in range(3)], [c[k] - a[k] for k in range(3)]
        n = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]]
        length = math.sqrt(sum(q * q for q in n)) or 1
        out += struct.pack("<12fH", *[q / length for q in n], *a, *b, *c, 0)
    with open(path, "wb") as f:
        f.write(out)


def open_edges(triangles):
    """A closed solid has every edge exactly twice, once in each direction."""
    edges = collections.Counter((t[k], t[(k + 1) % 3]) for t in triangles for k in range(3))
    return sum(1 for (a, b), n in edges.items() if edges.get((b, a), 0) != n)


def lay_down(path, turn):
    """Turns a part the way it is printed and puts it on the bed."""
    triangles = [[turn(*corner) for corner in t] for t in read_stl(path)]
    low = [min(corner[k] for t in triangles for corner in t) for k in range(3)]
    triangles = [[tuple(corner[k] - low[k] for k in range(3)) for corner in t] for t in triangles]
    write_stl(path, triangles)
    size = [max(corner[k] for t in triangles for corner in t) for k in range(3)]
    return "%.1f x %.1f x %.1f mm" % tuple(size), open_edges(read_stl(path))


def build(folder, name, commands, files):
    """Builds one design and saves it as .sc, .step and .stl. Returns a report and what is wrong."""
    script = commands + [{"command": "inspect.interference", "params": {}}]
    check = len(script) - 1
    for part, (bodies, _) in files.items():
        script.append({"command": "file.export_stl", "params": {
            "path": os.path.join(folder, part + ".stl"), "bodies": bodies, "quality": "standard"}})
    script.append({"command": "file.export_step", "params": {
        "path": os.path.join(folder, name + ".step"), "bodies": [b for bodies, _ in files.values() for b in bodies]}})
    script.append({"command": "browser.visibility", "params": {"visible": False, "folder": "sketches"}})
    results = solidcraft(folder, name, script, "--save", os.path.join(folder, name + ".sc"))

    problems = collisions(results[check])
    report = ["%s: collisions: %s" % (name, problems or "none")]
    for part, (_, turn) in files.items():
        size, edges = lay_down(os.path.join(folder, part + ".stl"), turn)
        report.append("  %-9s %s, open edges: %s" % (part, size, edges or "none"))
        problems += [part + " is not closed"] if edges else []
    return report, problems


def pull_out_the_back(folder, design):
    """Pulls the back out of the body in steps of 6 mm. Returns what catches on the way."""
    commands = []
    for step in range(13):
        commands.append({"command": "solid.move", "params": {"bodies": ON_THE_BACK, "name": "Pull%d" % step,
                                                             "translate": [0, 6 if step else 0.5, 0]}})
        commands.append({"command": "inspect.interference", "params": {}})
    results = solidcraft(folder, "pull", commands, "--in", design)
    return [c for step in range(13) for c in collisions(results[2 * step + 1]) if "Body" in c.split()]


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    folder = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(here, "..", "build", "housing"))
    os.makedirs(folder, exist_ok=True)

    problems = []
    with concurrent.futures.ThreadPoolExecutor() as pool:
        designs = [pool.submit(build, folder, "pebble-radio", housing(), HOUSING),
                   pool.submit(build, folder, "nut-keys", nut_keys(), NUT_KEYS)]
        for design in designs:
            report, wrong = design.result()
            print("\n".join(report))
            problems += wrong
    catches = pull_out_the_back(folder, os.path.join(folder, "pebble-radio.sc"))
    print("pulling out the back: %s" % (catches or "nothing catches"))
    sys.exit(bool(problems or catches))


if __name__ == "__main__":
    main()
