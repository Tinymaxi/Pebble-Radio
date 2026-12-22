/*
 * Pebble Radio, main program: plays the music and watches the switch and the two buttons.
 *
 *   switch                  on: the music plays, off: it pauses
 *   louder, quieter         3 dB per press; hold to keep going; quieter goes down to silence
 *   both buttons, briefly   next song, as soon as they are let go
 *   both buttons, 3 s       opens the song page (pebble-upload), or closes it again
 *
 * All three are wired to the JustBoom's 12-pin header (P2) and connect their pin to GND:
 * GPIO15 is louder, GPIO14 quieter, GPIO23 the switch.
 *
 * The program starts a few seconds after power-on, before the rest of the system (see
 * pebble-init), so it needs nothing but the kernel, ALSA's command line tools and mpg123.
 *
 * Settings, all of them optional:
 *   /etc/pebble-switch   There is a switch. Without this file the radio just plays.
 *                        With "IO2" in it, the switch is on the PiJuice (header P3) instead.
 *                        Only there it can wake the Pi again, so only then the radio shuts
 *                        down after it has been switched off for 5 minutes on battery.
 *   /etc/pebble-quiet    Workshop mode: silent from the start, until told "on" or "auto".
 *   /etc/pebble-beep     Test mode: no songs, but a sound for each button and the switch.
 *
 * To try it without buttons, write on, off, louder, quieter, next or auto into /run/pebble/test.
 * What happened when is noted in /run/pebble/times, in seconds since the kernel started.
 */
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <fcntl.h>
#include <signal.h>
#include <stdint.h>
#include <time.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <spawn.h>
#include <linux/i2c-dev.h>
#include <linux/gpio.h>

#define CARD "sndrpijustboomd"              /* the JustBoom's name in ALSA */
#define SOUNDS "/usr/local/share/pebble/"

/* Volume, in units of the amplifier's "Digital" control: 0.5 dB each, 207 is 0 dB. */
#define START 149                           /* -29 dB, at every start */
#define LOUD 167                            /* -20 dB, the most the 3 W speaker should get */
#define STEP 6                              /* 3 dB per press */
#define SOFT 119                            /* -44 dB: from here down it is 6 dB per press */
#define FAINT 83                            /* -62 dB, the softest step; the next one is silence (0) */

#define HOLD 3.0                            /* seconds both buttons are held for the song page */
#define SLEEP_AFTER 300.0                   /* seconds switched off before shutting down */

#define LOUDER_PIN 15
#define QUIETER_PIN 14
#define SWITCH_PIN 23

/* What pins_to_gnd() returns, added up. */
enum { LOUDER = 1, QUIETER = 2, BOTH = LOUDER | QUIETER, SWITCHED_ON = 4 };

/* The PiJuice's address on the I2C bus and the commands used here. */
enum {
    PIJUICE_ADDRESS = 0x14,
    PIJUICE_STATUS = 0x40,
    PIJUICE_POWER_OFF = 0x62,
    PIJUICE_IO1_SETUP = 0x72,
    PIJUICE_IO2_SETUP = 0x77,
    PIJUICE_IO2_LEVEL = 0x7A
};

enum { OFF, ON };
static const char *ON_OFF[] = {"off", "on"};

static enum { NO_SWITCH, ON_JUSTBOOM, ON_PIJUICE } switch_place = NO_SWITCH;
static int i2c = -1, pins = -1;             /* open devices */
static pid_t music = 0, page = 0;           /* running programs: mpg123 and the song page */
static int volume = START;                  /* as set with the buttons */

extern char **environ;


/* ---- Time and notes ------------------------------------------------------------------- */

static double now(void)
{
    struct timespec t;

    clock_gettime(CLOCK_BOOTTIME, &t);
    return t.tv_sec + t.tv_nsec / 1e9;
}

static void note(const char *what)
{
    FILE *f = fopen("/run/pebble/times", "a");

    if (f) {
        fprintf(f, "%s %.2f\n", what, now());
        fclose(f);
    }
}


/* ---- PiJuice: every message ends with a checksum -------------------------------------- */

static int pijuice_write(uint8_t command, const uint8_t *data, int n)
{
    uint8_t message[10], checksum = 0xFF;

    message[0] = command;
    for (int i = 0; i < n; i++) {
        message[i + 1] = data[i];
        checksum ^= data[i];
    }
    message[n + 1] = checksum;
    for (int attempt = 0; attempt < 5; attempt++) {
        if (write(i2c, message, n + 2) == n + 2)
            return 0;
        usleep(10000);
    }
    return -1;
}

static int pijuice_read(uint8_t command, uint8_t *data, int n)
{
    uint8_t message[10];

    for (int attempt = 0; attempt < 4; attempt++) {
        if (write(i2c, &command, 1) == 1) {
            usleep(4000);
            if (read(i2c, message, n + 1) == n + 1) {
                uint8_t checksum = 0xFF;

                for (int i = 0; i < n; i++)
                    checksum ^= message[i];
                if (checksum == message[n]) {
                    memcpy(data, message, n);
                    return 0;
                }
            }
        }
        usleep(4000);
    }
    return -1;
}

/* IO1 unused, IO2 an input with a pull-up. The PiJuice remembers this while the Pi is off. */
static void pijuice_setup(void)
{
    uint8_t io1[5] = {0x80, 0, 0, 0, 0}, io2[5] = {0x80 | 2 | 2 << 4, 1, 0, 0, 0}, have[5];

    if (pijuice_read(PIJUICE_IO1_SETUP, have, 5) || memcmp(have, io1, 5))
        pijuice_write(PIJUICE_IO1_SETUP, io1, 5);
    if (pijuice_read(PIJUICE_IO2_SETUP, have, 5) || memcmp(have, io2, 5)) {
        pijuice_write(PIJUICE_IO2_SETUP, io2, 5);
        usleep(200000);
    }
}


/* ---- Switch and buttons --------------------------------------------------------------- */

static void open_pins(void)
{
    struct gpio_v2_line_request request;
    int chip = open("/dev/gpiochip0", O_RDONLY | O_CLOEXEC);

    if (chip < 0)
        return;
    memset(&request, 0, sizeof request);
    request.offsets[0] = LOUDER_PIN;
    request.offsets[1] = QUIETER_PIN;
    request.offsets[2] = SWITCH_PIN;
    request.num_lines = 3;
    strcpy(request.consumer, "pebble");
    request.config.flags = GPIO_V2_LINE_FLAG_INPUT | GPIO_V2_LINE_FLAG_BIAS_PULL_UP;
    if (!ioctl(chip, GPIO_V2_GET_LINE_IOCTL, &request)) {
        pins = request.fd;
        fcntl(pins, F_SETFD, FD_CLOEXEC);
        usleep(10000);
    } else {
        perror("button");
    }
    close(chip);
}

/* LOUDER, QUIETER and SWITCHED_ON for the pins connected to GND, added up. -1: could not read. */
static int pins_to_gnd(void)
{
    struct gpio_v2_line_values v = {.mask = 7};

    return pins >= 0 && !ioctl(pins, GPIO_V2_LINE_GET_VALUES_IOCTL, &v) ? (int)(~v.bits & 7) : -1;
}

/* ON or OFF. -1: could not read. */
static int read_switch(void)
{
    uint8_t level[2];
    int gnd;

    if (switch_place == ON_PIJUICE)
        return pijuice_read(PIJUICE_IO2_LEVEL, level, 2) ? -1 : level[0] ? OFF : ON;
    return (gnd = pins_to_gnd()) < 0 ? -1 : gnd & SWITCHED_ON ? ON : OFF;
}


/* ---- Sound ---------------------------------------------------------------------------- */

static void set_volume(int v)
{
    char command[120];

    snprintf(command, sizeof command, "amixer -q -c " CARD " sset Digital %d", v);
    if (system(command))
        fprintf(stderr, "volume failed\n");
}

/* The volume after one more press: louder (turn = 1) or quieter (turn = -1). */
static int volume_after(int v, int turn)
{
    int step = v > SOFT || (v == SOFT && turn > 0) ? STEP : 2 * STEP;

    if (turn < 0)
        return v <= FAINT ? 0 : v - step;
    return v < FAINT ? FAINT : v + step > LOUD ? LOUD : v + step;
}

/* Plays one of the radio's own sounds, without waiting for it. */
static void sound(const char *name)
{
    char command[160];

    snprintf(command, sizeof command, "aplay -q -D plughw:CARD=" CARD " " SOUNDS "%s.wav &", name);
    if (system(command))
        fprintf(stderr, "%s failed\n", name);
}

/* Starts the list from the top. mpg123 mixes to mono (-m), because there is only one speaker. */
static void play(void)
{
    music = fork();
    if (music == 0) {
        execlp("mpg123", "mpg123", "-q", "-m", "-o", "alsa", "-a", "plughw:CARD=" CARD,
               "--list", "/run/pebble/list", (char *)0);
        _exit(127);
    }
}


/* ---- Song page ------------------------------------------------------------------------ */

/* Makes the song list anew, the same way as pebble-player does. */
static void list_songs(void)
{
    if (system("find /home/pi/Music -type f -iname '*.mp3' ! -name '.*' 2>/dev/null"
               " | sort > /run/pebble/list;"
               " [ -s /run/pebble/list ] || rm -f /run/pebble/list"))
        fprintf(stderr, "list failed\n");
}

/* Frees the sound card for the page's own sounds. */
static void stop_music(void)
{
    if (music > 0) {
        kill(music, SIGKILL);
        waitpid(music, 0, 0);
        music = 0;
    }
}

/* Both buttons were held: opens the song page, or closes it if it is open. */
static void toggle_page(void)
{
    if (page > 0) {
        kill(page, SIGTERM);
        note("upload stop");
        return;
    }
    stop_music();
    if (volume < START)                     /* so that its sounds are heard however low the music is */
        set_volume(START);
    sound("upload-on");
    char *argv[] = {(char *)"pebble-upload", 0};
    if (posix_spawn(&page, "/usr/local/bin/pebble-upload", 0, 0, argv, environ)) {
        page = 0;
        set_volume(volume);
        fprintf(stderr, "upload page failed\n");
    } else {
        note("upload");
    }
}

/* 1 if the song page has just closed. Then the radio has its new song list and its volume back. */
static int page_closed(void)
{
    if (page <= 0 || waitpid(page, 0, WNOHANG) != page)
        return 0;
    page = 0;
    note("upload done");
    list_songs();
    if (system("aplay -q -D plughw:CARD=" CARD " " SOUNDS "upload-off.wav"))
        fprintf(stderr, "upload-off failed\n");
    if (volume < START)
        set_volume(volume);
    return 1;
}


/* ---- Test mode: a sound for everything that is pressed or switched --------------------- */

static void test_mode(void)                 /* never returns */
{
    note("test");
    set_volume(START);
    if (system("aplay -q -D plughw:CARD=" CARD " " SOUNDS "chime.wav"))
        fprintf(stderr, "chime failed\n");

    int last_switch = read_switch();
    int held = 0, hold_done = 0;            /* buttons seen since the last release; the 3 s are over */
    double both_since = 0;

    for (;;) {
        usleep(20000);
        page_closed();

        int pressed = pins_to_gnd();
        pressed = pressed < 0 ? 0 : pressed & BOTH;
        if (pressed) {
            held |= pressed;
            if (pressed == BOTH) {
                if (!both_since) {
                    both_since = now();
                } else if (!hold_done && now() - both_since >= HOLD) {
                    toggle_page();
                    hold_done = 1;
                }
            } else {
                both_since = 0;
            }
        } else if (held) {
            if (!hold_done) {
                const char *name = held == BOTH ? "both" : held == LOUDER ? "louder" : "quieter";
                note(name);
                sound(name);
            }
            held = hold_done = 0;
            both_since = 0;
        }

        int s = read_switch();
        if (s >= 0 && s != last_switch) {
            usleep(30000);                  /* a flicker does not count */
            if (read_switch() == s) {
                last_switch = s;
                note(s == ON ? "switch on" : "switch off");
                sound(s == ON ? "on" : "off");
            }
        }
    }
}


/* ---- The radio ------------------------------------------------------------------------ */

int main(void)
{
    setvbuf(stderr, 0, _IONBF, 0);

    for (int k = 0; k < 20 && (i2c = open("/dev/i2c-1", O_RDWR | O_CLOEXEC)) < 0; k++)
        usleep(50000);
    if (i2c >= 0)
        ioctl(i2c, I2C_SLAVE_FORCE, PIJUICE_ADDRESS);

    FILE *setting = fopen("/etc/pebble-switch", "r");
    if (setting) {
        char word[8] = "";
        switch_place = fgets(word, sizeof word, setting) && !strncmp(word, "IO2", 3)
            ? ON_PIJUICE : ON_JUSTBOOM;
        fclose(setting);
    }
    if (i2c >= 0)
        pijuice_setup();
    open_pins();
    if (access("/etc/pebble-beep", F_OK) == 0)
        test_mode();

    int state = ON;                         /* what the radio is doing */
    int forced = -1;                        /* told through /run/pebble/test: ON, OFF or -1, nothing */
    int last_switch = -1, same = 0;         /* the switch counts once it reads the same twice */
    int held = 0, ticks = 0;                /* buttons seen since the last release, for how many rounds */
    int volume_done = 0, hold_done = 0;     /* this press has already done something */
    int no_songs = access("/run/pebble/list", R_OK);
    double off_since = now(), next_allowed = 0, started = 0, both_since = 0;

    if (switch_place) {
        int s = read_switch();
        if (s >= 0)
            state = s;
    }
    if (access("/etc/pebble-quiet", F_OK) == 0)
        state = forced = OFF;

    set_volume(volume);
    note("chime");
    close(open("/run/pebble/playing", O_CREAT | O_WRONLY, 0644));       /* pebble-init waits for this */
    if (state != OFF && system("aplay -q -D plughw:CARD=" CARD " " SOUNDS "chime.wav"))
        fprintf(stderr, "chime failed\n");
    if (state != OFF && !no_songs) {
        note("music");
        play();
        started = now();
    }

    for (;;) {
        usleep(60000);

        /* Has the music or the song page ended? */
        int status;
        if (music > 0 && waitpid(music, &status, WNOHANG) == music)
            music = 0;
        if (page_closed()) {
            no_songs = access("/run/pebble/list", R_OK);
            started = now();                /* so the music comes back 2 s later, if switched on */
        }

        /* A command for testing? */
        int skip = 0, turn = 0, want = state;
        char word[16] = "";
        int f = open("/run/pebble/test", O_RDONLY);
        if (f >= 0) {
            int n = read(f, word, 15);
            close(f);
            unlink("/run/pebble/test");
            if (n > 0)
                word[strcspn(word, "\n")] = 0;
            if (!strcmp(word, "next"))
                skip = 1;
            else if (!strcmp(word, "louder"))
                turn = 1;
            else if (!strcmp(word, "quieter"))
                turn = -1;
            else
                forced = !strcmp(word, "on") ? ON : !strcmp(word, "off") ? OFF : -1;
        }

        /* On or off? */
        if (forced >= 0) {
            want = forced;
        } else if (switch_place) {
            int s = read_switch();
            if (s < 0)
                s = state;
            same = s == last_switch ? same + 1 : 0;
            last_switch = s;
            if (same >= 1)
                want = s;
        } else {
            want = ON;
        }
        if (want != state) {
            if (want == OFF) {
                if (music > 0)
                    kill(music, SIGSTOP);
                off_since = now();
            } else if (music > 0) {
                kill(music, SIGCONT);
            }
            state = want;
            note(ON_OFF[state]);
        }

        /*
         * The buttons. One alone counts after about 0.2 s, or when it is let go, so that pressing
         * both is never heard as a change in volume. Both together: the next song when they are
         * let go, or the song page once they have been held for HOLD seconds.
         */
        int pressed = pins_to_gnd();
        pressed = pressed < 0 ? 0 : pressed & BOTH;
        if (pressed) {
            held |= pressed;
            ticks++;
            if (pressed == BOTH) {
                if (!both_since) {
                    both_since = now();
                } else if (!hold_done && now() - both_since >= HOLD) {
                    toggle_page();
                    hold_done = 1;
                }
            } else {
                both_since = 0;
            }
            if (held != BOTH && (ticks == 4 || (ticks > 12 && ticks % 5 == 0))) {
                turn = held == LOUDER ? 1 : -1;
                volume_done = 1;
            }
        } else {
            if (held == BOTH) {
                if (!volume_done && !hold_done)
                    skip = 1;
            } else if (held && !volume_done) {
                turn = held == LOUDER ? 1 : -1;
            }
            held = ticks = volume_done = hold_done = 0;
            both_since = 0;
        }

        /* Do it. */
        if (turn && state != OFF && !page) {
            int v = volume_after(volume, turn);
            if (v != volume) {
                volume = v;
                set_volume(volume);
                note(turn > 0 ? "louder" : volume ? "quieter" : "silent");
            }
        }
        if (skip && state != OFF && music > 0 && now() > next_allowed) {
            kill(music, SIGINT);            /* mpg123: next song; twice within a second ends it */
            next_allowed = now() + 1.3;
            note("next");
        }
        if (state != OFF && music == 0 && !no_songs && !page && now() - started > 2) {
            play();                         /* the list is over: from the top */
            started = now();
            note("list again");
        }

        /* Switched off for a while on battery, and the switch can wake the Pi again: shut down. */
        if (state == OFF && switch_place == ON_PIJUICE && now() - off_since > SLEEP_AFTER) {
            uint8_t s;
            off_since = now();
            if (!pijuice_read(PIJUICE_STATUS, &s, 1)
                    && (s >> 2 & 3) != 3        /* there is a battery */
                    && (s >> 4 & 3) == 0        /* no power at the PiJuice's own socket */
                    && (s >> 6 & 3) == 0) {     /* none through the Pi's socket either */
                uint8_t delay = 40;             /* seconds until the PiJuice cuts the power */
                pijuice_write(PIJUICE_POWER_OFF, &delay, 1);
                note("sleep");
                if (system("systemctl poweroff"))
                    fprintf(stderr, "poweroff failed\n");
            }
        }
    }
}
