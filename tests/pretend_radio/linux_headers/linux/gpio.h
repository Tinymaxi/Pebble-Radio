/* Only for computers without Linux's own headers, such as a Mac: the few names pebble-control uses. */
#pragma once
#include <stdint.h>

struct gpio_v2_line_values { uint64_t bits, mask; };
struct gpio_v2_line_config { uint64_t flags; };
struct gpio_v2_line_request {
    uint32_t offsets[64];
    char consumer[32];
    struct gpio_v2_line_config config;
    uint32_t num_lines;
    int fd;
};

#define GPIO_V2_LINE_FLAG_INPUT 4
#define GPIO_V2_LINE_FLAG_BIAS_PULL_UP 256
#define GPIO_V2_GET_LINE_IOCTL 1001
#define GPIO_V2_LINE_GET_VALUES_IOCTL 1002
