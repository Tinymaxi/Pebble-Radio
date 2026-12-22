# From an empty card to the first chime

This is for a Raspberry Pi Zero W with **Raspberry Pi OS Lite (32-bit)**, based on Debian Trixie, and
a user called `pi`: the programs look for songs in `/home/pi/Music`.

## 1. The programs

```bash
sudo apt-get install --no-install-recommends git make gcc mpg123
git clone https://github.com/Tinymaxi/Pebble-Radio.git
cd Pebble-Radio
make
sudo make install
sudo touch /etc/pebble-switch
mkdir -p ~/Music
```

`/etc/pebble-switch` tells the radio that there is a switch. Without that file it simply plays
whenever it has power.

## 2. The start-up settings

Both files are in `/boot/firmware`. Keep a copy of each before you change it.

**`config.txt`**: mine is [here](../pi/boot/config.txt). These lines matter:

| Line | Why |
|---|---|
| `dtoverlay=justboom-dac`, `dtparam=i2c_arm=on` | The amplifier, and the connection to it and to the PiJuice |
| `dtparam=audio=off` | The JustBoom is the only sound card |
| `auto_initramfs=0` | No detour: the kernel goes straight to `pebble-init` |
| `enable_uart=0` | The quieter button sits on the serial port's TX pin |
| `dtoverlay=disable-bt` | No Bluetooth |
| `camera_auto_detect=0`, `display_auto_detect=0`, no `vc4-kms-v3d` | No camera and no screen to look for |
| `disable_splash=1`, `boot_delay=0` | No pause before the start |

**`cmdline.txt`** is one single line. Keep your own `root=` part, remove `console=serial0,115200`, and
add this at the end:

```
quiet loglevel=3 init=/usr/local/sbin/pebble-init
```

[This](../pi/boot/cmdline.txt.example) is what the whole line looks like.

> If the Pi ever refuses to start, put the card into another computer and remove the `init=…` part.
> Then it starts like any other Pi.

## 3. What a radio doesn't need

```bash
sudo systemctl disable bluetooth NetworkManager-wait-online e2scrub_reap keyboard-setup \
  console-setup rpi-eeprom-update udisks2 apparmor sshswitch \
  apt-daily.timer apt-daily-upgrade.timer man-db.timer
sudo systemctl mask alsa-restore
sudo touch /etc/cloud/cloud-init.disabled
```

The music doesn't wait for any of these any more, but they would still compete with it for the Pi's
one processor core. `alsa-restore` has to go because it would change the volume in the middle of a
song. Without the `apt-daily` timers nothing updates itself, so run `sudo apt-get upgrade` now and
then.

## 4. The song page's Wi-Fi

The radio's own Wi-Fi needs a password of your choice:

```bash
sudo pebble-upload --wifi-password
```

Until there is one, the song page still opens, but only on the Wi-Fi the Pi is already using.

## 5. The PiJuice

As long as there is no battery, the PiJuice's setting *No battery turn on* has to be on. Otherwise
the Pi doesn't start when you plug the cable into the PiJuice.

Then plug it in, and listen.

## Looking inside

| File | What it is for |
|---|---|
| `/run/pebble/times` | What happened when, in seconds since the kernel started |
| `/run/pebble/test` | Write `on`, `off`, `louder`, `quieter`, `next` or `auto` into it to try the radio without touching it |
| `/etc/pebble-quiet` | Workshop mode: if this file exists, the radio starts silently |
| `/etc/pebble-beep` | Test mode: no songs, but a different sound for the switch and for each button |
| `/var/log/pebble-upload.log` | The song page's logbook |
