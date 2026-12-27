"""Checks that a failed render can never pass as a finished one. Uses a pretend Blender."""
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import blender_run as br  # noqa: E402


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)

    def run_with(self, codes, frames_each):
        codes, made = list(codes), [0]

        def blender(cmd, **_):
            for _ in range(frames_each):
                (self.out / f"f_{made[0]:04d}.png").write_bytes(b"x")
                made[0] += 1
            return mock.Mock(returncode=codes.pop(0))
        with mock.patch.object(br.subprocess, "run", blender), mock.patch.object(br, "PAUSE", 0), \
                mock.patch.dict(os.environ, {"BLENDER": "blender"}), mock.patch("sys.stdout", io.StringIO()):
            return br.run_scene("x.py", ["--out", self.out], None), len(codes)

    def test_goes_on_while_there_is_progress(self):
        self.assertEqual(self.run_with([3] * 9 + [0], 1), (0, 0))

    def test_gives_up_without_progress(self):
        self.assertEqual(self.run_with([3] * 9, 0), (3, 5))

    def test_damaged_pictures_are_removed(self):
        end = b"\0\0\0\0IEND\xaeB`\x82"
        for name, data in (("f_0000.png", b"x" * 50 + end), ("f_0001.png", b"\0" * 62), ("f_0002.png", b"")):
            (self.out / name).write_bytes(data)
        with mock.patch("sys.stdout", io.StringIO()):
            br.drop_damaged(self.out)
        self.assertEqual([f.name for f in self.out.glob("*.png")], ["f_0000.png"])

    def test_identical_pictures_are_noticed(self):
        self.assertEqual(br.repeated(self.out), 1.0)
        for i in range(100):
            (self.out / f"f_{i:04d}.png").write_bytes(b"x" * (i + 1))
        self.assertLess(br.repeated(self.out), .1)
        for i in range(7, 100):
            (self.out / f"f_{i:04d}.png").write_bytes(b"x")
        self.assertGreater(br.repeated(self.out), .9)


if __name__ == "__main__":
    unittest.main()