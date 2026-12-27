"""Checks the insights with a pretend YouTube, in a temporary folder."""
import contextlib
import datetime as dt
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import insights  # noqa: E402
import youtube  # noqa: E402

T0 = dt.datetime(2027, 1, 10, 9, 0).astimezone()


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.root, self.yt = Path(tmp.name), mock.MagicMock()
        for name, value in (("ROOT", self.root), ("STATE", self.root / "state/uploads.json"), ("service", lambda: self.yt)):
            p = mock.patch.object(youtube, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.listed = self.yt.videos.return_value.list.return_value.execute

    def said(self, action, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            action(*args)
        return [json.loads(line[7:]) for line in out.getvalue().splitlines() if line.startswith("NOTIFY ")]

    def video(self, key, views, day=0, privacy="public"):
        state = youtube.load_state()
        state[key] = {"status": "scheduled", "publish_at": (T0 + dt.timedelta(days=day)).isoformat(), "video_id": "id" + key}
        youtube.save_state(state)
        return {"id": "id" + key, "snippet": {"title": f"What's inside {key}? #shorts"}, "status": {"privacyStatus": privacy},
                "statistics": {"viewCount": str(views), "likeCount": "2"}}

    def test_styles(self):
        for title, want in (("What if you fell in?", "What if..."), ("What's REALLY Inside Your Pencil?", "What's inside..."),
                            ("Why Do Bicycles Click?", "Why..."), ("Petrol Nozzle Works #shorts", "How it works"), ("A red door", "Statement")):
            self.assertEqual(insights.style(title), want)

    def test_report_waits_three_days_and_speaks_once(self):
        self.listed.return_value = {"items": [self.video("a", 300)]}
        self.assertEqual(self.said(insights.report, T0 + dt.timedelta(days=2.9)), [])
        said = self.said(insights.report, T0 + dt.timedelta(days=3))
        self.assertIn("300 views", said[0])
        self.assertIn("Too early", said[0])
        self.assertEqual(self.said(insights.report, T0 + dt.timedelta(days=4)), [])

    def test_hit_and_flop_against_our_usual(self):
        insights.write("results.json", {k: {"per_day": 100} for k in "xyz"})
        self.listed.return_value = {"items": [self.video("hit", 1200), self.video("flop", 60)]}
        said = {("hit" if "inside hit" in s else "flop"): s for s in self.said(insights.report, T0 + dt.timedelta(days=3))}
        self.assertIn("4.0x your usual: a hit", said["hit"])
        self.assertIn("weaker", said["flop"])

    def test_no_views_and_private_videos(self):
        insights.write("results.json", {k: {"per_day": 0} for k in "xyz"})
        self.listed.return_value = {"items": [self.video("a", 5), self.video("b", 0, privacy="private")]}
        said = self.said(insights.report, T0 + dt.timedelta(days=3))
        self.assertEqual(len(said), 1)
        self.assertIn("nothing to compare", said[0])

    def test_winners_beat_their_own_channel(self):
        rows = [{"id": "v1", "channel": "UCa", "title": "Why Do Bikes Click?", "views": 9000}, {"id": "v2", "channel": "UCb", "title": "How locks work", "views": 9000},
                {"id": "v3", "channel": "UCa", "title": "again", "views": 9}]
        usual = {"UCa": 1000, "UCb": 8000}
        with mock.patch.object(youtube, "find_trends", lambda: rows), mock.patch.object(insights, "usual_views", lambda yt, c, skip: usual[c]):
            hits, hooks = insights.winners()
            self.assertEqual([(h["id"], h["times"]) for h in hits], [("v1", 9.0)])
            self.assertEqual(hooks[0]["style"], "Why...")

    def test_weekly_digest_once_a_week(self):
        hit = [{"title": "Why?", "views": 9, "times": 9.0}], [{"style": "Why..."}]
        with mock.patch.object(insights, "winners", return_value=hit), mock.patch.object(insights.hashtags, "refresh"):
            counts = [len(self.said(insights.tick, T0 + dt.timedelta(days=d))) for d in (0, 1, 6.9, 7.1)]
        self.assertEqual(counts, [1, 0, 0, 1])

    def test_middle_views_skip_the_video_itself(self):
        self.yt.playlistItems.return_value.list.return_value.execute.return_value = {
            "items": [{"contentDetails": {"videoId": f"v{i}"}} for i in range(7)]}
        self.listed.return_value = {"items": [{"statistics": {"viewCount": str(n)}} for n in (1, 2, 3, 4, 100, 200)]}
        self.assertEqual(insights.usual_views(self.yt, "UCabc", "v0"), 3.5)
        self.assertNotIn("v0", self.yt.videos.return_value.list.call_args.kwargs["id"].split(","))


if __name__ == "__main__":
    unittest.main()
