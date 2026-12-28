"""Federated workspace launcher for manifest repositories across Windows, macOS, and Linux."""
from __future__ import annotations

import argparse
from collections.abc import Callable, Mapping
import os
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]

if sys.version_info < (3, 11):
    uv = shutil.which("uv")
    if not uv:
        sys.exit(f"Python 3.11+ is required (found {sys.version.split()[0]}) and uv is not on PATH.")
    if __name__ == "__main__":
        entry, args = "main", sys.argv[1:]
    else:
        entry, args = "poe_main", sys.argv
    bootstrap = (
        "import sys; sys.path.insert(0, sys.argv[1]); sys.argv = sys.argv[2:]; "
        f"import scripts.launch as launcher; sys.exit(launcher.{entry}({'sys.argv' if entry == 'main' else ''}))"
    )
    os.execv(uv, [uv, "run", "--no-project", "--python", "3.12", "python", "-c", bootstrap, str(ROOT), *args])

from scripts.workspace import Workspace

LINUX_TERMINALS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("x-terminal-emulator", ("-e",)),
    ("gnome-terminal", ("--",)),
    ("konsole", ("-e",)),
    ("xfce4-terminal", ("-x",)),
    ("kitty", ()),
    ("alacritty", ("-e",)),
    ("wezterm", ("start", "--")),
    ("xterm", ("-e",)),
)


def resolve_repo_path(root: Path, repo_name: str) -> Path:
    workspace = Workspace(root)
    match = next((repo for repo in workspace.repos if repo["name"] == repo_name), None)
    if match is None:
        known = ", ".join(repo["name"] for repo in workspace.repos)
        raise ValueError(f"Unknown repository '{repo_name}'. Known repositories: {known}")
    checkout = workspace.path(match)
    if not checkout.is_dir():
        raise FileNotFoundError(f"Checkout not found at {checkout}. Run 'poe setup' first.")
    return checkout


def build_repo_launch_command(
    checkout: Path,
    repo_name: str,
    *,
    platform: str = sys.platform,
    which: Callable[[str], str | None] = shutil.which,
    env: Mapping[str, str] = os.environ,
    here: bool = False,
) -> tuple[list[str], bool]:
    """Return (command, detach) for launching ``repo_name`` from ``checkout``."""
    stem = f"run_{repo_name}"
    if platform == "win32":
        script = checkout / f"{stem}.cmd"
        if not script.is_file():
            raise FileNotFoundError(
                f"No Windows launcher ({script.name}) found in {checkout}. "
                f"Add {stem}.cmd to '{repo_name}' to enable launching."
            )
        return ["cmd", "/c", str(script)], False

    sh_script = checkout / f"{stem}.sh"
    if platform == "darwin" and not here:
        command_script = checkout / f"{stem}.command"
        if not command_script.is_file():
            raise FileNotFoundError(
                f"No macOS launcher ({command_script.name}) found in {checkout}. "
                f"Add {stem}.command to '{repo_name}' to enable launching."
            )
        return ["open", str(command_script)], False

    if not sh_script.is_file():
        raise FileNotFoundError(
            f"No POSIX launcher ({sh_script.name}) found in {checkout}. "
            f"Add {stem}.sh to '{repo_name}' to enable launching."
        )

    if platform != "darwin" and not here and (env.get("DISPLAY") or env.get("WAYLAND_DISPLAY")):
        for terminal, flags in LINUX_TERMINALS:
            executable = which(terminal)
            if executable:
                return [executable, *flags, "sh", str(sh_script)], True

    return ["sh", str(sh_script)], False


def launch_repo(
    root: Path,
    repo_name: str,
    *,
    here: bool = False,
    dry_run: bool = False,
) -> int:
    checkout = resolve_repo_path(root, repo_name)
    command, detach = build_repo_launch_command(checkout, repo_name, here=here)
    if dry_run:
        print(" ".join(command))
        return 0
    if detach:
        env = {**os.environ, "FREEMOCAP_IN_TERMINAL": "1"}
        subprocess.Popen(command, cwd=checkout, env=env, start_new_session=True)
        return 0
    return subprocess.call(command, cwd=checkout)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="Workspace containing repos.toml")
    parser.add_argument("repo", help="Manifest repository name to launch (e.g. freemocap)")
    parser.add_argument(
        "--here",
        action="store_true",
        help="Run in the current terminal on macOS/Linux instead of opening a separate terminal window",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print the launch command without starting the application",
    )
    args = parser.parse_args(argv)
    try:
        return launch_repo(args.root, args.repo, here=args.here, dry_run=args.dry_run)
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


def poe_main() -> None:
    """Handle `poe run <repo>` and `poe run-<repo>` task invocations."""
    task = sys.argv[0]
    args = sys.argv[1:]
    if task.startswith("run-"):
        repo = task.removeprefix("run-")
        sys.exit(main([repo, *args]))
    sys.exit(main(args))


if __name__ == "__main__":
    raise SystemExit(main())
