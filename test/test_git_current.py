"""
Test suite for the git-current command.
"""

import os


class TestGitCurrent:
    """Test cases for the git-current command."""

    def _commit(self, repo, filename):
        """Commit a new file on the checked-out branch."""

        repo.write(filename, f"Content of {filename}")
        repo.git.add(filename)
        repo.git.commit("-m", f"add {filename}")

    # Showing the current branch.

    def test_current_branch(self, repo, bin):
        """Test that the name of the checked-out branch is printed."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "main\n"
        assert result.stderr == ""

    def test_switched_branch(self, repo, bin):
        """Test that the branch that was switched to most recently is printed."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.branch("other")
        repo.git.switch("-c", "feature/login")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "feature/login\n"

    def test_branch_with_same_name_as_tag(self, repo, bin):
        """Test that the branch name is printed in full, even if a tag shares it."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.tag("v1")
        repo.git.switch("-c", "v1")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "v1\n"
        assert result.stderr == ""

    def test_unborn_branch(self, repo, bin):
        """Test that the branch is printed in a repository with no commits."""

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "main\n"
        assert result.stderr == ""

    def test_orphan_branch(self, repo, bin):
        """Test that a new orphan branch with no commits is printed."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.switch("--orphan", "fresh")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "fresh\n"

    def test_linked_worktree(self, repo, bin, tmp_path):
        """Test that the branch checked out in the current worktree is printed."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.branch("feature")
        worktree = str(tmp_path / "feature")
        repo.git.worktree("add", worktree, "feature")

        # Act.
        in_worktree = repo.run(bin, cwd=worktree)
        in_main = repo.run(bin)

        # Assert.
        assert in_worktree.returncode == 0
        assert in_worktree.stdout == "feature\n"
        assert in_main.returncode == 0
        assert in_main.stdout == "main\n"

    def test_run_from_subdirectory(self, repo, bin):
        """Test that the branch is printed from a subdirectory of the repository."""

        # Arrange.
        self._commit(repo, "file1.txt")
        subdir = repo.mkdir("subdir")

        # Act.
        result = repo.run(bin, cwd=subdir)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "main\n"

    # Errors.

    def test_detached_head(self, repo, bin):
        """Test that the command fails, printing nothing to stdout, if HEAD is detached."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.switch("--detach", "HEAD")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: HEAD is detached, so no branch is checked out.\n"
            "Run 'git status' to see what is checked out instead.\n"
        )

    def test_reject_outside_repository(self, repo, bin, tmp_path):
        """Test that the command fails outside a Git repository."""

        # Arrange.
        outside = str(tmp_path)
        env = {**os.environ, "GIT_CEILING_DIRECTORIES": os.path.dirname(outside)}

        # Act.
        result = repo.run(bin, cwd=outside, env=env)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert "error: Not inside a Git repository." in result.stderr

    # Argument validation.

    def test_reject_single_argument(self, repo, bin):
        """Test that an argument is rejected."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin, "--help")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert "error: Unexpected argument '--help'." in result.stderr
        assert (
            "git-current accepts no arguments other than --no-color." in result.stderr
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
            "git-current accepts no arguments other than --no-color.\n"
        )

    # Color.

    def test_force_color_does_not_color_branch(self, repo, bin):
        """Test that the branch name is never colored, even with FORCE_COLOR."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.config("--local", "color.ui", "always")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "main\n"

    def test_force_color_colors_error(self, repo, bin):
        """Test that FORCE_COLOR colors the error, even without a TTY."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.switch("--detach", "HEAD")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 1
        assert "\033[" in result.stderr

    def test_no_color_flag(self, repo, bin):
        """Test that --no-color disables color, even when FORCE_COLOR is set."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.switch("--detach", "HEAD")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "--no-color", env=env)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: HEAD is detached, so no branch is checked out.\n"
            "Run 'git status' to see what is checked out instead.\n"
        )

    def test_no_color_flag_on_success(self, repo, bin):
        """Test that --no-color is accepted when a branch is checked out."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin, "--no-color")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "main\n"
        assert result.stderr == ""

    def test_repeated_no_color_flag(self, repo, bin):
        """Test that --no-color may be given more than once."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin, "--no-color", "--no-color")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "main\n"

    def test_no_color_variables(self, repo, bin):
        """Test that NO_COLOR and GITEX_NO_COLOR disable color, even with FORCE_COLOR."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.switch("--detach", "HEAD")

        for name in ("NO_COLOR", "GITEX_NO_COLOR"):
            env = {**os.environ, "FORCE_COLOR": "1", name: "1"}

            # Act.
            result = repo.run(bin, env=env)

            # Assert.
            assert result.returncode == 1
            assert "\033[" not in result.stderr

    def test_no_color_flag_with_unexpected_argument(self, repo, bin):
        """Test that --no-color applies to the error from any argument, in any position."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in (["--no-color", "bogus"], ["bogus", "--no-color"]):
            # Act.
            result = repo.run(bin, *args, env=env)

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                "error: Unexpected argument 'bogus'.\n"
                "git-current accepts no arguments other than --no-color.\n"
            )
