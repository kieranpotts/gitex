"""
Test suite for git-integrate command.

Every test runs under both Bash and Dash. The parts of `lib/pipeline.sh` that
are shared with git-temp are tested in full in test_git_temp.py.
"""

import os

import pytest

TEMP = "latest/temp/work"
EPIC = "latest/epic/work"


@pytest.fixture
def run(project, bin, shell):
    """Get a function that runs git-integrate in the default project."""

    def _run(*args, **kwargs):
        return project.run(bin, *args, shell=shell, **kwargs)

    return _run


def start(project, branch, *messages, trunk="latest/dev"):
    """
    Create a branch in a new worktree, with one commit per message, and return
    the worktree's path. The commits add the files work0.txt, work1.txt, etc.
    """

    project.git().branch("--no-track", branch, trunk)
    path = project.add_worktree(branch.replace("/", "-"), branch)
    for index, message in enumerate(messages):
        project.commit(path, f"work{index}.txt", message)
    return path


def subjects(project, revisions):
    """List the subjects of the commits in a range, newest first."""

    return project.git().log("--format=%s", revisions).splitlines()


def add_hook(project, name, script):
    """Add an executable Git hook to the project."""

    path = project.path(f".bare/hooks/{name}")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(f"#!/bin/sh\n{script}\n")
    os.chmod(path, 0o755)


def assert_refused(result, message, stdout=""):
    """Assert that the command failed with a message, and only the given data."""

    assert result.returncode == 1
    assert f"error: {message}" in result.stderr
    assert result.stdout == stdout


def assert_clean(project, *paths):
    """Assert that worktrees have no changes, and no operation in progress."""

    for path in paths:
        assert project.git(path).status("--porcelain") == ""
        git_dir = project.git(path).rev_parse("--absolute-git-dir")
        for name in ("MERGE_HEAD", "SQUASH_MSG", "rebase-merge", "rebase-apply"):
            assert not os.path.exists(os.path.join(git_dir, name))


class TestGitIntegrateTemp:
    """Test cases for integrating a temp branch into the development trunk."""

    def test_rebases_then_fast_forwards(self, project, run):
        """Test each commit lands on the updated trunk, with no merge commit."""

        path = start(project, TEMP, "step: one", "fix: two")
        remote_tip = project.commit_on_origin("latest/dev")

        result = run(cwd=path)

        assert result.returncode == 0
        assert result.stderr == ""
        assert subjects(project, f"{remote_tip}..latest/dev") == [
            "fix: two",
            "step: one",
        ]
        assert project.tip("latest/dev") == project.tip(TEMP)
        assert project.git().branch("--show-current") == "latest/dev"
        assert project.git(path).branch("--show-current") == TEMP
        assert os.path.exists(os.path.join(project.default, "work1.txt"))
        assert_clean(project, path, project.default)

    def test_output_lines(self, project, run):
        """Test stdout gives the target, its worktree, the strategy, and the push command."""

        result = run(cwd=start(project, TEMP, "fix: one"))

        short = project.git().rev_parse("--short", "latest/dev")
        assert result.stdout.splitlines() == [
            f"latest/dev {short}",
            project.default,
            "rebase-and-fast-forward",
            "To publish: git push origin latest/dev",
        ]

    def test_unnamed_pipeline(self, make_project, bin, shell):
        """Test `temp/<slug>` into `dev`, with no pipeline prefix."""

        project = make_project("dev")
        path = start(project, "temp/work", "fix: one", trunk="dev")

        result = project.run(bin, cwd=path, shell=shell)

        assert result.returncode == 0
        assert project.tip("dev") == project.tip("temp/work")

    def test_remote_copy_of_temp_is_not_pulled(self, project, run):
        """Test the local copy of a temp branch is taken as it is, with a warning."""

        path = start(project, TEMP, "fix: one")
        project.git(path).push("--quiet", "origin", TEMP)
        project.git(project.colleague).fetch("--quiet", "origin")
        project.commit_on_origin(TEMP, "stray.txt")
        project.commit_on_origin("latest/dev")

        result = run(cwd=path)

        assert result.returncode == 0
        assert not os.path.exists(os.path.join(project.default, "stray.txt"))
        assert f"warning: '{TEMP}' was rebased" in result.stderr

    def test_other_branches_are_not_moved(self, project, run):
        """Test `rebase.updateRefs` does not make the rebase move other branches."""

        project.git().config("--local", "rebase.updateRefs", "true")
        path = start(project, TEMP, "step: one")
        project.git(path).branch("latest/temp/stacked")
        stacked = project.tip("latest/temp/stacked")
        project.commit(path, "two.txt", "fix: two")
        project.commit_on_origin("latest/dev")

        assert run(cwd=path).returncode == 0
        assert project.tip("latest/temp/stacked") == stacked

    def test_run_from_directory_that_the_trunk_lacks(self, project, run):
        """Test running from a subdirectory that only exists on the temp branch."""

        path = start(project, TEMP)
        os.mkdir(os.path.join(path, "src"))
        project.commit(path, "src/new.txt", "fix: one")
        project.commit_on_origin("latest/dev")

        assert run(cwd=os.path.join(path, "src")).returncode == 0
        assert os.path.exists(os.path.join(project.default, "src/new.txt"))

    def test_conflict(self, project, run):
        """Test a conflict lists the paths, and leaves both branches as they were."""

        path = start(project, TEMP)
        project.commit(path, "é file.txt", "fix: one", "Ours")
        project.commit(project.default, "é file.txt", "fix: other", "Theirs")
        before = project.refs()

        result = run(cwd=path)

        message = f"Rebasing '{TEMP}' onto 'latest/dev' stopped on a conflict."
        assert_refused(result, message, "é file.txt\n")
        assert "--continue" not in result.stderr
        assert project.refs() == before
        assert_clean(project, path, project.default)

    def test_failed_fast_forward_restores_temp(self, project, run):
        """Test the temp branch is put back if the trunk cannot be moved."""

        path = start(project, TEMP, "fix: one")
        project.commit(project.default, "other.txt", "fix: other")
        git_dir = project.git().rev_parse("--absolute-git-dir")
        project.write(git_dir, "index.lock", "")
        before = project.refs()

        assert_refused(run(cwd=path), "Failed to fast-forward 'latest/dev'")
        assert project.refs() == before

    @pytest.mark.parametrize("flag", ["WIP", "TEMPORARY"])
    def test_refuses_unfinished_commit(self, project, run, flag):
        """Test a temp branch with a WIP or TEMPORARY commit is refused."""

        path = start(project, TEMP, f"fix: one - {flag}", "fix: two")
        before = project.refs()

        result = run(cwd=path)

        assert_refused(
            result, f"'{TEMP}' has a commit that must not reach 'latest/dev'"
        )
        assert project.refs() == before


class TestGitIntegrateEpic:
    """Test cases for squashing an epic, and for merging the trunk into one."""

    @pytest.mark.parametrize("merge_ff", ["true", "false", "only"])
    def test_merges_down_then_squashes(self, project, run, merge_ff):
        """Test the epic gets a merge commit, and dev one commit with the epic's files."""

        project.git().config("--local", "merge.ff", merge_ff)
        path = start(project, EPIC, "step: one", "behavior: two")
        remote_tip = project.commit_on_origin("latest/dev")

        result = run("-m", "rewrite billing", cwd=path)

        assert result.returncode == 0
        assert result.stderr == ""
        assert subjects(project, f"{remote_tip}..latest/dev") == [
            "behavior: rewrite billing"
        ]
        assert (
            project.git().log("-1", "--format=%s", EPIC)
            == "merge: sync with latest/dev"
        )
        assert project.git().diff(EPIC, "latest/dev") == ""
        assert result.stdout.splitlines()[1:] == [
            project.default,
            "merge-down-and-squash",
            f"To publish: git push origin latest/dev {EPIC}",
        ]
        assert_clean(project, path, project.default)

    def test_message(self, project, run):
        """Test the type, the flag, and the body, which lists the commits oldest first."""

        messages = [
            "chore: one - INCOMPAT",
            "untyped - WIP",
            "fix: three - BREAKING",
            "wizardry: four",
            "quality: five - INCOMPAT",
        ]

        run("-m", "rewrite billing", cwd=start(project, EPIC, *messages))

        assert project.git().log("-1", "--format=%B", "latest/dev").splitlines() == [
            "fix: rewrite billing - BREAKING",
            "",
            *[f"- {message}" for message in messages],
        ]

    @pytest.mark.parametrize(
        "messages, subject",
        [
            (["fix: a", "behavior: b"], "behavior: x"),
            (["quality: a", "fix: b"], "fix: x"),
            (["maintenance: a", "quality: b"], "quality: x"),
            (["step: a", "maintenance: b"], "maintenance: x"),
            (["refactor: a", "step: b"], "step: x"),
            (["style: a", "refactor: b"], "refactor: x"),
            (["chore: a", "style: b"], "style: x"),
            (["behavior", "chore: b"], "chore: x"),
            (["fix: a - INCOMPAT", "fix: b"], "fix: x - INCOMPAT"),
            (["fix: a - WIP", "fix: b - TEMPORARY", "fix: c - EXPERIMENT"], "fix: x"),
        ],
    )
    def test_subject(self, project, run, messages, subject):
        """Test the ranking of the types, and which flags are kept."""

        assert run("-m", "x", cwd=start(project, EPIC, *messages)).returncode == 0
        assert project.git().log("-1", "--format=%s", "latest/dev") == subject

    def test_refuses_epic_without_ranked_type(self, project, run):
        """Test an epic with no recognized commit type is refused."""

        path = start(project, EPIC, "untyped", "wizardry: two")

        assert_refused(run("-m", "x", cwd=path), f"No commit on '{EPIC}' has a type")

    def test_subject_length(self, project, run):
        """Test a long subject warns, and one over 72 characters is refused, without changes."""

        path = start(project, EPIC, "fix: one")
        project.commit(project.default, "other.txt", "fix: other")
        before = project.refs()

        # The prefix is 5 characters long. An accented letter counts as one.
        env = {"LC_ALL": "C.UTF-8"}
        result = run("-m", "é" * 68, cwd=path, env=env)
        assert_refused(
            result, "The squash commit's subject would be 73 characters long"
        )
        assert project.refs() == before

        result = run("-m", "é" * 67, cwd=path, env=env)
        assert result.returncode == 0
        assert (
            "warning: The squash commit's subject is 72 characters long."
            in result.stderr
        )

    def test_epic_is_fast_forwarded(self, project, run):
        """Test a colleague's commits on the epic are integrated too."""

        path = start(project, EPIC, "fix: one")
        project.git(path).push("--quiet", "origin", EPIC)
        project.git(project.colleague).fetch("--quiet", "origin")
        project.commit_on_origin(EPIC, "colleague.txt")

        assert run("-m", "x", cwd=path).returncode == 0
        assert os.path.exists(os.path.join(project.default, "colleague.txt"))

    @pytest.mark.parametrize("trunk_moves_on", [False, True])
    def test_squashed_epic_exits_2(self, project, run, trunk_moves_on):
        """Test a second run has nothing to do, even once the trunk has moved on."""

        path = start(project, EPIC, "fix: one")
        run("-m", "x", cwd=path)
        if trunk_moves_on:
            project.commit(project.default, "later.txt", "fix: later")
        before = project.refs()

        result = run("-m", "x", cwd=path)

        assert result.returncode == 2
        assert project.refs() == before

    def test_conflict(self, project, run):
        """Test a conflict lists the paths, and leaves both branches as they were."""

        path = start(project, EPIC)
        project.commit(path, "file1.txt", "fix: one", "Ours")
        project.commit(project.default, "file1.txt", "fix: other", "Theirs")
        before = project.refs()

        result = run("-m", "x", cwd=path)

        message = f"Merging 'latest/dev' into '{EPIC}' stopped on a conflict."
        assert_refused(result, message, "file1.txt\n")
        assert project.refs() == before
        assert_clean(project, path, project.default)

    def test_hook_rejects_squash(self, project, run):
        """Test the trunk is put back, the epic keeps its merge, and a rerun works."""

        path = start(project, EPIC, "fix: one")
        dev = project.commit(project.default, "other.txt", "fix: other")
        add_hook(
            project,
            "commit-msg",
            'if grep -q "^fix: bad" "$1"; then echo Rejected.; exit 1; fi',
        )

        result = run("-m", "bad", cwd=path)

        assert_refused(result, "Failed to commit the squashed epic to 'latest/dev'.")
        assert "Rejected." in result.stderr
        assert project.tip("latest/dev") == dev
        assert (
            subjects(project, f"{EPIC}~1..{EPIC}")[0] == "merge: sync with latest/dev"
        )
        assert_clean(project, path, project.default)
        assert run("-m", "good", cwd=path).returncode == 0

    def test_hook_rejects_merge_down(self, project, run):
        """Test a rejected merge commit leaves both branches as they were."""

        path = start(project, EPIC, "fix: one")
        project.commit(project.default, "other.txt", "fix: other")
        add_hook(project, "commit-msg", 'grep -qv "^merge:" "$1" || exit 1')
        before = project.refs()

        assert_refused(
            run("-m", "x", cwd=path), f"Merging 'latest/dev' into '{EPIC}' failed."
        )
        assert project.refs() == before
        assert_clean(project, path, project.default)

    @pytest.mark.parametrize("target", [EPIC, "epic/work"])
    def test_dev_into_epic(self, project, run, target):
        """Test dev is merged into the epic, in the epic's worktree."""

        path = start(project, EPIC, "fix: one")
        dev = project.commit(project.default, "other.txt", "fix: other")

        result = run(target)

        assert result.returncode == 0
        assert result.stdout.splitlines()[1:] == [
            path,
            "merge-commit",
            f"To publish: git push origin {EPIC}",
        ]
        assert project.tip(f"{EPIC}^2") == dev
        assert (
            project.git().log("-1", "--format=%s", EPIC)
            == "merge: sync with latest/dev"
        )
        assert project.tip("latest/dev") == dev

    def test_dev_into_epic_conflict(self, project, run):
        """Test a conflict in the epic's worktree is undone there."""

        path = start(project, EPIC)
        project.commit(path, "file1.txt", "fix: one", "Ours")
        project.commit(project.default, "file1.txt", "fix: other", "Theirs")
        before = project.refs()

        result = run(EPIC)

        message = f"Merging 'latest/dev' into '{EPIC}' stopped on a conflict."
        assert_refused(result, message, "file1.txt\n")
        assert project.refs() == before
        assert_clean(project, path, project.default)

    def test_refuses_epic_without_message(self, project, run):
        """Test an epic into dev without -m is refused."""

        path = start(project, EPIC, "fix: one")

        assert_refused(run(cwd=path), "A description is required to squash an epic.")


class TestGitIntegrateTrunks:
    """Test cases for promoting one trunk to the next."""

    @pytest.mark.parametrize("target", ["test", "latest/test"])
    def test_dev_into_test(self, project, run, target):
        """Test the promotion, in a new worktree, with or without the pipeline's prefix."""

        dev = project.commit(project.default, "one.txt", "fix: one")

        result = run(target)

        path = project.path("latest-test")
        assert result.returncode == 0
        assert result.stdout.splitlines() == [
            f"latest/test {project.git().rev_parse('--short', dev)}",
            path,
            "fast-forward",
            "To publish: git push origin latest/test",
        ]
        assert project.tip("latest/test") == dev
        assert project.git(path).branch("--show-current") == "latest/test"

    @pytest.mark.parametrize(
        "source, target", [("test", "ready"), ("ready", "release")]
    )
    def test_later_promotions(self, project, run, source, target):
        """Test the other promotions, where the source is fast-forwarded from origin first."""

        tip = project.commit_on_origin(f"latest/{source}")
        path = project.add_worktree("source", f"latest/{source}")

        assert run(target, cwd=path).returncode == 0
        assert project.tip(f"latest/{target}") == tip

    def test_dev_into_ready_without_test_trunk(self, make_project, bin, shell):
        """Test dev is promoted straight to ready where there is no test trunk."""

        project = make_project("latest/dev", "latest/ready")
        dev = project.commit(project.default, "one.txt", "fix: one")

        assert project.run(bin, "ready", shell=shell).returncode == 0
        assert project.tip("latest/ready") == dev

    def test_refuses_dev_into_ready_with_test_trunk(self, project, run):
        """Test dev into ready is refused where there is a test trunk."""

        assert_refused(
            run("ready"), "'latest/dev' cannot be promoted straight to 'latest/ready'."
        )

    def test_refuses_non_fast_forward(self, project, run):
        """Test a target with a commit of its own is refused, and gets no worktree."""

        project.commit_on_origin("latest/test")
        project.commit(project.default, "one.txt", "fix: one")

        result = run("test")

        assert_refused(
            result, "'latest/test' cannot be fast-forwarded to 'latest/dev'."
        )
        assert not os.path.exists(project.path("latest-test"))

    def test_refuses_trunk_source_without_target(self, run):
        """Test a trunk source with no target is refused."""

        assert_refused(run(), "A target is required, because 'latest/dev' is a trunk.")

    def test_refuses_existing_worktree_path(self, project, run):
        """Test a file at the target's new worktree path is refused."""

        project.commit(project.default, "one.txt", "fix: one")
        project.write(project.project, "latest-test")

        assert_refused(run("test"), "Cannot create a worktree for 'latest/test'")


class TestGitIntegrateRefusals:
    """Test cases for each other refusal, and for having nothing to do."""

    def test_already_integrated_exits_2(self, project, run):
        """Test the target is printed as it stands, and no worktree is created."""

        short = project.git().rev_parse("--short", "latest/dev")

        result = run(cwd=start(project, TEMP))
        assert result.returncode == 2
        assert result.stdout == f"latest/dev {short}\n{project.default}\n"

        result = run("test")
        assert result.returncode == 2
        assert result.stdout == f"latest/test {short}\n\n"
        assert not os.path.exists(project.path("latest-test"))

    @pytest.mark.parametrize("target", ["latest/test", "latest/release", EPIC, TEMP])
    def test_refuses_pair_not_in_table(self, project, run, target):
        """Test a temp branch goes nowhere but dev."""

        project.git().branch(EPIC)
        path = start(project, TEMP, "fix: one")

        assert_refused(
            run(target, cwd=path), f"'{TEMP}' cannot be integrated into '{target}'."
        )

    def test_refuses_backport(self, make_project, bin, shell):
        """Test a target in another pipeline is refused."""

        project = make_project("latest/dev", "v2/dev")
        path = start(project, TEMP, "fix: one")

        result = project.run(bin, "v2/dev", cwd=path, shell=shell)

        assert_refused(result, f"'v2/dev' is in another pipeline than '{TEMP}'.")

    def test_refuses_missing_target(self, run):
        """Test a target that does not exist is refused."""

        assert_refused(run("epic/nope"), "There is no branch 'latest/epic/nope'.")

    def test_refuses_non_pipeline_branches(self, make_project, bin, shell):
        """Test a source or a target such as `main` is refused."""

        project = make_project("latest/dev", "main")
        main = project.add_worktree("main", "main")
        message = "Branch 'main' does not belong to a delivery pipeline."

        assert_refused(project.run(bin, "main", shell=shell), message)
        assert_refused(project.run(bin, "latest/dev", cwd=main, shell=shell), message)

    def test_refuses_message_for_other_pairs(self, project, run):
        """Test -m is refused for any pair other than an epic into dev."""

        path = start(project, TEMP, "fix: one")

        assert_refused(run("-m", "x", cwd=path), "-m is only for squashing an epic")

    def test_refuses_detached_head(self, project, run):
        """Test a detached HEAD is refused."""

        project.git().switch("--quiet", "--detach")

        assert_refused(run("test"), "HEAD is detached")

    @pytest.mark.parametrize("dirty", ["source", "target"])
    def test_refuses_dirty_worktree(self, project, run, dirty):
        """Test uncommitted changes in either worktree are refused, and left alone."""

        path = start(project, TEMP, "fix: one")
        dirty_path = path if dirty == "source" else project.default
        project.write(dirty_path, "file1.txt", "Changed")
        before = project.refs()

        result = run(cwd=path)

        assert_refused(result, f"The worktree '{dirty_path}' has uncommitted changes.")
        assert project.refs() == before

    @pytest.mark.parametrize("branch", ["latest/dev", EPIC])
    def test_refuses_diverged_shared_branch(self, project, run, branch):
        """Test a trunk or an epic that has diverged from origin is refused."""

        path = start(project, EPIC, "fix: one")
        project.git(path).push("--quiet", "origin", EPIC)
        project.git(project.colleague).fetch("--quiet", "origin")
        project.commit_on_origin(branch)
        project.commit(
            path if branch == EPIC else project.default,
            "local.txt",
            "fix: add local file",
        )

        result = run("-m", "x", cwd=path)

        assert_refused(
            result, f"Branch '{branch}' has diverged from 'origin/{branch}'."
        )

    def test_refuses_project_root(self, project, run):
        """Test the directory that holds `.bare` is refused."""

        assert_refused(run(cwd=project.project), "Not inside a Git worktree.")

    def test_no_remote(self, project, run):
        """Test a repository with no origin warns, and integrates from local refs."""

        path = start(project, TEMP, "fix: one")
        project.git().remote("remove", "origin")

        result = run(cwd=path)

        assert result.returncode == 0
        assert "warning: There is no remote 'origin'" in result.stderr
        assert "To publish" not in result.stdout

    def test_nothing_pushed_or_deleted(self, project, run):
        """Test origin is unchanged, and the source and its worktree are kept."""

        path = start(project, TEMP, "fix: one")
        before = project.refs(project.origin)

        assert run(cwd=path).returncode == 0
        assert project.refs(project.origin) == before
        assert project.git(path).branch("--show-current") == TEMP


class TestGitIntegrateArguments:
    """Test cases for parsing the command line."""

    @pytest.mark.parametrize(
        "args", [("--help",), ("-h",), ("--no-color", "--help"), ("--help", "--nope")]
    )
    def test_help(self, run, args):
        """Test the help flags beat every other argument, in any order."""

        result = run(*args)

        assert result.returncode == 0
        assert "Usage: git integrate [<target>]" in result.stdout
        assert result.stderr == ""

    @pytest.mark.parametrize(
        "args, message",
        [
            (("one", "two"), "Unexpected argument 'two'."),
            (("",), "The target cannot be empty."),
            (("--nope", "one"), "Unknown option '--nope'."),
            (("-m",), "-m requires a value."),
            (("-m", ""), "-m requires a value."),
            (("-m", "--no-color"), "-m requires a value."),
            (("-m", "a", "-m", "a"), "-m can only be given once."),
            (("-m", "a\nb"), "The description must be a single line."),
        ],
    )
    def test_refuses_usage_error(self, run, args, message):
        """Test each usage error is refused, with a hint to try --help."""

        result = run(*args)

        assert_refused(result, message)
        assert "Try 'git integrate --help' for more information." in result.stderr

    def test_no_color(self, run):
        """Test --no-color disables color, wherever it is given."""

        env = {"FORCE_COLOR": "1"}

        assert "\033[" in run("--nope", env=env).stderr
        assert "\033[" not in run("--nope", "--no-color", env=env).stderr
        assert "\033[" not in run("--no-color", "--nope", env=env).stderr
