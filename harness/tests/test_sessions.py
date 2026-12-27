import argparse
import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sessions


class SessionHarnessTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        base = Path(self.temp.name)
        self.harness = base / "harness"
        self.sessions = self.harness / "sessions"
        self.archive = self.sessions / "consolidated"
        self.sessions.mkdir(parents=True)
        self.paths = (
            patch.object(sessions, "HARNESS", self.harness),
            patch.object(sessions, "SESSIONS", self.sessions),
            patch.object(sessions, "ARCHIVE", self.archive),
        )
        for item in self.paths:
            item.start()

    def tearDown(self):
        for item in reversed(self.paths):
            item.stop()
        self.temp.cleanup()

    @staticmethod
    def args(**overrides):
        values = dict(session="unit-test/../../outside", tool="codex", task_type="tooling",
                      task="Update local validation", outcome="completed", score=5,
                      corrections=0, rework=0, checks="unit tests", waste=None,
                      lesson=["quality | Keep validation deterministic | test evidence"],
                      helped="T1,Q2", missed="", handoff=None, dry_run=False)
        values.update(overrides)
        return argparse.Namespace(**values)

    def test_retro_uses_safe_filename_and_round_trips(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            self.assertEqual(sessions.cmd_retro(self.args()), 0)
        paths = list(self.sessions.glob("*.json"))
        self.assertEqual(len(paths), 1)
        self.assertTrue(paths[0].resolve().is_relative_to(self.sessions.resolve()))
        data = json.loads(paths[0].read_text(encoding="utf-8"))
        self.assertEqual(data["task_type"], "tooling")
        self.assertEqual(data["rules_helped"], ["T1", "Q2"])
        self.assertEqual(sessions.validate_sessions(), [])

    def test_distinct_ids_and_malformed_structure(self):
        with contextlib.redirect_stdout(io.StringIO()):
            for sid in (None, None, "one/two", "one-two"):
                self.assertEqual(sessions.cmd_retro(self.args(session=sid)), 0)
        self.assertEqual(len(list(self.sessions.glob("*.json"))), 4)
        (self.sessions / "invalid.json").write_text('{"lessons": 999, "quality": 7}')
        self.assertTrue(sessions.validate_sessions())

    def test_dry_run_does_not_write(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(sessions.cmd_retro(self.args(dry_run=True)), 0)
        self.assertEqual(list(self.sessions.glob("*.json")), [])

    def test_update_keeps_omitted_checks_lessons_and_rules(self):
        with contextlib.redirect_stdout(io.StringIO()):
            sessions.cmd_retro(self.args(session="stable-id"))
            sessions.cmd_retro(self.args(session="stable-id", checks=None, lesson=[], helped=""))
        data = json.loads(next(self.sessions.glob("*.json")).read_text(encoding="utf-8"))
        self.assertEqual(data["quality"]["checks"], "unit tests")
        self.assertEqual(data["lessons"][0]["tag"], "quality")
        self.assertEqual(data["rules_helped"], ["T1", "Q2"])

    def test_sensitive_identifier_is_rejected(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(sessions.cmd_retro(self.args(task="Patient MRN: ABC12345")), 2)
        self.assertEqual(list(self.sessions.glob("*.json")), [])

    def test_invalid_rule_and_task_are_reported(self):
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(sessions.cmd_retro(self.args(helped="X9")), 2)
        path = self.sessions / "bad.json"
        path.write_text(json.dumps({"schema": 1, "task_type": "nonsense", "outcome": "completed",
                                    "rules_helped": ["X9"]}), encoding="utf-8")
        errors = sessions.validate_sessions()
        self.assertTrue(any("task_type" in error for error in errors))
        self.assertTrue(any("rules_helped" in error for error in errors))

    def test_rate_report_and_consolidate(self):
        with contextlib.redirect_stdout(io.StringIO()):
            sessions.cmd_retro(self.args(session="rate-me", lesson=[]))
            self.assertEqual(sessions.cmd_rate(argparse.Namespace(session="rate-me", score=4, note="Good checks")), 0)
            self.assertIn("mean score: 4.0", sessions.status_summary())
            self.assertEqual(sessions.cmd_consolidate(argparse.Namespace(done=True)), 0)
        self.assertEqual(list(self.sessions.glob("*.json")), [])
        self.assertEqual(len(list(self.archive.glob("*.json"))), 1)


if __name__ == "__main__":
    unittest.main()
