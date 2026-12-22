#!/usr/bin/env python3
"""Tests the real song page (pebble-upload) on any computer.

Every test starts the program with a music folder of its own and talks to it like a browser does.
For the radio's own WiFi, pretend_tools.sh stands in for nmcli and the other system tools.

usage:   python3 tests/test_song_page.py [-v]
"""
import json
import os
import random
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PROGRAM = os.environ.get("PEBBLE_UPLOAD", os.path.join(HERE, "..", "pi", "pebble-upload"))
TOOLS = os.path.join(HERE, "pretend_tools.sh")


def mp3(size=500):
    """Something that begins like an MP3."""
    return b"ID3" + random.randbytes(size)


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def has_ipv6():
    try:
        with socket.socket(socket.AF_INET6) as s:
            s.bind(("::1", 0))
        return True
    except OSError:
        return False


class SongPageTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.mkdtemp(prefix="pebble-")
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        self.music = os.path.join(self.folder, "Music")
        os.mkdir(self.music)

    # ---- The program ----

    def start(self, **settings):
        """Starts the song page and waits until it is ready."""
        self.port = free_port()
        self.logfile = os.path.join(self.folder, "log")
        environment = dict(os.environ, PEBBLE_MUSIC=self.music, PEBBLE_PORT=str(self.port), PEBBLE_IDLE="60",
                           PEBBLE_SOUNDS=os.path.join(self.folder, "no-sounds"), PEBBLE_HOTSPOT="",
                           PEBBLE_LOG=os.path.join(self.folder, "logbook"), PRETEND_PORT=str(self.port))
        environment.update(settings)
        with open(self.logfile, "w") as log:
            self.program = subprocess.Popen([sys.executable, PROGRAM], env=environment, stdout=log, stderr=log,
                                            start_new_session=True)
        self.addCleanup(self.kill)
        self.wait_for("ready on port")

    def kill(self):
        try:
            os.killpg(self.program.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        self.program.wait()

    def log(self):
        with open(self.logfile) as f:
            return f.read()

    def wait_for(self, text, seconds=10):
        """Waits until the program has written this into its log."""
        until = time.monotonic() + seconds
        while text not in self.log():
            if time.monotonic() > until:
                self.fail("not in the log after %d s: %s\n%s" % (seconds, text, self.log()))
            time.sleep(0.02)

    def assert_ends(self, within):
        try:
            self.assertEqual(self.program.wait(within), 0, self.log())
        except subprocess.TimeoutExpired:
            self.fail("still running after %s s\n%s" % (within, self.log()))

    def hold_both_buttons(self):
        """What pebble-control does when both buttons are held again."""
        self.program.send_signal(signal.SIGTERM)

    # ---- The browser ----

    def ask(self, path, data=None, host="127.0.0.1"):
        """GET, or POST if there is data. Returns the status and the answer."""
        try:
            with urllib.request.urlopen("http://%s:%d%s" % (host, self.port, path), data, timeout=10) as answer:
                return answer.status, answer.read().decode()
        except urllib.error.HTTPError as answer:
            with answer:
                return answer.code, answer.read().decode()

    def upload(self, name, data):
        return self.ask("/upload?name=" + urllib.parse.quote(name, safe=""), data)

    def delete(self, name):
        return self.ask("/delete?name=" + urllib.parse.quote(name, safe=""), b"")

    # ---- The music folder ----

    def put(self, name, data=b""):
        with open(os.path.join(self.music, name), "wb") as f:
            f.write(data)

    def files(self):
        return sorted(os.listdir(self.music))


class Songs(SongPageTest):
    def test_opens(self):
        """the page opens"""
        self.start()
        status, page = self.ask("/")
        self.assertEqual(status, 200)
        self.assertIn("<title>Pebble Radio songs</title>", page)

    @unittest.skipUnless(has_ipv6(), "this computer has no IPv6")
    def test_opens_over_ipv6(self):
        """the page opens over IPv6 too, which phones try first"""
        self.start()
        self.assertEqual(self.ask("/", host="[::1]")[0], 200)

    def test_list(self):
        """the list shows only the MP3s, by name, as the radio plays them"""
        for name in ("B song.mp3", "A song.mp3", "notes.txt", ".hidden.mp3"):
            self.put(name, mp3())
        self.start()
        status, answer = self.ask("/songs")
        self.assertEqual([song["name"] for song in json.loads(answer)["songs"]], ["A song.mp3", "B song.mp3"])
        self.assertGreater(json.loads(answer)["free"], 0)

    def test_upload(self):
        """an uploaded song arrives complete, and the radio pings"""
        self.start()
        song = mp3(300000)
        self.assertEqual(self.upload("New Song.mp3", song)[0], 200)
        with open(os.path.join(self.music, "New Song.mp3"), "rb") as f:
            self.assertEqual(f.read(), song)
        self.wait_for("sound song", 2)

    def test_folder_in_the_name(self):
        """a name with ../ still lands in the music folder"""
        self.start()
        self.assertEqual(self.upload("../../evil.mp3", mp3())[0], 200)
        self.assertEqual(self.files(), ["evil.mp3"])
        self.assertFalse(os.path.exists(os.path.join(self.folder, "evil.mp3")))

    def test_wrong_name(self):
        """a file that isn't called .mp3 is refused"""
        self.start()
        status, answer = self.upload("notes.txt", mp3())
        self.assertEqual(status, 400)
        self.assertIn("Only MP3 files", answer)
        self.assertEqual(self.files(), [])

    def test_wrong_content(self):
        """a file that is only called .mp3 is refused, and leaves nothing behind"""
        self.start()
        status, answer = self.upload("fake.mp3", b"hello world, not music")
        self.assertEqual(status, 400)
        self.assertIn("not an MP3", answer)
        self.assertEqual(self.files(), [])

    def test_accents(self):
        """a name with accents and a dash stays as it is"""
        self.start()
        self.assertEqual(self.upload("Café – Été.mp3", mp3())[0], 200)
        self.assertEqual(json.loads(self.ask("/songs")[1])["songs"][0]["name"], "Café – Été.mp3")

    def test_long_name(self):
        """a very long name is shortened"""
        self.start()
        status, answer = self.upload("x" * 300 + ".mp3", mp3())
        name = json.loads(answer)["name"]
        self.assertEqual((status, self.files()), (200, [name]))
        self.assertLessEqual(len(name.encode()), 200)
        self.assertTrue(name.endswith("x.mp3"))

    def test_cut_off(self):
        """an upload that is cut off halfway leaves nothing behind"""
        self.start()
        with socket.create_connection(("127.0.0.1", self.port)) as browser:
            browser.sendall(b"POST /upload?name=cut.mp3 HTTP/1.0\r\nContent-Length: 100000\r\n\r\n" + mp3(5000))
        self.wait_for("cut off 'cut.mp3'", 3)
        self.assertEqual(self.files(), [])

    def test_leftovers(self):
        """half a song from a power cut is cleared at the next start"""
        self.put(".upload-1-2.part", b"half a song")
        self.put("whole.mp3", mp3())
        self.start()
        self.assertEqual(self.files(), ["whole.mp3"])

    def test_full_card(self):
        """a full card is refused politely"""
        self.start(PEBBLE_KEEP_FREE=str(1 << 60))
        status, answer = self.upload("big.mp3", mp3())
        self.assertEqual(status, 507)
        self.assertIn("Not enough room", answer)
        self.assertEqual(self.files(), [])

    def test_delete(self):
        """a song can be deleted"""
        self.put("old.mp3", mp3())
        self.put("new.mp3", mp3())
        self.start()
        self.assertEqual(self.delete("old.mp3")[0], 200)
        self.assertEqual(self.files(), ["new.mp3"])

    def test_delete_something_else(self):
        """nothing but a song in the music folder can be deleted"""
        self.put("notes.txt")
        outside = os.path.join(self.folder, "outside.mp3")
        with open(outside, "wb") as f:
            f.write(mp3())
        self.start()
        for name in ("notes.txt", "../outside.mp3", outside, "not-there.mp3", ""):
            self.assertEqual(self.delete(name)[0], 404, name)
        self.assertEqual(self.files(), ["notes.txt"])
        self.assertTrue(os.path.exists(outside))


class Ending(SongPageTest):
    def test_done(self):
        """"Done" on the page ends it"""
        self.start()
        self.assertEqual(self.ask("/done", b"")[0], 200)
        self.assert_ends(within=3)

    def test_buttons(self):
        """holding both buttons again ends it"""
        self.start()
        self.hold_both_buttons()
        self.assert_ends(within=3)
        self.assertIn("told to stop", self.log())

    def test_without_use(self):
        """it ends by itself after a while without use, and not before"""
        self.start(PEBBLE_IDLE="2")
        began = time.monotonic()
        self.assert_ends(within=6)
        self.assertGreater(time.monotonic() - began, 1.8)
        self.assertIn("no use", self.log())

    def test_slow_upload(self):
        """a slow upload is not cut off, however long it takes"""
        self.start(PEBBLE_IDLE="1")
        with socket.create_connection(("127.0.0.1", self.port)) as browser:
            browser.sendall(b"POST /upload?name=slow.mp3 HTTP/1.0\r\nContent-Length: 7003\r\n\r\nID3")
            for wait in (0.1, 0.1, 1.5, 0.1, 0.1, 1.5, 0.1):       # twice longer than the page waits
                time.sleep(wait)
                browser.sendall(b"x" * 1000)
            self.assertIn(b" 200 ", browser.recv(1000))
        self.assertEqual(os.path.getsize(os.path.join(self.music, "slow.mp3")), 7003)
        self.assert_ends(within=5)


# What the pretend tools are asked to do
FRESH_WIFI = ["systemctl stop wpa_supplicant", "modprobe -r brcmfmac_cyw brcmfmac", "modprobe brcmfmac"]
FRESH_WIFI_AND_NM = ["systemctl stop NetworkManager"] + FRESH_WIFI + ["systemctl start NetworkManager"]
DOWN = "down after the page closed"


class WithPretendTools(SongPageTest):
    def setUp(self):
        super().setUp()
        self.tools = os.path.join(self.folder, "tools")
        self.callsfile = os.path.join(self.folder, "calls")
        os.mkdir(self.tools)
        for name in ("nmcli", "systemctl", "modprobe", "journalctl"):
            os.symlink(TOOLS, os.path.join(self.tools, name))

    def start_with_wifi(self, **settings):
        self.start(PEBBLE_HOTSPOT="pebble-hotspot", PEBBLE_TOOLS=self.tools, PRETEND_CALLS=self.callsfile, **settings)

    def calls(self):
        """What the system's tools were asked to do."""
        if not os.path.exists(self.callsfile):
            return []
        with open(self.callsfile) as f:
            return f.read().splitlines()

    def logbook(self):
        with open(os.path.join(self.folder, "logbook")) as f:
            return f.read()

    def done(self):
        self.assertEqual(self.ask("/done", b"")[0], 200)


class OwnWifi(WithPretendTools):
    def test_on_and_off(self):
        """the own WiFi goes on with the page, a ping tells so, and it goes off once the page is closed"""
        self.start_with_wifi()
        self.wait_for("sound song")
        self.assertIn('own WiFi "Pebble Radio" is on', self.log())
        self.assertEqual(self.calls(), ["up"])
        self.done()
        self.assert_ends(within=5)
        self.assertEqual(self.calls(), ["up", DOWN])
        self.assertIn("own WiFi is off", self.log())

    def test_off_with_the_buttons(self):
        """holding both buttons again closes the page, then its WiFi"""
        self.start_with_wifi()
        self.wait_for("sound song")
        self.hold_both_buttons()
        self.assert_ends(within=5)
        self.assertEqual(self.calls(), ["up", DOWN])

    def test_off_after_a_while(self):
        """without use, the page closes and then its WiFi"""
        self.start_with_wifi(PEBBLE_IDLE="1")
        self.assert_ends(within=8)
        self.assertEqual(self.calls(), ["up", DOWN])

    def test_buttons_while_starting(self):
        """held again while the WiFi is still starting: the page closes at once, the WiFi as soon as it is on"""
        self.start_with_wifi(PRETEND_UP_SLEEP="3")
        while self.calls() != ["up"]:
            time.sleep(0.02)
        self.hold_both_buttons()
        time.sleep(1)
        with socket.socket() as browser:
            self.assertNotEqual(browser.connect_ex(("127.0.0.1", self.port)), 0, "the page is still open")
        self.assertIsNone(self.program.poll(), "the program must wait for its WiFi")
        self.assert_ends(within=6)
        self.assertEqual(self.calls(), ["up", DOWN])

    def test_back_home(self):
        """afterwards the radio goes straight back to the WiFi it came from"""
        self.start_with_wifi(PRETEND_HOME="home-1234")
        self.wait_for("sound song")
        self.done()
        self.assert_ends(within=5)
        self.assertEqual(self.calls(), ["up", DOWN, "back to home-1234"])

    def test_does_not_go_off(self):
        """the own WiFi doesn't go off the first time: tried again, then back home"""
        self.start_with_wifi(PRETEND_HOME="home-1234", PRETEND_DOWN_FAILS="1")
        self.wait_for("sound song")
        self.done()
        self.assert_ends(within=8)
        self.assertEqual(self.calls(), ["up", DOWN, DOWN, "back to home-1234"])

    def test_fails_once(self):
        """the own WiFi doesn't start: the WiFi chip is started afresh, and the logbook says why"""
        self.start_with_wifi(PRETEND_UP_FAILS="1")
        self.wait_for("sound song")
        self.assertEqual(self.calls(), ["up"] + FRESH_WIFI + ["up"])
        for line in ("own WiFi did not start: Error: Connection activation failed.",
                     "    | a line of the journal", "    | a line of nmcli device"):
            self.assertIn(line, self.logbook())
        self.assertEqual(self.upload("Logged.mp3", mp3())[0], 200)
        self.assertIn("saved 'Logged.mp3'", self.logbook())
        self.done()
        self.assert_ends(within=5)
        self.assertEqual(self.calls(), ["up"] + FRESH_WIFI + ["up", DOWN])

    def test_fails_always(self):
        """the own WiFi doesn't start three times: the page closes by itself, without a ping"""
        self.start_with_wifi(PRETEND_UP_FAILS="9")
        self.assert_ends(within=12)
        self.assertEqual(self.calls(), ["up"] + FRESH_WIFI + ["up"] + FRESH_WIFI_AND_NM + ["up", DOWN])
        self.assertNotIn("sound", self.log())

    def test_no_password_yet(self):
        """as long as no WiFi password is set, the page works on the home WiFi, without a ping"""
        self.start_with_wifi(PRETEND_NO_PROFILE="1")
        self.wait_for("own WiFi did not start: Error: unknown connection")
        time.sleep(0.5)                 # time enough for repairs that would be in vain
        self.assertEqual(self.ask("/songs")[0], 200)
        self.assertEqual(self.calls(), ["up"])
        self.assertNotIn("sound", self.log())
        self.done()
        self.assert_ends(within=5)

    def test_not_wanted(self):
        """without an own WiFi the system's tools are never used"""
        self.start(PEBBLE_TOOLS=self.tools, PRETEND_CALLS=self.callsfile)
        self.done()
        self.assert_ends(within=3)
        self.assertEqual(self.calls(), [])

    def test_logbook(self):
        """the logbook is private, and loses its older half when it grows too long"""
        logbook = os.path.join(self.folder, "logbook")
        with open(logbook, "w") as f:
            f.write("old line\n" * 60000)
        self.start_with_wifi()
        self.wait_for("sound song")
        self.done()
        self.assert_ends(within=5)
        self.assertTrue(150000 < len(self.logbook()) < 250000, len(self.logbook()))
        self.assertIn("own WiFi is off", self.logbook()[-400:])
        self.assertEqual(os.stat(logbook).st_mode & 0o777, 0o600)


class WifiPassword(WithPretendTools):
    """sudo pebble-upload --wifi-password, with the answers typed in."""

    def setUp(self):
        super().setUp()
        self.profile = os.path.join(self.folder, "pebble-hotspot.nmconnection")

    def set_password(self, *typed):
        environment = dict(os.environ, PEBBLE_NM_DIR=self.folder, PEBBLE_TOOLS=self.tools,
                           PRETEND_CALLS=self.callsfile, PEBBLE_MUSIC=self.music)
        return subprocess.run([sys.executable, PROGRAM, "--wifi-password"], input="".join(line + "\n" for line in typed),
                              capture_output=True, text=True, env=environment, start_new_session=True, timeout=20)

    def profile_lines(self):
        with open(self.profile) as f:
            return f.read().splitlines()

    def test_set(self):
        """too short and mistyped passwords are refused, then a private WiFi profile is written"""
        run = self.set_password("short", "test-password-1", "test-password-2", "test-password-1", "test-password-1")
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertIn("can't be a WiFi password", run.stdout)
        self.assertIn("not the same", run.stdout)
        for line in ("ssid=Pebble Radio", "psk=test-password-1", "key-mgmt=wpa-psk", "mode=ap",
                     "autoconnect=false", "method=shared", "address1=10.42.0.1/24"):
            self.assertIn(line, self.profile_lines())
        self.assertEqual(os.stat(self.profile).st_mode & 0o777, 0o600)
        self.assertEqual(self.calls(), ["load " + self.profile])
        self.assertEqual([name for name in os.listdir(self.folder) if name.endswith(".new")], [])

    def test_change(self):
        """a new password keeps the profile, and a backslash is written the way NetworkManager reads it"""
        self.set_password("test-password-1", "test-password-1")
        uuid = [line for line in self.profile_lines() if line.startswith("uuid=")]
        self.assertEqual(self.set_password("back\\slash9", "back\\slash9").returncode, 0)
        self.assertIn("psk=back\\\\slash9", self.profile_lines())
        self.assertEqual([line for line in self.profile_lines() if line.startswith("uuid=")], uuid)

    def test_cancel(self):
        """when it is cancelled, nothing changes"""
        self.set_password("test-password-1", "test-password-1")
        before = self.profile_lines()
        run = self.set_password()
        self.assertEqual(run.returncode, 1)
        self.assertIn("Nothing changed", run.stdout)
        self.assertEqual(self.profile_lines(), before)


if __name__ == "__main__":
    unittest.main()
