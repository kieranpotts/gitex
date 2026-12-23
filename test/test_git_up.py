"""
Test suite for the git-up command.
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


class TestGitUp:
    """Test cases for the git-up command."""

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

    # Pushing to the upstream branch.

    def test_push_new_commits(self, repo, bin):
        """Test that new commits are pushed to the upstream branch."""

        # Arrange.
        remote_dir = self._setup(repo)
        old_tip = self._short(repo)
        self._commit(repo, "file2.txt")
        self._commit(repo, "file3.txt")
        new_tip = self._short(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            f"success: Pushed 2 commits from 'main' to 'origin/main' "
            f"({old_tip}..{new_tip}).\n"
        )
        assert result.stderr == ""
        assert self._remote_tip(remote_dir) == self._tip(repo)
        assert self._tip(repo, "origin/main") == self._tip(repo)

    def test_push_one_commit(self, repo, bin):
        """Test that a single pushed commit is counted in the singular."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._commit(repo, "file2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "success: Pushed 1 commit from 'main' to 'origin/main'" in (
            result.stdout
        )
        assert self._remote_tip(remote_dir) == self._tip(repo)

    def test_already_up_to_date(self, repo, bin):
        """Test that nothing is pushed if there are no new commits."""

        # Arrange.
        remote_dir = self._setup(repo)
        head = self._tip(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "Already up to date. Branch 'main' has no new commits to push "
            "to 'origin/main'.\n"
        )
        assert result.stderr == ""
        assert self._remote_tip(remote_dir) == head

    def test_uncommitted_changes_are_ignored(self, repo, bin):
        """Test that uncommitted changes are left alone, and not pushed."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._commit(repo, "file2.txt")
        repo.write("file1.txt", "Working change")
        repo.write("staged.txt", "Staged file")
        repo.git.add("staged.txt")
        status = repo.git.status("--porcelain")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._remote_tip(remote_dir) == self._tip(repo)
        assert repo.git.status("--porcelain") == status

    def test_push_annotated_tags(self, repo, bin):
        """Test that annotated tags on the pushed commits are pushed too."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._commit(repo, "file2.txt")
        repo.git.tag("-a", "v1.0.0", "-m", "Version 1.0.0")
        self._commit(repo, "file3.txt")
        repo.git.tag("-a", "v1.1.0", "-m", "Version 1.1.0")
        repo.git.tag("lightweight")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout.endswith("Pushed 2 tags to 'origin': v1.0.0, v1.1.0.\n")
        assert "success: Pushed 2 commits" in result.stdout
        assert sorted(self._remote_tags(remote_dir)) == ["v1.0.0", "v1.1.0"]

    def test_push_tags_only(self, repo, bin):
        """Test that a new tag is pushed even if the branch is up to date."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.git.tag("-a", "v1.0.0", "-m", "Version 1.0.0")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "success: Pushed 1 tag to 'origin': v1.0.0.\n"
        assert self._remote_tags(remote_dir) == ["v1.0.0"]

    def test_nothing_to_push_when_behind(self, repo, bin):
        """Test that nothing is pushed if the branch is behind its upstream."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
        self._teammate_commit(teammate, "file3.txt")
        head = self._tip(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "Nothing to push. Branch 'main' is 2 commits behind 'origin/main'.\n"
        )
        assert "git pull --rebase" in result.stderr
        assert self._tip(repo) == head
        assert self._remote_tip(remote_dir) == teammate.git.rev_parse("HEAD")

    def test_upstream_with_different_name(self, repo, bin):
        """Test that the tracked upstream branch is pushed to, whatever its name."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.git.push("--quiet", "origin", "main:shared")
        repo.git.switch("--quiet", "-c", "feature", "--track", "origin/shared")
        self._commit(repo, "file2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "Pushed 1 commit from 'feature' to 'origin/shared'" in result.stdout
        assert self._remote_tip(remote_dir, "shared") == self._tip(repo)
        assert self._remote_tip(remote_dir, "feature") is None

    def test_upstream_on_other_remote(self, repo, bin):
        """Test that the upstream's own remote is used, not the default remote."""

        # Arrange.
        origin_dir = self._setup(repo)
        fork_dir = self._add_remote(repo, "fork")
        repo.git.push("--quiet", "--set-upstream", "fork", "main")
        self._commit(repo, "file2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "Pushed 1 commit from 'main' to 'fork/main'" in result.stdout
        assert self._remote_tip(fork_dir) == self._tip(repo)
        assert self._remote_tip(origin_dir) == self._tip(repo, "HEAD~1")

    def test_upstream_ignores_default_remote_name(self, repo, bin):
        """Test that a configured upstream wins over GITEX_DEFAULT_REMOTE_NAME."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._commit(repo, "file2.txt")
        env = {**os.environ, "GITEX_DEFAULT_REMOTE_NAME": "elsewhere"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert "to 'origin/main'" in result.stdout
        assert self._remote_tip(remote_dir) == self._tip(repo)

    def test_branch_shadowed_by_tag(self, repo, bin):
        """Test that Git pushes both the branch and its namesake annotated tag."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.git.tag("-a", "main", "-m", "Shadowing tag")
        self._commit(repo, "file2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._remote_tip(remote_dir) == self._tip(repo)
        assert self._remote_tags(remote_dir) == ["main"]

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

    def test_run_from_subdirectory(self, repo, bin):
        """Test that the command works from a subdirectory."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.mkdir("sub")
        self._commit(repo, "sub/file.txt")

        # Act.
        result = repo.run(bin, cwd=repo.path("sub"))

        # Assert.
        assert result.returncode == 0
        assert self._remote_tip(remote_dir) == self._tip(repo)

    # Pushing without an upstream branch.

    def test_no_upstream_pushes_new_branch(self, repo, bin):
        """Test that an untracked branch is pushed to origin, and tracked."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.git.switch("--quiet", "-c", "feature")
        self._commit(repo, "file2.txt")
        self._commit(repo, "file3.txt")
        tip = self._short(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "Branch 'feature' has no upstream branch, so pushing to "
            "'origin/feature'.\n"
            f"success: Pushed 2 commits from 'feature' to new branch "
            f"'origin/feature' ({tip}).\n"
            "Branch 'feature' now tracks 'origin/feature'.\n"
        )
        assert result.stderr == ""
        assert self._remote_tip(remote_dir, "feature") == self._tip(repo)
        assert self._upstream(repo, "feature") == "origin/feature"

    def test_no_upstream_pushes_branch_without_new_commits(self, repo, bin):
        """Test that a new branch with no commits of its own is pushed."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.git.switch("--quiet", "-c", "feature")
        tip = self._short(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert (
            f"success: Pushed 'feature' to new branch 'origin/feature' ({tip}).\n"
            in result.stdout
        )
        assert self._remote_tip(remote_dir, "feature") == self._tip(repo)

    def test_no_upstream_first_push(self, repo, bin):
        """Test that the first push to an empty remote counts every commit."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._commit(repo, "file2.txt")
        remote_dir = self._add_remote(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "Pushed 2 commits from 'main' to new branch 'origin/main'" in (
            result.stdout
        )
        assert self._remote_tip(remote_dir) == self._tip(repo)
        assert self._upstream(repo) == "origin/main"

    def test_no_upstream_existing_remote_branch(self, repo, bin):
        """Test that an existing same-named remote branch is pushed to, and tracked."""

        # Arrange.
        remote_dir = self._setup(repo, track=False)
        self._commit(repo, "file2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout.startswith(
            "Branch 'main' has no upstream branch, so pushing to 'origin/main'.\n"
            "success: Pushed 1 commit from 'main' to 'origin/main'"
        )
        assert result.stdout.endswith("Branch 'main' now tracks 'origin/main'.\n")
        assert self._remote_tip(remote_dir) == self._tip(repo)
        assert self._upstream(repo) == "origin/main"

    def test_no_upstream_up_to_date_sets_tracking(self, repo, bin):
        """Test that tracking is set even if there is nothing to push."""

        # Arrange.
        self._setup(repo, track=False)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "Already up to date." in result.stdout
        assert self._upstream(repo) == "origin/main"

    def test_no_upstream_uses_default_remote_name(self, repo, bin):
        """Test that GITEX_DEFAULT_REMOTE_NAME names the remote to push to."""

        # Arrange.
        self._commit(repo, "file1.txt")
        origin_dir = self._add_remote(repo)
        upstream_dir = self._add_remote(repo, "upstream")
        env = {**os.environ, "GITEX_DEFAULT_REMOTE_NAME": "upstream"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert "so pushing to 'upstream/main'" in result.stdout
        assert self._remote_tip(upstream_dir) == self._tip(repo)
        assert self._remote_tip(origin_dir) is None
        assert self._upstream(repo) == "upstream/main"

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
        assert "git remote add origin" in result.stderr

    def test_reject_no_upstream_and_diverged_remote_branch(self, repo, bin):
        """Test that a diverged same-named remote branch is not overwritten."""

        # Arrange.
        remote_dir = self._setup(repo, track=False)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
        self._commit(repo, "file3.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "error: Branch 'main' and 'origin/main' have diverged." in (
            result.stderr
        )
        assert self._remote_tip(remote_dir) == teammate.git.rev_parse("HEAD")
        assert self._upstream(repo) == ""

    # Force-pushing.

    def test_force_push_rewritten_commits(self, repo, bin):
        """Test that --force replaces commits that were rewritten locally."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._commit(repo, "file2.txt")
        repo.git.push("--quiet")
        old_tip = self._short(repo)
        repo.write("file2.txt", "Amended content")
        repo.git.add("file2.txt")
        repo.git.commit("--amend", "--no-edit")
        new_tip = self._short(repo)

        # Act.
        result = repo.run(bin, "--force")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            f"success: Force-pushed 1 commit from 'main' to 'origin/main' "
            f"({old_tip}...{new_tip}).\n"
            "1 commit was removed from 'origin/main'.\n"
        )
        assert self._remote_tip(remote_dir) == self._tip(repo)

    def test_force_push_removes_commits(self, repo, bin):
        """Test that --force removes pushed commits that were undone locally."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._commit(repo, "file2.txt")
        self._commit(repo, "file3.txt")
        repo.git.push("--quiet")
        repo.git.reset("--quiet", "--hard", "HEAD~2")

        # Act.
        result = repo.run(bin, "--force")

        # Assert.
        assert result.returncode == 0
        assert "success: Force-pushed 'main' to 'origin/main'" in result.stdout
        assert "2 commits were removed from 'origin/main'." in result.stdout
        assert self._remote_tip(remote_dir) == self._tip(repo)

    def test_force_without_divergence_is_a_normal_push(self, repo, bin):
        """Test that --force pushes as normal if nothing would be removed."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._commit(repo, "file2.txt")

        # Act.
        result = repo.run(bin, "--force")

        # Assert.
        assert result.returncode == 0
        assert "success: Pushed 1 commit from 'main' to 'origin/main'" in (
            result.stdout
        )
        assert self._remote_tip(remote_dir) == self._tip(repo)

    def test_force_refuses_to_remove_others_commits(self, repo, bin):
        """Test that --force does not remove commits that were never pulled."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
        self._commit(repo, "file3.txt")

        # Act.
        result = repo.run(bin, "--force")

        # Assert.
        assert result.returncode == 1
        assert result.stderr.endswith(
            "error: Refusing to force-push, because 'origin/main' has commits "
            "that were never in 'main'.\n"
            "Someone else may have pushed them. Run 'git pull --rebase' to keep "
            "them, then try again.\n"
        )
        assert self._remote_tip(remote_dir) == teammate.git.rev_parse("HEAD")

    def test_force_never_forces_tags(self, repo, bin):
        """Test that --force does not overwrite a tag on the remote."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.git.tag("-a", "v1.0.0", "-m", "Version 1.0.0")
        repo.git.push("--quiet", "origin", "v1.0.0")
        remote_tag = GitRepo(remote_dir).git.rev_parse("v1.0.0")
        repo.git.tag("-d", "v1.0.0")
        self._commit(repo, "file2.txt")
        repo.git.tag("-a", "v1.0.0", "-m", "Version 1.0.0, again")

        # Act.
        result = repo.run(bin, "--force")

        # Assert.
        assert GitRepo(remote_dir).git.rev_parse("v1.0.0") == remote_tag
        assert self._remote_tip(remote_dir) == self._tip(repo)
        assert "success: Pushed 1 commit" in result.stdout

    # Failures.

    def test_reject_diverged(self, repo, bin):
        """Test that nothing is pushed if the branches have diverged."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
        self._commit(repo, "file3.txt")
        head = self._tip(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Branch 'main' and 'origin/main' have diverged.\n"
            "Nothing was pushed. Run 'git pull --rebase' to rebase onto "
            "'origin/main', then try again. If you rewrote commits that were "
            "already pushed, run 'git up --force' instead.\n"
        )
        assert self._tip(repo) == head
        assert self._remote_tip(remote_dir) == teammate.git.rev_parse("HEAD")
        assert self._tip(repo, "origin/main") == teammate.git.rev_parse("HEAD")

    def test_reject_upstream_gone(self, repo, bin):
        """Test that the command fails if the upstream branch was deleted."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.git.switch("--quiet", "-c", "feature")
        repo.git.push("--quiet", "--set-upstream", "origin", "feature")
        teammate = self._teammate(remote_dir)
        teammate.git.push("--quiet", "origin", "--delete", "feature")
        self._commit(repo, "file2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: The upstream branch 'origin/feature' no longer exists.\n"
            "To push the branch again, run 'git push origin HEAD:feature'. "
            "Or stop tracking it with 'git branch --unset-upstream'.\n"
        )
        assert self._remote_tip(remote_dir, "feature") is None

    def test_reject_local_upstream_branch(self, repo, bin):
        """Test that the command fails if the upstream branch is a local branch."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.switch("--quiet", "-c", "feature", "--track", "main")
        self._commit(repo, "file2.txt")
        main = self._tip(repo, "main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: Branch 'feature' tracks the local branch 'main', so there is "
            "no remote to push to.\n"
            "Push it to a remote, and track that instead, with "
            "'git push --set-upstream origin feature'.\n"
        )
        assert self._tip(repo, "main") == main

    def test_reject_fetch_failure(self, repo, bin):
        """Test that the command fails, pushing nothing, if the fetch fails."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._commit(repo, "file2.txt")
        shutil.rmtree(remote_dir)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "fatal:" in result.stderr
        assert "error: Failed to fetch from remote 'origin'." in result.stderr
        assert "git remote -v" in result.stderr

    def test_reject_push_failure(self, repo, bin):
        """Test that a push refused by the remote is reported."""

        # Arrange.
        remote_dir = self._setup(repo)
        hook = os.path.join(remote_dir, "hooks", "pre-receive")
        with open(hook, "w") as f:
            f.write("#!/bin/sh\necho 'Pushes are frozen.' >&2\nexit 1\n")
        os.chmod(hook, 0o755)
        self._commit(repo, "file2.txt")
        old_tip = self._tip(repo, "HEAD~1")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "remote: Pushes are frozen." in result.stderr
        assert (
            "error: Failed to push 'main' to 'origin/main' "
            "(pre-receive hook declined)." in result.stderr
        )
        assert "error: failed to push some refs" not in result.stderr
        assert self._remote_tip(remote_dir) == old_tip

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
        """Test that positional arguments are rejected, before anything is pushed."""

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
            "Try 'git up --help' for more information.\n"
        )
        assert self._remote_tip(remote_dir) == old_tip

    def test_reject_unknown_option(self, repo, bin):
        """Test that unknown options are rejected, in any position."""

        for args in (["--bogus"], ["--bogus", "extra"], ["extra", "--bogus"], ["-f"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert result.stderr.startswith("error: ")
            assert f"'{args[0]}'" in result.stderr
            assert "git up --help" in result.stderr

    def test_reject_usage_error_with_force(self, repo, bin):
        """Test that --force does not override a usage error, in any position."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._commit(repo, "file2.txt")
        old_tip = self._tip(repo, "HEAD~1")

        for args in (["--force", "--bogus"], ["--bogus", "--force"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert "error: Unknown option '--bogus'." in result.stderr
            assert self._remote_tip(remote_dir) == old_tip

    def test_repeated_force(self, repo, bin):
        """Test that --force may be given more than once."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._commit(repo, "file2.txt")

        # Act.
        result = repo.run(bin, "--force", "--force")

        # Assert.
        assert result.returncode == 0
        assert self._remote_tip(remote_dir) == self._tip(repo)

    def test_help(self, repo, bin):
        """Test that --help prints usage instructions."""

        for flag in ("--help", "-h"):
            # Act.
            result = repo.run(bin, flag)

            # Assert.
            assert result.returncode == 0
            assert "Usage: git up [--force] [--no-color]" in result.stdout
            assert "--force" in result.stdout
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
            assert "Usage: git up" in result.stdout

    def test_help_changes_nothing(self, repo, bin):
        """Test that --help does not fetch or push, even with --force."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._commit(repo, "file2.txt")
        old_tip = self._tip(repo, "HEAD~1")

        # Act.
        result = repo.run(bin, "--force", "--help")

        # Assert.
        assert result.returncode == 0
        assert self._remote_tip(remote_dir) == old_tip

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
        self._setup(repo)
        self._commit(repo, "file2.txt")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, *args, env=env)

        # Assert.
        assert result.returncode == 0
        assert "success: Pushed 1 commit from 'main' to 'origin/main'" in (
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
            "Try 'git up --help' for more information.\n"
        )
