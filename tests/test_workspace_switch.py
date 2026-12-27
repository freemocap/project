"""Branch selection checks with mocked Git; never mutate repository state."""
import contextlib
import io
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch

import test_workspace as fixtures

module = fixtures.module


class SwitchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.root.joinpath("repos.toml").write_text('''core = "core"
[[repos]]
name = "core"
path = "core"
url = "https://example.com/core"
branch = "old"
[[repos]]
name = "dep"
path = "dep"
source = "dep"
[[repos]]
name = "utility"
path = "utility"
source = "utility"
[[repos]]
name = "docs"
path = "docs"
url = "https://example.com/docs"
branch = "main"
''')
        self.workspace = module.Workspace(self.root)
        for repo in self.workspace.repos:
            self.workspace.path(repo).mkdir()
        self.calls = []
        self.dirty = set()
        self.current = {"core": "old", "dep": "old", "utility": "main", "docs": "main"}
        self.existing_refs = {
            ("core", "refs/heads/jon/fixes"),
            ("dep", "refs/heads/jon/fixes"),
            ("docs", "refs/remotes/origin/jon/fixes"),
        }
        self.occupied = set()
        self.fail_switch = None
        self.git_patch = patch.object(module, "git", side_effect=self.git)
        self.git_patch.start()
        self.addCleanup(self.git_patch.stop)
        verify_checkout = patch.object(self.workspace, "verify_checkout")
        verify_checkout.start()
        self.addCleanup(verify_checkout.stop)
        verify = patch.object(self.workspace, "verify")
        verify.start()
        self.addCleanup(verify.stop)

    def git(self, path, *args):
        self.calls.append((path.name, args))
        if args[0] == "rev-parse":
            return str(path / ".git" / args[-1])
        if args[0] == "status":
            return " M user-work" if path.name in self.dirty else ""
        if args[0] == "branch":
            return self.current.get(path.name, "old")
        if args[0] == "show-ref":
            if (path.name, args[-1]) not in self.existing_refs:
                raise ValueError("missing ref")
            return "sha"
        if args[0] == "worktree":
            return f"branch refs/heads/{self.occupied_branch}" if path.name in self.occupied else ""
        if args[0] == "switch" and path.name == self.fail_switch:
            raise ValueError("file conflict")
        return ""

    occupied_branch = "jon/fixes"

    def run_switch(self, branch="jon/fixes", dry_run=False):
        out = io.StringIO()
        err = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            rc = self.workspace.switch(branch, dry_run)
        self.last_stdout = out.getvalue()
        self.last_stderr = err.getvalue()
        return rc

    def mutations(self):
        return [(name, args) for name, args in self.calls if args[0] in
                {"switch", "fetch", "pull", "merge", "restore", "reset"}]

    def test_switches_matching_repos_and_keeps_others(self):
        self.assertEqual(self.run_switch(), 0)
        self.assertEqual(self.mutations(), [
            ("core", ("switch", "--no-overwrite-ignore", "--no-guess", "jon/fixes")),
            ("dep", ("switch", "--no-overwrite-ignore", "--no-guess", "jon/fixes")),
            ("docs", ("switch", "--no-overwrite-ignore", "--track", "-c", "jon/fixes", "origin/jon/fixes")),
        ])
        self.assertIn("KEEP utility: no branch 'jon/fixes'", self.last_stdout)

    def test_preview_does_not_mutate(self):
        self.assertEqual(self.run_switch(dry_run=True), 0)
        self.assertFalse(self.mutations())
        self.assertIn("PLAN core: old -> jon/fixes (existing local branch)", self.last_stdout)
        self.assertIn("PLAN docs: main -> jon/fixes (create from cached origin ref)", self.last_stdout)
        self.assertIn("KEEP utility: no branch 'jon/fixes'", self.last_stdout)

    def test_core_without_branch_is_kept_while_other_repos_switch(self):
        self.existing_refs.discard(("core", "refs/heads/jon/fixes"))
        self.assertEqual(self.run_switch(), 0)
        self.assertEqual(self.mutations(), [
            ("dep", ("switch", "--no-overwrite-ignore", "--no-guess", "jon/fixes")),
            ("docs", ("switch", "--no-overwrite-ignore", "--track", "-c", "jon/fixes", "origin/jon/fixes")),
        ])
        self.assertIn("KEEP core: no branch 'jon/fixes'", self.last_stdout)

    def test_local_branch_takes_precedence_over_origin_ref(self):
        self.existing_refs.add(("docs", "refs/heads/jon/fixes"))
        self.assertEqual(self.run_switch(), 0)
        self.assertIn(("docs", ("switch", "--no-overwrite-ignore", "--no-guess", "jon/fixes")), self.mutations())

    def test_already_on_branch_and_unrelated_dirty_repos_do_not_block(self):
        self.current["core"] = "jon/fixes"
        self.dirty = {"core", "utility"}
        self.assertEqual(self.run_switch(), 0)
        self.assertEqual(self.mutations(), [
            ("dep", ("switch", "--no-overwrite-ignore", "--no-guess", "jon/fixes")),
            ("docs", ("switch", "--no-overwrite-ignore", "--track", "-c", "jon/fixes", "origin/jon/fixes")),
        ])
        self.assertIn("KEEP core: already on jon/fixes", self.last_stdout)

    def test_all_matching_repos_already_on_branch_succeeds_without_mutations(self):
        self.existing_refs = {("dep", "refs/heads/jon/fixes")}
        self.current["dep"] = "jon/fixes"
        self.assertEqual(self.run_switch(), 0)
        self.assertFalse(self.mutations())
        self.assertIn("KEEP dep: already on jon/fixes", self.last_stdout)

    def test_dirty_matching_repo_blocks_before_any_switch(self):
        self.dirty = {"dep"}
        with self.assertRaisesRegex(ValueError, "uncommitted"):
            self.run_switch()
        self.assertFalse(self.mutations())

    def test_occupied_branch_blocks_before_any_switch(self):
        self.occupied = {"dep"}
        with self.assertRaisesRegex(ValueError, "another worktree"):
            self.run_switch()
        self.assertFalse(self.mutations())

    def test_active_operation_blocks_before_mutation(self):
        marker = self.root / "dep/.git/MERGE_HEAD"
        marker.parent.mkdir(parents=True)
        marker.write_text("in progress")
        with self.assertRaisesRegex(ValueError, "operation in progress"):
            self.run_switch()
        self.assertFalse(self.mutations())

    def test_no_matching_repo_raises_without_mutation(self):
        with self.assertRaisesRegex(ValueError, "No repository has branch 'nonexistent'"):
            self.run_switch("nonexistent")
        self.assertFalse(self.mutations())

    def test_missing_checkout_is_skipped(self):
        self.workspace.path(self.workspace.repos[2]).rmdir()  # utility
        self.assertEqual(self.run_switch(), 0)
        self.assertIn("SKIP utility: missing checkout", self.last_stdout)
        self.assertEqual([name for name, _ in self.mutations()], ["core", "dep", "docs"])

    def test_partial_failure_returns_nonzero_without_rollback(self):
        self.fail_switch = "dep"
        self.assertEqual(self.run_switch(), 1)
        self.assertEqual([name for name, _ in self.mutations()], ["core", "dep"])

    def test_setup_override_only_changes_clone_target(self):
        for repo in self.workspace.repos:
            self.workspace.path(repo).rmdir()
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(self.workspace.setup(True, "conference"), 0)
        self.assertIn("PLAN core: conference", output.getvalue())
        self.assertEqual(self.workspace.core["branch"], "old")
        self.assertFalse(self.mutations())

    def test_status_treats_core_manifest_branch_as_clone_default(self):
        with patch.object(self.workspace, "target", return_value={"git": "unused", "branch": "conference"}):
            rows = self.workspace.status()
        self.assertEqual(rows[0]["expected"], "old")
        self.assertNotIn("branch mismatch", rows[0]["issues"])
        self.assertIn("branch mismatch", rows[1]["issues"])

    def test_editable_sources_use_core_clone_metadata(self):
        project = tomllib.loads('''[tool.uv.sources]
dep = {path = "../dep", editable = true}
utility = {path = "../utility", editable = true}
[tool.freemocap.workspace.sources]
dep = {git = "https://example.com/dep", branch = "local-release"}
utility = {git = "https://example.com/utility"}
''')
        dep = next(r for r in self.workspace.repos if r["name"] == "dep")
        self.assertEqual(self.workspace.target(dep, project)["branch"], "local-release")

    def test_editable_path_must_match_manifest(self):
        project = tomllib.loads('''[tool.uv.sources]
dep = {path = "../wrong-checkout", editable = true}
''')
        dep = next(r for r in self.workspace.repos if r["name"] == "dep")
        with self.assertRaisesRegex(ValueError, "manifest checkout"):
            self.workspace.target(dep, project)

    def test_editable_source_requires_clone_metadata(self):
        project = tomllib.loads('''[tool.uv.sources]
dep = {path = "../dep", editable = true}
''')
        dep = next(r for r in self.workspace.repos if r["name"] == "dep")
        with self.assertRaisesRegex(ValueError, "clone metadata"):
            self.workspace.target(dep, project)

    def test_revision_source_raises_in_target(self):
        project = tomllib.loads('''[tool.uv.sources]
dep = {git = "https://example.com/dep", rev = "abcdef"}
''')
        dep = next(r for r in self.workspace.repos if r["name"] == "dep")
        with self.assertRaisesRegex(ValueError, "revision/tag"):
            self.workspace.target(dep, project)


if __name__ == "__main__":
    unittest.main()
