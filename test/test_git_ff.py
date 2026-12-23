"""
Test suite for the git-ff command.
"""

import os
import tempfile

import pytest
from git import Repo as GitRepo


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


class TestGitFf:
    """Test cases for the git-ff command."""

    def _commit(self, repo, filename, content=None):
        """Commit a file on the checked-out branch."""

        repo.write(filename, content or f"Content of {filename}")
        repo.git.add(filename)
        repo.git.commit("-m", f"add {filename}")

    def _initial_commit(self, repo):
        """Create an initial commit on main."""

        self._commit(repo, "file1.txt")

    def _branch_ahead(self, repo, branch, count=1, start="main"):
        """Create a branch with new commits on top of another branch."""

        current = repo.git.branch("--show-current")
        repo.git.switch("-c", branch, start)
        for index in range(count):
            self._commit(repo, f"{branch.replace('/', '-')}-{index}.txt")
        repo.git.switch(current)

    def _add_origin(self, repo):
        """Add a bare `origin` remote, and return its path."""

        remote_dir = tempfile.mkdtemp()
        GitRepo.init(remote_dir, bare=True)
        repo.git.remote("add", "origin", remote_dir)
        return remote_dir

    def _tip(self, repo, ref="HEAD"):
        """Get the full hash of the commit that a ref points to."""

        return repo.git.rev_parse(f"{ref}^{{commit}}")

    def _short(self, repo, ref="HEAD"):
        """Get the short hash of the commit that a ref points to."""

        return repo.git.rev_parse("--short", f"{ref}^{{commit}}")

    def _commit_count(self, repo):
        """Count the commits on the current branch."""

        return int(repo.git.rev_list("--count", "HEAD"))

    # Fast-forwarding to a named branch.

    def test_fast_forward_to_branch(self, repo, bin):
        """Test that the current branch is fast-forwarded to the named branch."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature", count=2)
        old_tip = self._short(repo)
        new_tip = self._short(repo, "feature")

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 0
        assert (
            f"success: Fast-forwarded branch 'main' to 'feature' "
            f"({old_tip}..{new_tip}, 2 commits)." in result.stdout
        )
        assert self._tip(repo) == self._tip(repo, "feature")
        assert repo.git.branch("--show-current") == "main"
        assert repo.exists("feature-1.txt")

    def test_no_merge_commit(self, repo, bin):
        """Test that no merge commit is made, even if merge.ff is false."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")
        repo.git.config("--local", "merge.ff", "false")

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 0
        assert ", 1 commit)." in result.stdout
        assert self._tip(repo) == self._tip(repo, "feature")
        assert self._commit_count(repo) == 2

    def test_fast_forward_to_remote_tracking_branch(self, repo, bin):
        """Test that a remote-tracking branch can be the target."""

        # Arrange.
        self._initial_commit(repo)
        self._add_origin(repo)
        self._branch_ahead(repo, "feature")
        repo.git.push("--quiet", "origin", "feature:main")
        repo.git.fetch("--quiet", "origin")
        repo.git.branch("-D", "feature")

        # Act.
        result = repo.run(bin, "origin/main")

        # Assert.
        assert result.returncode == 0
        assert "Fast-forwarded branch 'main' to 'origin/main'" in result.stdout
        assert self._tip(repo) == self._tip(repo, "origin/main")

    def test_local_branch_preferred_over_remote(self, repo, bin):
        """Test that a local branch is used over a remote-tracking namesake."""

        # Arrange.
        self._initial_commit(repo)
        self._add_origin(repo)
        self._branch_ahead(repo, "remote-side")
        repo.git.push("--quiet", "origin", "remote-side:x")
        repo.git.fetch("--quiet", "origin")
        self._branch_ahead(repo, "origin/x")

        # Act.
        result = repo.run(bin, "origin/x")

        # Assert.
        assert result.returncode == 0
        assert self._tip(repo) == self._tip(repo, "refs/heads/origin/x")

    def test_branch_shadowed_by_tag(self, repo, bin):
        """Test that the branch is used, not a tag with the same name."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")
        repo.git.tag("feature", "main")

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 0
        assert self._tip(repo) == self._tip(repo, "refs/heads/feature")

    def test_working_changes_are_kept(self, repo, bin):
        """Test that staged and working changes the merge does not touch are kept."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")
        repo.write("file1.txt", "Working change")
        repo.write("staged.txt", "Staged file")
        repo.git.add("staged.txt")

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 0
        assert self._tip(repo) == self._tip(repo, "feature")
        assert repo.read("file1.txt") == "Working change"
        assert "A  staged.txt" in repo.git.status("--porcelain")

    def test_run_from_subdirectory(self, repo, bin):
        """Test that the command works from a subdirectory."""

        # Arrange.
        self._initial_commit(repo)
        repo.mkdir("sub")
        self._commit(repo, "sub/file.txt")
        self._branch_ahead(repo, "feature")

        # Act.
        result = repo.run(bin, "feature", cwd=repo.path("sub"))

        # Assert.
        assert result.returncode == 0
        assert self._tip(repo) == self._tip(repo, "feature")

    # Fast-forwarding to the default branch.

    def test_default_branch_from_origin_head(self, repo, bin):
        """Test that the default branch is read from origin/HEAD."""

        # Arrange.
        self._initial_commit(repo)
        self._add_origin(repo)
        self._branch_ahead(repo, "develop")
        repo.git.push("--quiet", "origin", "develop")
        repo.git.remote("set-head", "origin", "develop")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "Fast-forwarded branch 'main' to 'develop'" in result.stdout
        assert self._tip(repo) == self._tip(repo, "develop")

    def test_default_branch_without_local_copy(self, repo, bin):
        """Test that origin/<default> is used if there is no local default branch."""

        # Arrange.
        self._initial_commit(repo)
        self._add_origin(repo)
        self._branch_ahead(repo, "feature")
        repo.git.push("--quiet", "origin", "feature:trunk")
        repo.git.fetch("--quiet", "origin")
        repo.git.remote("set-head", "origin", "trunk")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "Fast-forwarded branch 'main' to 'origin/trunk'" in result.stdout
        assert self._tip(repo) == self._tip(repo, "origin/trunk")

    def test_default_branch_falls_back_on_main(self, repo, bin):
        """Test that main is the default branch if there is no origin/HEAD."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.switch("-c", "feature")
        repo.git.switch("main")
        self._commit(repo, "file2.txt")
        repo.git.switch("feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "Fast-forwarded branch 'feature' to 'main'" in result.stdout
        assert self._tip(repo) == self._tip(repo, "main")

    def test_default_branch_falls_back_on_master(self, repo, bin):
        """Test that master is the default branch if there is no origin/HEAD or main."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("-m", "main", "feature")
        self._branch_ahead(repo, "master", start="feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "Fast-forwarded branch 'feature' to 'master'" in result.stdout
        assert self._tip(repo) == self._tip(repo, "master")

    def test_reject_unknown_default_branch(self, repo, bin):
        """Test that the command fails if the default branch cannot be determined."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("-m", "main", "feature")
        tip = self._tip(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "error: Cannot determine the default branch." in result.stderr
        assert "git remote set-head origin --auto" in result.stderr
        assert self._tip(repo) == tip

    # Nothing to fast-forward.

    def test_already_up_to_date(self, repo, bin):
        """Test that nothing happens if the branches point to the same commit."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("feature")
        tip = self._tip(repo)

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 0
        assert (
            "Nothing to fast-forward. Branch 'main' already contains 'feature'."
            in result.stdout
        )
        assert result.stderr == ""
        assert self._tip(repo) == tip

    def test_current_branch_ahead(self, repo, bin):
        """Test that nothing happens if the target is behind the current branch."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("feature")
        self._commit(repo, "file2.txt")
        tip = self._tip(repo)

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 0
        assert "Nothing to fast-forward." in result.stdout
        assert self._tip(repo) == tip
        assert self._tip(repo, "feature") != tip

    def test_default_branch_is_current_branch(self, repo, bin):
        """Test that nothing happens when run on the default branch itself."""

        # Arrange.
        self._initial_commit(repo)
        tip = self._tip(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "Branch 'main' already contains 'main'." in result.stdout
        assert self._tip(repo) == tip

    # Error paths.

    def test_reject_diverged_branches(self, repo, bin):
        """Test that diverged branches are refused, rather than merged."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")
        self._commit(repo, "file2.txt")
        tip = self._tip(repo)

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 1
        assert (
            "error: Branch 'main' cannot be fast-forwarded to 'feature'."
            in result.stderr
        )
        assert "Rebase one branch onto the other first." in result.stderr
        assert self._tip(repo) == tip
        assert self._commit_count(repo) == 2
        assert not repo.exists("feature-0.txt")

    def test_reject_overwriting_local_changes(self, repo, bin):
        """Test that working changes the fast-forward would overwrite are kept."""

        # Arrange.
        self._initial_commit(repo)
        current = repo.git.branch("--show-current")
        repo.git.switch("-c", "feature")
        self._commit(repo, "file1.txt", "Changed on feature")
        repo.git.switch(current)
        repo.write("file1.txt", "Local change")
        tip = self._tip(repo)

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 1
        assert "file1.txt" in result.stderr
        assert (
            "error: Failed to fast-forward branch 'main' to 'feature'." in result.stderr
        )
        assert "Nothing was changed." in result.stderr
        assert self._tip(repo) == tip
        assert repo.read("file1.txt") == "Local change"

    def test_reject_overwriting_untracked_file(self, repo, bin):
        """Test that an untracked file the fast-forward would overwrite is kept."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")
        repo.write("feature-0.txt", "Untracked file")
        tip = self._tip(repo)

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 1
        assert "error: Failed to fast-forward" in result.stderr
        assert self._tip(repo) == tip
        assert repo.read("feature-0.txt") == "Untracked file"

    def test_reject_missing_branch(self, repo, bin):
        """Test that a target branch that does not exist is rejected."""

        # Arrange.
        self._initial_commit(repo)

        # Act.
        result = repo.run(bin, "nope")

        # Assert.
        assert result.returncode == 1
        assert "error: Branch 'nope' does not exist." in result.stderr
        assert "git branch --all" in result.stderr

    def test_reject_tag(self, repo, bin):
        """Test that a tag is not accepted as the target branch."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")
        repo.git.tag("v1.0.0", "feature")
        tip = self._tip(repo)

        # Act.
        result = repo.run(bin, "v1.0.0")

        # Assert.
        assert result.returncode == 1
        assert "error: Branch 'v1.0.0' does not exist." in result.stderr
        assert self._tip(repo) == tip

    def test_reject_detached_head(self, repo, bin):
        """Test that the command fails if HEAD is detached."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")
        repo.git.switch("--detach")
        tip = self._tip(repo)

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 1
        assert "error: HEAD is detached" in result.stderr
        assert self._tip(repo) == tip

    def test_reject_no_commits(self, repo, bin):
        """Test that the command fails on a branch with no commits."""

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 1
        assert "error: Branch 'main' has no commits to fast-forward." in result.stderr

    def test_reject_unborn_branch_in_repository_with_commits(self, repo, bin):
        """Test that an unborn orphan branch is not fast-forwarded."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.switch("--orphan", "empty")

        # Act.
        result = repo.run(bin, "main")

        # Assert.
        assert result.returncode == 1
        assert "error: Branch 'empty' has no commits" in result.stderr
        assert repo.git.branch("--show-current") == "empty"

    def test_reject_merge_in_progress(self, repo, bin):
        """Test that the command fails during a merge."""

        # Arrange.
        self._initial_commit(repo)
        current = repo.git.branch("--show-current")
        repo.git.switch("-c", "conflict")
        self._commit(repo, "file1.txt", "Conflict side A")
        repo.git.switch(current)
        self._commit(repo, "file1.txt", "Conflict side B")
        self._branch_ahead(repo, "feature")
        try:
            repo.git.merge("conflict")
        except Exception:
            pass
        tip = self._tip(repo)

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 1
        assert "error: A merge is in progress." in result.stderr
        assert "git merge --abort" in result.stderr
        assert self._tip(repo) == tip

    def test_reject_outside_repository(self, repo, bin):
        """Test that the command fails outside a Git repository."""

        # Arrange.
        outside = tempfile.mkdtemp()
        env = {**os.environ, "GIT_CEILING_DIRECTORIES": os.path.dirname(outside)}

        # Act.
        result = repo.run(bin, "main", cwd=outside, env=env)

        # Assert.
        assert result.returncode == 1
        assert "error: Not inside a Git repository." in result.stderr

    def test_reject_bare_repository(self, repo, bin):
        """Test that the command fails in a bare repository."""

        # Arrange.
        bare_dir = tempfile.mkdtemp()
        GitRepo.init(bare_dir, bare=True)

        # Act.
        result = repo.run(bin, "main", cwd=bare_dir)

        # Assert.
        assert result.returncode == 1
        assert "error: Not inside a Git working tree." in result.stderr

    # Argument validation.

    def test_reject_multiple_arguments(self, repo, bin):
        """Test that multiple positional arguments are rejected."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")
        tip = self._tip(repo)

        # Act.
        result = repo.run(bin, "feature", "develop")

        # Assert.
        assert result.returncode == 1
        assert "error: Unexpected argument 'develop'." in result.stderr
        assert "git ff --help" in result.stderr
        assert self._tip(repo) == tip

    def test_reject_empty_branch_argument(self, repo, bin):
        """Test that an empty branch name is rejected, rather than using the default."""

        # Arrange.
        self._initial_commit(repo)

        # Act.
        result = repo.run(bin, "")

        # Assert.
        assert result.returncode == 1
        assert "error: Branch name cannot be empty." in result.stderr

    def test_reject_unknown_option(self, repo, bin):
        """Test that unknown options are rejected, in any position."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")
        tip = self._tip(repo)

        for args in (["--bogus"], ["feature", "--bogus"], ["--bogus", "feature"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert "error: Unknown option '--bogus'." in result.stderr
            assert "git ff --help" in result.stderr

        assert self._tip(repo) == tip

    def test_help(self, repo, bin):
        """Test that --help prints usage instructions."""

        for flag in ("--help", "-h"):
            # Act.
            result = repo.run(bin, flag)

            # Assert.
            assert result.returncode == 0
            assert "Usage: git ff [<branch>] [--no-color]" in result.stdout
            assert "--no-color  Disable colored output." in result.stdout

    def test_help_beats_usage_errors(self, repo, bin):
        """Test that --help beats usage errors, in any position."""

        for args in (["--bogus", "--help"], ["-h", "--bogus"], ["b1", "b2", "-h"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git ff" in result.stdout

    def test_help_changes_nothing(self, repo, bin):
        """Test that --help does not fast-forward the branch."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")
        tip = self._tip(repo)

        # Act.
        result = repo.run(bin, "feature", "--help")

        # Assert.
        assert result.returncode == 0
        assert self._tip(repo) == tip

    # Color.

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR enables color when output is not a TTY."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "feature", env=env)

        # Assert.
        assert result.returncode == 0
        assert "\033[" in result.stdout

    def test_no_color_flag(self, repo, bin):
        """Test that --no-color disables color, even when FORCE_COLOR is set."""

        # Arrange.
        self._initial_commit(repo)
        env = {**os.environ, "FORCE_COLOR": "1"}

        cases = (["feature0", "--no-color"], ["--no-color", "feature1"])
        for index, args in enumerate(cases):
            self._branch_ahead(repo, f"feature{index}", start="HEAD")

            # Act.
            result = repo.run(bin, *args, env=env)

            # Assert.
            assert result.returncode == 0
            assert (
                f"success: Fast-forwarded branch 'main' to 'feature{index}'"
                in result.stdout
            )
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
