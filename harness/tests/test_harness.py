import importlib.util
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(HERE))
import harness


class HarnessTests(unittest.TestCase):
    def test_sync_and_drift(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(harness, "ROOT", Path(temp)):
            root = Path(temp)
            (root / "harness").mkdir()
            playbook = root / "harness/PLAYBOOK.md"
            (root / "CLAUDE.md").write_text("# CLAUDE.md\n\n" + harness.IMPORT + "\n")
            playbook.write_text("- T1 First\n")
            with patch("builtins.print"):
                harness.sync(None)
            self.assertEqual(harness.guidance_errors(), [])
            playbook.write_text("- T1 Changed\n- T1 Repeated\n")
            self.assertEqual(len(harness.guidance_errors()), 2)
            (root / "AGENTS.md").write_text("independent instructions")
            with self.assertRaises(ValueError):
                harness.sync(None)

    def test_target_checks_follow_changed_areas(self):
        self.assertEqual(harness.review_areas(["README.md"]), {})
        self.assertEqual(set(harness.review_areas(["scripts/install-desktop.sh"])), {"desktop", "image"})
        self.assertIn("pathology", harness.review_areas(["allieos/pathology/store.py"]))

    def test_import_is_unambiguous(self):
        for source in ("missing", (harness.IMPORT + "\n") * 2):
            with self.assertRaises(ValueError):
                harness.generate_agents(source, "- Q1 Check")

    def test_staged_check_reads_index(self):
        with patch.object(harness.subprocess, "check_output", return_value="staged") as git:
            self.assertEqual(harness.read("AGENTS.md", True), "staged")
            self.assertEqual(git.call_args.args[0], ["git", "show", ":AGENTS.md"])

    def test_missing_installers_and_roles(self):
        with patch.dict("allieos.cli.EDITIONS", {"fixture": ("unknown",)}), \
                patch.dict("allieos.cli.COMPONENT_INSTALLERS", {}, clear=True):
            errors = harness.project_errors()
            self.assertTrue(any("unknown profiles" in e for e in errors))
            self.assertTrue(any("registered installer" in e for e in errors))

    def test_developer_files_are_excluded_from_live_source(self):
        spec = importlib.util.spec_from_file_location("bundle", HERE.parent / "scripts/bundle-live.py")
        bundle = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(bundle)
        for path in ("AGENTS.md", "CLAUDE.md", "harness/sessions/example.json",
                     "harness/.state/marker", ".githooks/pre-commit", ".codex/hooks.json"):
            self.assertFalse(bundle.is_release_source(path))
        self.assertTrue(bundle.is_release_source("allieos/pathology/store.py"))
