"""Checks the Telegram bot against a pretend Telegram. Sends nothing."""
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import telegram_bot as bot  # noqa: E402
import youtube  # noqa: E402

ME, STRANGER = 111, 222
REAL_HEARTBEAT = bot.heartbeat


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for d in ("queue", "output", "state", "secrets"):
            (self.root / d).mkdir()
        (self.root / "secrets/telegram_code.txt").write_text("482913")
        self.calls, self.updates = [], []
        for target, name, value in ((bot, "heartbeat", lambda state: None), (bot, "start", lambda job: job()), (bot, "_sending", {"busy": False, "news": []}), (bot, "ROOT", self.root), (youtube, "ROOT", self.root), (bot, "call", self.fake),
                                    (youtube, "STATE", self.root / "state/uploads.json"), (youtube, "TOKEN", self.root / "secrets/token.json")):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        (self.root / "output/a.mp4").write_bytes(b"film")
        (self.root / "queue/a.json").write_text(json.dumps(
            {"video": "output/a.mp4", "title": "Title #shorts", "description": "Text #space", "tags": [], "approved": False}))

    def fake(self, method, video=None, wait=0, **fields):
        self.calls.append((method, fields))
        if method == "getUpdates":
            out, self.updates = self.updates, []
            return out
        return {}

    def say(self, who, text, kind="private"):
        self.updates.append({"update_id": 5, "message": {"from": {"id": who}, "chat": {"id": who, "type": kind}, "text": text}})

    def tap(self, who, data):
        self.updates.append({"update_id": 6, "callback_query": {"id": "q", "from": {"id": who}, "data": data, "message": {
            "message_id": 9, "chat": {"id": who}, "video": {}}}})

    def go(self):
        self.calls.clear()
        bot.step(bot.load(), wait=0, log=lambda text: None)
        return [m for m, _ in self.calls]

    def approved(self):
        return json.loads((self.root / "queue/a.json").read_text(encoding="utf-8"))["approved"]

    def pair(self):
        self.say(ME, "482913")
        self.go()

    def button(self):
        self.go()
        fields = next(f for m, f in self.calls if m == "sendVideo")
        return [b["callback_data"] for b in fields["reply_markup"]["inline_keyboard"][0]]

    def test_one_status_message_is_kept_fresh(self):
        state, gone = {"owner": ME, "offset": 0, "sent": {}, "wrong": 0}, []

        def call(method, **fields):
            self.calls.append((method, fields))
            if method in gone:
                raise RuntimeError("refused")
            return {"message_id": 70 + len(self.calls)}
        with mock.patch.object(bot, "call", call):
            for now, refuse, want in ((1000, [], ["sendMessage", "pinChatMessage"]), (1300, [], []), (1700, [], ["editMessageText"]),
                                      (2400, ["editMessageText", "pinChatMessage"], ["editMessageText", "sendMessage", "pinChatMessage"]),
                                      (3100, ["editMessageText", "sendMessage"], ["editMessageText", "sendMessage"]), (3130, [], [])):
                self.calls.clear()
                gone[:] = refuse
                try:
                    REAL_HEARTBEAT(state, now)
                except RuntimeError:
                    pass
                state = bot.load()                  # as the running bot does
                self.assertEqual([m for m, _ in self.calls], want, now)
        self.assertEqual(state["owner"], ME)

    def test_a_video_with_a_song_comes_without_buttons(self):
        path = self.root / "queue/a.json"
        path.write_text(json.dumps(json.loads(path.read_text(encoding="utf-8")) | {"song": "A song", "song_at": "it starts"}), encoding="utf-8")
        self.pair()
        self.go()
        bot_calls = [f for m, f in self.calls if m == "sendVideo"]
        self.assertNotIn("reply_markup", bot_calls[0])
        self.assertIn("A song", bot_calls[0]["caption"])

    def test_only_the_code_connects(self):
        self.say(STRANGER, "/start")
        self.say(STRANGER, "111111")
        self.go()
        self.assertIsNone(bot.load()["owner"])
        self.assertNotIn("sendVideo", self.go())
        self.say(ME, "/start 482913")
        self.go()
        self.assertEqual(bot.load()["owner"], ME)

    def test_guessing_is_stopped(self):
        for i in range(bot.MAX_WRONG):
            self.say(STRANGER, str(100000 + i))
        self.say(STRANGER, "482913")
        self.go()
        self.assertIsNone(bot.load()["owner"])

    def test_sent_once_then_again_when_remade(self):
        self.pair()
        self.assertIn("sendVideo", self.go())
        self.assertNotIn("sendVideo", self.go())
        import os
        os.utime(self.root / "output/a.mp4", (5000, 5000))
        self.assertIn("sendVideo", self.go())

    def test_cover_comes_before_its_video(self):
        self.pair()
        (self.root / "output/a_cover.jpg").write_bytes(b"jpg")
        done = [m for m in self.go() if m.startswith("send")]
        self.assertEqual(done, ["sendPhoto", "sendVideo"])

    def test_a_failed_video_does_not_repeat_the_cover(self):
        self.pair()
        (self.root / "output/a_cover.jpg").write_bytes(b"jpg")
        import os
        os.utime(self.root / "output/a.mp4", (7000, 7000))
        good, broken = bot.call, [True]

        def call(method, **fields):
            if method == "sendVideo" and broken[0]:
                self.calls.append(("tried", {}))
                raise ConnectionError("weak")
            return good(method, **{k: v for k, v in fields.items() if k != "photo"})
        clock = [time.time()]
        with mock.patch.object(bot, "call", call), mock.patch.object(bot.time, "time", lambda: clock[0]):
            seen = [[m for m in self.go() if m != "getUpdates"]]
            seen.append([m for m in self.go() if m != "getUpdates"])      # waits before trying again
            for step in range(3):
                clock[0] += 700
                broken[0] = step < 1
                seen.append([m for m in self.go() if m != "getUpdates"])
        self.assertEqual(seen, [["sendPhoto", "tried"], [], ["tried", "sendMessage"], ["sendVideo"], []])

    def test_choose_a_time(self):
        self.pair()
        self.go()
        first = next((f for m, f in self.calls if m == "sendVideo"), None)
        import os
        os.utime(self.root / "output/a.mp4", (8000, 8000))
        self.go()
        first = next(f for m, f in self.calls if m == "sendVideo")
        self.tap(ME, first["reply_markup"]["inline_keyboard"][1][0]["callback_data"])
        self.go()
        times = next(f for m, f in self.calls if m == "editMessageCaption")["reply_markup"]["inline_keyboard"]
        self.assertIs(self.approved(), False)                              # looking at the times approves nothing
        self.assertTrue(all(len(b["callback_data"]) <= 64 for row in times for b in row))
        wish = times[1][1]["callback_data"]
        self.tap(STRANGER, wish)
        self.go()
        self.assertIs(self.approved(), False)
        self.tap(ME, wish)
        self.go()
        self.assertIs(self.approved(), True)
        self.assertEqual(f"{youtube.make_plan()[0][0][1]:%Y%m%d%H%M}", wish[-12:])
        self.tap(ME, times[-1][0]["callback_data"])                       # type another time
        self.go()
        self.say(ME, "soon")
        self.go()
        self.assertEqual(f"{youtube.make_plan()[0][0][1]:%Y%m%d%H%M}", wish[-12:])
        self.say(ME, "tomorrow 7:35 pm")
        self.assertIn("editMessageCaption", self.go())
        self.assertEqual(f"{youtube.make_plan()[0][0][1]:%H:%M}", "19:35")
        self.assertIsNone(bot.load()["asking"])
        self.say(ME, "/status")
        self.go()
        self.assertIn("Laptop", next(f for m, f in self.calls if m == "sendMessage")["text"])

    def test_approve_then_change_mind(self):
        self.pair()
        yes, no = self.button()
        self.tap(ME, yes)
        self.assertIn("editMessageCaption", self.go())
        self.assertIs(self.approved(), True)
        self.tap(ME, no)
        self.go()
        self.assertEqual(self.approved(), "rejected")

    def test_stranger_cannot_approve(self):
        self.pair()
        yes, _ = self.button()
        self.tap(STRANGER, yes)
        self.go()
        self.assertIs(self.approved(), False)
        self.say(STRANGER, "/status")
        self.assertNotIn("sendMessage", self.go())

    def test_old_version_and_bad_data_do_nothing(self):
        self.pair()
        for data in ("a:1:a", "a:1:../secrets", "x", "a:1:missing"):
            self.tap(ME, data)
        self.go()
        self.assertIs(self.approved(), False)

    def test_messages_wait_for_a_connection(self):
        self.pair()
        bot.notify("hello")
        self.go()
        self.assertIn(("sendMessage", {"chat_id": ME, "text": "hello"}), self.calls)
        self.assertEqual(bot._outbox, [])


if __name__ == "__main__":
    unittest.main()
