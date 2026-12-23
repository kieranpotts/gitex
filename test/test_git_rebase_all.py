"""
Test suite for the git-rebase-all command.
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
    monkeypatch.setenv("GIT_SEQUENCE_EDITOR", "true")


class TestGitRebaseAll:
    """Test cases for the git-rebase-all command."""

    def _commit(self, repo, filename, content=None):
        """Commit a file on the checked-out branch."""

        repo.write(filename, content or f"Content of {filename}")
        repo.git.add(filename)
        repo.git.commit("-m", f"add {filename}")

    def _branch(self, repo, name, start="main"):
        """Create a branch and switch to it."""

        repo.git.switch("--quiet", "-c", name, start)

    def _tip(self, repo, ref="HEAD"):
        """Get the full hash of the commit that a ref points to."""

        return repo.git.rev_parse(f"{ref}^{{commit}}")

    def _short(self, repo, ref="HEAD"):
        """Get the short hash of the commit that a ref points to."""

        return repo.git.rev_parse("--short", f"{ref}^{{commit}}")

    def _current(self, repo):
        """Get the name of the checked-out branch."""

        return repo.git.symbolic_ref("HEAD").removeprefix("refs/heads/")

    def _contains(self, repo, branch, base="main"):
        """Check whether a branch contains the tip of the base branch."""

        return (
            repo.git.merge_base(
                "--is-ancestor", base, branch, with_extended_output=True
            )[0]
            == 0
        )

    def _setup(self, repo):
        """
        Make an initial commit on main, then a `feature` branch with one
        commit of its own, then a new commit on main. Stay on main.
        """

        self._commit(repo, "file1.txt")
        self._branch(repo, "feature")
        self._commit(repo, "feature.txt")
        repo.git.switch("--quiet", "main")
        self._commit(repo, "main.txt")

    def _rebase_in_progress(self, repo):
        """Check whether a rebase is in progress."""

        git_dir = repo.git.rev_parse("--git-dir")
        return os.path.isdir(
            os.path.join(repo.dir(), git_dir, "rebase-merge")
        ) or os.path.isdir(os.path.join(repo.dir(), git_dir, "rebase-apply"))

    # Rebasing branches.

    def test_rebase_onto_default_branch(self, repo, bin):
        """Test that every branch is rebased onto main, by default."""

        # Arrange.
        self._setup(repo)
        old_tip = self._short(repo, "feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        new_tip = self._short(repo, "feature")
        assert result.stdout == (
            f"success: Rebased 'feature' onto 'main' ({old_tip}..{new_tip}, "
            "1 commit).\n"
        )
        assert result.stderr == ""
        assert self._contains(repo, "feature")
        assert self._tip(repo, "feature~1") == self._tip(repo, "main")
        assert self._current(repo) == "main"

    def test_rebase_several_branches_in_name_order(self, repo, bin):
        """Test that branches are rebased and reported in the order of names."""

        # Arrange.
        self._commit(repo, "file1.txt")
        for name in ("zeta", "alpha", "mid"):
            self._branch(repo, name)
            self._commit(repo, f"{name}.txt")
        repo.git.switch("--quiet", "main")
        self._commit(repo, "main.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        lines = result.stdout.splitlines()
        assert [line.split("'")[1] for line in lines] == ["alpha", "mid", "zeta"]
        for name in ("alpha", "mid", "zeta"):
            assert self._contains(repo, name)
            assert repo.git.log("-1", "--format=%s", name) == f"add {name}.txt"

    def test_fast_forward_branch_without_commits(self, repo, bin):
        """Test that a branch with no commits of its own is fast-forwarded."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.branch("behind")
        old_tip = self._short(repo)
        self._commit(repo, "file2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            f"success: Fast-forwarded 'behind' to 'main' "
            f"({old_tip}..{self._short(repo, 'main')}).\n"
        )
        assert self._tip(repo, "behind") == self._tip(repo, "main")

    def test_already_up_to_date(self, repo, bin):
        """Test that a branch that contains the base branch is not changed."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._branch(repo, "feature")
        self._commit(repo, "feature.txt")
        repo.git.switch("--quiet", "main")
        repo.git.branch("same")
        tips = {name: self._tip(repo, name) for name in ("feature", "same")}

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "Already up to date. Branch 'feature' contains 'main'.\n"
            "Already up to date. Branch 'same' contains 'main'.\n"
        )
        assert result.stderr == ""
        for name, tip in tips.items():
            assert self._tip(repo, name) == tip

    def test_no_other_branches(self, repo, bin):
        """Test that nothing is done if the base is the only branch."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "There are no branches to rebase onto 'main'.\n"
        assert result.stderr == ""

    def test_rebase_current_branch(self, repo, bin):
        """Test that the current branch is rebased too, and stays checked out."""

        # Arrange.
        self._setup(repo)
        repo.git.switch("--quiet", "feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "success: Rebased 'feature' onto 'main'" in result.stdout
        assert self._current(repo) == "feature"
        assert self._contains(repo, "feature")
        assert repo.exists("main.txt")
        assert repo.git.status("--porcelain") == ""

    def test_return_to_original_branch(self, repo, bin):
        """Test that the original branch is checked out again at the end."""

        # Arrange.
        self._setup(repo)
        self._branch(repo, "other")
        self._commit(repo, "other.txt")
        self._branch(repo, "zzz", "feature")
        repo.git.switch("--quiet", "other")
        old_other = self._tip(repo, "other")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._current(repo) == "other"
        assert self._tip(repo, "other") == old_other
        assert self._contains(repo, "zzz")

    def test_restore_uncommitted_changes(self, repo, bin):
        """Test that staged and working changes are restored afterwards."""

        # Arrange.
        self._setup(repo)
        repo.write("file1.txt", "Stashed change")
        repo.git.stash("push", "-m", "keep me")
        repo.write("file1.txt", "Working change")
        repo.write("staged.txt", "Staged file")
        repo.git.add("staged.txt")
        repo.write("untracked.txt", "Untracked file")
        status = repo.git.status("--porcelain")
        stashes = repo.git.stash("list")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stderr == ""
        assert self._current(repo) == "main"
        assert repo.git.status("--porcelain") == status
        assert repo.read("file1.txt") == "Working change"
        assert repo.git.diff("--cached", "--name-only") == "staged.txt"
        assert repo.git.stash("list") == stashes
        assert self._contains(repo, "feature")

    def test_restore_uncommitted_changes_on_rebased_branch(self, repo, bin):
        """Test that changes are restored onto the rebased current branch."""

        # Arrange.
        self._setup(repo)
        repo.git.switch("--quiet", "feature")
        repo.write("feature.txt", "Working change")
        repo.write("staged.txt", "Staged file")
        repo.git.add("staged.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stderr == ""
        assert self._current(repo) == "feature"
        assert self._contains(repo, "feature")
        assert repo.read("feature.txt") == "Working change"
        assert repo.git.diff("--cached", "--name-only") == "staged.txt"
        assert repo.git.diff("--name-only") == "feature.txt"
        assert repo.git.stash("list") == ""

    def test_uncommitted_changes_left_alone_with_nothing_to_rebase(self, repo, bin):
        """Test that nothing is stashed if there is nothing to rebase."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.branch("same")
        repo.write("file1.txt", "Working change")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert repo.read("file1.txt") == "Working change"
        assert repo.git.stash("list") == ""

    def test_drop_commits_already_in_base(self, repo, bin):
        """Test that commits whose changes are already in main are left out."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._branch(repo, "feature")
        self._commit(repo, "shared.txt")
        self._commit(repo, "feature.txt")
        repo.git.switch("--quiet", "main")
        repo.write("shared.txt", "Content of shared.txt")
        repo.git.add("shared.txt")
        repo.git.commit("-m", "add the same file on main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "success: Rebased 'feature' onto 'main'" in result.stdout
        assert "1 commit)." in result.stdout
        assert (
            "1 commit was left out, because its changes are already in 'main'."
            in result.stdout
        )
        assert repo.git.rev_list("--count", "main..feature") == "1"

    # Base branch.

    def test_base_argument(self, repo, bin):
        """Test that branches are rebased onto the given base branch."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._branch(repo, "develop")
        self._commit(repo, "develop.txt")
        self._branch(repo, "feature", "main")
        self._commit(repo, "feature.txt")
        repo.git.switch("--quiet", "main")
        old_main = self._tip(repo, "main")

        # Act.
        result = repo.run(bin, "develop")

        # Assert.
        assert result.returncode == 0
        assert "success: Rebased 'feature' onto 'develop'" in result.stdout
        assert "Rebased 'main' onto 'develop'" not in result.stdout
        assert "Fast-forwarded 'main' to 'develop'" in result.stdout
        assert self._contains(repo, "feature", "develop")
        assert self._tip(repo, "main") == self._tip(repo, "develop")
        assert old_main != self._tip(repo, "main")
        assert self._current(repo) == "main"

    def test_remote_tracking_base(self, repo, bin):
        """Test that a remote-tracking branch can be the base branch."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._branch(repo, "upstream-work")
        self._commit(repo, "upstream.txt")
        repo.git.update_ref("refs/remotes/origin/main", "upstream-work")
        repo.git.switch("--quiet", "main")
        repo.git.branch("--quiet", "--delete", "--force", "upstream-work")
        self._commit(repo, "local.txt")

        # Act.
        result = repo.run(bin, "origin/main")

        # Assert.
        assert result.returncode == 0
        assert "success: Rebased 'main' onto 'origin/main'" in result.stdout
        assert self._contains(repo, "main", "origin/main")
        assert self._current(repo) == "main"

    def test_default_branch_from_origin_head(self, repo, bin):
        """Test that the default branch is read from `origin/HEAD`."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._branch(repo, "develop")
        self._commit(repo, "develop.txt")
        repo.git.update_ref("refs/remotes/origin/develop", "develop")
        repo.git.symbolic_ref("refs/remotes/origin/HEAD", "refs/remotes/origin/develop")
        self._branch(repo, "feature", "main")
        self._commit(repo, "feature.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "success: Rebased 'feature' onto 'develop'" in result.stdout
        assert "Fast-forwarded 'main' to 'develop'" in result.stdout
        assert self._contains(repo, "feature", "develop")

    def test_default_branch_falls_back_on_remote_tracking_branch(self, repo, bin):
        """Test that `origin/<default>` is used without a local copy."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._branch(repo, "trunk")
        self._commit(repo, "trunk.txt")
        repo.git.update_ref("refs/remotes/origin/trunk", "trunk")
        repo.git.symbolic_ref("refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
        repo.git.switch("--quiet", "main")
        repo.git.branch("--quiet", "--delete", "--force", "trunk")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "success: Fast-forwarded 'main' to 'origin/trunk'" in result.stdout
        assert self._tip(repo, "main") == self._tip(repo, "origin/trunk")

    def test_default_branch_falls_back_on_master(self, repo, bin):
        """Test that a local `master` branch is the default without `main`."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.branch("--move", "main", "master")
        self._branch(repo, "feature", "master")
        self._commit(repo, "feature.txt")
        repo.git.switch("--quiet", "master")
        self._commit(repo, "master.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "success: Rebased 'feature' onto 'master'" in result.stdout

    def test_branch_shadowed_by_tag(self, repo, bin):
        """Test that branches are used, not tags with the same names."""

        # Arrange.
        self._setup(repo)
        repo.git.tag("main", "main~1")
        repo.git.tag("feature", "main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._tip(repo, "refs/heads/feature~1") == self._tip(
            repo, "refs/heads/main"
        )
        assert self._current(repo) == "main"

    def test_run_from_subdirectory(self, repo, bin):
        """Test that the command works from a subdirectory."""

        # Arrange.
        self._setup(repo)
        repo.mkdir("sub")
        repo.write("sub/file.txt", "Untracked")

        # Act.
        result = repo.run(bin, cwd=repo.path("sub"))

        # Assert.
        assert result.returncode == 0
        assert self._contains(repo, "feature")

    # Skipped branches.

    def test_skip_branch_in_other_worktree(self, repo, bin):
        """Test that a branch checked out in another worktree is skipped."""

        # Arrange.
        self._setup(repo)
        self._branch(repo, "other", "feature")
        repo.git.switch("--quiet", "main")
        worktree_dir = os.path.join(tempfile.mkdtemp(), "wt")
        repo.git.worktree("add", "--quiet", worktree_dir, "feature")
        old_feature = self._tip(repo, "feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        real_dir = os.path.realpath(worktree_dir)
        assert result.stdout.splitlines()[0] == (
            f"Skipped 'feature', which is checked out in another worktree, "
            f"at '{real_dir}'."
        )
        assert "success: Rebased 'other' onto 'main'" in result.stdout
        assert self._tip(repo, "feature") == old_feature

    # Failures.

    def test_conflict_on_one_branch_others_rebased(self, repo, bin):
        """Test that a conflicting branch is restored, and others are rebased."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._branch(repo, "alpha")
        self._commit(repo, "alpha.txt")
        self._branch(repo, "conflict", "main")
        self._commit(repo, "shared.txt", "Branch version")
        self._branch(repo, "zulu", "main")
        self._commit(repo, "zulu.txt")
        repo.git.switch("--quiet", "main")
        self._commit(repo, "shared.txt", "Main version")
        old_conflict = self._tip(repo, "conflict")
        repo.write("file1.txt", "Working change")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "success: Rebased 'alpha' onto 'main'" in result.stdout
        assert "success: Rebased 'zulu' onto 'main'" in result.stdout
        assert result.stderr == (
            "error: Rebasing 'conflict' onto 'main' causes conflicts.\n"
            "  shared.txt\n"
            "Branch 'conflict' was not changed. To resolve the conflicts by "
            "hand, switch to it and run 'git rebase main'.\n"
        )
        assert self._tip(repo, "conflict") == old_conflict
        assert self._contains(repo, "alpha")
        assert self._contains(repo, "zulu")
        assert not self._rebase_in_progress(repo)
        assert self._current(repo) == "main"
        assert repo.read("file1.txt") == "Working change"
        assert repo.read("shared.txt") == "Main version"
        assert repo.git.stash("list") == ""

    def test_conflict_on_current_branch(self, repo, bin):
        """Test that the current branch is restored if its rebase conflicts."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._branch(repo, "conflict")
        self._commit(repo, "shared.txt", "Branch version")
        repo.git.switch("--quiet", "main")
        self._commit(repo, "shared.txt", "Main version")
        repo.git.switch("--quiet", "conflict")
        old_conflict = self._tip(repo)
        repo.write("file1.txt", "Working change")
        repo.write("staged.txt", "Staged file")
        repo.git.add("staged.txt")
        status = repo.git.status("--porcelain")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "error: Rebasing 'conflict' onto 'main' causes conflicts." in (
            result.stderr
        )
        assert self._current(repo) == "conflict"
        assert self._tip(repo) == old_conflict
        assert repo.git.status("--porcelain") == status
        assert repo.git.stash("list") == ""

    def test_restore_untracked_file_that_a_branch_tracks(self, repo, bin):
        """Test that an untracked file does not stop a branch being rebased."""

        # Arrange.
        self._setup(repo)
        self._branch(repo, "tracked", "main~1")
        self._commit(repo, "tracked.txt")
        repo.git.switch("--quiet", "main")
        repo.write("tracked.txt", "Untracked file")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "success: Rebased 'tracked' onto 'main'" in result.stdout
        assert self._contains(repo, "tracked")
        assert repo.read("tracked.txt") == "Untracked file"
        assert repo.git.status("--porcelain") == "?? tracked.txt"
        assert repo.git.stash("list") == ""
        assert self._current(repo) == "main"

    def test_rejected_branch_fails_others_rebased(self, repo, bin):
        """Test that a branch that Git refuses to rebase fails on its own."""

        # Arrange.
        self._setup(repo)
        self._branch(repo, "blocked", "feature")
        repo.git.switch("--quiet", "main")
        hook = os.path.join(repo.path(".git"), "hooks", "pre-rebase")
        with open(hook, "w") as f:
            f.write(
                '#!/bin/sh\n[ "$2" != blocked ] || { echo "Blocked." >&2; exit 1; }\n'
            )
        os.chmod(hook, 0o755)
        old_blocked = self._tip(repo, "blocked")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout.startswith("success: Rebased 'feature' onto 'main'")
        assert result.stderr.startswith("Blocked.\n")
        assert result.stderr.endswith(
            "error: Failed to rebase 'blocked' onto 'main'.\n"
            "Branch 'blocked' was not changed.\n"
        )
        assert self._tip(repo, "blocked") == old_blocked
        assert self._contains(repo, "feature")
        assert not self._rebase_in_progress(repo)
        assert self._current(repo) == "main"

    def test_warn_about_pushed_commits(self, repo, bin):
        """Test that a warning is shown for rewritten commits already pushed."""

        # Arrange.
        self._setup(repo)
        repo.git.update_ref("refs/remotes/origin/feature", "feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "success: Rebased 'feature' onto 'main'" in result.stdout
        assert result.stderr == (
            "warning: Branch 'feature' had commits that were already pushed.\n"
            "Force-push 'feature' to replace them, eg. by switching to it and "
            "running 'git up --force'.\n"
        )

    def test_reject_unknown_base(self, repo, bin):
        """Test that a base branch that does not exist is rejected."""

        # Arrange.
        self._setup(repo)
        old_feature = self._tip(repo, "feature")

        # Act.
        result = repo.run(bin, "nope")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Branch 'nope' does not exist.\n"
            "Run 'git branch --all' to list the local and remote-tracking "
            "branches.\n"
        )
        assert self._tip(repo, "feature") == old_feature

    def test_reject_no_default_branch(self, repo, bin):
        """Test that the command fails if the default branch is unknown."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.branch("--move", "main", "trunk")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "error: Cannot determine the default branch." in result.stderr

    def test_reject_detached_head(self, repo, bin):
        """Test that the command fails if HEAD is detached."""

        # Arrange.
        self._setup(repo)
        repo.git.switch("--quiet", "--detach", "main")
        old_feature = self._tip(repo, "feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "error: HEAD is detached, so no branch is checked out." in (
            result.stderr
        )
        assert self._tip(repo, "feature") == old_feature

    def test_reject_unborn_branch(self, repo, bin):
        """Test that the command fails on a branch with no commits."""

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "error: Branch 'main' has no commits yet." in result.stderr

    def test_reject_merge_in_progress(self, repo, bin):
        """Test that the command fails while a merge is in progress."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._branch(repo, "feature")
        self._commit(repo, "shared.txt", "Branch version")
        repo.git.switch("--quiet", "main")
        self._commit(repo, "shared.txt", "Main version")
        repo.git.merge("feature", with_exceptions=False)
        old_feature = self._tip(repo, "feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: A merge is in progress.\n"
            "Finish the merge, or abort it with 'git merge --abort', then try "
            "again.\n"
        )
        assert self._tip(repo, "feature") == old_feature

    def test_reject_bisect_in_progress(self, repo, bin):
        """Test that the command fails while a bisect is in progress."""

        # Arrange.
        self._setup(repo)
        repo.git.bisect("start")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: A bisect is in progress.\n"
            "Finish the bisect with 'git bisect reset', then try again.\n"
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
        assert "error: Not inside a Git repository." in result.stderr

    def test_reject_bare_repository(self, repo, bin):
        """Test that the command fails in a bare repository."""

        # Arrange.
        bare_dir = tempfile.mkdtemp()
        GitRepo.init(bare_dir, bare=True)

        # Act.
        result = repo.run(bin, cwd=bare_dir)

        # Assert.
        assert result.returncode == 1
        assert "error: Not inside a Git working tree." in result.stderr

    # Argument validation.

    def test_reject_unexpected_argument(self, repo, bin):
        """Test that a second positional argument is rejected, before any rebase."""

        # Arrange.
        self._setup(repo)
        old_feature = self._tip(repo, "feature")

        # Act.
        result = repo.run(bin, "main", "feature")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Unexpected argument 'feature'.\n"
            "Try 'git rebase-all --help' for more information.\n"
        )
        assert self._tip(repo, "feature") == old_feature

    def test_reject_unknown_option(self, repo, bin):
        """Test that unknown options are rejected, in any position."""

        # Arrange.
        self._setup(repo)
        old_feature = self._tip(repo, "feature")

        for args in (["--bogus"], ["--bogus", "main"], ["main", "--bogus"], ["-f"]):
            bogus = next(arg for arg in args if arg.startswith("-"))

            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                f"error: Unknown option '{bogus}'.\n"
                "Try 'git rebase-all --help' for more information.\n"
            )
            assert self._tip(repo, "feature") == old_feature

    def test_reject_empty_base(self, repo, bin):
        """Test that an empty base branch name is rejected."""

        # Arrange.
        self._setup(repo)

        # Act.
        result = repo.run(bin, "")

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: Branch name cannot be empty.\n"
            "Try 'git rebase-all --help' for more information.\n"
        )

    def test_help(self, repo, bin):
        """Test that --help prints usage instructions."""

        for flag in ("--help", "-h"):
            # Act.
            result = repo.run(bin, flag)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git rebase-all [<base>] [--no-color]" in result.stdout
            assert "--no-color  Disable colored output." in result.stdout

    def test_help_beats_usage_errors(self, repo, bin):
        """Test that --help beats usage errors, in any position."""

        for args in (["--bogus", "--help"], ["-h", "--bogus"], ["a", "b", "-h"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git rebase-all" in result.stdout

    def test_help_changes_nothing(self, repo, bin):
        """Test that --help does not rebase anything."""

        # Arrange.
        self._setup(repo)
        old_feature = self._tip(repo, "feature")

        # Act.
        result = repo.run(bin, "main", "--help")

        # Assert.
        assert result.returncode == 0
        assert self._tip(repo, "feature") == old_feature

    # Color.

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR enables color when output is not a TTY."""

        # Arrange.
        self._setup(repo)
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert "\033[" in result.stdout

    @pytest.mark.parametrize(
        "args",
        [("--no-color",), ("--no-color", "--no-color"), ("main", "--no-color")],
    )
    def test_no_color_flag(self, repo, bin, args):
        """Test that --no-color disables color, even when FORCE_COLOR is set."""

        # Arrange.
        self._setup(repo)
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, *args, env=env)

        # Assert.
        assert result.returncode == 0
        assert "success: Rebased 'feature' onto 'main'" in result.stdout
        assert "\033[" not in result.stdout
        assert "\033[" not in result.stderr

    def test_no_color_flag_on_error(self, repo, bin):
        """Test that --no-color disables color in error output."""

        # Arrange.
        self._setup(repo)
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "nope", "--no-color", env=env)

        # Assert.
        assert result.returncode == 1
        assert "error: Branch 'nope' does not exist." in result.stderr
        assert "\033[" not in result.stderr

    @pytest.mark.parametrize(
        "args", [("--bogus", "--no-color"), ("--no-color", "--bogus")]
    )
    def test_no_color_flag_with_usage_error(self, repo, bin, args):
        """Test that --no-color applies to a usage error, in any position."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, *args, env=env)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: Unknown option '--bogus'.\n"
            "Try 'git rebase-all --help' for more information.\n"
        )
