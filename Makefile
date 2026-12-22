# Pebble Radio
#
#   make                builds the radio's program and its sounds
#   sudo make install   puts everything in its place, on the Raspberry Pi
#   make test           runs all tests, on any computer with Python 3 and a C compiler

CFLAGS ?= -O2 -Wall -Wextra
PREFIX = $(DESTDIR)/usr/local

all: build/pebble-control build/sounds/chime.wav

build/pebble-control: pi/pebble-control.c
	mkdir -p build
	$(CC) $(CFLAGS) -o $@ $<

build/sounds/chime.wav: pi/make-sounds.py
	mkdir -p build/sounds
	python3 pi/make-sounds.py build/sounds

install: all
	install -d $(PREFIX)/bin $(PREFIX)/sbin $(PREFIX)/share/pebble
	install -m 755 build/pebble-control pi/pebble-player pi/pebble-upload $(PREFIX)/bin
	install -m 755 pi/pebble-init $(PREFIX)/sbin
	install -m 644 build/sounds/*.wav $(PREFIX)/share/pebble

test:
	python3 tests/test_control.py
	python3 tests/test_song_page.py

clean:
	rm -rf build

.PHONY: all install test clean
