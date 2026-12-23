"""
Test suite for the git-down command.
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


class TestGitDown:
    """Test cases for the git-down command."""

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

    def _teammate_commit(self, teammate, filename, content=None, push=True):
        """Commit a file as the teammate, and push it."""

        path = os.path.join(teammate.working_dir, filename)
        with open(path, "w") as f:
            f.write(content or f"Teammate's {filename}")
        teammate.git.add(filename)
        teammate.git.commit("-m", f"teammate adds {filename}")
        if push:
            teammate.git.push("--quiet")

    def _tip(self, repo, ref="HEAD"):
        """Get the full hash of the commit that a ref points to."""

        return repo.git.rev_parse(f"{ref}^{{commit}}")

    def _short(self, repo, ref="HEAD"):
        """Get the short hash of the commit that a ref points to."""

        return repo.git.rev_parse("--short", f"{ref}^{{commit}}")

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

    # Pulling.

    def test_fast_forward(self, repo, bin):
        """Test that new upstream commits are pulled into the current branch."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
        self._teammate_commit(teammate, "file3.txt")
        old_tip = self._short(repo)
        new_tip = teammate.git.rev_parse("--short", "HEAD")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            f"success: Pulled 2 commits from 'origin/main' into 'main' "
            f"({old_tip}..{new_tip}).\n"
        )
        assert result.stderr == ""
        assert self._tip(repo) == teammate.git.rev_parse("HEAD")
        assert repo.read("file3.txt") == "Teammate's file3.txt"

    def test_fast_forward_one_commit(self, repo, bin):
        """Test that a single pulled commit is counted in the singular."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "success: Pulled 1 commit from 'origin/main' into 'main'" in (
            result.stdout
        )

    def test_rebase_local_commits(self, repo, bin):
        """Test that local commits are rebased on top of the upstream commits."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
        self._commit(repo, "local1.txt")
        self._commit(repo, "local2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "success: Pulled 1 commit from 'origin/main' into 'main'" in (
            result.stdout
        )
        assert "2 local commits were rebased on top of them." in result.stdout
        assert repo.git.rev_list("--count", "--merges", "HEAD") == "0"
        assert repo.git.rev_list("--count", "HEAD") == "4"
        assert self._tip(repo, "HEAD~2") == teammate.git.rev_parse("HEAD")
        assert repo.git.log("-1", "--format=%s") == "add local2.txt"

    def test_rebase_one_local_commit(self, repo, bin):
        """Test that a single rebased local commit is counted in the singular."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
        self._commit(repo, "local.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "1 local commit was rebased on top of them." in result.stdout
        assert self._tip(repo, "HEAD~1") == teammate.git.rev_parse("HEAD")

    def test_rebase_ignores_pull_rebase_setting(self, repo, bin):
        """Test that the branch is rebased, never merged, whatever the config."""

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
        assert repo.git.rev_list("--count", "--merges", "HEAD") == "0"

    def test_already_up_to_date(self, repo, bin):
        """Test that nothing changes if there are no new upstream commits."""

        # Arrange.
        self._setup(repo)
        head = self._tip(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "Already up to date. Branch 'main' contains 'origin/main'.\n"
        )
        assert self._tip(repo) == head

    def test_local_branch_ahead(self, repo, bin):
        """Test that unpushed local commits are kept as they are."""

        # Arrange.
        self._setup(repo)
        self._commit(repo, "local.txt")
        head = self._tip(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "Already up to date." in result.stdout
        assert self._tip(repo) == head

    def test_uncommitted_changes_are_kept(self, repo, bin):
        """Test that staged, working, and untracked changes are kept."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
        self._commit(repo, "local.txt")
        repo.write("file1.txt", "Working change")
        repo.write("staged.txt", "Staged file")
        repo.git.add("staged.txt")
        repo.write("untracked.txt", "Untracked file")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._tip(repo, "HEAD~1") == teammate.git.rev_parse("HEAD")
        assert repo.read("file1.txt") == "Working change"
        assert repo.read("staged.txt") == "Staged file"
        assert repo.read("untracked.txt") == "Untracked file"
        assert "A  staged.txt" in self._status(repo)
        assert self._stash_count(repo) == 0

    def test_staged_modifications_stay_staged(self, repo, bin):
        """Test that staged changes to tracked files are restored as staged."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._commit(repo, "file2.txt")
        repo.git.push("--quiet")
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file3.txt")
        repo.write("file1.txt", "Staged change")
        repo.git.add("file1.txt")
        repo.write("file1.txt", "Staged change, then a working change")
        repo.write("file2.txt", "Working change")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stderr == ""
        assert self._tip(repo) == teammate.git.rev_parse("HEAD")
        assert self._status(repo) == "MM file1.txt\n M file2.txt"
        assert repo.git.show(":file1.txt") == "Staged change"
        assert repo.read("file1.txt") == "Staged change, then a working change"
        assert self._stash_count(repo) == 0

    def test_already_up_to_date_with_uncommitted_changes(self, repo, bin):
        """Test that uncommitted changes are not stashed if there is nothing to pull."""

        # Arrange.
        self._setup(repo)
        repo.write("file1.txt", "Staged change")
        repo.git.add("file1.txt")
        repo.write("untracked.txt", "Untracked file")
        status = self._status(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "Already up to date." in result.stdout
        assert self._status(repo) == status
        assert repo.git.stash("list") == ""
        assert repo.git.reflog("show", "refs/stash", with_exceptions=False) == ""

    def test_existing_stash_is_untouched(self, repo, bin):
        """Test that existing stash entries are not popped."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.write("file1.txt", "Stashed change")
        repo.git.stash("push")
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._stash_count(repo) == 1
        assert self._status(repo) == ""

    def test_prune_deleted_remote_branches(self, repo, bin):
        """Test that remote-tracking branches deleted from the remote are pruned."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.git.push("--quiet", "origin", "main:old-feature")
        teammate = self._teammate(remote_dir)
        teammate.git.push("--quiet", "origin", "--delete", "old-feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "origin/old-feature" not in repo.git.branch("--remotes")

    def test_upstream_with_different_name(self, repo, bin):
        """Test that the tracked upstream branch is used, whatever its name."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.git.switch("--quiet", "-c", "feature", "--track", "origin/main")
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "Pulled 1 commit from 'origin/main' into 'feature'" in result.stdout
        assert self._tip(repo) == teammate.git.rev_parse("HEAD")

    def test_upstream_on_other_remote(self, repo, bin):
        """Test that the upstream's own remote is used, not the default remote."""

        # Arrange.
        self._setup(repo)
        other_dir = self._add_remote(repo, "fork")
        repo.git.push("--quiet", "--set-upstream", "fork", "main")
        teammate = self._teammate(other_dir)
        self._teammate_commit(teammate, "file2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "Pulled 1 commit from 'fork/main' into 'main'" in result.stdout
        assert self._tip(repo) == teammate.git.rev_parse("HEAD")

    def test_local_upstream_branch(self, repo, bin):
        """Test that a local upstream branch is rebased onto, without fetching."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.switch("--quiet", "-c", "feature", "--track", "main")
        self._commit(repo, "feature.txt")
        repo.git.switch("--quiet", "main")
        self._commit(repo, "file2.txt")
        repo.git.switch("--quiet", "feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "Pulled 1 commit from 'main' into 'feature'" in result.stdout
        assert "1 local commit was rebased on top of them." in result.stdout
        assert self._tip(repo, "HEAD~1") == self._tip(repo, "main")

    def test_branch_shadowed_by_tag(self, repo, bin):
        """Test that the upstream branch is used, not a tag with the same name."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.git.tag("origin/main")
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._tip(repo) == teammate.git.rev_parse("HEAD")

    def test_run_from_subdirectory(self, repo, bin):
        """Test that the command works from a subdirectory."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.mkdir("sub")
        self._commit(repo, "sub/file.txt")
        repo.git.push("--quiet")
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")

        # Act.
        result = repo.run(bin, cwd=repo.path("sub"))

        # Assert.
        assert result.returncode == 0
        assert self._tip(repo) == teammate.git.rev_parse("HEAD")

    # Pulling without an upstream branch.

    def test_no_upstream_falls_back_on_origin(self, repo, bin):
        """Test that the same-named branch on origin is used, without tracking it."""

        # Arrange.
        remote_dir = self._setup(repo, track=False)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout.startswith(
            "Branch 'main' has no upstream branch, so pulling from 'origin/main'.\n"
            "success: Pulled 1 commit from 'origin/main' into 'main'"
        )
        assert self._tip(repo) == teammate.git.rev_parse("HEAD")
        assert (
            repo.git.config("--get", "branch.main.merge", with_exceptions=False) == ""
        )

    def test_no_upstream_uses_default_remote_name(self, repo, bin):
        """Test that GITEX_DEFAULT_REMOTE_NAME names the remote to fall back on."""

        # Arrange.
        self._commit(repo, "file1.txt")
        remote_dir = self._add_remote(repo, "upstream")
        repo.git.push("--quiet", "upstream", "main")
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
        env = {**os.environ, "GITEX_DEFAULT_REMOTE_NAME": "upstream"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert "pulling from 'upstream/main'" in result.stdout
        assert self._tip(repo) == teammate.git.rev_parse("HEAD")

    def test_reject_no_upstream_and_no_remote(self, repo, bin):
        """Test that the command fails if there is no upstream and no origin."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr.startswith(
            "error: Branch 'main' has no upstream branch, "
            "and there is no remote 'origin'.\n"
        )
        assert "git branch --set-upstream-to" in result.stderr

    def test_reject_no_upstream_and_no_remote_branch(self, repo, bin):
        """Test that the command fails if origin has no branch of the same name."""

        # Arrange.
        self._setup(repo)
        repo.git.switch("--quiet", "-c", "feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert (
            "error: Branch 'feature' has no upstream branch, "
            "and remote 'origin' has no branch 'feature'." in result.stderr
        )
        assert "git push --set-upstream origin feature" in result.stderr

    # Failures.

    def test_reject_conflicts(self, repo, bin):
        """Test that a conflicting rebase is aborted, and nothing is changed."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file1.txt", "Teammate's change")
        self._commit(repo, "file1.txt", "Local change")
        repo.write("other.txt", "Untracked file")
        repo.write("staged.txt", "Staged file")
        repo.git.add("staged.txt")
        repo.write("file1.txt", "Staged change")
        repo.git.add("file1.txt")
        repo.write("file1.txt", "Working change")
        head = self._tip(repo)
        status = self._status(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: Rebasing 'main' onto 'origin/main' causes conflicts.\n"
            "  file1.txt\n"
            "Nothing was changed. To resolve the conflicts by hand, "
            "run 'git pull --rebase'.\n"
        )
        assert self._tip(repo) == head
        assert not self._rebase_in_progress(repo)
        assert self._status(repo) == status
        assert repo.git.show(":file1.txt") == "Staged change"
        assert repo.read("file1.txt") == "Working change"
        assert self._stash_count(repo) == 0
        assert self._tip(repo, "origin/main") == teammate.git.rev_parse("HEAD")

    def test_uncommitted_changes_conflict(self, repo, bin):
        """Test that conflicting uncommitted changes are saved in the stash."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file1.txt", "Teammate's change")
        repo.write("file1.txt", "Working change")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "success: Pulled 1 commit" in result.stdout
        assert result.stderr == (
            "warning: Your uncommitted changes conflict with the pulled commits, "
            "and were kept in the stash.\n"
            "Resolve the conflicts in the working tree, then drop the stash entry "
            "with 'git stash drop'.\n"
        )
        assert self._tip(repo) == teammate.git.rev_parse("HEAD")
        assert self._stash_count(repo) == 1
        assert "<<<<<<<" in repo.read("file1.txt")
        assert not self._rebase_in_progress(repo)

    def test_staged_changes_conflict(self, repo, bin):
        """Test that staged changes that conflict are kept in the stash."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file1.txt", "Teammate's change")
        repo.write("file1.txt", "Staged change")
        repo.git.add("file1.txt")
        repo.write("file1.txt", "Content of file1.txt")
        repo.write("file2.txt", "Working change")
        repo.git.add("file2.txt")
        repo.write("file2.txt", "Working change, unstaged")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "success: Pulled 1 commit" in result.stdout
        assert result.stderr == (
            "warning: Your staged changes conflict with the pulled commits, "
            "and were kept in the stash.\n"
            "Your working changes were restored, but not your staged changes. "
            "Drop the stash entry with 'git stash drop' once you no longer need it.\n"
        )
        assert self._tip(repo) == teammate.git.rev_parse("HEAD")
        assert repo.read("file1.txt") == "Teammate's change"
        assert repo.read("file2.txt") == "Working change, unstaged"
        assert repo.git.show(":file1.txt") == "Teammate's change"
        assert self._stash_count(repo) == 1
        assert repo.git.show("stash@{0}^2:file1.txt") == "Staged change"

    def test_reject_overwriting_untracked_file(self, repo, bin):
        """Test that an untracked file is not overwritten by a pulled file."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
        repo.write("file2.txt", "Untracked file")
        repo.write("file1.txt", "Staged change")
        repo.git.add("file1.txt")
        head = self._tip(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "error: Failed to rebase 'main' onto 'origin/main'." in result.stderr
        assert "\tfile2.txt" in result.stderr
        assert "Nothing was changed." in result.stderr
        assert self._tip(repo) == head
        assert repo.read("file2.txt") == "Untracked file"
        assert self._status(repo) == "M  file1.txt\n?? file2.txt"
        assert self._stash_count(repo) == 0
        assert not self._rebase_in_progress(repo)

    def test_reject_upstream_gone(self, repo, bin):
        """Test that the command fails if the upstream branch was deleted."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.git.switch("--quiet", "-c", "feature")
        repo.git.push("--quiet", "--set-upstream", "origin", "feature")
        teammate = self._teammate(remote_dir)
        teammate.git.push("--quiet", "origin", "--delete", "feature")
        head = self._tip(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: The upstream branch 'origin/feature' no longer exists.\n"
            "Push the branch again, or stop tracking it with "
            "'git branch --unset-upstream'.\n"
        )
        assert self._tip(repo) == head

    def test_reject_fetch_failure(self, repo, bin):
        """Test that the command fails, changing nothing, if the fetch fails."""

        # Arrange.
        remote_dir = self._setup(repo)
        shutil.rmtree(remote_dir)
        head = self._tip(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "fatal:" in result.stderr
        assert "error: Failed to fetch from remote 'origin'." in result.stderr
        assert "git remote -v" in result.stderr
        assert self._tip(repo) == head

    def test_reject_fetch_failure_without_upstream(self, repo, bin):
        """Test that a failed fetch from the default remote is reported."""

        # Arrange.
        remote_dir = self._setup(repo, track=False)
        shutil.rmtree(remote_dir)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "error: Failed to fetch from remote 'origin'." in result.stderr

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

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "error: Branch 'main' has no commits yet." in result.stderr

    def test_reject_merge_in_progress(self, repo, bin):
        """Test that the command fails during a merge."""

        # Arrange.
        self._setup(repo)
        repo.git.switch("--quiet", "-c", "conflict")
        self._commit(repo, "file1.txt", "Conflicting change")
        repo.git.switch("--quiet", "main")
        self._commit(repo, "file1.txt", "Local change")
        try:
            repo.git.merge("conflict")
        except Exception:
            pass
        head = self._tip(repo)

        # Act.
        result = repo.run(bin)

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
        """Test that positional arguments are rejected, before anything is fetched."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
        head = self._tip(repo)

        # Act.
        result = repo.run(bin, "origin", "main")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Unexpected argument 'origin'.\n"
            "Try 'git down --help' for more information.\n"
        )
        assert self._tip(repo) == head
        assert self._tip(repo, "origin/main") == head

    def test_reject_unknown_option(self, repo, bin):
        """Test that unknown options are rejected, in any position."""

        for args in (["--bogus"], ["--bogus", "extra"], ["extra", "--bogus"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            first = "--bogus" if args[0] == "--bogus" else "extra"
            assert result.stderr.startswith("error: ")
            assert f"'{first}'" in result.stderr
            assert "git down --help" in result.stderr

    def test_help(self, repo, bin):
        """Test that --help prints usage instructions."""

        for flag in ("--help", "-h"):
            # Act.
            result = repo.run(bin, flag)

            # Assert.
            assert result.returncode == 0
            assert "Usage: git down [--no-color]" in result.stdout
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
            assert "Usage: git down" in result.stdout

    def test_help_changes_nothing(self, repo, bin):
        """Test that --help does not fetch or pull."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
        head = self._tip(repo)

        # Act.
        result = repo.run(bin, "--help")

        # Assert.
        assert result.returncode == 0
        assert self._tip(repo) == head
        assert self._tip(repo, "origin/main") == head

    # Color.

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR enables color when output is not a TTY."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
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
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, *args, env=env)

        # Assert.
        assert result.returncode == 0
        assert "success: Pulled 1 commit from 'origin/main' into 'main'" in (
            result.stdout
        )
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
            "Try 'git down --help' for more information.\n"
        )
