"""
Test suite for the git-download command.
"""

import os
import shutil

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


class TestGitDownload:
    """Test cases for the git-download command."""

    def _commit(self, repo, filename):
        """Commit a file on the checked-out branch."""

        repo.write(filename, f"Content of {filename}")
        repo.git.add(filename)
        repo.git.commit("-m", f"add {filename}")

    def _add_remote(self, repo, tmp_path, name="origin"):
        """Add a throwaway bare remote, and return its path."""

        remote_dir = str(tmp_path / f"{name}.git")
        GitRepo.init(remote_dir, bare=True, initial_branch="main")
        repo.git.remote("add", name, remote_dir)
        return remote_dir

    def _setup(self, repo, tmp_path):
        """
        Make an initial commit on main, and push it to a new `origin` remote,
        tracking it. Return the remote's path.
        """

        self._commit(repo, "file1.txt")
        remote_dir = self._add_remote(repo, tmp_path)
        repo.git.push("--quiet", "--set-upstream", "origin", "main")
        return remote_dir

    def _branch(self, repo, name, remote="origin"):
        """Create a branch from main, push it, and track it. Stay on main."""

        repo.git.branch(name, "main")
        repo.git.push("--quiet", "--set-upstream", remote, name)

    def _teammate(self, remote_dir, tmp_path, name="teammate"):
        """Clone the remote into a second repository, acting as a teammate."""

        clone_dir = str(tmp_path / name)
        teammate = GitRepo.clone_from(remote_dir, clone_dir, branch="main")
        teammate.git.config("--local", "user.name", "Jane Doe")
        teammate.git.config("--local", "user.email", "jane.doe@example.com")
        return teammate

    def _teammate_commit(self, teammate, branch, filename):
        """Commit a file on a branch as the teammate, and push it."""

        teammate.git.switch("--quiet", branch)
        path = os.path.join(teammate.working_dir, filename)
        with open(path, "w") as f:
            f.write(f"Teammate's {filename}")
        teammate.git.add(filename)
        teammate.git.commit("-m", f"teammate adds {filename}")
        teammate.git.push("--quiet", "origin", branch)

    def _tip(self, repo, ref="HEAD"):
        """Get the full hash of the commit that a ref points to, or None."""

        return (
            repo.git.rev_parse(
                "-q", "--verify", f"{ref}^{{commit}}", with_exceptions=False
            )
            or None
        )

    def _short(self, repo, ref="HEAD"):
        """Get the short hash of the commit that a ref points to."""

        return repo.git.rev_parse("--short", f"{ref}^{{commit}}")

    def _upstream(self, repo, branch):
        """Get the short name of a branch's upstream branch, or ''."""

        return repo.git.for_each_ref(
            "--format=%(upstream:short)", f"refs/heads/{branch}"
        )

    def _tags(self, repo):
        """List the local tags."""

        return repo.git.tag("--list").splitlines()

    # Fetching.

    def test_fetch_remote(self, repo, bin, tmp_path):
        """Test that the remote is fetched, without changing the current branch."""

        # Arrange.
        remote_dir = self._setup(repo, tmp_path)
        old_tip = self._tip(repo)
        teammate = self._teammate(remote_dir, tmp_path)
        self._teammate_commit(teammate, "main", "file2.txt")
        new_tip = teammate.git.rev_parse("HEAD")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stderr == ""
        assert result.stdout == (
            "success: Fetched remote 'origin'.\n"
            f"Skipped 'main', which is 1 commit behind 'origin/main', because it is "
            f"checked out at '{os.path.realpath(repo.dir())}'.\n"
        )
        assert self._tip(repo, "origin/main") == new_tip
        assert self._tip(repo) == old_tip
        assert not repo.exists("file2.txt")

    def test_fast_forward_branch(self, repo, bin, tmp_path):
        """Test that a branch that is not checked out is fast-forwarded."""

        # Arrange.
        remote_dir = self._setup(repo, tmp_path)
        self._branch(repo, "feature")
        old_short = self._short(repo, "feature")
        teammate = self._teammate(remote_dir, tmp_path)
        self._teammate_commit(teammate, "feature", "file2.txt")
        self._teammate_commit(teammate, "feature", "file3.txt")
        new_tip = teammate.git.rev_parse("HEAD")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "success: Fetched remote 'origin'.\n"
            f"success: Fast-forwarded 'feature' by 2 commits to 'origin/feature' "
            f"({old_short}..{new_tip[: len(old_short)]}).\n"
            "Already up to date. Branch 'main' matches 'origin/main'.\n"
        )
        assert self._tip(repo, "feature") == new_tip
        assert self._upstream(repo, "feature") == "origin/feature"
        assert repo.git.branch("--show-current") == "main"

    def test_create_branch(self, repo, bin, tmp_path):
        """Test that a local branch is created for a new remote branch."""

        # Arrange.
        remote_dir = self._setup(repo, tmp_path)
        teammate = self._teammate(remote_dir, tmp_path)
        teammate.git.switch("--quiet", "-c", "feature")
        self._teammate_commit(teammate, "feature", "file2.txt")
        new_tip = teammate.git.rev_parse("HEAD")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "success: Fetched remote 'origin'.\n"
            "success: Created branch 'feature', tracking 'origin/feature' "
            f"({self._short(repo, 'feature')}).\n"
            "Already up to date. Branch 'main' matches 'origin/main'.\n"
        )
        assert self._tip(repo, "feature") == new_tip
        assert self._upstream(repo, "feature") == "origin/feature"
        assert repo.git.branch("--show-current") == "main"

    def test_create_branch_ignores_remote_head(self, repo, bin, tmp_path):
        """Test that no branch is created for the symbolic ref `origin/HEAD`."""

        # Arrange.
        self._setup(repo, tmp_path)
        repo.git.remote("set-head", "origin", "main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "HEAD" not in result.stdout
        assert repo.git.branch("--list", "HEAD") == ""

    def test_ahead_branch_is_unchanged(self, repo, bin, tmp_path):
        """Test that a branch with unpushed commits is left as it is."""

        # Arrange.
        self._setup(repo, tmp_path)
        self._commit(repo, "file2.txt")
        tip = self._tip(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert (
            "Nothing to download into 'main', which is 1 commit ahead of "
            "'origin/main'.\n" in result.stdout
        )
        assert self._tip(repo) == tip

    def test_diverged_branch_fails_others_updated(self, repo, bin, tmp_path):
        """Test that a diverged branch is not changed, and the others are."""

        # Arrange.
        remote_dir = self._setup(repo, tmp_path)
        self._branch(repo, "alpha")
        self._branch(repo, "beta")
        repo.git.switch("--quiet", "alpha")
        self._commit(repo, "local.txt")
        repo.git.switch("--quiet", "main")
        alpha_tip = self._tip(repo, "alpha")
        teammate = self._teammate(remote_dir, tmp_path)
        self._teammate_commit(teammate, "alpha", "file2.txt")
        self._teammate_commit(teammate, "beta", "file3.txt")
        beta_tip = teammate.git.rev_parse("HEAD")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: Branch 'alpha' and 'origin/alpha' have diverged.\n"
            "Nothing was changed in 'alpha'. Switch to it, and run "
            "'git pull --rebase' to rebase onto 'origin/alpha'.\n"
        )
        assert "success: Fast-forwarded 'beta' by 1 commit" in result.stdout
        assert self._tip(repo, "alpha") == alpha_tip
        assert self._tip(repo, "beta") == beta_tip

    def test_skip_branch_in_other_worktree(self, repo, bin, tmp_path):
        """Test that a branch checked out in another worktree is not changed."""

        # Arrange.
        remote_dir = self._setup(repo, tmp_path)
        self._branch(repo, "feature")
        worktree_dir = str(tmp_path / "worktree")
        repo.git.worktree("add", "--quiet", worktree_dir, "feature")
        old_tip = self._tip(repo, "feature")
        teammate = self._teammate(remote_dir, tmp_path)
        self._teammate_commit(teammate, "feature", "file2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert (
            "Skipped 'feature', which is 1 commit behind 'origin/feature', because "
            f"it is checked out at '{os.path.realpath(worktree_dir)}'.\n"
            in result.stdout
        )
        assert self._tip(repo, "feature") == old_tip

    def test_branch_being_rebased_is_unchanged(self, repo, bin, tmp_path):
        """Test that a branch being rebased in another worktree is not changed."""

        # Arrange.
        remote_dir = self._setup(repo, tmp_path)
        self._branch(repo, "feature")
        worktree_dir = str(tmp_path / "worktree")
        repo.git.worktree("add", "--quiet", worktree_dir, "feature")
        worktree = GitRepo(worktree_dir)
        worktree.git.rebase("--root", "--exec", "false", with_exceptions=False)
        old_tip = self._tip(repo, "feature")
        teammate = self._teammate(remote_dir, tmp_path)
        self._teammate_commit(teammate, "feature", "file2.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "fatal:" in result.stderr
        assert (
            "error: Failed to fast-forward 'feature' to 'origin/feature'.\n"
            in result.stderr
        )
        assert "Already up to date. Branch 'main'" in result.stdout
        assert self._tip(repo, "feature") == old_tip

    def test_skip_branches_without_remote_upstream(self, repo, bin, tmp_path):
        """Test that branches with no upstream, or a local one, are skipped."""

        # Arrange.
        self._setup(repo, tmp_path)
        repo.git.branch("scratch")
        repo.git.branch("--track", "topic", "main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "success: Fetched remote 'origin'.\n"
            "Already up to date. Branch 'main' matches 'origin/main'.\n"
            "Skipped 'scratch', which has no upstream branch.\n"
            "Skipped 'topic', which tracks the local branch 'main'.\n"
        )

    def test_prune_deleted_remote_branch(self, repo, bin, tmp_path):
        """Test that the remote-tracking branch of a deleted branch is pruned."""

        # Arrange.
        remote_dir = self._setup(repo, tmp_path)
        self._branch(repo, "feature")
        tip = self._tip(repo, "feature")
        GitRepo(remote_dir).git.branch("-D", "feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert (
            "Skipped 'feature', because its upstream branch 'origin/feature' no "
            "longer exists.\n" in result.stdout
        )
        assert self._tip(repo, "origin/feature") is None
        assert self._tip(repo, "feature") == tip

    def test_reports_branches_in_name_order(self, repo, bin, tmp_path):
        """Test that new and existing branches are reported in name order."""

        # Arrange.
        remote_dir = self._setup(repo, tmp_path)
        repo.git.branch("a-local")
        teammate = self._teammate(remote_dir, tmp_path)
        teammate.git.push("--quiet", "origin", "main:b-remote", "main:a/remote")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        lines = result.stdout.splitlines()
        assert lines[1].startswith("Skipped 'a-local'")
        assert lines[2].startswith("success: Created branch 'a/remote'")
        assert lines[3].startswith("success: Created branch 'b-remote'")
        assert lines[4].startswith("Already up to date. Branch 'main'")

    # Tags.

    def test_fetch_tags(self, repo, bin, tmp_path):
        """Test that the remote's tags are downloaded."""

        # Arrange.
        remote_dir = self._setup(repo, tmp_path)
        teammate = self._teammate(remote_dir, tmp_path)
        teammate.git.tag("-a", "v1.0.0", "-m", "Release 1.0.0")
        teammate.git.push("--quiet", "origin", "v1.0.0")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stderr == ""
        assert self._tags(repo) == ["v1.0.0"]

    def test_delete_local_tag_on_no_remote(self, repo, bin, tmp_path):
        """Test that a local tag that is on no remote is deleted, and reported."""

        # Arrange.
        self._setup(repo, tmp_path)
        repo.git.tag("v1.0.0")
        repo.git.push("--quiet", "origin", "v1.0.0")
        repo.git.tag("-a", "local", "-m", "Local tag")
        tag_object = repo.git.rev_parse("refs/tags/local")
        tag_short = repo.git.rev_parse("--short", "refs/tags/local")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stderr == (
            f"warning: Deleted tag 'local', which is on no remote (was {tag_short}).\n"
            f"Restore it, if you need it, with 'git tag local {tag_object}'.\n"
        )
        assert self._tags(repo) == ["v1.0.0"]

        # The suggested command restores the annotation as well as the tag.
        repo.git.tag("local", tag_object)
        assert repo.git.rev_parse("refs/tags/local") == tag_object

    def test_keep_tag_on_any_remote(self, repo, bin, tmp_path):
        """Test that a tag on only one of several remotes is kept."""

        # Arrange.
        self._setup(repo, tmp_path)
        self._add_remote(repo, tmp_path, "upstream")
        repo.git.push("--quiet", "upstream", "main")
        repo.git.tag("v1.0.0")
        repo.git.push("--quiet", "origin", "v1.0.0")
        repo.git.tag("v2.0.0")
        repo.git.push("--quiet", "upstream", "v2.0.0")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stderr == ""
        assert self._tags(repo) == ["v1.0.0", "v2.0.0"]

    def test_configured_tag_pruning_is_overridden(self, repo, bin, tmp_path):
        """Test that fetch.pruneTags does not delete a tag on another remote."""

        # Arrange.
        self._setup(repo, tmp_path)
        self._add_remote(repo, tmp_path, "upstream")
        repo.git.push("--quiet", "upstream", "main")
        repo.git.tag("v1.0.0")
        repo.git.push("--quiet", "origin", "v1.0.0")
        repo.git.config("--local", "fetch.pruneTags", "true")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._tags(repo) == ["v1.0.0"]

    # Several remotes.

    def test_fetch_all_remotes(self, repo, bin, tmp_path):
        """Test that every remote is fetched, in name order."""

        # Arrange.
        self._setup(repo, tmp_path)
        upstream_dir = self._add_remote(repo, tmp_path, "upstream")
        repo.git.push("--quiet", "upstream", "main")
        teammate = self._teammate(upstream_dir, tmp_path)
        teammate.git.push("--quiet", "origin", "main:extra")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout.startswith(
            "success: Fetched remote 'origin'.\nsuccess: Fetched remote 'upstream'.\n"
        )
        assert self._upstream(repo, "extra") == "upstream/extra"

    def test_create_branch_prefers_default_remote(self, repo, bin, tmp_path):
        """Test that a branch on several remotes tracks the default remote's."""

        # Arrange.
        self._setup(repo, tmp_path)
        self._add_remote(repo, tmp_path, "upstream")
        repo.git.push("--quiet", "upstream", "main", "main:feature")
        repo.git.push("--quiet", "origin", "main:feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._upstream(repo, "feature") == "origin/feature"

    def test_create_branch_default_remote_name(self, repo, bin, tmp_path):
        """Test that GITEX_DEFAULT_REMOTE_NAME names the remote to prefer."""

        # Arrange.
        self._setup(repo, tmp_path)
        self._add_remote(repo, tmp_path, "upstream")
        repo.git.push("--quiet", "upstream", "main", "main:feature")
        repo.git.push("--quiet", "origin", "main:feature")
        env = {**os.environ, "GITEX_DEFAULT_REMOTE_NAME": "upstream"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert self._upstream(repo, "feature") == "upstream/feature"

    def test_skip_ambiguous_new_branch(self, repo, bin, tmp_path):
        """Test that no branch is created if no remote with it is the default."""

        # Arrange.
        self._setup(repo, tmp_path)
        for name in ("alpha", "beta"):
            self._add_remote(repo, tmp_path, name)
            repo.git.push("--quiet", name, "main:feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert (
            "Skipped creating 'feature', which is on more than one remote "
            "(alpha, beta), none of them 'origin'.\n" in result.stdout
        )
        assert repo.git.branch("--list", "feature") == ""

    # Errors.

    def test_fetch_failure_others_fetched(self, repo, bin, tmp_path):
        """Test that a failed remote stops no other, and deletes no tags."""

        # Arrange.
        self._setup(repo, tmp_path)
        self._branch(repo, "feature")
        broken_dir = self._add_remote(repo, tmp_path, "broken")
        repo.git.push("--quiet", "--set-upstream", "broken", "feature")
        shutil.rmtree(broken_dir)
        repo.git.tag("local")
        upstream_dir = self._add_remote(repo, tmp_path, "upstream")
        repo.git.push("--quiet", "upstream", "main")
        teammate = self._teammate(upstream_dir, tmp_path)
        teammate.git.push("--quiet", "origin", "main:extra")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "fatal:" in result.stderr
        assert "error: Failed to fetch from remote 'broken'.\n" in result.stderr
        assert (
            "warning: No tags were deleted, because not every remote could be "
            "fetched.\n" in result.stderr
        )
        assert "success: Fetched remote 'origin'.\n" in result.stdout
        assert "success: Fetched remote 'upstream'.\n" in result.stdout
        assert (
            "Skipped 'feature', because remote 'broken' could not be fetched.\n"
            in result.stdout
        )
        assert self._upstream(repo, "extra") == "upstream/extra"
        assert self._tags(repo) == ["local"]

    def test_moved_tag_fails_fetch(self, repo, bin, tmp_path):
        """Test that a tag moved on the remote is not updated locally."""

        # Arrange.
        remote_dir = self._setup(repo, tmp_path)
        repo.git.tag("v1.0.0")
        repo.git.push("--quiet", "origin", "v1.0.0")
        old_tag = self._tip(repo, "refs/tags/v1.0.0")
        repo.git.tag("local")
        teammate = self._teammate(remote_dir, tmp_path)
        self._teammate_commit(teammate, "main", "file2.txt")
        teammate.git.tag("--force", "v1.0.0")
        teammate.git.push("--quiet", "--force", "origin", "v1.0.0")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert "would clobber existing tag" in result.stderr
        assert "error: Failed to fetch from remote 'origin'.\n" in result.stderr
        assert "'git fetch --tags --force origin'" in result.stderr
        assert self._tip(repo, "refs/tags/v1.0.0") == old_tag
        assert self._tags(repo) == ["local", "v1.0.0"]

    def test_reject_no_remotes(self, repo, bin):
        """Test that the command fails if there are no remotes."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: There are no remotes to download from.\n"
            "Add one with 'git remote add <name> <url>'.\n"
        )

    def test_reject_outside_repository(self, repo, bin, tmp_path):
        """Test that the command fails outside a Git repository."""

        # Arrange.
        outside = tmp_path / "outside"
        outside.mkdir()
        env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(tmp_path)}

        # Act.
        result = repo.run(bin, cwd=str(outside), env=env)

        # Assert.
        assert result.returncode == 1
        assert "error: Not inside a Git repository." in result.stderr

    def test_reject_bare_repository(self, repo, bin, tmp_path):
        """Test that the command fails in a bare repository."""

        # Arrange.
        bare_dir = str(tmp_path / "bare.git")
        GitRepo.init(bare_dir, bare=True)

        # Act.
        result = repo.run(bin, cwd=bare_dir)

        # Assert.
        assert result.returncode == 1
        assert "error: Not inside a Git working tree." in result.stderr

    # Argument validation.

    def test_reject_unexpected_argument(self, repo, bin, tmp_path):
        """Test that a positional argument is rejected, before any fetch."""

        # Arrange.
        remote_dir = self._setup(repo, tmp_path)
        teammate = self._teammate(remote_dir, tmp_path)
        self._teammate_commit(teammate, "main", "file2.txt")
        old_tip = self._tip(repo, "origin/main")

        # Act.
        result = repo.run(bin, "origin")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Unexpected argument 'origin'.\n"
            "Try 'git download --help' for more information.\n"
        )
        assert self._tip(repo, "origin/main") == old_tip

    def test_reject_unknown_option(self, repo, bin):
        """Test that unknown options are rejected, in any position."""

        for args in (["--bogus"], ["--bogus", "origin"], ["origin", "--bogus"], ["-f"]):
            bogus = next(arg for arg in args if arg.startswith("-"))
            first = args[0]
            message = (
                f"Unknown option '{bogus}'."
                if first.startswith("-")
                else f"Unexpected argument '{first}'."
            )

            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                f"error: {message}\nTry 'git download --help' for more information.\n"
            )

    def test_help(self, repo, bin):
        """Test that --help prints usage instructions."""

        for flag in ("--help", "-h"):
            # Act.
            result = repo.run(bin, flag)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git download [--no-color]" in result.stdout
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
            assert "Usage: git download" in result.stdout

    def test_help_changes_nothing(self, repo, bin, tmp_path):
        """Test that --help does not fetch, or delete tags."""

        # Arrange.
        remote_dir = self._setup(repo, tmp_path)
        teammate = self._teammate(remote_dir, tmp_path)
        self._teammate_commit(teammate, "main", "file2.txt")
        old_tip = self._tip(repo, "origin/main")
        repo.git.tag("local")

        # Act.
        result = repo.run(bin, "--help")

        # Assert.
        assert result.returncode == 0
        assert self._tip(repo, "origin/main") == old_tip
        assert self._tags(repo) == ["local"]

    # Color.

    def test_force_color(self, repo, bin, tmp_path):
        """Test that FORCE_COLOR enables color when output is not a TTY."""

        # Arrange.
        self._setup(repo, tmp_path)
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert "\033[" in result.stdout

    @pytest.mark.parametrize("args", [("--no-color",), ("--no-color", "--no-color")])
    def test_no_color_flag(self, repo, bin, tmp_path, args):
        """Test that --no-color disables color, even when FORCE_COLOR is set."""

        # Arrange.
        self._setup(repo, tmp_path)
        repo.git.tag("local")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, *args, env=env)

        # Assert.
        assert result.returncode == 0
        assert "success: Fetched remote 'origin'." in result.stdout
        assert "warning: Deleted tag 'local'" in result.stderr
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
        assert "error: There are no remotes to download from." in result.stderr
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
            "Try 'git download --help' for more information.\n"
        )
