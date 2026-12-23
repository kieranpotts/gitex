"""
Test suite for the git-track command.
"""

import os
import tempfile

import pytest


class TestGitTrack:
    """Test cases for the git-track command."""

    def _initial_commit(self, repo):
        """Commit a tracked file and a .gitignore file on main."""

        repo.write("file1.txt", "Initial content")
        repo.write(".gitignore", "*.log\n")
        repo.git.add("file1.txt", ".gitignore")
        repo.git.commit("-m", "initial commit")

    def _status(self, repo):
        """List the short status lines of the repository, untracked files included."""

        return repo.git.status("--porcelain", "--untracked-files=all").split("\n")

    # Tracking a path.

    def test_track_new_file(self, repo, bin):
        """Test that a new file is staged, and other changes are not."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file2.txt", "New content")
        repo.write("file3.txt", "Other content")

        # Act.
        result = repo.run(bin, "file2.txt")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: Staged changes to 1 file.\n"
        assert result.stderr == ""
        assert self._status(repo) == ["A  file2.txt", "?? file3.txt"]

    def test_track_directory(self, repo, bin):
        """Test that every change inside a directory is staged."""

        # Arrange.
        self._initial_commit(repo)
        repo.mkdir("src")
        repo.write("src/a.txt", "A")
        repo.write("src/b.txt", "B")
        repo.write("file2.txt", "Outside src")

        # Act.
        result = repo.run(bin, "src")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: Staged changes to 2 files.\n"
        assert self._status(repo) == ["A  src/a.txt", "A  src/b.txt", "?? file2.txt"]

    def test_track_modified_and_deleted_files(self, repo, bin):
        """Test that changes to tracked files, including deletions, are staged."""

        # Arrange.
        self._initial_commit(repo)
        repo.mkdir("src")
        repo.write("src/a.txt", "A")
        repo.write("src/b.txt", "B")
        repo.git.add("src")
        repo.git.commit("-m", "add src")
        repo.write("src/a.txt", "Changed")
        repo.remove("src/b.txt")

        # Act.
        result = repo.run(bin, "src")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: Staged changes to 2 files.\n"
        assert self._status(repo) == ["M  src/a.txt", "D  src/b.txt"]

    def test_track_glob(self, repo, bin):
        """Test that a glob pattern is passed to Git as a pathspec."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("a.md", "A")
        repo.write("b.md", "B")
        repo.write("c.txt", "C")

        # Act.
        result = repo.run(bin, "*.md")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: Staged changes to 2 files.\n"
        assert self._status(repo) == ["A  a.md", "A  b.md", "?? c.txt"]

    def test_path_relative_to_subdirectory(self, repo, bin):
        """Test that a path is relative to the current directory."""

        # Arrange.
        self._initial_commit(repo)
        repo.mkdir("sub")
        repo.write("sub/file2.txt", "In sub")
        repo.write("file2.txt", "At root")

        # Act.
        result = repo.run(bin, ".", cwd=repo.path("sub"))

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: Staged changes to 1 file.\n"
        assert self._status(repo) == ["A  sub/file2.txt", "?? file2.txt"]

    def test_ignored_files_skipped_in_directory(self, repo, bin):
        """Test that ignored files inside a directory are not staged."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file2.txt", "New content")
        repo.write("debug.log", "Ignored content")

        # Act.
        result = repo.run(bin, ".")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: Staged changes to 1 file.\n"
        assert result.stderr == ""
        assert self._status(repo) == ["A  file2.txt"]

    def test_nothing_to_stage_at_path(self, repo, bin):
        """Test that a path with no changes is reported, and is not an error."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file2.txt", "New content")

        # Act.
        result = repo.run(bin, "file1.txt")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "No changes to stage.\n"
        assert result.stderr == ""
        assert self._status(repo) == ["?? file2.txt"]

    def test_track_in_repository_without_commits(self, repo, bin):
        """Test that files can be tracked before the first commit."""

        # Arrange.
        repo.write("file1.txt", "New content")

        # Act.
        result = repo.run(bin, "file1.txt")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: Staged changes to 1 file.\n"
        assert self._status(repo) == ["A  file1.txt"]

    def test_track_path_beginning_with_dash(self, repo, bin):
        """Test that a file whose name begins with a dash can be named as ./-file."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("-notes.txt", "Notes")

        # Act.
        result = repo.run(bin, "./-notes.txt")

        # Assert.
        assert result.returncode == 0
        assert self._status(repo) == ["A  -notes.txt"]

    # Tracking the whole working tree.

    def test_track_all_by_default(self, repo, bin):
        """Test that every change in the working tree is staged if no path is given."""

        # Arrange.
        self._initial_commit(repo)
        repo.mkdir("src")
        repo.write("src/a.txt", "A")
        repo.write("file1.txt", "Changed")
        repo.write("debug.log", "Ignored content")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: Staged changes to 2 files.\n"
        assert result.stderr == ""
        assert self._status(repo) == ["M  file1.txt", "A  src/a.txt"]

    @pytest.mark.parametrize("flag", ["--all", "-A"])
    def test_track_all_option(self, repo, bin, flag):
        """Test that --all and -A stage every change, including deletions."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file2.txt", "New content")
        repo.remove("file1.txt")

        # Act.
        result = repo.run(bin, flag)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: Staged changes to 2 files.\n"
        assert self._status(repo) == ["D  file1.txt", "A  file2.txt"]

    def test_track_all_option_repeated(self, repo, bin):
        """Test that --all can be given more than once."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file2.txt", "New content")

        # Act.
        result = repo.run(bin, "--all", "-A")

        # Assert.
        assert result.returncode == 0
        assert self._status(repo) == ["A  file2.txt"]

    def test_track_all_from_subdirectory(self, repo, bin):
        """Test that the whole working tree is staged, even from a subdirectory."""

        # Arrange.
        self._initial_commit(repo)
        repo.mkdir("sub")
        repo.write("sub/file2.txt", "In sub")
        repo.write("file2.txt", "At root")

        # Act.
        result = repo.run(bin, cwd=repo.path("sub"))

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: Staged changes to 2 files.\n"
        assert self._status(repo) == ["A  file2.txt", "A  sub/file2.txt"]

    def test_nothing_to_stage_in_working_tree(self, repo, bin):
        """Test that a clean working tree is reported, and is not an error."""

        # Arrange.
        self._initial_commit(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "No changes to stage.\n"
        assert result.stderr == ""

    # Error paths.

    def test_reject_unmatched_path(self, repo, bin):
        """Test that a path that matches no files is reported, after Git's own error."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file2.txt", "New content")

        # Act.
        result = repo.run(bin, "nope.txt")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert "pathspec 'nope.txt' did not match any files" in result.stderr
        assert result.stderr.endswith("error: Failed to track 'nope.txt'.\n")
        assert self._status(repo) == ["?? file2.txt"]

    def test_reject_ignored_file(self, repo, bin):
        """Test that an ignored file named explicitly is not tracked."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("debug.log", "Ignored content")

        # Act.
        result = repo.run(bin, "debug.log")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert "ignored" in result.stderr
        assert result.stderr.endswith("error: Failed to track 'debug.log'.\n")
        assert repo.git.status("--porcelain") == ""

    def test_reject_locked_index(self, repo, bin):
        """Test that Git's failure to stage the whole working tree is reported."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file2.txt", "New content")
        repo.write(".git/index.lock", "")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr.endswith(
            "error: Failed to track the changes in the working tree.\n"
        )
        repo.remove(".git/index.lock")
        assert self._status(repo) == ["?? file2.txt"]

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
                "Run 'git track' from inside a working tree, "
                "not a bare repository or a .git directory.\n"
            )

    # Argument validation.

    def test_reject_multiple_paths(self, repo, bin):
        """Test that more than one path is rejected, and nothing is staged."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("a.txt", "A")
        repo.write("b.txt", "B")

        # Act.
        result = repo.run(bin, "a.txt", "b.txt")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Unexpected argument 'b.txt'.\n"
            "Try 'git track --help' for more information.\n"
        )
        assert self._status(repo) == ["?? a.txt", "?? b.txt"]

    def test_reject_empty_path(self, repo, bin):
        """Test that an empty path is rejected, rather than staging everything."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file2.txt", "New content")

        # Act.
        result = repo.run(bin, "")

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: Path cannot be empty.\nTry 'git track --help' for more information.\n"
        )
        assert self._status(repo) == ["?? file2.txt"]

    def test_reject_all_with_path(self, repo, bin):
        """Test that --all and a path cannot be combined, in either order."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file2.txt", "New content")

        for args in (["--all", "file2.txt"], ["file2.txt", "-A"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                "error: --all cannot be combined with a path.\n"
                "Try 'git track --help' for more information.\n"
            )

        assert self._status(repo) == ["?? file2.txt"]

    def test_reject_unknown_option(self, repo, bin):
        """Test that unknown options are rejected, in any position."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file2.txt", "New content")

        for option, args in (
            ("--bogus", ["--bogus"]),
            ("--bogus", ["file2.txt", "--bogus"]),
            ("-f", ["-f", "file2.txt"]),
        ):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                f"error: Unknown option '{option}'.\n"
                "Try 'git track --help' for more information.\n"
            )

        assert self._status(repo) == ["?? file2.txt"]

    def test_first_usage_error_reported(self, repo, bin):
        """Test that only the first usage error is reported."""

        # Act.
        result = repo.run(bin, "a", "b", "--bogus", "--all")

        # Assert.
        assert result.returncode == 1
        assert "error: Unexpected argument 'b'." in result.stderr
        assert "--bogus" not in result.stderr
        assert "--all cannot" not in result.stderr

    def test_help(self, repo, bin):
        """Test that --help prints usage instructions."""

        for flag in ("--help", "-h"):
            # Act.
            result = repo.run(bin, flag)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git track [<path>] [--all|-A] [--no-color]" in result.stdout
            assert "--no-color  Disable colored output." in result.stdout

    def test_help_beats_usage_errors(self, repo, bin):
        """Test that --help beats usage errors, in any position."""

        for args in (
            ["--bogus", "--help"],
            ["-h", "--bogus"],
            ["a", "b", "-h"],
            ["", "-h"],
            ["a", "--all", "--help"],
        ):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git track" in result.stdout

    def test_help_stages_nothing(self, repo, bin):
        """Test that --help does not stage anything."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file2.txt", "New content")

        # Act.
        result = repo.run(bin, "file2.txt", "--help")

        # Assert.
        assert result.returncode == 0
        assert self._status(repo) == ["?? file2.txt"]

    # Color.

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR enables color when output is not a TTY."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file2.txt", "New content")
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

        cases = (
            ["file2.txt", "--no-color"],
            ["--no-color", "file2.txt"],
            ["--no-color"],
        )
        for args in cases:
            repo.write("file2.txt", f"Content for {args}")

            # Act.
            result = repo.run(bin, *args, env=env)

            # Assert.
            assert result.returncode == 0
            assert result.stdout == "success: Staged changes to 1 file.\n"

            # Commit, so that the next case has a change to stage.
            repo.git.commit("-m", f"track {args}")

    def test_no_color_flag_on_error(self, repo, bin):
        """Test that --no-color applies to errors, including one from an earlier option."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in (["--bogus", "--no-color"], ["nope.txt", "--no-color"]):
            # Act.
            result = repo.run(bin, *args, env=env)

            # Assert.
            assert result.returncode == 1
            assert "error: " in result.stderr
            assert "\033[" not in result.stderr

    def test_no_color_variables(self, repo, bin):
        """Test that NO_COLOR and GITEX_NO_COLOR beat FORCE_COLOR."""

        for name in ("NO_COLOR", "GITEX_NO_COLOR"):
            env = {**os.environ, "FORCE_COLOR": "1", name: "1"}

            # Act.
            result = repo.run(bin, "--bogus", env=env)

            # Assert.
            assert result.returncode == 1
            assert "\033[" not in result.stderr
