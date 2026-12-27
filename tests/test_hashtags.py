import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import hashtags as h


def video(channel, views, text):
    return {"snippet": {"title": "T", "description": text, "channelId": channel}, "statistics": {"viewCount": str(views)}}


class Hashtags(unittest.TestCase):
    def test_one_busy_channel_is_not_a_trend(self):
        vids = [video("a", 10 ** 7, "#spam")] * 9 + [video(c, 100, "#space #Space") for c in "abcdef"]
        self.assertEqual(h.count(vids), {"space": {"channels": 6, "usual_views": 100, "score": 600}})

    def test_popular_but_unrelated_tags_are_never_used(self):
        data = {"roblox": {"score": 9e9}, "humanbody": {"score": 8e9}, "engineering": {"score": 50}, "howitworks": {"score": 60}, "science": {"score": 10}}
        tags = h.pick(["machines"], ["petrol"], data)
        self.assertEqual(tags[:4], ["howitworks", "engineering", "science", "petrol"])
        self.assertEqual((len(tags), len(set(tags))), (h.COUNT, h.COUNT))
        self.assertFalse({"roblox", "humanbody"} & set(tags))

    def test_only_the_hashtag_line_changes_and_the_queue_order_stays(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "a.json")
            p.write_text(json.dumps({"title": "T #shorts", "description": "Text \u00e9.\n\nSources:\nx\n\n#old #tags", "themes": ["space"],
                                     "topic_tags": ["mars"], "approved": False}), encoding="utf-8")
            os.utime(p, (1000, 1000))
            tags = h.apply(p)
            item = json.loads(p.read_text(encoding="utf-8"))
            self.assertEqual(item["description"], "Text \u00e9.\n\nSources:\nx\n\n" + " ".join("#" + t for t in tags))
            self.assertEqual((p.stat().st_mtime, item["approved"], item["title"]), (1000, False, "T #shorts"))
            self.assertEqual(h.apply(p), tags)

    def test_a_video_without_themes_is_left_alone(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d, "a.json")
            p.write_text('{"description": "x #y"}', encoding="utf-8")
            self.assertIsNone(h.apply(p))
            self.assertEqual(p.read_text(encoding="utf-8"), '{"description": "x #y"}')


if __name__ == "__main__":
    unittest.main()
