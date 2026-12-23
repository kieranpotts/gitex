"""
Test suite for the git-ignored command.
"""

import os
import tempfile

ESC = "\033["


class TestGitIgnored:
    """Test cases for the git-ignored command."""

    def _commit(self, repo, filename, content=None):
        """Commit a new or changed file on the checked-out branch."""

        repo.write(filename, content or f"Content of {filename}\n")
        repo.git.add(filename)
        repo.git.commit("-m", f"change {filename}")

    def _ignore(self, repo, *paths):
        """Mark tracked files as "assume unchanged", as git-ignore does."""

        repo.git.update_index("--assume-unchanged", *paths)

    # The listed files.

    def test_no_ignored_files(self, repo, bin):
        """Test that nothing is listed when no files are ignored."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == ""
        assert result.stderr == ""

    def test_empty_repository(self, repo, bin):
        """Test that nothing is listed in a repository with no files."""

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == ""
        assert result.stderr == ""

    def test_ignored_file(self, repo, bin):
        """Test that an ignored file is listed, and other tracked files are not."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._commit(repo, "file2.txt")
        self._ignore(repo, "file1.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "file1.txt\n"
        assert result.stderr == ""

    def test_ignored_files(self, repo, bin):
        """Test that several ignored files are listed, one per line, in order."""

        # Arrange.
        self._commit(repo, "b.txt")
        self._commit(repo, "a.txt")
        self._commit(repo, "c.txt")
        repo.mkdir("config")
        self._commit(repo, "config/local.env")
        self._ignore(repo, "c.txt", "a.txt", "config/local.env")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "a.txt\nc.txt\nconfig/local.env\n"

    def test_ignored_file_with_changes(self, repo, bin):
        """Test that an ignored file is listed, even when it has been changed."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._ignore(repo, "file1.txt")
        repo.write("file1.txt", "Local change\n")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "file1.txt\n"

    def test_unignored_file_not_listed(self, repo, bin):
        """Test that a file is no longer listed once it has been unignored."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._commit(repo, "file2.txt")
        self._ignore(repo, "file1.txt", "file2.txt")
        repo.git.update_index("--no-assume-unchanged", "file1.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "file2.txt\n"

    def test_gitignored_files_not_listed(self, repo, bin):
        """Test that files excluded by .gitignore are not listed."""

        # Arrange.
        self._commit(repo, ".gitignore", "*.log\n")
        self._commit(repo, "file1.txt")
        repo.write("debug.log", "Excluded file\n")
        repo.write("untracked.txt", "Untracked file\n")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == ""

    def test_skip_worktree_files_not_listed(self, repo, bin):
        """Test that files marked only "skip worktree" are omitted."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._commit(repo, "file2.txt")
        repo.git.update_index("--skip-worktree", "file1.txt")
        self._ignore(repo, "file2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "file2.txt\n"

    def test_unborn_branch(self, repo, bin):
        """Test that ignored files are listed in a repository with no commits."""

        # Arrange.
        repo.write("file1.txt", "Staged content\n")
        repo.git.add("file1.txt")
        self._ignore(repo, "file1.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "file1.txt\n"

    def test_run_from_subdirectory(self, repo, bin):
        """Test that the whole working tree is listed, relative to a subdirectory."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.mkdir("src")
        repo.mkdir("src/lib")
        self._commit(repo, "src/file2.txt")
        self._commit(repo, "src/lib/file3.txt")
        self._ignore(repo, "file1.txt", "src/file2.txt", "src/lib/file3.txt")

        # Act.
        result = repo.run(bin, cwd=repo.path("src/lib"))

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "../../file1.txt\n../file2.txt\nfile3.txt\n"

    def test_unusual_file_names(self, repo, bin):
        """Test that paths with spaces are listed, and non-ASCII paths are quoted."""

        # Arrange.
        self._commit(repo, "with space.txt")
        self._commit(repo, "café.txt")
        self._commit(repo, "./-dash.txt")
        self._ignore(repo, "with space.txt", "café.txt", "./-dash.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == ('-dash.txt\n"caf\\303\\251.txt"\nwith space.txt\n')

    # Errors.

    def test_reject_outside_repository(self, repo, bin):
        """Test that the command fails outside a Git repository."""

        # Arrange.
        outside = tempfile.mkdtemp()
        env = {**os.environ, "GIT_CEILING_DIRECTORIES": os.path.dirname(outside)}

        # Act.
        result = repo.run(bin, cwd=outside, env=env)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == "error: Not inside a Git repository.\n"

    def test_reject_bare_repository(self, repo, bin):
        """Test that the command fails in a bare repository."""

        # Arrange.
        bare = os.path.join(tempfile.mkdtemp(), "origin.git")
        repo.git.init("--bare", bare)

        # Act.
        result = repo.run(bin, cwd=bare)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Not inside a Git working tree.\n"
            "Run 'git ignored' from inside a working tree, not a bare repository"
            " or a .git directory.\n"
        )

    def test_reject_git_directory(self, repo, bin):
        """Test that the command fails inside the .git directory."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._ignore(repo, "file1.txt")

        # Act.
        result = repo.run(bin, cwd=repo.path(".git"))

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert "error: Not inside a Git working tree." in result.stderr

    def test_corrupt_index(self, repo, bin):
        """Test that the command fails if the staging index cannot be read."""

        # Arrange.
        self._commit(repo, "file1.txt")
        with open(repo.path(".git/index"), "wb") as index:
            index.write(b"not an index")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr.endswith("error: Failed to read the staging index.\n")

    # Argument validation.

    def test_reject_path_argument(self, repo, bin):
        """Test that a path is rejected, without listing the files."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._ignore(repo, "file1.txt")

        # Act.
        result = repo.run(bin, "file1.txt")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Unexpected argument 'file1.txt'.\n"
            "git-ignored accepts no arguments other than --no-color.\n"
        )

    def test_reject_option(self, repo, bin):
        """Test that an unknown option is rejected."""

        # Act.
        result = repo.run(bin, "--all")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Unexpected argument '--all'.\n"
            "git-ignored accepts no arguments other than --no-color.\n"
        )

    def test_reject_multiple_arguments(self, repo, bin):
        """Test that only the first of multiple arguments is reported."""

        # Act.
        result = repo.run(bin, "arg1", "arg2")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Unexpected argument 'arg1'.\n"
            "git-ignored accepts no arguments other than --no-color.\n"
        )

    def test_reject_argument_outside_repository(self, repo, bin):
        """Test that an argument is rejected before the repository is checked."""

        # Arrange.
        outside = tempfile.mkdtemp()
        env = {**os.environ, "GIT_CEILING_DIRECTORIES": os.path.dirname(outside)}

        # Act.
        result = repo.run(bin, "bogus", cwd=outside, env=env)

        # Assert.
        assert result.returncode == 1
        assert "error: Unexpected argument 'bogus'." in result.stderr
        assert "Not inside a Git repository." not in result.stderr

    # Color.

    def test_listing_never_colored(self, repo, bin):
        """Test that the listing is not colored, even when FORCE_COLOR is set."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._ignore(repo, "file1.txt")
        repo.git.config("--local", "color.ui", "always")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "file1.txt\n"

    def test_force_color_colors_error(self, repo, bin):
        """Test that FORCE_COLOR colors the error, even without a TTY."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, cwd=repo.path(".git"), env=env)

        # Assert.
        assert result.returncode == 1
        assert ESC in result.stderr

    def test_no_color_flag(self, repo, bin):
        """Test that --no-color is accepted, and the files are listed."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._ignore(repo, "file1.txt")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "--no-color", env=env)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "file1.txt\n"
        assert result.stderr == ""

    def test_no_color_flag_on_error(self, repo, bin):
        """Test that --no-color disables color in the error messages."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "--no-color", cwd=repo.path(".git"), env=env)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: Not inside a Git working tree.\n"
            "Run 'git ignored' from inside a working tree, not a bare repository"
            " or a .git directory.\n"
        )

    def test_repeated_no_color_flag(self, repo, bin):
        """Test that --no-color may be given more than once."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._ignore(repo, "file1.txt")

        # Act.
        result = repo.run(bin, "--no-color", "--no-color")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "file1.txt\n"

    def test_no_color_variables(self, repo, bin):
        """Test that NO_COLOR and GITEX_NO_COLOR disable color, even with FORCE_COLOR."""

        for name in ("NO_COLOR", "GITEX_NO_COLOR"):
            # Arrange.
            env = {**os.environ, "FORCE_COLOR": "1", name: "1"}

            # Act.
            result = repo.run(bin, cwd=repo.path(".git"), env=env)

            # Assert.
            assert result.returncode == 1
            assert ESC not in result.stderr
            assert "error: Not inside a Git working tree.\n" in result.stderr

    def test_no_color_flag_with_unexpected_argument(self, repo, bin):
        """Test that --no-color applies to the error from any argument, in any position."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in (["--no-color", "bogus"], ["bogus", "--no-color"]):
            # Act.
            result = repo.run(bin, *args, env=env)

            # Assert.
            assert result.returncode == 1
            assert result.stdout == ""
            assert result.stderr == (
                "error: Unexpected argument 'bogus'.\n"
                "git-ignored accepts no arguments other than --no-color.\n"
            )
