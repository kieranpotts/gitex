"""
Test suite for the git-staged command.
"""

import os
import tempfile

ESC = "\033["


class TestGitStaged:
    """Test cases for the git-staged command."""

    def _commit(self, repo, filename, content=None):
        """Commit a new or changed file on the checked-out branch."""

        repo.write(filename, content or f"Content of {filename}\n")
        repo.git.add(filename)
        repo.git.commit("-m", f"change {filename}")

    def _stage(self, repo, filename, content):
        """Write a file and stage it."""

        repo.write(filename, content)
        repo.git.add(filename)

    # The listed files.

    def test_clean_working_tree(self, repo, bin):
        """Test that nothing is listed when there are no changes."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == ""
        assert result.stderr == ""

    def test_staged_change(self, repo, bin):
        """Test that a file with a staged change is listed, with a summary."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._stage(repo, "file1.txt", "Staged change\n")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            " file1.txt | 2 +-\n 1 file changed, 1 insertion(+), 1 deletion(-)\n"
        )
        assert result.stderr == ""

    def test_staged_changes(self, repo, bin):
        """Test that added, deleted, and modified files are all listed."""

        # Arrange.
        self._commit(repo, "deleted.txt")
        self._commit(repo, "modified.txt")
        repo.git.rm("--quiet", "deleted.txt")
        self._stage(repo, "modified.txt", "Staged change\nSecond line\n")
        self._stage(repo, "added.txt", "New file\n")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            " added.txt    | 1 +\n"
            " deleted.txt  | 1 -\n"
            " modified.txt | 3 ++-\n"
            " 3 files changed, 3 insertions(+), 2 deletions(-)\n"
        )

    def test_renamed_file(self, repo, bin):
        """Test that a staged rename is listed as a rename."""

        # Arrange.
        self._commit(repo, "old.txt")
        repo.git.mv("old.txt", "new.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            " old.txt => new.txt | 0\n 1 file changed, 0 insertions(+), 0 deletions(-)\n"
        )

    def test_unstaged_changes_not_listed(self, repo, bin):
        """Test that unstaged and intent-to-add files are not listed."""

        # Arrange.
        self._commit(repo, "deleted.txt")
        self._commit(repo, "modified.txt")
        repo.remove("deleted.txt")
        repo.write("modified.txt", "Unstaged change\n")
        repo.write("intended.txt", "Intended file\n")
        repo.git.add("--intent-to-add", "intended.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == ""

    def test_partly_staged_change(self, repo, bin):
        """Check that the line counts exclude edits made after staging the file."""

        # Arrange.
        self._commit(repo, "file1.txt", "One\nTwo\n")
        self._stage(repo, "file1.txt", "Staged\nTwo\n")
        repo.write("file1.txt", "Staged\nTwo\nUnstaged\n")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            " file1.txt | 2 +-\n 1 file changed, 1 insertion(+), 1 deletion(-)\n"
        )

    def test_untracked_and_ignored_files_not_listed(self, repo, bin):
        """Test that untracked and ignored files are not listed."""

        # Arrange.
        self._commit(repo, ".gitignore", "*.log\n")
        repo.write("untracked.txt", "Untracked file\n")
        repo.write("debug.log", "Ignored file\n")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == ""

    def test_unborn_branch(self, repo, bin):
        """Test that staged files are listed as new in a repository with no commits."""

        # Arrange.
        self._stage(repo, "file1.txt", "Staged content\n")
        self._stage(repo, "file2.txt", "Staged content\nSecond line\n")
        repo.write("file1.txt", "Unstaged content\n")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            " file1.txt | 1 +\n file2.txt | 2 ++\n 2 files changed, 3 insertions(+)\n"
        )
        assert result.stderr == ""

    def test_unborn_branch_with_nothing_staged(self, repo, bin):
        """Test that nothing is listed in a repository with no commits or staged files."""

        # Arrange.
        repo.write("untracked.txt", "Untracked file\n")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == ""
        assert result.stderr == ""

    def test_run_from_subdirectory(self, repo, bin):
        """Test that the whole working tree is listed from a subdirectory."""

        # Arrange.
        self._commit(repo, "file1.txt")
        subdir = repo.mkdir("subdir")
        self._commit(repo, "subdir/file2.txt")
        self._stage(repo, "file1.txt", "Staged change\n")
        self._stage(repo, "subdir/file2.txt", "Staged change\n")

        # Act.
        result = repo.run(bin, cwd=subdir)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            " file1.txt        | 2 +-\n"
            " subdir/file2.txt | 2 +-\n"
            " 2 files changed, 2 insertions(+), 2 deletions(-)\n"
        )

    # Errors.

    def test_reject_outside_repository(self, repo, bin):
        """Test that the command fails outside a Git repository."""

        # Arrange.
        outside = tempfile.mkdtemp()
        env = {**os.environ, "GIT_CEILING_DIRECTORIES": os.path.dirname(outside)}

        # Act.
        result = repo.run(bin, cwd=outside, env=env)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == "error: Not inside a Git repository.\n"

    def test_reject_bare_repository(self, repo, bin):
        """Test that the command fails in a bare repository."""

        # Arrange.
        bare = os.path.join(tempfile.mkdtemp(), "origin.git")
        repo.git.init("--bare", bare)

        # Act.
        result = repo.run(bin, cwd=bare)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Not inside a Git working tree.\n"
            "Run 'git staged' from inside a working tree, not a bare repository"
            " or a .git directory.\n"
        )

    def test_reject_git_directory(self, repo, bin):
        """Test that the command fails inside the .git directory."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin, cwd=repo.path(".git"))

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert "error: Not inside a Git working tree." in result.stderr

    # Argument validation.

    def test_reject_single_argument(self, repo, bin):
        """Test that an argument is rejected, without listing the files."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._stage(repo, "file1.txt", "Staged change\n")

        # Act.
        result = repo.run(bin, "--stat")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Unexpected argument '--stat'.\n"
            "git-staged accepts no arguments other than --no-color.\n"
        )

    def test_reject_multiple_arguments(self, repo, bin):
        """Test that only the first of multiple arguments is reported."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin, "arg1", "arg2")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Unexpected argument 'arg1'.\n"
            "git-staged accepts no arguments other than --no-color.\n"
        )

    def test_reject_argument_outside_repository(self, repo, bin):
        """Test that an argument is rejected before the repository is checked."""

        # Arrange.
        outside = tempfile.mkdtemp()
        env = {**os.environ, "GIT_CEILING_DIRECTORIES": os.path.dirname(outside)}

        # Act.
        result = repo.run(bin, "bogus", cwd=outside, env=env)

        # Assert.
        assert result.returncode == 1
        assert "error: Unexpected argument 'bogus'." in result.stderr
        assert "Not inside a Git repository." not in result.stderr

    # Color.

    def test_no_color_when_piped(self, repo, bin):
        """Test that piped output is not colored, whatever the Git configuration."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._stage(repo, "file1.txt", "Staged change\n")
        repo.git.config("--local", "color.ui", "always")
        repo.git.config("--local", "color.diff", "always")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert ESC not in result.stdout
        assert " file1.txt | 2 +-\n" in result.stdout

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR colors the output, whatever the Git configuration."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._stage(repo, "file1.txt", "Staged change\n")
        repo.git.config("--local", "color.ui", "never")
        repo.git.config("--local", "color.diff", "never")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert ESC in result.stdout
        assert "file1.txt" in result.stdout

    def test_force_color_colors_error(self, repo, bin):
        """Test that FORCE_COLOR colors the error, even without a TTY."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, cwd=repo.path(".git"), env=env)

        # Assert.
        assert result.returncode == 1
        assert ESC in result.stderr

    def test_no_color_flag(self, repo, bin):
        """Test that --no-color disables color, even when FORCE_COLOR is set."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._stage(repo, "file1.txt", "Staged change\n")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "--no-color", env=env)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            " file1.txt | 2 +-\n 1 file changed, 1 insertion(+), 1 deletion(-)\n"
        )
        assert result.stderr == ""

    def test_no_color_flag_on_error(self, repo, bin):
        """Test that --no-color disables color in the error messages."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "--no-color", cwd=repo.path(".git"), env=env)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: Not inside a Git working tree.\n"
            "Run 'git staged' from inside a working tree, not a bare repository"
            " or a .git directory.\n"
        )

    def test_repeated_no_color_flag(self, repo, bin):
        """Test that --no-color may be given more than once."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._stage(repo, "file1.txt", "Staged change\n")

        # Act.
        result = repo.run(bin, "--no-color", "--no-color")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            " file1.txt | 2 +-\n 1 file changed, 1 insertion(+), 1 deletion(-)\n"
        )

    def test_no_color_variables(self, repo, bin):
        """Test that NO_COLOR and GITEX_NO_COLOR disable color, even with FORCE_COLOR."""

        # Arrange.
        self._commit(repo, "file1.txt")
        self._stage(repo, "file1.txt", "Staged change\n")

        for name in ("NO_COLOR", "GITEX_NO_COLOR"):
            env = {**os.environ, "FORCE_COLOR": "1", name: "1"}

            # Act.
            result = repo.run(bin, env=env)

            # Assert.
            assert result.returncode == 0
            assert result.stdout == (
                " file1.txt | 2 +-\n 1 file changed, 1 insertion(+), 1 deletion(-)\n"
            )

    def test_no_color_flag_with_unexpected_argument(self, repo, bin):
        """Test that --no-color applies to the error from any argument, in any position."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in (["--no-color", "bogus"], ["bogus", "--no-color"]):
            # Act.
            result = repo.run(bin, *args, env=env)

            # Assert.
            assert result.returncode == 1
            assert result.stdout == ""
            assert result.stderr == (
                "error: Unexpected argument 'bogus'.\n"
                "git-staged accepts no arguments other than --no-color.\n"
            )
