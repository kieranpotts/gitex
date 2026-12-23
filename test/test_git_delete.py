"""
Test suite for git-delete command.
"""

import os

import pytest
from git import Repo as GitRepo


class TestGitDelete:
    """Test cases for the git-delete command."""

    def _commit(self, repo, filename, date="2026-01-01T00:00:00"):
        """Commit a new file, with a fixed commit date to control sort order."""

        repo.write(filename, f"Content of {filename}")
        repo.git.add(filename)
        repo.git.commit(
            "-m",
            f"add {filename}",
            env={"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date},
        )

    def _initial_commit(self, repo):
        """Create an initial commit on main."""

        self._commit(repo, "file1.txt")

    def _unmerged_branch(self, repo, branch, date="2026-01-02T00:00:00"):
        """Create a branch with a commit that is not merged into main."""

        repo.git.switch("-c", branch)
        self._commit(repo, f"{branch}.txt", date)
        repo.git.switch("main")

    def _branches(self, repo):
        """List the names of the local branches."""

        return repo.git.for_each_ref(
            "--format=%(refname:lstrip=2)", "refs/heads/"
        ).split("\n")

    # Deleting a named branch.

    def test_delete_merged_branch(self, repo, bin):
        """Test that a merged branch is deleted without a prompt."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("feature")
        tip = repo.git.rev_parse("--short", "feature")

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 0
        assert f"success: Deleted branch 'feature' (was {tip})." in result.stdout
        assert "Force-delete" not in result.stdout
        assert "feature" not in self._branches(repo)

    def test_delete_branch_merged_into_upstream(self, repo, bin, tmp_path):
        """Test that a branch merged into its upstream is deleted, but not the upstream."""

        # Arrange.
        self._initial_commit(repo)
        remote_dir = str(tmp_path / "origin.git")
        GitRepo.init(remote_dir, bare=True)
        repo.git.remote("add", "origin", remote_dir)
        self._unmerged_branch(repo, "feature")
        repo.git.push("--quiet", "--set-upstream", "origin", "feature")

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 0
        assert "success: Deleted branch 'feature'" in result.stdout
        assert "feature" not in self._branches(repo)
        assert "refs/heads/feature" in repo.git.ls_remote("origin")

    def test_unmerged_branch_declined(self, repo, bin):
        """Test that declining the force-delete prompt keeps the branch."""

        # Arrange.
        self._initial_commit(repo)
        self._unmerged_branch(repo, "feature")

        # Act.
        result = repo.run(bin, "feature", input="n\n")

        # Assert.
        assert result.returncode == 1
        assert "warning: Branch 'feature' is not fully merged." in result.stderr
        assert "Force-delete branch 'feature'? [y/N]" in result.stdout
        assert "Aborted. Nothing was changed." in result.stdout
        assert "feature" in self._branches(repo)

    def test_unmerged_branch_without_input(self, repo, bin):
        """Test that the force-delete prompt aborts when stdin is closed."""

        # Arrange.
        self._initial_commit(repo)
        self._unmerged_branch(repo, "feature")

        # Act.
        result = repo.run(bin, "feature", input="")

        # Assert.
        assert result.returncode == 1
        assert "Aborted. Nothing was changed." in result.stdout
        assert "feature" in self._branches(repo)

    @pytest.mark.parametrize("answer", ["y", "Y", "yes", "Yes", "YES"])
    def test_unmerged_branch_confirmed(self, repo, bin, answer):
        """Test that confirming the force-delete prompt deletes the branch."""

        # Arrange.
        self._initial_commit(repo)
        self._unmerged_branch(repo, "feature")
        tip = repo.git.rev_parse("--short", "feature")

        # Act.
        result = repo.run(bin, "feature", input=f"{answer}\n")

        # Assert.
        assert result.returncode == 0
        assert f"success: Deleted branch 'feature' (was {tip})." in result.stdout
        assert f"To restore it, run 'git branch feature {tip}'." in result.stderr
        assert "feature" not in self._branches(repo)

    def test_delete_from_subdirectory(self, repo, bin):
        """Test that a branch can be deleted from a subdirectory."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("feature")
        repo.mkdir("sub")

        # Act.
        result = repo.run(bin, "feature", cwd=repo.path("sub"))

        # Assert.
        assert result.returncode == 0
        assert "feature" not in self._branches(repo)

    # Picking a branch from the list.

    def test_pick_branch_from_list(self, repo, bin):
        """Test that a branch picked from the list is deleted."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("feature")

        # Act.
        result = repo.run(bin, input="1\n")

        # Assert.
        assert result.returncode == 0
        assert "  1) feature" in result.stdout
        assert "Number of the branch to delete:" in result.stdout
        assert "success: Deleted branch 'feature'" in result.stdout
        assert "feature" not in self._branches(repo)

    def test_pick_unmerged_branch_from_list(self, repo, bin):
        """Test that the force-delete prompt follows the list for an unmerged branch."""

        # Arrange.
        self._initial_commit(repo)
        self._unmerged_branch(repo, "feature")

        # Act.
        result = repo.run(bin, input="1\ny\n")

        # Assert.
        assert result.returncode == 0
        assert "Force-delete branch 'feature'? [y/N]" in result.stdout
        assert "feature" not in self._branches(repo)

    def test_list_is_most_recent_first(self, repo, bin):
        """Test that the list puts the most recently committed branch first."""

        # Arrange.
        self._initial_commit(repo)
        self._unmerged_branch(repo, "older", "2026-02-01T00:00:00")
        self._unmerged_branch(repo, "newer", "2026-03-01T00:00:00")

        # Act.
        result = repo.run(bin, input="2\nn\n")

        # Assert.
        assert "  1) newer\n  2) older\n" in result.stdout
        assert "Force-delete branch 'older'?" in result.stdout

    def test_list_leaves_out_protected_branches(self, repo, bin, tmp_path):
        """Test that the list leaves out main, master, and checked-out branches."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("master")
        repo.git.branch("feature")
        repo.git.branch("in-worktree")
        repo.git.worktree("add", str(tmp_path / "wt"), "in-worktree")
        repo.git.switch("-c", "current")

        # Act.
        result = repo.run(bin, input="\n")

        # Assert.
        assert "  1) feature\n" in result.stdout
        assert "  2)" not in result.stdout

    def test_pick_with_leading_zeros(self, repo, bin):
        """Test that a number with leading zeros picks the matching branch."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("feature")

        # Act.
        result = repo.run(bin, input="001\n")

        # Assert.
        assert result.returncode == 0
        assert "feature" not in self._branches(repo)

    def test_reject_invalid_choices(self, repo, bin):
        """Test that a choice that is not a number from the list is rejected."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("feature")

        for choice in ("x", "1x", "-1", "0", "2", "99999999999999999999999"):
            # Act.
            result = repo.run(bin, input=f"{choice}\n")

            # Assert.
            assert result.returncode == 1
            assert f"error: '{choice}' is not a number from the list." in result.stderr

        assert "feature" in self._branches(repo)

    def test_reject_empty_choice(self, repo, bin):
        """Test that an empty choice is rejected."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("feature")

        for stdin in ("\n", ""):
            # Act.
            result = repo.run(bin, input=stdin)

            # Assert.
            assert result.returncode == 1
            assert "error: No branch selected." in result.stderr

        assert "feature" in self._branches(repo)

    def test_no_branches_to_list(self, repo, bin):
        """Test that the command fails when there are no branches to list."""

        # Arrange.
        self._initial_commit(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "error: There are no branches to delete." in result.stderr
        assert "Number of the branch to delete:" not in result.stdout

    # Error paths.

    def test_reject_current_branch(self, repo, bin):
        """Test that the checked-out branch cannot be deleted."""

        # Arrange.
        self._initial_commit(repo)

        # Act.
        result = repo.run(bin, "main")

        # Assert.
        assert result.returncode == 1
        assert "error: Branch 'main' is checked out at " in result.stderr
        assert "main" in self._branches(repo)

    def test_reject_branch_checked_out_in_worktree(self, repo, bin, tmp_path):
        """Test that a branch checked out in another worktree cannot be deleted."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("feature")
        worktree = str(tmp_path / "wt")
        repo.git.worktree("add", worktree, "feature")

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 1
        assert "error: Branch 'feature' is checked out at '" in result.stderr
        assert "Switch that worktree to another branch first." in result.stderr
        assert "feature" in self._branches(repo)

    def test_reject_missing_branch(self, repo, bin):
        """Test that a branch that does not exist is rejected."""

        # Arrange.
        self._initial_commit(repo)

        # Act.
        result = repo.run(bin, "nope")

        # Assert.
        assert result.returncode == 1
        assert "error: Branch 'nope' does not exist." in result.stderr

    def test_reject_remote_tracking_branch(self, repo, bin):
        """Test that a remote-tracking branch is not deleted."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.update_ref("refs/remotes/origin/feature", "HEAD")

        # Act.
        result = repo.run(bin, "origin/feature")

        # Assert.
        assert result.returncode == 1
        assert "error: Branch 'origin/feature' does not exist." in result.stderr
        assert repo.git.rev_parse("--verify", "refs/remotes/origin/feature") != ""

    def test_reject_outside_repository(self, repo, bin, tmp_path):
        """Test that the command fails outside a Git repository."""

        # Arrange.
        outside = str(tmp_path)
        env = {**os.environ, "GIT_CEILING_DIRECTORIES": os.path.dirname(outside)}

        # Act.
        result = repo.run(bin, "feature", cwd=outside, env=env)

        # Assert.
        assert result.returncode == 1
        assert "error: Not inside a Git repository." in result.stderr

    # Argument validation.

    def test_reject_multiple_arguments(self, repo, bin):
        """Test that multiple positional arguments are rejected."""

        # Act.
        result = repo.run(bin, "branch1", "branch2")

        # Assert.
        assert result.returncode == 1
        assert "Unexpected argument 'branch2'." in result.stderr
        assert "git delete --help" in result.stderr

    def test_reject_empty_branch_argument(self, repo, bin):
        """Test that an empty branch name is rejected, rather than prompting."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("feature")

        # Act.
        result = repo.run(bin, "", input="1\n")

        # Assert.
        assert result.returncode == 1
        assert "error: Branch name cannot be empty." in result.stderr
        assert "Number of the branch to delete:" not in result.stdout
        assert "feature" in self._branches(repo)

    def test_empty_argument_does_not_shift_branch(self, repo, bin):
        """Test that an empty first argument is not skipped over."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("feature")

        # Act.
        result = repo.run(bin, "", "feature")

        # Assert.
        assert result.returncode == 1
        assert "error: Unexpected argument 'feature'." in result.stderr
        assert "feature" in self._branches(repo)

    def test_reject_unknown_option(self, repo, bin):
        """Test that unknown options are rejected, in any position."""

        for args in (["--bogus"], ["feature", "--bogus"], ["--bogus", "feature"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert "Unknown option '--bogus'." in result.stderr
            assert "git delete --help" in result.stderr

    def test_usage_error_changes_nothing(self, repo, bin):
        """Test that a usage error stops the command before it deletes anything."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("feature")

        # Act.
        result = repo.run(bin, "feature", "--bogus")

        # Assert.
        assert result.returncode == 1
        assert "feature" in self._branches(repo)

    def test_help(self, repo, bin):
        """Test that --help prints usage instructions."""

        for flag in ("--help", "-h"):
            # Act.
            result = repo.run(bin, flag)

            # Assert.
            assert result.returncode == 0
            assert "Usage: git delete [<branch>] [--no-color]" in result.stdout
            assert "--no-color  Disable colored output." in result.stdout

    def test_help_beats_usage_errors(self, repo, bin):
        """Test that --help beats usage errors, in any position."""

        for args in (["--bogus", "--help"], ["-h", "--bogus"], ["b1", "b2", "-h"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git delete" in result.stdout

    def test_help_deletes_nothing(self, repo, bin):
        """Test that --help with a branch name does not delete the branch."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("feature")

        # Act.
        result = repo.run(bin, "feature", "--help")

        # Assert.
        assert result.returncode == 0
        assert "feature" in self._branches(repo)

    # Color.

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR enables color when output is not a TTY."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("feature")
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
        self._unmerged_branch(repo, "feature")
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in (["feature", "--no-color"], ["--no-color", "feature"]):
            # Act.
            result = repo.run(bin, *args, input="n\n", env=env)

            # Assert.
            assert result.returncode == 1
            assert "warning: Branch 'feature' is not fully merged." in result.stderr
            assert "\033[" not in result.stdout
            assert "\033[" not in result.stderr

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

    def test_no_color_variable(self, repo, bin):
        """Test that NO_COLOR disables color, even when FORCE_COLOR is set."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("feature")
        env = {**os.environ, "FORCE_COLOR": "1", "NO_COLOR": "1"}

        # Act.
        result = repo.run(bin, "feature", env=env)

        # Assert.
        assert result.returncode == 0
        assert "success: Deleted branch 'feature'" in result.stdout
        assert "\033[" not in result.stdout
        assert "\033[" not in result.stderr
