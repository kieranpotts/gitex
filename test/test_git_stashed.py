"""Integration tests for git-stashed."""

import os

import pytest


class TestGitStashed:
    """Check the repository-wide stash count."""

    def _stash(self, repo):
        """Save a tracked change and return the stash commit."""
        repo.git.commit("--allow-empty", "-m", "initial")
        repo.write("notes", "draft\n")
        repo.git.add("notes")
        repo.git.stash("push", "-m", "draft")
        return repo.git.rev_parse("refs/stash")

    def test_empty_repository(self, repo, bin):
        """Print zero before the first commit, even with untracked files."""
        repo.write("notes", "draft")

        result = repo.run(bin)

        assert result.returncode == 0
        assert result.stdout == "0\n"
        assert result.stderr == ""

    def test_stash_count(self, repo, bin):
        """Count entries across branches and reflect dropped and cleared stashes."""
        self._stash(repo)
        repo.git.checkout("-b", "topic")
        repo.write("other", "new")
        repo.git.stash("push", "--include-untracked", "-m", "other")
        repo.write("unfinished", "leave alone")
        before = repo.git.stash("list")

        result = repo.run(bin)

        assert result.returncode == 0
        assert result.stdout == "2\n"
        assert result.stderr == ""
        assert repo.git.stash("list") == before
        assert repo.read("unfinished") == "leave alone"

        repo.git.stash("drop")
        assert repo.run(bin).stdout == "1\n"
        repo.git.stash("clear")
        assert repo.run(bin).stdout == "0\n"

    def test_shared_stash(self, repo, bin, tmp_path):
        """Read the same stash from a linked worktree and the Git directory."""
        self._stash(repo)
        linked = tmp_path / "linked"
        repo.git.worktree("add", "--detach", str(linked))

        for directory in (linked, repo.path(".git")):
            result = repo.run(bin, cwd=directory)
            assert result.returncode == 0
            assert result.stdout == "1\n"
            assert result.stderr == ""

    def test_plain_count(self, repo, bin):
        """Keep the count machine-readable even when color is forced."""
        self._stash(repo)
        repo.git.config("--local", "color.ui", "always")
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in [(), ("--no-color", "--no-color")]:
            result = repo.run(bin, *args, env=env)
            assert result.returncode == 0
            assert result.stdout == "1\n"
            assert result.stderr == ""

    def test_outside_repository(self, repo, bin, tmp_path):
        """Distinguish a missing repository from an empty stash."""
        result = repo.run(bin, cwd=tmp_path)

        assert result.returncode == 1
        assert result.stdout == ""
        assert "Not inside a Git repository." in result.stderr

    @pytest.mark.parametrize("arg", ["--unknown", "stash@{0}", ""])
    def test_unexpected_argument(self, repo, bin, arg):
        """Reject unknown options and positional arguments before counting."""
        result = repo.run(
            bin, arg, "--no-color", env={**os.environ, "FORCE_COLOR": "1"}
        )

        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr.startswith(f"error: Unexpected argument '{arg}'.")
        assert "\033[" not in result.stderr
