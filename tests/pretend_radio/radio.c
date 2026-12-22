/*
 * A pretend radio, for testing pebble-control on any computer.
 *
 * pebble-control.c is compiled unchanged, but redirect.h sends all its calls to the outside world
 * here: the pins, the PiJuice, the sound card, the other programs, the files and the clock. What
 * the program does is printed, one action per line with its time, for example "10.06 pause".
 * Anything it should never do ends the test with an error.
 *
 * Time only passes while the program sleeps, so three hours are over in a moment.
 *
 * usage:   pretend-radio <setting> <modes> <end> <events>
 *   setting   the text in /etc/pebble-switch; "-" = there is no such file
 *   modes     "q" = /etc/pebble-quiet exists, "b" = /etc/pebble-beep exists, "" = neither
 *   end       when to stop, in seconds
 *   events    "<time> <what> <value>; ..." in the order of time:
 *               switch 1 or 0       the switch on the JustBoom, on or off
 *               io2 1 or 0          the switch on the PiJuice, on or off
 *               louder 1 or 0       the button is pressed or let go; quieter in the same way
 *               plug 1 or 0         there is power in the PiJuice's socket, or not
 *               broken 1 or 0       the pins can't be read
 *               songs 1 or 0        there are songs on the card, or none
 *               command <word>      somebody writes the word into /run/pebble/test
 *               music_ends 1        mpg123 has come to the end of the list
 *               page_ends 1         "Done" on the song page
 */
#define THIS_IS_THE_PRETEND_RADIO
#include "redirect.h"
#include <linux/gpio.h>
#include <stdarg.h>

enum { I2C_BUS = 50, PIN_CHIP, PINS, COMMAND_FILE, PLAYING_FILE };      /* open "files" */
enum { MUSIC = 1234, PAGE = 2345 };                                     /* running "programs" */

static double seconds = 4;              /* since power-on; the real program starts at about 4 s */
static double end;

static const char *setting, *modes;
static int switch_on, io2_on, louder, quieter, plug, broken, songs = 1;
static char command[16];
static int music_runs, page_runs;

static struct { double time; char what[12], value[12]; } events[200];
static int event_count, next_event;


static void did(const char *what)
{
    printf("%.2f %s\n", seconds, what);
}

static void stop(int status)
{
    fflush(stdout);
    exit(status);
}

static void never(const char *what, const char *detail)
{
    fprintf(stderr, "%.2f unexpected: %s %s\n", seconds, what, detail);
    stop(2);
}

/* Lets everything happen that is due by now. */
static void catch_up(void)
{
    for (; next_event < event_count && events[next_event].time <= seconds; next_event++) {
        const char *what = events[next_event].what, *value = events[next_event].value;
        int v = atoi(value);

        if (!strcmp(what, "switch"))
            switch_on = v;
        else if (!strcmp(what, "io2"))
            io2_on = v;
        else if (!strcmp(what, "louder"))
            louder = v;
        else if (!strcmp(what, "quieter"))
            quieter = v;
        else if (!strcmp(what, "plug"))
            plug = v;
        else if (!strcmp(what, "broken"))
            broken = v;
        else if (!strcmp(what, "songs"))
            songs = v;
        else if (!strcmp(what, "command"))
            strcpy(command, value);
        else if (!strcmp(what, "music_ends"))
            music_runs = 0;
        else if (!strcmp(what, "page_ends"))
            page_runs = 0;
        else
            never("event", what);
    }
}


/* ---- The clock ---- */

int fake_usleep(unsigned microseconds)
{
    seconds += microseconds / 1e6;
    catch_up();
    if (seconds > end)
        stop(0);
    return 0;
}

int fake_clock_gettime(int which, struct timespec *t)
{
    (void)which;
    t->tv_sec = (time_t)seconds;
    t->tv_nsec = (long)((seconds - (double)t->tv_sec) * 1e9);
    return 0;
}


/* ---- Files ---- */

int fake_open(const char *path, int flags, ...)
{
    (void)flags;
    if (!strcmp(path, "/dev/i2c-1"))
        return I2C_BUS;
    if (!strcmp(path, "/dev/gpiochip0"))
        return PIN_CHIP;
    if (!strcmp(path, "/run/pebble/test"))
        return *command ? COMMAND_FILE : -1;
    if (!strcmp(path, "/run/pebble/playing"))
        return PLAYING_FILE;
    never("open", path);
    return -1;
}

int fake_close(int fd)
{
    (void)fd;
    return 0;
}

int fake_unlink(const char *path)
{
    if (strcmp(path, "/run/pebble/test"))
        never("unlink", path);
    *command = 0;
    return 0;
}

int fake_access(const char *path, int mode)
{
    (void)mode;
    if (!strcmp(path, "/etc/pebble-quiet"))
        return strchr(modes, 'q') ? 0 : -1;
    if (!strcmp(path, "/etc/pebble-beep"))
        return strchr(modes, 'b') ? 0 : -1;
    if (!strcmp(path, "/run/pebble/list"))
        return songs ? 0 : -1;
    never("access", path);
    return -1;
}

FILE *fake_fopen(const char *path, const char *mode)
{
    if (!strcmp(path, "/etc/pebble-switch")) {
        if (!strcmp(setting, "-"))
            return NULL;
        FILE *f = tmpfile();
        fputs(setting, f);
        rewind(f);
        return f;
    }
    if (strcmp(path, "/run/pebble/times"))
        never("fopen", path);
    return fopen("/dev/null", mode);
}


/* ---- The pins: 0 = connected to GND, which means pressed or switched on ---- */

int fake_fcntl(int fd, int what, ...)
{
    (void)fd, (void)what;
    return 0;
}

int fake_ioctl(int fd, unsigned long request, ...)
{
    static uint32_t wanted[3];
    va_list arguments;

    va_start(arguments, request);
    void *argument = va_arg(arguments, void *);
    va_end(arguments);

    if (fd == PIN_CHIP && request == GPIO_V2_GET_LINE_IOCTL) {
        struct gpio_v2_line_request *r = argument;
        if (r->num_lines != 3 || r->config.flags != (GPIO_V2_LINE_FLAG_INPUT | GPIO_V2_LINE_FLAG_BIAS_PULL_UP))
            never("ioctl", "the pins must be three inputs with a pull-up");
        memcpy(wanted, r->offsets, sizeof wanted);
        r->fd = PINS;
    } else if (fd == PINS && request == GPIO_V2_LINE_GET_VALUES_IOCTL) {
        struct gpio_v2_line_values *v = argument;
        if (broken)
            return -1;
        v->bits = 0;
        for (int i = 0; i < 3; i++) {
            int gnd = 0;
            if (wanted[i] == 15)
                gnd = louder;
            else if (wanted[i] == 14)
                gnd = quieter;
            else if (wanted[i] == 23)
                gnd = switch_on;
            else
                never("pin", "this one is not wired to anything");
            if (!gnd && (v->mask >> i & 1))
                v->bits |= 1ull << i;
        }
    }
    return 0;
}


/* ---- The PiJuice, on the I2C bus ---- */

static uint8_t asked;                   /* the command it was last sent */

ssize_t fake_write(int fd, const void *data, size_t n)
{
    if (fd == I2C_BUS)
        asked = *(const uint8_t *)data;
    return (ssize_t)n;
}

ssize_t fake_read(int fd, void *data, size_t n)
{
    uint8_t *d = data, checksum = 0xFF;

    if (fd == COMMAND_FILE) {
        size_t length = strlen(command);
        memcpy(data, command, length);
        return (ssize_t)length;
    }
    memset(d, 0, n);
    if (asked == 0x7A)                  /* IO2: 0 = connected to GND */
        d[0] = !io2_on;
    if (asked == 0x40)                  /* status: battery there, power in the socket or not */
        d[0] = plug ? 3 << 4 : 0;
    for (size_t i = 0; i + 1 < n; i++)
        checksum ^= d[i];
    d[n - 1] = checksum;
    return (ssize_t)n;
}


/* ---- Other programs ---- */

int fake_system(const char *line)
{
    char action[60];

    if (strstr(line, "amixer")) {
        snprintf(action, sizeof action, "volume %s", strrchr(line, ' ') + 1);
        did(action);
    } else if (strstr(line, "aplay")) {
        const char *name = strrchr(line, '/') + 1;
        int length = (int)(strstr(name, ".wav") - name);
        snprintf(action, sizeof action, "sound %.*s", length, name);
        did(strcmp(action, "sound chime") ? action : "chime");
    } else if (strstr(line, "find /home/pi/Music")) {
        did("new list");
    } else if (!strcmp(line, "systemctl poweroff")) {
        did("sleep");
        stop(0);
    } else {
        never("system", line);
    }
    return 0;
}

pid_t fake_fork(void)                   /* pebble-control only forks to start mpg123 */
{
    did("play");
    music_runs = 1;
    return MUSIC;
}

int fake_posix_spawn(pid_t *pid, const char *path, const posix_spawn_file_actions_t *actions,
                     const posix_spawnattr_t *attributes, char *const argv[], char *const env[])
{
    (void)actions, (void)attributes, (void)argv, (void)env;
    if (strcmp(path, "/usr/local/bin/pebble-upload"))
        never("spawn", path);
    did("page opens");
    page_runs = 1;
    *pid = PAGE;
    return 0;
}

int fake_kill(pid_t pid, int signal)
{
    if (pid == PAGE && signal == SIGTERM) {
        did("page told to stop");
        page_runs = 0;
    } else if (pid == MUSIC && signal == SIGKILL) {
        did("stop music");
        music_runs = 0;
    } else if (pid == MUSIC && signal == SIGSTOP) {
        did("pause");
    } else if (pid == MUSIC && signal == SIGCONT) {
        did("go on");
    } else if (pid == MUSIC && signal == SIGINT) {
        did("next");
    } else {
        never("kill", "this program or signal");
    }
    return 0;
}

pid_t fake_waitpid(pid_t pid, int *status, int options)
{
    (void)status, (void)options;
    if (pid != MUSIC && pid != PAGE)
        never("waitpid", "this program");
    return (pid == MUSIC ? music_runs : page_runs) ? 0 : pid;
}


int main(int count, char **argument)
{
    if (count != 5)
        never("usage:", "see the top of radio.c");
    setting = argument[1];
    modes = argument[2];
    end = atof(argument[3]);
    for (char *event = strtok(argument[4], ";"); event; event = strtok(NULL, ";")) {
        if (event_count == 200 || sscanf(event, "%lf %11s %11s", &events[event_count].time, events[event_count].what,
                                         events[event_count].value) != 3)
            never("event", event);
        event_count++;
    }
    catch_up();
    return pebble_main();
}
