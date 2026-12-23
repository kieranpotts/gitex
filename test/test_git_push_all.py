"""
Test suite for the git-push-all command.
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


class TestGitPushAll:
    """Test cases for the git-push-all command."""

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

    def _setup(self, repo):
        """
        Make an initial commit on main, and push it to a new `origin` remote,
        tracking it. Return the remote's path.
        """

        self._commit(repo, "file1.txt")
        remote_dir = self._add_remote(repo)
        repo.git.push("--quiet", "--set-upstream", "origin", "main")
        return remote_dir

    def _branch(self, repo, name, remote="origin"):
        """Create a branch from main, push it, and track it. Stay on it."""

        repo.git.switch("--quiet", "-c", name, "main")
        repo.git.push("--quiet", "--set-upstream", remote, name)

    def _hook(self, remote_dir, name, body):
        """Install a hook in the remote."""

        hook = os.path.join(remote_dir, "hooks", name)
        with open(hook, "w") as f:
            f.write(f"#!/bin/sh\n{body}\n")
        os.chmod(hook, 0o755)

    def _teammate(self, remote_dir, branch="main"):
        """Clone the remote into a second repository, acting as a teammate."""

        clone_dir = tempfile.mkdtemp()
        teammate = GitRepo.clone_from(remote_dir, clone_dir, branch=branch)
        teammate.git.config("--local", "user.name", "Jane Doe")
        teammate.git.config("--local", "user.email", "jane.doe@example.com")
        return teammate

    def _teammate_commit(self, teammate, filename):
        """Commit a file as the teammate, and push it."""

        path = os.path.join(teammate.working_dir, filename)
        with open(path, "w") as f:
            f.write(f"Teammate's {filename}")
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

    def _upstream(self, repo, branch):
        """Get the short name of a branch's upstream branch, or ''."""

        return repo.git.for_each_ref(
            "--format=%(upstream:short)", f"refs/heads/{branch}"
        )

    # Pushing branches.

    def test_push_all_branches(self, repo, bin):
        """Test that the new commits of every tracking branch are pushed."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._branch(repo, "feature")
        old_tip = self._short(repo)
        self._commit(repo, "file2.txt")
        self._commit(repo, "file3.txt")
        feature_tip = self._short(repo)
        repo.git.switch("--quiet", "main")
        self._commit(repo, "file4.txt")
        main_tip = self._short(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            f"success: Pushed 2 commits from 'feature' to 'origin/feature' "
            f"({old_tip}..{feature_tip}).\n"
            f"success: Pushed 1 commit from 'main' to 'origin/main' "
            f"({old_tip}..{main_tip}).\n"
        )
        assert result.stderr == ""
        assert self._remote_tip(remote_dir) == self._tip(repo, "main")
        assert self._remote_tip(remote_dir, "feature") == self._tip(repo, "feature")
        assert self._tip(repo, "origin/feature") == self._tip(repo, "feature")

    def test_already_up_to_date(self, repo, bin):
        """Test that up-to-date branches are reported, and nothing is pushed."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._branch(repo, "feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "Already up to date. Branch 'feature' has no new commits to push "
            "to 'origin/feature'.\n"
            "Already up to date. Branch 'main' has no new commits to push "
            "to 'origin/main'.\n"
        )
        assert result.stderr == ""
        assert self._remote_tip(remote_dir) == self._tip(repo, "main")

    def test_does_not_switch_branches(self, repo, bin):
        """Test that the current branch and uncommitted changes are left alone."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._branch(repo, "feature")
        self._commit(repo, "file2.txt")
        repo.git.switch("--quiet", "main")
        self._commit(repo, "file3.txt")
        repo.write("file1.txt", "Working change")
        repo.write("staged.txt", "Staged file")
        repo.git.add("staged.txt")
        status = repo.git.status("--porcelain")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert repo.git.symbolic_ref("--short", "HEAD") == "main"
        assert repo.git.status("--porcelain") == status
        assert self._remote_tip(remote_dir) == self._tip(repo, "main")
        assert self._remote_tip(remote_dir, "feature") == self._tip(repo, "feature")

    def test_detached_head(self, repo, bin):
        """Test that branches are pushed even if HEAD is detached."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._commit(repo, "file2.txt")
        repo.git.switch("--quiet", "--detach")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "success: Pushed 1 commit from 'main'" in result.stdout
        assert self._remote_tip(remote_dir) == self._tip(repo, "main")

    def test_push_annotated_tags(self, repo, bin):
        """Test that annotated tags on the pushed commits are pushed too."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._commit(repo, "file2.txt")
        repo.git.tag("-a", "v1.0.0", "-m", "Version 1.0.0")
        self._branch(repo, "feature")
        self._commit(repo, "file3.txt")
        repo.git.tag("-a", "v1.1.0", "-m", "Version 1.1.0")
        repo.git.tag("lightweight")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout.endswith("Pushed 2 tags to 'origin': v1.0.0, v1.1.0.\n")
        assert "success: Pushed 2 tags" not in result.stdout
        assert sorted(self._remote_tags(remote_dir)) == ["v1.0.0", "v1.1.0"]

    def test_push_tags_only(self, repo, bin):
        """Test that an up-to-date branch still pushes a new annotated tag."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.git.tag("-a", "v1.0.0", "-m", "Version 1.0.0")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "Already up to date. Branch 'main' has no new commits to push "
            "to 'origin/main'.\n"
            "success: Pushed 1 tag to 'origin': v1.0.0.\n"
        )
        assert self._remote_tags(remote_dir) == ["v1.0.0"]

    def test_nothing_to_push_when_behind(self, repo, bin):
        """Test that a branch behind its upstream branch is not pushed."""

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
            "Nothing to push from 'main', which is 2 commits behind 'origin/main'.\n"
        )
        assert result.stderr == ""
        assert self._tip(repo) == head
        assert self._remote_tip(remote_dir) == teammate.git.rev_parse("HEAD")

    def test_branch_shadowed_by_tag(self, repo, bin):
        """Test that the branch is pushed, not a tag with the same name."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.git.tag("-a", "main", "-m", "Shadowing tag")
        self._commit(repo, "file2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._remote_tip(remote_dir) == self._tip(repo, "refs/heads/main")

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

    def test_no_local_branches(self, repo, bin):
        """Test that a repository with no commits has nothing to push."""

        # Arrange.
        self._add_remote(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "There are no local branches to push.\n"

    # Choosing the remote.

    def test_remote_argument(self, repo, bin):
        """Test that the named remote is pushed to, and other remotes skipped."""

        # Arrange.
        origin_dir = self._setup(repo)
        fork_dir = self._add_remote(repo, "fork")
        self._branch(repo, "feature", remote="fork")
        self._commit(repo, "file2.txt")
        repo.git.switch("--quiet", "main")
        self._commit(repo, "file3.txt")
        old_main = self._tip(repo, "main~1")

        # Act.
        result = repo.run(bin, "fork")

        # Assert.
        assert result.returncode == 0
        assert result.stdout.startswith(
            "success: Pushed 1 commit from 'feature' to 'fork/feature'"
        )
        assert result.stdout.endswith(
            "Skipped 'main', which tracks a branch on remote 'origin'.\n"
        )
        assert self._remote_tip(fork_dir, "feature") == self._tip(repo, "feature")
        assert self._remote_tip(origin_dir) == old_main
        assert self._remote_tip(fork_dir) is None

    def test_default_remote_skips_other_remotes(self, repo, bin):
        """Test that branches tracking another remote are skipped by default."""

        # Arrange.
        self._setup(repo)
        fork_dir = self._add_remote(repo, "fork")
        self._branch(repo, "feature", remote="fork")
        self._commit(repo, "file2.txt")
        old_tip = self._tip(repo, "HEAD~1")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout.startswith(
            "Skipped 'feature', which tracks a branch on remote 'fork'.\n"
        )
        assert self._remote_tip(fork_dir, "feature") == old_tip

    def test_default_remote_name(self, repo, bin):
        """Test that GITEX_DEFAULT_REMOTE_NAME names the remote to push to."""

        # Arrange.
        origin_dir = self._setup(repo)
        upstream_dir = self._add_remote(repo, "upstream")
        self._branch(repo, "feature", remote="upstream")
        self._commit(repo, "file2.txt")
        repo.git.switch("--quiet", "main")
        self._commit(repo, "file3.txt")
        old_main = self._tip(repo, "main~1")
        env = {**os.environ, "GITEX_DEFAULT_REMOTE_NAME": "upstream"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert "to 'upstream/feature'" in result.stdout
        assert "Skipped 'main', which tracks a branch on remote 'origin'." in (
            result.stdout
        )
        assert self._remote_tip(upstream_dir, "feature") == self._tip(repo, "feature")
        assert self._remote_tip(origin_dir) == old_main

    def test_remote_argument_beats_default_remote_name(self, repo, bin):
        """Test that a named remote wins over GITEX_DEFAULT_REMOTE_NAME."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._commit(repo, "file2.txt")
        env = {**os.environ, "GITEX_DEFAULT_REMOTE_NAME": "elsewhere"}

        # Act.
        result = repo.run(bin, "origin", env=env)

        # Assert.
        assert result.returncode == 0
        assert "to 'origin/main'" in result.stdout
        assert self._remote_tip(remote_dir) == self._tip(repo)

    # Skipping branches.

    def test_skip_branch_without_upstream(self, repo, bin):
        """Test that a branch without an upstream branch is not pushed."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.git.switch("--quiet", "-c", "local-only")
        self._commit(repo, "file2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout.startswith(
            "Skipped 'local-only', which has no upstream branch.\n"
        )
        assert self._remote_tip(remote_dir, "local-only") is None
        assert self._upstream(repo, "local-only") == ""

    def test_skip_local_upstream_branch(self, repo, bin):
        """Test that a branch tracking a local branch is not pushed."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.git.switch("--quiet", "-c", "feature", "--track", "main")
        self._commit(repo, "file2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout.startswith(
            "Skipped 'feature', which tracks the local branch 'main'.\n"
        )
        assert self._remote_tip(remote_dir, "feature") is None

    def test_skip_upstream_with_different_name(self, repo, bin):
        """Test that a branch tracking a differently named branch is not pushed."""

        # Arrange.
        remote_dir = self._setup(repo)
        repo.git.switch("--quiet", "-c", "feature", "--track", "origin/main")
        self._commit(repo, "file2.txt")
        main = self._tip(repo, "main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout.startswith(
            "Skipped 'feature', which tracks 'origin/main', a branch with a "
            "different name.\n"
        )
        assert self._remote_tip(remote_dir) == main
        assert self._remote_tip(remote_dir, "feature") is None

    def test_skip_gone_upstream(self, repo, bin):
        """Test that a branch whose upstream branch was deleted is not pushed."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._branch(repo, "feature")
        self._commit(repo, "file2.txt")
        teammate = self._teammate(remote_dir)
        teammate.git.push("--quiet", "origin", "--delete", "feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout.startswith(
            "Skipped 'feature', because its upstream branch 'origin/feature' "
            "no longer exists.\n"
        )
        assert self._remote_tip(remote_dir, "feature") is None

    # Failures.

    def test_diverged_branch_fails_others_pushed(self, repo, bin):
        """Test that a diverged branch fails, and the other branches are pushed."""

        # Arrange.
        remote_dir = self._setup(repo)
        teammate = self._teammate(remote_dir)
        self._teammate_commit(teammate, "file2.txt")
        self._commit(repo, "file3.txt")
        self._branch(repo, "feature")
        self._commit(repo, "file4.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "success: Pushed 1 commit from 'feature' to 'origin/feature'" in (
            result.stdout
        )
        assert result.stderr == (
            "error: Branch 'main' and 'origin/main' have diverged.\n"
            "Nothing was pushed from 'main'. Switch to it, and run "
            "'git pull --rebase' to rebase onto 'origin/main', then try again.\n"
        )
        assert self._remote_tip(remote_dir) == teammate.git.rev_parse("HEAD")
        assert self._remote_tip(remote_dir, "feature") == self._tip(repo, "feature")

    def test_rejected_branch_fails_others_pushed(self, repo, bin):
        """Test that a branch refused by the remote fails, and others are pushed."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._branch(repo, "feature")
        self._commit(repo, "file2.txt")
        old_feature = self._tip(repo, "HEAD~1")
        repo.git.switch("--quiet", "main")
        self._commit(repo, "file3.txt")
        self._hook(
            remote_dir,
            "update",
            'if [ "$1" = refs/heads/feature ]; then\n'
            "  echo 'Feature is frozen.' >&2\n"
            "  exit 1\n"
            "fi",
        )

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "success: Pushed 1 commit from 'main' to 'origin/main'" in (
            result.stdout
        )
        assert "remote: Feature is frozen." in result.stderr
        assert (
            "error: Failed to push 'feature' to 'origin/feature' (hook declined)."
            in result.stderr
        )
        assert "error: failed to push some refs" not in result.stderr
        assert self._remote_tip(remote_dir) == self._tip(repo, "main")
        assert self._remote_tip(remote_dir, "feature") == old_feature

    def test_rejected_push_reports_up_to_date_branches(self, repo, bin):
        """Test that up-to-date branches are not failed by a refused push."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._branch(repo, "feature")
        repo.git.switch("--quiet", "main")
        self._commit(repo, "file2.txt")
        old_tip = self._tip(repo, "HEAD~1")
        self._hook(remote_dir, "pre-receive", "echo 'Pushes are frozen.' >&2\nexit 1")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == (
            "Already up to date. Branch 'feature' has no new commits to push "
            "to 'origin/feature'.\n"
        )
        assert "remote: Pushes are frozen." in result.stderr
        assert (
            "error: Failed to push 'main' to 'origin/main' "
            "(pre-receive hook declined)." in result.stderr
        )
        assert self._remote_tip(remote_dir) == old_tip

    def test_reject_no_default_remote(self, repo, bin):
        """Test that the command fails if there is no remote 'origin'."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: There is no remote 'origin'.\n"
            "List the remotes with 'git remote -v', or add this one with "
            "'git remote add origin <url>'.\n"
        )

    def test_reject_unknown_remote(self, repo, bin):
        """Test that the command fails if the named remote does not exist."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._commit(repo, "file2.txt")
        old_tip = self._tip(repo, "HEAD~1")

        # Act.
        result = repo.run(bin, "nowhere")

        # Assert.
        assert result.returncode == 1
        assert result.stderr.startswith("error: There is no remote 'nowhere'.\n")
        assert self._remote_tip(remote_dir) == old_tip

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
        """Test that a second positional argument is rejected, before any push."""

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
            "error: Unexpected argument 'main'.\n"
            "Try 'git push-all --help' for more information.\n"
        )
        assert self._remote_tip(remote_dir) == old_tip

    def test_reject_unknown_option(self, repo, bin):
        """Test that unknown options are rejected, in any position."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._commit(repo, "file2.txt")
        old_tip = self._tip(repo, "HEAD~1")

        for args in (["--bogus"], ["--bogus", "origin"], ["origin", "--bogus"], ["-f"]):
            bogus = next(arg for arg in args if arg.startswith("-"))

            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                f"error: Unknown option '{bogus}'.\n"
                "Try 'git push-all --help' for more information.\n"
            )
            assert self._remote_tip(remote_dir) == old_tip

    def test_help(self, repo, bin):
        """Test that --help prints usage instructions."""

        for flag in ("--help", "-h"):
            # Act.
            result = repo.run(bin, flag)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git push-all [<remote>] [--no-color]" in result.stdout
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
            assert "Usage: git push-all" in result.stdout

    def test_help_changes_nothing(self, repo, bin):
        """Test that --help does not fetch or push."""

        # Arrange.
        remote_dir = self._setup(repo)
        self._commit(repo, "file2.txt")
        old_tip = self._tip(repo, "HEAD~1")

        # Act.
        result = repo.run(bin, "origin", "--help")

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

    @pytest.mark.parametrize(
        "args",
        [("--no-color",), ("--no-color", "--no-color"), ("origin", "--no-color")],
    )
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
        assert "error: There is no remote 'origin'." in result.stderr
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
            "Try 'git push-all --help' for more information.\n"
        )
