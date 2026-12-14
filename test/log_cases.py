"""Shared integration checks for the GitEx log commands."""

import os

import pytest


def commit_file(repo, filename="notes", content="hello\n", subject="first entry"):
    """Commit a file and return the abbreviated commit ID."""
    repo.write(filename, content)
    repo.git.add("--", filename)
    repo.git.commit("-m", subject)
    return repo.git.rev_parse("--short", "HEAD")


class LogCases:
    """Exercise the common log interface through each executable."""

    args = ()

    def prepare_output(self, repo):
        """Create a commit with visible output."""
        commit_file(repo)

    @pytest.mark.parametrize(
        "args", [("--unknown", "--no-color"), ("--no-color", "--unknown")]
    )
    def test_unknown_option(self, repo, bin, args):
        """Reject unknown options before acting, respecting color in either order."""
        result = repo.run(bin, *args, env={**os.environ, "FORCE_COLOR": "1"})

        assert result.returncode == 1
        assert result.stdout == ""
        assert "--unknown" in result.stderr
        assert "\033[" not in result.stderr

    def test_outside_repository(self, repo, bin, tmp_path):
        """Reject a directory outside Git before prompting or reading refs."""
        result = repo.run(bin, cwd=tmp_path)

        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == "error: Not inside a Git repository.\n"

    def test_output_color(self, repo, bin):
        """Apply GitEx color settings even when Git is configured differently."""
        self.prepare_output(repo)
        env = {**os.environ, "FORCE_COLOR": "1"}
        repo.git.config("--local", "color.ui", "never")
        repo.git.config("--local", "color.diff", "never")

        colored = repo.run(bin, *self.args, env=env)
        assert colored.returncode == 0
        assert "\033[" in colored.stdout

        repo.git.config("--local", "color.ui", "always")
        repo.git.config("--local", "color.diff", "always")
        plain = repo.run(bin, "--no-color", *self.args, "--no-color", env=env)
        assert plain.returncode == 0
        assert plain.stdout
        assert "\033[" not in plain.stdout
        assert plain.stderr == ""

        for name in ("NO_COLOR", "GITEX_NO_COLOR"):
            result = repo.run(bin, *self.args, env={**env, name: ""})
            assert result.returncode == 0
            assert "\033[" not in result.stdout


class HeadLogCases(LogCases):
    """Check commands that require a commit on the current branch."""

    def test_unborn_branch(self, repo, bin):
        """Report a missing HEAD before trying to display a log."""
        result = repo.run(bin)

        assert result.returncode == 1
        assert result.stdout == ""
        assert "no commits" in result.stderr
