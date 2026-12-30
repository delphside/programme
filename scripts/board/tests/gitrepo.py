"""A real git history built in a temporary directory, for the tests whose answer
is git's (a release's range, its reverts, its tags)."""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path


class History:
    """`History().commit("subject\\n\\nRefs #1")` returns the sha. Use as a context
    manager and run the code under test with `profiles.inside(history.path)`."""

    def __init__(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.path = Path(self._dir.name)
        self.git("init", "-q", "-b", "main", ".")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "test")

    def git(self, *args: str) -> str:
        return subprocess.run(["git", *args], cwd=self.path, check=True,
                              capture_output=True, text=True).stdout.strip()

    def commit(self, message: str) -> str:
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")

    def ship(self, message: str) -> str:
        """A commit that changes a file that reaches the image."""
        self._files = getattr(self, "_files", 0) + 1
        path = self.path / "src" / f"f{self._files}.rs"
        path.parent.mkdir(exist_ok=True)
        path.write_text("x\n")
        self.git("add", str(path))
        return self.commit(message)

    def revert(self, *shas: str, trailer: str = "") -> str:
        """A commit that says what `git revert` says, a line for each commit, with its own trailer."""
        lines = "\n".join(f"This reverts commit {sha}." for sha in shas)
        return self.commit(f"Revert {shas[0][:7]}\n\n{trailer}\n{lines}")

    def branch(self, name: str) -> None:
        self.git("checkout", "-q", "-b", name)

    def merge(self, name: str, message: str) -> str:
        """`name` merged into `main` by a merge commit."""
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", message, name)
        return self.git("rev-parse", "HEAD")

    def revert_merge(self, sha: str) -> str:
        """What git itself writes for the revert of a merge."""
        self.git("revert", "--no-edit", "-m", "1", sha)
        return self.git("rev-parse", "HEAD")

    def tag(self, name: str, message: str | None = None, at: str = "HEAD") -> None:
        self.git("tag", "-a", "-m", message if message is not None else name, name, at)

    def close(self) -> None:
        self._dir.cleanup()

    def __enter__(self) -> "History":
        return self

    def __exit__(self, *exc) -> None:
        self.close()
