"""Integration tests for git-changes."""

import os

import pytest

from log_cases import LogCases, commit_file


class TestGitChanges(LogCases):
    """Check working tree and single-commit statistics."""

    args = ("HEAD",)

    def test_combined_changes(self, repo, bin):
        """Show net changes and separate untracked paths across the working tree."""
        commit_file(repo, ".gitignore", "ignored\n")
        commit_file(repo)
        repo.write("notes", "hello\nsecond\n")
        repo.write("staged", "one\n")
        repo.git.add("notes", "staged")
        repo.write("notes", "hello\nsecond\nthird\n")
        repo.remove(".gitignore")
        repo.write("new file", "untracked")
        folder = repo.mkdir("folder")
        repo.write("folder/file", "new")
        before = repo.git.status("--porcelain")

        result = repo.run(bin, cwd=folder)

        assert result.returncode == 0
        assert result.stderr == ""
        assert (
            result.stdout
            == repo.git.diff("--stat", "HEAD", "--no-color")
            + "\n?? folder/file\n?? new file\n"
        )
        assert "3 files changed, 3 insertions(+), 1 deletion(-)" in result.stdout
        assert repo.git.status("--porcelain") == before

    def test_canceling_edits(self, repo, bin):
        """Omit a staged edit undone in the working tree."""
        commit_file(repo, "notes", "original\n")
        repo.write("notes", "staged\n")
        repo.git.add("notes")
        repo.write("notes", "original\n")

        result = repo.run(bin)

        assert result.returncode == 0
        assert result.stdout == result.stderr == ""
        assert repo.git.show(":notes") == "staged"

    def test_unborn_branch(self, repo, bin):
        """Compare with an empty tree before the first commit."""
        repo.write("new", "one\n")
        repo.git.add("new")
        repo.write("new", "one\ntwo\n")
        repo.write("other", "three")

        result = repo.run(bin)

        assert result.returncode == 0
        assert "new | 2 ++" in result.stdout
        assert result.stdout.endswith("?? other\n")

    def test_clean(self, repo, bin):
        """Omit ignored files and print nothing on a clean tree."""
        commit_file(repo, ".gitignore", "ignored\n")
        repo.write("ignored", "secret")

        result = repo.run(bin)

        assert result.returncode == 0
        assert result.stdout == result.stderr == ""

    def test_root_commit(self, repo, bin):
        """Resolve an annotated tag and omit newer and uncommitted files."""
        commit_file(repo)
        repo.git.tag("-a", "v1", "-m", "version one")
        commit_file(repo, "later")
        repo.write("another", "untracked")

        result = repo.run(bin, "v1", "--no-color")

        assert result.returncode == 0
        assert result.stdout == " notes | 1 +\n 1 file changed, 1 insertion(+)\n"

    def test_merge(self, repo, bin):
        """List only the difference from the first parent of a merge."""
        commit_file(repo)
        repo.git.checkout("-b", "topic")
        commit_file(repo, "feature")
        repo.git.checkout("main")
        commit_file(repo, "main-file")
        repo.git.merge("--no-ff", "-m", "combine", "topic")

        result = repo.run(bin, repo.git.rev_parse("--short", "HEAD"))

        assert result.returncode == 0
        assert (
            result.stdout
            == repo.git.diff("--stat", "HEAD^", "HEAD", "--no-color") + "\n"
        )

    def test_bare_repository(self, repo, bin):
        """Require a working tree only when no commit is specified."""
        commit_file(repo)
        git_dir = repo.path(".git")

        working = repo.run(bin, cwd=git_dir)
        committed = repo.run(bin, "HEAD", cwd=git_dir)

        assert working.returncode == 1
        assert "working tree" in working.stderr
        assert committed.returncode == 0
        assert "notes" in committed.stdout

    @pytest.mark.parametrize(
        "args",
        [("",), ("HEAD", "HEAD"), ("missing",), ("HEAD:notes",), ("HEAD..HEAD",)],
    )
    def test_invalid_ref(self, repo, bin, args):
        """Reject empty, repeated, unknown, and non-commit arguments."""
        commit_file(repo)

        result = repo.run(
            bin, *args, "--no-color", env={**os.environ, "FORCE_COLOR": "1"}
        )

        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr.startswith("error:")
        assert "\033[" not in result.stderr
