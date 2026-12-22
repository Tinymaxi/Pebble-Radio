#!/bin/sh
# Pebble Radio: finds the header pins of GPIO14, 15 and 23 with a multimeter.
#
# Switches the three between 3.3 V and 0 V every 2 seconds. It only uses their weak pull resistors,
# so touching or even shorting them with a probe does no harm. Black probe on GND, red probe on one
# header pin after the other: where the number on the meter keeps jumping, you have found one.
#
# usage, on the Pi with pebble-control stopped:   sudo sh blink-pins.sh [seconds, normally 900]
end=$(( $(date +%s) + ${1:-900} ))
while [ "$(date +%s)" -lt "$end" ]; do
  pinctrl set 14,15,23 ip pu; sleep 2
  pinctrl set 14,15,23 ip pd; sleep 2
done
pinctrl set 14,15,23 ip pu
