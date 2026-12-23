"""
Test suite for the git-backup command.
"""

import os
import tempfile


class TestGitBackup:
    """Test cases for the git-backup command."""

    def _commit(self, repo, filename):
        """Commit a new file on the checked-out branch."""

        repo.write(filename, f"Content of {filename}")
        repo.git.add(filename)
        repo.git.commit("-m", f"add {filename}")

    def _initial_commit(self, repo):
        """Create an initial commit on main."""

        self._commit(repo, "file1.txt")

    def _branches(self, repo):
        """List the names of the local branches."""

        return repo.git.for_each_ref(
            "--format=%(refname:lstrip=2)", "refs/heads/"
        ).split("\n")

    def _tip(self, repo, ref):
        """Get the full hash of the commit that a ref points to."""

        return repo.git.rev_parse(ref)

    # Backing up the current branch.

    def test_backup_current_branch(self, repo, bin):
        """Test that the current branch is backed up if no branch is named."""

        # Arrange.
        self._initial_commit(repo)
        tip = repo.git.rev_parse("--short", "main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            f"success: Backed up branch 'main' to 'backup/main' (at {tip}).\n"
        )
        assert result.stderr == ""
        assert self._branches(repo) == ["backup/main", "main"]
        assert self._tip(repo, "refs/heads/backup/main") == self._tip(repo, "main")

    def test_current_branch_stays_checked_out(self, repo, bin):
        """Test that the backup leaves the checked-out branch and working tree alone."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed content")
        repo.write("file2.txt", "Untracked content")
        repo.git.add("file1.txt")
        status = repo.git.status("--porcelain")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert repo.git.branch("--show-current") == "main"
        assert repo.git.status("--porcelain") == status

    def test_backup_from_subdirectory(self, repo, bin):
        """Test that the current branch can be backed up from a subdirectory."""

        # Arrange.
        self._initial_commit(repo)
        repo.mkdir("sub")

        # Act.
        result = repo.run(bin, cwd=repo.path("sub"))

        # Assert.
        assert result.returncode == 0
        assert "backup/main" in self._branches(repo)

    def test_backup_branch_does_not_track(self, repo, bin):
        """Test that the backup branch has no upstream, even with autoSetupMerge."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.config("--local", "branch.autoSetupMerge", "always")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        upstream = repo.git.for_each_ref(
            "--format=%(upstream)", "refs/heads/backup/main"
        )
        assert upstream == ""

    # Backing up a named branch.

    def test_backup_named_branch(self, repo, bin):
        """Test that a named branch is backed up, and the current branch is not."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.switch("-c", "feature/login")
        self._commit(repo, "login.txt")
        repo.git.switch("main")
        tip = repo.git.rev_parse("--short", "feature/login")

        # Act.
        result = repo.run(bin, "feature/login")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "success: Backed up branch 'feature/login' to "
            f"'backup/feature/login' (at {tip}).\n"
        )
        assert self._branches(repo) == ["backup/feature/login", "feature/login", "main"]
        assert self._tip(repo, "refs/heads/backup/feature/login") == self._tip(
            repo, "feature/login"
        )
        assert repo.git.branch("--show-current") == "main"

    def test_backup_branch_shadowed_by_tag(self, repo, bin):
        """Test that the branch is backed up, not a tag with the same name."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.tag("feature")
        repo.git.switch("-c", "feature")
        self._commit(repo, "feature.txt")

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 0
        assert self._tip(repo, "refs/heads/backup/feature") == self._tip(
            repo, "refs/heads/feature"
        )

    def test_backup_current_branch_shadowed_by_tag(self, repo, bin):
        """Test that the current branch is named correctly if a tag shares its name."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.tag("main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "to 'backup/main'" in result.stdout
        assert "backup/main" in self._branches(repo)

    # Error paths.

    def test_reject_existing_backup(self, repo, bin):
        """Test that an existing backup branch is not overwritten."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("backup/main")
        old_tip = self._tip(repo, "refs/heads/backup/main")
        old_short = repo.git.rev_parse("--short", "refs/heads/backup/main")
        self._commit(repo, "file2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            f"error: Backup branch 'backup/main' already exists (at {old_short}).\n"
            "Run 'git branch -D backup/main' to delete it, then try again.\n"
        )
        assert self._tip(repo, "refs/heads/backup/main") == old_tip

    def test_reject_missing_branch(self, repo, bin):
        """Test that a branch that does not exist is rejected."""

        # Arrange.
        self._initial_commit(repo)

        # Act.
        result = repo.run(bin, "nope")

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: Branch 'nope' does not exist.\n"
            "Only local branches can be backed up. Run 'git branch' to list them.\n"
        )
        assert self._branches(repo) == ["main"]

    def test_reject_remote_tracking_branch(self, repo, bin):
        """Test that a remote-tracking branch is rejected."""

        # Arrange.
        self._initial_commit(repo)
        remote_dir = tempfile.mkdtemp()
        repo.git.init("--quiet", "--bare", remote_dir)
        repo.git.remote("add", "origin", remote_dir)
        repo.git.push("--quiet", "origin", "main")

        # Act.
        result = repo.run(bin, "origin/main")

        # Assert.
        assert result.returncode == 1
        assert "error: Branch 'origin/main' does not exist." in result.stderr
        assert self._branches(repo) == ["main"]

    def test_reject_detached_head(self, repo, bin):
        """Test that the command fails if no branch is named and HEAD is detached."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.switch("--detach", "main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: HEAD is detached, so no branch is checked out.\n"
            "Name the branch to back up, eg. 'git backup main'.\n"
        )
        assert self._branches(repo) == ["main"]

    def test_named_branch_with_detached_head(self, repo, bin):
        """Test that a named branch can be backed up while HEAD is detached."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.switch("--detach", "main")

        # Act.
        result = repo.run(bin, "main")

        # Assert.
        assert result.returncode == 0
        assert repo.git.branch("--show-current") == ""
        assert self._branches(repo) == ["backup/main", "main"]

    def test_reject_branch_without_commits(self, repo, bin):
        """Test that a current branch with no commits cannot be backed up."""

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == "error: Branch 'main' has no commits to back up.\n"
        assert repo.git.for_each_ref("refs/heads/") == ""

    def test_reject_conflicting_ref(self, repo, bin):
        """Test that Git's failure to create the backup branch is reported."""

        # Arrange. A branch `backup/main/old` blocks a branch `backup/main`.
        self._initial_commit(repo)
        repo.git.branch("backup/main/old")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "error: Failed to create backup branch 'backup/main'." in result.stderr
        assert self._branches(repo) == ["backup/main/old", "main"]

    def test_reject_outside_repository(self, repo, bin):
        """Test that the command fails outside a Git repository."""

        # Arrange.
        outside = tempfile.mkdtemp()
        env = {**os.environ, "GIT_CEILING_DIRECTORIES": os.path.dirname(outside)}

        # Act.
        result = repo.run(bin, cwd=outside, env=env)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == "error: Not inside a Git repository.\n"

    # Argument validation.

    def test_reject_multiple_arguments(self, repo, bin):
        """Test that multiple positional arguments are rejected."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("develop")

        # Act.
        result = repo.run(bin, "main", "develop")

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: Unexpected argument 'develop'.\n"
            "Try 'git backup --help' for more information.\n"
        )
        assert self._branches(repo) == ["develop", "main"]

    def test_reject_empty_branch_argument(self, repo, bin):
        """Test that an empty branch name is rejected, rather than using the current branch."""

        # Arrange.
        self._initial_commit(repo)

        # Act.
        result = repo.run(bin, "")

        # Assert.
        assert result.returncode == 1
        assert "error: Branch name cannot be empty." in result.stderr
        assert self._branches(repo) == ["main"]

    def test_reject_unknown_option(self, repo, bin):
        """Test that unknown options are rejected, in any position."""

        # Arrange.
        self._initial_commit(repo)

        for args in (["--bogus"], ["main", "--bogus"], ["--bogus", "main"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                "error: Unknown option '--bogus'.\n"
                "Try 'git backup --help' for more information.\n"
            )

        assert self._branches(repo) == ["main"]

    def test_first_usage_error_reported(self, repo, bin):
        """Test that only the first usage error is reported."""

        # Act.
        result = repo.run(bin, "a", "b", "--bogus")

        # Assert.
        assert result.returncode == 1
        assert "error: Unexpected argument 'b'." in result.stderr
        assert "--bogus" not in result.stderr

    def test_help(self, repo, bin):
        """Test that --help prints usage instructions."""

        for flag in ("--help", "-h"):
            # Act.
            result = repo.run(bin, flag)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git backup [<branch>] [--no-color]" in result.stdout
            assert "--no-color  Disable colored output." in result.stdout

    def test_help_beats_usage_errors(self, repo, bin):
        """Test that --help beats usage errors, in any position."""

        for args in (
            ["--bogus", "--help"],
            ["-h", "--bogus"],
            ["b1", "b2", "-h"],
            ["", "-h"],
        ):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git backup" in result.stdout

    def test_help_creates_nothing(self, repo, bin):
        """Test that --help does not create a backup branch."""

        # Arrange.
        self._initial_commit(repo)

        # Act.
        result = repo.run(bin, "main", "--help")

        # Assert.
        assert result.returncode == 0
        assert self._branches(repo) == ["main"]

    # Color.

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR enables color when output is not a TTY."""

        # Arrange.
        self._initial_commit(repo)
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
        for args in cases:
            # Act.
            result = repo.run(bin, *args, env=env)

            # Assert.
            assert result.returncode == 0
            assert "success: Backed up branch 'main'" in result.stdout
            assert "\033[" not in result.stdout

            # Delete the backup, so that the next case can make a new one.
            repo.git.branch("-D", "--quiet", "backup/main")

    def test_no_color_flag_on_error(self, repo, bin):
        """Test that --no-color applies to errors, including one from an earlier option."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in (["--bogus", "--no-color"], ["nope", "--no-color"]):
            # Act.
            result = repo.run(bin, *args, env=env)

            # Assert.
            assert result.returncode == 1
            assert result.stderr.startswith("error: ")
            assert "\033[" not in result.stderr

    def test_no_color_variables(self, repo, bin):
        """Test that NO_COLOR and GITEX_NO_COLOR beat FORCE_COLOR."""

        # Arrange.
        self._initial_commit(repo)

        for name in ("NO_COLOR", "GITEX_NO_COLOR"):
            env = {**os.environ, "FORCE_COLOR": "1", name: "1"}

            # Act.
            result = repo.run(bin, "nope", env=env)

            # Assert.
            assert result.returncode == 1
            assert "\033[" not in result.stderr
