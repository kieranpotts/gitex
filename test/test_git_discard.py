"""
Test suite for the git-discard command.
"""

import os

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


class TestGitDiscard:
    """Test cases for the git-discard command."""

    def _initial_commit(self, repo):
        """Commit two files at the root and two files in a src directory on main."""

        repo.write("file1.txt", "Initial content 1")
        repo.write("file2.txt", "Initial content 2")
        repo.mkdir("src")
        repo.write("src/a.txt", "A")
        repo.write("src/b.txt", "B")
        repo.git.add(".")
        repo.git.commit("-m", "initial commit")

    def _status(self, repo):
        """List the short status lines of the repository, untracked files included."""

        output = repo.git.status("--porcelain", "--untracked-files=all")
        return output.split("\n") if output else []

    def _prompt_output(self, listing, files):
        """The stdout of a run that lists the files and then prompts."""

        lines = "".join(f"  {name}\n" for name in listing)
        return f"{lines}\nDiscard the working changes to {files}? [y/N]\n"

    def _prompt_stderr(self, files):
        """The stderr of a run that warns and then prompts."""

        return (
            f"warning: The working changes to {files} will be lost permanently.\n"
            "Staged changes, untracked files, and ignored files are kept.\n"
            "> "
        )

    # Discarding working changes.

    def test_discard_file(self, repo, bin):
        """Test that a modified file is restored after confirmation."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        repo.write("file2.txt", "Changed 2")

        # Act.
        result = repo.run(bin, "file1.txt", input="y\n")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            self._prompt_output(["file1.txt"], "1 file")
            + "success: Discarded the working changes to 1 file.\n"
        )
        assert result.stderr == self._prompt_stderr("1 file")
        assert repo.read("file1.txt") == "Initial content 1"
        assert self._status(repo) == [" M file2.txt"]

    def test_discard_multiple_paths(self, repo, bin):
        """Test that several paths may be given, and every listed file is restored."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        repo.write("file2.txt", "Changed 2")
        repo.write("src/a.txt", "Changed A")

        # Act.
        result = repo.run(bin, "file1.txt", "src", input="y\n")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            self._prompt_output(["file1.txt", "src/a.txt"], "2 files")
            + "success: Discarded the working changes to 2 files.\n"
        )
        assert self._status(repo) == [" M file2.txt"]
        assert repo.read("src/a.txt") == "A"

    def test_discard_glob(self, repo, bin):
        """Test that a glob pattern is passed to Git as a pathspec."""

        # Arrange.
        repo.write("a.md", "A")
        repo.write("b.md", "B")
        repo.write("c.txt", "C")
        repo.git.add(".")
        repo.git.commit("-m", "initial commit")
        for name in ("a.md", "b.md", "c.txt"):
            repo.write(name, "Changed")

        # Act.
        result = repo.run(bin, "*.md", input="y\n")

        # Assert.
        assert result.returncode == 0
        assert "  a.md\n  b.md\n" in result.stdout
        assert result.stdout.endswith(
            "success: Discarded the working changes to 2 files.\n"
        )
        assert self._status(repo) == [" M c.txt"]

    def test_discard_restores_deleted_file(self, repo, bin):
        """Test that a tracked file deleted from the working tree is restored."""

        # Arrange.
        self._initial_commit(repo)
        repo.remove("file1.txt")

        # Act.
        result = repo.run(bin, "file1.txt", input="y\n")

        # Assert.
        assert result.returncode == 0
        assert repo.read("file1.txt") == "Initial content 1"
        assert self._status(repo) == []

    def test_discard_keeps_staged_changes(self, repo, bin):
        """Test that a file is restored to its staged version, not the last commit."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Staged content")
        repo.git.add("file1.txt")
        repo.write("file1.txt", "Working content")

        # Act.
        result = repo.run(bin, "file1.txt", input="y\n")

        # Assert.
        assert result.returncode == 0
        assert repo.read("file1.txt") == "Staged content"
        assert self._status(repo) == ["M  file1.txt"]

    def test_discard_keeps_untracked_and_ignored_files(self, repo, bin):
        """Test that untracked and ignored files inside a named directory are kept."""

        # Arrange.
        repo.write(".gitignore", "*.log\n")
        self._initial_commit(repo)
        repo.write("src/a.txt", "Changed A")
        repo.write("src/new.txt", "New")
        repo.write("src/debug.log", "Log")

        # Act.
        result = repo.run(bin, "src", input="y\n")

        # Assert.
        assert result.returncode == 0
        assert result.stdout.endswith(
            "success: Discarded the working changes to 1 file.\n"
        )
        assert self._status(repo) == ["?? src/new.txt"]
        assert repo.read("src/new.txt") == "New"
        assert repo.read("src/debug.log") == "Log"

    def test_path_relative_to_subdirectory(self, repo, bin):
        """Test that a path is relative to the current directory, and listed from the root."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("src/a.txt", "Changed A")
        repo.write("src/b.txt", "Changed B")

        # Act.
        result = repo.run(bin, "a.txt", cwd=repo.path("src"), input="y\n")

        # Assert.
        assert result.returncode == 0
        assert result.stdout.startswith("  src/a.txt\n\n")
        assert self._status(repo) == [" M src/b.txt"]

    def test_discard_current_directory(self, repo, bin):
        """Test that '.' discards only the changes in the current directory."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        repo.write("src/a.txt", "Changed A")
        repo.write("src/b.txt", "Changed B")

        # Act.
        result = repo.run(bin, ".", cwd=repo.path("src"), input="yes\n")

        # Assert.
        assert result.returncode == 0
        assert result.stdout.endswith(
            "success: Discarded the working changes to 2 files.\n"
        )
        assert self._status(repo) == [" M file1.txt"]

    def test_discard_path_with_spaces(self, repo, bin):
        """Test that a path with spaces is passed to Git as a single path."""

        # Arrange.
        repo.write("my notes.txt", "Notes")
        repo.git.add(".")
        repo.git.commit("-m", "initial commit")
        repo.write("my notes.txt", "Changed")

        # Act.
        result = repo.run(bin, "my notes.txt", input="y\n")

        # Assert.
        assert result.returncode == 0
        assert "  my notes.txt\n" in result.stdout
        assert repo.read("my notes.txt") == "Notes"

    def test_discard_path_beginning_with_dash(self, repo, bin):
        """Test that a file whose name begins with a dash can be named as ./-file."""

        # Arrange.
        repo.write("-notes.txt", "Notes")
        repo.git.add("--", "-notes.txt")
        repo.git.commit("-m", "initial commit")
        repo.write("-notes.txt", "Changed")

        # Act.
        result = repo.run(bin, "./-notes.txt", input="y\n")

        # Assert.
        assert result.returncode == 0
        assert repo.read("-notes.txt") == "Notes"

    def test_discard_in_repository_without_commits(self, repo, bin):
        """Test that a staged file is restored from the index before the first commit."""

        # Arrange.
        repo.write("file1.txt", "Staged content")
        repo.git.add("file1.txt")
        repo.write("file1.txt", "Working content")

        # Act.
        result = repo.run(bin, "file1.txt", input="y\n")

        # Assert.
        assert result.returncode == 0
        assert repo.read("file1.txt") == "Staged content"
        assert self._status(repo) == ["A  file1.txt"]

    def test_no_working_changes(self, repo, bin):
        """Test that nothing is asked or changed when the files have no working changes."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Staged content")
        repo.git.add("file1.txt")

        # Act.
        result = repo.run(bin, "file1.txt", "src")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == "No working changes to discard.\n"
        assert result.stderr == ""
        assert self._status(repo) == ["M  file1.txt"]

    # Confirmation.

    @pytest.mark.parametrize("answer", ["n\n", "no\n", "\n", "x\n", ""])
    def test_declined_confirmation(self, repo, bin, answer):
        """Test that any answer other than yes, or no answer, discards nothing."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")

        # Act.
        result = repo.run(bin, "file1.txt", input=answer)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == (
            self._prompt_output(["file1.txt"], "1 file")
            + "Aborted. Nothing was changed.\n"
        )
        assert result.stderr == self._prompt_stderr("1 file")
        assert repo.read("file1.txt") == "Changed 1"

    @pytest.mark.parametrize("answer", ["y", "Y", "yes", "Yes", "YES"])
    def test_accepted_confirmation(self, repo, bin, answer):
        """Test that each form of yes is accepted, with or without a newline."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")

        # Act.
        result = repo.run(bin, "file1.txt", input=answer)

        # Assert.
        assert result.returncode == 0
        assert repo.read("file1.txt") == "Initial content 1"

    # Error paths.

    def test_reject_unmatched_path(self, repo, bin):
        """Test that a path that matches no tracked files is reported, and nothing is discarded."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")

        # Act.
        result = repo.run(bin, "file1.txt", "nope.txt", input="y\n")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert (
            "pathspec 'nope.txt' did not match any file(s) known to git"
            in result.stderr
        )
        assert result.stderr.endswith(
            "error: Every path must match at least one tracked file.\n"
            "Untracked files are never discarded. Delete them yourself if they are not wanted.\n"
        )
        assert repo.read("file1.txt") == "Changed 1"

    def test_reject_untracked_file(self, repo, bin):
        """Test that an untracked file is not deleted."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file3.txt", "New content")

        # Act.
        result = repo.run(bin, "file3.txt", input="y\n")

        # Assert.
        assert result.returncode == 1
        assert (
            "pathspec 'file3.txt' did not match any file(s) known to git"
            in result.stderr
        )
        assert (
            "error: Every path must match at least one tracked file.\n" in result.stderr
        )
        assert self._status(repo) == ["?? file3.txt"]
        assert repo.read("file3.txt") == "New content"

    def test_reject_unmerged_file(self, repo, bin):
        """Test that a file with merge conflicts is reported before the prompt."""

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
        result = repo.run(bin, "file1.txt", input="y\n")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Cannot discard the changes to files with merge conflicts.\n"
            "Resolve the conflicts first, or run 'git merge --abort' to abort the merge.\n"
        )
        assert self._status(repo) == ["UU file1.txt"]

    def test_reject_locked_index(self, repo, bin):
        """Test that Git's failure to update the working tree is reported."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        repo.write(".git/index.lock", "")

        # Act.
        result = repo.run(bin, "file1.txt", input="y\n")

        # Assert.
        assert result.returncode == 1
        assert result.stderr.endswith("error: Failed to discard the working changes.\n")
        repo.remove(".git/index.lock")
        assert repo.read("file1.txt") == "Changed 1"

    def test_reject_outside_repository(self, repo, bin, tmp_path):
        """Test that the command fails outside a Git repository."""

        # Arrange.
        outside = str(tmp_path)
        env = {**os.environ, "GIT_CEILING_DIRECTORIES": os.path.dirname(outside)}

        # Act.
        result = repo.run(bin, "file1.txt", cwd=outside, env=env)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == "error: Not inside a Git repository.\n"

    def test_reject_outside_working_tree(self, repo, bin, tmp_path):
        """Test that the command fails in a bare repository and in a .git directory."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        bare = str(tmp_path / "bare")
        repo.git.init("--quiet", "--bare", bare)

        for cwd in (bare, repo.path(".git")):
            # Act.
            result = repo.run(bin, "file1.txt", cwd=cwd, input="y\n")

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                "error: Not inside a Git working tree.\n"
                "Run 'git discard' from inside a working tree, "
                "not a bare repository or a .git directory.\n"
            )

        assert repo.read("file1.txt") == "Changed 1"

    # Argument validation.

    def test_reject_missing_path(self, repo, bin):
        """Test that a path is required, and nothing is discarded without one."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")

        for args in ([], ["--no-color"]):
            # Act.
            result = repo.run(bin, *args, input="y\n")

            # Assert.
            assert result.returncode == 1
            assert result.stdout == ""
            assert result.stderr == (
                "error: At least one path is required.\n"
                "Try 'git discard --help' for more information.\n"
            )

        assert repo.read("file1.txt") == "Changed 1"

    def test_reject_empty_path(self, repo, bin):
        """Test that an empty path is rejected, in any position."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")

        for args in ([""], ["file1.txt", ""], ["", "file1.txt"]):
            # Act.
            result = repo.run(bin, *args, input="y\n")

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                "error: Path cannot be empty.\nTry 'git discard --help' for more information.\n"
            )

        assert repo.read("file1.txt") == "Changed 1"

    def test_reject_unknown_option(self, repo, bin):
        """Test that unknown options are rejected, in any position."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")

        for option, args in (
            ("--bogus", ["--bogus"]),
            ("--bogus", ["file1.txt", "--bogus"]),
            ("-f", ["-f", "file1.txt"]),
            ("--", ["--", "file1.txt"]),
        ):
            # Act.
            result = repo.run(bin, *args, input="y\n")

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                f"error: Unknown option '{option}'.\n"
                "Try 'git discard --help' for more information.\n"
            )

        assert repo.read("file1.txt") == "Changed 1"

    def test_first_usage_error_reported(self, repo, bin):
        """Test that only the first usage error is reported."""

        # Act.
        result = repo.run(bin, "a", "--bogus", "")

        # Assert.
        assert result.returncode == 1
        assert "error: Unknown option '--bogus'." in result.stderr
        assert "empty" not in result.stderr

    def test_help(self, repo, bin):
        """Test that --help prints usage instructions."""

        for flag in ("--help", "-h"):
            # Act.
            result = repo.run(bin, flag)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git discard <path>... [--no-color]" in result.stdout
            assert "--no-color  Disable colored output." in result.stdout

    def test_help_beats_usage_errors(self, repo, bin):
        """Test that --help beats usage errors, in any position."""

        for args in (["--bogus", "--help"], ["-h", "--bogus"], ["", "-h"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git discard" in result.stdout

    def test_help_discards_nothing(self, repo, bin):
        """Test that --help does not discard anything."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")

        # Act.
        result = repo.run(bin, "file1.txt", "--help", input="y\n")

        # Assert.
        assert result.returncode == 0
        assert repo.read("file1.txt") == "Changed 1"

    # Color.

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR enables color when output is not a TTY."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "file1.txt", input="y\n", env=env)

        # Assert.
        assert result.returncode == 0
        assert "\033[" in result.stdout
        assert "\033[" in result.stderr

    def test_no_color_flag(self, repo, bin):
        """Test that --no-color disables color, even when FORCE_COLOR is set."""

        # Arrange.
        self._initial_commit(repo)
        repo.write("file1.txt", "Changed 1")
        repo.write("file2.txt", "Changed 2")
        env = {**os.environ, "FORCE_COLOR": "1"}

        for path, args in (
            ("file1.txt", ["file1.txt", "--no-color"]),
            ("file2.txt", ["--no-color", "file2.txt"]),
        ):
            # Act.
            result = repo.run(bin, *args, input="y\n", env=env)

            # Assert.
            assert result.returncode == 0
            assert result.stdout == (
                self._prompt_output([path], "1 file")
                + "success: Discarded the working changes to 1 file.\n"
            )
            assert result.stderr == self._prompt_stderr("1 file")

        assert self._status(repo) == []

    def test_no_color_flag_on_error(self, repo, bin):
        """Test that --no-color applies to errors, including one from an earlier option."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in (["--bogus", "--no-color"], ["nope.txt", "--no-color"]):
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
