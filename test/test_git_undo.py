"""
Test suite for the git-undo command.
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


class TestGitUndo:
    """Test cases for the git-undo command."""

    def _initial_commit(self, repo):
        """Commit two files at the root, a file in a src directory, and a .gitignore file."""

        repo.write("file1.txt", "Initial content 1")
        repo.write("file2.txt", "Initial content 2")
        repo.mkdir("src")
        repo.write("src/a.txt", "A")
        repo.write(".gitignore", "*.log\n")
        repo.git.add(".")
        repo.git.commit("-m", "initial commit")

    def _status(self, repo):
        """List the short status lines of the repository, untracked files included."""

        output = repo.git.status("--porcelain", "--untracked-files=all")
        return output.split("\n") if output else []

    def _head(self, repo):
        """Get the hash of the last commit."""

        return repo.git.rev_parse("HEAD")

    def _savepoint(self, repo):
        """Get the hash of the save-point commit, the previous entry in HEAD's reflog."""

        return repo.git.rev_parse("HEAD@{1}")

    def _prompt_output(self, listing, files):
        """The stdout of a run that lists the files and then prompts."""

        lines = "".join(f"  {name}\n" for name in listing)
        return f"{lines}\nUndo the changes to {files}? [y/N]\n"

    def _prompt_stderr(self, files):
        """The stderr of a run that warns and then prompts."""

        return (
            f"warning: The staged and working changes to {files} will be undone.\n"
            "They are saved in a save-point commit first, so that they can be "
            "restored. Ignored files are kept.\n"
            "> "
        )

    def _success_output(self, files, short):
        """The stdout and stderr that follow the prompt of a successful run."""

        return (
            f"success: Undid the changes to {files}, saving them in commit {short}.\n",
            f"To restore them, run 'git cherry-pick --no-commit {short}'.\n",
        )

    def _make_changes(self, repo):
        """Make one of each kind of change: modified, deleted, staged, new, and untracked."""

        repo.write("file1.txt", "Changed 1")
        repo.remove("file2.txt")
        repo.write("src/a.txt", "Staged A")
        repo.git.add("src/a.txt")
        repo.write("src/new.txt", "New staged file")
        repo.git.add("src/new.txt")
        repo.mkdir("build")
        repo.write("build/out.txt", "Untracked file")

    # Undoing changes.

    def test_undo_all_changes(self, repo, bin):
        """Test that every staged, working, and untracked change is undone after confirmation."""

        # Arrange.
        self._initial_commit(repo)
        head = self._head(repo)
        self._make_changes(repo)

        # Act.
        result = repo.run(bin, input="y\n")

        # Assert.
        short = repo.git.rev_parse("--short", self._savepoint(repo))
        stdout, stderr = self._success_output("5 files", short)
        assert result.returncode == 0
        assert result.stdout == (
            self._prompt_output(
                [
                    "build/out.txt",
                    "file1.txt",
                    "file2.txt",
                    "src/a.txt",
                    "src/new.txt",
                ],
                "5 files",
            )
            + stdout
        )
        assert result.stderr == self._prompt_stderr("5 files") + stderr
        assert self._status(repo) == []
        assert self._head(repo) == head
        assert repo.read("file1.txt") == "Initial content 1"
        assert repo.read("file2.txt") == "Initial content 2"
        assert repo.read("src/a.txt") == "A"
        assert not repo.exists("src/new.txt")
        assert not repo.exists("build")

    def test_savepoint_commit(self, repo, bin):
        """Test that the changes are saved in a save-point commit, recorded in the reflog."""

        # Arrange.
        self._initial_commit(repo)
        head = self._head(repo)
        self._make_changes(repo)

        # Act.
        result = repo.run(bin, input="y\n")

        # Assert.
        savepoint = self._savepoint(repo)
        assert result.returncode == 0
        assert repo.git.log("-1", "--format=%B", savepoint).strip() == "--SAVEPOINT--"
        assert repo.git.rev_parse(f"{savepoint}^") == head
        assert repo.git.show("--name-status", "--format=", savepoint).split("\n") == [
            "A\tbuild/out.txt",
            "M\tfile1.txt",
            "D\tfile2.txt",
            "M\tsrc/a.txt",
            "A\tsrc/new.txt",
        ]
        assert repo.git.reflog("-2", "--format=%gs").split("\n") == [
            f"reset: moving to {head}",
            "undo: --SAVEPOINT--",
        ]
        assert repo.git.reflog("main", "-2", "--format=%gs").split("\n") == [
            f"reset: moving to {head}",
            "undo: --SAVEPOINT--",
        ]
        assert int(repo.git.rev_list("--count", "HEAD")) == 1

    def test_restore_from_savepoint(self, repo, bin):
        """Test that the hinted command restores the changes, staged."""

        # Arrange.
        self._initial_commit(repo)
        self._make_changes(repo)
        repo.run(bin, input="y\n")
        short = repo.git.rev_parse("--short", self._savepoint(repo))

        # Act.
        repo.git.cherry_pick("--no-commit", short)

        # Assert.
        assert self._status(repo) == [
            "A  build/out.txt",
            "M  file1.txt",
            "D  file2.txt",
            "M  src/a.txt",
            "A  src/new.txt",
        ]
        assert repo.read("file1.txt") == "Changed 1"
        assert repo.read("build/out.txt") == "Untracked file"
        assert not repo.exists(".git/CHERRY_PICK_HEAD")

    def test_temporary_index_removed(self, repo, bin):
        """Test that the temporary index for the save-point commit is removed."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")

        # Act.
        result = repo.run(bin, input="y\n")

        # Assert.
        assert result.returncode == 0
        assert not [
            name for name in os.listdir(repo.path(".git")) if "gitex-undo" in name
        ]

    def test_keeps_ignored_files(self, repo, bin):
        """Test that ignored files are neither listed nor deleted."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        repo.write("debug.log", "Log")
        repo.write("src/trace.log", "Trace")

        # Act.
        result = repo.run(bin, input="y\n")

        # Assert.
        assert result.returncode == 0
        assert result.stdout.startswith("  file1.txt\n\n")
        assert repo.read("debug.log") == "Log"
        assert repo.read("src/trace.log") == "Trace"
        assert "debug.log" not in repo.git.show("--name-only", "HEAD@{1}")

    def test_undo_staged_change_reverted_in_working_tree(self, repo, bin):
        """Test that a staged change is undone, even if the working tree matches the last commit."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Staged content")
        repo.git.add("file1.txt")
        repo.write("file1.txt", "Initial content 1")

        # Act.
        result = repo.run(bin, input="y\n")

        # Assert.
        assert result.returncode == 0
        assert result.stdout.startswith("  file1.txt\n\nUndo the changes to 1 file?")
        assert self._status(repo) == []

    def test_undo_from_subdirectory(self, repo, bin):
        """Test that every change is undone, and listed from the root, in a subdirectory."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        repo.write("new.txt", "Untracked file")
        repo.write("src/a.txt", "Changed A")

        # Act.
        result = repo.run(bin, cwd=repo.path("src"), input="yes\n")

        # Assert.
        assert result.returncode == 0
        assert result.stdout.startswith("  file1.txt\n  new.txt\n  src/a.txt\n\n")
        assert self._status(repo) == []

    def test_undo_with_detached_head(self, repo, bin):
        """Test that changes are undone with a detached HEAD."""

        # Arrange.
        self._initial_commit(repo)
        head = self._head(repo)
        repo.git.checkout("--detach")
        repo.write("file1.txt", "Changed 1")

        # Act.
        result = repo.run(bin, input="y\n")

        # Assert.
        assert result.returncode == 0
        assert self._status(repo) == []
        assert self._head(repo) == head
        assert repo.git.log("-1", "--format=%s", "HEAD@{1}") == "--SAVEPOINT--"

    def test_undo_file_named_head(self, repo, bin):
        """Test that a file named HEAD is not mistaken for the last commit."""

        # Arrange.
        repo.write("HEAD", "Initial")
        repo.git.add("HEAD")
        repo.git.commit("-m", "initial commit")
        repo.write("HEAD", "Changed")

        # Act.
        result = repo.run(bin, input="y\n")

        # Assert.
        assert result.returncode == 0
        assert result.stdout.startswith("  HEAD\n\n")
        assert repo.read("HEAD") == "Initial"

    def test_skips_hooks_and_signing(self, repo, bin):
        """Test that the save-point commit runs no hooks, and is not signed."""

        # Arrange.
        self._initial_commit(repo)
        for hook in ("pre-commit", "commit-msg", "post-commit"):
            path = repo.path(f".git/hooks/{hook}")
            repo.write(f".git/hooks/{hook}", "#!/bin/sh\ntouch hook-ran\nexit 1\n")
            os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)
        repo.git.config("--local", "commit.gpgSign", "true")
        repo.git.config("--local", "gpg.program", "false")
        repo.write("file1.txt", "Changed 1")

        # Act.
        result = repo.run(bin, input="y\n")

        # Assert.
        assert result.returncode == 0
        assert not repo.exists("hook-ran")
        assert self._status(repo) == []

    def test_nothing_to_undo(self, repo, bin):
        """Test that nothing is asked or changed when only ignored files have changed."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("debug.log", "Log")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "There's nothing to undo. The working tree is clean.\n"
        assert result.stderr == ""
        assert repo.read("debug.log") == "Log"
        assert "SAVEPOINT" not in repo.git.reflog()

    # Confirmation.

    @pytest.mark.parametrize("answer", ["n\n", "no\n", "\n", "x\n", ""])
    def test_declined_confirmation(self, repo, bin, answer):
        """Test that any answer other than yes, or no answer, undoes nothing."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        repo.write("new.txt", "Untracked file")

        # Act.
        result = repo.run(bin, input=answer)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == (
            self._prompt_output(["file1.txt", "new.txt"], "2 files")
            + "Aborted. Nothing was changed.\n"
        )
        assert result.stderr == self._prompt_stderr("2 files")
        assert self._status(repo) == [" M file1.txt", "?? new.txt"]
        assert "SAVEPOINT" not in repo.git.reflog()

    @pytest.mark.parametrize("answer", ["y", "Y", "yes", "Yes", "YES"])
    def test_accepted_confirmation(self, repo, bin, answer):
        """Test that each form of yes is accepted, with or without a newline."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")

        # Act.
        result = repo.run(bin, input=answer)

        # Assert.
        assert result.returncode == 0
        assert repo.read("file1.txt") == "Initial content 1"

    # Error paths.

    def test_reject_no_commits(self, repo, bin):
        """Test that the command fails if there is no commit to return to."""

        # Arrange.
        repo.write("file1.txt", "New file")
        repo.git.add("file1.txt")

        # Act.
        result = repo.run(bin, input="y\n")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: No commits exist to return to.\n"
            "To unstage new files instead, run 'git unstage'.\n"
        )
        assert self._status(repo) == ["A  file1.txt"]

    def test_reject_merge_in_progress(self, repo, bin):
        """Test that the command fails during a merge, before the prompt."""

        # Arrange.
        self._initial_commit(repo)
        repo.git.checkout("-b", "other")
        repo.write("file1.txt", "Other change")
        repo.git.commit("-am", "other change")
        repo.git.checkout("main")
        repo.write("file1.txt", "Main change")
        repo.git.commit("-am", "main change")
        repo.git.merge("other", with_exceptions=False)

        # Act.
        result = repo.run(bin, input="y\n")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: A merge is in progress.\n"
            "Finish the merge, or abort it with 'git merge --abort', then try again.\n"
        )
        assert self._status(repo) == ["UU file1.txt"]

    def test_reject_locked_branch(self, repo, bin):
        """Test that nothing is changed if the save-point commit cannot be recorded."""

        # Arrange.
        self._initial_commit(repo)
        head = self._head(repo)
        repo.write("file1.txt", "Changed 1")
        repo.write("new.txt", "Untracked file")
        repo.write(".git/refs/heads/main.lock", "")

        # Act.
        result = repo.run(bin, input="y\n")

        # Assert.
        assert result.returncode == 1
        assert result.stderr.endswith(
            "error: Failed to save the changes in a save-point commit.\n"
            "Nothing was changed.\n"
        )
        repo.remove(".git/refs/heads/main.lock")
        assert self._head(repo) == head
        assert self._status(repo) == [" M file1.txt", "?? new.txt"]

    def test_reject_locked_index(self, repo, bin):
        """Test that HEAD is moved back, and nothing is changed, if the index is locked."""

        # Arrange.
        self._initial_commit(repo)
        head = self._head(repo)
        repo.write("file1.txt", "Staged 1")
        repo.git.add("file1.txt")
        repo.write("file1.txt", "Changed 1")
        repo.write("new.txt", "Untracked file")
        repo.write(".git/index.lock", "")

        # Act.
        result = repo.run(bin, input="y\n")

        # Assert.
        assert result.returncode == 1
        assert result.stderr.endswith(
            "error: Failed to stage the changes in the working tree.\n"
            "Nothing was changed.\n"
        )
        repo.remove(".git/index.lock")
        assert self._head(repo) == head
        assert self._status(repo) == ["MM file1.txt", "?? new.txt"]
        assert repo.read("file1.txt") == "Changed 1"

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
        repo.write("file1.txt", "Changed 1")
        bare = tempfile.mkdtemp()
        repo.git.init("--quiet", "--bare", bare)

        for cwd in (bare, repo.path(".git")):
            # Act.
            result = repo.run(bin, cwd=cwd, input="y\n")

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                "error: Not inside a Git working tree.\n"
                "Run 'git undo' from inside a working tree, "
                "not a bare repository or a .git directory.\n"
            )

        assert repo.read("file1.txt") == "Changed 1"

    # Argument validation.

    def test_reject_unexpected_argument(self, repo, bin):
        """Test that positional arguments are rejected, in any position."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")

        for argument, args in (
            ("file1.txt", ["file1.txt"]),
            ("file1.txt", ["--no-color", "file1.txt"]),
            ("", [""]),
        ):
            # Act.
            result = repo.run(bin, *args, input="y\n")

            # Assert.
            assert result.returncode == 1
            assert result.stdout == ""
            assert result.stderr == (
                f"error: Unexpected argument '{argument}'.\n"
                "Try 'git undo --help' for more information.\n"
            )

        assert repo.read("file1.txt") == "Changed 1"

    def test_reject_unknown_option(self, repo, bin):
        """Test that unknown options are rejected, in any position."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")

        for option, args in (
            ("--bogus", ["--bogus"]),
            ("--bogus", ["--no-color", "--bogus"]),
            ("-f", ["-f", "--no-color"]),
        ):
            # Act.
            result = repo.run(bin, *args, input="y\n")

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                f"error: Unknown option '{option}'.\n"
                "Try 'git undo --help' for more information.\n"
            )

        assert repo.read("file1.txt") == "Changed 1"

    def test_first_usage_error_reported(self, repo, bin):
        """Test that only the first usage error is reported."""

        for first, args in (
            ("Unknown option '--bogus'", ["--bogus", "a"]),
            ("Unexpected argument 'a'", ["a", "--bogus"]),
        ):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                f"error: {first}.\nTry 'git undo --help' for more information.\n"
            )

    def test_help(self, repo, bin):
        """Test that --help prints usage instructions."""

        for flag in ("--help", "-h"):
            # Act.
            result = repo.run(bin, flag)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git undo [--no-color]" in result.stdout
            assert "--no-color  Disable colored output." in result.stdout

    def test_help_beats_usage_errors(self, repo, bin):
        """Test that --help beats usage errors, in any position, and undoes nothing."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")

        for args in (["--bogus", "--help"], ["-h", "--bogus"], ["a", "-h"]):
            # Act.
            result = repo.run(bin, *args, input="y\n")

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git undo" in result.stdout

        assert repo.read("file1.txt") == "Changed 1"

    # Color.

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR enables color when output is not a TTY."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, input="y\n", env=env)

        # Assert.
        assert result.returncode == 0
        assert "\033[" in result.stdout
        assert "\033[" in result.stderr

    @pytest.mark.parametrize("args", [["--no-color"], ["--no-color", "--no-color"]])
    def test_no_color_flag(self, repo, bin, args):
        """Test that --no-color disables color, even when FORCE_COLOR is set."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, *args, input="y\n", env=env)

        # Assert.
        short = repo.git.rev_parse("--short", self._savepoint(repo))
        stdout, stderr = self._success_output("1 file", short)
        assert result.returncode == 0
        assert result.stdout == self._prompt_output(["file1.txt"], "1 file") + stdout
        assert result.stderr == self._prompt_stderr("1 file") + stderr

    def test_no_color_flag_on_error(self, repo, bin):
        """Test that --no-color disables the color of errors, in any position."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in (["--no-color", "--bogus"], ["--bogus", "--no-color"]):
            # Act.
            result = repo.run(bin, *args, env=env)

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                "error: Unknown option '--bogus'.\n"
                "Try 'git undo --help' for more information.\n"
            )
