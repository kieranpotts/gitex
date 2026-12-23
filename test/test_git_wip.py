"""
Test suite for the git-wip command.
"""

import os
import stat
import subprocess
import tempfile

import pytest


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


class TestGitWip:
    """Test cases for the git-wip command."""

    def _initial_commit(self, repo):
        """Commit two tracked files and a .gitignore file on main."""

        repo.write("file1.txt", "Initial file 1 content")
        repo.write("file2.txt", "Initial file 2 content")
        repo.write(".gitignore", "*.log\n")
        repo.git.add("file1.txt", "file2.txt", ".gitignore")
        repo.git.commit("-m", "initial commit")

    def _status(self, repo):
        """List the short status lines of the repository, untracked files included."""

        output = repo.git.status("--porcelain", "--untracked-files=all")
        return output.split("\n") if output else []

    def _commit_count(self, repo):
        """Count the commits on the current branch."""

        return int(repo.git.rev_list("--count", "HEAD"))

    def _last_message(self, repo):
        """Get the full message of the last commit."""

        return repo.git.log("-1", "--format=%B").strip()

    def _committed_files(self, repo):
        """List the files changed by the last commit."""

        output = repo.git.show("--name-status", "--format=", "HEAD")
        return output.split("\n") if output else []

    def _git_may_fail(self, *args):
        """Run a Git command in the test repository, which is expected to stop with a conflict."""

        subprocess.run(["git", *args], capture_output=True, check=False)

    def _install_hook(self, repo, name, body):
        """Install an executable Git hook in the test repository."""

        hook = repo.path(f".git/hooks/{name}")
        repo.write(f".git/hooks/{name}", body)
        os.chmod(hook, os.stat(hook).st_mode | stat.S_IXUSR)

    # Saving work-in-progress.

    def test_save_all_changes(self, repo, bin):
        """Test that staged, unstaged, deleted, and untracked changes are all committed as WIP."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Staged content")
        repo.git.add("file1.txt")
        repo.remove("file2.txt")
        repo.write("file3.txt", "New file")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "] WIP\n" in result.stdout
        assert "3 files changed" in result.stdout
        assert result.stderr == ""
        assert self._commit_count(repo) == 2
        assert self._last_message(repo) == "WIP"
        assert self._committed_files(repo) == [
            "M\tfile1.txt",
            "D\tfile2.txt",
            "A\tfile3.txt",
        ]
        assert self._status(repo) == []

    def test_save_with_message(self, repo, bin):
        """Test that a given message is suffixed with ' - WIP'."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Modified content")

        # Act.
        result = repo.run(bin, "Login form")

        # Assert.
        assert result.returncode == 0
        assert "] Login form - WIP\n" in result.stdout
        assert self._last_message(repo) == "Login form - WIP"
        assert self._committed_files(repo) == ["M\tfile1.txt"]

    def test_message_kept_verbatim(self, repo, bin):
        """Test that special characters in the message are not interpreted."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Modified content")
        message = 'Fix 100% of the \\n bugs in $HOME, `ls` and "quotes" too'

        # Act.
        result = repo.run(bin, message)

        # Assert.
        assert result.returncode == 0
        assert self._last_message(repo) == f"{message} - WIP"

    def test_ignored_files_not_committed(self, repo, bin):
        """Test that ignored files are not committed."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file3.txt", "New file")
        repo.write("debug.log", "Ignored file")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._committed_files(repo) == ["A\tfile3.txt"]
        assert repo.exists("debug.log")

    def test_save_from_subdirectory(self, repo, bin):
        """Test that the changes in the whole working tree are committed from a subdirectory."""

        # Arrange.
        self._initial_commit(repo)
        repo.mkdir("src")
        repo.write("src/a.txt", "A")
        repo.write("file3.txt", "Outside src")

        # Act.
        result = repo.run(bin, cwd=repo.path("src"))

        # Assert.
        assert result.returncode == 0
        assert self._committed_files(repo) == ["A\tfile3.txt", "A\tsrc/a.txt"]
        assert self._status(repo) == []

    def test_save_in_repository_without_commits(self, repo, bin):
        """Test that the first commit of a new repository can be a WIP commit."""

        # Arrange.
        repo.write("file1.txt", "Content")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "(root-commit)" in result.stdout
        assert self._commit_count(repo) == 1
        assert self._last_message(repo) == "WIP"

    def test_nothing_to_save(self, repo, bin):
        """Test that a clean working tree is reported, and nothing is committed."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("debug.log", "Ignored file")

        for args in ([], ["Some message"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 0
            assert result.stdout == (
                "There's nothing to save. The working tree is clean.\n"
            )
            assert result.stderr == ""
            assert self._commit_count(repo) == 1

    def test_nothing_to_save_in_repository_without_commits(self, repo, bin):
        """Test that an empty new repository is reported as clean."""

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "There's nothing to save. The working tree is clean.\n"

    def test_hooks_skipped(self, repo, bin):
        """Test that the pre-commit and commit-msg hooks do not run."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Modified content")
        for name in ("pre-commit", "commit-msg"):
            self._install_hook(repo, name, "#!/bin/sh\nexit 1\n")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._commit_count(repo) == 2
        assert self._last_message(repo) == "WIP"

    # Amending an earlier WIP commit.

    def test_amend_wip_commit(self, repo, bin):
        """Test that a second run amends the WIP commit, keeping its message."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "First change")
        repo.run(bin, "Login form")
        repo.write("file3.txt", "Second change")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stderr == ""
        assert self._commit_count(repo) == 2
        assert self._last_message(repo) == "Login form - WIP"
        assert self._committed_files(repo) == ["M\tfile1.txt", "A\tfile3.txt"]
        assert self._status(repo) == []

    def test_amend_wip_commit_with_new_message(self, repo, bin):
        """Test that a new message replaces the message of the amended WIP commit."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "First change")
        repo.run(bin)
        repo.write("file1.txt", "Second change")

        # Act.
        result = repo.run(bin, "Signup form")

        # Assert.
        assert result.returncode == 0
        assert self._commit_count(repo) == 2
        assert self._last_message(repo) == "Signup form - WIP"
        assert repo.git.show("HEAD:file1.txt") == "Second change"

    def test_amend_wip_commit_to_empty(self, repo, bin):
        """Test that a WIP commit whose changes have been reverted can still be amended."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "First change")
        repo.run(bin)
        repo.write("file1.txt", "Initial file 1 content")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._commit_count(repo) == 2
        assert self._last_message(repo) == "WIP"
        assert self._committed_files(repo) == []
        assert self._status(repo) == []

    @pytest.mark.parametrize(
        "subject", ["wip", "WIP: Login form", "Login form - wip", "WIP form"]
    )
    def test_other_commits_not_amended(self, repo, bin, subject):
        """Test that a commit is amended only if its subject is 'WIP' or ends with ' - WIP'."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "First change")
        repo.git.commit("-am", subject)
        repo.write("file1.txt", "Second change")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._commit_count(repo) == 3
        assert self._last_message(repo) == "WIP"
        assert repo.git.log("-1", "--format=%s", "HEAD~1") == subject

    # Errors.

    def test_reject_failed_commit(self, repo, bin):
        """Test that a failed commit is reported, and the changes stay staged."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Modified content")
        repo.write("file3.txt", "New file")
        repo.git.config("--local", "commit.gpgsign", "true")
        repo.git.config("--local", "gpg.program", "false")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr.endswith(
            "error: Failed to commit the work-in-progress.\n"
            "The changes in the working tree were staged, and remain staged.\n"
        )
        assert self._commit_count(repo) == 1
        assert self._status(repo) == ["M  file1.txt", "A  file3.txt"]

    def test_reject_locked_index(self, repo, bin):
        """Test that Git's failure to stage the working tree is reported."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file3.txt", "New file")
        repo.write(".git/index.lock", "")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr.endswith(
            "error: Failed to stage the changes in the working tree.\n"
        )
        repo.remove(".git/index.lock")
        assert self._commit_count(repo) == 1
        assert self._status(repo) == ["?? file3.txt"]

    def test_reject_merge_in_progress(self, repo, bin):
        """Test that the command refuses to run during a merge."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.checkout("-b", "feature")
        repo.write("file1.txt", "Feature content")
        repo.git.commit("-am", "feature change")
        repo.git.checkout("-")
        repo.write("file1.txt", "Main content")
        repo.git.commit("-am", "main change")
        self._git_may_fail("merge", "feature")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: A merge is in progress.\n"
            "Finish or abort the merge before saving work-in-progress.\n"
        )
        assert self._last_message(repo) == "main change"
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
        repo.git.commit("-am", "main change")
        repo.git.checkout("feature")
        self._git_may_fail("rebase", "main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: A rebase is in progress.\n"
            "Finish or abort the rebase before saving work-in-progress.\n"
        )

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
        bare = tempfile.mkdtemp()
        repo.git.init("--quiet", "--bare", bare)

        for cwd in (bare, repo.path(".git")):
            # Act.
            result = repo.run(bin, cwd=cwd)

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                "error: Not inside a Git working tree.\n"
                "Run 'git wip' from inside a working tree, "
                "not a bare repository or a .git directory.\n"
            )

    # Argument validation.

    def test_reject_multiple_messages(self, repo, bin):
        """Test that an unquoted message is rejected, and nothing is committed."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file3.txt", "New file")

        # Act.
        result = repo.run(bin, "Login", "form")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Unexpected argument 'form'.\n"
            "Try 'git wip --help' for more information.\n"
        )
        assert self._commit_count(repo) == 1
        assert self._status(repo) == ["?? file3.txt"]

    @pytest.mark.parametrize(
        "message, error",
        [
            ("", "WIP message cannot be empty."),
            ("  ", "WIP message cannot be empty."),
            ("\n", "WIP message cannot be empty."),
            ("Login\nform", "WIP message must be a single line."),
            ("Login form\n", "WIP message must be a single line."),
        ],
    )
    def test_reject_invalid_message(self, repo, bin, message, error):
        """Test that an empty or multi-line message is rejected, and nothing is committed."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file3.txt", "New file")

        # Act.
        result = repo.run(bin, message)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            f"error: {error}\nTry 'git wip --help' for more information.\n"
        )
        assert self._commit_count(repo) == 1
        assert self._status(repo) == ["?? file3.txt"]

    def test_reject_unknown_option(self, repo, bin):
        """Test that unknown options are rejected, in any position."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file3.txt", "New file")

        for option, args in (
            ("--bogus", ["--bogus"]),
            ("--bogus", ["Message", "--bogus"]),
            ("-m", ["-m", "Message"]),
        ):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                f"error: Unknown option '{option}'.\n"
                "Try 'git wip --help' for more information.\n"
            )

        assert self._commit_count(repo) == 1
        assert self._status(repo) == ["?? file3.txt"]

    def test_first_usage_error_reported(self, repo, bin):
        """Test that only the first usage error is reported."""

        for args, error in (
            (["a", "b", "--bogus"], "error: Unexpected argument 'b'."),
            (["--bogus", "a\nb"], "error: Unknown option '--bogus'."),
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
            assert "Usage: git wip [<msg>] [--no-color]" in result.stdout
            assert "--no-color  Disable colored output." in result.stdout

    def test_help_beats_usage_errors(self, repo, bin):
        """Test that --help beats usage errors, in any position."""

        for args in (
            ["--bogus", "--help"],
            ["-h", "--bogus"],
            ["a", "b", "-h"],
            ["", "-h"],
            ["a\nb", "--help"],
        ):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git wip" in result.stdout

    def test_help_commits_nothing(self, repo, bin):
        """Test that --help does not stage or commit anything."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file3.txt", "New file")

        # Act.
        result = repo.run(bin, "Login form", "--help")

        # Assert.
        assert result.returncode == 0
        assert self._commit_count(repo) == 1
        assert self._status(repo) == ["?? file3.txt"]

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
        """Test that --no-color is accepted in either position, and the WIP is saved."""

        # Arrange.
        self._initial_commit(repo)
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in (["Login form", "--no-color"], ["--no-color", "Login form"]):
            repo.write("file3.txt", " ".join(args))

            # Act.
            result = repo.run(bin, *args, env=env)

            # Assert.
            assert result.returncode == 0
            assert self._last_message(repo) == "Login form - WIP"

        assert self._commit_count(repo) == 2

    def test_no_color_flag_on_error(self, repo, bin):
        """Test that --no-color applies to errors, including one from an earlier option."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in (["--bogus", "--no-color"], ["", "--no-color"]):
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
