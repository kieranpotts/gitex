"""
Test suite for the git-unstage command.
"""

import os
import tempfile

import pytest


@pytest.fixture(autouse=True)
def isolated_git_config(monkeypatch):
    """
    Keep the developer's own Git configuration, such as commit signing and
    hooks, out of the commits that the tests make, and make sure that Git can
    never open an interactive editor.
    """

    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_EDITOR", "true")


class TestGitUnstage:
    """Test cases for the git-unstage command."""

    def _initial_commit(self, repo):
        """Commit one file at the root and two files in a src directory on main."""

        repo.write("file1.txt", "Initial content 1")
        repo.mkdir("src")
        repo.write("src/a.txt", "A")
        repo.write("src/b.txt", "B")
        repo.git.add(".")
        repo.git.commit("-m", "initial commit")

    def _status(self, repo):
        """List the short status lines of the repository, untracked files included."""

        output = repo.git.status("--porcelain", "--untracked-files=all")
        return output.split("\n") if output else []

    def _conflict(self, repo):
        """Start a merge of a branch that conflicts with main over file1.txt."""

        self._initial_commit(repo)
        repo.git.checkout("-b", "other")
        repo.write("file1.txt", "Other content")
        repo.git.commit("-am", "other change")
        repo.git.checkout("main")
        repo.write("file1.txt", "Main content")
        repo.git.commit("-am", "main change")
        repo.git.merge("other", with_exceptions=False)

    # Unstaging changes.

    def test_unstage_modified_file(self, repo, bin):
        """Test that a staged change is unstaged, and kept in the working tree."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        repo.git.add("file1.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: Unstaged changes to 1 file.\n"
        assert result.stderr == ""
        assert self._status(repo) == [" M file1.txt"]
        assert repo.read("file1.txt") == "Changed 1"

    def test_unstage_all_kinds_of_change(self, repo, bin):
        """Test that staged modifications, deletions, and new files are all unstaged."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        repo.remove("src/a.txt")
        repo.write("new.txt", "New")
        repo.git.add("--all")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: Unstaged changes to 3 files.\n"
        assert result.stderr == ""
        assert self._status(repo) == [
            " M file1.txt",
            " D src/a.txt",
            "?? new.txt",
        ]
        assert repo.read("new.txt") == "New"

    def test_unstage_partly_staged_file(self, repo, bin):
        """Test that both the staged and the unstaged parts of a change are kept."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Staged change")
        repo.git.add("file1.txt")
        repo.write("file1.txt", "Working change")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: Unstaged changes to 1 file.\n"
        assert self._status(repo) == [" M file1.txt"]
        assert repo.read("file1.txt") == "Working change"

    def test_unstage_rename(self, repo, bin):
        """Test that a staged rename counts as two files, the old and the new."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.mv("file1.txt", "renamed.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: Unstaged changes to 2 files.\n"
        assert self._status(repo) == [" D file1.txt", "?? renamed.txt"]

    def test_unstage_from_subdirectory(self, repo, bin):
        """Test that the whole repository is unstaged, even from a subdirectory."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        repo.write("src/a.txt", "Changed A")
        repo.git.add("--all")

        # Act.
        result = repo.run(bin, cwd=repo.path("src"))

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: Unstaged changes to 2 files.\n"
        assert self._status(repo) == [" M file1.txt", " M src/a.txt"]

    def test_unstage_keeps_untracked_files(self, repo, bin):
        """Test that unstaged and untracked changes are left as they are."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        repo.git.add("file1.txt")
        repo.write("src/a.txt", "Changed A")
        repo.write("notes.txt", "Notes")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: Unstaged changes to 1 file.\n"
        assert self._status(repo) == [
            " M file1.txt",
            " M src/a.txt",
            "?? notes.txt",
        ]

    def test_unstage_without_commits(self, repo, bin):
        """Test that every file is unstaged in a repository with no commits yet."""

        # Arrange.
        repo.write("file1.txt", "Staged")
        repo.write("file2.txt", "Staged")
        repo.git.add("--all")
        repo.write("file2.txt", "Changed after staging")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: Unstaged changes to 2 files.\n"
        assert result.stderr == ""
        assert repo.git.ls_files() == ""
        assert self._status(repo) == ["?? file1.txt", "?? file2.txt"]
        assert repo.read("file2.txt") == "Changed after staging"

    def test_unstage_keeps_resolved_merge(self, repo, bin):
        """Test that unstaging resolved changes does not cancel the merge."""

        # Arrange.
        self._conflict(repo)
        repo.write("file1.txt", "Resolved content")
        repo.git.add("file1.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: Unstaged changes to 1 file.\n"
        assert self._status(repo) == [" M file1.txt"]
        assert repo.exists(".git/MERGE_HEAD")

    def test_nothing_staged(self, repo, bin):
        """Test that the command succeeds when there are no staged changes."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        repo.write("notes.txt", "Notes")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "No changes to unstage.\n"
        assert result.stderr == ""
        assert self._status(repo) == [" M file1.txt", "?? notes.txt"]

    def test_nothing_staged_without_commits(self, repo, bin):
        """Test that the command succeeds in an empty repository with no commits."""

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "No changes to unstage.\n"
        assert result.stderr == ""

    # Error paths.

    def test_reject_merge_conflicts(self, repo, bin):
        """Test that the command refuses to run while there are merge conflicts."""

        # Arrange.
        self._conflict(repo)
        repo.write("src/a.txt", "Changed A")
        repo.git.add("src/a.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Cannot unstage changes while there are unresolved merge conflicts.\n"
            "Resolve the conflicts first, or abort the operation that caused them, "
            "eg. with 'git merge --abort'.\n"
        )
        assert self._status(repo) == ["UU file1.txt", "M  src/a.txt"]
        assert repo.exists(".git/MERGE_HEAD")

    def test_reject_locked_index(self, repo, bin):
        """Test that Git's failure to update the index is reported, after Git's own error."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        repo.git.add("file1.txt")
        repo.write(".git/index.lock", "")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert "index.lock" in result.stderr
        assert result.stderr.endswith("error: Failed to unstage the changes.\n")
        repo.remove(".git/index.lock")
        assert self._status(repo) == ["M  file1.txt"]

    def test_reject_outside_repository(self, repo, bin):
        """Test that the command fails outside a Git repository."""

        # Arrange.
        outside = tempfile.mkdtemp()
        env = {**os.environ, "GIT_CEILING_DIRECTORIES": os.path.dirname(outside)}

        # Act.
        result = repo.run(bin, cwd=outside, env=env)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == "error: Not inside a Git repository.\n"

    def test_reject_outside_working_tree(self, repo, bin):
        """Test that the command fails in a bare repository and in a .git directory."""

        # Arrange.
        self._initial_commit(repo)
        bare = tempfile.mkdtemp()
        repo.git.init("--quiet", "--bare", bare)

        for cwd in (bare, repo.path(".git")):
            # Act.
            result = repo.run(bin, cwd=cwd)

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                "error: Not inside a Git working tree.\n"
                "Run 'git unstage' from inside a working tree, "
                "not a bare repository or a .git directory.\n"
            )

    # Argument validation.

    def test_reject_argument(self, repo, bin):
        """Test that a path or other argument is rejected, and nothing is unstaged."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        repo.git.add("file1.txt")

        for argument, args in (
            ("file1.txt", ["file1.txt"]),
            ("file1.txt", ["--no-color", "file1.txt"]),
            ("", [""]),
        ):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert result.stdout == ""
            assert result.stderr == (
                f"error: Unexpected argument '{argument}'.\n"
                "Try 'git unstage --help' for more information.\n"
            )

        assert self._status(repo) == ["M  file1.txt"]

    def test_reject_unknown_option(self, repo, bin):
        """Test that an unknown option is rejected, in any position."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        repo.git.add("file1.txt")

        for option, args in (
            ("--bogus", ["--bogus"]),
            ("--bogus", ["--no-color", "--bogus"]),
            ("-A", ["-A"]),
            ("--all", ["--all"]),
        ):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert result.stdout == ""
            assert result.stderr == (
                f"error: Unknown option '{option}'.\n"
                "Try 'git unstage --help' for more information.\n"
            )

        assert self._status(repo) == ["M  file1.txt"]

    def test_first_usage_error_reported(self, repo, bin):
        """Test that only the first usage error is reported."""

        # Act.
        result = repo.run(bin, "a", "--bogus")

        # Assert.
        assert result.returncode == 1
        assert "error: Unexpected argument 'a'." in result.stderr
        assert "--bogus" not in result.stderr

    def test_help(self, repo, bin):
        """Test that --help prints usage instructions."""

        for flag in ("--help", "-h"):
            # Act.
            result = repo.run(bin, flag)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git unstage [--no-color]" in result.stdout
            assert "--no-color  Disable colored output." in result.stdout

    def test_help_beats_usage_errors(self, repo, bin):
        """Test that --help beats usage errors, in any position."""

        for args in (["--bogus", "--help"], ["-h", "--bogus"], ["a", "-h"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git unstage" in result.stdout

    def test_help_unstages_nothing(self, repo, bin):
        """Test that --help does not unstage anything."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        repo.git.add("file1.txt")

        # Act.
        result = repo.run(bin, "--help")

        # Assert.
        assert result.returncode == 0
        assert self._status(repo) == ["M  file1.txt"]

    # Color.

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR enables color when output is not a TTY."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        repo.git.add("file1.txt")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert "\033[" in result.stdout

    def test_no_color_flag(self, repo, bin):
        """Test that --no-color disables color, even when FORCE_COLOR is set."""

        # Arrange.
        self._initial_commit(repo)
        env = {**os.environ, "FORCE_COLOR": "1"}
        repo.write("file1.txt", "Changed 1")
        repo.git.add("file1.txt")

        # Act.
        result = repo.run(bin, "--no-color", env=env)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: Unstaged changes to 1 file.\n"
        assert self._status(repo) == [" M file1.txt"]

    def test_no_color_flag_on_error(self, repo, bin):
        """Test that --no-color applies to errors, including one from an earlier option."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in (["--bogus", "--no-color"], ["a", "--no-color"]):
            # Act.
            result = repo.run(bin, *args, env=env)

            # Assert.
            assert result.returncode == 1
            assert "error: " in result.stderr
            assert "\033[" not in result.stderr
