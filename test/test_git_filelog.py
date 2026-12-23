"""Integration tests for git-filelog."""

import os

import pytest

from log_cases import HeadLogCases, commit_file


class TestGitFilelog(HeadLogCases):
    """Check the history of one literal path."""

    args = ("notes",)

    def test_rename_and_deletion(self, repo, bin):
        """Follow the file back through a rename and skip unrelated commits."""
        commit_file(repo)
        commit_file(repo, "other", subject="unrelated")
        repo.git.mv("notes", "new name")
        repo.git.commit("-m", "rename notes")
        repo.git.rm("new name")
        repo.git.commit("-m", "remove notes")

        result = repo.run(bin, "new name", "--no-color")

        assert result.returncode == 0
        assert result.stderr == ""
        assert "first entry" in result.stdout
        assert "rename notes" in result.stdout
        assert "remove notes" in result.stdout
        assert "unrelated" not in result.stdout

    def test_literal_path(self, repo, bin):
        """Handle leading dashes and pathspec characters in a subdirectory."""
        folder = repo.mkdir("folder")
        commit_file(repo, "folder/-a[1]")
        commit_file(repo, "folder/-a1", subject="different file")

        result = repo.run(bin, "--", "-a[1]", cwd=folder)

        assert result.returncode == 0
        assert "first entry" in result.stdout
        assert "different file" not in result.stdout

    def test_prompt(self, repo, bin):
        """Prompt for an omitted path and preserve spaces."""
        commit_file(repo, " my notes ")

        result = repo.run(bin, input=" my notes \n")

        assert result.returncode == 0
        assert "File path:" in result.stdout
        assert "first entry" in result.stdout
        assert result.stderr == "> "

    @pytest.mark.parametrize("answer", ["", "\n"])
    def test_empty_input(self, repo, bin, answer):
        """Reject both an empty response and end of input."""
        commit_file(repo)

        result = repo.run(bin, input=answer)

        assert result.returncode == 1
        assert "path cannot be empty" in result.stderr

    @pytest.mark.parametrize("args", [("",), ("notes", "other")])
    def test_invalid_arguments(self, repo, bin, args):
        """Reject empty and extra paths without prompting."""
        result = repo.run(
            bin, *args, "--no-color", env={**os.environ, "FORCE_COLOR": "1"}
        )

        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr.startswith("error:")
        assert "\033[" not in result.stderr

    def test_unknown_file(self, repo, bin):
        """Succeed without printing anything when no commits match the path."""
        commit_file(repo)

        result = repo.run(bin, "unknown")

        assert result.returncode == 0
        assert result.stdout == result.stderr == ""
