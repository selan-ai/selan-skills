from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "youtube" / "scripts"))

from youtube import channel_url, paragraphs, track_of, video_id  # noqa: E402


class YouTubeTests(unittest.TestCase):
    def test_every_form_of_a_link_names_its_video(self) -> None:
        for link in ("jNQXAC9IVRw", "https://youtu.be/jNQXAC9IVRw?t=5", "https://www.youtube.com/watch?list=x&v=jNQXAC9IVRw",
                     "https://m.youtube.com/shorts/jNQXAC9IVRw", "https://youtube.com/live/jNQXAC9IVRw"):
            self.assertEqual(video_id(link), "jNQXAC9IVRw")

    def test_anything_else_is_refused(self) -> None:
        for refused in ("https://example.com/watch?v=jNQXAC9IVRw", "--exec", "words"):
            with self.assertRaises(SystemExit):
                video_id(refused)
            with self.assertRaises(SystemExit):
                channel_url(refused)

    def test_a_channel_is_read_from_its_name_or_link(self) -> None:
        for channel in ("@LaisvesTV", "https://www.youtube.com/@LaisvesTV/featured"):
            self.assertEqual(channel_url(channel), "https://www.youtube.com/@LaisvesTV/videos")

    def test_the_spoken_language_is_read_and_never_a_translation(self) -> None:
        automatic = {"en": [], "lt-orig": [], "lt": []}
        self.assertEqual(track_of({"automatic_captions": automatic}, None), ("lt", True))
        self.assertEqual(track_of({"subtitles": {"lt": []}, "automatic_captions": automatic}, "lt"), ("lt", False))
        self.assertIsNone(track_of({"automatic_captions": automatic}, "xx"))
        self.assertIsNone(track_of({"subtitles": {"live_chat": []}}, None))

    def test_captions_become_timed_lines(self) -> None:
        events = [{"tStartMs": 1000, "segs": [{"utf8": "Labas"}]}, {"tStartMs": 2000, "segs": [{"utf8": "\n"}]},
                  {"tStartMs": 9000, "segs": [{"utf8": "rytas"}]}, {"tStartMs": 3661000, "segs": [{"utf8": "Pabaiga"}]}]
        self.assertEqual(paragraphs({"events": events}), "[0:00:01] Labas rytas\n[1:01:01] Pabaiga")


if __name__ == "__main__":
    unittest.main()
