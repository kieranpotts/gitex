"""
Test suite for the git-default command.
"""

import os
import tempfile

from git import Repo as GitRepo


class TestGitDefault:
    """Test cases for the git-default command."""

    def _commit(self, repo, filename):
        """Commit a new file on the checked-out branch."""

        repo.write(filename, f"Content of {filename}")
        repo.git.add(filename)
        repo.git.commit("-m", f"add {filename}")

    def _add_origin(self, repo, head="main", branches=("main",)):
        """
        Add a bare `origin` remote, push the given branches to it, and make
        `head` its default branch. Return the remote as a GitPython repository.
        `origin/HEAD` is not set in the local repository.
        """

        origin = GitRepo.init(tempfile.mkdtemp(), bare=True)
        repo.git.remote("add", "origin", origin.git_dir)
        for branch in branches:
            repo.git.push("--quiet", "origin", branch)
        origin.git.symbolic_ref("HEAD", f"refs/heads/{head}")
        return origin

    def _clone(self, origin):
        """Clone the given remote, and return the path to the clone."""

        clone_dir = os.path.join(tempfile.mkdtemp(), "clone")
        GitRepo.clone_from(origin.git_dir, clone_dir)
        return clone_dir

    # Showing the default branch.

    def test_default_branch_of_clone(self, repo, bin):
        """Test that the default branch of the cloned repository is printed."""

        # Arrange.
        self._commit(repo, "file1.txt")
        origin = self._add_origin(repo)
        clone_dir = self._clone(origin)

        # Act.
        result = repo.run(bin, cwd=clone_dir)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "main\n"
        assert result.stderr == ""

    def test_default_branch_other_than_main(self, repo, bin):
        """Test that a default branch with any name is printed."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.branch("develop")
        origin = self._add_origin(repo, head="develop", branches=("main", "develop"))
        clone_dir = self._clone(origin)

        # Act.
        result = repo.run(bin, cwd=clone_dir)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "develop\n"

    def test_default_branch_with_slash(self, repo, bin):
        """Test that a default branch whose name contains a slash is printed in full."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.branch("release/v2")
        self._add_origin(repo, head="release/v2", branches=("release/v2",))
        repo.git.remote("set-head", "origin", "--auto")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "release/v2\n"

    def test_after_set_head_auto(self, repo, bin):
        """Test that the default branch is printed after it is looked up on the remote."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.branch("trunk")
        self._add_origin(repo, head="trunk", branches=("main", "trunk"))
        repo.git.remote("set-head", "origin", "--auto")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "trunk\n"

    def test_after_set_head_manually(self, repo, bin):
        """Test that a default branch set by hand is printed."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.branch("develop")
        self._add_origin(repo, branches=("main", "develop"))
        repo.git.remote("set-head", "origin", "develop")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "develop\n"

    def test_independent_of_current_branch(self, repo, bin):
        """Test that the default branch is printed, whichever branch is checked out."""

        # Arrange.
        self._commit(repo, "file1.txt")
        origin = self._add_origin(repo)
        clone_dir = self._clone(origin)
        GitRepo(clone_dir).git.switch("-c", "feature/login")

        # Act.
        result = repo.run(bin, cwd=clone_dir)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "main\n"

    def test_detached_head(self, repo, bin):
        """Test that the default branch is printed while HEAD is detached."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_origin(repo)
        repo.git.remote("set-head", "origin", "--auto")
        repo.git.switch("--detach", "HEAD")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "main\n"

    def test_remote_is_not_contacted(self, repo, bin):
        """Test that a change of default branch on the remote is seen only after set-head."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.branch("develop")
        origin = self._add_origin(repo, branches=("main", "develop"))
        repo.git.remote("set-head", "origin", "--auto")
        origin.git.symbolic_ref("HEAD", "refs/heads/develop")
        repo.git.fetch("--quiet", "origin")

        # Act.
        stale = repo.run(bin)
        repo.git.remote("set-head", "origin", "--auto")
        updated = repo.run(bin)

        # Assert.
        assert stale.returncode == 0
        assert stale.stdout == "main\n"
        assert updated.returncode == 0
        assert updated.stdout == "develop\n"

    def test_local_branch_named_like_remote_branch(self, repo, bin):
        """Test that the name is printed in full, even if a local branch makes it ambiguous."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_origin(repo)
        repo.git.remote("set-head", "origin", "--auto")
        repo.git.branch("origin/main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "main\n"

    def test_run_from_subdirectory(self, repo, bin):
        """Test that the default branch is printed from a subdirectory of the repository."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_origin(repo)
        repo.git.remote("set-head", "origin", "--auto")
        subdir = repo.mkdir("subdir")

        # Act.
        result = repo.run(bin, cwd=subdir)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "main\n"

    def test_linked_worktree(self, repo, bin):
        """Test that the default branch is printed in a linked worktree."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_origin(repo)
        repo.git.remote("set-head", "origin", "--auto")
        repo.git.branch("feature")
        worktree = os.path.join(tempfile.mkdtemp(), "feature")
        repo.git.worktree("add", worktree, "feature")

        # Act.
        result = repo.run(bin, cwd=worktree)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "main\n"

    # Errors.

    def test_origin_head_not_set(self, repo, bin):
        """Test that the command fails if origin/HEAD is not set."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_origin(repo)
        repo.git.fetch("--quiet", "origin")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: The default branch of 'origin' is not known.\n"
            "Run 'git remote set-head origin --auto' to look it up on the remote.\n"
        )

    def test_origin_head_deleted(self, repo, bin):
        """Test that the command fails after origin/HEAD is deleted."""

        # Arrange.
        self._commit(repo, "file1.txt")
        origin = self._add_origin(repo)
        clone_dir = self._clone(origin)
        GitRepo(clone_dir).git.remote("set-head", "origin", "--delete")

        # Act.
        result = repo.run(bin, cwd=clone_dir)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert "error: The default branch of 'origin' is not known." in result.stderr

    def test_origin_head_not_symbolic(self, repo, bin):
        """Test that the command fails if origin/HEAD holds a commit hash, not a branch."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_origin(repo)
        repo.git.fetch("--quiet", "origin")
        repo.git.update_ref("--no-deref", "refs/remotes/origin/HEAD", "HEAD")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert "error: The default branch of 'origin' is not known." in result.stderr

    def test_no_origin_remote(self, repo, bin):
        """Test that the command fails if there is no origin remote."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: No remote named 'origin' exists.\n"
            "Run 'git remote add origin <url>' to add it.\n"
        )

    def test_other_remote_is_ignored(self, repo, bin):
        """Test that the default branch of a remote other than origin is not used."""

        # Arrange.
        self._commit(repo, "file1.txt")
        upstream = GitRepo.init(tempfile.mkdtemp(), bare=True)
        repo.git.remote("add", "upstream", upstream.git_dir)
        repo.git.push("--quiet", "upstream", "main")
        upstream.git.symbolic_ref("HEAD", "refs/heads/main")
        repo.git.remote("set-head", "upstream", "--auto")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert "error: No remote named 'origin' exists." in result.stderr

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
        self._add_origin(repo)
        repo.git.remote("set-head", "origin", "--auto")

        # Act.
        result = repo.run(bin, "--help")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert "error: Unexpected argument '--help'." in result.stderr
        assert (
            "git-default accepts no arguments other than --no-color." in result.stderr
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
            "git-default accepts no arguments other than --no-color.\n"
        )

    # Color.

    def test_force_color_does_not_color_branch(self, repo, bin):
        """Test that the branch name is never colored, even with FORCE_COLOR."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_origin(repo)
        repo.git.remote("set-head", "origin", "--auto")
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
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "--no-color", env=env)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: No remote named 'origin' exists.\n"
            "Run 'git remote add origin <url>' to add it.\n"
        )

    def test_no_color_flag_on_success(self, repo, bin):
        """Test that --no-color is accepted when the default branch is known."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_origin(repo)
        repo.git.remote("set-head", "origin", "--auto")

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
        self._add_origin(repo)
        repo.git.remote("set-head", "origin", "--auto")

        # Act.
        result = repo.run(bin, "--no-color", "--no-color")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "main\n"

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
                "git-default accepts no arguments other than --no-color.\n"
            )
