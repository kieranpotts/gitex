"""
Test suite for git-release command.

Every test runs under both Bash and Dash. The parts of `lib/pipeline.sh` that
are shared with git-temp are tested in full in test_git_temp.py.
"""

import os

import pytest

TRUNKS = ("latest/dev", "latest/test", "latest/ready", "latest/release")


@pytest.fixture
def run(project, bin, shell):
    """Get a function that runs git-release in the default project."""

    def _run(*args, **kwargs):
        return project.run(bin, *args, shell=shell, **kwargs)

    return _run


def make_version(project, version="1.2.0", source="latest/test"):
    """Make a version commit on the source trunk, and return its hash."""

    commit = project.commit(project.default, f"{version}.txt", f"version: {version}")
    if source != project.git().branch("--show-current"):
        project.git().branch("--force", source, commit)
    return commit


def push_as_colleague(project, *refs):
    """Push refs from the colleague's clone."""

    project.git(project.colleague).push("--quiet", "origin", *refs)


def assert_refused(result, message):
    """Assert that the command failed with a message, and printed no data."""

    assert result.returncode == 1
    assert f"error: {message}" in result.stderr
    assert result.stdout == ""


class TestGitRelease:
    """Test cases for cutting a release."""

    def test_tags_and_moves_trunks(self, project, run):
        """Test the tag and both trunks point at the version commit, and the output."""

        commit = make_version(project)
        project.add_worktree("my-ready", "latest/ready")

        result = run("1.2.0")

        assert result.returncode == 0
        assert result.stderr == ""
        short = project.git().rev_parse("--short", commit)
        ready, release = project.path("my-ready"), project.path("latest-release")
        assert result.stdout.splitlines() == [
            "v1.2.0",
            f"Tagged {short} (version: 1.2.0).",
            f"Moved latest/ready to {short}, in {ready}.",
            f"Moved latest/release to {short}, in {release}.",
            "To publish: git push origin v1.2.0 latest/ready latest/release",
        ]
        for ref in ("v1.2.0", "latest/ready", "latest/release"):
            assert project.tip(ref) == commit
        for path in (ready, release):
            assert os.path.exists(os.path.join(path, "1.2.0.txt"))
            assert project.git(path).status("--porcelain") == ""

    def test_tag_is_annotated(self, project, run):
        """Test the tag is annotated, with the message `Release <version>`."""

        make_version(project)

        run("1.2.0")

        assert project.git().cat_file("-t", "v1.2.0") == "tag"
        assert (
            project.git().for_each_ref("--format=%(contents:subject)", "refs/tags")
            == "Release 1.2.0"
        )

    @pytest.mark.parametrize("setting", ["tag.gpgSign", "commit.gpgSign"])
    def test_tag_is_signed_when_configured(self, project, run, setting):
        """Test either setting makes a signed tag, with a stand-in for GPG."""

        make_version(project)
        gpg = project.path("gpg")
        with open(gpg, "w") as f:
            f.write(
                "#!/bin/sh\ncat >/dev/null\necho '[GNUPG:] SIG_CREATED ' >&2\n"
                "echo '-----BEGIN PGP SIGNATURE-----'\necho '-----END PGP SIGNATURE-----'\n"
            )
        os.chmod(gpg, 0o755)
        project.git().config("--local", "gpg.program", gpg)
        project.git().config("--local", setting, "yes")

        assert run("1.2.0").returncode == 0
        assert "BEGIN PGP SIGNATURE" in project.git().cat_file("tag", "v1.2.0")

    def test_failed_tag_moves_nothing(self, project, run):
        """Test a tag that cannot be signed stops the release before any trunk moves."""

        make_version(project)
        project.git().config("--local", "gpg.program", "false")
        project.git().config("--local", "tag.gpgSign", "true")
        before = project.refs()

        assert_refused(run("1.2.0"), "Failed to create the tag 'v1.2.0'.")
        assert project.refs() == before

    def test_source_trunk_falls_back_to_dev(self, make_project, bin, shell):
        """Test the version commit is found on dev, where there is no test trunk."""

        project = make_project("latest/dev", "latest/ready", "latest/release")
        commit = make_version(project, source="latest/dev")

        assert project.run(bin, "1.2.0", shell=shell).returncode == 0
        assert project.tip("latest/release") == commit

    def test_leading_v_is_dropped(self, project, run):
        """Test `v1.2.0` means the same as `1.2.0`."""

        make_version(project)

        assert run("v1.2.0").stdout.startswith("v1.2.0\n")

    def test_ready_not_moved_past_version_commit(self, project, run):
        """Test later commits on the source trunk stay off ready."""

        commit = make_version(project)
        later = project.commit(project.default, "later.txt", "fix: later")
        project.git().branch("--force", "latest/test", later)

        assert run("1.2.0").returncode == 0
        assert project.tip("latest/ready") == commit

    def test_first_release_creates_release_trunk(self, make_project, bin, shell):
        """Test --pipeline, and that a missing release trunk is created with no upstream."""

        project = make_project("latest/dev", "v2/dev", "v2/ready")
        project.git().switch("--quiet", "v2/dev")
        commit = make_version(project, "2.0.0", "v2/dev")
        project.git().switch("--quiet", "latest/dev")

        result = project.run(bin, "2.0.0", "--pipeline", "v2", shell=shell)

        assert result.returncode == 0
        path = project.path("v2-release")
        assert f"Created v2/release at {commit[:7]}, in {path}." in result.stdout
        assert project.git(path).branch("--show-current") == "v2/release"
        assert project.tip("v2/release") == commit
        assert (
            project.git().for_each_ref("--format=%(upstream)", "refs/heads/v2/release")
            == ""
        )

    def test_pre_release_tags_only(self, make_project, bin, shell):
        """Test a pre-release is only tagged, and needs no ready trunk."""

        project = make_project("latest/dev", "latest/release")
        old = project.tip("latest/release")
        commit = make_version(project, "1.3.0-rc.0", "latest/dev")

        result = project.run(bin, "1.3.0-rc.0", shell=shell)

        assert result.returncode == 0
        assert result.stdout.splitlines()[2:] == [
            "To publish: git push origin v1.3.0-rc.0"
        ]
        assert project.tip("v1.3.0-rc.0") == commit
        assert project.tip("latest/release") == old
        assert project.run(bin, "1.3.0-rc.0", shell=shell).returncode == 2

    def test_dirty_worktree_that_need_not_move(self, project, run):
        """Test uncommitted changes in the current worktree are left alone."""

        make_version(project)
        project.write(project.default, "file1.txt", "Changed")

        assert run("1.2.0").returncode == 0
        assert project.git().status("--porcelain") == " M file1.txt"

    def test_detached_head_uses_default_worktree(self, project, run):
        """Test a detached HEAD falls back to the pipeline of the `default` worktree."""

        make_version(project)
        other = project.add_worktree("other", "latest/dev~0")

        assert run("1.2.0", cwd=other).returncode == 0

    def test_trunks_fast_forwarded_from_remote(self, project, run):
        """Test a version commit that is only on origin is found, and released."""

        project.git(project.colleague).switch("--quiet", "latest/test")
        commit = project.commit(project.colleague, "v.txt", "version: 1.2.0")
        push_as_colleague(project, "latest/test")

        assert run("1.2.0").returncode == 0
        assert project.tip("latest/release") == commit

    def test_no_remote(self, project, run):
        """Test a repository with no origin warns, and releases from local refs."""

        make_version(project)
        project.git().remote("remove", "origin")

        result = run("1.2.0")

        assert result.returncode == 0
        assert "warning: There is no remote 'origin'" in result.stderr
        assert "To publish" not in result.stdout

    def test_nothing_pushed(self, project, run):
        """Test origin is unchanged after a successful run."""

        make_version(project)
        before = project.refs(project.origin)

        assert run("1.2.0").returncode == 0
        assert project.refs(project.origin) == before


class TestGitReleaseAgain:
    """Test cases for finishing a release, and for one that is complete."""

    def test_resumes_after_a_failure(self, project, run):
        """Test a run that stops between the trunks can be run again to finish."""

        commit = make_version(project)
        path = project.add_worktree("my-release", "latest/release")
        lock = os.path.join(
            project.git(path).rev_parse("--absolute-git-dir"), "index.lock"
        )
        project.write(path, lock, "")

        result = run("1.2.0")
        assert result.returncode == 1
        assert "error: Failed to move 'latest/release'" in result.stderr
        assert "run 'git release 1.2.0' again" in result.stderr
        tag = project.git().rev_parse("v1.2.0")
        assert project.tip("latest/ready") == commit

        os.remove(lock)
        result = run("1.2.0")
        assert result.returncode == 0
        assert "Already tagged" in result.stdout
        assert "latest/ready to" not in result.stdout
        assert project.tip("latest/release") == commit
        assert project.git().rev_parse("v1.2.0") == tag

    def test_complete_release_exits_2(self, project, run):
        """Test a second run changes nothing, even with a dirty worktree."""

        make_version(project)
        run("1.2.0")
        project.write(project.path("latest-ready"), "file1.txt", "Changed")
        before = project.refs()

        result = run("1.2.0")

        assert result.returncode == 2
        assert result.stdout == "v1.2.0\n"
        assert project.refs() == before


class TestGitReleaseTags:
    """Test cases for tags that already exist."""

    def test_refuses_tag_on_other_commit(self, project, run):
        """Test a tag that points elsewhere is refused, and left alone."""

        project.git().tag("-a", "v1.2.0", "-m", "Release 1.2.0")
        make_version(project)
        before = project.refs()

        assert_refused(
            run("1.2.0"), "The tag 'v1.2.0' already exists, but not on the version"
        )
        assert project.refs() == before

    def test_refuses_lightweight_tag(self, project, run):
        """Test a lightweight tag on the version commit is refused."""

        make_version(project)
        project.git().tag("v1.2.0")

        assert_refused(
            run("1.2.0"), "The tag 'v1.2.0' already exists, but is not an annotated"
        )

    def test_refuses_remote_tag_on_unknown_commit(self, project, run):
        """Test a tag on origin is found, even on a commit that no branch has."""

        make_version(project)
        project.git(project.colleague).switch("--quiet", "--detach")
        project.commit(project.colleague, "stray.txt", "fix: stray")
        project.git(project.colleague).tag("-a", "v1.2.0", "-m", "Release 1.2.0")
        push_as_colleague(project, "v1.2.0")

        assert_refused(
            run("1.2.0"), "The tag 'v1.2.0' already exists, but not on the version"
        )

    def test_refuses_tag_that_differs_from_remote(self, project, run):
        """Test two different tags for the same version are refused."""

        make_version(project)
        project.git().tag("-a", "v1.2.0", "-m", "Mine")
        project.git(project.colleague).tag("-a", "v1.2.0", "-m", "Theirs")
        push_as_colleague(project, "v1.2.0")

        assert_refused(
            run("1.2.0"), "The tag 'v1.2.0' is not the same as the one on 'origin'."
        )

    def test_other_moved_tag_is_ignored(self, project, run):
        """Test a floating tag, eg. `v1`, that has moved on origin does not matter."""

        make_version(project)
        project.git().tag("v1")
        project.git(project.colleague).tag("v1")
        push_as_colleague(project, "v1")

        assert run("1.2.0").returncode == 0


class TestGitReleaseRefusals:
    """Test cases for each other refusal."""

    @pytest.mark.parametrize("trunk", ["latest/ready", "latest/release"])
    def test_refuses_trunk_past_version_commit(self, project, run, trunk):
        """Test a trunk that has moved past the version commit is refused."""

        make_version(project)
        later = project.commit(project.default, "later.txt", "fix: later")
        project.git().branch("--force", trunk, later)
        before = project.refs()

        assert_refused(
            run("1.2.0"), f"'{trunk}' has already moved past the version commit"
        )
        assert project.refs() == before

    def test_refuses_missing_ready_trunk(self, make_project, bin, shell):
        """Test a pipeline with no ready trunk is refused."""

        project = make_project("latest/dev")
        make_version(project, source="latest/dev")

        result = project.run(bin, "1.2.0", shell=shell)

        assert_refused(result, "There is no release-ready trunk 'latest/ready'.")

    def test_refuses_missing_pipeline(self, run):
        """Test a pipeline with no trunks is refused."""

        assert_refused(
            run("1.2.0", "--pipeline", "v9"), "There is no trunk 'v9/test' or 'v9/dev'"
        )

    def test_refuses_missing_version_commit(self, project, run):
        """Test a version commit that has only reached dev is refused."""

        project.commit(project.default, "one.txt", "version: 1.2.0")

        message = "No commit on 'latest/test' has the subject 'version: 1.2.0'."
        assert_refused(run("1.2.0"), message)

    @pytest.mark.parametrize(
        "message",
        ["fix: one\n\nversion: 1.2.0", "version: 1.2.0-rc.0", "version: 1.2.01"],
    )
    def test_ignores_similar_commits(self, project, run, message):
        """Test a version in a commit's body, or a longer version, does not count."""

        commit = project.commit(project.default, "one.txt", message)
        project.git().branch("--force", "latest/test", commit)

        assert_refused(run("1.2.0"), "No commit on 'latest/test'")

    def test_refuses_several_version_commits(self, project, run):
        """Test several commits with the same version subject are refused."""

        project.commit(project.default, "one.txt", "version: 1.2.0")
        make_version(project)

        assert_refused(
            run("1.2.0"), "Several commits on 'latest/test' have the subject"
        )

    @pytest.mark.parametrize("trunk", ["latest/ready", "latest/release"])
    def test_refuses_dirty_trunk_worktree(self, project, run, trunk):
        """Test uncommitted changes in a trunk that has to move are refused."""

        make_version(project)
        path = project.add_worktree("trunk", trunk)
        project.write(path, "untracked.txt")
        before = project.refs()

        assert_refused(run("1.2.0"), f"The worktree '{path}' has uncommitted changes.")
        assert project.refs() == before

    def test_refuses_diverged_trunk(self, project, run):
        """Test a local trunk that has diverged from origin is refused."""

        make_version(project)
        project.commit_on_origin("latest/test")

        assert_refused(
            run("1.2.0"), "Branch 'latest/test' has diverged from 'origin/latest/test'."
        )

    def test_refuses_existing_worktree_path(self, project, run):
        """Test nothing is created where a worktree's path is taken."""

        make_version(project)
        project.write(project.project, "latest-release")
        before = project.refs()

        assert_refused(run("1.2.0"), "Cannot create a worktree for 'latest/release'")
        assert project.refs() == before
        assert not os.path.exists(project.path("latest-ready"))

    def test_refuses_outside_bare_layout(self, project, run):
        """Test an ordinary clone is refused."""

        message = "The repository is not laid out for the pipeline workflow."
        assert_refused(run("1.2.0", cwd=project.colleague), message)


class TestGitReleaseArguments:
    """Test cases for parsing the command line."""

    @pytest.mark.parametrize(
        "args", [("--help",), ("-h",), ("--no-color", "--help"), ("--help", "--nope")]
    )
    def test_help(self, run, args):
        """Test the help flags beat every other argument, in any order."""

        result = run(*args)

        assert result.returncode == 0
        assert "Usage: git release <version>" in result.stdout
        assert result.stderr == ""

    @pytest.mark.parametrize(
        "version",
        [
            "",
            "v",
            "1.2",
            "1.2.0.0",
            "01.2.0",
            "1.2.0-rc",
            "1.2.0-rc.01",
            "1.2.0-RC.1",
            "vv1.2.0",
        ]
        + ["1.2.x", "1.2.0\n", "1.2.0\n1.2.0", "1.2.0+build"],
    )
    def test_refuses_malformed_version(self, run, version):
        """Test anything but a semantic version is refused."""

        assert_refused(run(version), f"'{version}' is not a semantic version.")

    @pytest.mark.parametrize(
        "args, message",
        [
            ((), "A version is required."),
            (("1.2.0", "1.3.0"), "Unexpected argument '1.3.0'."),
            (("--nope", "1.2.0"), "Unknown option '--nope'."),
            (("1.2.0", "--pipeline"), "--pipeline requires a value."),
            (
                ("--pipeline", "a", "--pipeline", "a", "1.2.0"),
                "--pipeline can only be given once.",
            ),
        ],
    )
    def test_refuses_usage_error(self, run, args, message):
        """Test each usage error is refused, with a hint to try --help."""

        result = run(*args)

        assert_refused(result, message)
        assert "Try 'git release --help' for more information." in result.stderr

    def test_no_color(self, run):
        """Test --no-color disables color, wherever it is given."""

        env = {"FORCE_COLOR": "1"}

        assert "\033[" in run("bad", env=env).stderr
        assert "\033[" not in run("bad", "--no-color", env=env).stderr
        assert "\033[" not in run("--no-color", "bad", env=env).stderr
