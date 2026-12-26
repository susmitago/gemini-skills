"""Duration limits of generate_video.py. Runs offline, without the google-genai SDK:

    python3 -m unittest discover tests
"""

import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

SKILL = Path(__file__).resolve().parent.parent / "skills" / "gemini-omni-flash-api"
sys.path.insert(0, str(SKILL / "scripts" / "video"))
for name in ("google", "google.genai", "google.genai.types", "google.genai.errors"):
    sys.modules.setdefault(name, mock.MagicMock())

import generate_video as gv  # noqa: E402


class DurationLimitTest(unittest.TestCase):
    def generate(self, **kwargs):
        """Runs up to the first upload, which only happens once the arguments are accepted."""
        uploaded = RuntimeError("reached the upload")
        with mock.patch.dict("os.environ", {"GEMINI_API_KEY": "test"}), \
                mock.patch.object(gv, "resolve_or_upload_asset", side_effect=uploaded):
            gv.generate_video("Extend this video", **kwargs)

    def test_too_long_is_rejected_before_uploading(self):
        for kwargs in (
            {"extend_video": "clip.mp4"},
            {"task": "extend", "video_path": "clip.mp4"},
            {"first_frame": "a.png", "last_frame": "b.png"},
            {"video_reference": ["a.mp4", "b.mp4"]},
        ):
            for duration in ("11", "15s", 15):
                with self.subTest(duration=duration, **kwargs):
                    with self.assertRaisesRegex(ValueError, "3 to 10 seconds maximum"):
                        self.generate(duration=duration, **kwargs)

    def test_supported_durations_are_accepted(self):
        for kwargs in (
            {"extend_video": "clip.mp4", "duration": "10"},
            {"extend_video": "clip.mp4"},
            {"first_frame": "a.png", "duration": "15"},
            {"video_reference": "a.mp4", "duration": "15"},
        ):
            with self.subTest(**kwargs):
                with self.assertRaisesRegex(RuntimeError, "reached the upload"):
                    self.generate(**kwargs)

    def test_batch_example_in_the_skill_is_within_the_limits(self):
        text = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        blocks = [json.loads(b) for b in re.findall(r"```json\n\s*(\[.*?\])\s*```", text, re.S)]
        jobs = [job for block in blocks for job in block if "prompt" in job]
        self.assertTrue(any("extend" in job for job in jobs))
        for job in jobs:
            references = job.get("video_reference") or []
            gv.validate_duration_for_mode(
                gv.parse_and_validate_duration(job.get("duration")),
                first_frame=job.get("first_frame"),
                last_frame=job.get("last_frame"),
                extend_video=job.get("extend"),
                task=job.get("task"),
                reference_videos=len(references) if isinstance(references, list) else 1,
            )


if __name__ == "__main__":
    unittest.main()
