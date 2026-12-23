"""
Test suite for the git-pick command.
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


class TestGitPick:
    """Test cases for the git-pick command."""

    def _commit(self, repo, filename, content=None, message=None):
        """Commit a file on the checked-out branch, and return the commit's hash."""

        repo.write(filename, content or f"Content of {filename}")
        repo.git.add(filename)
        repo.git.commit("-m", message or f"add {filename}")
        return self._tip(repo)

    def _initial_commit(self, repo):
        """Create an initial commit on main."""

        self._commit(repo, "file1.txt")

    def _branch_ahead(self, repo, branch="feature", count=1):
        """Create a branch with new commits on top of main, and return their hashes."""

        repo.git.switch("-c", branch, "main")
        commits = [
            self._commit(repo, f"{branch}-{index}.txt") for index in range(count)
        ]
        repo.git.switch("main")
        return commits

    def _conflicting_branch(self, repo, branch="feature"):
        """Create a branch whose change to file1.txt conflicts with main's."""

        repo.git.switch("-c", branch)
        commit = self._commit(repo, "file1.txt", "Feature side")
        repo.git.switch("main")
        self._commit(repo, "file1.txt", "Main side")
        return commit

    def _tip(self, repo, ref="HEAD"):
        """Get the full hash of the commit that a ref points to."""

        return repo.git.rev_parse(f"{ref}^{{commit}}")

    def _short(self, repo, ref):
        """Get the abbreviated hash of a commit."""

        return repo.git.rev_parse("--short", ref)

    def _subjects(self, repo, count):
        """Get the subjects of the last commits, newest first."""

        return repo.git.log("--format=%s", f"-{count}").splitlines()

    def _status(self, repo):
        """Get the short status of the working tree."""

        return repo.git.status("--porcelain")

    def _in_progress(self, repo):
        """Check whether a cherry-pick, or a sequence of them, is in progress."""

        git_dir = repo.git.rev_parse("--git-dir")
        return os.path.exists(os.path.join(git_dir, "CHERRY_PICK_HEAD")) or (
            os.path.isdir(os.path.join(git_dir, "sequencer"))
        )

    # Picking commits.

    def test_pick_commit(self, repo, bin):
        """Test that a commit is picked onto the current branch."""

        # Arrange.
        self._initial_commit(repo)
        (commit,) = self._branch_ahead(repo)
        head = self._tip(repo)

        # Act.
        result = repo.run(bin, commit)

        # Assert.
        assert result.returncode == 0
        assert "success: Picked 1 commit onto 'main'.\n" in result.stdout
        assert "add feature-0.txt" in result.stdout
        assert result.stderr == ""
        assert repo.git.branch("--show-current") == "main"
        assert self._tip(repo, "HEAD~1") == head
        assert self._subjects(repo, 1) == ["add feature-0.txt"]
        assert repo.read("feature-0.txt") == "Content of feature-0.txt"
        assert self._status(repo) == ""

    def test_pick_multiple_commits(self, repo, bin):
        """Test that several commits are picked, in the order given."""

        # Arrange.
        self._initial_commit(repo)
        commits = self._branch_ahead(repo, count=3)

        # Act.
        result = repo.run(bin, commits[2], commits[0])

        # Assert.
        assert result.returncode == 0
        assert result.stdout.endswith("success: Picked 2 commits onto 'main'.\n")
        assert self._subjects(repo, 2) == ["add feature-0.txt", "add feature-2.txt"]
        assert not repo.exists("feature-1.txt")

    def test_pick_range(self, repo, bin):
        """Test that a range of commits is picked."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo, count=3)
        repo.git.switch("-c", "other", "main~0")
        self._commit(repo, "other.txt")

        # Act.
        result = repo.run(bin, "main..feature")

        # Assert.
        assert result.returncode == 0
        assert result.stdout.endswith("success: Picked 3 commits onto 'other'.\n")
        assert self._subjects(repo, 4) == [
            "add feature-2.txt",
            "add feature-1.txt",
            "add feature-0.txt",
            "add other.txt",
        ]

    def test_options_are_forwarded(self, repo, bin):
        """Test that git cherry-pick's options are forwarded, in any position."""

        # Arrange.
        self._initial_commit(repo)
        (commit,) = self._branch_ahead(repo)

        # Act.
        result = repo.run(bin, "-x", commit, "--signoff")

        # Assert.
        assert result.returncode == 0
        message = repo.git.log("--format=%B", "-1")
        assert f"(cherry picked from commit {commit})" in message
        assert "Signed-off-by: John Doe <john.doe@example.com>" in message

    @pytest.mark.parametrize("flag", ["--edit", "-e", "-xe"])
    def test_edit_option_opens_editor(self, repo, bin, flag):
        """Test that the commit message can be edited, with Git's output shown."""

        # Arrange.
        self._initial_commit(repo)
        (commit,) = self._branch_ahead(repo)
        env = {**os.environ, "GIT_EDITOR": "sed -i.bak -e s/add/edited/"}

        # Act.
        result = repo.run(bin, flag, commit, env=env)

        # Assert.
        assert result.returncode == 0
        assert "edited feature-0.txt" in result.stdout
        assert result.stdout.endswith("success: Picked 1 commit onto 'main'.\n")
        assert self._subjects(repo, 1) == ["edited feature-0.txt"]

    def test_pick_without_committing(self, repo, bin):
        """Test that -n stages the changes without committing them."""

        # Arrange.
        self._initial_commit(repo)
        commits = self._branch_ahead(repo, count=2)
        head = self._tip(repo)

        # Act.
        result = repo.run(bin, "-n", *commits)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "success: Picked the changes onto 'main'.\n"
            "The changes are staged, but not committed. Run 'git commit' to "
            "commit them, or 'git reset --merge' to undo the pick.\n"
        )
        assert self._tip(repo) == head
        assert self._status(repo).splitlines() == [
            "A  feature-0.txt",
            "A  feature-1.txt",
        ]
        assert not self._in_progress(repo)

    def test_pick_merge_commit_with_mainline(self, repo, bin):
        """Test that a merge commit is picked when -m names its mainline parent."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo)
        repo.git.switch("-c", "release")
        repo.git.merge("--no-ff", "--no-edit", "feature")
        merge = self._tip(repo)
        repo.git.switch("main")

        # Act.
        result = repo.run(bin, "-m", "1", merge)

        # Assert.
        assert result.returncode == 0
        assert "success: Picked 1 commit onto 'main'." in result.stdout
        assert repo.exists("feature-0.txt")

    def test_pick_onto_detached_head(self, repo, bin):
        """Test that a commit is picked onto a detached HEAD."""

        # Arrange.
        self._initial_commit(repo)
        (commit,) = self._branch_ahead(repo)
        repo.git.switch("--detach", "main")
        main = self._tip(repo, "main")

        # Act.
        result = repo.run(bin, commit)

        # Assert.
        assert result.returncode == 0
        assert "success: Picked 1 commit onto the detached HEAD." in result.stdout
        assert self._tip(repo, "HEAD~1") == main
        assert self._tip(repo, "main") == main

    def test_untracked_files_are_kept(self, repo, bin):
        """Test that untracked files do not stop the pick, and are kept."""

        # Arrange.
        self._initial_commit(repo)
        (commit,) = self._branch_ahead(repo)
        repo.write("notes.txt", "Untracked notes")

        # Act.
        result = repo.run(bin, commit)

        # Assert.
        assert result.returncode == 0
        assert repo.read("notes.txt") == "Untracked notes"
        assert self._status(repo) == "?? notes.txt"

    def test_run_from_subdirectory(self, repo, bin):
        """Test that the command works from a subdirectory of the working tree."""

        # Arrange.
        self._initial_commit(repo)
        (commit,) = self._branch_ahead(repo)
        repo.mkdir("sub")

        # Act.
        result = repo.run(bin, commit, cwd=repo.path("sub"))

        # Assert.
        assert result.returncode == 0
        assert repo.exists("feature-0.txt")

    # Nothing to pick.

    def test_changes_already_applied(self, repo, bin):
        """Test that a commit whose changes are already in HEAD changes nothing."""

        # Arrange.
        self._initial_commit(repo)
        (commit,) = self._branch_ahead(repo)
        repo.git.cherry_pick(commit)
        head = self._tip(repo)

        # Act.
        result = repo.run(bin, commit)

        # Assert.
        assert result.returncode == 0
        assert result.stdout.endswith(
            f"Nothing to pick. The changes in commit {self._short(repo, commit)} "
            "are already in 'main'.\n"
        )
        assert result.stderr == ""
        assert self._tip(repo) == head
        assert self._status(repo) == ""
        assert not self._in_progress(repo)

    def test_reject_already_applied_commit_in_sequence(self, repo, bin):
        """Test that an already-applied commit among others undoes the whole pick."""

        # Arrange.
        self._initial_commit(repo)
        commits = self._branch_ahead(repo, count=2)
        repo.git.cherry_pick(commits[1])
        head = self._tip(repo)

        # Act.
        result = repo.run(bin, *commits)

        # Assert.
        assert result.returncode == 1
        assert (
            f"error: Commit {self._short(repo, commits[1])} has no changes to "
            "pick onto 'main'.\n"
        ) in result.stderr
        assert "--keep-redundant-commits" in result.stderr
        assert "hint:" not in result.stderr
        assert self._tip(repo) == head
        assert self._status(repo) == ""
        assert not self._in_progress(repo)

    # Conflicts and other failures.

    def test_reject_conflicts(self, repo, bin):
        """Test that a conflicting pick is aborted, and the conflicts listed."""

        # Arrange.
        self._initial_commit(repo)
        commit = self._conflicting_branch(repo)
        head = self._tip(repo)

        # Act.
        result = repo.run(bin, commit)

        # Assert.
        assert result.returncode == 1
        assert result.stderr.endswith(
            f"error: Picking commit {self._short(repo, commit)} onto 'main' "
            "causes conflicts.\n"
            "  file1.txt\n"
            "Nothing was changed. To resolve the conflicts by hand, run "
            "'git cherry-pick' with the same arguments.\n"
        )
        assert "hint:" not in result.stderr
        assert self._tip(repo) == head
        assert repo.read("file1.txt") == "Main side"
        assert self._status(repo) == ""
        assert not self._in_progress(repo)

    def test_conflict_undoes_earlier_picks(self, repo, bin):
        """Test that commits picked before a conflict are undone too."""

        # Arrange.
        self._initial_commit(repo)
        (clean,) = self._branch_ahead(repo, "clean")
        conflicting = self._conflicting_branch(repo)
        head = self._tip(repo)

        # Act.
        result = repo.run(bin, clean, conflicting)

        # Assert.
        assert result.returncode == 1
        assert "causes conflicts." in result.stderr
        assert self._tip(repo) == head
        assert not repo.exists("clean-0.txt")
        assert self._status(repo) == ""
        assert not self._in_progress(repo)

    def test_conflict_without_committing(self, repo, bin):
        """Test that a conflicting pick with -n is undone too."""

        # Arrange.
        self._initial_commit(repo)
        commit = self._conflicting_branch(repo)
        head = self._tip(repo)

        # Act.
        result = repo.run(bin, "-n", commit)

        # Assert.
        assert result.returncode == 1
        assert "causes conflicts.\n  file1.txt\n" in result.stderr
        assert self._tip(repo) == head
        assert repo.read("file1.txt") == "Main side"
        assert self._status(repo) == ""
        assert not self._in_progress(repo)

    def test_conflicts_keep_untracked_files(self, repo, bin):
        """Test that untracked files survive a conflicting pick."""

        # Arrange.
        self._initial_commit(repo)
        commit = self._conflicting_branch(repo)
        repo.write("notes.txt", "Untracked notes")

        # Act.
        result = repo.run(bin, commit)

        # Assert.
        assert result.returncode == 1
        assert repo.read("notes.txt") == "Untracked notes"
        assert self._status(repo) == "?? notes.txt"

    def test_reject_unknown_commit(self, repo, bin):
        """Test that Git's error is shown for an unknown commit."""

        # Arrange.
        self._initial_commit(repo)
        head = self._tip(repo)

        # Act.
        result = repo.run(bin, "nonexistent")

        # Assert.
        assert result.returncode == 1
        assert "nonexistent" in result.stderr
        assert result.stderr.endswith(
            "error: Failed to pick onto 'main'.\nNothing was changed.\n"
        )
        assert self._tip(repo) == head
        assert not self._in_progress(repo)

    def test_reject_merge_commit_without_mainline(self, repo, bin):
        """Test that a merge commit is rejected without -m."""

        # Arrange.
        self._initial_commit(repo)
        self._branch_ahead(repo)
        repo.git.switch("-c", "release")
        repo.git.merge("--no-ff", "--no-edit", "feature")
        merge = self._tip(repo)
        repo.git.switch("main")
        head = self._tip(repo)

        # Act.
        result = repo.run(bin, merge)

        # Assert.
        assert result.returncode == 1
        assert "-m" in result.stderr
        assert "error: Failed to pick onto 'main'." in result.stderr
        assert self._tip(repo) == head
        assert self._status(repo) == ""
        assert not self._in_progress(repo)

    def test_merge_commit_in_sequence_undoes_earlier_picks(self, repo, bin):
        """Test that a merge commit after other commits undoes the whole pick."""

        # Arrange.
        self._initial_commit(repo)
        (clean,) = self._branch_ahead(repo, "clean")
        self._branch_ahead(repo)
        repo.git.switch("-c", "release")
        repo.git.merge("--no-ff", "--no-edit", "feature")
        merge = self._tip(repo)
        repo.git.switch("main")
        head = self._tip(repo)

        # Act.
        result = repo.run(bin, clean, merge)

        # Assert.
        assert result.returncode == 1
        assert "error: Failed to pick onto 'main'." in result.stderr
        assert self._tip(repo) == head
        assert self._status(repo) == ""
        assert not self._in_progress(repo)

    def test_reject_overwriting_untracked_file(self, repo, bin):
        """Test that a pick that would overwrite an untracked file is rejected."""

        # Arrange.
        self._initial_commit(repo)
        (commit,) = self._branch_ahead(repo)
        repo.write("feature-0.txt", "Untracked")
        head = self._tip(repo)

        # Act.
        result = repo.run(bin, commit)

        # Assert.
        assert result.returncode == 1
        assert "feature-0.txt" in result.stderr
        assert "error: Failed to pick onto 'main'." in result.stderr
        assert repo.read("feature-0.txt") == "Untracked"
        assert self._tip(repo) == head

    @pytest.mark.parametrize("staged", [True, False])
    def test_reject_uncommitted_changes(self, repo, bin, staged):
        """Test that staged or working changes to tracked files are rejected."""

        # Arrange.
        self._initial_commit(repo)
        (commit,) = self._branch_ahead(repo)
        repo.write("file1.txt", "Changed")
        if staged:
            repo.git.add("file1.txt")
        head = self._tip(repo)

        # Act.
        result = repo.run(bin, commit)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: There are uncommitted changes in the working tree.\n"
            "Commit or stash them first, then try again.\n"
        )
        assert self._tip(repo) == head
        assert repo.read("file1.txt") == "Changed"

    def test_reject_no_commits(self, repo, bin):
        """Test that a branch with no commits is rejected."""

        # Act.
        result = repo.run(bin, "HEAD")

        # Assert.
        assert result.returncode == 1
        assert "error: Branch 'main' has no commits to pick onto." in result.stderr

    def test_reject_cherry_pick_in_progress(self, repo, bin):
        """Test that a cherry-pick in progress is rejected, and left as it is."""

        # Arrange.
        self._initial_commit(repo)
        commit = self._conflicting_branch(repo)
        (other,) = self._branch_ahead(repo, "other")
        with pytest.raises(Exception):
            repo.git.cherry_pick(commit)

        # Act.
        result = repo.run(bin, other)

        # Assert.
        assert result.returncode == 1
        assert "error: A cherry-pick is in progress." in result.stderr
        assert "git cherry-pick --abort" in result.stderr
        assert self._in_progress(repo)

    def test_reject_stopped_sequence(self, repo, bin):
        """Test that a stopped sequence of cherry-picks is rejected."""

        # Arrange.
        self._initial_commit(repo)
        commit = self._conflicting_branch(repo)
        (other,) = self._branch_ahead(repo, "other")
        with pytest.raises(Exception):
            repo.git.cherry_pick(commit, other)
        repo.git.checkout("--theirs", "file1.txt")
        repo.git.add("file1.txt")
        repo.git.commit("--no-edit")

        # Act.
        result = repo.run(bin, other)

        # Assert.
        assert result.returncode == 1
        assert "error: A cherry-pick is in progress." in result.stderr
        assert self._in_progress(repo)

    def test_reject_merge_in_progress(self, repo, bin):
        """Test that a merge in progress is rejected."""

        # Arrange.
        self._initial_commit(repo)
        self._conflicting_branch(repo)
        (other,) = self._branch_ahead(repo, "other")
        with pytest.raises(Exception):
            repo.git.merge("feature")

        # Act.
        result = repo.run(bin, other)

        # Assert.
        assert result.returncode == 1
        assert "error: A merge is in progress." in result.stderr
        assert "git merge --abort" in result.stderr

    def test_reject_outside_repository(self, repo, bin):
        """Test that running outside a Git repository is rejected."""

        # Act.
        result = repo.run(bin, "HEAD", cwd=tempfile.mkdtemp())

        # Assert.
        assert result.returncode == 1
        assert "error: Not inside a Git repository." in result.stderr

    def test_reject_bare_repository(self, repo, bin):
        """Test that running in a bare repository is rejected."""

        # Arrange.
        bare_dir = tempfile.mkdtemp()
        GitRepo.init(bare_dir, bare=True)

        # Act.
        result = repo.run(bin, "HEAD", cwd=bare_dir)

        # Assert.
        assert result.returncode == 1
        assert "error: Not inside a Git working tree." in result.stderr

    # Sequencer options.

    def test_continue_is_forwarded(self, repo, bin):
        """Test that --continue resumes a cherry-pick started by git cherry-pick."""

        # Arrange.
        self._initial_commit(repo)
        commit = self._conflicting_branch(repo)
        with pytest.raises(Exception):
            repo.git.cherry_pick(commit)
        repo.write("file1.txt", "Resolved")
        repo.git.add("file1.txt")

        # Act.
        result = repo.run(bin, "--continue")

        # Assert.
        assert result.returncode == 0
        assert not self._in_progress(repo)
        assert self._subjects(repo, 1) == ["add file1.txt"]
        assert repo.read("file1.txt") == "Resolved"

    def test_abort_is_forwarded(self, repo, bin):
        """Test that --abort aborts a cherry-pick started by git cherry-pick."""

        # Arrange.
        self._initial_commit(repo)
        commit = self._conflicting_branch(repo)
        head = self._tip(repo)
        with pytest.raises(Exception):
            repo.git.cherry_pick(commit)

        # Act.
        result = repo.run(bin, "--abort", "--no-color")

        # Assert.
        assert result.returncode == 0
        assert not self._in_progress(repo)
        assert self._tip(repo) == head
        assert self._status(repo) == ""

    def test_reject_sequencer_option_without_cherry_pick(self, repo, bin):
        """Test that Git's error is shown if no cherry-pick is in progress."""

        # Arrange.
        self._initial_commit(repo)

        # Act.
        result = repo.run(bin, "--continue")

        # Assert.
        assert result.returncode == 1
        assert result.stderr.endswith(
            "error: Failed to run 'git cherry-pick --continue'.\n"
            "Run 'git status' to see the state of the cherry-pick.\n"
        )

    # Argument validation.

    def test_reject_no_arguments(self, repo, bin):
        """Test that at least one commit must be given."""

        for args in ([], ["--no-color"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert result.stdout == ""
            assert result.stderr == (
                "error: No commits given to pick.\n"
                "Try 'git pick --help' for more information.\n"
            )

    def test_reject_unknown_option(self, repo, bin):
        """Test that an option unknown to git cherry-pick changes nothing."""

        # Arrange.
        self._initial_commit(repo)
        (commit,) = self._branch_ahead(repo)
        head = self._tip(repo)

        # Act.
        result = repo.run(bin, commit, "--bogus")

        # Assert.
        assert result.returncode == 1
        assert "usage: git cherry-pick" in result.stderr
        assert "error: Failed to pick onto 'main'." in result.stderr
        assert self._tip(repo) == head

    def test_help(self, repo, bin):
        """Test that --help prints usage instructions."""

        for flag in ("--help", "-h"):
            # Act.
            result = repo.run(bin, flag)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert (
                "Usage: git pick <commit>... [<option>...] [--no-color]"
                in result.stdout
            )
            assert "--no-color  Disable colored output." in result.stdout

    def test_help_changes_nothing(self, repo, bin):
        """Test that --help and -h take precedence over all other arguments."""

        # Arrange.
        self._initial_commit(repo)
        (commit,) = self._branch_ahead(repo)
        head = self._tip(repo)

        for args in ([commit, "--help"], ["-h", "--bogus"], ["--continue", "-h"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git pick" in result.stdout
            assert self._tip(repo) == head

    # Color.

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR enables color when output is not a TTY."""

        # Arrange.
        self._initial_commit(repo)
        (commit,) = self._branch_ahead(repo)
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, commit, env=env)

        # Assert.
        assert result.returncode == 0
        assert "\033[" in result.stdout

    @pytest.mark.parametrize("position", ["first", "last"])
    def test_no_color_flag(self, repo, bin, position):
        """Test that --no-color disables color, and is not forwarded to Git."""

        # Arrange.
        self._initial_commit(repo)
        (commit,) = self._branch_ahead(repo)
        env = {**os.environ, "FORCE_COLOR": "1"}
        args = ["--no-color", commit] if position == "first" else [commit, "--no-color"]

        # Act.
        result = repo.run(bin, *args, env=env)

        # Assert.
        assert result.returncode == 0
        assert "success: Picked 1 commit onto 'main'." in result.stdout
        assert "\033[" not in result.stdout
        assert "\033[" not in result.stderr

    def test_no_color_flag_on_error(self, repo, bin):
        """Test that --no-color disables color in error output."""

        # Arrange.
        self._initial_commit(repo)
        commit = self._conflicting_branch(repo)
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, commit, "--no-color", env=env)

        # Assert.
        assert result.returncode == 1
        assert "causes conflicts." in result.stderr
        assert "\033[" not in result.stderr

    def test_no_color_flag_on_usage_error(self, repo, bin):
        """Test that --no-color applies to a usage error."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "--no-color", env=env)

        # Assert.
        assert result.returncode == 1
        assert "error: No commits given to pick." in result.stderr
        assert "\033[" not in result.stderr
