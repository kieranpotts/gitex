"""Integration tests for git-graph."""

from log_cases import LogCases, commit_file


class TestGitGraph(LogCases):
    """Check the compact graph across refs."""

    def test_all_refs(self, repo, bin):
        """Include unmerged branches, tags, and remote-tracking refs."""
        first = commit_file(repo)
        repo.git.tag("v1")
        repo.git.checkout("-b", "topic")
        repo.git.commit("--allow-empty", "-m", "side change")
        repo.git.update_ref("refs/remotes/origin/topic", "HEAD")
        repo.git.checkout("main")
        repo.git.commit("--allow-empty", "-m", "main change")

        result = repo.run(bin)

        assert result.returncode == 0
        assert result.stderr == ""
        assert (
            result.stdout
            == repo.git.log("--graph", "--oneline", "--decorate", "--all", "--no-color")
            + "\n"
        )
        assert f"{first} (tag: v1) first entry" in result.stdout
        assert "origin/topic" in result.stdout
        assert "side change" in result.stdout
        assert "main change" in result.stdout

    def test_no_refs(self, repo, bin):
        """Succeed without printing anything in an empty repository."""
        result = repo.run(bin)

        assert result.returncode == 0
        assert result.stdout == result.stderr == ""
