"""
Test suite for git-author command.
"""

import os

import pytest


class TestGitAuthor:
    """Test cases for git-author command."""

    def test_with_name_and_email_flags(self, repo, bin):
        """Test changing author with --name and --email flags."""

        # Default contributor name.
        repo.git.config("--local", "user.name", "John Doe")
        repo.git.config("--local", "user.email", "john.doe@example.com")

        # Create an initial commit.
        repo.write("test.txt", "Initial content")
        repo.git.add("test.txt")
        repo.git.commit("-m", "initial commit")

        # Get commit hash before amend.
        commit_before_amend = repo.git.rev_parse("HEAD")

        # Run 'git-author' inside the test repository. Use command-line flags
        # to change the author of the last commit.
        result = repo.run(bin, "--name", "Jane Smith", "--email", "jane@example.com")

        # Get commit hash after the amend.
        commit_after_amend = repo.git.rev_parse("HEAD")

        # Verify success exit code.
        assert result.returncode == 0

        # The command returns the new commit hash.
        # It should differ from the original hash – it's a new commit object.
        assert "New commit hash is" in result.stdout
        assert commit_after_amend in result.stdout
        assert commit_after_amend != commit_before_amend

        # Verify the author was changed.
        author = repo.git.log("-1", "--pretty=format:%an <%ae>").strip()
        assert author == "Jane Smith <jane@example.com>"

    def test_with_only_name_flag_prompts_for_email(self, repo, bin):
        """Test that providing only --name prompts for email."""

        # Default contributor name.
        repo.git.config("--local", "user.name", "John Doe")
        repo.git.config("--local", "user.email", "john.doe@example.com")

        # Create an initial commit.
        repo.write("test.txt", "Initial content")
        repo.git.add("test.txt")
        repo.git.commit("-m", "initial commit")

        # Run 'git-author' inside the test repository.
        # Provide only --name flag and supply email via stdin.
        result = repo.run(bin, "--name", "Jane Smith", input="jane@example.com\n")

        # Verify success exit code.
        assert result.returncode == 0

        # Verify the author was changed.
        author = repo.git.log("-1", "--pretty=format:%an <%ae>").strip()
        assert author == "Jane Smith <jane@example.com>"

    def test_with_only_email_flag_prompts_for_name(self, repo, bin):
        """Test that providing only --email prompts for name."""

        # Default contributor name.
        repo.git.config("--local", "user.name", "John Doe")
        repo.git.config("--local", "user.email", "john.doe@example.com")

        # Create an initial commit.
        repo.write("test.txt", "Initial content")
        repo.git.add("test.txt")
        repo.git.commit("-m", "initial commit")

        # Run 'git-author' inside the test repository.
        # Provide only --email flag and supply name via stdin.
        result = repo.run(bin, "--email", "jane@example.com", input="Jane Smith\n")

        # Verify success exit code.
        assert result.returncode == 0

        # Verify the author was changed.
        author = repo.git.log("-1", "--pretty=format:%an <%ae>").strip()
        assert author == "Jane Smith <jane@example.com>"

    def test_with_no_flags_prompts_for_both(self, repo, bin):
        """Test that providing no flags prompts for both name and email."""

        # Default contributor name.
        repo.git.config("--local", "user.name", "John Doe")
        repo.git.config("--local", "user.email", "john.doe@example.com")

        # Create an initial commit.
        repo.write("test.txt", "Initial content")
        repo.git.add("test.txt")
        repo.git.commit("-m", "initial commit")

        # Run 'git-author' inside the test repository.
        # Provide no flags and supply both name and email via stdin.
        result = repo.run(bin, input="Jane Smith\njane@example.com\n")

        # Verify success exit code.
        assert result.returncode == 0

        # Verify the author was changed.
        author = repo.git.log("-1", "--pretty=format:%an <%ae>").strip()
        assert author == "Jane Smith <jane@example.com>"

    def test_rejects_empty_name_from_prompt(self, repo, bin):
        """Test that empty name from prompt is rejected."""

        # Create an initial commit.
        repo.write("test.txt", "Initial content")
        repo.git.add("test.txt")
        repo.git.commit("-m", "initial commit")

        # Run 'git-author' inside the test repository.
        # Provide empty name via stdin.
        result = repo.run(bin, input="\n")

        # Verify error exit code.
        assert result.returncode == 1

        # Verify error message.
        assert "Name is required." in result.stderr

    def test_rejects_empty_email_from_prompt(self, repo, bin):
        """Test that empty email from prompt is rejected."""

        # Create an initial commit.
        repo.write("test.txt", "Initial content")
        repo.git.add("test.txt")
        repo.git.commit("-m", "initial commit")

        # Run 'git-author' inside the test repository.
        # Provide name but empty email via stdin.
        result = repo.run(bin, input="Jane Smith\n\n")

        # Verify error exit code.
        assert result.returncode == 1

        # Verify error message.
        assert "Email is required." in result.stderr

    def test_modifying_earlier_commit_with_flags(self, repo, bin):
        """Test changing author of an earlier commit using flags."""

        # Create multiple commits.
        repo.write("file1.txt", "Content 1")
        repo.git.add("file1.txt")
        repo.git.commit("-m", "first commit")

        repo.write("file2.txt", "Content 2")
        repo.git.add("file2.txt")
        repo.git.commit("-m", "second commit")

        repo.write("file3.txt", "Content 3")
        repo.git.add("file3.txt")
        repo.git.commit("-m", "third commit")

        # Get the hash of the first commit (HEAD~2).
        first_commit_before = repo.git.rev_parse("HEAD~2")

        # Run 'git-author' inside the test repository.
        # Change the author of the first commit.
        result = repo.run(
            bin,
            "HEAD~2",
            "--name",
            "Jane Smith",
            "--email",
            "jane@example.com",
        )

        # Verify success exit code.
        assert result.returncode == 0

        # Verify output contains new commit hash.
        assert "New commit hash is" in result.stdout

        # Get the hash of the first commit after the change.
        first_commit_after = repo.git.rev_parse("HEAD~2")

        # The commit hash should have changed.
        assert first_commit_after != first_commit_before
        assert first_commit_after in result.stdout

        # Verify the author was changed on the first commit.
        author = repo.git.log("HEAD~2", "-1", "--pretty=format:%an <%ae>").strip()
        assert author == "Jane Smith <jane@example.com>"

        # Verify all three commits still exist.
        log_count = len(repo.git.log("--oneline").strip().split("\n"))
        assert log_count == 3

    def test_modifying_earlier_commit_with_prompts(self, repo, bin):
        """Test changing author of an earlier commit using prompts."""

        # Create multiple commits.
        repo.write("file1.txt", "Content 1")
        repo.git.add("file1.txt")
        repo.git.commit("-m", "first commit")

        repo.write("file2.txt", "Content 2")
        repo.git.add("file2.txt")
        repo.git.commit("-m", "second commit")

        # Run 'git-author' inside the test repository.
        # Change the author of the first commit via prompts.
        result = repo.run(bin, "HEAD~1", input="Jane Smith\njane@example.com\n")

        # Verify success exit code.
        assert result.returncode == 0

        # Verify the author was changed.
        author = repo.git.log("HEAD~1", "-1", "--pretty=format:%an <%ae>").strip()
        assert author == "Jane Smith <jane@example.com>"

    def test_modifying_earlier_commit_by_sha(self, repo, bin):
        """Test changing author using a commit SHA instead of relative ref."""

        # Create multiple commits.
        repo.write("file1.txt", "Content 1")
        repo.git.add("file1.txt")
        repo.git.commit("-m", "first commit")
        first_commit_sha = repo.git.rev_parse("HEAD")

        repo.write("file2.txt", "Content 2")
        repo.git.add("file2.txt")
        repo.git.commit("-m", "second commit")

        # Run 'git-author' inside the test repository.
        # Change the author of a specific commit using its SHA.
        result = repo.run(
            bin,
            first_commit_sha,
            "--name",
            "Jane Smith",
            "--email",
            "jane@example.com",
        )

        # Verify success exit code.
        assert result.returncode == 0

        # Verify the author was changed.
        author = repo.git.log("HEAD~1", "-1", "--pretty=format:%an <%ae>").strip()
        assert author == "Jane Smith <jane@example.com>"

    def test_rejects_name_without_value(self, repo, bin):
        """Test that --name flag requires a value."""

        # Create an initial commit.
        repo.write("test.txt", "Content")
        repo.git.add("test.txt")
        repo.git.commit("-m", "initial commit")

        # Run 'git-author' inside the test repository.
        # Provide only --name flag but with no value.
        result = repo.run(bin, "--name")

        # Verify error exit code.
        assert result.returncode == 1

        # Verify error message.
        assert "--name requires a value." in result.stderr

    def test_rejects_email_without_value(self, repo, bin):
        """Test that --email flag requires a value."""

        # Create an initial commit.
        repo.write("test.txt", "Content")
        repo.git.add("test.txt")
        repo.git.commit("-m", "initial commit")

        # Run 'git-author' inside the test repository.
        # Provide only --email flag but with no value.
        result = repo.run(bin, "--email")

        # Verify error exit code.
        assert result.returncode == 1

        # Verify error message.
        assert "--email requires a value." in result.stderr

    def test_rejects_unknown_option(self, repo, bin):
        """Test that unknown options are rejected."""

        # Create an initial commit.
        repo.write("test.txt", "Content")
        repo.git.add("test.txt")
        repo.git.commit("-m", "initial commit")

        # Run 'git-author' inside the test repository.
        # Call the script with an unsupported option.
        result = repo.run(bin, "--unknown")

        # Verify error exit code.
        assert result.returncode == 1

        # Verify error message.
        assert "Unknown option '--unknown'." in result.stderr

    def test_rejects_multiple_ref_arguments(self, repo, bin):
        """Test that multiple positional arguments are rejected."""

        # Create an initial commit.
        repo.write("test.txt", "Content")
        repo.git.add("test.txt")
        repo.git.commit("-m", "initial commit")

        # Run 'git-author' inside the test repository.
        # Call the script with multiple positional arguments.
        result = repo.run(bin, "HEAD", "HEAD~1")

        # Verify error exit code.
        assert result.returncode == 1

        # Verify error message.
        assert "Unexpected option" in result.stderr

    def test_no_color_flag(self, repo, bin):
        """Test that --no-color disables color, even when FORCE_COLOR is set."""

        env = {**os.environ, "FORCE_COLOR": "1"}
        result = repo.run(bin, "--no-color", "--unknown", env=env)

        # Verify the error message is printed without ANSI codes.
        assert result.returncode == 1
        assert "error: Unknown option '--unknown'." in result.stderr
        assert "\033[" not in result.stderr

    def test_no_color_flag_after_usage_error(self, repo, bin):
        """Test that --no-color applies to an error from an earlier option."""

        env = {**os.environ, "FORCE_COLOR": "1"}
        result = repo.run(bin, "--unknown", "--no-color", env=env)

        assert result.returncode == 1
        assert "error: Unknown option '--unknown'." in result.stderr
        assert "\033[" not in result.stderr

    def test_no_color_flag_after_missing_value(self, repo, bin):
        """Test that --no-color is still applied after a flag missing its value."""

        env = {**os.environ, "FORCE_COLOR": "1"}
        result = repo.run(bin, "--name", "--no-color", env=env)

        assert result.returncode == 1
        assert "error: --name requires a value." in result.stderr
        assert "\033[" not in result.stderr

    @pytest.mark.parametrize("option", ["--name", "--email"])
    def test_rejects_repeated_option(self, repo, bin, option):
        """Test that giving --name or --email twice is an error."""

        repo.write("test.txt", "Content")
        repo.git.add("test.txt")
        repo.git.commit("-m", "initial commit")

        result = repo.run(bin, option, "a", option, "b")

        # Verify the error, and that the author was not changed.
        assert result.returncode == 1
        assert f"{option} can only be given once." in result.stderr
        assert repo.git.log("-1", "--pretty=format:%an") == "John Doe"

    def test_no_color_flag_is_not_an_option_value(self, repo, bin):
        """Test that --no-color is not taken as the value of --name."""

        result = repo.run(bin, "--name", "--no-color")

        assert result.returncode == 1
        assert "--name requires a value." in result.stderr

    def test_no_color_flag_with_other_options(self, repo, bin):
        """Test that --no-color can be combined with the other options."""

        repo.write("file1.txt", "Content")
        repo.git.add("file1.txt")
        repo.git.commit("-m", "initial commit")

        result = repo.run(
            bin, "--name", "Jane Smith", "--no-color", "--email", "jane@example.com"
        )

        # Verify the author was changed.
        assert result.returncode == 0
        author = repo.git.log("-1", "--pretty=format:%an <%ae>").strip()
        assert author == "Jane Smith <jane@example.com>"
