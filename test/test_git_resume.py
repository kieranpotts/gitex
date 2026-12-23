"""
Test suite for the git-resume command.
"""

import os
import subprocess
import tempfile
from pathlib import Path

import pytest

# The git-wip script, used to make the WIP commits that git-resume undoes.
GIT_WIP = str(Path(__file__).parent.parent.resolve() / "bin" / "git-wip")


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


class TestGitResume:
    """Test cases for the git-resume command."""

    def _initial_commit(self, repo):
        """Commit two tracked files and a .gitignore file on main."""

        repo.write("file1.txt", "Initial file 1 content")
        repo.write("file2.txt", "Initial file 2 content")
        repo.write(".gitignore", "*.log\n")
        repo.git.add("file1.txt", "file2.txt", ".gitignore")
        repo.git.commit("-m", "initial commit")

    def _wip(self, repo, *args):
        """Save the work-in-progress with git-wip, and check that it succeeded."""

        result = repo.run(GIT_WIP, *args)
        assert result.returncode == 0, result.stderr

    def _status(self, repo):
        """List the short status lines of the repository, untracked files included."""

        output = repo.git.status("--porcelain", "--untracked-files=all")
        return output.split("\n") if output else []

    def _commit_count(self, repo):
        """Count the commits on the current branch."""

        return int(repo.git.rev_list("--count", "HEAD"))

    def _last_message(self, repo):
        """Get the subject line of the last commit."""

        return repo.git.log("-1", "--format=%s")

    def _short_head(self, repo):
        """Get the abbreviated hash of the last commit."""

        return repo.git.rev_parse("--short", "HEAD")

    def _has_commits(self, repo):
        """Check whether HEAD points to a commit."""

        result = subprocess.run(
            ["git", "rev-parse", "-q", "--verify", "HEAD"],
            capture_output=True,
            check=False,
        )
        return result.returncode == 0

    def _git_may_fail(self, *args):
        """Run a Git command in the test repository, which is expected to stop with a conflict."""

        subprocess.run(["git", *args], capture_output=True, check=False)

    # Resuming work-in-progress.

    def test_resume_restores_all_changes(self, repo, bin):
        """Test that staged, unstaged, deleted, and untracked changes are restored, unstaged."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Staged content")
        repo.git.add("file1.txt")
        repo.remove("file2.txt")
        repo.write("file3.txt", "New file")
        self._wip(repo)
        wip_commit = self._short_head(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            f"success: Resumed work-in-progress from 'WIP' (was {wip_commit}).\n"
        )
        assert result.stderr == ""
        assert self._commit_count(repo) == 1
        assert self._last_message(repo) == "initial commit"
        assert self._status(repo) == [" M file1.txt", " D file2.txt", "?? file3.txt"]
        assert repo.read("file1.txt") == "Staged content"
        assert not repo.exists("file2.txt")
        assert repo.read("file3.txt") == "New file"

    def test_resume_wip_commit_with_message(self, repo, bin):
        """Test that a WIP commit with a message is resumed."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Modified content")
        self._wip(repo, "Login form")
        wip_commit = self._short_head(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            "success: Resumed work-in-progress from 'Login form - WIP' "
            f"(was {wip_commit}).\n"
        )
        assert self._last_message(repo) == "initial commit"
        assert self._status(repo) == [" M file1.txt"]

    def test_resume_amended_wip_commit(self, repo, bin):
        """Test that a WIP commit built up by several git-wip runs is resumed in full."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "First change")
        self._wip(repo, "Login form")
        repo.write("file3.txt", "Second change")
        self._wip(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._commit_count(repo) == 1
        assert self._status(repo) == [" M file1.txt", "?? file3.txt"]

    def test_resume_empty_wip_commit(self, repo, bin):
        """Test that a WIP commit with no changes is simply removed."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "First change")
        self._wip(repo)
        repo.write("file1.txt", "Initial file 1 content")
        self._wip(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._commit_count(repo) == 1
        assert self._status(repo) == []

    def test_resume_root_wip_commit(self, repo, bin):
        """Test that a WIP commit with no parent is undone, leaving the branch unborn."""

        # Arrange.
        repo.mkdir("src")
        repo.write("file1.txt", "Content 1")
        repo.write("src/file2.txt", "Content 2")
        self._wip(repo)
        wip_commit = self._short_head(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            f"success: Resumed work-in-progress from 'WIP' (was {wip_commit}).\n"
        )
        assert result.stderr == ""
        assert not self._has_commits(repo)
        assert repo.git.symbolic_ref("HEAD") == "refs/heads/main"
        assert self._status(repo) == ["?? file1.txt", "?? src/file2.txt"]
        assert repo.read("src/file2.txt") == "Content 2"

    def test_resume_from_subdirectory(self, repo, bin):
        """Test that the whole WIP commit is resumed from a subdirectory."""

        # Arrange.
        self._initial_commit(repo)
        repo.mkdir("src")
        repo.write("src/a.txt", "A")
        repo.write("file1.txt", "Outside src")
        self._wip(repo)

        # Act.
        result = repo.run(bin, cwd=repo.path("src"))

        # Assert.
        assert result.returncode == 0
        assert self._commit_count(repo) == 1
        assert self._status(repo) == [" M file1.txt", "?? src/a.txt"]

    def test_resume_keeps_unstaged_and_untracked_changes(self, repo, bin):
        """Test that changes made since the WIP commit, but not staged, are kept."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "WIP content")
        self._wip(repo)
        repo.write("file1.txt", "Later content")
        repo.write("file2.txt", "Later content 2")
        repo.write("file3.txt", "New file")
        repo.write("debug.log", "Ignored file")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._commit_count(repo) == 1
        assert self._status(repo) == [" M file1.txt", " M file2.txt", "?? file3.txt"]
        assert repo.read("file1.txt") == "Later content"
        assert repo.exists("debug.log")

    def test_resume_only_last_wip_commit(self, repo, bin):
        """Test that only the last commit is undone, even if its parent is a WIP commit too."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "First change")
        repo.git.commit("-am", "First - WIP")
        repo.write("file2.txt", "Second change")
        repo.git.commit("-am", "WIP")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._last_message(repo) == "First - WIP"
        assert self._status(repo) == [" M file2.txt"]

    def test_repeated_round_trip(self, repo, bin):
        """Test that the WIP commit can be resumed, and saved again, repeatedly."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Modified content")
        repo.write("file3.txt", "New file")

        for _ in range(2):
            self._wip(repo, "Login form")

            # Act.
            result = repo.run(bin)

            # Assert.
            assert result.returncode == 0
            assert self._commit_count(repo) == 1
            assert self._status(repo) == [" M file1.txt", "?? file3.txt"]

    # Errors.

    @pytest.mark.parametrize(
        "subject", ["wip", "WIP: Login form", "Login form - wip", "WIP form"]
    )
    def test_reject_non_wip_commit(self, repo, bin, subject):
        """Test that a commit is undone only if its subject is 'WIP' or ends with ' - WIP'."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Change")
        repo.git.commit("-am", subject)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: The last commit is not a WIP commit.\n"
            "A WIP commit's subject line is 'WIP' or ends with ' - WIP'. "
            "Save one with 'git wip'.\n"
        )
        assert self._commit_count(repo) == 2
        assert self._last_message(repo) == subject
        assert self._status(repo) == []

    def test_reject_wip_in_message_body(self, repo, bin):
        """Test that 'WIP' outside the subject line does not make a WIP commit."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Change")
        repo.git.commit("-am", "Login form\n\nWIP")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr.startswith("error: The last commit is not a WIP commit.\n")
        assert self._commit_count(repo) == 2

    def test_reject_no_commits(self, repo, bin):
        """Test that the command fails in a repository with no commits."""

        # Arrange.
        repo.write("file1.txt", "Content")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: No commits exist to resume.\n"
            "Save work-in-progress with 'git wip' first.\n"
        )
        assert self._status(repo) == ["?? file1.txt"]

    def test_reject_staged_changes(self, repo, bin):
        """Test that the command refuses to unstage changes made since the WIP commit."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "WIP content")
        self._wip(repo)
        repo.write("file2.txt", "Staged content")
        repo.git.add("file2.txt")
        repo.write("file2.txt", "Unstaged content")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: There are staged changes.\n"
            "Unstage them with 'git reset', or add them to the WIP commit with "
            "'git wip', then try again.\n"
        )
        assert self._commit_count(repo) == 2
        assert self._status(repo) == ["MM file2.txt"]

    def test_reject_root_wip_commit_on_detached_head(self, repo, bin):
        """Test that a root WIP commit is not undone on a detached HEAD."""

        # Arrange.
        repo.write("file1.txt", "Content")
        self._wip(repo)
        repo.git.checkout("--detach")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: The WIP commit has no parent, and HEAD is detached.\n"
            "Switch to the branch of the WIP commit, then try again.\n"
        )
        assert self._has_commits(repo)
        assert self._status(repo) == []

    def test_resume_on_detached_head(self, repo, bin):
        """Test that a WIP commit with a parent is resumed on a detached HEAD."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Modified content")
        self._wip(repo)
        repo.git.checkout("--detach")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._last_message(repo) == "initial commit"
        assert self._status(repo) == [" M file1.txt"]
        assert repo.git.log("-1", "--format=%s", "main") == "WIP"

    def test_reject_failed_reset(self, repo, bin):
        """Test that Git's failure to undo the WIP commit is reported."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Modified content")
        self._wip(repo)
        repo.write(".git/index.lock", "")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr.endswith("error: Failed to undo the WIP commit.\n")
        repo.remove(".git/index.lock")
        assert self._last_message(repo) == "WIP"

    def test_reject_failed_reset_of_root_commit(self, repo, bin):
        """Test that a root WIP commit is left in place if the index cannot be emptied."""

        # Arrange.
        repo.write("file1.txt", "Content")
        self._wip(repo)
        repo.write(".git/index.lock", "")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr.endswith("error: Failed to undo the WIP commit.\n")
        repo.remove(".git/index.lock")
        assert self._last_message(repo) == "WIP"
        assert self._status(repo) == []

    def test_reject_merge_in_progress(self, repo, bin):
        """Test that the command refuses to run during a merge."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.checkout("-b", "feature")
        repo.write("file1.txt", "Feature content")
        repo.git.commit("-am", "feature change")
        repo.git.checkout("-")
        repo.write("file1.txt", "Main content")
        repo.git.commit("-am", "Main - WIP")
        self._git_may_fail("merge", "feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: A merge is in progress.\n"
            "Finish or abort the merge before resuming work-in-progress.\n"
        )
        assert self._last_message(repo) == "Main - WIP"
        assert self._status(repo) == ["UU file1.txt"]

    def test_reject_rebase_in_progress(self, repo, bin):
        """Test that the command refuses to run during a rebase."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.checkout("-b", "feature")
        repo.write("file1.txt", "Feature content")
        repo.git.commit("-am", "feature change")
        repo.git.checkout("-")
        repo.write("file1.txt", "Main content")
        repo.git.commit("-am", "WIP")
        repo.git.checkout("feature")
        self._git_may_fail("rebase", "main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: A rebase is in progress.\n"
            "Finish or abort the rebase before resuming work-in-progress.\n"
        )
        assert self._last_message(repo) == "WIP"

    def test_reject_outside_repository(self, repo, bin):
        """Test that the command fails outside a Git repository."""

        # Arrange.
        outside = tempfile.mkdtemp()
        env = {**os.environ, "GIT_CEILING_DIRECTORIES": os.path.dirname(outside)}

        # Act.
        result = repo.run(bin, cwd=outside, env=env)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == "error: Not inside a Git repository.\n"

    def test_reject_outside_working_tree(self, repo, bin):
        """Test that the command fails in a bare repository and in a .git directory."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Modified content")
        self._wip(repo)
        bare = tempfile.mkdtemp()
        repo.git.init("--quiet", "--bare", bare)

        for cwd in (bare, repo.path(".git")):
            # Act.
            result = repo.run(bin, cwd=cwd)

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                "error: Not inside a Git working tree.\n"
                "Run 'git resume' from inside a working tree, "
                "not a bare repository or a .git directory.\n"
            )

        assert self._last_message(repo) == "WIP"

    # Argument validation.

    def test_reject_unexpected_argument(self, repo, bin):
        """Test that a positional argument is rejected, and nothing is undone."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Modified content")
        self._wip(repo)

        for args, argument in (
            (["bogus"], "bogus"),
            ([""], ""),
            (["a", "b"], "a"),
        ):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert result.stdout == ""
            assert result.stderr == (
                f"error: Unexpected argument '{argument}'.\n"
                "Try 'git resume --help' for more information.\n"
            )

        assert self._last_message(repo) == "WIP"

    def test_reject_unknown_option(self, repo, bin):
        """Test that unknown options are rejected, and nothing is undone."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Modified content")
        self._wip(repo)

        for option in ("--bogus", "-x", "--hard"):
            # Act.
            result = repo.run(bin, option)

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                f"error: Unknown option '{option}'.\n"
                "Try 'git resume --help' for more information.\n"
            )

        assert self._last_message(repo) == "WIP"
        assert self._status(repo) == []

    def test_first_usage_error_reported(self, repo, bin):
        """Test that only the first usage error is reported."""

        for args, error in (
            (["a", "--bogus"], "error: Unexpected argument 'a'."),
            (["--bogus", "a"], "error: Unknown option '--bogus'."),
        ):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert result.stderr.splitlines()[0] == error

    def test_help(self, repo, bin):
        """Test that --help prints usage instructions."""

        for flag in ("--help", "-h"):
            # Act.
            result = repo.run(bin, flag)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git resume [--no-color]" in result.stdout
            assert "--no-color  Disable colored output." in result.stdout

    def test_help_beats_usage_errors(self, repo, bin):
        """Test that --help beats usage errors, and undoes nothing, in any position."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Modified content")
        self._wip(repo)

        for args in (["--bogus", "--help"], ["-h", "--bogus"], ["a", "-h"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git resume" in result.stdout

        assert self._last_message(repo) == "WIP"

    # Color.

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR enables color when output is not a TTY."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "--bogus", env=env)

        # Assert.
        assert result.returncode == 1
        assert "\033[" in result.stderr

    def test_no_color_flag(self, repo, bin):
        """Test that --no-color is accepted, and disables color on success."""

        # Arrange.
        self._initial_commit(repo)
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        repo.write("file1.txt", "Modified content")
        self._wip(repo)
        result = repo.run(bin, "--no-color", env=env)

        # Assert.
        assert result.returncode == 0
        assert result.stdout.startswith("success: Resumed work-in-progress")
        assert "\033[" not in result.stdout
        assert self._status(repo) == [" M file1.txt"]

    def test_no_color_flag_on_error(self, repo, bin):
        """Test that --no-color applies to errors, in either position."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in (["--bogus", "--no-color"], ["--no-color", "bogus"]):
            # Act.
            result = repo.run(bin, *args, env=env)

            # Assert.
            assert result.returncode == 1
            assert result.stderr.startswith("error: ")
            assert "\033[" not in result.stderr

    def test_no_color_variables(self, repo, bin):
        """Test that NO_COLOR and GITEX_NO_COLOR beat FORCE_COLOR."""

        for name in ("NO_COLOR", "GITEX_NO_COLOR"):
            env = {**os.environ, "FORCE_COLOR": "1", name: "1"}

            # Act.
            result = repo.run(bin, "--bogus", env=env)

            # Assert.
            assert result.returncode == 1
            assert "\033[" not in result.stderr
