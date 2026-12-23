"""
Test suite for the git-reword command.
"""

import os
import subprocess
import tempfile

import pytest


@pytest.fixture(autouse=True)
def isolated_git_config(monkeypatch):
    """
    Keep the developer's own Git configuration, such as commit signing and
    hooks, out of the commits that the tests make, and make sure that Git can
    never open an interactive editor.
    """

    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_EDITOR", "true")


class TestGitReword:
    """Test cases for the git-reword command."""

    def _commit(self, repo, filename, message, author=None):
        """Commit a new file, optionally as another author."""

        repo.write(filename, f"Content of {filename}")
        repo.git.add(filename)
        args = ["-m", message]
        if author:
            args += ["--author", author]
        repo.git.commit(*args)

    def _three_commits(self, repo):
        """Make three commits on main, the first of them by another author."""

        self._commit(repo, "file1.txt", "first commit", "Jane Smith <jane@example.com>")
        self._commit(repo, "file2.txt", "second commit")
        self._commit(repo, "file3.txt", "third commit")

    def _message(self, repo, rev="HEAD"):
        """Get the full message of a commit."""

        return repo.git.log("-1", "--format=%B", rev).strip()

    def _messages(self, repo):
        """List the subject lines of the checked-out history, newest first."""

        return repo.git.log("--format=%s").split("\n")

    def _trees(self, repo):
        """List the trees of the checked-out history, newest first."""

        return repo.git.log("--format=%T").split("\n")

    def _authors(self, repo):
        """List the authors and author dates of the checked-out history, newest first."""

        return repo.git.log("--format=%an <%ae> %ad").split("\n")

    def _short(self, repo, rev):
        """Get the abbreviated hash of a commit."""

        return repo.git.rev_parse("--short", rev)

    def _status(self, repo):
        """List the short status lines of the repository, untracked files included."""

        output = repo.git.status("--porcelain", "--untracked-files=all")
        return output.split("\n") if output else []

    def _git_may_fail(self, *args):
        """Run a Git command in the test repository, which is expected to stop with a conflict."""

        subprocess.run(["git", *args], capture_output=True, check=False)

    # Rewording the last commit.

    def test_reword_last_commit(self, repo, bin):
        """Test that the last commit's message is changed, and nothing else."""

        # Arrange.
        self._three_commits(repo)
        old_head = repo.git.rev_parse("HEAD")
        trees = self._trees(repo)
        authors = self._authors(repo)

        # Act.
        result = repo.run(bin, "--message", "Add file 3")

        # Assert.
        new_head = repo.git.rev_parse("HEAD")
        assert result.returncode == 0
        assert result.stdout == (
            f"success: Reworded commit {old_head[:7]} as {new_head[:7]}.\n"
        )
        assert result.stderr == ""
        assert new_head != old_head
        assert repo.git.rev_parse("HEAD~1") == repo.git.rev_parse(f"{old_head}~1")
        assert self._messages(repo) == ["Add file 3", "second commit", "first commit"]
        assert self._trees(repo) == trees
        assert self._authors(repo) == authors
        assert repo.git.branch("--show-current") == "main"

    def test_short_message_option(self, repo, bin):
        """Test that -m is a short form of --message."""

        # Arrange.
        self._three_commits(repo)

        # Act.
        result = repo.run(bin, "-m", "Add file 3")

        # Assert.
        assert result.returncode == 0
        assert self._message(repo) == "Add file 3"

    def test_staged_and_working_changes_left_alone(self, repo, bin):
        """Test that staged changes are not added to the commit, and all changes are kept."""

        # Arrange.
        self._three_commits(repo)
        repo.write("file1.txt", "Staged content")
        repo.git.add("file1.txt")
        repo.write("file2.txt", "Unstaged content")
        repo.write("file4.txt", "Untracked file")
        tree = repo.git.rev_parse("HEAD^{tree}")

        # Act.
        result = repo.run(bin, "--message", "Add file 3")

        # Assert.
        assert result.returncode == 0
        assert self._message(repo) == "Add file 3"
        assert repo.git.rev_parse("HEAD^{tree}") == tree
        assert self._status(repo) == ["M  file1.txt", " M file2.txt", "?? file4.txt"]
        assert repo.read("file1.txt") == "Staged content"
        assert repo.read("file2.txt") == "Unstaged content"

    def test_reword_root_commit(self, repo, bin):
        """Test that the only commit, which has no parent, can be reworded."""

        # Arrange.
        self._commit(repo, "file1.txt", "first commit")

        # Act.
        result = repo.run(bin, "--message", "Add file 1")

        # Assert.
        assert result.returncode == 0
        assert self._messages(repo) == ["Add file 1"]
        assert repo.git.rev_list("--count", "HEAD") == "1"

    def test_message_tidied(self, repo, bin):
        """Test that a multi-line message is kept, with its surrounding blank lines and trailing spaces removed."""

        # Arrange.
        self._three_commits(repo)

        # Act.
        result = repo.run(
            bin, "--message", "\n\nAdd file 3  \n\n\n\nWith a longer explanation.\n\n"
        )

        # Assert.
        assert result.returncode == 0
        raw = repo.git.cat_file("commit", "HEAD")
        assert raw.endswith("\n\nAdd file 3\n\nWith a longer explanation.")

    def test_message_kept_verbatim(self, repo, bin):
        """Test that special characters in the message are not interpreted."""

        # Arrange.
        self._three_commits(repo)
        message = 'Fix 100% of the \\n bugs in $HOME, `ls` and "quotes" #42 -x'

        # Act.
        result = repo.run(bin, "--message", message)

        # Assert.
        assert result.returncode == 0
        assert self._message(repo) == message

    def test_unchanged_message(self, repo, bin):
        """Test that nothing is rewritten if the message is unchanged."""

        # Arrange.
        self._three_commits(repo)
        old_head = repo.git.rev_parse("HEAD")

        # Act.
        result = repo.run(bin, "--message", "third commit  ")

        # Assert.
        assert result.returncode == 0
        assert result.stdout == (
            f"The message of commit {old_head[:7]} is unchanged.\n"
        )
        assert result.stderr == ""
        assert repo.git.rev_parse("HEAD") == old_head

    def test_reflog_entry(self, repo, bin):
        """Test that the reword is recorded in the reflog, so that it can be undone."""

        # Arrange.
        self._three_commits(repo)
        old_head = repo.git.rev_parse("HEAD")

        # Act.
        result = repo.run(bin, "--message", "Add file 3\n\nWith details.")

        # Assert.
        assert result.returncode == 0
        assert repo.git.reflog("-1", "--format=%gs") == "reword: Add file 3"
        assert repo.git.reflog("-1", "--format=%gs", "main") == "reword: Add file 3"
        assert repo.git.rev_parse("HEAD@{1}") == old_head

    # Rewording an earlier commit.

    def test_reword_earlier_commit(self, repo, bin):
        """Test that an earlier commit is reworded, and the later commits recreated unchanged."""

        # Arrange.
        self._three_commits(repo)
        old_target = repo.git.rev_parse("HEAD~1")
        trees = self._trees(repo)
        authors = self._authors(repo)
        root = repo.git.rev_parse("HEAD~2")

        # Act.
        result = repo.run(bin, "HEAD~1", "--message", "Add file 2")

        # Assert.
        new_target = repo.git.rev_parse("HEAD~1")
        assert result.returncode == 0
        assert result.stdout == (
            f"success: Reworded commit {old_target[:7]} as {new_target[:7]}.\n"
            "1 later commit was recreated on top of it.\n"
        )
        assert result.stderr == ""
        assert self._messages(repo) == ["third commit", "Add file 2", "first commit"]
        assert self._trees(repo) == trees
        assert self._authors(repo) == authors
        assert repo.git.rev_parse("HEAD~2") == root

    def test_reword_first_commit_by_hash(self, repo, bin):
        """Test that the root commit is reworded when given by its hash."""

        # Arrange.
        self._three_commits(repo)
        first = repo.git.rev_parse("HEAD~2")
        authors = self._authors(repo)

        # Act.
        result = repo.run(bin, first, "--message", "Add file 1")

        # Assert.
        assert result.returncode == 0
        assert "2 later commits were recreated on top of it.\n" in result.stdout
        assert self._messages(repo) == ["third commit", "second commit", "Add file 1"]
        assert self._authors(repo) == authors
        assert repo.git.rev_list("--max-parents=0", "HEAD") != first

    def test_reword_commit_found_by_message(self, repo, bin):
        """Test that a commit can be named by a search of the commit messages."""

        # Arrange.
        self._three_commits(repo)

        # Act.
        result = repo.run(bin, ":/second", "--message", "Add file 2")

        # Assert.
        assert result.returncode == 0
        assert self._messages(repo) == ["third commit", "Add file 2", "first commit"]

    def test_reword_annotated_tag(self, repo, bin):
        """Test that an annotated tag is peeled to the commit that it tags."""

        # Arrange.
        self._three_commits(repo)
        repo.git.tag("-a", "v1.0.0", "-m", "Version 1.0.0", "HEAD~2")

        # Act.
        result = repo.run(bin, "v1.0.0", "--message", "Add file 1")

        # Assert.
        assert result.returncode == 0
        assert self._messages(repo) == ["third commit", "second commit", "Add file 1"]

    def test_reword_earlier_commit_keeps_changes(self, repo, bin):
        """Test that rewording an earlier commit leaves staged and working changes alone."""

        # Arrange.
        self._three_commits(repo)
        repo.write("file1.txt", "Staged content")
        repo.git.add("file1.txt")
        repo.write("file3.txt", "Unstaged content")
        repo.write("file4.txt", "Untracked file")

        # Act.
        result = repo.run(bin, "HEAD~2", "--message", "Add file 1")

        # Assert.
        assert result.returncode == 0
        assert self._messages(repo)[2] == "Add file 1"
        assert self._status(repo) == ["M  file1.txt", " M file3.txt", "?? file4.txt"]

    def test_reword_commit_before_merge(self, repo, bin):
        """Test that a merge commit after the reworded commit is kept as a merge."""

        # Arrange.
        self._commit(repo, "file1.txt", "first commit")
        repo.git.checkout("-b", "feature")
        self._commit(repo, "feature.txt", "feature commit")
        repo.git.checkout("main")
        self._commit(repo, "file2.txt", "second commit")
        repo.git.merge("--no-ff", "-m", "merge feature", "feature")
        feature = repo.git.rev_parse("feature")
        first_parent = repo.git.rev_parse("HEAD^1")

        # Act.
        result = repo.run(bin, "HEAD~1", "--message", "Add file 2")

        # Assert.
        assert result.returncode == 0
        assert self._message(repo) == "merge feature"
        assert repo.git.rev_parse("HEAD^1") != first_parent
        assert self._message(repo, "HEAD^1") == "Add file 2"
        assert repo.git.rev_parse("HEAD^2") == feature
        assert repo.git.rev_parse("feature") == feature

    def test_reword_merge_commit(self, repo, bin):
        """Test that a merge commit can itself be reworded, keeping both parents."""

        # Arrange.
        self._commit(repo, "file1.txt", "first commit")
        repo.git.checkout("-b", "feature")
        self._commit(repo, "feature.txt", "feature commit")
        repo.git.checkout("main")
        self._commit(repo, "file2.txt", "second commit")
        repo.git.merge("--no-ff", "-m", "merge feature", "feature")
        parents = repo.git.rev_parse("HEAD^1", "HEAD^2")

        # Act.
        result = repo.run(bin, "--message", "Merge the feature branch")

        # Assert.
        assert result.returncode == 0
        assert self._message(repo) == "Merge the feature branch"
        assert repo.git.rev_parse("HEAD^1", "HEAD^2") == parents

    def test_reword_in_detached_head(self, repo, bin):
        """Test that a commit can be reworded with a detached HEAD, leaving the branch alone."""

        # Arrange.
        self._three_commits(repo)
        main = repo.git.rev_parse("main")
        repo.git.checkout("--detach", "HEAD")

        # Act.
        result = repo.run(bin, "HEAD~1", "--message", "Add file 2")

        # Assert.
        assert result.returncode == 0
        assert self._messages(repo) == ["third commit", "Add file 2", "first commit"]
        assert repo.git.rev_parse("main") == main
        assert repo.git.branch("--show-current") == ""

    def test_warning_if_already_pushed(self, repo, bin):
        """Test that a warning is shown if the original commit had been pushed."""

        # Arrange.
        self._three_commits(repo)
        remote = tempfile.mkdtemp()
        repo.git.init("--quiet", "--bare", remote)
        repo.git.remote("add", "origin", remote)
        repo.git.push("--quiet", "origin", "main")

        # Act.
        result = repo.run(bin, "HEAD~1", "--message", "Add file 2")

        # Assert.
        assert result.returncode == 0
        assert result.stderr == (
            "warning: The original commit had already been pushed.\n"
            "Force-push the branch to replace it, eg. with 'git push --force-with-lease'.\n"
        )

    def test_no_warning_if_not_pushed(self, repo, bin):
        """Test that no warning is shown if only later commits had been pushed elsewhere."""

        # Arrange.
        self._three_commits(repo)
        remote = tempfile.mkdtemp()
        repo.git.init("--quiet", "--bare", remote)
        repo.git.remote("add", "origin", remote)
        repo.git.push("--quiet", "origin", "HEAD~1:refs/heads/main")

        # Act.
        result = repo.run(bin, "--message", "Add file 3")

        # Assert.
        assert result.returncode == 0
        assert result.stderr == ""

    # Rewording with a message from the prompt.

    def test_prompt_for_message(self, repo, bin):
        """Test that the user is prompted for a message, if none is given."""

        # Arrange.
        self._three_commits(repo)
        short = self._short(repo, "HEAD~1")

        # Act.
        result = repo.run(bin, "HEAD~1", input="Add file 2\n")

        # Assert.
        assert result.returncode == 0
        assert result.stdout.startswith(f"\nNew message for commit {short}:\nsuccess: ")
        assert result.stderr == "> "
        assert self._messages(repo) == ["third commit", "Add file 2", "first commit"]

    def test_prompt_accepts_message_beginning_with_dashes(self, repo, bin):
        """Test that a message entered at the prompt may begin with two dashes."""

        # Arrange.
        self._three_commits(repo)

        # Act.
        result = repo.run(bin, input="--force is no longer needed\n")

        # Assert.
        assert result.returncode == 0
        assert self._message(repo) == "--force is no longer needed"

    @pytest.mark.parametrize("answer", ["\n", "   \n", ""])
    def test_reject_empty_prompt_answer(self, repo, bin, answer):
        """Test that an empty answer, or no answer, changes nothing."""

        # Arrange.
        self._three_commits(repo)
        old_head = repo.git.rev_parse("HEAD")
        short = old_head[:7]

        # Act.
        result = repo.run(bin, input=answer)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == f"\nNew message for commit {short}:\n"
        assert result.stderr == (
            "> error: Commit message cannot be empty.\nNothing was changed.\n"
        )
        assert repo.git.rev_parse("HEAD") == old_head

    # Errors.

    def test_reject_no_commits(self, repo, bin):
        """Test that the command fails in a repository without commits."""

        # Act.
        result = repo.run(bin, "--message", "Message")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == "error: No commits exist to reword.\n"

    def test_reject_unknown_commit(self, repo, bin):
        """Test that a ref that does not name a commit is rejected."""

        # Arrange.
        self._three_commits(repo)
        old_head = repo.git.rev_parse("HEAD")

        for ref in ("nonexistent", "HEAD~5", "HEAD^{tree}", ""):
            # Act.
            result = repo.run(bin, ref, "--message", "Message", input="Unused\n")

            # Assert.
            assert result.returncode == 1
            assert result.stdout == ""
            assert result.stderr == (
                f"error: Unknown commit '{ref}'.\n"
                "Give a commit hash, or a reference such as 'HEAD~2'.\n"
            )
            assert repo.git.rev_parse("HEAD") == old_head

    def test_reject_commit_outside_history(self, repo, bin):
        """Test that a commit that is not in the checked-out history is rejected."""

        # Arrange.
        self._commit(repo, "file1.txt", "first commit")
        repo.git.checkout("-b", "feature")
        self._commit(repo, "feature.txt", "feature commit")
        repo.git.checkout("main")
        self._commit(repo, "file2.txt", "second commit")
        feature = repo.git.rev_parse("feature")
        old_head = repo.git.rev_parse("HEAD")

        # Act.
        result = repo.run(bin, "feature", "--message", "Message")

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            f"error: Commit {feature[:7]} is not in the checked-out history.\n"
            "Check out a branch that contains the commit, then try again.\n"
        )
        assert repo.git.rev_parse("HEAD") == old_head
        assert repo.git.rev_parse("feature") == feature

    def test_reject_merge_in_progress(self, repo, bin):
        """Test that the command fails while a merge is in progress."""

        # Arrange.
        self._commit(repo, "file1.txt", "first commit")
        repo.git.checkout("-b", "feature")
        repo.write("file1.txt", "Feature content")
        repo.git.commit("-a", "-m", "feature commit")
        repo.git.checkout("main")
        repo.write("file1.txt", "Main content")
        repo.git.commit("-a", "-m", "main commit")
        self._git_may_fail("merge", "feature")
        old_head = repo.git.rev_parse("HEAD")

        # Act.
        result = repo.run(bin, "--message", "Message")

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: A merge is in progress.\n"
            "Finish or abort the merge before rewording a commit.\n"
        )
        assert repo.git.rev_parse("HEAD") == old_head

    def test_reject_rebase_in_progress(self, repo, bin):
        """Test that the command fails while a rebase is in progress."""

        # Arrange.
        self._commit(repo, "file1.txt", "first commit")
        repo.git.checkout("-b", "feature")
        repo.write("file1.txt", "Feature content")
        repo.git.commit("-a", "-m", "feature commit")
        repo.git.checkout("main")
        repo.write("file1.txt", "Main content")
        repo.git.commit("-a", "-m", "main commit")
        repo.git.checkout("feature")
        self._git_may_fail("rebase", "main")

        # Act.
        result = repo.run(bin, "--message", "Message")

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: A rebase is in progress.\n"
            "Finish or abort the rebase before rewording a commit.\n"
        )

    def test_reject_failed_commit(self, repo, bin):
        """Test that Git's failure to make a commit is reported, and nothing is changed."""

        # Arrange.
        self._three_commits(repo)
        old_head = repo.git.rev_parse("HEAD")
        target = self._short(repo, "HEAD~1")
        repo.git.config("--local", "--unset", "user.name")
        repo.git.config("--local", "--unset", "user.email")
        repo.git.config("--local", "user.useConfigOnly", "true")

        # Act.
        result = repo.run(bin, "HEAD~1", "--message", "Add file 2")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr.endswith(
            f"error: Failed to reword commit {target}.\nNothing was changed.\n"
        )
        assert repo.git.rev_parse("HEAD") == old_head

    def test_reject_failed_update(self, repo, bin):
        """Test that Git's failure to move the branch is reported, and nothing is changed."""

        # Arrange.
        self._three_commits(repo)
        old_head = repo.git.rev_parse("HEAD")
        repo.write(".git/refs/heads/main.lock", "")

        # Act.
        result = repo.run(bin, "HEAD~1", "--message", "Add file 2")

        # Assert.
        repo.remove(".git/refs/heads/main.lock")
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr.endswith(
            "error: Failed to update HEAD to the reworded history.\n"
            "Nothing was changed.\n"
        )
        assert repo.git.rev_parse("HEAD") == old_head
        assert self._messages(repo) == ["third commit", "second commit", "first commit"]

    def test_reject_outside_repository(self, repo, bin):
        """Test that the command fails outside a Git repository."""

        # Arrange.
        outside = tempfile.mkdtemp()
        env = {**os.environ, "GIT_CEILING_DIRECTORIES": os.path.dirname(outside)}

        # Act.
        result = repo.run(bin, "--message", "Message", cwd=outside, env=env)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == "error: Not inside a Git repository.\n"

    # Argument validation.

    def test_reject_unknown_option(self, repo, bin):
        """Test that unknown options are rejected, in any position."""

        # Arrange.
        self._three_commits(repo)
        old_head = repo.git.rev_parse("HEAD")

        for option, args in (
            ("--bogus", ["--bogus"]),
            ("--bogus", ["HEAD~1", "--message", "Message", "--bogus"]),
            ("-x", ["-x", "HEAD"]),
        ):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert result.stdout == ""
            assert result.stderr == (
                f"error: Unknown option '{option}'.\n"
                "Try 'git reword --help' for more information.\n"
            )

        assert repo.git.rev_parse("HEAD") == old_head

    def test_reject_multiple_refs(self, repo, bin):
        """Test that a second positional argument is rejected."""

        # Arrange.
        self._three_commits(repo)
        old_head = repo.git.rev_parse("HEAD")

        # Act.
        result = repo.run(bin, "HEAD", "Add", "file", "--message", "Message")

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: Unexpected argument 'Add'.\n"
            "Try 'git reword --help' for more information.\n"
        )
        assert repo.git.rev_parse("HEAD") == old_head

    @pytest.mark.parametrize("option", ["--message", "-m"])
    def test_reject_message_without_value(self, repo, bin, option):
        """Test that --message requires a value, which may not be another option."""

        for args in ([option], [option, "--no-color"], [option, "--help-me"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                f"error: {option} requires a value.\n"
                "Try 'git reword --help' for more information.\n"
            )

    def test_reject_repeated_message(self, repo, bin):
        """Test that giving --message twice is an error, in either form."""

        # Arrange.
        self._three_commits(repo)

        for args in (
            ["--message", "a", "--message", "b"],
            ["-m", "a", "--message", "b"],
        ):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert "error: --message can only be given once.\n" in result.stderr
            assert self._message(repo) == "third commit"

    @pytest.mark.parametrize("message", ["", "  ", "\n"])
    def test_reject_empty_message(self, repo, bin, message):
        """Test that an empty message is rejected, rather than prompting."""

        # Arrange.
        self._three_commits(repo)

        # Act.
        result = repo.run(bin, "--message", message, input="Unused\n")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            "error: Commit message cannot be empty.\n"
            "Try 'git reword --help' for more information.\n"
        )
        assert self._message(repo) == "third commit"

    def test_first_usage_error_reported(self, repo, bin):
        """Test that only the first usage error is reported."""

        # Act.
        result = repo.run(bin, "a", "b", "--bogus")

        # Assert.
        assert result.returncode == 1
        assert "error: Unexpected argument 'b'." in result.stderr
        assert "--bogus" not in result.stderr

    def test_help(self, repo, bin):
        """Test that --help prints usage instructions."""

        for flag in ("--help", "-h"):
            # Act.
            result = repo.run(bin, flag)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert (
                "Usage: git reword [<ref>] [--message <msg>] [--no-color]"
                in result.stdout
            )
            assert "--no-color           Disable colored output." in result.stdout

    def test_help_beats_usage_errors(self, repo, bin):
        """Test that --help beats usage errors, and changes nothing, in any position."""

        # Arrange.
        self._three_commits(repo)
        old_head = repo.git.rev_parse("HEAD")

        for args in (
            ["--bogus", "--help"],
            ["-h", "--bogus"],
            ["a", "b", "-h"],
            ["--message", "", "-h"],
            ["--message", "Add file 3", "--help"],
        ):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git reword" in result.stdout

        assert repo.git.rev_parse("HEAD") == old_head

    # Color.

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR enables color when output is not a TTY."""

        # Arrange.
        self._three_commits(repo)
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "--message", "Add file 3", env=env)

        # Assert.
        assert result.returncode == 0
        assert "\033[" in result.stdout

    def test_no_color_flag(self, repo, bin):
        """Test that --no-color disables color, in either position, even when FORCE_COLOR is set."""

        # Arrange.
        self._three_commits(repo)
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in (
            ["--message", "Add file 3", "--no-color"],
            ["--no-color", "HEAD", "--message", "Add the third file"],
        ):
            # Act.
            result = repo.run(bin, *args, env=env)

            # Assert.
            assert result.returncode == 0
            assert result.stdout.startswith("success: Reworded commit ")
            assert "\033[" not in result.stdout

        # Act.
        result = repo.run(bin, "--no-color", env=env, input="")

        # Assert.
        assert result.returncode == 1
        assert "\033[" not in result.stdout
        assert "\033[" not in result.stderr

    def test_no_color_flag_on_error(self, repo, bin):
        """Test that --no-color applies to errors, including one from an earlier option."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in (["--bogus", "--no-color"], ["--message", "", "--no-color"]):
            # Act.
            result = repo.run(bin, *args, env=env)

            # Assert.
            assert result.returncode == 1
            assert "error: " in result.stderr
            assert "\033[" not in result.stderr

    def test_no_color_variables(self, repo, bin):
        """Test that NO_COLOR and GITEX_NO_COLOR beat FORCE_COLOR."""

        for name in ("NO_COLOR", "GITEX_NO_COLOR"):
            env = {**os.environ, "FORCE_COLOR": "1", name: "1"}

            # Act.
            result = repo.run(bin, "--bogus", env=env)

            # Assert.
            assert result.returncode == 1
            assert "\033[" not in result.stderr
