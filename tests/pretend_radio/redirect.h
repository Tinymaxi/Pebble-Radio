/*
 * Put in front of pebble-control.c when it is compiled for the tests (cc -include redirect.h).
 * The real headers come first. After that, every call to the outside world goes to radio.c.
 */
#pragma once
#include <fcntl.h>
#include <signal.h>
#include <spawn.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/wait.h>
#include <time.h>
#include <unistd.h>

int fake_open(const char *path, int flags, ...);
int fake_close(int fd);
int fake_unlink(const char *path);
int fake_access(const char *path, int mode);
int fake_fcntl(int fd, int command, ...);
int fake_ioctl(int fd, unsigned long request, ...);
ssize_t fake_read(int fd, void *data, size_t n);
ssize_t fake_write(int fd, const void *data, size_t n);
FILE *fake_fopen(const char *path, const char *mode);
int fake_usleep(unsigned microseconds);
int fake_clock_gettime(int which, struct timespec *t);
int fake_system(const char *command);
pid_t fake_fork(void);
int fake_posix_spawn(pid_t *pid, const char *path, const posix_spawn_file_actions_t *actions,
                     const posix_spawnattr_t *attributes, char *const argv[], char *const env[]);
int fake_kill(pid_t pid, int signal);
pid_t fake_waitpid(pid_t pid, int *status, int options);
int pebble_main(void);

#ifndef THIS_IS_THE_PRETEND_RADIO
#define open fake_open
#define close fake_close
#define unlink fake_unlink
#define access fake_access
#define fcntl fake_fcntl
#define ioctl fake_ioctl
#define read fake_read
#define write fake_write
#define fopen fake_fopen
#define usleep fake_usleep
#define clock_gettime fake_clock_gettime
#define system fake_system
#define fork fake_fork
#define posix_spawn fake_posix_spawn
#define kill fake_kill
#define waitpid fake_waitpid
#define main pebble_main
#undef CLOCK_BOOTTIME
#define CLOCK_BOOTTIME 0
#endif
