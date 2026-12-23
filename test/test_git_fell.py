"""
Test suite for the git-fell command.
"""

import os
import tempfile

from git import Repo as GitRepo


class TestGitFell:
    """Test cases for the git-fell command."""

    def _commit(self, repo, filename):
        """Commit a new file on the checked-out branch."""

        repo.write(filename, f"Content of {filename}")
        repo.git.add(filename)
        repo.git.commit("-m", f"add {filename}")

    def _initial_commit(self, repo):
        """Create an initial commit on main."""

        self._commit(repo, "file1.txt")

    def _unmerged_branch(self, repo, branch):
        """Create a branch with a commit that is not merged anywhere."""

        current = repo.git.branch("--show-current")
        repo.git.switch("-c", branch)
        self._commit(repo, f"{branch.replace('/', '-')}.txt")
        repo.git.switch(current)

    def _merged_branch(self, repo, branch, into="main"):
        """Create a branch with a commit, and merge it into another branch."""

        self._unmerged_branch(repo, branch)
        current = repo.git.branch("--show-current")
        repo.git.switch(into)
        repo.git.merge("--no-ff", "--quiet", "-m", f"merge {branch}", branch)
        repo.git.switch(current)

    def _add_origin(self, repo):
        """Add a bare `origin` remote, and return its path."""

        remote_dir = tempfile.mkdtemp()
        GitRepo.init(remote_dir, bare=True)
        repo.git.remote("add", "origin", remote_dir)
        return remote_dir

    def _branches(self, repo):
        """List the names of the local branches."""

        return repo.git.for_each_ref(
            "--format=%(refname:lstrip=2)", "refs/heads/"
        ).split("\n")

    # Deleting merged branches.

    def test_delete_merged_branches(self, repo, bin):
        """Test that merged branches are deleted, and unmerged branches are kept."""

        # Arrange.
        self._initial_commit(repo)
        self._merged_branch(repo, "feature/a")
        self._merged_branch(repo, "feature/b")
        self._unmerged_branch(repo, "spike")
        tip_a = repo.git.rev_parse("--short", "feature/a")
        tip_b = repo.git.rev_parse("--short", "feature/b")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            f"success: Deleted branch 'feature/a' (was {tip_a}).\n"
            f"success: Deleted branch 'feature/b' (was {tip_b}).\n"
        )
        assert result.stderr == ""
        assert self._branches(repo) == ["main", "spike"]

    def test_delete_branch_without_own_commits(self, repo, bin):
        """Test that a branch with no commits of its own counts as merged."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "success: Deleted branch 'feature'" in result.stdout
        assert "feature" not in self._branches(repo)

    def test_nothing_to_delete(self, repo, bin):
        """Test that the command succeeds when no branches are merged."""

        # Arrange.
        self._initial_commit(repo)
        self._unmerged_branch(repo, "spike")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "No branches to delete. None are merged into 'main'.\n"
        assert self._branches(repo) == ["main", "spike"]

    def test_delete_from_subdirectory(self, repo, bin):
        """Test that merged branches can be deleted from a subdirectory."""

        # Arrange.
        self._initial_commit(repo)
        self._merged_branch(repo, "feature")
        repo.mkdir("sub")

        # Act.
        result = repo.run(bin, cwd=repo.path("sub"))

        # Assert.
        assert result.returncode == 0
        assert "feature" not in self._branches(repo)

    def test_upstream_branch_is_kept(self, repo, bin):
        """Test that the upstream branch of a deleted branch is not deleted."""

        # Arrange.
        self._initial_commit(repo)
        self._add_origin(repo)
        self._merged_branch(repo, "feature")
        repo.git.push("--quiet", "--set-upstream", "origin", "feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "feature" not in self._branches(repo)
        assert "refs/heads/feature" in repo.git.ls_remote("origin")

    # Naming the target branch.

    def test_named_target_branch(self, repo, bin):
        """Test that branches merged into a named branch, but not HEAD, are deleted."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("develop")
        self._merged_branch(repo, "feature", into="develop")
        self._unmerged_branch(repo, "spike")

        # Act.
        result = repo.run(bin, "develop")

        # Assert.
        assert result.returncode == 0
        assert "success: Deleted branch 'feature'" in result.stdout
        assert self._branches(repo) == ["develop", "main", "spike"]

    def test_named_target_ignores_default_branch(self, repo, bin):
        """Test that branches merged into the default branch only are kept."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("develop")
        self._merged_branch(repo, "feature")

        # Act.
        result = repo.run(bin, "develop")

        # Assert.
        assert result.returncode == 0
        assert "None are merged into 'develop'." in result.stdout
        assert "feature" in self._branches(repo)

    def test_remote_tracking_target_branch(self, repo, bin):
        """Test that branches merged into a remote-tracking branch are deleted."""

        # Arrange.
        self._initial_commit(repo)
        self._add_origin(repo)
        self._unmerged_branch(repo, "feature")
        repo.git.push("--quiet", "origin", "feature:main")
        repo.git.fetch("--quiet", "origin")

        # Act.
        result = repo.run(bin, "origin/main")

        # Assert.
        assert result.returncode == 0
        assert "success: Deleted branch 'feature'" in result.stdout
        assert self._branches(repo) == ["main"]

    # Finding the default branch.

    def test_default_branch_from_origin_head(self, repo, bin):
        """Test that the default branch is read from origin/HEAD."""

        # Arrange.
        self._initial_commit(repo)
        self._add_origin(repo)
        repo.git.branch("develop")
        repo.git.push("--quiet", "origin", "develop")
        repo.git.remote("set-head", "origin", "develop")
        self._merged_branch(repo, "feature", into="develop")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "success: Deleted branch 'feature'" in result.stdout
        assert self._branches(repo) == ["develop", "main"]

    def test_default_branch_without_local_copy(self, repo, bin):
        """Test that origin/<default> is used if there is no local default branch."""

        # Arrange.
        self._initial_commit(repo)
        self._add_origin(repo)
        self._unmerged_branch(repo, "feature")
        repo.git.push("--quiet", "origin", "feature:trunk")
        repo.git.fetch("--quiet", "origin")
        repo.git.remote("set-head", "origin", "trunk")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "success: Deleted branch 'feature'" in result.stdout
        assert self._branches(repo) == ["main"]

    def test_default_branch_falls_back_on_master(self, repo, bin):
        """Test that master is the default branch if there is no origin/HEAD or main."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("-m", "main", "master")
        self._merged_branch(repo, "feature", into="master")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "success: Deleted branch 'feature'" in result.stdout
        assert self._branches(repo) == ["master"]

    def test_reject_unknown_default_branch(self, repo, bin):
        """Test that the command fails if the default branch cannot be found."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("-m", "main", "trunk")
        repo.git.branch("feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "error: Cannot determine the default branch." in result.stderr
        assert "git remote set-head origin --auto" in result.stderr
        assert "feature" in self._branches(repo)

    # Protected branches.

    def test_mainline_branches_are_kept(self, repo, bin):
        """Test that main, master, and the default branch are never deleted."""

        # Arrange.
        self._initial_commit(repo)
        self._add_origin(repo)
        repo.git.branch("master")
        repo.git.branch("trunk")
        repo.git.push("--quiet", "origin", "trunk")
        repo.git.remote("set-head", "origin", "trunk")
        repo.git.branch("develop")
        self._merged_branch(repo, "feature", into="develop")

        # Act.
        result = repo.run(bin, "develop")

        # Assert.
        assert result.returncode == 0
        assert result.stdout.count("success:") == 1
        assert "success: Deleted branch 'feature'" in result.stdout
        assert self._branches(repo) == ["develop", "main", "master", "trunk"]

    def test_local_copy_of_remote_target_is_kept(self, repo, bin):
        """Test that targeting origin/develop protects the local develop branch."""

        # Arrange.
        self._initial_commit(repo)
        self._add_origin(repo)
        repo.git.branch("develop")
        repo.git.push("--quiet", "origin", "develop")
        self._merged_branch(repo, "feature", into="develop")
        repo.git.push("--quiet", "origin", "develop")

        # Act.
        result = repo.run(bin, "origin/develop")

        # Assert.
        assert result.returncode == 0
        assert "success: Deleted branch 'feature'" in result.stdout
        assert self._branches(repo) == ["develop", "main"]
        assert repo.git.rev_parse("develop") == repo.git.rev_parse("origin/develop")

    def test_checked_out_branches_are_kept(self, repo, bin):
        """Test that branches checked out in any worktree are not deleted."""

        # Arrange.
        self._initial_commit(repo)
        self._merged_branch(repo, "in-worktree")
        self._merged_branch(repo, "current")
        self._merged_branch(repo, "feature")
        repo.git.worktree("add", os.path.join(tempfile.mkdtemp(), "wt"), "in-worktree")
        repo.git.switch("current")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout.count("success:") == 1
        assert "success: Deleted branch 'feature'" in result.stdout
        assert self._branches(repo) == ["current", "in-worktree", "main"]

    # Error paths.

    def test_reject_missing_branch(self, repo, bin):
        """Test that a target branch that does not exist is rejected."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("feature")

        # Act.
        result = repo.run(bin, "nope")

        # Assert.
        assert result.returncode == 1
        assert "error: Branch 'nope' does not exist." in result.stderr
        assert "git branch --all" in result.stderr
        assert "feature" in self._branches(repo)

    def test_reject_outside_repository(self, repo, bin):
        """Test that the command fails outside a Git repository."""

        # Arrange.
        outside = tempfile.mkdtemp()
        env = {**os.environ, "GIT_CEILING_DIRECTORIES": os.path.dirname(outside)}

        # Act.
        result = repo.run(bin, cwd=outside, env=env)

        # Assert.
        assert result.returncode == 1
        assert "error: Not inside a Git repository." in result.stderr

    # Argument validation.

    def test_reject_multiple_arguments(self, repo, bin):
        """Test that multiple positional arguments are rejected."""

        # Arrange.
        self._initial_commit(repo)
        self._merged_branch(repo, "feature")

        # Act.
        result = repo.run(bin, "main", "develop")

        # Assert.
        assert result.returncode == 1
        assert "error: Unexpected argument 'develop'." in result.stderr
        assert "git fell --help" in result.stderr
        assert "feature" in self._branches(repo)

    def test_reject_empty_branch_argument(self, repo, bin):
        """Test that an empty branch name is rejected, rather than using the default."""

        # Arrange.
        self._initial_commit(repo)
        self._merged_branch(repo, "feature")

        # Act.
        result = repo.run(bin, "")

        # Assert.
        assert result.returncode == 1
        assert "error: Branch name cannot be empty." in result.stderr
        assert "feature" in self._branches(repo)

    def test_reject_unknown_option(self, repo, bin):
        """Test that unknown options are rejected, in any position."""

        # Arrange.
        self._initial_commit(repo)
        self._merged_branch(repo, "feature")

        for args in (["--bogus"], ["main", "--bogus"], ["--bogus", "main"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert "error: Unknown option '--bogus'." in result.stderr
            assert "git fell --help" in result.stderr

        assert "feature" in self._branches(repo)

    def test_help(self, repo, bin):
        """Test that --help prints usage instructions."""

        for flag in ("--help", "-h"):
            # Act.
            result = repo.run(bin, flag)

            # Assert.
            assert result.returncode == 0
            assert "Usage: git fell [<branch>] [--no-color]" in result.stdout
            assert "--no-color  Disable colored output." in result.stdout

    def test_help_beats_usage_errors(self, repo, bin):
        """Test that --help beats usage errors, in any position."""

        for args in (["--bogus", "--help"], ["-h", "--bogus"], ["b1", "b2", "-h"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git fell" in result.stdout

    def test_help_deletes_nothing(self, repo, bin):
        """Test that --help does not delete any branches."""

        # Arrange.
        self._initial_commit(repo)
        self._merged_branch(repo, "feature")

        # Act.
        result = repo.run(bin, "main", "--help")

        # Assert.
        assert result.returncode == 0
        assert "feature" in self._branches(repo)

    # Color.

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR enables color when output is not a TTY."""

        # Arrange.
        self._initial_commit(repo)
        self._merged_branch(repo, "feature")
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

        cases = (["main", "--no-color"], ["--no-color", "main"], ["--no-color"])
        for index, args in enumerate(cases):
            self._merged_branch(repo, f"feature{index}")

            # Act.
            result = repo.run(bin, *args, env=env)

            # Assert.
            assert result.returncode == 0
            assert f"success: Deleted branch 'feature{index}'" in result.stdout
            assert "\033[" not in result.stdout

    def test_no_color_flag_after_usage_error(self, repo, bin):
        """Test that --no-color applies to an error from an earlier option."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "--bogus", "--no-color", env=env)

        # Assert.
        assert result.returncode == 1
        assert "error: Unknown option '--bogus'." in result.stderr
        assert "\033[" not in result.stderr
