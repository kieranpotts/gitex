"""
Test suite for the git-tracking command.
"""

import os
import tempfile

from git import Repo as GitRepo


class TestGitTracking:
    """Test cases for the git-tracking command."""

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

    def _add_remote(self, repo):
        """Add a bare `origin` remote, and return its path."""

        remote_dir = tempfile.mkdtemp()
        GitRepo.init(remote_dir, bare=True)
        repo.git.remote("add", "origin", remote_dir)
        return remote_dir

    def _lines(self, result):
        """Split the command's output into lines."""

        return result.stdout.splitlines()

    def _columns(self, result):
        """List each line of the output with its marker and date removed."""

        return [line[2:].split("  ", 1)[1].lstrip(" ") for line in self._lines(result)]

    # Listing upstream branches.

    def test_remote_upstream(self, repo, bin):
        """Test that a branch is shown with the remote-tracking branch it tracks."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        self._add_remote(repo)
        repo.git.push("--quiet", "-u", "origin", "main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stderr == ""
        lines = self._lines(result)
        assert len(lines) == 1
        assert lines[0].startswith("* ")
        assert "years" in lines[0]
        assert self._columns(result) == ["main  origin/main"]

    def test_ahead_and_behind(self, repo, bin):
        """Test that a branch that has diverged from its upstream shows by how much."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        repo.git.branch("--track", "feature", "main")
        repo.git.switch("feature")
        self._commit(repo, "feature1.txt", "2022-01-01T12:00:00Z")
        self._commit(repo, "feature2.txt", "2022-01-01T12:00:00Z")
        repo.git.switch("main")
        self._commit(repo, "file2.txt", "2021-01-01T12:00:00Z")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._columns(result) == [
            "feature  main [ahead 2, behind 1]",
            "main",
        ]

    def test_gone_upstream(self, repo, bin):
        """Test that an upstream branch that no longer exists is marked as gone."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        self._add_remote(repo)
        self._branch(repo, "feature", "2021-01-01T12:00:00Z")
        repo.git.push("--quiet", "-u", "origin", "feature")
        repo.git.push("--quiet", "origin", "--delete", "feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._columns(result) == ["feature  origin/feature [gone]", "main"]

    def test_branches_without_upstream(self, repo, bin):
        """Test that a branch that tracks nothing is listed without an upstream."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        self._branch(repo, "feature", "2021-01-01T12:00:00Z")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._columns(result) == ["feature", "main"]
        assert not any(line.endswith(" ") for line in self._lines(result))

    def test_upstream_names_are_aligned(self, repo, bin):
        """Test that the upstream names line up, ignoring branches that track nothing."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        self._add_remote(repo)
        self._branch(repo, "feature/login", "2021-01-01T12:00:00Z")
        self._branch(repo, "a-very-long-branch-name", "2022-01-01T12:00:00Z")
        repo.git.push("--quiet", "-u", "origin", "main", "feature/login")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._columns(result) == [
            "a-very-long-branch-name",
            "feature/login  origin/feature/login",
            "main           origin/main",
        ]
        lines = self._lines(result)
        assert len({line.index(" origin/") for line in lines[1:]}) == 1
        assert lines[0].index(" a-very") == lines[1].index(" feature/login")

    # Listing branches, as for git branches.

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
        assert self._columns(result) == ["zulu", "mike", "alpha", "main"]

    def test_ties_sorted_by_name(self, repo, bin):
        """Test that branches last revised at the same time are sorted by name."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        repo.git.branch("--track", "zulu", "main")
        repo.git.branch("alpha")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._columns(result) == ["alpha", "main", "zulu  main"]

    def test_branches_are_marked(self, repo, bin):
        """Test that the checked-out branch and other worktrees' branches are marked."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        self._branch(repo, "feature", "2021-01-01T12:00:00Z")
        self._branch(repo, "spike", "2019-01-01T12:00:00Z")
        repo.git.branch("--set-upstream-to", "main", "feature")
        worktree = os.path.join(tempfile.mkdtemp(), "feature")
        repo.git.worktree("add", worktree, "feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        lines = self._lines(result)
        assert [line[:2] for line in lines] == ["+ ", "* ", "  "]
        assert self._columns(result) == ["feature  main [ahead 1]", "main", "spike"]

    def test_remote_branches_are_not_listed(self, repo, bin):
        """Test that only local branches are listed, not remote-tracking branches."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        self._add_remote(repo)
        repo.git.push("--quiet", "-u", "origin", "main")
        repo.git.update_ref("refs/remotes/origin/feature", "HEAD")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._columns(result) == ["main  origin/main"]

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
        repo.git.branch("--track", "feature", "main")
        subdir = repo.mkdir("subdir")

        # Act.
        result = repo.run(bin, cwd=subdir)

        # Assert.
        assert result.returncode == 0
        assert self._columns(result) == ["feature  main", "main"]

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
            "git-tracking accepts no arguments other than --no-color." in result.stderr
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
            "git-tracking accepts no arguments other than --no-color.\n"
        )

    # Color.

    def test_no_color_when_piped(self, repo, bin):
        """Test that the output is not colored when it is not a TTY."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.branch("--track", "feature", "main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "\033[" not in result.stdout

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR colors the dates and upstreams, even without a TTY."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.branch("--track", "feature", "main")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert "\033[32m" in result.stdout
        assert "\033[36mmain\033[m" in result.stdout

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
        repo.git.branch("--track", "feature", "main")
        repo.git.config("--local", "color.ui", "always")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "--no-color", env=env)

        # Assert.
        assert result.returncode == 0
        assert self._columns(result) == ["feature  main", "main"]
        assert "\033[" not in result.stdout

    def test_repeated_no_color_flag(self, repo, bin):
        """Test that --no-color may be given more than once."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin, "--no-color", "--no-color")

        # Assert.
        assert result.returncode == 0
        assert self._columns(result) == ["main"]

    def test_no_color_variables(self, repo, bin):
        """Test that NO_COLOR and GITEX_NO_COLOR disable color, even with FORCE_COLOR."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.branch("--track", "feature", "main")

        for name in ("NO_COLOR", "GITEX_NO_COLOR"):
            env = {**os.environ, "FORCE_COLOR": "1", name: "1"}

            # Act.
            result = repo.run(bin, env=env)

            # Assert.
            assert result.returncode == 0
            assert self._columns(result) == ["feature  main", "main"]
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
                "git-tracking accepts no arguments other than --no-color.\n"
            )
