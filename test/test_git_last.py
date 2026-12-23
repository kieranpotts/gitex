"""Integration tests for git-last."""

from log_cases import HeadLogCases, commit_file


class TestGitLast(HeadLogCases):
    """Check the latest commit and its statistics."""

    def test_last_commit(self, repo, bin):
        """Show the full message and file statistics for HEAD. Exclude staged changes."""
        commit_file(repo)
        commit_file(repo, "latest", subject="second entry\n\nMore details.")
        repo.write("notes", "unfinished")
        repo.git.add("notes")

        result = repo.run(bin)

        assert result.returncode == 0
        assert result.stderr == ""
        assert repo.git.rev_parse("HEAD") in result.stdout
        assert "John Doe" in result.stdout
        assert "second entry" in result.stdout
        assert "More details." in result.stdout
        assert "latest | 1 +" in result.stdout
        assert "first entry" not in result.stdout
        assert "notes" not in result.stdout

    def test_root(self, repo, bin):
        """Include statistics for the first commit."""
        commit_file(repo)

        result = repo.run(bin)

        assert result.returncode == 0
        assert "1 file changed, 1 insertion(+)" in result.stdout

    def test_merge(self, repo, bin):
        """Compare a merge with its first parent."""
        commit_file(repo)
        repo.git.checkout("-b", "topic")
        commit_file(repo, "feature")
        repo.git.checkout("main")
        repo.git.merge("--no-ff", "-m", "combine", "topic")

        result = repo.run(bin)

        assert result.returncode == 0
        assert "combine" in result.stdout
        assert "feature | 1 +" in result.stdout
