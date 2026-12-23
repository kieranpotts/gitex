"""Integration tests for git-fetched."""

from helper import TestRepo
from log_cases import LogCases, commit_file


class TestGitFetched(LogCases):
    """Check incoming commits from every tip recorded by the latest fetch."""

    def prepare_output(self, repo):
        """Fetch two related branches into a repository without a local commit."""
        remote = TestRepo()
        remote.git.config("--local", "user.name", "Remote Author")
        remote.git.config("--local", "user.email", "remote@example.com")
        commit_file(remote, subject="shared root")
        remote.git.checkout("-b", "topic")
        remote.git.commit("--allow-empty", "-m", "topic only")
        remote.git.checkout("main")
        remote.git.commit("--allow-empty", "-m", "main only")
        repo.git.remote("add", "origin", remote.dir())
        repo.git.fetch("origin")

    def test_all_tips(self, repo, bin):
        """Include non-merge candidates and exclude local and common history."""
        self.prepare_output(repo)
        repo.git.checkout("-B", "main", "origin/main^")
        repo.git.commit("--allow-empty", "-m", "local only")
        repo.git.fetch("origin")
        head = repo.git.rev_parse("HEAD")

        result = repo.run(bin)

        assert result.returncode == 0
        assert result.stderr == ""
        assert "main only" in result.stdout
        assert "topic only" in result.stdout
        assert "local only" not in result.stdout
        assert "shared root" not in result.stdout
        assert repo.git.rev_parse("HEAD") == head

    def test_unborn_branch(self, repo, bin):
        """List all incoming history once when HEAD has no commits."""
        self.prepare_output(repo)

        result = repo.run(bin)

        assert result.returncode == 0
        assert result.stdout.count("shared root") == 1
        assert "main only" in result.stdout
        assert "topic only" in result.stdout

    def test_latest_fetch_only(self, repo, bin):
        """Ignore older remote-tracking refs and work with detached HEAD."""
        self.prepare_output(repo)
        repo.git.checkout("--detach", "origin/main")
        repo.git.fetch("origin", "main")

        result = repo.run(bin)

        assert result.returncode == 0
        assert result.stdout == result.stderr == ""

    def test_missing_fetch(self, repo, bin):
        """Explain how to populate FETCH_HEAD."""
        commit_file(repo)

        result = repo.run(bin)

        assert result.returncode == 1
        assert result.stdout == ""
        assert "FETCH_HEAD" in result.stderr
        assert "git fetch" in result.stderr
