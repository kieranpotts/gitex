"""Integration tests for git-history."""

from log_cases import HeadLogCases, commit_file


class TestGitHistory(HeadLogCases):
    """Check the full graph reachable from HEAD."""

    def test_history(self, repo, bin):
        """Show the full history with author, age, subject, hash, and refs."""
        first = commit_file(repo)
        repo.git.tag("v1")
        for number in range(25):
            repo.git.commit("--allow-empty", "-m", f"entry {number}")

        result = repo.run(bin)

        assert result.returncode == 0
        assert result.stderr == ""
        lines = result.stdout.splitlines()
        assert len(lines) == 26
        assert "entry 24" in lines[0]
        assert "HEAD -> main" in lines[0]
        assert lines[-1].startswith(f"* {first}  first entry")
        assert "ago" in lines[-1]
        assert "John Doe" in lines[-1]
        assert "tag: v1" in lines[-1]

    def test_detached_head(self, repo, bin):
        """Exclude later commits when HEAD is detached at an earlier commit."""
        commit_file(repo)
        repo.git.commit("--allow-empty", "-m", "later")
        repo.git.checkout("--detach", "HEAD^")

        result = repo.run(bin)

        assert result.returncode == 0
        assert "first entry" in result.stdout
        assert "later" not in result.stdout
