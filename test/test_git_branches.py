"""
Test suite for the git-branches command.
"""

import os
import tempfile


class TestGitBranches:
    """Test cases for the git-branches command."""

    def _commit(self, repo, filename, date=None):
        """Commit a new file on the checked-out branch, optionally at a fixed date."""

        repo.write(filename, f"Content of {filename}")
        repo.git.add(filename)
        env = {"GIT_COMMITTER_DATE": date} if date else {}
        repo.git.commit("-m", f"add {filename}", env=env)

    def _branch(self, repo, branch, date):
        """Create a branch from main with one commit at the given date."""

        repo.git.switch("-c", branch, "main")
        self._commit(repo, f"{branch.replace('/', '-')}.txt", date)
        repo.git.switch("main")

    def _lines(self, result):
        """Split the command's output into lines."""

        return result.stdout.splitlines()

    def _names(self, result):
        """List the branch names in the command's output, in order."""

        return [line.split()[-1] for line in self._lines(result)]

    # Listing branches.

    def test_single_branch(self, repo, bin):
        """Test that the checked-out branch is listed with the date of its last commit."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stderr == ""
        lines = self._lines(result)
        assert len(lines) == 1
        assert lines[0].startswith("* ")
        assert "years" in lines[0]
        assert lines[0].endswith(" ago  main")

    def test_sorted_by_last_commit(self, repo, bin):
        """Test that the most recently revised branches are listed first."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        self._branch(repo, "alpha", "2021-01-01T12:00:00Z")
        self._branch(repo, "zulu", "2023-01-01T12:00:00Z")
        self._branch(repo, "mike", "2022-01-01T12:00:00Z")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._names(result) == ["zulu", "mike", "alpha", "main"]

    def test_sorted_by_committer_date(self, repo, bin):
        """Test that the committer date is used, not the author date."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        repo.git.switch("-c", "rebased")
        repo.write("rebased.txt", "Rebased content")
        repo.git.add("rebased.txt")
        repo.git.commit(
            "-m",
            "add rebased.txt",
            env={
                "GIT_AUTHOR_DATE": "2019-01-01T12:00:00Z",
                "GIT_COMMITTER_DATE": "2021-01-01T12:00:00Z",
            },
        )
        repo.git.switch("main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._names(result) == ["rebased", "main"]

    def test_ties_sorted_by_name(self, repo, bin):
        """Test that branches last revised at the same time are sorted by name."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        repo.git.branch("zulu")
        repo.git.branch("alpha")
        repo.git.branch("mike")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._names(result) == ["alpha", "main", "mike", "zulu"]

    def test_names_are_aligned(self, repo, bin):
        """Test that the branch names line up, whatever the length of the dates."""

        # Arrange.
        self._commit(repo, "file1.txt", "2015-01-01T12:00:00Z")
        self._branch(repo, "recent", None)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        lines = self._lines(result)
        assert len(lines) == 2
        assert len({line.rindex(" ") for line in lines}) == 1
        assert not any(line.endswith(" ") for line in lines)

    def test_current_branch_is_marked(self, repo, bin):
        """Test that only the checked-out branch is marked with an asterisk."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        self._branch(repo, "feature", "2021-01-01T12:00:00Z")
        repo.git.switch("feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        lines = self._lines(result)
        assert lines[0].startswith("* ")
        assert lines[0].endswith("  feature")
        assert lines[1][:2] == "  "
        assert lines[1].endswith("  main")

    def test_detached_head_marks_nothing(self, repo, bin):
        """Test that no branch is marked when HEAD is detached."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        repo.git.switch("--detach")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        lines = self._lines(result)
        assert len(lines) == 1
        assert lines[0][:2] == "  "
        assert lines[0].endswith("  main")

    def test_worktree_branch_is_marked(self, repo, bin):
        """Test that a branch checked out in another worktree is marked with a plus."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        self._branch(repo, "feature", "2021-01-01T12:00:00Z")
        worktree = os.path.join(tempfile.mkdtemp(), "feature")
        repo.git.worktree("add", worktree, "feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        lines = self._lines(result)
        assert lines[0].startswith("+ ")
        assert lines[0].endswith("  feature")
        assert lines[1].startswith("* ")
        assert lines[1].endswith("  main")

    def test_branch_names_are_shown_in_full(self, repo, bin):
        """Test that names with slashes, or shared with a tag, are shown as they are."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        self._branch(repo, "feature/login", "2021-01-01T12:00:00Z")
        repo.git.tag("feature/login", "main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._names(result) == ["feature/login", "main"]

    def test_remote_branches_are_not_listed(self, repo, bin):
        """Test that only local branches are listed, not remote-tracking branches."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        repo.git.update_ref("refs/remotes/origin/feature", "HEAD")
        repo.git.tag("v1.0.0")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._names(result) == ["main"]

    def test_no_branches(self, repo, bin):
        """Test that nothing is listed in a repository with no commits."""

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == ""
        assert result.stderr == ""

    def test_run_from_subdirectory(self, repo, bin):
        """Test that the branches are listed from a subdirectory of the repository."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        repo.git.branch("feature")
        subdir = repo.mkdir("subdir")

        # Act.
        result = repo.run(bin, cwd=subdir)

        # Assert.
        assert result.returncode == 0
        assert self._names(result) == ["feature", "main"]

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
            "git-branches accepts no arguments other than --no-color." in result.stderr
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
            "git-branches accepts no arguments other than --no-color.\n"
        )

    # Color.

    def test_no_color_when_piped(self, repo, bin):
        """Test that the output is not colored when it is not a TTY."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "\033[" not in result.stdout

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR colors the dates, even when output is not a TTY."""

        # Arrange.
        self._commit(repo, "file1.txt")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert "\033[32m" in result.stdout
        assert result.stdout.rstrip("\n").endswith("main")

    def test_force_color_overrides_git_config(self, repo, bin):
        """Test that FORCE_COLOR colors the output, even if Git's color is off."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.config("--local", "color.ui", "never")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert "\033[" in result.stdout

    def test_no_color_flag(self, repo, bin):
        """Test that --no-color disables color, even when FORCE_COLOR is set."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.config("--local", "color.ui", "always")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "--no-color", env=env)

        # Assert.
        assert result.returncode == 0
        assert result.stdout.rstrip("\n").endswith("  main")
        assert "\033[" not in result.stdout

    def test_repeated_no_color_flag(self, repo, bin):
        """Test that --no-color may be given more than once."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin, "--no-color", "--no-color")

        # Assert.
        assert result.returncode == 0
        assert self._names(result) == ["main"]

    def test_no_color_variables(self, repo, bin):
        """Test that NO_COLOR and GITEX_NO_COLOR disable color, even with FORCE_COLOR."""

        # Arrange.
        self._commit(repo, "file1.txt")

        for name in ("NO_COLOR", "GITEX_NO_COLOR"):
            env = {**os.environ, "FORCE_COLOR": "1", name: "1"}

            # Act.
            result = repo.run(bin, env=env)

            # Assert.
            assert result.returncode == 0
            assert self._names(result) == ["main"]
            assert "\033[" not in result.stdout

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
                "git-branches accepts no arguments other than --no-color.\n"
            )
