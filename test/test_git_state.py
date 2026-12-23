"""
Test suite for the git-state command.
"""

import os
import tempfile

ESC = "\033["


class TestGitState:
    """Test cases for the git-state command."""

    def _commit(self, repo, filename, content=None):
        """Commit a new or changed file on the checked-out branch."""

        repo.write(filename, content or f"Content of {filename}")
        repo.git.add(filename)
        repo.git.commit("-m", f"change {filename}")

    def _clone(self, repo):
        """Push to a new bare repository, as `origin`, with `main` tracking it."""

        remote = os.path.join(tempfile.mkdtemp(), "origin.git")
        repo.git.init("--bare", remote)
        repo.git.remote("add", "origin", remote)
        repo.git.push("--set-upstream", "origin", "main")

        return remote

    # The branch header.

    def test_clean_working_tree(self, repo, bin):
        """Test that only the branch header is shown when there are no changes."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "## main\n"
        assert result.stderr == ""

    def test_unborn_branch(self, repo, bin):
        """Test that the state is shown in a repository with no commits."""

        # Arrange.
        repo.write("file1.txt", "Initial content")
        repo.git.add("file1.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "## No commits yet on main\nA  file1.txt\n"
        assert result.stderr == ""

    def test_detached_head(self, repo, bin):
        """Test that a detached HEAD is shown in the header."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.switch("--detach", "HEAD")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "## HEAD (no branch)\n"

    def test_upstream_in_sync(self, repo, bin):
        """Test that the tracked upstream branch is shown in the header."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._clone(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "## main...origin/main\n"

    def test_upstream_ahead(self, repo, bin):
        """Test that unpushed commits are counted in the header."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._clone(repo)
        self._commit(repo, "file2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "## main...origin/main [ahead 1]\n"

    def test_upstream_ahead_and_behind(self, repo, bin):
        """Test that a branch that has diverged from its upstream is shown."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._commit(repo, "file2.txt")
        self._clone(repo)
        repo.git.reset("--hard", "HEAD~1")
        self._commit(repo, "file3.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "## main...origin/main [ahead 1, behind 1]\n"

    # The changed files.

    def test_changed_files(self, repo, bin):
        """Test that staged, unstaged, and untracked changes are listed."""

        # Arrange.
        self._commit(repo, "deleted.txt")
        self._commit(repo, "modified.txt")
        self._commit(repo, "staged.txt")
        self._commit(repo, "both.txt")
        repo.remove("deleted.txt")
        repo.write("modified.txt", "Unstaged change")
        repo.write("staged.txt", "Staged change")
        repo.git.add("staged.txt")
        repo.write("both.txt", "Staged change")
        repo.git.add("both.txt")
        repo.write("both.txt", "Unstaged change")
        repo.write("added.txt", "New file")
        repo.git.add("added.txt")
        repo.write("untracked.txt", "Untracked file")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "## main\n"
            "A  added.txt\n"
            "MM both.txt\n"
            " D deleted.txt\n"
            " M modified.txt\n"
            "M  staged.txt\n"
            "?? untracked.txt\n"
        )
        assert result.stderr == ""

    def test_ignored_files_not_listed(self, repo, bin):
        """Test that ignored files are not listed."""

        # Arrange.
        self._commit(repo, ".gitignore", "*.log\n")
        repo.write("debug.log", "Ignored file")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "## main\n"

    def test_run_from_subdirectory(self, repo, bin):
        """Check that paths inside and outside the subdirectory are relative to it."""

        # Arrange.
        self._commit(repo, "file1.txt")
        subdir = repo.mkdir("subdir")
        self._commit(repo, "subdir/file2.txt")
        repo.write("subdir/file3.txt", "Untracked file")
        repo.write("file1.txt", "Unstaged change")

        # Act.
        result = repo.run(bin, cwd=subdir)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "## main\n M ../file1.txt\n?? file3.txt\n"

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
        self._commit(repo, "file1.txt")
        remote = self._clone(repo)

        # Act.
        result = repo.run(bin, cwd=remote)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Not inside a Git working tree.\n"
            "Run 'git state' from inside a working tree, not a bare repository"
            " or a .git directory.\n"
        )

    def test_reject_git_directory(self, repo, bin):
        """Test that the command fails inside the .git directory."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin, cwd=repo.path(".git"))

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert "error: Not inside a Git working tree." in result.stderr

    # Argument validation.

    def test_reject_single_argument(self, repo, bin):
        """Test that an argument is rejected, without showing the state."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin, "--short")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Unexpected argument '--short'.\n"
            "git-state accepts no arguments other than --no-color.\n"
        )

    def test_reject_multiple_arguments(self, repo, bin):
        """Test that only the first of multiple arguments is reported."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin, "arg1", "arg2")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Unexpected argument 'arg1'.\n"
            "git-state accepts no arguments other than --no-color.\n"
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

    def test_no_color_when_piped(self, repo, bin):
        """Test that piped output is not colored, whatever the Git configuration."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.write("file1.txt", "Unstaged change")
        repo.git.config("--local", "color.ui", "always")
        repo.git.config("--local", "color.status", "always")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "## main\n M file1.txt\n"

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR colors the output, whatever the Git configuration."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.write("file1.txt", "Unstaged change")
        repo.git.config("--local", "color.ui", "never")
        repo.git.config("--local", "color.status", "never")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert ESC in result.stdout
        assert "file1.txt" in result.stdout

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
        """Test that --no-color disables color, even when FORCE_COLOR is set."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.write("file1.txt", "Unstaged change")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "--no-color", env=env)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "## main\n M file1.txt\n"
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
            "Run 'git state' from inside a working tree, not a bare repository"
            " or a .git directory.\n"
        )

    def test_repeated_no_color_flag(self, repo, bin):
        """Test that --no-color may be given more than once."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin, "--no-color", "--no-color")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "## main\n"

    def test_no_color_variables(self, repo, bin):
        """Test that NO_COLOR and GITEX_NO_COLOR disable color, even with FORCE_COLOR."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.write("file1.txt", "Unstaged change")

        for name in ("NO_COLOR", "GITEX_NO_COLOR"):
            env = {**os.environ, "FORCE_COLOR": "1", name: "1"}

            # Act.
            result = repo.run(bin, env=env)

            # Assert.
            assert result.returncode == 0
            assert result.stdout == "## main\n M file1.txt\n"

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
                "git-state accepts no arguments other than --no-color.\n"
            )
