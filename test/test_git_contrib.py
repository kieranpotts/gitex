"""
Test suite for git-contrib command.
"""


class TestGitContrib:
    """Test cases for git-contrib command."""

    def test_single_contributor(self, repo, bin):
        """Test with a single contributor."""

        # Configure contributor.
        repo.git.config("--local", "user.name", "John Doe")
        repo.git.config("--local", "user.email", "john.doe@example.com")

        # Make first commit.
        repo.write("file1.txt", "content 1")
        repo.git.add("file1.txt")
        repo.git.commit("-m", "first commit")

        # Make second commit.
        repo.write("file2.txt", "content 2")
        repo.git.add("file2.txt")
        repo.git.commit("-m", "second commit")

        result = repo.run(bin)

        assert result.returncode == 0

        assert result.stdout.strip() == "2\tJohn Doe <john.doe@example.com>"

    def test_multiple_contributors(self, repo, bin):
        """Test with multiple contributors."""

        # Set first contributor.
        repo.git.config("--local", "user.name", "John Doe")
        repo.git.config("--local", "user.email", "john.doe@example.com")

        # First commit, made by first contributor.
        repo.write("file1.txt", "Content 1")
        repo.git.add("file1.txt")
        repo.git.commit("-m", "first commit")

        # Switch to second contributor.
        repo.git.config("--local", "user.name", "Jane Smith")
        repo.git.config("--local", "user.email", "jane.smith@example.com")

        # Second commit, made by second contributor.
        repo.write("file2.txt", "Content 2")
        repo.git.add("file2.txt")
        repo.git.commit("-m", "second commit")

        # Third commit, made by second contributor.
        repo.write("file3.txt", "Content 3")
        repo.git.add("file3.txt")
        repo.git.commit("-m", "third commit")

        # Switch to third contributor.
        repo.git.config("--local", "user.name", "Bob Johnson")
        repo.git.config("--local", "user.email", "bob@example.com")

        # Fourth commit, made by third contributor.
        repo.write("file4.txt", "Content 4")
        repo.git.add("file4.txt")
        repo.git.commit("-m", "fourth commit")

        # Fifth commit, made by third contributor.
        repo.write("file5.txt", "Content 5")
        repo.git.add("file5.txt")
        repo.git.commit("-m", "fifth commit")

        # Switch back to second contributor.
        repo.git.config("--local", "user.name", "Jane Smith")
        repo.git.config("--local", "user.email", "jane.smith@example.com")

        # Sixth commit, made by second contributor.
        repo.write("file6.txt", "Content 6")
        repo.git.add("file6.txt")
        repo.git.commit("-m", "sixth commit")

        result = repo.run(bin)

        assert result.returncode == 0

        assert [line.strip() for line in result.stdout.splitlines()] == [
            "3\tJane Smith <jane.smith@example.com>",
            "2\tBob Johnson <bob@example.com>",
            "1\tJohn Doe <john.doe@example.com>",
        ]

    def test_output_format(self, repo, bin):
        """Test the output format matches git shortlog expectations."""

        # Configure contributor.
        repo.git.config("--local", "user.name", "John Doe")
        repo.git.config("--local", "user.email", "john.doe@example.com")

        # Create a commit.
        repo.write("test.txt", "content")
        repo.git.add("test.txt")
        repo.git.commit("-m", "test commit")

        result = repo.run(bin)

        assert result.returncode == 0

        assert result.stdout == "     1\tJohn Doe <john.doe@example.com>\n"

    def test_with_no_commits(self, repo, bin):
        """Test with a repository that has no commits."""

        result = repo.run(bin)

        assert result.returncode == 0
        assert result.stdout == ""

    def test_rejects_single_argument(self, repo, bin):
        """Test that the command rejects arguments."""

        result = repo.run(bin, "--help")

        assert result.returncode == 1

        assert (
            "git-contrib accepts no arguments other than --no-color." in result.stderr
        )

    def test_rejects_multiple_arguments(self, repo, bin, monkeypatch):
        """Report the first unexpected argument and honor a later --no-color."""

        monkeypatch.setenv("FORCE_COLOR", "1")
        result = repo.run(bin, "arg1", "arg2", "--no-color")

        assert result.returncode == 1

        assert "Unexpected argument 'arg1'." in result.stderr
        assert "\x1b[" not in result.stderr
        assert (
            "git-contrib accepts no arguments other than --no-color." in result.stderr
        )
