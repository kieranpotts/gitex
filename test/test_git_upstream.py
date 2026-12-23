"""
Test suite for the git-upstream command.
"""

import os
import tempfile

from git import Repo as GitRepo

GONE_WARNING = (
    "warning: The upstream branch 'origin/feature' no longer exists.\n"
    "Push the branch again, or stop tracking it with 'git branch --unset-upstream'.\n"
)

NO_UPSTREAM_ERROR = (
    "error: Branch 'main' has no upstream branch.\n"
    "Set an upstream branch with 'git branch --set-upstream-to=<remote>/<branch>'.\n"
)


class TestGitUpstream:
    """Test cases for the git-upstream command."""

    def _commit(self, repo, filename):
        """Commit a new file on the checked-out branch."""

        repo.write(filename, f"Content of {filename}")
        repo.git.add(filename)
        repo.git.commit("-m", f"add {filename}")

    def _add_remote(self, repo, name="origin"):
        """Add a throwaway bare repository as a remote, and return its path."""

        remote_dir = tempfile.mkdtemp()
        GitRepo.init(remote_dir, bare=True)
        repo.git.remote("add", name, remote_dir)
        return remote_dir

    def _gone_upstream(self, repo):
        """Check out a branch whose upstream branch was deleted from the remote."""

        self._commit(repo, "file1.txt")
        self._add_remote(repo)
        repo.git.switch("-c", "feature")
        repo.git.push("--quiet", "-u", "origin", "feature")
        repo.git.push("--quiet", "origin", "--delete", "feature")

    # Showing the upstream branch.

    def test_remote_upstream(self, repo, bin):
        """Test that the remote-tracking branch of the upstream branch is printed."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_remote(repo)
        repo.git.push("--quiet", "-u", "origin", "main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "origin/main\n"
        assert result.stderr == ""

    def test_upstream_with_different_name(self, repo, bin):
        """Test that an upstream branch on another remote, with another name, is printed."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_remote(repo, "upstream")
        repo.git.push("--quiet", "upstream", "main:release/v1")
        repo.git.switch("-c", "feature")
        repo.git.branch("--set-upstream-to=upstream/release/v1")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "upstream/release/v1\n"
        assert result.stderr == ""

    def test_upstream_of_current_branch_only(self, repo, bin):
        """Test that the upstream branch of the checked-out branch is printed."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_remote(repo)
        repo.git.push("--quiet", "-u", "origin", "main")
        repo.git.switch("-c", "feature")
        repo.git.push("--quiet", "-u", "origin", "feature")
        repo.git.switch("main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "origin/main\n"

    def test_local_upstream(self, repo, bin):
        """Test that a local upstream branch is printed without a remote."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.branch("--track", "feature", "main")
        repo.git.switch("feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "main\n"
        assert result.stderr == ""

    def test_upstream_with_ambiguous_short_name(self, repo, bin):
        """Test that the name is printed in full, even if a local branch shares it."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_remote(repo)
        repo.git.push("--quiet", "-u", "origin", "main")
        repo.git.branch("origin/main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "origin/main\n"

    def test_branch_with_same_name_as_tag(self, repo, bin):
        """Test that the upstream branch is found, even if a tag shares the branch's name."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_remote(repo)
        repo.git.tag("v1")
        repo.git.switch("-c", "v1")
        repo.git.push("--quiet", "-u", "origin", "refs/heads/v1:refs/heads/v1")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "origin/v1\n"

    def test_unborn_branch_with_upstream(self, repo, bin):
        """Test that the upstream branch of a branch with no commits yet is printed."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_remote(repo)
        repo.git.push("--quiet", "-u", "origin", "main")
        repo.git.switch("--orphan", "fresh")
        repo.git.config("--local", "branch.fresh.remote", "origin")
        repo.git.config("--local", "branch.fresh.merge", "refs/heads/main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "origin/main\n"
        assert result.stderr == ""

    def test_linked_worktree(self, repo, bin):
        """Test that the upstream branch of the current worktree's branch is printed."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_remote(repo)
        repo.git.push("--quiet", "-u", "origin", "main")
        repo.git.branch("--track", "feature", "main")
        worktree = os.path.join(tempfile.mkdtemp(), "feature")
        repo.git.worktree("add", worktree, "feature")

        # Act.
        in_worktree = repo.run(bin, cwd=worktree)
        in_main = repo.run(bin)

        # Assert.
        assert in_worktree.returncode == 0
        assert in_worktree.stdout == "main\n"
        assert in_main.returncode == 0
        assert in_main.stdout == "origin/main\n"

    def test_run_from_subdirectory(self, repo, bin):
        """Test that the upstream branch is printed from a subdirectory."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_remote(repo)
        repo.git.push("--quiet", "-u", "origin", "main")
        subdir = repo.mkdir("subdir")

        # Act.
        result = repo.run(bin, cwd=subdir)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "origin/main\n"

    def test_remote_not_contacted(self, repo, bin):
        """Test that the remote is not contacted, so it may be unreachable."""

        # Arrange.
        self._commit(repo, "file1.txt")
        remote_dir = self._add_remote(repo)
        repo.git.push("--quiet", "-u", "origin", "main")
        repo.git.remote("set-url", "origin", os.path.join(remote_dir, "missing"))

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "origin/main\n"
        assert result.stderr == ""

    # Gone upstream branches.

    def test_gone_upstream(self, repo, bin):
        """Test that a gone upstream branch is printed, with a warning."""

        # Arrange.
        self._gone_upstream(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "origin/feature\n"
        assert result.stderr == GONE_WARNING

    def test_gone_local_upstream(self, repo, bin):
        """Test that a deleted local upstream branch is printed, with a warning."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.branch("--track", "feature", "main")
        repo.git.switch("feature")
        repo.git.branch("-D", "main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "main\n"
        assert "warning: The upstream branch 'main' no longer exists." in result.stderr

    # Errors.

    def test_no_upstream(self, repo, bin):
        """Test that the command fails, printing nothing to stdout, with no upstream."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_remote(repo)
        repo.git.push("--quiet", "origin", "main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == NO_UPSTREAM_ERROR

    def test_no_upstream_in_new_repository(self, repo, bin):
        """Test that the command fails in a repository with no commits or upstream."""

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == NO_UPSTREAM_ERROR

    def test_unborn_branch_with_missing_upstream(self, repo, bin):
        """Test that the command fails if a branch with no commits tracks a missing branch."""

        # Arrange.
        self._add_remote(repo)
        repo.git.config("--local", "branch.main.remote", "origin")
        repo.git.config("--local", "branch.main.merge", "refs/heads/main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Cannot find the upstream branch of 'main', which has no commits yet.\n"
            "The upstream branch may not exist yet. "
            "Run 'git config --get branch.main.merge' to see its name.\n"
        )

    def test_missing_remote(self, repo, bin):
        """Test that the command fails if the upstream branch's remote does not exist."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.config("--local", "branch.main.remote", "missing")
        repo.git.config("--local", "branch.main.merge", "refs/heads/main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Cannot find the remote-tracking branch of the upstream branch of 'main'.\n"
            "Check that its remote exists, and fetches the branch, with 'git remote -v'.\n"
        )

    def test_detached_head(self, repo, bin):
        """Test that the command fails, printing nothing to stdout, if HEAD is detached."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_remote(repo)
        repo.git.push("--quiet", "-u", "origin", "main")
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
        assert result.stderr == (
            "error: Unexpected argument '--help'.\n"
            "git-upstream accepts no arguments other than --no-color.\n"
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
            "git-upstream accepts no arguments other than --no-color.\n"
        )

    def test_argument_rejected_before_lookup(self, repo, bin):
        """Test that an argument is rejected even if there is an upstream branch."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_remote(repo)
        repo.git.push("--quiet", "-u", "origin", "main")

        # Act.
        result = repo.run(bin, "origin")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert "error: Unexpected argument 'origin'." in result.stderr

    # Color.

    def test_force_color_does_not_color_upstream(self, repo, bin):
        """Test that the upstream name is never colored, even with FORCE_COLOR."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_remote(repo)
        repo.git.push("--quiet", "-u", "origin", "main")
        repo.git.config("--local", "color.ui", "always")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "origin/main\n"

    def test_force_color_colors_error(self, repo, bin):
        """Test that FORCE_COLOR colors the error, even without a TTY."""

        # Arrange.
        self._commit(repo, "file1.txt")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 1
        assert "\033[" in result.stderr

    def test_force_color_colors_warning_only(self, repo, bin):
        """Test that FORCE_COLOR colors the warning, but not the upstream name."""

        # Arrange.
        self._gone_upstream(repo)
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "origin/feature\n"
        assert "\033[" in result.stderr

    def test_no_color_flag(self, repo, bin):
        """Test that --no-color disables color, even when FORCE_COLOR is set."""

        # Arrange.
        self._commit(repo, "file1.txt")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "--no-color", env=env)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == NO_UPSTREAM_ERROR

    def test_no_color_flag_with_warning(self, repo, bin):
        """Test that --no-color disables color in the warning."""

        # Arrange.
        self._gone_upstream(repo)
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "--no-color", env=env)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "origin/feature\n"
        assert result.stderr == GONE_WARNING

    def test_no_color_flag_on_success(self, repo, bin):
        """Test that --no-color is accepted when there is an upstream branch."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_remote(repo)
        repo.git.push("--quiet", "-u", "origin", "main")

        # Act.
        result = repo.run(bin, "--no-color")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "origin/main\n"
        assert result.stderr == ""

    def test_repeated_no_color_flag(self, repo, bin):
        """Test that --no-color may be given more than once."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_remote(repo)
        repo.git.push("--quiet", "-u", "origin", "main")

        # Act.
        result = repo.run(bin, "--no-color", "--no-color")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "origin/main\n"

    def test_no_color_variables(self, repo, bin):
        """Test that NO_COLOR and GITEX_NO_COLOR disable color, even with FORCE_COLOR."""

        # Arrange.
        self._commit(repo, "file1.txt")

        for name in ("NO_COLOR", "GITEX_NO_COLOR"):
            env = {**os.environ, "FORCE_COLOR": "1", name: "1"}

            # Act.
            result = repo.run(bin, env=env)

            # Assert.
            assert result.returncode == 1
            assert result.stderr == NO_UPSTREAM_ERROR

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
                "git-upstream accepts no arguments other than --no-color.\n"
            )
