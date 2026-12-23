"""
Test suite for the git-remotes command.
"""

import os
import tempfile

import pytest
from git import Repo as GitRepo


@pytest.fixture(autouse=True)
def isolated_git_config(monkeypatch):
    """
    Keep the developer's own Git configuration, such as `url.<base>.insteadOf`
    rewriting, out of the URLs that the tests list.
    """

    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")


class TestGitRemotes:
    """Test cases for the git-remotes command."""

    def _bare_remote(self):
        """Create a throwaway bare repository, and return its path."""

        remote_dir = tempfile.mkdtemp()
        GitRepo.init(remote_dir, bare=True, initial_branch="main")
        return remote_dir

    def _add_remote(self, repo, name="origin"):
        """Add a throwaway bare repository as a remote, and return its path."""

        remote_dir = self._bare_remote()
        repo.git.remote("add", name, remote_dir)
        return remote_dir

    def _lines(self, result):
        """Split the command's output into lines."""

        return result.stdout.splitlines()

    # Listing remotes.

    def test_single_remote(self, repo, bin):
        """Test that a remote is listed with its URL, on one line."""

        # Arrange.
        remote_dir = self._add_remote(repo)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stderr == ""
        assert result.stdout == f"origin  {remote_dir}\n"

    def test_sorted_and_aligned(self, repo, bin):
        """Test that the remotes are sorted by name, with their URLs lined up."""

        # Arrange.
        upstream_dir = self._add_remote(repo, "upstream")
        origin_dir = self._add_remote(repo, "origin")
        fork_dir = self._add_remote(repo, "a-fork")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._lines(result) == [
            f"a-fork    {fork_dir}",
            f"origin    {origin_dir}",
            f"upstream  {upstream_dir}",
        ]

    def test_separate_push_url(self, repo, bin):
        """Test that a remote with a separate push URL is listed on two lines."""

        # Arrange.
        fetch_dir = self._add_remote(repo)
        push_dir = self._bare_remote()
        repo.git.remote("set-url", "--push", "origin", push_dir)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._lines(result) == [
            f"origin  {fetch_dir} (fetch)",
            f"origin  {push_dir} (push)",
        ]

    def test_multiple_urls(self, repo, bin):
        """Test that a remote with more than one URL is fetched from the first only."""

        # Arrange.
        first_dir = self._add_remote(repo)
        second_dir = self._bare_remote()
        repo.git.remote("set-url", "--add", "origin", second_dir)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._lines(result) == [
            f"origin  {first_dir} (fetch)",
            f"origin  {first_dir} (push)",
            f"origin  {second_dir} (push)",
        ]

    def test_push_url_only(self, repo, bin):
        """Test that a remote with only a push URL is listed with its push URL."""

        # Arrange.
        push_dir = self._bare_remote()
        repo.git.config("--local", "remote.mirror.pushurl", push_dir)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._lines(result) == [f"mirror  {push_dir} (push)"]

    def test_remote_without_url(self, repo, bin):
        """Test that a remote with no URL is listed by its name alone."""

        # Arrange.
        origin_dir = self._add_remote(repo)
        repo.git.config(
            "--local", "remote.empty.fetch", "+refs/heads/*:refs/remotes/empty/*"
        )

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._lines(result) == ["empty", f"origin  {origin_dir}"]

    def test_rewritten_url(self, repo, bin):
        """Test that a URL is shown as rewritten by url.<base>.insteadOf."""

        # Arrange.
        remote_dir = self._bare_remote()
        repo.git.config("--local", f"url.{remote_dir}/.insteadOf", "local:")
        repo.git.remote("add", "origin", "local:project")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == f"origin  {remote_dir}/project\n"

    def test_remotes_are_not_contacted(self, repo, bin):
        """Test that a remote that does not exist is listed without an error."""

        # Arrange.
        missing_dir = os.path.join(tempfile.mkdtemp(), "missing.git")
        repo.git.remote("add", "origin", missing_dir)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stderr == ""
        assert result.stdout == f"origin  {missing_dir}\n"

    def test_no_remotes(self, repo, bin):
        """Test that nothing is listed in a repository with no remotes."""

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == ""
        assert result.stderr == ""

    def test_bare_repository(self, repo, bin):
        """Test that the remotes of a bare repository are listed."""

        # Arrange.
        bare_dir = self._bare_remote()
        remote_dir = self._bare_remote()
        GitRepo(bare_dir).git.remote("add", "origin", remote_dir)

        # Act.
        result = repo.run(bin, cwd=bare_dir)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == f"origin  {remote_dir}\n"

    def test_run_from_subdirectory(self, repo, bin):
        """Test that the remotes are listed from a subdirectory of the repository."""

        # Arrange.
        remote_dir = self._add_remote(repo)
        subdir = repo.mkdir("subdir")

        # Act.
        result = repo.run(bin, cwd=subdir)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == f"origin  {remote_dir}\n"

    # Hiding credentials. The remotes are never contacted, so the hosts in
    # these URLs need not exist.

    @pytest.mark.parametrize(
        ("url", "shown"),
        [
            (
                "https://user:secret@example.com/repo.git",
                "https://user:***@example.com/repo.git",
            ),
            (
                "https://x-access-token:secret@example.com:8443/repo.git",
                "https://x-access-token:***@example.com:8443/repo.git",
            ),
            ("https://secret@example.com/repo.git", "https://***@example.com/repo.git"),
            ("HTTP://secret@example.com/repo.git", "HTTP://***@example.com/repo.git"),
            (
                "https://u:p@ss@example.com/repo.git",
                "https://u:***@example.com/repo.git",
            ),
            ("https://example.com", "https://example.com"),
            (
                "ssh://git:secret@example.com/repo.git",
                "ssh://git:***@example.com/repo.git",
            ),
            ("ssh://git@example.com:22/repo.git", "ssh://git@example.com:22/repo.git"),
            ("git@example.com:owner/repo.git", "git@example.com:owner/repo.git"),
            ("https://example.com/user@repo.git", "https://example.com/user@repo.git"),
        ],
    )
    def test_credentials_are_hidden(self, repo, bin, url, shown):
        """Test that a password or an HTTP token in a URL is hidden, and nothing else."""

        # Arrange.
        repo.git.remote("add", "origin", url)

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == f"origin  {shown}\n"

    def test_credentials_are_hidden_in_push_urls(self, repo, bin):
        """Test that the credentials in a separate push URL are hidden too."""

        # Arrange.
        repo.git.remote("add", "origin", "https://example.com/repo.git")
        repo.git.remote(
            "set-url", "--push", "origin", "https://user:secret@example.com/repo.git"
        )

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "secret" not in result.stdout
        assert self._lines(result) == [
            "origin  https://example.com/repo.git (fetch)",
            "origin  https://user:***@example.com/repo.git (push)",
        ]

    def test_hidden_credentials_that_differ(self, repo, bin):
        """Test that URLs that differ only in their hidden credentials are both listed."""

        # Arrange.
        repo.git.remote("add", "origin", "https://one@example.com/repo.git")
        repo.git.remote(
            "set-url", "--push", "origin", "https://two@example.com/repo.git"
        )

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._lines(result) == [
            "origin  https://***@example.com/repo.git (fetch)",
            "origin  https://***@example.com/repo.git (push)",
        ]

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
        assert "error: Not inside a Git repository." in result.stderr

    def test_reject_broken_remote_setting(self, repo, bin):
        """Test that the command fails, after Git's own error, if a remote setting is broken."""

        # Arrange.
        self._add_remote(repo)
        with open(repo.path(".git/config"), "a") as config:
            config.write('[remote "broken"]\n\turl\n')

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert "remote.broken.url" in result.stderr
        assert result.stderr.endswith(
            "error: Failed to list the remotes.\n"
            "Check the remote settings in your Git configuration, "
            "eg. with 'git config --list --show-origin'.\n"
        )

    # Argument validation.

    def test_reject_single_argument(self, repo, bin):
        """Test that an argument is rejected."""

        # Arrange.
        self._add_remote(repo)

        # Act.
        result = repo.run(bin, "origin")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Unexpected argument 'origin'.\n"
            "git-remotes accepts no arguments other than --no-color.\n"
        )

    def test_reject_multiple_arguments(self, repo, bin):
        """Test that only the first of multiple arguments is reported."""

        # Arrange.
        self._add_remote(repo)

        # Act.
        result = repo.run(bin, "-v", "--help")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Unexpected argument '-v'.\n"
            "git-remotes accepts no arguments other than --no-color.\n"
        )

    # Color.

    def test_output_never_colored(self, repo, bin):
        """Test that the list is not colored, even when FORCE_COLOR is set."""

        # Arrange.
        remote_dir = self._add_remote(repo)
        repo.git.config("--local", "color.ui", "always")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == f"origin  {remote_dir}\n"

    def test_no_color_flag(self, repo, bin):
        """Test that --no-color is accepted, and the remotes are listed."""

        # Arrange.
        remote_dir = self._add_remote(repo)

        # Act.
        result = repo.run(bin, "--no-color")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == f"origin  {remote_dir}\n"

    def test_repeated_no_color_flag(self, repo, bin):
        """Test that --no-color may be given more than once."""

        # Arrange.
        remote_dir = self._add_remote(repo)

        # Act.
        result = repo.run(bin, "--no-color", "--no-color")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == f"origin  {remote_dir}\n"

    def test_error_colored_with_force_color(self, repo, bin):
        """Test that FORCE_COLOR colors the error messages."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "bogus", env=env)

        # Assert.
        assert result.returncode == 1
        assert "\033[" in result.stderr

    def test_no_color_flag_with_unexpected_argument(self, repo, bin):
        """Test that --no-color applies to the error from any argument, in any position."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in (["--no-color", "bogus"], ["bogus", "--no-color"]):
            # Act.
            result = repo.run(bin, *args, env=env)

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                "error: Unexpected argument 'bogus'.\n"
                "git-remotes accepts no arguments other than --no-color.\n"
            )
