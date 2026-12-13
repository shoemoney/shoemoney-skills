"""Run with python3 walkthrough/scripts/test_merge.py from any checkout."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

MERGE = Path(__file__).with_name("merge_chapters.py").resolve()


class ChapterTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.chapter = self.root / "chapters" / "01-start"
        self.chapter.mkdir(parents=True)
        (self.root / "brand.json").write_text('{"name":"Example"}')
        (self.root / "outline.json").write_text('{"chapters":{"01-start":"Start"}}')
        (self.chapter / "open.png").touch()
        self.scene = dict(id="A1", narration="Open the map.", clips=[dict(path="open.png")])
        self.story = self.root / "storyboard.json"

    def merge(self, *flags, fails=False):
        (self.chapter / "scenes.json").write_text(json.dumps([self.scene]))
        result = subprocess.run([sys.executable, MERGE, "--project", self.root, *flags],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, int(fails), result.stderr)

    def test_voice_edits_survive_until_reset(self):
        self.merge()
        self.scene["narration"] = "Try the new map."
        self.merge()
        self.assertIn("Open the map.", self.story.read_text())
        self.merge("--reset-narration")
        self.assertIn("Try the new map.", self.story.read_text())

    def test_result_audio(self):
        (self.chapter / "clip.wav").touch()
        self.scene.update(result_audio="clip.wav", result_caption="Listen.")
        self.merge()
        result = json.loads(self.story.read_text())["scenes"][1]
        self.assertEqual(result["id"], "A1R")
        self.assertFalse(result["music"])
        self.assertEqual(result["audio_source"], "chapters/01-start/clip.wav")

    def test_incomplete_merge_preserves_work(self):
        self.merge()
        before = self.story.read_bytes()
        self.scene.update(result_audio="missing.wav")
        self.merge(fails=True)
        self.assertEqual(self.story.read_bytes(), before)

    def test_reject_escape(self):
        self.scene["clips"] = [dict(path="../../brand.json")]
        self.merge(fails=True)
        self.assertFalse(self.story.exists())


if __name__ == "__main__":
    unittest.main()
