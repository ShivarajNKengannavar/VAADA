"""Checks the autopilot in a temporary folder with a pretend video maker. Renders and uploads nothing."""
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import autopilot as ap  # noqa: E402

MAKER = """import subprocess, sys, time
from pathlib import Path
root, key = Path(__file__).parent, Path(sys.argv[1]).stem
mode = (root / "mode").read_text()
if mode == "fail": sys.exit(1)
if mode == "slow":
    child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
    (root / "child").write_text(str(child.pid)); time.sleep(60)
(root / "output" / f"{key}.mp4").write_bytes(b"x")
"""


def alive(pid):
    out = ap.subprocess.run(["tasklist", "/FI", f"PID eq {pid}"], capture_output=True, text=True).stdout
    return str(pid) in out


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for d in ("queue", "stories", "output", "state", "build", "secrets"):
            (self.root / d).mkdir()
        (self.root / "make_video.py").write_text(MAKER)
        for k, v in dict(ROOT=self.root, STATE=self.root / "state", PYTHON=Path(sys.executable), PAUSE=.1).items():
            p = mock.patch.object(ap, k, v)
            p.start()
            self.addCleanup(p.stop)

    def add(self, key, age=0, story=True, **extra):
        path = self.root / f"queue/{key}.json"
        path.write_text(json.dumps({"video": f"output/{key}.mp4", "approved": False} | extra))
        os.utime(path, (time.time() - age,) * 2)
        if story:
            (self.root / f"stories/{key}.json").write_text("{}")

    def test_picks_oldest_unfinished(self):
        self.add("new")
        self.add("old", 50)
        self.add("done", 90)
        (self.root / "output/done.mp4").write_bytes(b"x")
        self.add("noscript", 99, story=False)
        self.add("refused", 98, approved="rejected")
        self.assertEqual(ap.next_video()[0], "old")

    def test_awake_only_while_asked(self):
        self.addCleanup(ap.keep_awake, False)
        ap.keep_awake(True)
        self.assertEqual(ap.keep_awake(False), 0x80000001)      # Windows returns the setting before the call
        self.assertEqual(ap.keep_awake(False), 0x80000000)

    def test_power_messages(self):
        watch = ap.PowerWatch()
        with mock.patch.object(ap.telegram_bot, "notify") as notify:
            for plugged, percent, sent in ((True, 100, 0), (False, 100, 0), (True, 100, 0), (False, 99, 0), (False, 99, 0), (False, 98, 1), (False, 60, 1),
                                           (False, 15, 2), (False, 14, 2), (True, 14, 2), (True, 15, 2), (True, 16, 3), (True, 50, 3)):
                watch.look(plugged, percent, True)
                self.assertEqual(notify.call_count, sent, (plugged, percent))
            self.assertIn("back", notify.call_args.args[0])
            for _ in range(5):
                watch.look(False, 10, False)       # nothing to render: no messages
            self.assertEqual(notify.call_count, 3)

    def test_battery_rules(self):
        for state, going, starting in (((True, 3), True, True), ((False, 90), True, True), ((False, 18), True, False), ((False, 15), False, False)):
            with mock.patch.object(ap, "battery", lambda: state):
                self.assertEqual((ap.enough_power(ap.STOP_AT), ap.enough_power(ap.START_AT)), (going, starting), state)

    def test_last_messages_leave_before_sleep(self):
        left = [2, 1, 0]
        with mock.patch.object(ap, "battery", lambda: (False, 10)), mock.patch.object(ap.telegram_bot, "pending", lambda: left.pop(0)), \
                mock.patch.object(ap.time, "sleep"), mock.patch.object(ap, "keep_awake") as awake:
            ap.rest()
        self.assertEqual(left, [])
        awake.assert_called_once_with(False)

    def test_stays_awake_until_the_video_is_delivered(self):
        bot = ap.telegram_bot
        self.add("a")
        (self.root / "output/a.mp4").write_bytes(b"x")
        state = bot.load() | {"owner": 1, "sent": {}}
        with mock.patch.multiple(bot, ROOT=self.root, load=lambda: state, token=lambda: "t"), \
                mock.patch.multiple(bot.youtube, load_state=lambda: {}, make_plan=lambda: ([], [])):
            self.assertTrue(bot.undelivered())
            self.assertFalse(bot.undelivered(hours=0))             # not for ever
            state["sent"]["a"] = int((self.root / "output/a.mp4").stat().st_mtime)
            self.assertFalse(bot.undelivered())

    def test_alive_signal_only_goes_to_the_monitor(self):
        good = "https://hc-ping.com/12345678-1234-1234-1234-123456789abc"
        path = self.root / "secrets/monitor_url.txt"
        with mock.patch.object(ap.urllib.request, "urlopen") as send:
            send.return_value.__enter__.return_value.status = 200
            self.assertFalse(ap.alive_signal())
            for wrong in ("", "http" + good[5:], "https://example.com/" + good[-36:], good + "/fail"):
                path.write_text(wrong)
                self.assertFalse(ap.alive_signal(), wrong)
            send.assert_not_called()
            path.write_text(good + "\n", encoding="utf-8-sig")       # as Notepad may save it
            self.assertTrue(ap.alive_signal())
        request = send.call_args.args[0]
        self.assertEqual((request.full_url, request.data, request.headers), (good, None, {"User-agent": "laptop"}))

    def test_untested_story_is_left_alone(self):
        (self.root / "stories/cut.json").write_text("{}")
        self.assertIsNone(ap.next_video())

    def test_success(self):
        self.add("a")
        (self.root / "mode").write_text("ok")
        with mock.patch.object(ap, "battery", lambda: (True, 100)), mock.patch.object(ap, "looks_right", lambda *_: True):
            ap.render(*ap.next_video())
        self.assertIsNone(ap.next_video())
        self.assertEqual(ap.failures(), {})

    def test_gives_up_after_two_failures(self):
        self.add("a")
        (self.root / "mode").write_text("fail")
        with mock.patch.object(ap, "battery", lambda: (True, 100)):
            ap.render(*ap.next_video())
            ap.render(*ap.next_video())
        self.assertIsNone(ap.next_video())

    def test_broken_file_is_not_offered(self):
        self.add("a")
        (self.root / "mode").write_text("ok")
        with mock.patch.object(ap, "battery", lambda: (True, 100)):
            ap.render(*ap.next_video())            # the pretend file is not a real video
        self.assertFalse((self.root / "output/a.mp4").exists())
        self.assertEqual(ap.failures(), {"a": 1})

    def test_an_empty_battery_stops_everything_and_keeps_the_job(self):
        self.add("a")
        (self.root / "mode").write_text("slow")
        level = [False, 80]
        with mock.patch.object(ap, "battery", lambda: tuple(level)):
            t = threading.Thread(target=ap.render, args=ap.next_video())
            t.start()
            for _ in range(200):
                if (self.root / "child").exists() and (self.root / "child").read_text():
                    break
                time.sleep(.1)
            pid = (self.root / "child").read_text()
            self.assertTrue(alive(pid))
            time.sleep(.5)
            self.assertTrue(alive(pid))            # it carries on without the charger
            level[1] = 15
            t.join(20)
        self.assertFalse(t.is_alive())
        self.assertFalse(alive(pid))
        self.assertEqual((ap.next_video()[0], ap.failures()), ("a", {}))

    def test_a_video_on_hold_waits(self):
        self.add("held", 50, hold=True)
        self.assertIsNone(ap.next_video())
        self.add("next")
        self.assertEqual(ap.next_video()[0], "next")

    def test_reports_reach_the_phone(self):
        (self.root / "secrets/token.json").write_text("{}")
        out = "x\nNOTIFY " + json.dumps("hello \u2705") + "\n"
        with mock.patch.object(ap.subprocess, "run", return_value=mock.Mock(stdout=out, stderr="", returncode=0)), \
                mock.patch.object(ap.telegram_bot, "notify") as notify:
            ap.insights()
        notify.assert_called_once_with("hello \u2705")

    def test_no_upload_without_youtube(self):
        with mock.patch.object(ap.subprocess, "run") as run:
            ap.upload()
            run.assert_not_called()
            (self.root / "secrets/token.json").write_text("{}")
            run.return_value = mock.Mock(stdout="  uploaded https://youtu.be/x\n", stderr="", returncode=0)
            ap.upload()
        self.assertEqual(run.call_args.args[0][-1], "schedule")

    def test_uploads_continue_during_a_render(self):
        self.add("a")
        twice, calls = threading.Event(), []

        def upload():
            calls.append(1)
            if len(calls) == 2:
                twice.set()
                raise SystemExit                   # ends the upload thread

        def render(*_):
            self.assertTrue(twice.wait(10))
            raise SystemExit                       # ends the main loop

        with mock.patch.multiple(ap, UPLOAD_EVERY=.05, upload=upload, insights=lambda: None, render=render, open_page=lambda: None,
                                 battery=lambda: (True, 100), someone_else_renders=lambda: False), \
                mock.patch.object(ap.telegram_bot, "run", lambda log: None):
            self.assertRaises(SystemExit, ap.main)


if __name__ == "__main__":
    unittest.main()
