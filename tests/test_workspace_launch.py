from __future__ import annotations

from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import launch


def _write_fake_workspace(root: Path, *, with_freemocap_scripts: bool = True) -> Path:
    (root / "repos.toml").write_text(
        'core = "freemocap"\n\n'
        '[[repos]]\nname = "freemocap"\npath = "repos/freemocap"\nurl = "https://example.invalid/freemocap"\nbranch = "development"\n\n'
        '[[repos]]\nname = "skellycam"\npath = "repos/skellycam"\nsource = "skellycam"\n',
        encoding="utf-8",
    )
    fmc = root / "repos" / "freemocap"
    fmc.mkdir(parents=True)
    if with_freemocap_scripts:
        (fmc / "run_freemocap.cmd").write_text("@echo off\r\n", encoding="utf-8")
        (fmc / "run_freemocap.sh").write_bytes(b"#!/bin/sh\n")
        (fmc / "run_freemocap.command").write_bytes(b"#!/bin/sh\n")
    (root / "repos" / "skellycam").mkdir(parents=True)
    return fmc


class WorkspaceLaunchTests(unittest.TestCase):
    def test_workspace_clickable_wrappers_exist_with_expected_line_endings(self) -> None:
        root = launch.ROOT
        for name in ("run_freemocap.sh", "run_freemocap.command"):
            path = root / name
            self.assertTrue(path.is_file(), f"Missing {path}")
            data = path.read_bytes()
            self.assertNotIn(b"\r\n", data, f"{name} must use LF line endings")
            self.assertTrue(data.startswith(b"#!/bin/sh\n"))

        cmd_path = root / "run_freemocap.cmd"
        self.assertTrue(cmd_path.is_file())
        self.assertIn(r"repos\freemocap\run_freemocap.cmd", cmd_path.read_text(encoding="utf-8"))

    def test_build_repo_launch_command_across_platforms(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            fmc = _write_fake_workspace(Path(tmp))

            win_cmd, win_detach = launch.build_repo_launch_command(fmc, "freemocap", platform="win32")
            self.assertEqual(win_cmd, ["cmd", "/c", str(fmc / "run_freemocap.cmd")])
            self.assertFalse(win_detach)

            mac_cmd, mac_detach = launch.build_repo_launch_command(fmc, "freemocap", platform="darwin")
            self.assertEqual(mac_cmd, ["open", str(fmc / "run_freemocap.command")])
            self.assertFalse(mac_detach)

            mac_here, _ = launch.build_repo_launch_command(fmc, "freemocap", platform="darwin", here=True)
            self.assertEqual(mac_here, ["sh", str(fmc / "run_freemocap.sh")])

            linux_cmd, linux_detach = launch.build_repo_launch_command(
                fmc,
                "freemocap",
                platform="linux",
                which=lambda name: "/usr/bin/konsole" if name == "konsole" else None,
                env={"WAYLAND_DISPLAY": "wayland-0"},
            )
            self.assertEqual(linux_cmd, ["/usr/bin/konsole", "-e", "sh", str(fmc / "run_freemocap.sh")])
            self.assertTrue(linux_detach)

            linux_fallback, fallback_detach = launch.build_repo_launch_command(
                fmc,
                "freemocap",
                platform="linux",
                which=lambda _: None,
                env={"DISPLAY": ":0"},
            )
            self.assertEqual(linux_fallback, ["sh", str(fmc / "run_freemocap.sh")])
            self.assertFalse(fallback_detach)

    def test_missing_launcher_or_unknown_repo_returns_helpful_error(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_fake_workspace(root)

            stderr = StringIO()
            with patch("sys.stderr", stderr):
                code = launch.main(["--root", str(root), "skellycam", "--dry-run"])
            self.assertEqual(code, 1)
            self.assertIn("skellycam", stderr.getvalue())

            stderr = StringIO()
            with patch("sys.stderr", stderr):
                code = launch.main(["--root", str(root), "does-not-exist", "--dry-run"])
            self.assertEqual(code, 1)
            self.assertIn("Unknown repository", stderr.getvalue())

    def test_poe_run_freemocap_alias_dispatches_to_freemocap(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write_fake_workspace(root)
            stdout = StringIO()
            with patch("sys.argv", ["run-freemocap", "--root", str(root), "--dry-run"]), patch("sys.stdout", stdout):
                with self.assertRaises(SystemExit) as exited:
                    launch.poe_main()
            self.assertEqual(exited.exception.code, 0)
            self.assertIn("run_freemocap", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
