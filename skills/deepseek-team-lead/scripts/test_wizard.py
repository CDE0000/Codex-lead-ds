"""Offline wizard tests. All configuration and key writes use isolated paths."""

import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch
from provision import Setup, config


class ConfigTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.home = Path(td.name).resolve()
        self.agents = self.home / "AGENTS.md"
        self.cfg = self.home / "config.toml"
        self.original = b"\xef\xbb\xbf# User rules\r\noriginal"
        self.agents.write_bytes(self.original)
        self.cfg.write_bytes(b"[features]\r\nsome_feature = true")
        self.original_cfg = self.cfg.read_bytes()
        verify = patch.object(Setup, "verify")
        self.verify = verify.start()
        self.addCleanup(verify.stop)

    def setup(self):
        x = Setup(self.home, self.home)
        x.key = self.home / "mock.dpapi"
        return x

    def test_roundtrip(self):
        self.setup().apply("project")
        self.assertIn(self.home.as_posix(), self.agents.read_text("utf8"))
        self.assertTrue(config(self.cfg.read_bytes()))
        self.setup().apply("manual")
        self.assertNotIn(self.home.as_posix(), self.agents.read_text("utf8"))
        self.setup().apply("global", "low", 8192)
        self.setup().apply("paused", "low", 8192)
        self.assertEqual(self.setup().prev["resume"], "global")
        self.assertEqual(self.agents.read_bytes().count(b"ds-wizard:start"), 1)
        self.assertEqual(self.cfg.read_bytes().count(b"[mcp_servers.deepseek]"), 1)
        self.agents.write_bytes(self.agents.read_bytes() + b"\nnew user content")
        self.setup().uninstall()
        self.assertEqual(self.agents.read_bytes(), self.original + b"\nnew user content")
        self.assertEqual(self.cfg.read_bytes(), self.original_cfg)

    def test_protect_legacy_service_and_rules(self):
        cfg = b'[mcp_servers.deepseek]\ncommand="python.exe"\nargs=["bridge.py"]\n'
        self.cfg.write_bytes(cfg)
        rules = self.original + b"\r\n<!-- CodexDeepSeek:start -->\nold\n<!-- CodexDeepSeek:end -->\r\n"
        self.agents.write_bytes(rules)
        self.setup().apply("manual")
        self.assertEqual(self.cfg.read_bytes(), cfg)
        self.assertNotIn(b"CodexDeepSeek", self.agents.read_bytes())
        self.setup().apply("global")
        self.setup().uninstall()
        self.assertEqual(self.cfg.read_bytes(), cfg)
        self.assertEqual(self.agents.read_bytes(), rules)

    def test_refuse_changed_rules_or_markers(self):
        self.setup().apply("manual")
        good = self.agents.read_bytes()
        for value in (good + good, good.replace(b"team-lead", b"other")):
            self.agents.write_bytes(value)
            with self.assertRaises(ValueError):
                self.setup().uninstall()
            self.assertEqual(self.agents.read_bytes(), value)

    def test_rollback_including_existing_secret(self):
        x = self.setup()
        x.oldkey = b"encrypted-old"
        x.key.write_bytes(x.oldkey)
        x.pending = b"encrypted-new"
        self.verify.side_effect = ValueError("verification failed")
        with self.assertRaises(ValueError):
            x.apply("global")
        self.assertFalse(x.state.exists())
        self.assertEqual(x.key.read_bytes(), x.oldkey)
        self.assertEqual(self.cfg.read_bytes(), self.original_cfg)
        self.assertEqual(self.agents.read_bytes(), self.original)

    def test_uninstall_ownership(self):
        for old, changed, keep in [(None, False, False), (None, True, True), (b"existing", False, True)]:
            x = self.setup()
            x.oldkey = old
            if old:
                x.key.write_bytes(old)
            x.runtime.mkdir(parents=True)
            (x.runtime / ".ds-wizard").write_bytes(b"deepseek-team-lead-v1")
            x.pending = b"new"
            x.apply("manual")
            if changed:
                x.key.write_bytes(b"later")
            self.setup().uninstall(True)
            self.assertFalse(x.runtime.exists())
            self.assertEqual(x.key.exists(), keep)
            x.key.unlink(missing_ok=True)

    def test_concurrent_edit(self):
        x = self.setup()
        self.cfg.write_bytes(b"# new")
        with self.assertRaises(ValueError):
            x.apply("global")
        self.assertEqual(self.cfg.read_bytes(), b"# new")
        self.assertEqual(self.agents.read_bytes(), self.original)

    def test_setup_does_not_touch_project(self):
        project = self.home / "example"
        project.mkdir()
        (project / "AGENTS.md").write_bytes(b"unchanged")
        Setup(project, self.home).apply("project")
        self.assertEqual((project / "AGENTS.md").read_bytes(), b"unchanged")
        self.assertEqual(list(project.iterdir()), [project / "AGENTS.md"])


if __name__ == "__main__":
    unittest.main()
