"""
Test suite for the git-tags command.
"""

import os
import tempfile


class TestGitTags:
    """Test cases for the git-tags command."""

    def _commit(self, repo, filename, date=None):
        """Commit a new file on the checked-out branch, optionally at a fixed date."""

        repo.write(filename, f"Content of {filename}")
        repo.git.add(filename)
        env = {"GIT_COMMITTER_DATE": date} if date else {}
        repo.git.commit("-m", f"add {filename}", env=env)

    def _annotated_tag(self, repo, tag, target, date=None):
        """Create an annotated tag of the given target, optionally at a fixed date."""

        env = {"GIT_COMMITTER_DATE": date} if date else {}
        repo.git.tag("-a", "-m", f"tag {tag}", tag, target, env=env)

    def _lines(self, result):
        """Split the command's output into lines."""

        return result.stdout.splitlines()

    def _names(self, result):
        """List the tag names in the command's output, in order."""

        return [line.split()[-1] for line in self._lines(result)]

    # Listing tags.

    def test_single_tag(self, repo, bin):
        """Test that a tag is listed with the date of the commit it points to."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        repo.git.tag("v1.0.0")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stderr == ""
        lines = self._lines(result)
        assert len(lines) == 1
        assert "years" in lines[0]
        assert lines[0].endswith(" ago  v1.0.0")

    def test_sorted_by_commit_date(self, repo, bin):
        """Test that the tags of the most recent commits are listed first."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        repo.git.tag("alpha")
        self._commit(repo, "file2.txt", "2022-01-01T12:00:00Z")
        repo.git.tag("zulu")
        self._commit(repo, "file3.txt", "2021-01-01T12:00:00Z")
        repo.git.tag("mike")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._names(result) == ["zulu", "mike", "alpha"]

    def test_sorted_by_committer_date(self, repo, bin):
        """Test that the committer date is used, not the author date."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        repo.git.tag("older")
        repo.write("file2.txt", "Rebased content")
        repo.git.add("file2.txt")
        repo.git.commit(
            "-m",
            "add file2.txt",
            env={
                "GIT_AUTHOR_DATE": "2019-01-01T12:00:00Z",
                "GIT_COMMITTER_DATE": "2021-01-01T12:00:00Z",
            },
        )
        repo.git.tag("rebased")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._names(result) == ["rebased", "older"]

    def test_ties_sorted_by_name(self, repo, bin):
        """Test that tags of commits made at the same time are sorted by name."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        repo.git.tag("zulu")
        repo.git.tag("Mike")
        self._annotated_tag(repo, "alpha", "HEAD")
        repo.git.tag("mike")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._names(result) == ["Mike", "alpha", "mike", "zulu"]

    def test_annotated_tag_dated_by_commit(self, repo, bin):
        """Test that an annotated tag is dated by its commit, not by its creation."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        self._annotated_tag(repo, "annotated", "HEAD", "2024-01-01T12:00:00Z")
        self._commit(repo, "file2.txt", "2022-01-01T12:00:00Z")
        repo.git.tag("lightweight")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._names(result) == ["lightweight", "annotated"]

    def test_nested_tag_dated_by_creation(self, repo, bin):
        """Test that a tag of another tag is dated by the date it was created."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        self._annotated_tag(repo, "inner", "HEAD")
        self._annotated_tag(repo, "outer", "inner", "2021-01-01T12:00:00Z")
        self._commit(repo, "file2.txt", "2022-01-01T12:00:00Z")
        repo.git.tag("newer")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._names(result) == ["newer", "outer", "inner"]

    def test_undated_tag_listed_last(self, repo, bin):
        """Test that a lightweight tag of a tree is listed last, with no date."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        repo.git.tag("aaa-tree", "HEAD^{tree}")
        repo.git.tag("v1.0.0")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        lines = self._lines(result)
        assert self._names(result) == ["v1.0.0", "aaa-tree"]
        assert lines[1].strip() == "aaa-tree"
        assert len({line.rindex(" ") for line in lines}) == 1

    def test_names_are_aligned(self, repo, bin):
        """Test that the tag names line up, whatever the length of the dates."""

        # Arrange.
        self._commit(repo, "file1.txt", "2015-01-01T12:00:00Z")
        repo.git.tag("old")
        self._commit(repo, "file2.txt")
        repo.git.tag("recent")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        lines = self._lines(result)
        assert len(lines) == 2
        assert len({line.rindex(" ") for line in lines}) == 1
        assert not any(line.endswith(" ") for line in lines)

    def test_tag_names_are_shown_in_full(self, repo, bin):
        """Test that names with slashes, or shared with a branch, are shown as they are."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        repo.git.tag("release/1.0")
        repo.git.tag("main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._names(result) == ["main", "release/1.0"]

    def test_branches_are_not_listed(self, repo, bin):
        """Test that only tags are listed, not branches or remote-tracking branches."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        repo.git.branch("feature")
        repo.git.update_ref("refs/remotes/origin/feature", "HEAD")
        repo.git.tag("v1.0.0")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._names(result) == ["v1.0.0"]

    def test_no_tags(self, repo, bin):
        """Test that nothing is listed in a repository with commits but no tags."""

        # Arrange.
        self._commit(repo, "file1.txt")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == ""
        assert result.stderr == ""

    def test_no_commits(self, repo, bin):
        """Test that nothing is listed in a repository with no commits."""

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout == ""
        assert result.stderr == ""

    def test_run_from_subdirectory(self, repo, bin):
        """Test that the tags are listed from a subdirectory of the repository."""

        # Arrange.
        self._commit(repo, "file1.txt", "2020-01-01T12:00:00Z")
        repo.git.tag("v1.0.0")
        subdir = repo.mkdir("subdir")

        # Act.
        result = repo.run(bin, cwd=subdir)

        # Assert.
        assert result.returncode == 0
        assert self._names(result) == ["v1.0.0"]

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

    # Argument validation.

    def test_reject_single_argument(self, repo, bin):
        """Test that an argument is rejected."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.tag("v1.0.0")

        # Act.
        result = repo.run(bin, "--help")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert "error: Unexpected argument '--help'." in result.stderr
        assert "git-tags accepts no arguments other than --no-color." in result.stderr

    def test_reject_multiple_arguments(self, repo, bin):
        """Test that only the first of multiple arguments is reported."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.tag("v1.0.0")

        # Act.
        result = repo.run(bin, "arg1", "arg2")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Unexpected argument 'arg1'.\n"
            "git-tags accepts no arguments other than --no-color.\n"
        )

    # Color.

    def test_no_color_when_piped(self, repo, bin):
        """Test that the output is not colored when it is not a TTY."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.tag("v1.0.0")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert "\033[" not in result.stdout

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR colors the dates, even when output is not a TTY."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.tag("v1.0.0")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert result.stdout.startswith("\033[32m")
        assert result.stdout.rstrip("\n").endswith("  v1.0.0")

    def test_force_color_overrides_git_config(self, repo, bin):
        """Test that FORCE_COLOR colors the output, even if Git's color is off."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.tag("v1.0.0")
        repo.git.config("--local", "color.ui", "never")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, env=env)

        # Assert.
        assert result.returncode == 0
        assert "\033[" in result.stdout

    def test_no_color_flag(self, repo, bin):
        """Test that --no-color disables color, even when FORCE_COLOR is set."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.tag("v1.0.0")
        repo.git.config("--local", "color.ui", "always")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "--no-color", env=env)

        # Assert.
        assert result.returncode == 0
        assert result.stdout.rstrip("\n").endswith(" ago  v1.0.0")
        assert "\033[" not in result.stdout

    def test_repeated_no_color_flag(self, repo, bin):
        """Test that --no-color may be given more than once."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.tag("v1.0.0")

        # Act.
        result = repo.run(bin, "--no-color", "--no-color")

        # Assert.
        assert result.returncode == 0
        assert self._names(result) == ["v1.0.0"]

    def test_no_color_variables(self, repo, bin):
        """Test that NO_COLOR and GITEX_NO_COLOR disable color, even with FORCE_COLOR."""

        # Arrange.
        self._commit(repo, "file1.txt")
        repo.git.tag("v1.0.0")

        for name in ("NO_COLOR", "GITEX_NO_COLOR"):
            env = {**os.environ, "FORCE_COLOR": "1", name: "1"}

            # Act.
            result = repo.run(bin, env=env)

            # Assert.
            assert result.returncode == 0
            assert self._names(result) == ["v1.0.0"]
            assert "\033[" not in result.stdout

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
                "git-tags accepts no arguments other than --no-color.\n"
            )
