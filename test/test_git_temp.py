"""
Test suite for git-temp command.

These tests also cover the parts of `lib/pipeline.sh` that git-temp shares with
the other pipeline workflow commands. Every test runs under both Bash and Dash.
"""

import os

import pytest


@pytest.fixture
def run(project, bin, shell):
    """Get a function that runs git-temp in the default project."""

    def _run(*args, **kwargs):
        return project.run(bin, *args, shell=shell, **kwargs)

    return _run


def assert_refused(result, message):
    """Assert that the command failed with a message, and printed no data."""

    assert result.returncode == 1
    assert f"error: {message}" in result.stderr
    assert result.stdout == ""


class TestGitTemp:
    """Test cases for creating a temp branch."""

    def test_creates_temp_branch_in_new_worktree(self, project, run):
        """Test the branch is cut from the tip of dev, in a sibling worktree."""

        result = run("fix-auth")

        assert result.returncode == 0
        assert result.stderr == ""
        path = project.path("latest-temp-fix-auth")
        assert project.git(path).branch("--show-current") == "latest/temp/fix-auth"
        assert project.tip("HEAD", path) == project.tip("latest/dev")
        assert project.git().branch("--show-current") == "latest/dev"

    def test_output_lines(self, project, run):
        """Test stdout gives the branch, the worktree path, the start point, and the push command."""

        result = run("fix-auth", "--id", "42")

        short = project.git().rev_parse("--short", "latest/dev")
        assert result.stdout.splitlines() == [
            "latest/temp/42-fix-auth",
            project.path("latest-temp-42-fix-auth"),
            f"Cut from latest/dev at {short}.",
            "To publish: git push --set-upstream origin latest/temp/42-fix-auth",
        ]

    def test_no_upstream_is_set(self, project, run):
        """Test the new branch does not track the trunk, even if Git is configured to."""

        project.git().config("--local", "branch.autoSetupMerge", "always")

        run("fix-auth")

        assert (
            project.git().for_each_ref("--format=%(upstream)", "refs/heads/latest/temp")
            == ""
        )

    def test_id_prefixes_slug_verbatim(self, project, run):
        """Test --id PRD-504 gives `latest/temp/PRD-504-<slug>`."""

        result = run("--id", "PRD-504", "fix-auth")

        assert result.returncode == 0
        assert project.tip("latest/temp/PRD-504-fix-auth")

    def test_run_from_subdirectory(self, project, run):
        """Test the command works from a subdirectory of a worktree."""

        subdirectory = os.path.join(project.default, "src")
        os.mkdir(subdirectory)

        assert run("fix-auth", cwd=subdirectory).returncode == 0

    def test_current_worktree_may_be_dirty(self, project, run):
        """Test uncommitted changes on a non-trunk branch are left alone."""

        project.git().branch("latest/temp/other", "latest/dev")
        other = project.add_worktree("other", "latest/temp/other")
        project.write(other, "file1.txt", "Changed")
        project.commit_on_origin("latest/dev")

        result = run("fix-auth", cwd=other)

        assert result.returncode == 0
        assert project.git(other).status("--porcelain") == " M file1.txt"

    def test_long_slug_warns(self, project, run):
        """Test slugs of 51 to 72 characters work, with a warning."""

        assert "warning:" not in run("a" * 50).stderr
        for length in (51, 72):
            result = run("b" * length)

            assert result.returncode == 0
            assert f"warning: The slug is {length} characters long." in result.stderr

    def test_nothing_pushed(self, project, run):
        """Test origin is unchanged after a successful run."""

        before = project.refs(project.origin)

        assert run("fix-auth").returncode == 0
        assert project.refs(project.origin) == before


class TestGitTempPipelines:
    """Test cases for choosing the pipeline."""

    def test_v1_pipeline(self, make_project, bin, shell):
        """Test a branch cut from a `v1/*` worktree is cut from `v1/dev`."""

        project = make_project("latest/dev", "v1/dev")
        tip = project.commit_on_origin("v1/dev")
        worktree = project.add_worktree("v1-dev", "v1/dev")

        result = project.run(bin, "fix-auth", cwd=worktree, shell=shell)

        assert result.returncode == 0
        assert project.tip("v1/temp/fix-auth") == tip

    def test_unnamed_pipeline(self, make_project, bin, shell):
        """Test a branch cut from `dev` is `temp/<slug>`, with no prefix."""

        project = make_project("dev")

        result = project.run(bin, "fix-auth", shell=shell)

        assert result.returncode == 0
        assert result.stdout.splitlines()[:2] == [
            "temp/fix-auth",
            project.path("temp-fix-auth"),
        ]

    def test_pipeline_option(self, make_project, bin, shell):
        """Test --pipeline overrides the pipeline of the current branch, verbatim."""

        project = make_project("latest/dev", "v2.4-LTS/dev")

        result = project.run(bin, "fix-auth", "--pipeline", "v2.4-LTS", shell=shell)

        assert result.returncode == 0
        assert project.tip("v2.4-LTS/temp/fix-auth")

    @pytest.mark.parametrize("slug", ["dev", "test", "ready", "release"])
    def test_branch_named_after_a_trunk(self, project, run, slug):
        """Test a current branch such as `latest/temp/release` is in the "latest" pipeline."""

        run(slug)

        result = run("fix-auth", cwd=project.path(f"latest-temp-{slug}"))

        assert result.stdout.startswith("latest/temp/fix-auth\n")

    def test_detached_head_uses_default_worktree(self, project, run):
        """Test a detached HEAD falls back to the pipeline of the `default` worktree."""

        other = project.add_worktree("other", "latest/test")
        project.git(other).switch("--quiet", "--detach")

        assert run("fix-auth", cwd=other).stdout.startswith("latest/temp/fix-auth\n")

    def test_refuses_detached_default_worktree(self, project, run):
        """Test a detached HEAD in the `default` worktree itself is refused."""

        project.git().switch("--quiet", "--detach")

        assert_refused(run("fix-auth"), "HEAD is detached")

    @pytest.mark.parametrize("branch", ["main", "latest/main", "a/b/dev"])
    def test_refuses_non_pipeline_branch(self, make_project, bin, shell, branch):
        """Test other branches are refused, without --pipeline."""

        project = make_project(branch)

        result = project.run(bin, "fix-auth", shell=shell)

        assert_refused(
            result, f"Branch '{branch}' does not belong to a delivery pipeline."
        )
        assert "--pipeline" in result.stderr

    def test_refuses_missing_trunk(self, project, run):
        """Test a pipeline with no dev trunk is refused."""

        result = run("fix-auth", "--pipeline", "v2")

        assert_refused(result, "There is no development trunk 'v2/dev'.")

    def test_refuses_pipeline_with_slash(self, run):
        """Test a branch name given to --pipeline is refused."""

        result = run("fix-auth", "--pipeline", "latest/dev")

        assert_refused(result, "Invalid pipeline name 'latest/dev'.")


class TestGitTempSync:
    """Test cases for bringing the trunk up to date."""

    def test_trunk_fast_forwarded_in_its_worktree(self, project, run):
        """Test dev is fast-forwarded from origin, along with its worktree's files."""

        tip = project.commit_on_origin("latest/dev")

        result = run("fix-auth")

        assert result.returncode == 0
        assert project.tip("latest/dev") == tip
        assert project.tip("latest/temp/fix-auth") == tip
        assert project.git().status("--porcelain") == ""

    def test_trunk_fast_forwarded_without_worktree(self, project, run):
        """Test dev is fast-forwarded where no worktree has it checked out."""

        project.git().switch("--quiet", "latest/test")
        tip = project.commit_on_origin("latest/dev")

        assert run("fix-auth").returncode == 0
        assert project.tip("latest/dev") == tip
        assert project.tip("latest/temp/fix-auth") == tip

    def test_trunk_only_on_remote(self, project, run):
        """Test a trunk with no local branch is created from the remote."""

        project.git(project.colleague).push(
            "--quiet", "origin", "latest/dev:refs/heads/v3/dev"
        )

        assert run("fix-auth", "--pipeline", "v3").returncode == 0
        assert project.tip("v3/dev") == project.tip("v3/temp/fix-auth")

    @pytest.mark.parametrize("checked_out", [True, False])
    def test_trunk_ahead_of_remote(self, project, run, checked_out):
        """Test unpushed commits on dev are kept, and included in the branch."""

        tip = project.commit(project.default, "local.txt", "fix: add local file")
        if not checked_out:
            project.git().switch("--quiet", "latest/test")

        assert run("fix-auth").returncode == 0
        assert project.tip("latest/dev") == tip
        assert project.tip("latest/temp/fix-auth") == tip

    def test_dirty_trunk_that_is_up_to_date(self, project, run):
        """Test uncommitted changes on dev are left alone where dev need not move."""

        project.write(project.default, "file1.txt", "Changed")

        assert run("fix-auth").returncode == 0
        assert project.git().status("--porcelain") == " M file1.txt"

    @pytest.mark.parametrize("filename", ["file1.txt", "untracked.txt"])
    def test_refuses_dirty_trunk_that_is_behind(self, project, run, filename):
        """Test uncommitted changes on dev are refused where dev must move."""

        before = project.refs()
        project.commit_on_origin("latest/dev")
        project.write(project.default, filename, "Changed")

        result = run("fix-auth")

        assert_refused(
            result, f"The worktree '{project.default}' has uncommitted changes."
        )
        assert project.refs() == before
        assert not os.path.exists(project.path("latest-temp-fix-auth"))

    def test_refuses_trunk_with_merge_in_progress(self, project, run):
        """Test a merge in progress on dev is refused where dev must move."""

        project.git().switch("--quiet", "-c", "side")
        project.commit(project.default, "side.txt", "fix: add side file")
        project.git().switch("--quiet", "latest/dev")
        project.git().merge("--no-ff", "--no-commit", "side")
        project.commit_on_origin("latest/dev")

        assert_refused(run("fix-auth"), "A merge is in progress")

    def test_refuses_trunk_with_squash_in_progress(self, project, run):
        """Test a squash merge is refused even where `git status` reports nothing."""

        project.git().switch("--quiet", "-c", "side")
        project.git().commit("--quiet", "--allow-empty", "-m", "chore: do nothing")
        project.git().switch("--quiet", "latest/dev")
        project.git().merge("--squash", "side")
        project.commit_on_origin("latest/dev")
        assert project.git().status("--porcelain") == ""

        assert_refused(run("fix-auth"), "A squash merge is in progress")

    def test_aborted_squash_is_not_in_progress(self, project, run):
        """Test a squash merge that was undone with `git reset --merge` does not block dev."""

        project.git().switch("--quiet", "-c", "side")
        project.commit(project.default, "side.txt", "fix: add side file")
        project.git().switch("--quiet", "latest/dev")
        project.git().merge("--squash", "side")
        project.git().reset("--merge")
        tip = project.commit_on_origin("latest/dev")

        assert run("fix-auth").returncode == 0
        assert project.tip("latest/temp/fix-auth") == tip

    @pytest.mark.parametrize("checked_out", [True, False])
    def test_refuses_diverged_trunk(self, project, run, checked_out):
        """Test a local dev that has diverged from origin is refused."""

        project.commit(project.default, "local.txt", "fix: add local file")
        project.commit_on_origin("latest/dev")
        if not checked_out:
            project.git().switch("--quiet", "latest/test")
        before = project.refs()

        assert_refused(
            run("fix-auth"),
            "Branch 'latest/dev' has diverged from 'origin/latest/dev'.",
        )
        assert project.refs() == before

    def test_tag_with_the_trunks_name(self, project, run):
        """Test a tag named like the trunk is not mistaken for it."""

        project.git().tag("latest/dev")
        tip = project.commit_on_origin("latest/dev")

        assert run("fix-auth").returncode == 0
        assert project.tip("refs/heads/latest/temp/fix-auth") == tip


class TestGitTempRemote:
    """Test cases for finding the remote."""

    def test_no_remote_warns_and_uses_local_refs(self, project, run):
        """Test a repository with no origin warns, and cuts from the local trunk."""

        project.git().remote("remove", "origin")

        result = run("fix-auth")

        assert result.returncode == 0
        assert "warning: There is no remote 'origin'" in result.stderr
        assert "To publish" not in result.stdout
        assert project.tip("latest/temp/fix-auth") == project.tip("latest/dev")

    def test_default_remote_name(self, project, run):
        """Test GITEX_DEFAULT_REMOTE_NAME selects the remote to fetch from."""

        project.git().remote("rename", "origin", "upstream")
        tip = project.commit_on_origin("latest/dev")

        result = run("fix-auth", env={"GITEX_DEFAULT_REMOTE_NAME": "upstream"})

        assert result.returncode == 0
        assert "git push --set-upstream upstream latest/temp/fix-auth" in result.stdout
        assert project.tip("latest/temp/fix-auth") == tip

    def test_unreachable_remote(self, project, run):
        """Test a failed fetch stops the command."""

        project.git().remote("set-url", "origin", project.path("missing.git"))
        before = project.refs()

        assert_refused(run("fix-auth"), "Failed to fetch from remote 'origin'.")
        assert project.refs() == before


class TestGitTempRefusals:
    """Test cases for names that are taken, and other refusals."""

    def test_refuses_taken_name_locally(self, project, run):
        """Test an existing local branch of the same name is refused."""

        project.git().branch("latest/temp/fix-auth")

        assert_refused(
            run("fix-auth"), "The branch 'latest/temp/fix-auth' already exists locally."
        )

    def test_refuses_taken_name_on_remote(self, project, run):
        """Test an existing branch of the same name on origin is refused."""

        project.git(project.colleague).push(
            "--quiet", "origin", "latest/dev:refs/heads/latest/temp/fix-auth"
        )

        result = run("fix-auth")

        assert_refused(
            result, "The branch 'latest/temp/fix-auth' already exists on 'origin'."
        )

    def test_same_slug_in_another_pipeline(self, make_project, bin, shell):
        """Test `temp/<slug>` is free where the remote only has `v1/temp/<slug>`."""

        project = make_project("dev", "v1/temp/fix-auth")

        assert project.run(bin, "fix-auth", shell=shell).returncode == 0

    def test_name_deleted_from_remote_is_free(self, project, run):
        """Test a stale remote-tracking branch does not make its name taken."""

        project.git().update_ref(
            "refs/remotes/origin/latest/temp/fix-auth", "latest/dev"
        )

        assert run("fix-auth").returncode == 0

    @pytest.mark.parametrize("directory", [True, False])
    def test_refuses_existing_worktree_path(self, project, run, directory):
        """Test an existing file or directory at the worktree path is refused."""

        path = project.path("latest-temp-fix-auth")
        if directory:
            os.mkdir(path)
        else:
            project.write(project.project, "latest-temp-fix-auth")
        before = project.refs()

        assert_refused(run("fix-auth"), f"'{path}' already exists.")
        assert project.refs() == before

    def test_refuses_outside_bare_layout(self, project, run):
        """Test an ordinary clone, with no `.bare` directory, is refused."""

        result = run("fix-auth", cwd=project.colleague)

        assert_refused(
            result, "The repository is not laid out for the pipeline workflow."
        )

    def test_refuses_worktree_elsewhere(self, project, run):
        """Test a worktree that is not beside `.bare` is refused."""

        nested = project.add_worktree("nested/other", "latest/test")

        result = run("fix-auth", cwd=nested)

        assert_refused(
            result, "The repository is not laid out for the pipeline workflow."
        )

    def test_refuses_project_root(self, project, run):
        """Test the directory that holds `.bare` is refused."""

        assert_refused(
            run("fix-auth", cwd=project.project), "Not inside a Git worktree."
        )

    def test_refuses_outside_repository(self, run, tmp_path):
        """Test a directory outside any repository is refused."""

        assert_refused(run("fix-auth", cwd=tmp_path), "Not inside a Git repository.")


class TestGitTempArguments:
    """Test cases for parsing the command line."""

    @pytest.mark.parametrize(
        "args",
        [
            ("--help",),
            ("-h",),
            ("--no-color", "--help"),
            ("--help", "--nope"),
            ("a", "b", "-h"),
        ],
    )
    def test_help(self, run, args):
        """Test the help flags beat every other argument, in any order."""

        result = run(*args)

        assert result.returncode == 0
        assert "Usage: git temp <slug>" in result.stdout
        assert result.stderr == ""

    @pytest.mark.parametrize(
        "slug", ["", "Fix", "fix_auth", "fix auth", "fix/auth", "fix-", "fíx"]
    )
    def test_refuses_invalid_slug(self, project, run, slug):
        """Test other characters, and a trailing hyphen, are refused."""

        before = project.refs()

        assert_refused(run(slug), f"Invalid slug '{slug}'.")
        assert project.refs() == before

    def test_refuses_too_long_slug(self, run):
        """Test a slug longer than 72 characters is refused."""

        assert_refused(run("a" * 73), "The slug is 73 characters long.")

    def test_refuses_invalid_id(self, run):
        """Test an identifier that Git does not allow in a branch name is refused."""

        result = run("fix-auth", "--id", "a b")

        assert_refused(result, "'latest/temp/a b-fix-auth' is not a valid branch name.")

    @pytest.mark.parametrize(
        "args, message",
        [
            ((), "A slug is required."),
            (("one", "two"), "Unexpected argument 'two'."),
            (("--nope", "one"), "Unknown option '--nope'."),
            (("one", "--id"), "--id requires a value."),
            (("one", "--id", ""), "--id requires a value."),
            (("one", "--id", "--pipeline", "v1"), "--id requires a value."),
            (("one", "--pipeline"), "--pipeline requires a value."),
            (("--id", "1", "one", "--id", "2"), "--id can only be given once."),
            (
                ("--pipeline", "a", "--pipeline", "a", "one"),
                "--pipeline can only be given once.",
            ),
        ],
    )
    def test_refuses_usage_error(self, run, args, message):
        """Test each usage error is refused, with a hint to try --help."""

        result = run(*args)

        assert_refused(result, message)
        assert "Try 'git temp --help' for more information." in result.stderr

    def test_no_color(self, run):
        """Test --no-color disables color, wherever it is given."""

        env = {"FORCE_COLOR": "1"}

        assert "\033[" in run("Bad", env=env).stderr
        assert "\033[" not in run("Bad", "--no-color", env=env).stderr
        assert "\033[" not in run("--no-color", "Bad", env=env).stderr
