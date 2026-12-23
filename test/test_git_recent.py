"""Integration tests for git-recent."""

from log_cases import HeadLogCases, commit_file


class TestGitRecent(HeadLogCases):
    """Check the limited graph reachable from HEAD."""

    def test_limit(self, repo, bin):
        """Show only the 25 most recent commits, newest first."""
        for number in range(27):
            repo.git.commit("--allow-empty", "-m", f"entry {number}")

        result = repo.run(bin)

        assert result.returncode == 0
        assert result.stderr == ""
        lines = result.stdout.splitlines()
        assert [line.split()[3] for line in lines] == [str(n) for n in range(26, 1, -1)]
        assert "HEAD -> main" in lines[0]

    def test_short_history(self, repo, bin):
        """Show the first commit in a one-commit history."""
        first = commit_file(repo)

        result = repo.run(bin)

        assert result.returncode == 0
        assert result.stdout.startswith(f"* {first}  first entry")
        assert "John Doe" in result.stdout
