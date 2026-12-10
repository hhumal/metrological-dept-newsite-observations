from __future__ import annotations

import os
import subprocess
import time

from .config import Settings
from .util import Logger


class Git:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def run(self, *args: str) -> subprocess.CompletedProcess:
        env = os.environ.copy()
        env["GIT_TERMINAL_PROMPT"] = "0"
        return subprocess.run(
            ["git", *args],
            cwd=str(self.settings.repo_root),
            capture_output=True,
            text=True,
            env=env,
        )

    def is_repo(self) -> bool:
        return self.run("rev-parse", "--is-inside-work-tree").returncode == 0

    def has_changes(self) -> bool:
        return bool(self.run("status", "--porcelain").stdout.strip())

    def last_commit_epoch(self) -> int:
        result = self.run("log", "-1", "--format=%ct")
        try:
            return int(result.stdout.strip())
        except ValueError:
            return 0

    def commit(self, message: str) -> str:
        paths = [name for name in ("data", "exports") if (self.settings.repo_root / name).exists()]
        if not paths:
            return "noop"
        add = self.run("add", "-A", "--", *paths)
        if add.returncode != 0:
            raise RuntimeError(f"git add failed: {add.stderr.strip()}")
        staged = self.run("diff", "--cached", "--name-only")
        if not staged.stdout.strip():
            return "noop"
        stat = self.run("diff", "--cached", "--shortstat").stdout.strip()
        if stat:
            message = f"{message}\n\nStaged: {stat}"
        commit = self.run("commit", "-m", message)
        if commit.returncode != 0:
            raise RuntimeError(f"git commit failed: {commit.stderr.strip()}")
        return "committed"

    def push(self) -> tuple[bool, str]:
        last_error = ""
        for attempt in range(3):
            push = self.run("push", "origin", "HEAD:main")
            if push.returncode == 0:
                return True, ""
            last_error = push.stderr.strip() or push.stdout.strip()
            pull = self.run("pull", "--rebase", "--autostash", "origin", "main")
            if pull.returncode != 0:
                self.run("rebase", "--abort")
                last_error = pull.stderr.strip() or last_error
                return False, last_error
            time.sleep(2 ** attempt)
        return False, last_error


def commit_if_changed(
    settings: Settings, logger: Logger, message: str, force: bool = False
) -> str:
    if not settings.git_enabled:
        return "disabled"
    git = Git(settings)
    if not git.is_repo():
        logger.warn("not a git repository; skipping commit")
        return "no-repo"
    if not git.has_changes():
        return "noop"
    if not force and settings.commit_interval_min > 0:
        last = git.last_commit_epoch()
        if last and time.time() - last < settings.commit_interval_min * 60:
            return "deferred"
    status = git.commit(message)
    if status != "committed":
        return status
    if settings.push:
        ok, error = git.push()
        if not ok:
            logger.error(f"push failed: {error}")
            return "push-failed"
    return "committed"
