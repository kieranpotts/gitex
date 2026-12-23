"""
Test suite for the git-cm command.
"""

import os
import stat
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


class TestGitCm:
    """Test cases for the git-cm command."""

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

        return repo.git.show("--name-status", "--format=", "HEAD").split("\n")

    # Committing with a message argument.

    def test_commit_all_working_changes(self, repo, bin):
        """Test that, if nothing is staged, every working change is committed."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Modified content")
        repo.remove("file2.txt")
        repo.write("file3.txt", "New file")

        # Act.
        result = repo.run(bin, "Update the files")

        # Assert.
        assert result.returncode == 0
        assert "Update the files" in result.stdout
        assert "3 files changed" in result.stdout
        assert result.stderr == ""
        assert self._commit_count(repo) == 2
        assert self._last_message(repo) == "Update the files"
        assert self._committed_files(repo) == [
            "M\tfile1.txt",
            "D\tfile2.txt",
            "A\tfile3.txt",
        ]
        assert self._status(repo) == []

    def test_commit_staged_changes_only(self, repo, bin):
        """Test that, if changes are staged, only those changes are committed."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Staged content")
        repo.git.add("file1.txt")
        repo.write("file2.txt", "Unstaged content")
        repo.write("file3.txt", "Untracked file")

        # Act.
        result = repo.run(bin, "Update file 1")

        # Assert.
        assert result.returncode == 0
        assert self._commit_count(repo) == 2
        assert self._last_message(repo) == "Update file 1"
        assert self._committed_files(repo) == ["M\tfile1.txt"]
        assert self._status(repo) == [" M file2.txt", "?? file3.txt"]

    def test_commit_staged_part_of_file(self, repo, bin):
        """Test that the unstaged changes to a partly staged file are kept."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Staged content")
        repo.git.add("file1.txt")
        repo.write("file1.txt", "Unstaged content")

        # Act.
        result = repo.run(bin, "Stage part of file 1")

        # Assert.
        assert result.returncode == 0
        assert repo.git.show("HEAD:file1.txt") == "Staged content"
        assert repo.read("file1.txt") == "Unstaged content"
        assert self._status(repo) == [" M file1.txt"]

    def test_ignored_files_not_committed(self, repo, bin):
        """Test that ignored files are not staged with the other changes."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file3.txt", "New file")
        repo.write("debug.log", "Ignored file")

        # Act.
        result = repo.run(bin, "Add file 3")

        # Assert.
        assert result.returncode == 0
        assert self._committed_files(repo) == ["A\tfile3.txt"]
        assert repo.exists("debug.log")

    def test_commit_untracked_files_hidden_by_status(self, repo, bin):
        """Test that hiding untracked files in Git status does not exclude them."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.config("status.showUntrackedFiles", "no")
        repo.write("file3.txt", "New file")

        # Act.
        result = repo.run(bin, "Add file 3")

        # Assert.
        assert result.returncode == 0
        assert self._committed_files(repo) == ["A\tfile3.txt"]

    def test_commit_from_subdirectory(self, repo, bin):
        """Test that the changes in the whole working tree are committed from a subdirectory."""

        # Arrange.
        self._initial_commit(repo)
        repo.mkdir("src")
        repo.write("src/a.txt", "A")
        repo.write("file3.txt", "Outside src")

        # Act.
        result = repo.run(bin, "Add files", cwd=repo.path("src"))

        # Assert.
        assert result.returncode == 0
        assert self._committed_files(repo) == ["A\tfile3.txt", "A\tsrc/a.txt"]
        assert self._status(repo) == []

    def test_commit_in_repository_without_commits(self, repo, bin):
        """Test that the first commit can be made in a new repository."""

        # Arrange.
        repo.write("file1.txt", "Content")

        # Act.
        result = repo.run(bin, "First commit")

        # Assert.
        assert result.returncode == 0
        assert "(root-commit)" in result.stdout
        assert self._commit_count(repo) == 1
        assert self._last_message(repo) == "First commit"

    def test_commit_staged_in_repository_without_commits(self, repo, bin):
        """Test that only the staged files go into the first commit."""

        # Arrange.
        repo.write("file1.txt", "Staged")
        repo.write("file2.txt", "Untracked")
        repo.git.add("file1.txt")

        # Act.
        result = repo.run(bin, "First commit")

        # Assert.
        assert result.returncode == 0
        assert self._committed_files(repo) == ["A\tfile1.txt"]
        assert self._status(repo) == ["?? file2.txt"]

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
        assert self._last_message(repo) == message

    def test_multi_line_message(self, repo, bin):
        """Test that a message argument may span several lines."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Modified content")
        message = "Update file 1\n\nWith a longer explanation."

        # Act.
        result = repo.run(bin, message)

        # Assert.
        assert result.returncode == 0
        assert self._last_message(repo) == message

    def test_nothing_to_commit(self, repo, bin):
        """Test that a clean working tree is reported, without prompting."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("debug.log", "Ignored file")

        for args in ([], ["Some message"]):
            # Act.
            result = repo.run(bin, *args, input="Unused\n")

            # Assert.
            assert result.returncode == 0
            assert result.stdout == (
                "There's nothing to commit. The working tree is clean.\n"
            )
            assert result.stderr == ""
            assert self._commit_count(repo) == 1

    # Committing with a message from the prompt.

    def test_prompt_for_message(self, repo, bin):
        """Test that the user is prompted for a message, if none is given."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file3.txt", "New file")

        # Act.
        result = repo.run(bin, input="Add file 3\n")

        # Assert.
        assert result.returncode == 0
        assert result.stdout.startswith("\nCommit message:\n")
        assert "Add file 3" in result.stdout
        assert result.stderr == "> "
        assert self._last_message(repo) == "Add file 3"
        assert self._committed_files(repo) == ["A\tfile3.txt"]

    def test_prompt_accepts_message_beginning_with_dash(self, repo, bin):
        """Test that a message entered at the prompt may begin with a dash."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Modified content")

        # Act.
        result = repo.run(bin, input="--force is no longer needed\n")

        # Assert.
        assert result.returncode == 0
        assert self._last_message(repo) == "--force is no longer needed"

    def test_prompt_with_staged_changes(self, repo, bin):
        """Test that only staged changes are committed after the prompt."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Staged content")
        repo.git.add("file1.txt")
        repo.write("file2.txt", "Unstaged content")

        # Act.
        result = repo.run(bin, "--no-color", input="Update file 1\n")

        # Assert.
        assert result.returncode == 0
        assert self._committed_files(repo) == ["M\tfile1.txt"]
        assert self._status(repo) == [" M file2.txt"]

    @pytest.mark.parametrize("answer", ["\n", "   \n", ""])
    def test_reject_empty_prompt_answer(self, repo, bin, answer):
        """Test that an empty answer, or no answer, commits and stages nothing."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Modified content")
        repo.write("file3.txt", "New file")

        # Act.
        result = repo.run(bin, input=answer)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == "\nCommit message:\n"
        assert result.stderr == (
            "> error: Commit message cannot be empty.\nNothing was committed.\n"
        )
        assert self._commit_count(repo) == 1
        assert self._status(repo) == [" M file1.txt", "?? file3.txt"]

    # Errors from Git.

    def test_reject_failed_commit(self, repo, bin):
        """Test that a commit rejected by a hook is reported, and the changes stay staged."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Modified content")
        hook = repo.path(".git/hooks/pre-commit")
        repo.write(".git/hooks/pre-commit", "#!/bin/sh\necho 'Rejected.' >&2\nexit 1\n")
        os.chmod(hook, os.stat(hook).st_mode | stat.S_IXUSR)

        # Act.
        result = repo.run(bin, "Update file 1")

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "Rejected.\n"
            "error: Failed to commit the changes.\n"
            "The changes in the working tree were staged, and remain staged.\n"
        )
        assert self._commit_count(repo) == 1
        assert self._status(repo) == ["M  file1.txt"]

    def test_reject_failed_commit_of_staged_changes(self, repo, bin):
        """Test that no staging hint is shown when the staged changes fail to commit."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Modified content")
        repo.git.add("file1.txt")
        hook = repo.path(".git/hooks/pre-commit")
        repo.write(".git/hooks/pre-commit", "#!/bin/sh\nexit 1\n")
        os.chmod(hook, os.stat(hook).st_mode | stat.S_IXUSR)

        # Act.
        result = repo.run(bin, "Update file 1")

        # Assert.
        assert result.returncode == 1
        assert result.stderr == "error: Failed to commit the changes.\n"
        assert self._status(repo) == ["M  file1.txt"]

    def test_reject_locked_index(self, repo, bin):
        """Test that Git's failure to stage the working tree is reported."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file3.txt", "New file")
        repo.write(".git/index.lock", "")

        # Act.
        result = repo.run(bin, "Add file 3")

        # Assert.
        assert result.returncode == 1
        assert result.stderr.endswith(
            "error: Failed to stage the changes in the working tree.\n"
        )
        repo.remove(".git/index.lock")
        assert self._commit_count(repo) == 1
        assert self._status(repo) == ["?? file3.txt"]

    def test_reject_outside_repository(self, repo, bin):
        """Test that the command fails outside a Git repository."""

        # Arrange.
        outside = tempfile.mkdtemp()
        env = {**os.environ, "GIT_CEILING_DIRECTORIES": os.path.dirname(outside)}

        # Act.
        result = repo.run(bin, "Message", cwd=outside, env=env)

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
            result = repo.run(bin, "Message", cwd=cwd)

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                "error: Not inside a Git working tree.\n"
                "Run 'git cm' from inside a working tree, "
                "not a bare repository or a .git directory.\n"
            )

    # Argument validation.

    def test_reject_multiple_messages(self, repo, bin):
        """Test that an unquoted message is rejected, and nothing is committed."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file3.txt", "New file")

        # Act.
        result = repo.run(bin, "Add", "file", "3")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Unexpected argument 'file'.\n"
            "Try 'git cm --help' for more information.\n"
        )
        assert self._commit_count(repo) == 1
        assert self._status(repo) == ["?? file3.txt"]

    @pytest.mark.parametrize("message", ["", "  ", "\n"])
    def test_reject_empty_message(self, repo, bin, message):
        """Test that an empty message is rejected, rather than prompting."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file3.txt", "New file")

        # Act.
        result = repo.run(bin, message, input="Unused\n")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Commit message cannot be empty.\n"
            "Try 'git cm --help' for more information.\n"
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
                "Try 'git cm --help' for more information.\n"
            )

        assert self._commit_count(repo) == 1
        assert self._status(repo) == ["?? file3.txt"]

    def test_first_usage_error_reported(self, repo, bin):
        """Test that only the first usage error is reported."""

        # Act.
        result = repo.run(bin, "a", "b", "--bogus")

        # Assert.
        assert result.returncode == 1
        assert "error: Unexpected argument 'b'." in result.stderr
        assert "--bogus" not in result.stderr

    def test_help(self, repo, bin):
        """Test that --help prints usage instructions."""

        for flag in ("--help", "-h"):
            # Act.
            result = repo.run(bin, flag)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git cm [<msg>] [--no-color]" in result.stdout
            assert "--no-color  Disable colored output." in result.stdout

    def test_help_beats_usage_errors(self, repo, bin):
        """Test that --help beats usage errors, in any position."""

        for args in (
            ["--bogus", "--help"],
            ["-h", "--bogus"],
            ["a", "b", "-h"],
            ["", "-h"],
        ):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git cm" in result.stdout

    def test_help_commits_nothing(self, repo, bin):
        """Test that --help does not stage or commit anything."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file3.txt", "New file")

        # Act.
        result = repo.run(bin, "Add file 3", "--help")

        # Assert.
        assert result.returncode == 0
        assert self._commit_count(repo) == 1
        assert self._status(repo) == ["?? file3.txt"]

    # Color.

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR enables color when output is not a TTY."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file3.txt", "New file")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, env=env, input="")

        # Assert.
        assert result.returncode == 1
        assert "\033[" in result.stdout
        assert "\033[" in result.stderr

    def test_no_color_flag(self, repo, bin):
        """Test that --no-color disables color, in either position, even when FORCE_COLOR is set."""

        # Arrange.
        self._initial_commit(repo)
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in (["Message", "--no-color"], ["--no-color", "Message"]):
            # Act.
            result = repo.run(bin, *args, env=env)

            # Assert.
            assert result.returncode == 0
            assert result.stdout == (
                "There's nothing to commit. The working tree is clean.\n"
            )

        # Arrange.
        repo.write("file3.txt", "New file")

        # Act.
        result = repo.run(bin, "--no-color", env=env, input="")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == "\nCommit message:\n"
        assert "\033[" not in result.stderr

    def test_no_color_flag_on_error(self, repo, bin):
        """Test that --no-color applies to errors, including one from an earlier option."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in (["--bogus", "--no-color"], ["", "--no-color"]):
            # Act.
            result = repo.run(bin, *args, env=env)

            # Assert.
            assert result.returncode == 1
            assert "error: " in result.stderr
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
