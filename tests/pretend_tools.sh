#!/bin/bash
# Stands in for nmcli, systemctl, modprobe and journalctl when the song page is tested. It writes
# down what it was asked to do and answers like the real tools, or like real tools in trouble:
#
#   PRETEND_CALLS        the file it writes into
#   PRETEND_PORT         the page's port, to note whether the page was still open
#   PRETEND_HOME         the WiFi the radio is on at the beginning
#   PRETEND_NO_PROFILE   no WiFi password has been set yet
#   PRETEND_UP_SLEEP     the own WiFi takes this many seconds to start
#   PRETEND_UP_FAILS     the own WiFi does not start the first so many times
#   PRETEND_DOWN_FAILS   the own WiFi does not stop the first so many times

name=$(basename "$0")
write() { echo "$*" >> "$PRETEND_CALLS"; }
count() { grep -c "$1" "$PRETEND_CALLS"; }

if [ "$name" = journalctl ]; then echo "a line of the journal"; exit 0; fi
if [ "$name" != nmcli ]; then write "$name $*"; exit 0; fi

case "$*" in
  *"GENERAL.STATE device show wlan0")
    echo "30 (disconnected)" ;;
  *"GENERAL.CON-UUID device show wlan0")
    echo "$PRETEND_HOME" ;;
  *"--wait 0 connection up uuid "*)
    write "back to ${*: -1}" ;;
  *"connection up"*)
    write "up"
    sleep "${PRETEND_UP_SLEEP:-0}"
    if [ -n "$PRETEND_NO_PROFILE" ]; then
      echo "Error: unknown connection 'pebble-hotspot'." >&2; exit 10
    fi
    if [ "$(count '^up$')" -le "${PRETEND_UP_FAILS:-0}" ]; then
      echo "Error: Connection activation failed." >&2; exit 4
    fi
    echo "Connection successfully activated" ;;
  *"connection down"*)
    if (exec 3<>"/dev/tcp/127.0.0.1/$PRETEND_PORT") 2>/dev/null; then
      write "down while the page is open"
    else
      write "down after the page closed"
    fi
    if [ "$(count down)" -le "${PRETEND_DOWN_FAILS:-0}" ]; then
      echo "Error: Timeout expired (15 seconds)" >&2; exit 3
    fi ;;
  *"connection load"*)
    write "load ${*: -1}" ;;
  device)
    echo "a line of nmcli device" ;;
  *)
    write "nmcli $*?"; exit 2 ;;
esac
