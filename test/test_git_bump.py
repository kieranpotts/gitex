"""
Test suite for git-bump command.

Every test runs under both Bash and Dash. The parts of `lib/pipeline.sh` that
are shared with git-temp are tested in full in test_git_temp.py.
"""

import os
from datetime import date

import pytest

CHANGELOG = """# Changelog

## [Unreleased]

### Added

- A format option.

## [1.4.2] - 2026-01-02

- A fix.

[Unreleased]: https://example.com/compare"""


@pytest.fixture
def run(project, bin, shell):
    """Get a function that runs git-bump in the default project."""

    def _run(*args, **kwargs):
        return project.run(bin, *args, shell=shell, **kwargs)

    return _run


def release(project, version="1.4.2", worktree=None):
    """Tag the current commit as a release."""

    project.git(worktree).tag("-a", f"v{version}", "-m", f"Release {version}")


def commit_all(project, *messages, worktree=None):
    """Make one commit per message, and return their hashes."""

    path = worktree or project.default
    count = int(project.git(path).rev_list("--count", "HEAD"))
    return [
        project.commit(path, f"src{count + index}.txt", message)
        for index, message in enumerate(messages)
    ]


def commit_file(project, filename, content):
    """Commit a file, with its exact bytes, in a commit that calls for no bump."""

    with open(os.path.join(project.default, filename), "wb") as f:
        f.write(content.encode())
    project.git().add(filename)
    project.git().commit("--quiet", "-m", f"step: add {filename}")


def read(project, filename):
    """Read a file as it is on disk, with its line endings."""

    with open(os.path.join(project.default, filename), "rb") as f:
        return f.read().decode()


def next_version(result):
    """Assert that the command succeeded, and return the version."""

    assert result.returncode == 0, result.stderr
    return result.stdout.splitlines()[0]


def assert_refused(result, message):
    """Assert that the command failed with a message, and printed no data."""

    assert result.returncode == 1
    assert f"error: {message}" in result.stderr
    assert result.stdout == ""


class TestGitBumpClassification:
    """Test cases for classifying commits."""

    @pytest.mark.parametrize(
        "messages, version",
        [
            (["behavior: a"], "1.5.0"),
            (["fix: a"], "1.5.0"),
            (["quality: a"], "1.5.0"),
            (["maintenance: a"], "1.4.3"),
            (["refactor: a"], "1.4.3"),
            (["style: a"], "1.4.3"),
            (["chore: a"], "1.4.3"),
            (["create: a"], "1.4.3"),
            (["update: a"], "1.4.3"),
            (["delete: a"], "1.4.3"),
            (["step: a - BREAKING"], "2.0.0"),
            (["refactor: a - INCOMPAT"], "1.4.3"),
            (["chore: a", "fix: b - BREAKING", "behavior: c"], "2.0.0"),
            (["chore: a", "fix: b", "step: c"], "1.5.0"),
        ],
    )
    def test_bump(self, project, run, messages, version):
        """Test each type and flag, and that the highest bump wins."""

        release(project)
        commit_all(project, *messages)

        result = run("--dry-run")

        assert next_version(result) == version
        assert result.stderr == ""

    def test_nothing_to_release_exits_2(self, project, run):
        """Test types that call for no bump, and that the current version is printed."""

        release(project)
        commit_all(project, "step: a", "version: 9.9.9", "revert: old", 'Revert "old"')

        result = run()

        assert result.returncode == 2
        assert result.stdout == "1.4.2\n"

    def test_untyped_commit_is_minor_with_warning(self, project, run):
        """Test a commit with no recognized type is named on stderr."""

        release(project)
        commit_all(project, "chore: a", "tweak the $(thing) *")

        result = run("--dry-run")

        assert next_version(result) == "1.5.0"
        assert "has no recognized type" in result.stderr
        assert "'tweak the $(thing) *'" in result.stderr

    def test_zero_major_absorbs_breaking(self, project, run):
        """Test a BREAKING commit after v0.3.1 gives 0.4.0, with a warning."""

        release(project, "0.3.1")
        commit_all(project, "fix: a - BREAKING")

        result = run("--dry-run")

        assert next_version(result) == "0.4.0"
        assert "only calls for a minor bump before 1.0.0" in result.stderr

    def test_merge_commits_ignored(self, project, run):
        """Test an untyped merge commit does not count, but the merged commits do."""

        release(project)
        project.git().switch("--quiet", "-c", "side")
        commit_all(project, "chore: a")
        project.git().switch("--quiet", "latest/dev")
        project.git().merge("--no-ff", "-m", "Merge it", "side")

        assert next_version(run("--dry-run")) == "1.4.3"

    def test_changelog_only_commits_ignored(self, project, run):
        """Test a commit touching only the changelog does not call for a bump."""

        commit_file(project, "CHANGELOG.md", CHANGELOG)
        release(project)
        project.commit(project.default, "CHANGELOG.md", "fix: typo", CHANGELOG + "x")

        assert run().returncode == 2


class TestGitBumpReverts:
    """Test cases for commits that revert others."""

    @pytest.mark.parametrize("form", ["Reverts: {}", "This reverts commit {}."])
    @pytest.mark.parametrize("subject", ["revert: a", 'Revert "a"', "fix: back out a"])
    def test_revert_pair_dropped(self, project, run, form, subject):
        """Test a commit and its revert are both left out, in either form."""

        release(project)
        breaking = commit_all(project, "behavior: a - BREAKING", "chore: b")[0]
        commit_all(project, f"{subject}\n\n{form.format(breaking)}")

        result = run("--dry-run")

        assert next_version(result) == "1.4.3"
        assert result.stderr == ""

    def test_git_revert(self, project, run):
        """Test real `git revert` commits, where a second revert restores the first commit."""

        release(project)
        commit_all(project, "behavior: a", "chore: b")

        project.git().revert("--no-edit", "HEAD~1")
        assert next_version(run("--dry-run")) == "1.4.3"

        project.git().revert("--no-edit", "HEAD")
        result = run("--dry-run")
        assert next_version(result) == "1.5.0"
        assert "behavior: a" in result.stdout

    def test_abbreviated_hash(self, project, run):
        """Test a short hash in the footer is expanded."""

        release(project)
        commit = commit_all(project, "behavior: a")[0]
        commit_all(project, f"revert: a\n\nReverts: {commit[:8]}")

        assert run().returncode == 2

    def test_revert_of_released_commit(self, project, run):
        """Test a revert of an earlier release's commit does not drop anything."""

        old = commit_all(project, "behavior: old")[0]
        release(project)
        commit_all(project, "fix: a", f"revert: old\n\nReverts: {old}")

        assert next_version(run("--dry-run")) == "1.5.0"


class TestGitBumpVersions:
    """Test cases for baselines, series, pre-releases, and first releases."""

    def test_baseline_is_highest_release_tag(self, project, run):
        """Test pre-release tags and floating tags are ignored, and tags sort as numbers."""

        release(project, "1.9.0")
        commit_all(project, "fix: a")
        release(project, "1.10.0")
        commit_all(project, "fix: b")
        release(project, "1.11.0-rc.0")
        project.git().tag("v1")
        commit_all(project, "chore: c")

        result = run("--dry-run")

        assert next_version(result) == "1.11.0"
        assert "Baseline: v1.10.0" in result.stdout

    def test_tags_fetched_from_remote(self, project, run):
        """Test missing tags are fetched, even if another tag has moved on origin."""

        project.git().tag("v1")
        colleague = project.git(project.colleague)
        release(project, "1.4.2", project.colleague)
        project.commit(project.colleague, "other.txt", "fix: other")
        colleague.tag("v1")
        colleague.push("--quiet", "origin", "v1", "v1.4.2")
        commit_all(project, "fix: a")

        assert next_version(run("--dry-run")) == "1.5.0"

    @pytest.mark.parametrize(
        "pipeline, tag, message, version",
        [
            ("v1", "1.4.2", "fix: a", "1.5.0"),
            ("v2.4-LTS", "2.4.1", "chore: a", "2.4.2"),
            ("v1", "1.4.2", "fix: a - BREAKING", None),
            ("v2.4-LTS", "2.4.1", "fix: a", None),
            ("v2.4", "2.4.1", "fix: a", None),
        ],
    )
    def test_series(self, make_project, bin, shell, pipeline, tag, message, version):
        """Test the baseline is in the series, and a bump out of the series is refused."""

        project = make_project(f"{pipeline}/dev")
        release(project, tag)
        release(project, "24.0.0")
        commit_all(project, message)

        result = project.run(bin, "--dry-run", shell=shell)

        if version:
            assert next_version(result) == version
        else:
            assert result.returncode == 1
            assert (
                f"is outside the series of the '{pipeline}' pipeline." in result.stderr
            )
            assert message in result.stderr

    def test_pre_release_counter(self, project, run):
        """Test --pre rc gives rc.0, then one more than the highest counter."""

        release(project)
        commit_file(project, "package.json", '{\n  "version": "1.4.2"\n}\n')
        commit_all(project, "fix: a")
        assert next_version(run("--pre", "rc", "--dry-run")) == "1.5.0-rc.0"

        for tag in ("1.5.0-rc.9", "1.5.0-rc.10", "1.5.0-beta.20"):
            release(project, tag)
        assert next_version(run("--pre", "rc", "--dry-run")) == "1.5.0-rc.11"

    def test_first_release(self, project, run):
        """Test a pipeline with no release tags gets 1.0.0, without warnings."""

        commit_all(project, "untyped")

        result = run("--dry-run")

        assert result.stdout == "1.0.0\nBaseline: none, as this is the first release\n"
        assert result.stderr == ""

    def test_initial_version_variable(self, project, run):
        """Test GITEX_INITIAL_VERSION sets the first version, and is validated."""

        env = {"GITEX_INITIAL_VERSION": "0.1.0"}
        assert next_version(run("--dry-run", env=env)) == "0.1.0"

        for version in ("1.0", "v1.0.0", "1.0.0-rc.0"):
            result = run("--dry-run", env={"GITEX_INITIAL_VERSION": version})
            assert_refused(result, f"GITEX_INITIAL_VERSION is '{version}'")

    def test_first_release_of_series(self, make_project, bin, shell):
        """Test the first version of the `v2` pipeline must be in the series."""

        project = make_project("v2/dev")
        release(project, "1.4.2")
        commit_file(project, "CHANGELOG.md", CHANGELOG)

        result = project.run(bin, "--dry-run", shell=shell)
        assert_refused(result, "The first version, 1.0.0, is outside the series")

        env = {"GITEX_INITIAL_VERSION": "2.0.0"}
        assert (
            next_version(project.run(bin, "--dry-run", shell=shell, env=env)) == "2.0.0"
        )

    def test_refuses_released_changelog_without_tag(self, project, run):
        """Test a changelog with a release that has no tag is refused."""

        commit_file(project, "CHANGELOG.md", CHANGELOG)

        assert_refused(run(), "CHANGELOG.md says that 1.4.2 was released")

    def test_refuses_existing_tag(self, project, run):
        """Test a tag for the next version, on another branch, is refused."""

        release(project)
        project.git().switch("--quiet", "-c", "side")
        commit_all(project, "fix: other")
        release(project, "1.5.0")
        project.git().switch("--quiet", "latest/dev")
        project.commit(project.default, "a.txt", "fix: a")

        assert_refused(run(), "The tag 'v1.5.0' already exists.")

    @pytest.mark.parametrize("tag", ["v2026.01.05", "1.4.2", "v1"])
    def test_refuses_other_tag_schemes(self, project, run, tag):
        """Test a project whose tags are not `v` and a semantic version is refused."""

        project.git().tag(tag)

        assert_refused(run(), f"The project's tags, eg. '{tag}', do not take the form")


class TestGitBumpFiles:
    """Test cases for the changelog, the manifests, and the commit."""

    @pytest.mark.parametrize("eol", ["\n", "\r\n"])
    @pytest.mark.parametrize("final", ["", "\n"])
    def test_changelog_promoted(self, project, run, eol, final):
        """Test only the heading changes, whatever the line endings."""

        release(project)
        commit_all(project, "fix: a")
        before = (CHANGELOG + final).replace("\n", eol)
        commit_file(project, "CHANGELOG.md", before)

        assert next_version(run()) == "1.5.0"
        heading = f"## [Unreleased]{eol}{eol}## [1.5.0] - {date.today().isoformat()}"
        assert read(project, "CHANGELOG.md") == before.replace(
            "## [Unreleased]", heading
        )

    def test_changelog_variable(self, project, run):
        """Test GITEX_CHANGELOG points at another changelog, from a subdirectory too."""

        release(project)
        os.mkdir(os.path.join(project.default, "docs"))
        commit_file(project, "docs/HISTORY.md", CHANGELOG)
        commit_all(project, "fix: a")

        result = run(
            cwd=os.path.join(project.default, "docs"),
            env={"GITEX_CHANGELOG": "docs/HISTORY.md"},
        )

        assert next_version(result) == "1.5.0"
        assert "changing docs/HISTORY.md." in result.stdout

    @pytest.mark.parametrize(
        "content, message",
        [
            (
                "# Changelog\n",
                "must have exactly one '## [Unreleased]' heading, but has 0.",
            ),
            ("## [Unreleased]\na\n## [Unreleased]\n", "but has 2."),
            (
                "## [Unreleased]\n \n\n## [1.4.2]\na\n",
                "section of CHANGELOG.md is empty.",
            ),
            ("## [Unreleased]", "section of CHANGELOG.md is empty."),
        ],
    )
    @pytest.mark.parametrize("args", [(), ("--dry-run",)])
    def test_refuses_changelog(self, project, run, content, message, args):
        """Test a missing, repeated, or empty section is refused, in a dry run too."""

        release(project)
        commit_all(project, "fix: a")
        commit_file(project, "CHANGELOG.md", content)

        result = run(*args)

        assert result.returncode == 1
        assert message in result.stderr
        assert project.git().status("--porcelain") == ""

    @pytest.mark.parametrize(
        "filename, content",
        [
            ("package.json", '{\n  "name": "a",\n  "version" : "@", "x": "1.4.2"\n}'),
            (
                "pyproject.toml",
                '[tool.x]\nversion = "9"\n\n[ project ] # Main.\nversion = "@" # Keep.\n'
                'requires = "1.4.2"\n[tool.poetry.dependencies]\nversion = "8"\n',
            ),
            ("pyproject.toml", '[tool.poetry]\r\nname = "a"\r\nversion="@"\r\n'),
            (
                "Cargo.toml",
                'version = "7"\n[package]\nversion = "@"\n[dependencies.serde]\nversion = "1.0"\n',
            ),
        ],
    )
    def test_manifest(self, project, run, filename, content):
        """Test only the version field's value changes."""

        release(project)
        commit_all(project, "fix: a")
        commit_file(project, filename, content.replace("@", "1.4.2"))

        assert next_version(run()) == "1.5.0"
        assert read(project, filename) == content.replace("@", "1.5.0")

    @pytest.mark.parametrize(
        "filename, content, count",
        [
            ("package.json", '{\n  "name": "a"\n}\n', 0),
            ("package.json", '{\n"version": "1",\n"x": {\n"version": "2"\n}}\n', 2),
            ("Cargo.toml", "[package]\nversion.workspace = true\n", 0),
            (
                "pyproject.toml",
                '[project]\nversion = "1"\n[tool.poetry]\nversion = "1"\n',
                2,
            ),
        ],
    )
    def test_refuses_manifest(self, project, run, filename, content, count):
        """Test a missing or ambiguous field is refused, and no file is written."""

        release(project)
        commit_all(project, "fix: a")
        commit_file(project, "CHANGELOG.md", CHANGELOG)
        commit_file(project, filename, content)

        message = f"{filename} must have exactly one version field, but has {count}."
        assert_refused(run(), message)
        assert project.git().status("--porcelain") == ""

    def test_commit_and_output(self, project, run):
        """Test the commit, the report, and that nothing is tagged, pushed, or left over."""

        release(project)
        decider = commit_all(project, "fix: a", "chore: b")[0]
        commit_file(project, "CHANGELOG.md", CHANGELOG)
        for name in ("package.json", "package-lock.json"):
            commit_file(project, name, '{\n  "version": "1.4.2"\n}\n')
        commit_file(project, "Cargo.toml", '[package]\nversion = "1.4.2"\n')
        origin = project.refs(project.origin)

        result = run()

        assert result.returncode == 0
        assert result.stderr == ""
        git = project.git()
        assert result.stdout.splitlines() == [
            "1.5.0",
            "Baseline: v1.4.2",
            "Bump: minor",
            "Decided by:",
            f"  {git.rev_parse('--short', decider)} fix: a",
            f"Committed {git.rev_parse('--short', 'HEAD')} (version: 1.5.0), "
            "changing CHANGELOG.md, package.json, and Cargo.toml.",
        ]
        assert git.log("-1", "--format=%B").strip() == "version: 1.5.0"
        assert git.show("--format=", "--name-only").splitlines() == [
            "CHANGELOG.md",
            "Cargo.toml",
            "package.json",
        ]
        assert git.status("--porcelain") == ""
        assert git.tag() == "v1.4.2"
        assert project.refs(project.origin) == origin

    def test_no_changelog_and_no_manifest(self, project, run):
        """Test the version is printed, no commit is made, and a hint says how to make one."""

        release(project)
        head = commit_all(project, "fix: a")[0]

        result = run()

        assert next_version(result) == "1.5.0"
        assert "git commit --allow-empty -m 'version: 1.5.0'" in result.stderr
        assert project.tip("HEAD") == head

    def test_manifest_already_has_version(self, project, run):
        """Test no commit is attempted where no file would change."""

        commit_file(project, "package.json", '{\n  "version": "1.0.0"\n}\n')
        head = project.tip("HEAD")

        assert next_version(run()) == "1.0.0"
        assert project.tip("HEAD") == head

    def test_pre_release_leaves_changelog(self, project, run):
        """Test --pre sets the manifests only, and the final release follows it."""

        release(project)
        commit_all(project, "fix: a")
        commit_file(project, "CHANGELOG.md", CHANGELOG)
        commit_file(project, "package.json", '{\n  "version": "1.4.2"\n}\n')

        result = run("--pre", "rc")
        assert next_version(result) == "1.5.0-rc.0"
        assert "changing package.json." in result.stdout
        assert read(project, "CHANGELOG.md") == CHANGELOG

        assert_refused(
            run("--pre", "rc"), "The version commit for 1.5.0-rc.0 already exists"
        )
        release(project, "1.5.0-rc.0")
        assert next_version(run("--pre", "rc")) == "1.5.0-rc.1"
        assert next_version(run()) == "1.5.0"

    def test_refuses_pre_release_without_manifest(self, project, run):
        """Test --pre in a project with no manifest is refused."""

        release(project)
        commit_all(project, "fix: a")

        assert_refused(run("--pre", "rc"), "There is no version manifest")

    def test_refuses_second_version_commit(self, project, run):
        """Test an unreleased version commit is not repeated, even if it only has the changelog."""

        release(project)
        commit_all(project, "fix: a")
        commit_file(project, "CHANGELOG.md", CHANGELOG)
        assert next_version(run()) == "1.5.0"
        project.commit(project.default, "b.txt", "fix: b")

        assert_refused(run(), "The version commit for 1.5.0 already exists")

    def test_dry_run_changes_nothing(self, project, run):
        """Test --dry-run prints the report, and changes no file, commit, or tag."""

        release(project)
        commit_all(project, "fix: a")
        commit_file(project, "CHANGELOG.md", CHANGELOG)
        before = project.refs()

        result = run("--dry-run")

        assert next_version(result) == "1.5.0"
        assert "Committed" not in result.stdout
        assert project.refs() == before
        assert project.git().status("--porcelain") == ""

    def test_hook_rejection_leaves_edits_uncommitted(self, project, run):
        """Test a hook that rejects the commit leaves the edits in the worktree."""

        release(project)
        commit_all(project, "fix: a")
        commit_file(project, "CHANGELOG.md", CHANGELOG)
        hook = project.path(".bare/hooks/commit-msg")
        os.makedirs(os.path.dirname(hook), exist_ok=True)
        with open(hook, "w") as f:
            f.write("#!/bin/sh\necho Rejected.\nexit 1\n")
        os.chmod(hook, 0o755)

        result = run()

        assert_refused(result, "Failed to commit version 1.5.0.")
        assert "Rejected." in result.stderr
        assert "## [1.5.0]" in read(project, "CHANGELOG.md")


class TestGitBumpRefusals:
    """Test cases for preconditions."""

    def test_works_on_temp_branch(self, project, run):
        """Test the version commit can be made on a temp branch."""

        release(project)
        project.git().switch("--quiet", "-c", "latest/temp/bump")
        commit_all(project, "fix: a")

        assert next_version(run("--dry-run")) == "1.5.0"

    def test_refuses_detached_head(self, project, run):
        """Test a detached HEAD is refused."""

        project.git().switch("--quiet", "--detach")

        assert_refused(run(), "HEAD is detached")

    @pytest.mark.parametrize("trunk", ["test", "ready", "release"])
    def test_refuses_release_trunks(self, project, run, trunk):
        """Test the test, ready, and release trunks are refused."""

        path = project.add_worktree(trunk, f"latest/{trunk}")

        assert_refused(
            run(cwd=path), f"'latest/{trunk}' only ever moves by fast-forward"
        )

    def test_refuses_non_pipeline_branch(self, make_project, bin, shell):
        """Test a branch such as `main` is refused."""

        result = make_project("main").run(bin, shell=shell)

        assert_refused(result, "Branch 'main' does not belong to a delivery pipeline.")

    def test_refuses_dirty_worktree(self, project, run):
        """Test uncommitted changes are refused."""

        project.write(project.default, "untracked.txt")

        assert_refused(
            run(), f"The worktree '{project.default}' has uncommitted changes."
        )

    @pytest.mark.parametrize("operation", ["cherry-pick", "revert", "rebase"])
    def test_refuses_operation_in_progress(self, project, run, operation):
        """Test an operation in progress is refused."""

        git = project.git()
        git_dir = git.rev_parse("--absolute-git-dir")
        if operation == "rebase":
            os.mkdir(os.path.join(git_dir, "rebase-merge"))
        else:
            name = operation.upper().replace("-", "_") + "_HEAD"
            project.write(git_dir, name, project.tip("HEAD") + "\n")

        assert_refused(run(), f"A {operation} is in progress")

    def test_refuses_outside_bare_layout(self, project, run):
        """Test an ordinary clone is refused."""

        message = "The repository is not laid out for the pipeline workflow."
        assert_refused(run(cwd=project.colleague), message)

    def test_no_remote(self, project, run):
        """Test a repository with no origin warns, and works from local tags."""

        release(project)
        commit_all(project, "fix: a")
        project.git().remote("remove", "origin")

        result = run()

        assert next_version(result) == "1.5.0"
        assert "warning: There is no remote 'origin'" in result.stderr


class TestGitBumpArguments:
    """Test cases for parsing the command line."""

    @pytest.mark.parametrize(
        "args", [("--help",), ("-h",), ("--no-color", "--help"), ("--help", "--nope")]
    )
    def test_help(self, run, args):
        """Test the help flags beat every other argument, in any order."""

        result = run(*args)

        assert result.returncode == 0
        assert "Usage: git bump" in result.stdout
        assert result.stderr == ""

    @pytest.mark.parametrize(
        "args, message",
        [
            (("minor",), "Unexpected argument 'minor'."),
            (("--nope",), "Unknown option '--nope'."),
            (("--pre",), "--pre requires a value."),
            (("--pre", "--dry-run"), "--pre requires a value."),
            (("--pre", "rc", "--pre", "rc"), "--pre can only be given once."),
            (("--pre", "RC"), "The stage 'RC' can hold only lowercase letters."),
            (("--pre", "rc.1"), "The stage 'rc.1' can hold only lowercase letters."),
        ],
    )
    def test_refuses_usage_error(self, run, args, message):
        """Test each usage error is refused, with a hint to try --help."""

        result = run(*args)

        assert_refused(result, message)
        assert "Try 'git bump --help' for more information." in result.stderr

    def test_no_color(self, run):
        """Test --no-color disables color, wherever it is given."""

        env = {"FORCE_COLOR": "1"}

        assert "\033[" in run("--nope", env=env).stderr
        assert "\033[" not in run("--nope", "--no-color", env=env).stderr
        assert "\033[" not in run("--no-color", "--nope", env=env).stderr
