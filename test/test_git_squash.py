"""
Test suite for the git-squash command.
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


class TestGitSquash:
    """Test cases for the git-squash command."""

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

    def _conflicting_branch(self, repo, branch="feature"):
        """Create a branch whose change to file1.txt conflicts with main's."""

        repo.git.switch("-c", branch)
        self._commit(repo, "file1.txt", "Feature side")
        repo.git.switch("main")
        self._commit(repo, "file1.txt", "Main side")

    def _add_origin(self, repo):
        """Add a bare `origin` remote, and return its path."""

        remote_dir = tempfile.mkdtemp()
        GitRepo.init(remote_dir, bare=True)
        repo.git.remote("add", "origin", remote_dir)
        return remote_dir

    def _tip(self, repo, ref="HEAD"):
        """Get the full hash of the commit that a ref points to."""

        return repo.git.rev_parse(f"{ref}^{{commit}}")

    def _status(self, repo):
        """Get the short status of the working tree."""

        return repo.git.status("--porcelain")

    def _squash_msg_exists(self, repo):
        """Check whether Git has prepared a squash commit message."""

        return os.path.exists(repo.git.rev_parse("--git-path", "SQUASH_MSG"))

    # Squashing a branch.

    def test_squash_branch(self, repo, bin):
        """Test that the branch's changes are staged, without making a commit."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature", count=3)
        head = self._tip(repo)
        feature = self._tip(repo, "feature")

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "success: Squashed 3 commits from 'feature' into 'main'.\n"
            "The changes are staged, but not committed. Run 'git commit' to "
            "commit them as one commit, or 'git reset --merge' to undo the squash.\n"
        )
        assert result.stderr == ""
        assert self._tip(repo) == head
        assert self._tip(repo, "feature") == feature
        assert repo.git.branch("--show-current") == "main"
        assert self._status(repo).splitlines() == [
            "A  feature-0.txt",
            "A  feature-1.txt",
            "A  feature-2.txt",
        ]
        assert self._squash_msg_exists(repo)

    def test_squash_single_commit(self, repo, bin):
        """Test that a branch with only one commit of its own can be squashed."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 0
        assert "Squashed 1 commit from 'feature' into 'main'." in result.stdout
        assert self._status(repo) == "A  feature-0.txt"

    def test_commit_after_squash(self, repo, bin):
        """Test that committing afterwards makes one ordinary commit, not a merge."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature", count=2)
        head = self._tip(repo)

        # Act.
        result = repo.run(bin, "feature")
        repo.git.commit("--no-edit")

        # Assert.
        assert result.returncode == 0
        assert repo.git.rev_parse("HEAD^@") == head
        message = repo.git.log("-1", "--format=%B")
        assert "Squashed commit of the following:" in message
        assert "add feature-1.txt" in message
        assert self._status(repo) == ""
        assert not self._squash_msg_exists(repo)

    def test_squash_diverged_branches(self, repo, bin):
        """Test that a branch can be squashed if the current branch has moved on."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature", count=2)
        self._commit(repo, "main.txt")
        head = self._tip(repo)

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 0
        assert "Squashed 2 commits from 'feature' into 'main'." in result.stdout
        assert self._tip(repo) == head
        assert self._status(repo).splitlines() == [
            "A  feature-0.txt",
            "A  feature-1.txt",
        ]

    def test_squash_branch_with_merge_commits(self, repo, bin):
        """Test that a branch that contains merge commits is squashed in full."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "side")
        self._branch_ahead(repo, "feature")
        repo.git.switch("feature")
        repo.git.merge("--no-ff", "--no-edit", "side")
        repo.git.switch("main")

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 0
        assert "Squashed 3 commits from 'feature' into 'main'." in result.stdout
        assert self._status(repo).splitlines() == [
            "A  feature-0.txt",
            "A  side-0.txt",
        ]
        assert not os.path.exists(repo.git.rev_parse("--git-path", "MERGE_HEAD"))

    @pytest.mark.parametrize("setting", ["false", "only"])
    def test_merge_ff_setting_is_overridden(self, repo, bin, setting):
        """Squash diverged branches even when merge.ff is false or only."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")
        self._commit(repo, "main.txt")
        repo.git.config("--local", "merge.ff", setting)

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 0
        assert self._status(repo) == "A  feature-0.txt"

    def test_squash_remote_tracking_branch(self, repo, bin):
        """Test that a remote-tracking branch can be squashed."""

        # Arrange.
        self._initial_commit(repo)
        self._add_origin(repo)
        self._branch_ahead(repo, "feature")
        repo.git.push("--quiet", "origin", "feature")
        repo.git.fetch("--quiet", "origin")
        repo.git.branch("-D", "feature")

        # Act.
        result = repo.run(bin, "origin/feature")

        # Assert.
        assert result.returncode == 0
        assert "Squashed 1 commit from 'origin/feature' into 'main'." in result.stdout
        assert self._status(repo) == "A  feature-0.txt"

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
        assert self._status(repo) == "A  origin-x-0.txt"

    def test_branch_shadowed_by_tag(self, repo, bin):
        """Test that the branch is used, not a tag with the same name."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "side")
        self._branch_ahead(repo, "feature")
        repo.git.tag("feature", "side")

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 0
        assert self._status(repo) == "A  feature-0.txt"

    def test_untracked_files_are_kept(self, repo, bin):
        """Test that untracked files that the squash does not touch are kept."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")
        repo.write("notes.txt", "Untracked file")

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 0
        assert self._status(repo).splitlines() == ["A  feature-0.txt", "?? notes.txt"]
        assert repo.read("notes.txt") == "Untracked file"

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
        assert self._status(repo) == "A  feature-0.txt"

    # Prompting for the branch.

    def test_prompt_for_branch(self, repo, bin):
        """Test that the user is prompted for a branch if none is given."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")

        # Act.
        result = repo.run(bin, input="feature\n")

        # Assert.
        assert result.returncode == 0
        assert result.stdout.startswith("\nBranch to squash into 'main':\n")
        assert "Squashed 1 commit from 'feature' into 'main'." in result.stdout
        assert result.stderr == "> "
        assert self._status(repo) == "A  feature-0.txt"

    @pytest.mark.parametrize("answer", ["\n", ""])
    def test_reject_empty_prompt_answer(self, repo, bin, answer):
        """Test that an empty answer, or no answer, at the prompt changes nothing."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")

        # Act.
        result = repo.run(bin, input=answer)

        # Assert.
        assert result.returncode == 1
        assert "error: Branch name cannot be empty." in result.stderr
        assert "Nothing was changed." in result.stderr
        assert self._status(repo) == ""

    def test_no_prompt_if_working_tree_is_dirty(self, repo, bin):
        """Test that the prompt is not shown if the command cannot go ahead."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Working change")

        # Act.
        result = repo.run(bin, input="feature\n")

        # Assert.
        assert result.returncode == 1
        assert "Branch to squash" not in result.stdout
        assert "error: There are uncommitted changes" in result.stderr

    # Nothing to squash.

    def test_already_up_to_date(self, repo, bin):
        """Test that a branch already in the current branch is not squashed."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.branch("feature")
        self._commit(repo, "main.txt")

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "Nothing to squash. Branch 'main' already contains 'feature'.\n"
        )
        assert self._status(repo) == ""
        assert not self._squash_msg_exists(repo)

    def test_changes_already_applied(self, repo, bin):
        """Test that a branch whose changes are already applied is not squashed."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")
        self._commit(repo, "main.txt")
        repo.git.cherry_pick("feature")

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "Nothing to squash. The changes in 'feature' are already in 'main'.\n"
        )
        assert self._status(repo) == ""
        assert not self._squash_msg_exists(repo)

    # Conflicts and other failures.

    def test_reject_conflicts(self, repo, bin):
        """Test that a squash with conflicts is undone, and the conflicts listed."""

        # Arrange.
        self._initial_commit(repo)
        self._conflicting_branch(repo)
        head = self._tip(repo)

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Squashing 'feature' into 'main' causes conflicts.\n"
            "  file1.txt\n"
            "Nothing was changed. To resolve the conflicts by hand, run "
            "'git merge --squash --ff feature'.\n"
        )
        assert self._tip(repo) == head
        assert self._status(repo) == ""
        assert repo.read("file1.txt") == "Main side"
        assert not self._squash_msg_exists(repo)

    def test_conflicts_keep_untracked_files(self, repo, bin):
        """Test that undoing a squash with conflicts keeps untracked files."""

        # Arrange.
        self._initial_commit(repo)
        self._conflicting_branch(repo)
        repo.write("notes.txt", "Untracked file")

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 1
        assert self._status(repo) == "?? notes.txt"
        assert repo.read("notes.txt") == "Untracked file"

    def test_conflict_hint_names_full_ref_if_shadowed(self, repo, bin):
        """Test that the hint names the full ref if a tag shadows the branch."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.tag("feature")
        self._conflicting_branch(repo, branch="feature")

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 1
        assert "'git merge --squash --ff refs/heads/feature'" in result.stderr

    def test_reject_overwriting_untracked_file(self, repo, bin):
        """Test that Git's refusal to overwrite an untracked file changes nothing."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")
        repo.write("feature-0.txt", "Untracked file")
        head = self._tip(repo)

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 1
        assert "feature-0.txt" in result.stderr
        assert result.stderr.endswith(
            "error: Failed to squash 'feature' into 'main'.\nNothing was changed.\n"
        )
        assert self._tip(repo) == head
        assert self._status(repo) == "?? feature-0.txt"
        assert repo.read("feature-0.txt") == "Untracked file"

    # Preconditions.

    @pytest.mark.parametrize("staged", [True, False])
    def test_reject_uncommitted_changes(self, repo, bin, staged):
        """Test that staged or working changes to tracked files are refused."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")
        repo.write("file1.txt", "Local change")
        if staged:
            repo.git.add("file1.txt")
        status = self._status(repo)

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: There are uncommitted changes in the working tree.\n"
            "Commit or stash them first, then try again.\n"
        )
        assert self._status(repo) == status
        assert repo.read("file1.txt") == "Local change"

    def test_reject_second_squash_before_commit(self, repo, bin):
        """Test that a squash is refused while an earlier one is uncommitted."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")
        self._branch_ahead(repo, "other")
        repo.run(bin, "feature")

        # Act.
        result = repo.run(bin, "other")

        # Assert.
        assert result.returncode == 1
        assert "error: There are uncommitted changes" in result.stderr
        assert self._status(repo) == "A  feature-0.txt"

    def test_reject_missing_branch(self, repo, bin):
        """Test that a branch that does not exist is rejected."""

        # Arrange.
        self._initial_commit(repo)

        # Act.
        result = repo.run(bin, "nope")

        # Assert.
        assert result.returncode == 1
        assert "error: Branch 'nope' does not exist." in result.stderr
        assert "git branch --all" in result.stderr

    def test_reject_tag(self, repo, bin):
        """Test that a tag is not accepted as the branch."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")
        repo.git.tag("v1.0.0", "feature")

        # Act.
        result = repo.run(bin, "v1.0.0")

        # Assert.
        assert result.returncode == 1
        assert "error: Branch 'v1.0.0' does not exist." in result.stderr
        assert self._status(repo) == ""

    def test_reject_current_branch(self, repo, bin):
        """Test that the current branch cannot be squashed into itself."""

        # Arrange.
        self._initial_commit(repo)

        # Act.
        result = repo.run(bin, "main")

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: Cannot squash branch 'main' into itself.\n"
            "Name another branch, eg. 'git squash feature/login'.\n"
        )

    def test_reject_unrelated_histories(self, repo, bin):
        """Test that a branch with no history in common is rejected."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.switch("--orphan", "unrelated")
        self._commit(repo, "other.txt")
        repo.git.switch("main")

        # Act.
        result = repo.run(bin, "unrelated")

        # Assert.
        assert result.returncode == 1
        assert (
            "error: Branch 'unrelated' has no history in common with 'main'."
            in result.stderr
        )
        assert self._status(repo) == ""

    def test_reject_detached_head(self, repo, bin):
        """Test that the command fails if HEAD is detached."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")
        repo.git.switch("--detach")

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 1
        assert "error: HEAD is detached" in result.stderr
        assert self._status(repo) == ""

    def test_reject_no_commits(self, repo, bin):
        """Test that the command fails on a branch with no commits."""

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 1
        assert "error: Branch 'main' has no commits to squash into." in result.stderr

    def test_reject_merge_in_progress(self, repo, bin):
        """Test that the command fails during a merge."""

        # Arrange.
        self._initial_commit(repo)
        self._conflicting_branch(repo, branch="conflict")
        self._branch_ahead(repo, "feature")
        try:
            repo.git.merge("conflict")
        except Exception:
            pass
        head = self._tip(repo)

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 1
        assert "error: A merge is in progress." in result.stderr
        assert "git merge --abort" in result.stderr
        assert self._tip(repo) == head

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
        self._branch_ahead(repo, "develop")

        # Act.
        result = repo.run(bin, "feature", "develop")

        # Assert.
        assert result.returncode == 1
        assert "error: Unexpected argument 'develop'." in result.stderr
        assert "git squash --help" in result.stderr
        assert self._status(repo) == ""

    def test_reject_empty_branch_argument(self, repo, bin):
        """Test that an empty branch name is rejected, rather than prompting."""

        # Arrange.
        self._initial_commit(repo)

        # Act.
        result = repo.run(bin, "", input="feature\n")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert "error: Branch name cannot be empty." in result.stderr

    def test_reject_unknown_option(self, repo, bin):
        """Test that unknown options are rejected, in any position."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")

        for args in (["--bogus"], ["feature", "--bogus"], ["--bogus", "feature"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert "error: Unknown option '--bogus'." in result.stderr
            assert "git squash --help" in result.stderr

        assert self._status(repo) == ""

    def test_help(self, repo, bin):
        """Test that --help prints usage instructions."""

        for flag in ("--help", "-h"):
            # Act.
            result = repo.run(bin, flag)

            # Assert.
            assert result.returncode == 0
            assert "Usage: git squash [<branch>] [--no-color]" in result.stdout
            assert "--no-color  Disable colored output." in result.stdout

    def test_help_beats_usage_errors(self, repo, bin):
        """Test that --help beats usage errors, in any position."""

        for args in (["--bogus", "--help"], ["-h", "--bogus"], ["b1", "b2", "-h"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git squash" in result.stdout

    def test_help_changes_nothing(self, repo, bin):
        """Test that --help does not squash the branch."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")

        # Act.
        result = repo.run(bin, "feature", "--help")

        # Assert.
        assert result.returncode == 0
        assert self._status(repo) == ""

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

    @pytest.mark.parametrize(
        "args", [("feature", "--no-color"), ("--no-color", "feature")]
    )
    def test_no_color_flag(self, repo, bin, args):
        """Test that --no-color disables color, even when FORCE_COLOR is set."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, "feature")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, *args, env=env)

        # Assert.
        assert result.returncode == 0
        assert "success: Squashed 1 commit from 'feature' into 'main'." in result.stdout
        assert "\033[" not in result.stdout
        assert "\033[" not in result.stderr

    def test_no_color_flag_on_error(self, repo, bin):
        """Test that --no-color disables color in error output."""

        # Arrange.
        self._initial_commit(repo)
        self._conflicting_branch(repo)
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "feature", "--no-color", env=env)

        # Assert.
        assert result.returncode == 1
        assert "error: Squashing 'feature' into 'main' causes conflicts." in (
            result.stderr
        )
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
