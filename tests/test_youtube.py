"""Offline checks of scheduling and trend ranking. Uses a temporary folder and a fake YouTube."""
import datetime as dt
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import youtube  # noqa: E402


class FakeYouTube:
    def __init__(self, fail=False):
        self.bodies, self.fail = [], fail

    def videos(self):
        return self

    captions = videos

    def insert(self, part, body, media_body):
        if "status" in body:
            self.bodies.append(body)
        return self

    def next_chunk(self, num_retries=0):
        if self.fail:
            raise ConnectionError("network lost")
        return None, {"id": f"vid{len(self.bodies)}"}

    def execute(self, num_retries=0):
        return {}


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "queue").mkdir()
        (self.root / "v.mp4").write_bytes(b"x")
        for k, v in (("ROOT", self.root), ("STATE", self.root / "state/uploads.json"),
                     ("CONFIG", youtube.CONFIG | {"post_times": ["12:00", "18:00", "21:00"]})):
            p = mock.patch.object(youtube, k, v)
            p.start()
            self.addCleanup(p.stop)

    def add(self, name, **extra):
        item = dict(video="v.mp4", title=name, description="d", tags=[], approved=True)
        (self.root / f"queue/{name}.json").write_text(json.dumps(item | extra), encoding="utf-8")

    def test_three_a_day_then_next_day(self):
        for n in "abcd":
            self.add(n)
        now = dt.datetime(2027, 1, 5, 9, 0).astimezone()
        times = [f"{w:%d %H:%M}" for _, w in youtube.make_plan(now)[0]]
        self.assertEqual(times, ["05 12:00", "05 18:00", "05 21:00", "06 12:00"])

    def test_cover_waits_for_processing_and_is_added_once(self):
        (self.root / "output").mkdir()
        (self.root / "output/a_cover.jpg").write_bytes(b"jpg")
        youtube.save_state({"a": {"status": "scheduled", "publish_at": "x", "video_id": "v1"}})
        yt = mock.MagicMock()
        listed = yt.videos.return_value.list.return_value.execute
        with mock.patch.object(youtube, "service", lambda: yt):
            for status, calls in (("processing", 0), ("succeeded", 1), ("succeeded", 1)):
                listed.return_value = {"items": [{"id": "v1", "processingDetails": {"processingStatus": status}}]}
                youtube.schedule()
                self.assertEqual(yt.thumbnails.return_value.set.call_count, calls)
        self.assertTrue(youtube.load_state()["a"]["cover"])

    def test_too_close_slot_is_skipped(self):
        self.add("a")
        now = dt.datetime(2027, 1, 5, 11, 45).astimezone()
        self.assertEqual(f"{youtube.make_plan(now)[0][0][1]:%H:%M}", "18:00")

    def test_unapproved_and_missing_files_wait(self):
        self.add("a", approved=False)
        self.add("b", video="gone.mp4")
        plan, waiting = youtube.make_plan()
        self.assertEqual((plan, len(waiting)), ([], 2))

    def test_uploads_private_once_with_utc_time(self):
        self.add("a")
        self.add("b")
        yt = FakeYouTube()
        with mock.patch.object(youtube, "service", lambda: yt):
            youtube.schedule()
            youtube.schedule()
        self.assertEqual(len(yt.bodies), 2)
        self.assertEqual({b["status"]["privacyStatus"] for b in yt.bodies}, {"private"})
        saved = youtube.load_state()
        self.assertEqual(len({v["publish_at"] for v in saved.values()}), 2)
        sent = dt.datetime.fromisoformat(yt.bodies[0]["status"]["publishAt"].replace("Z", "+00:00"))
        self.assertEqual(sent, dt.datetime.fromisoformat(saved["a"]["publish_at"]))

    def test_interrupted_upload_is_not_repeated(self):
        self.add("a")
        with mock.patch.object(youtube, "service", lambda: FakeYouTube(fail=True)):
            self.assertRaises(ConnectionError, youtube.schedule)
        plan, waiting = youtube.make_plan()
        self.assertEqual(plan, [])
        self.assertIn("interrupted", waiting[0][1])

    def test_small_channel_hit_ranks_first(self):
        now = dt.datetime(2027, 1, 11, tzinfo=dt.timezone.utc)

        def video(i, views, ch, length="PT30S"):
            return {"id": i, "contentDetails": {"duration": length}, "statistics": {"viewCount": str(views)},
                    "snippet": {"publishedAt": "2027-01-01T00:00:00Z", "channelId": ch, "title": i}}
        rows = youtube.rank([video("big", 2_000_000, "B"), video("small", 1_000_000, "S"),
                             video("long", 9_000_000, "S", "PT3M")], {"B": 20_000_000, "S": 5_000}, now)
        self.assertEqual([r["title"] for r in rows], ["small", "big"])


if __name__ == "__main__":
    unittest.main()
