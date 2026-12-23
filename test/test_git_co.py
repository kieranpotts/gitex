"""
Test suite for the git-co command.
"""


class TestGitCo:
    """Test cases for the git-co command."""

    def test_checkout_existing_branch(self, repo, bin):
        """Test checking out an existing branch."""

        # Create initial commit on main.
        repo.write("file1.txt", "Initial content")
        repo.git.add("file1.txt")
        repo.git.commit("-m", "initial commit")

        # Create a branch without leaving main.
        repo.git.branch("feature-branch")
        current_branch = repo.git.rev_parse("--abbrev-ref", "HEAD").strip()
        assert current_branch == "main"

        # Run 'git-co' inside the test repository.
        # Check out the feature branch.
        result = repo.run(bin, "feature-branch")

        # Verify success exit code.
        assert result.returncode == 0

        # Verify we're on the feature branch.
        current_branch = repo.git.rev_parse("--abbrev-ref", "HEAD").strip()
        assert current_branch == "feature-branch"

    def test_checkout_with_create_branch_option(self, repo, bin):
        """Test checking out a new branch with -b option."""

        # Create initial commit.
        repo.write("file1.txt", "Initial content")
        repo.git.add("file1.txt")
        repo.git.commit("-m", "initial commit")

        # Run 'git-co' inside the test repository.
        # Use the '-b' option to create and check out a new branch.
        result = repo.run(bin, "-b", "new-feature")

        # Verify success exit code.
        assert result.returncode == 0

        # Verify we're on the new branch.
        current_branch = repo.git.rev_parse("--abbrev-ref", "HEAD").strip()
        assert current_branch == "new-feature"

    def test_checkout_specific_file(self, repo, bin):
        """Test restoring a path with spaces from HEAD in the index and working tree."""

        # Arrange.
        path = "release notes.txt"
        repo.write(path, "Original content")
        repo.git.add(path)
        repo.git.commit("-m", "initial commit")
        repo.write(path, "Staged content")
        repo.git.add(path)
        repo.write(path, "Unstaged content")

        # Act.
        result = repo.run(bin, "HEAD", "--", path)

        # Assert.
        assert result.returncode == 0
        assert repo.read(path) == "Original content"
        assert repo.git.show(f":{path}") == "Original content"

    def test_checkout_detached_head(self, repo, bin):
        """Test checking out a specific commit (detached HEAD)."""

        # Create initial commit.
        repo.write("file1.txt", "Initial content")
        repo.git.add("file1.txt")
        repo.git.commit("-m", "initial commit")

        # Get the commit hash.
        first_commit_hash = repo.git.rev_parse("HEAD").strip()

        # Create another commit.
        repo.write("file2.txt", "More content")
        repo.git.add("file2.txt")
        repo.git.commit("-m", "second commit")

        # Run 'git-co' inside the test repository.
        # Check out the first commit.
        result = repo.run(bin, first_commit_hash)

        # Verify success exit code.
        assert result.returncode == 0

        # Verify we're in detached HEAD state at the correct commit.
        current_commit = repo.git.rev_parse("HEAD").strip()
        assert current_commit == first_commit_hash
        assert repo.git.rev_parse("--abbrev-ref", "HEAD").strip() == "HEAD"

    def test_checkout_without_arguments(self, repo, bin):
        """Test that git-co without arguments behaves like git checkout."""

        # Create initial commit.
        repo.write("file1.txt", "Initial content")
        repo.git.add("file1.txt")
        repo.git.commit("-m", "initial commit")

        # Run 'git-co' inside the test repository.
        # Don't supply any options.
        result = repo.run(bin)

        assert result.returncode == 0

    def test_checkout_nonexistent_branch(self, repo, bin):
        """Test checking out a non-existent branch fails."""

        # Create initial commit.
        repo.write("file1.txt", "Initial content")
        repo.git.add("file1.txt")
        repo.git.commit("-m", "initial commit")

        # Run 'git-co' inside the test repository.
        # Try to check out a non-existent branch.
        result = repo.run(bin, "nonexistent-branch")

        # Verify error exit code.
        assert result.returncode != 0
