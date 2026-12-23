"""
Test suite for the git-sync command.
"""

import os
import shutil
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
    monkeypatch.delenv("GITEX_DEFAULT_REMOTE_NAME", raising=False)


class TestGitSync:
    """Test cases for the git-sync command."""

    def _commit(self, repo, filename, content=None):
        """Commit a file on the checked-out branch."""

        repo.write(filename, content or f"Content of {filename}")
        repo.git.add(filename)
        repo.git.commit("-m", f"add {filename}")

    def _add_remote(self, repo, name="origin"):
        """Add a throwaway bare remote, and return its path."""

        remote_dir = tempfile.mkdtemp()
        GitRepo.init(remote_dir, bare=True, initial_branch="main")
        repo.git.remote("add", name, remote_dir)
        return remote_dir

    def _setup(self, repo, track=True):
        """
        Make an initial commit on main, and push it to a new `origin` remote,
        tracking it unless told otherwise. Return the remote's path.
        """

        self._commit(repo, "file1.txt")
        remote_dir = self._add_remote(repo)
        if track:
            repo.git.push("--quiet", "--set-upstream", "origin", "main")
        else:
            repo.git.push("--quiet", "origin", "main")
        return remote_dir

    def _teammate(self, remote_dir, branch="main"):
        """Clone the remote into a second repository, acting as a teammate."""

        clone_dir = tempfile.mkdtemp()
        teammate = GitRepo.clone_from(remote_dir, clone_dir, branch=branch)
        teammate.git.config("--local", "user.name", "Jane Doe")
        teammate.git.config("--local", "user.email", "jane.doe@example.com")
        return teammate

    def _teammate_commit(self, teammate, filename, content=None):
        """Commit a file as the teammate, and push it."""

        path = os.path.join(teammate.working_dir, filename)
        with open(path, "w") as f:
            f.write(content or f"Teammate's {filename}")
        teammate.git.add(filename)
        teammate.git.commit("-m", f"teammate adds {filename}")
        teammate.git.push("--quiet")

    def _reject_pushes(self, remote_dir):
        """Install a hook in the remote that refuses every push."""

        hook = os.path.join(remote_dir, "hooks", "pre-receive")
        with open(hook, "w") as f:
            f.write("#!/bin/sh\necho 'Pushes are frozen.' >&2\nexit 1\n")
        os.chmod(hook, 0o755)

    def _remote_tip(self, remote_dir, branch="main"):
        """Get the full hash of a branch's tip in the remote, or None."""

        remote = GitRepo(remote_dir)
        return (
            remote.git.rev_parse(
                "-q", "--verify", f"refs/heads/{branch}", with_exceptions=False
            )
            or None
        )

    def _remote_tags(self, remote_dir):
        """List the tags in the remote."""

        return GitRepo(remote_dir).git.tag("--list").splitlines()

    def _tip(self, repo, ref="HEAD"):
        """Get the full hash of the commit that a ref points to."""

        return repo.git.rev_parse(f"{ref}^{{commit}}")

    def _short(self, repo, ref="HEAD"):
        """Get the short hash of the commit that a ref points to."""

        return repo.git.rev_parse("--short", f"{ref}^{{commit}}")

    def _upstream(self, repo, branch="main"):
        """Get the short name of a branch's upstream branch, or ''."""

        return repo.git.for_each_ref(
            "--format=%(upstream:short)", f"refs/heads/{branch}"
        )

    def _status(self, repo):
        """Get the porcelain status of the working tree."""

        return repo.git.status("--porcelain")

    def _rebase_in_progress(self, repo):
        """Check whether a rebase is in progress."""

        return any(
            os.path.isdir(repo.path(repo.git.rev_parse("--git-path", name)))
            for name in ("rebase-merge", "rebase-apply")
        )

    def _stash_count(self, repo):
        """Count the entries in the stash list."""

        stashes = repo.git.stash("list")
        return len(stashes.splitlines()) if stashes else 0

    # Syncing with the upstream branch.

    def test_already_in_sync(self, repo, bin):
        """Test that nothing is changed if the branches are in sync."""

        # Arrange.
        remote_dir = self._setup(repo)
        head = self._tip(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "Already up to date. Branch 'main' is in sync with 'origin/main'.\n"
        )
        assert result.stderr == ""
        assert self._tip(repo) == head
        assert self._remote_tip(remote_dir) == head

    def test_behind_only(self, repo, bin):
        """Test that new upstream commits are pulled, and nothing is pushed."""

        # Arrange.
        remote_dir = self._setup(repo)
        old_tip = self._short(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
        self._teammate_commit(teammate, "file3.txt")
        new_tip = teammate.git.rev_parse("--short", "HEAD")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "success: Pulled 2 commits from 'origin/main' into 'main' "
            f"({old_tip}..{new_tip}).\n"
        )
        assert result.stderr == ""
        assert self._tip(repo) == teammate.git.rev_parse("HEAD")
        assert self._remote_tip(remote_dir) == self._tip(repo)

    def test_ahead_only(self, repo, bin):
        """Test that new local commits are pushed, and nothing is pulled."""

        # Arrange.
        remote_dir = self._setup(repo)
        old_tip = self._short(repo)
        self._commit(repo, "file2.txt")
        new_tip = self._short(repo)
        head = self._tip(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "success: Pushed 1 commit from 'main' to 'origin/main' "
            f"({old_tip}..{new_tip}).\n"
        )
        assert result.stderr == ""
        assert self._tip(repo) == head
        assert self._remote_tip(remote_dir) == head
        assert self._tip(repo, "origin/main") == head

    def test_diverged(self, repo, bin):
        """Test that local commits are rebased onto upstream commits, then pushed."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
        teammate_tip = teammate.git.rev_parse("HEAD")
        teammate_short = teammate.git.rev_parse("--short", "HEAD")
        self._commit(repo, "local1.txt")
        self._commit(repo, "local2.txt")
        old_tip = self._short(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        new_tip = self._short(repo)
        assert result.returncode == 0
        assert result.stdout == (
            "success: Pulled 1 commit from 'origin/main' into 'main' "
            f"({old_tip}..{new_tip}).\n"
            "2 local commits were rebased on top of them.\n"
            "success: Pushed 2 commits from 'main' to 'origin/main' "
            f"({teammate_short}..{new_tip}).\n"
        )
        assert result.stderr == ""
        assert repo.git.rev_list("--count", "--merges", "HEAD") == "0"
        assert self._tip(repo, "HEAD~2") == teammate_tip
        assert repo.git.log("-1", "--format=%s") == "add local2.txt"
        assert self._remote_tip(remote_dir) == self._tip(repo)

    def test_diverged_ignores_pull_rebase_setting(self, repo, bin):
        """Test that no merge commit is made, whatever the pull.rebase setting."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.git.config("--local", "pull.rebase", "false")
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
        self._commit(repo, "local.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "1 local commit was rebased on top of them." in result.stdout
        assert repo.git.rev_list("--count", "--merges", "HEAD") == "0"
        assert self._remote_tip(remote_dir) == self._tip(repo)

    def test_uncommitted_changes_are_kept(self, repo, bin):
        """Test that uncommitted changes are restored, and never pushed."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.write("file1.txt", "Stashed change")
        repo.git.stash("push")
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
        self._commit(repo, "local.txt")
        repo.write("file1.txt", "Staged change")
        repo.git.add("file1.txt")
        repo.write("file1.txt", "Staged change, then a working change")
        repo.write("staged.txt", "Staged file")
        repo.git.add("staged.txt")
        repo.write("untracked.txt", "Untracked file")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stderr == ""
        assert self._status(repo) == "MM file1.txt\nA  staged.txt\n?? untracked.txt"
        assert repo.git.show(":file1.txt") == "Staged change"
        assert repo.read("file1.txt") == "Staged change, then a working change"
        assert self._stash_count(repo) == 1
        assert repo.git.show("stash@{0}:file1.txt") == "Stashed change"
        assert self._remote_tip(remote_dir) == self._tip(repo)
        remote_files = GitRepo(remote_dir).git.ls_tree("--name-only", "main")
        assert remote_files.splitlines() == ["file1.txt", "file2.txt", "local.txt"]
        assert GitRepo(remote_dir).git.show("main:file1.txt") == (
            "Content of file1.txt"
        )

    def test_uncommitted_changes_conflict(self, repo, bin):
        """Test that conflicting uncommitted changes are kept in the stash."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file1.txt", "Teammate's change")
        self._commit(repo, "local.txt")
        repo.write("file1.txt", "Working change")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "success: Pulled 1 commit" in result.stdout
        assert "success: Pushed 1 commit" in result.stdout
        assert result.stderr == (
            "warning: Your uncommitted changes conflict with the pulled commits, "
            "and were kept in the stash.\n"
            "Resolve the conflicts in the working tree, then drop the stash entry "
            "with 'git stash drop'.\n"
        )
        assert self._stash_count(repo) == 1
        assert "<<<<<<<" in repo.read("file1.txt")
        assert self._remote_tip(remote_dir) == self._tip(repo)

    def test_push_annotated_tags(self, repo, bin):
        """Test that annotated tags on the pushed commits are pushed too."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._commit(repo, "file2.txt")
        repo.git.tag("-a", "v1.0.0", "-m", "Version 1.0.0")
        repo.git.tag("lightweight")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "success: Pushed 1 commit" in result.stdout
        assert result.stdout.endswith("Pushed 1 tag to 'origin': v1.0.0.\n")
        assert self._remote_tags(remote_dir) == ["v1.0.0"]

    def test_push_tags_only(self, repo, bin):
        """Test that a new annotated tag is pushed even if the branch is in sync."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.git.tag("-a", "v1.0.0", "-m", "Version 1.0.0")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: Pushed 1 tag to 'origin': v1.0.0.\n"
        assert self._remote_tags(remote_dir) == ["v1.0.0"]

    def test_upstream_with_different_name_on_other_remote(self, repo, bin):
        """Test that the tracked upstream branch is used, whatever its name and remote."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_remote(repo, "origin")
        other_dir = self._add_remote(repo, "other")
        repo.git.push("--quiet", "other", "main:trunk")
        repo.git.branch("--set-upstream-to=other/trunk")
        teammate = self._teammate(other_dir, branch="trunk")
        self._teammate_commit(teammate, "file2.txt")
        self._commit(repo, "local.txt")
        env = {**os.environ, "GITEX_DEFAULT_REMOTE_NAME": "origin"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert "success: Pulled 1 commit from 'other/trunk' into 'main'" in (
            result.stdout
        )
        assert "success: Pushed 1 commit from 'main' to 'other/trunk'" in (
            result.stdout
        )
        assert self._remote_tip(other_dir, "trunk") == self._tip(repo)
        assert self._remote_tip(other_dir, "main") is None
        assert self._upstream(repo) == "other/trunk"

    def test_run_from_subdirectory(self, repo, bin):
        """Test that the command works from a subdirectory of the working tree."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.mkdir("sub")
        self._commit(repo, "sub/file2.txt")

        # Act.
        result = repo.run(bin, cwd=repo.path("sub"))

        # Assert.
        assert result.returncode == 0
        assert self._remote_tip(remote_dir) == self._tip(repo)

    # Syncing a branch with no upstream branch.

    def test_no_upstream_pushes_new_branch(self, repo, bin):
        """Test that a new branch is pushed, and set to track the remote branch."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.git.switch("--quiet", "-c", "feature")
        self._commit(repo, "file2.txt")
        self._commit(repo, "file3.txt")
        short_tip = self._short(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "Branch 'feature' has no upstream branch, so syncing with "
            "'origin/feature'.\n"
            "success: Pushed 2 commits from 'feature' to new branch "
            f"'origin/feature' ({short_tip}).\n"
            "Branch 'feature' now tracks 'origin/feature'.\n"
        )
        assert result.stderr == ""
        assert self._remote_tip(remote_dir, "feature") == self._tip(repo)
        assert self._upstream(repo, "feature") == "origin/feature"

    def test_no_upstream_existing_remote_branch(self, repo, bin):
        """Test that a branch with no upstream is synced with its namesake."""

        # Arrange.
        remote_dir = self._setup(repo, track=False)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
        self._commit(repo, "local.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout.startswith(
            "Branch 'main' has no upstream branch, so syncing with 'origin/main'.\n"
            "success: Pulled 1 commit from 'origin/main' into 'main'"
        )
        assert "success: Pushed 1 commit from 'main' to 'origin/main'" in (
            result.stdout
        )
        assert result.stdout.endswith("Branch 'main' now tracks 'origin/main'.\n")
        assert self._tip(repo, "HEAD~1") == teammate.git.rev_parse("HEAD")
        assert self._remote_tip(remote_dir) == self._tip(repo)
        assert self._upstream(repo) == "origin/main"

    def test_no_upstream_uses_default_remote_name(self, repo, bin):
        """Test that GITEX_DEFAULT_REMOTE_NAME names the default remote."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_remote(repo, "origin")
        upstream_dir = self._add_remote(repo, "upstream")
        env = {**os.environ, "GITEX_DEFAULT_REMOTE_NAME": "upstream"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert "so syncing with 'upstream/main'." in result.stdout
        assert self._remote_tip(upstream_dir) == self._tip(repo)
        assert self._upstream(repo) == "upstream/main"

    # Failures.

    def test_reject_conflicts(self, repo, bin):
        """Test that a conflicting pull is undone, and nothing is pushed."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file1.txt", "Teammate's change")
        self._commit(repo, "file1.txt", "Local change")
        self._commit(repo, "file2.txt")
        repo.write("untracked.txt", "Untracked file")
        repo.write("file2.txt", "Staged change")
        repo.git.add("file2.txt")
        repo.write("file2.txt", "Working change")
        head = self._tip(repo)
        status = self._status(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Rebasing 'main' onto 'origin/main' causes conflicts.\n"
            "  file1.txt\n"
            "Nothing was changed or pushed. To resolve the conflicts by hand, "
            "run 'git pull --rebase', then 'git sync' again.\n"
        )
        assert self._tip(repo) == head
        assert not self._rebase_in_progress(repo)
        assert self._status(repo) == status
        assert repo.git.show(":file2.txt") == "Staged change"
        assert repo.read("file2.txt") == "Working change"
        assert self._stash_count(repo) == 0
        assert self._remote_tip(remote_dir) == teammate.git.rev_parse("HEAD")

    def test_reject_push_failure_after_pull(self, repo, bin):
        """Test that a refused push is reported, and the pulled commits are kept."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
        teammate_tip = teammate.git.rev_parse("HEAD")
        self._commit(repo, "local.txt")
        self._reject_pushes(remote_dir)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "success: Pulled 1 commit from 'origin/main' into 'main'" in (
            result.stdout
        )
        assert "remote: Pushes are frozen." in result.stderr
        assert result.stderr.endswith(
            "error: Failed to push 'main' to 'origin/main' "
            "(pre-receive hook declined).\n"
            "The pulled commits were kept. Run 'git sync' to try again.\n"
        )
        assert "error: failed to push some refs" not in result.stderr
        assert self._tip(repo, "HEAD~1") == teammate_tip
        assert self._remote_tip(remote_dir) == teammate_tip

    def test_reject_push_failure(self, repo, bin):
        """Test that a refused push with nothing to pull is reported."""

        # Arrange.
        remote_dir = self._setup(repo)
        old_tip = self._tip(repo)
        self._commit(repo, "file2.txt")
        self._reject_pushes(remote_dir)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr.endswith(
            "error: Failed to push 'main' to 'origin/main' "
            "(pre-receive hook declined).\n"
            "Run 'git sync' to try again.\n"
        )
        assert self._remote_tip(remote_dir) == old_tip

    def test_reject_upstream_gone(self, repo, bin):
        """Test that the command fails if the upstream branch was deleted."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.git.switch("--quiet", "-c", "feature")
        repo.git.push("--quiet", "--set-upstream", "origin", "feature")
        teammate = self._teammate(remote_dir)
        teammate.git.push("--quiet", "origin", "--delete", "feature")
        self._commit(repo, "file2.txt")
        head = self._tip(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: The upstream branch 'origin/feature' no longer exists.\n"
            "To push the branch again, run 'git push origin HEAD:feature'. "
            "Or stop tracking it with 'git branch --unset-upstream'.\n"
        )
        assert self._tip(repo) == head
        assert self._remote_tip(remote_dir, "feature") is None

    def test_reject_local_upstream_branch(self, repo, bin):
        """Test that a branch that tracks a local branch is not changed."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._add_remote(repo)
        repo.git.switch("--quiet", "-c", "feature", "--track", "main")
        repo.git.switch("--quiet", "main")
        self._commit(repo, "file2.txt")
        repo.git.switch("--quiet", "feature")
        head = self._tip(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: Branch 'feature' tracks the local branch 'main', "
            "so there is no remote to sync with.\n"
            "Run 'git down' to pull from it. Or push the branch to a remote, and "
            "track that instead, with 'git push --set-upstream origin feature'.\n"
        )
        assert self._tip(repo) == head

    def test_reject_no_upstream_and_no_remote(self, repo, bin):
        """Test that the command fails if there is no remote to sync with."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert (
            "error: Branch 'main' has no upstream branch, and there is no "
            "remote 'origin'." in result.stderr
        )

    def test_reject_fetch_failure(self, repo, bin):
        """Test that the command fails, changing nothing, if the fetch fails."""

        # Arrange.
        remote_dir = self._setup(repo)
        shutil.rmtree(remote_dir)
        self._commit(repo, "file2.txt")
        head = self._tip(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "fatal:" in result.stderr
        assert "error: Failed to fetch from remote 'origin'." in result.stderr
        assert "git remote -v" in result.stderr
        assert self._tip(repo) == head

    def test_reject_detached_head(self, repo, bin):
        """Test that the command fails if HEAD is detached."""

        # Arrange.
        self._setup(repo)
        repo.git.switch("--quiet", "--detach")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "error: HEAD is detached, so no branch is checked out." in (
            result.stderr
        )

    def test_reject_no_commits(self, repo, bin):
        """Test that the command fails if the branch has no commits."""

        # Arrange.
        self._add_remote(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "error: Branch 'main' has no commits yet." in result.stderr

    def test_reject_merge_in_progress(self, repo, bin):
        """Test that the command fails during a merge."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.git.switch("--quiet", "-c", "conflict")
        self._commit(repo, "file1.txt", "Conflicting change")
        repo.git.switch("--quiet", "main")
        self._commit(repo, "file1.txt", "Local change")
        try:
            repo.git.merge("conflict")
        except Exception:
            pass

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "error: A merge is in progress." in result.stderr
        assert "git merge --abort" in result.stderr
        assert self._remote_tip(remote_dir) == self._tip(repo, "HEAD~1")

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
        """Test that positional arguments are rejected, before anything is synced."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._commit(repo, "file2.txt")
        old_tip = self._tip(repo, "HEAD~1")

        # Act.
        result = repo.run(bin, "origin", "main")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Unexpected argument 'origin'.\n"
            "Try 'git sync --help' for more information.\n"
        )
        assert self._remote_tip(remote_dir) == old_tip

    def test_reject_unknown_option(self, repo, bin):
        """Test that unknown options, including --force, are rejected, in any position."""

        for args in (["--force"], ["--bogus", "extra"], ["extra", "--bogus"], ["-f"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert result.stderr.startswith("error: ")
            assert f"'{args[0]}'" in result.stderr
            assert "git sync --help" in result.stderr

    def test_help(self, repo, bin):
        """Test that --help prints usage instructions."""

        for flag in ("--help", "-h"):
            # Act.
            result = repo.run(bin, flag)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git sync [--no-color]" in result.stdout
            assert "--no-color  Disable colored output." in result.stdout
            assert "GITEX_DEFAULT_REMOTE_NAME" in result.stdout

    def test_help_beats_usage_errors(self, repo, bin):
        """Test that --help beats usage errors, in any position."""

        for args in (["--bogus", "--help"], ["-h", "--bogus"], ["a", "b", "-h"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git sync" in result.stdout

    def test_help_changes_nothing(self, repo, bin):
        """Test that --help does not fetch, pull, or push."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
        self._commit(repo, "local.txt")
        head = self._tip(repo)
        tracking = self._tip(repo, "origin/main")

        # Act.
        result = repo.run(bin, "--help")

        # Assert.
        assert result.returncode == 0
        assert self._tip(repo) == head
        assert self._tip(repo, "origin/main") == tracking
        assert self._remote_tip(remote_dir) == teammate.git.rev_parse("HEAD")

    # Color.

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR enables color when output is not a TTY."""

        # Arrange.
        self._setup(repo)
        self._commit(repo, "file2.txt")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert "\033[" in result.stdout

    @pytest.mark.parametrize("args", [("--no-color",), ("--no-color", "--no-color")])
    def test_no_color_flag(self, repo, bin, args):
        """Test that --no-color disables color, even when FORCE_COLOR is set."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
        self._commit(repo, "local.txt")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, *args, env=env)

        # Assert.
        assert result.returncode == 0
        assert "success: Pulled 1 commit" in result.stdout
        assert "success: Pushed 1 commit" in result.stdout
        assert "\033[" not in result.stdout
        assert "\033[" not in result.stderr

    def test_no_color_flag_on_error(self, repo, bin):
        """Test that --no-color disables color in error output."""

        # Arrange.
        self._commit(repo, "file1.txt")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "--no-color", env=env)

        # Assert.
        assert result.returncode == 1
        assert "error: Branch 'main' has no upstream branch" in result.stderr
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
            "Try 'git sync --help' for more information.\n"
        )
