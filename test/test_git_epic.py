"""
Test suite for git-epic command.

git-epic shares its behavior with git-temp, apart from the branch name's type
component. The shared behavior is tested in full in test_git_temp.py, so this
file covers what differs, the option parsing, which each script does for
itself, and a smoke test of the shared path. Every test runs under both Bash
and Dash.
"""

import pytest


@pytest.fixture
def run(project, bin, shell):
    """Get a function that runs git-epic in the default project."""

    def _run(*args, **kwargs):
        return project.run(bin, *args, shell=shell, **kwargs)

    return _run


def assert_refused(result, message):
    """Assert that the command failed with a message, and printed no data."""

    assert result.returncode == 1
    assert f"error: {message}" in result.stderr
    assert result.stdout == ""


class TestGitEpic:
    """Test cases for creating an epic branch."""

    def test_creates_epic_branch_in_new_worktree(self, project, run):
        """Test the branch is cut from the updated tip of dev, in a sibling worktree."""

        tip = project.commit_on_origin("latest/dev")
        before = project.refs(project.origin)

        result = run("billing-v2-rewrite")

        assert result.returncode == 0
        assert result.stderr == ""
        path = project.path("latest-epic-billing-v2-rewrite")
        assert (
            project.git(path).branch("--show-current")
            == "latest/epic/billing-v2-rewrite"
        )
        assert project.tip("HEAD", path) == tip
        assert project.refs(project.origin) == before

    def test_output_lines(self, project, run):
        """Test stdout gives the branch, the worktree path, the start point, and the push command."""

        result = run("billing-v2-rewrite")

        short = project.git().rev_parse("--short", "latest/dev")
        assert result.stdout.splitlines() == [
            "latest/epic/billing-v2-rewrite",
            project.path("latest-epic-billing-v2-rewrite"),
            f"Cut from latest/dev at {short}.",
            "To publish: git push --set-upstream origin latest/epic/billing-v2-rewrite",
        ]

    def test_id_and_pipeline(self, make_project, bin, shell):
        """Test --id PRD-187 --pipeline v1 gives `v1/epic/PRD-187-<slug>`, cut from `v1/dev`."""

        project = make_project("latest/dev", "v1/dev")
        tip = project.commit_on_origin("v1/dev")

        result = project.run(
            bin, "auth-overhaul", "--id", "PRD-187", "--pipeline", "v1", shell=shell
        )

        assert result.returncode == 0
        assert project.tip("v1/epic/PRD-187-auth-overhaul") == tip

    def test_unnamed_pipeline(self, make_project, bin, shell):
        """Test a branch cut from `dev` is `epic/<slug>`, with no prefix."""

        project = make_project("dev")

        result = project.run(bin, "auth-overhaul", shell=shell)

        assert result.returncode == 0
        assert result.stdout.splitlines()[:2] == [
            "epic/auth-overhaul",
            project.path("epic-auth-overhaul"),
        ]

    def test_run_from_epic_worktree(self, project, run):
        """Test the pipeline is read from an epic branch, even one named after a trunk."""

        run("release")

        result = run("auth-overhaul", cwd=project.path("latest-epic-release"))

        assert result.stdout.startswith("latest/epic/auth-overhaul\n")

    def test_same_slug_as_temp_branch(self, project, run):
        """Test a temp branch with the same slug does not make the name taken."""

        project.git().branch("latest/temp/auth-overhaul")

        assert run("auth-overhaul").returncode == 0

    def test_refuses_taken_name(self, project, run):
        """Test an existing epic branch of the same name is refused."""

        project.git().branch("latest/epic/auth-overhaul")

        result = run("auth-overhaul")

        assert_refused(
            result, "The branch 'latest/epic/auth-overhaul' already exists locally."
        )


class TestGitEpicArguments:
    """Test cases for parsing the command line."""

    @pytest.mark.parametrize(
        "args", [("--help",), ("-h",), ("--no-color", "--help"), ("--help", "--nope")]
    )
    def test_help(self, run, args):
        """Test the help flags beat every other argument, in any order."""

        result = run(*args)

        assert result.returncode == 0
        assert "Usage: git epic <slug>" in result.stdout
        assert "git temp" not in result.stdout
        assert result.stderr == ""

    def test_refuses_invalid_slug(self, project, run):
        """Test an invalid slug is refused, and nothing is changed."""

        before = project.refs()

        assert_refused(run("Auth_Overhaul"), "Invalid slug 'Auth_Overhaul'.")
        assert project.refs() == before

    @pytest.mark.parametrize(
        "args, message",
        [
            ((), "A slug is required."),
            (("one", "two"), "Unexpected argument 'two'."),
            (("--nope", "one"), "Unknown option '--nope'."),
            (("one", "--id"), "--id requires a value."),
            (("one", "--pipeline", "--id", "1"), "--pipeline requires a value."),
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
        assert "Try 'git epic --help' for more information." in result.stderr

    def test_no_color(self, run):
        """Test --no-color disables color, wherever it is given."""

        env = {"FORCE_COLOR": "1"}

        assert "\033[" in run("Bad", env=env).stderr
        assert "\033[" not in run("Bad", "--no-color", env=env).stderr
        assert "\033[" not in run("--no-color", "Bad", env=env).stderr
