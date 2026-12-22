#!/usr/bin/python3
"""Pebble Radio: shows live what the switch and the two buttons do, without playing anything.

It reads the pins straight from the chip 100 times a second, so even a short tap shows. It also
watches a few pins that nothing is wired to: if one of those reacts, a wire sits in the wrong place.

usage, on the Pi:   sudo python3 check-buttons.py [seconds, normally 60]
"""
import fcntl
import mmap
import os
import struct
import subprocess
import sys
import time

SECONDS = float(sys.argv[1]) if len(sys.argv) > 1 else 60
WIRED = {15: "louder", 14: "quieter", 23: "switch"}
UNUSED = [4, 17, 24, 25, 27]

LEVELS = 0x34                           # the chip's register with the level of GPIO0 to 31
PIJUICE = 0x14
PIJUICE_IO2 = 0x7A
I2C_SLAVE_FORCE = 0x0706


def pinctrl(*arguments):
    return subprocess.run(["pinctrl", *arguments], capture_output=True, text=True, check=True).stdout


def free_pins(pins):
    """Those that are plain inputs. Something else may be using the others, so leave them alone."""
    modes = {}
    for line in pinctrl("get", ",".join(map(str, pins))).splitlines():
        if ":" in line:
            pin, rest = line.split(":", 1)
            modes[int(pin)] = rest.split()[0]
    return [pin for pin in pins if modes.get(pin) == "ip"]


def open_pijuice():
    try:
        bus = os.open("/dev/i2c-1", os.O_RDWR)
        fcntl.ioctl(bus, I2C_SLAVE_FORCE, PIJUICE)
        return bus
    except OSError:
        return None


def pijuice_io2(bus):
    """The PiJuice's pin IO2, the other possible place for the switch."""
    if bus is not None:
        for _ in range(4):
            try:
                os.write(bus, bytes([PIJUICE_IO2]))
                time.sleep(0.004)
                level, other, checksum = os.read(bus, 3)
                if 0xFF ^ level ^ other == checksum:
                    return "open" if level else "to GND"
            except OSError:
                pass
            time.sleep(0.004)
    return "not readable"


def look(levels, unused):
    """What everything is doing. A pin that is pulled to GND reads 0."""
    state = {}
    for pin, name in WIRED.items():
        to_gnd = not levels >> pin & 1
        if name == "switch":
            state[name] = "ON" if to_gnd else "OFF"
        else:
            state[name] = "pressed" if to_gnd else "free"
    for pin in unused:
        if not levels >> pin & 1:
            state["GPIO%d" % pin] = "to GND, a wire on the wrong pin?"
    return state


def main():
    unused = free_pins(UNUSED)
    pinctrl("set", ",".join(map(str, [*WIRED, *unused])), "ip", "pu")   # as pebble-control sets them
    memory = os.open(os.environ.get("GPIOMEM", "/dev/gpiomem"), os.O_RDONLY | os.O_SYNC)
    registers = mmap.mmap(memory, 4096, mmap.MAP_SHARED, mmap.PROT_READ)
    bus = open_pijuice()

    began, asked = time.time(), 0
    last, io2 = {}, None
    while time.time() - began < SECONDS:
        state = look(struct.unpack_from("<I", registers, LEVELS)[0], unused)
        if time.time() - asked > 0.25:
            io2, asked = pijuice_io2(bus), time.time()
        state["PiJuice IO2"] = io2
        for name in {**last, **state}:
            if last.get(name) != state.get(name):
                print("%6.2f s  %-12s %s" % (time.time() - began, name, state.get(name, "open again")), flush=True)
        last = state
        time.sleep(0.01)


if __name__ == "__main__":
    main()
