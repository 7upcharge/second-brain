import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from app.capture.transcripts import (find_sessions, folder_label, format_digest, read_session,
                                     redact)

SINCE = datetime(2026, 12, 18, tzinfo=timezone.utc)


def record(kind, content, ts="2026-12-18T10:00:00Z", **extra):
    return json.dumps({"type": kind, "timestamp": ts, "message": {"content": content}, **extra})


class RedactTests(unittest.TestCase):
    def test_masks_secrets(self):
        text = redact("key sk-abcdefghijklmnopqrstuv and ghp_" + "a" * 30 + " password: hunter2 "
                      "my otp is 482913")
        self.assertNotIn("abcdefghijklmnop", text)
        self.assertNotIn("hunter2", text)
        self.assertNotIn("482913", text)
        self.assertIn("[key]", text)

    def test_keeps_normal_text(self):
        self.assertEqual(redact("I decided to learn Rust in 2027."), "I decided to learn Rust in 2027.")


class TranscriptTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.projects = Path(self.tmp.name)
        folder = self.projects / "C--Users-me-my-app"
        folder.mkdir()
        self.path = folder / "s1.jsonl"
        self.path.write_text("\n".join([
            record("user", "Let's use SQLite instead of Postgres."),
            record("assistant", [{"type": "thinking", "thinking": "hidden"},
                                 {"type": "text", "text": "Done: switched to SQLite."},
                                 {"type": "tool_use", "name": "Bash", "input": {}}]),
            record("user", [{"type": "tool_result", "content": "SECRET FILE CONTENT"}]),
            record("user", "<system-reminder>ignore me</system-reminder>"),
            record("user", "old message", ts="2026-12-01T10:00:00Z"),
            record("user", "meta", isMeta=True),
            "not json",
        ]), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_keeps_only_user_and_reply_text_since_time(self):
        session = read_session(self.path, SINCE)
        self.assertEqual([(m.role, m.text) for m in session.messages], [
            ("user", "Let's use SQLite instead of Postgres."),
            ("claude", "Done: switched to SQLite."),
        ])

    def test_digest_has_no_tool_output(self):
        digest = format_digest(find_sessions(self.projects, SINCE))
        self.assertIn("## my-app", digest)
        self.assertIn("You: Let's use SQLite", digest)
        self.assertIn("Claude: Done: switched to SQLite.", digest)
        self.assertNotIn("SECRET FILE CONTENT", digest)
        self.assertNotIn("hidden", digest)

    def test_automated_job_conversations_are_skipped(self):
        job = self.projects / "C--Users-me-my-app" / "job.jsonl"
        job.write_text(record("user", "Update the user's private notes in my-os"), encoding="utf-8")
        sessions = find_sessions(self.projects, SINCE)
        self.assertEqual([s.session_id for s in sessions], ["s1"])

    def test_empty_period(self):
        self.assertEqual(format_digest([]), "No conversations in this period.")

    def test_folder_label(self):
        self.assertEqual(folder_label("C--Users-me-second-brain"), "second-brain")
        self.assertEqual(folder_label("C--Users-me-AppData-scratch-2026-12-10"), "scratch")


if __name__ == "__main__":
    unittest.main()
