"""
Test suite for the git-unignore command.
"""

import os
import tempfile

ESC = "\033["
IGNORED = os.path.join(os.path.dirname(__file__), "..", "bin", "git-ignored")


class TestGitUnignore:
    """Test cases for the git-unignore command."""

    def _initial_commit(self, repo):
        """Commit two files at the root and two files in a src directory on main."""

        repo.write("file1.txt", "Initial content")
        repo.write("file2.txt", "Other content")
        repo.mkdir("src")
        repo.write("src/a.txt", "A")
        repo.write("src/b.txt", "B")
        repo.git.add(".")
        repo.git.commit("-m", "initial commit")

    def _ignore(self, repo, *paths):
        """Mark the files "assume unchanged", from the root of the repository."""

        repo.git.update_index("--assume-unchanged", "--", *paths)

    def _ignored(self, repo):
        """List the files marked "assume unchanged", from the root of the repository."""

        return [
            line[2:]
            for line in repo.git.ls_files("-v").split("\n")
            if line[:1].islower()
        ]

    # Unignoring a path.

    def test_unignore_file(self, repo, bin):
        """Test that an ignored file is unmarked, and no other file."""

        # Arrange.
        self._initial_commit(repo)
        self._ignore(repo, "file1.txt", "file2.txt")

        # Act.
        result = repo.run(bin, "file1.txt")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: No longer ignoring changes to 1 file.\n"
        assert result.stderr == ""
        assert self._ignored(repo) == ["file2.txt"]

    def test_changes_shown_again(self, repo, bin):
        """Test that changes to an unignored file are shown again, and staged by git add."""

        # Arrange.
        self._initial_commit(repo)
        self._ignore(repo, "file1.txt")
        repo.write("file1.txt", "Local change")
        assert repo.git.status("--porcelain") == ""

        # Act.
        result = repo.run(bin, "file1.txt")

        # Assert.
        assert result.returncode == 0
        assert repo.git.status("--porcelain") == " M file1.txt"
        repo.git.add("--update")
        assert repo.git.status("--porcelain") == "M  file1.txt"
        assert repo.read("file1.txt") == "Local change"

    def test_unignore_directory(self, repo, bin):
        """Test that every ignored file inside a directory is unignored."""

        # Arrange.
        self._initial_commit(repo)
        self._ignore(repo, "file1.txt", "src/a.txt", "src/b.txt")

        # Act.
        result = repo.run(bin, "src")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: No longer ignoring changes to 2 files.\n"
        assert self._ignored(repo) == ["file1.txt"]

    def test_counts_only_ignored_files(self, repo, bin):
        """Test that tracked files that are not ignored are not counted."""

        # Arrange.
        self._initial_commit(repo)
        self._ignore(repo, "src/b.txt")

        # Act.
        result = repo.run(bin, "src")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: No longer ignoring changes to 1 file.\n"
        assert self._ignored(repo) == []

    def test_unignore_glob(self, repo, bin):
        """Test that a glob pattern is matched against the tracked files."""

        # Arrange.
        repo.write("a.md", "A")
        repo.write("b.md", "B")
        repo.write("c.txt", "C")
        repo.git.add(".")
        repo.git.commit("-m", "initial commit")
        self._ignore(repo, "a.md", "b.md", "c.txt")

        # Act.
        result = repo.run(bin, "*.md")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: No longer ignoring changes to 2 files.\n"
        assert self._ignored(repo) == ["c.txt"]

    def test_unignore_whole_working_tree(self, repo, bin):
        """Test that ':/' unignores every file, even from a subdirectory."""

        # Arrange.
        self._initial_commit(repo)
        self._ignore(repo, "file1.txt", "file2.txt", "src/a.txt")

        # Act.
        result = repo.run(bin, ":/", cwd=repo.path("src"))

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: No longer ignoring changes to 3 files.\n"
        assert self._ignored(repo) == []

    def test_unignore_file_not_ignored(self, repo, bin):
        """Test that unignoring a tracked file that is not ignored succeeds."""

        # Arrange.
        self._initial_commit(repo)
        self._ignore(repo, "file2.txt")

        # Act.
        result = repo.run(bin, "file1.txt")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "No ignored files match 'file1.txt'. Nothing was changed.\n"
        )
        assert result.stderr == ""
        assert self._ignored(repo) == ["file2.txt"]

    def test_unignore_twice(self, repo, bin):
        """Test that unignoring a file twice succeeds, and the file stays unignored."""

        # Arrange.
        self._initial_commit(repo)
        self._ignore(repo, "file1.txt")
        repo.run(bin, "file1.txt")

        # Act.
        result = repo.run(bin, "file1.txt")

        # Assert.
        assert result.returncode == 0
        assert "Nothing was changed." in result.stdout
        assert self._ignored(repo) == []

    def test_reverses_git_ignore(self, repo, bin):
        """Test that git unignore undoes git ignore, as listed by git ignored."""

        # Arrange.
        self._initial_commit(repo)
        ignore = os.path.join(os.path.dirname(__file__), "..", "bin", "git-ignore")
        repo.run(ignore, "src")
        assert repo.run(IGNORED).stdout == "src/a.txt\nsrc/b.txt\n"

        # Act.
        result = repo.run(bin, "src/a.txt")

        # Assert.
        assert result.returncode == 0
        assert repo.run(IGNORED).stdout == "src/b.txt\n"

    def test_path_relative_to_subdirectory(self, repo, bin):
        """Test that a path is relative to the current directory."""

        # Arrange.
        self._initial_commit(repo)
        self._ignore(repo, "file1.txt", "src/a.txt")

        # Act.
        result = repo.run(bin, "a.txt", cwd=repo.path("src"))

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: No longer ignoring changes to 1 file.\n"
        assert self._ignored(repo) == ["file1.txt"]

    def test_path_above_current_directory(self, repo, bin):
        """Test that a path may lead out of the current directory."""

        # Arrange.
        self._initial_commit(repo)
        self._ignore(repo, "file1.txt", "src/a.txt")

        # Act.
        result = repo.run(bin, "../file1.txt", cwd=repo.path("src"))

        # Assert.
        assert result.returncode == 0
        assert self._ignored(repo) == ["src/a.txt"]

    def test_unignore_current_directory(self, repo, bin):
        """Test that '.' unignores only the files in the current directory."""

        # Arrange.
        self._initial_commit(repo)
        self._ignore(repo, "file1.txt", "src/a.txt", "src/b.txt")

        # Act.
        result = repo.run(bin, ".", cwd=repo.path("src"))

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: No longer ignoring changes to 2 files.\n"
        assert self._ignored(repo) == ["file1.txt"]

    def test_unignore_in_repository_without_commits(self, repo, bin):
        """Test that a staged file can be unignored before the first commit."""

        # Arrange.
        repo.write("file1.txt", "New content")
        repo.git.add("file1.txt")
        self._ignore(repo, "file1.txt")

        # Act.
        result = repo.run(bin, "file1.txt")

        # Assert.
        assert result.returncode == 0
        assert self._ignored(repo) == []

    def test_unignore_skip_worktree_file(self, repo, bin):
        """Test that the skip-worktree mark is left alone."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.update_index("--skip-worktree", "file1.txt")
        self._ignore(repo, "file1.txt")

        # Act.
        result = repo.run(bin, "file1.txt")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: No longer ignoring changes to 1 file.\n"
        assert self._ignored(repo) == []
        assert "S file1.txt" in repo.git.ls_files("-v").split("\n")

    def test_unignore_unusual_file_names(self, repo, bin):
        """Test that paths with spaces, quotes, and non-ASCII characters are unignored."""

        # Arrange.
        names = ("my notes.txt", 'say "hi".txt', "café.txt")
        for name in names:
            repo.write(name, "Content")
        repo.write("other.txt", "Other")
        repo.git.add(".")
        repo.git.commit("-m", "initial commit")
        self._ignore(repo, *names, "other.txt")

        for name in names:
            # Act.
            result = repo.run(bin, name)

            # Assert.
            assert result.returncode == 0
            assert result.stdout == "success: No longer ignoring changes to 1 file.\n"

        assert self._ignored(repo) == ["other.txt"]

    def test_unignore_path_beginning_with_dash(self, repo, bin):
        """Test that a file whose name begins with a dash can be named as ./-file."""

        # Arrange.
        repo.write("-notes.txt", "Notes")
        repo.git.add("--", "-notes.txt")
        repo.git.commit("-m", "initial commit")
        self._ignore(repo, "-notes.txt")

        # Act.
        result = repo.run(bin, "./-notes.txt")

        # Assert.
        assert result.returncode == 0
        assert self._ignored(repo) == []

    # Error paths.

    def test_reject_unmatched_path(self, repo, bin):
        """Test that a path that matches no tracked files is an error."""

        # Arrange.
        self._initial_commit(repo)
        self._ignore(repo, "file1.txt")

        # Act.
        result = repo.run(bin, "nope.txt")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: No tracked files match 'nope.txt'.\n"
            "Use 'git ignored' to list the files whose changes are ignored.\n"
        )
        assert self._ignored(repo) == ["file1.txt"]

    def test_reject_untracked_file(self, repo, bin):
        """Test that an untracked file is an error."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file3.txt", "New content")

        # Act.
        result = repo.run(bin, "file3.txt")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert "error: No tracked files match 'file3.txt'.\n" in result.stderr
        assert repo.git.status("--porcelain") == "?? file3.txt"

    def test_reject_path_outside_repository(self, repo, bin):
        """Test that a path outside the repository is reported, after Git's own error."""

        # Arrange.
        self._initial_commit(repo)
        outside = tempfile.mkdtemp()

        # Act.
        result = repo.run(bin, outside)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert "outside repository" in result.stderr
        assert result.stderr.endswith(f"error: Failed to unignore '{outside}'.\n")

    def test_reject_locked_index(self, repo, bin):
        """Test that Git's failure to update the index is reported."""

        # Arrange.
        self._initial_commit(repo)
        self._ignore(repo, "file1.txt")
        repo.write(".git/index.lock", "")

        # Act.
        result = repo.run(bin, "file1.txt")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert "index.lock" in result.stderr
        assert result.stderr.endswith("error: Failed to unignore 'file1.txt'.\n")
        repo.remove(".git/index.lock")
        assert self._ignored(repo) == ["file1.txt"]

    def test_reject_corrupt_index(self, repo, bin):
        """Test that the command fails if the staging index cannot be read."""

        # Arrange.
        self._initial_commit(repo)
        with open(repo.path(".git/index"), "wb") as index:
            index.write(b"not an index")

        # Act.
        result = repo.run(bin, "file1.txt")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr.endswith("error: Failed to unignore 'file1.txt'.\n")

    def test_reject_outside_repository(self, repo, bin):
        """Test that the command fails outside a Git repository."""

        # Arrange.
        outside = tempfile.mkdtemp()
        env = {**os.environ, "GIT_CEILING_DIRECTORIES": os.path.dirname(outside)}

        # Act.
        result = repo.run(bin, "file1.txt", cwd=outside, env=env)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == "error: Not inside a Git repository.\n"

    def test_reject_outside_working_tree(self, repo, bin):
        """Test that the command fails in a bare repository and in a .git directory."""

        # Arrange.
        self._initial_commit(repo)
        self._ignore(repo, "file1.txt")
        bare = tempfile.mkdtemp()
        repo.git.init("--quiet", "--bare", bare)

        for cwd in (bare, repo.path(".git")):
            # Act.
            result = repo.run(bin, "file1.txt", cwd=cwd)

            # Assert.
            assert result.returncode == 1
            assert result.stdout == ""
            assert result.stderr == (
                "error: Not inside a Git working tree.\n"
                "Run 'git unignore' from inside a working tree, "
                "not a bare repository or a .git directory.\n"
            )

        assert self._ignored(repo) == ["file1.txt"]

    # Argument validation.

    def test_reject_missing_path(self, repo, bin):
        """Test that a path is required, and nothing is unignored without one."""

        # Arrange.
        self._initial_commit(repo)
        self._ignore(repo, "file1.txt")

        for args in ([], ["--no-color"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert result.stdout == ""
            assert result.stderr == (
                "error: A path is required.\n"
                "Try 'git unignore --help' for more information.\n"
            )

        assert self._ignored(repo) == ["file1.txt"]

    def test_reject_empty_path(self, repo, bin):
        """Test that an empty path is rejected."""

        # Arrange.
        self._initial_commit(repo)
        self._ignore(repo, "file1.txt")

        # Act.
        result = repo.run(bin, "")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Path cannot be empty.\n"
            "Try 'git unignore --help' for more information.\n"
        )
        assert self._ignored(repo) == ["file1.txt"]

    def test_reject_multiple_paths(self, repo, bin):
        """Test that more than one path is rejected, and nothing is unignored."""

        # Arrange.
        self._initial_commit(repo)
        self._ignore(repo, "file1.txt", "file2.txt")

        # Act.
        result = repo.run(bin, "file1.txt", "file2.txt")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Unexpected argument 'file2.txt'.\n"
            "Try 'git unignore --help' for more information.\n"
        )
        assert self._ignored(repo) == ["file1.txt", "file2.txt"]

    def test_reject_unknown_option(self, repo, bin):
        """Test that unknown options are rejected, in any position."""

        # Arrange.
        self._initial_commit(repo)
        self._ignore(repo, "file1.txt")

        for option, args in (
            ("--bogus", ["--bogus"]),
            ("--bogus", ["file1.txt", "--bogus"]),
            ("-f", ["-f", "file1.txt"]),
            ("--all", ["--all"]),
            ("--no-assume-unchanged", ["--no-assume-unchanged", "file1.txt"]),
        ):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert result.stdout == ""
            assert result.stderr == (
                f"error: Unknown option '{option}'.\n"
                "Try 'git unignore --help' for more information.\n"
            )

        assert self._ignored(repo) == ["file1.txt"]

    def test_first_usage_error_reported(self, repo, bin):
        """Test that only the first usage error is reported."""

        # Act.
        result = repo.run(bin, "a", "b", "--bogus")

        # Assert.
        assert result.returncode == 1
        assert "error: Unexpected argument 'b'." in result.stderr
        assert "--bogus" not in result.stderr

    def test_usage_error_before_repository_check(self, repo, bin):
        """Test that a usage error is reported before the repository is checked."""

        # Arrange.
        outside = tempfile.mkdtemp()
        env = {**os.environ, "GIT_CEILING_DIRECTORIES": os.path.dirname(outside)}

        # Act.
        result = repo.run(bin, cwd=outside, env=env)

        # Assert.
        assert result.returncode == 1
        assert "error: A path is required." in result.stderr
        assert "Not inside a Git repository." not in result.stderr

    def test_help(self, repo, bin):
        """Test that --help prints usage instructions."""

        for flag in ("--help", "-h"):
            # Act.
            result = repo.run(bin, flag)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git unignore <path> [--no-color]" in result.stdout
            assert "--no-color  Disable colored output." in result.stdout

    def test_help_beats_usage_errors(self, repo, bin):
        """Test that --help beats usage errors, in any position."""

        for args in (
            ["--bogus", "--help"],
            ["-h", "--bogus"],
            ["a", "b", "-h"],
            ["", "-h"],
        ):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git unignore" in result.stdout

    def test_help_unignores_nothing(self, repo, bin):
        """Test that --help does not unignore anything."""

        # Arrange.
        self._initial_commit(repo)
        self._ignore(repo, "file1.txt")

        # Act.
        result = repo.run(bin, "file1.txt", "--help")

        # Assert.
        assert result.returncode == 0
        assert self._ignored(repo) == ["file1.txt"]

    # Color.

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR enables color when output is not a TTY."""

        # Arrange.
        self._initial_commit(repo)
        self._ignore(repo, "file1.txt")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "file1.txt", env=env)

        # Assert.
        assert result.returncode == 0
        assert ESC in result.stdout

    def test_no_color_flag(self, repo, bin):
        """Test that --no-color disables color, even when FORCE_COLOR is set."""

        # Arrange.
        self._initial_commit(repo)
        self._ignore(repo, "file1.txt", "file2.txt")
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in (["file1.txt", "--no-color"], ["--no-color", "file2.txt"]):
            # Act.
            result = repo.run(bin, *args, env=env)

            # Assert.
            assert result.returncode == 0
            assert result.stdout == "success: No longer ignoring changes to 1 file.\n"

        assert self._ignored(repo) == []

    def test_repeated_no_color_flag(self, repo, bin):
        """Test that --no-color may be given more than once."""

        # Arrange.
        self._initial_commit(repo)
        self._ignore(repo, "file1.txt")

        # Act.
        result = repo.run(bin, "--no-color", "file1.txt", "--no-color")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: No longer ignoring changes to 1 file.\n"

    def test_no_color_flag_on_error(self, repo, bin):
        """Test that --no-color applies to errors, including one from an earlier option."""

        # Arrange.
        self._initial_commit(repo)
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in (["--bogus", "--no-color"], ["nope.txt", "--no-color"]):
            # Act.
            result = repo.run(bin, *args, env=env)

            # Assert.
            assert result.returncode == 1
            assert result.stderr.startswith("error: ")
            assert ESC not in result.stderr

    def test_no_color_variables(self, repo, bin):
        """Test that NO_COLOR and GITEX_NO_COLOR beat FORCE_COLOR."""

        for name in ("NO_COLOR", "GITEX_NO_COLOR"):
            # Arrange.
            env = {**os.environ, "FORCE_COLOR": "1", name: "1"}

            # Act.
            result = repo.run(bin, "--bogus", env=env)

            # Assert.
            assert result.returncode == 1
            assert ESC not in result.stderr
