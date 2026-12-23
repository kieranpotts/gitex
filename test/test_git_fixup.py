"""
Test suite for the git-fixup command.
"""

import os
import stat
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


class TestGitFixup:
    """Test cases for the git-fixup command."""

    def _commit(self, repo, filename, message, content=None, author=None):
        """Commit a file, with the given content or a default, optionally as another author."""

        repo.write(filename, content or f"Content of {filename}\n")
        repo.git.add(filename)
        args = ["-m", message]
        if author:
            args += ["--author", author]
        repo.git.commit(*args)

    def _three_commits(self, repo):
        """Make three commits on main, the first of them by another author."""

        self._commit(
            repo, "file1.txt", "first commit", author="Jane Smith <jane@example.com>"
        )
        self._commit(repo, "file2.txt", "second commit")
        self._commit(repo, "file3.txt", "third commit")

    def _conflicting_commits(self, repo):
        """Make three commits, the last two of which change the same line of file1.txt."""

        self._commit(repo, "file1.txt", "first commit", content="a\n")
        repo.write("file2.txt", "Content of file2.txt\n")
        repo.git.add("file2.txt")
        repo.git.commit("--amend", "--no-edit")
        self._commit(repo, "file1.txt", "second commit", content="b\n")
        self._commit(repo, "file1.txt", "third commit", content="c\n")

    def _messages(self, repo):
        """List the subject lines of the checked-out history, newest first."""

        return repo.git.log("--format=%s").split("\n")

    def _authors(self, repo):
        """List the authors and author dates of the checked-out history, newest first."""

        return repo.git.log("--format=%an <%ae> %ad").split("\n")

    def _files(self, repo, rev="HEAD"):
        """List the files changed by a commit."""

        return repo.git.show("--format=", "--name-only", rev).split("\n")

    def _content(self, repo, rev, path):
        """Get the content of a file in a commit."""

        return repo.git.show(f"{rev}:{path}")

    def _short(self, repo, rev):
        """Get the abbreviated hash of a commit."""

        return repo.git.rev_parse("--short", rev)

    def _status(self, repo):
        """List the short status lines of the repository, untracked files included."""

        output = repo.git.status("--porcelain", "--untracked-files=all")
        return output.split("\n") if output else []

    def _stashes(self, repo):
        """List the entries in the stash."""

        output = repo.git.stash("list")
        return output.split("\n") if output else []

    def _hook(self, repo, name, body):
        """Install an executable Git hook in the test repository."""

        repo.write(f".git/hooks/{name}", f"#!/bin/sh\n{body}\n")
        path = repo.path(f".git/hooks/{name}")
        os.chmod(path, os.stat(path).st_mode | stat.S_IEXEC)

    def _git_may_fail(self, *args):
        """Run a Git command in the test repository, which is expected to stop with a conflict."""

        subprocess.run(["git", *args], capture_output=True, check=False)

    # Fixing up the last commit.

    def test_fixup_last_commit_with_staged_changes(self, repo, bin):
        """Test that only the staged changes are added to the last commit."""

        # Arrange.
        self._three_commits(repo)
        old_head = repo.git.rev_parse("HEAD")
        repo.write("file3.txt", "Fixed content\n")
        repo.git.add("file3.txt")
        repo.write("file2.txt", "Unstaged content\n")
        repo.write("file4.txt", "Untracked file\n")

        # Act.
        result = repo.run(bin)

        # Assert.
        new_head = repo.git.rev_parse("HEAD")
        assert result.returncode == 0
        assert result.stdout == (
            f"success: Fixed up commit {old_head[:7]} as {new_head[:7]}.\n"
        )
        assert result.stderr == ""
        assert repo.git.rev_parse("HEAD~1") == repo.git.rev_parse(f"{old_head}~1")
        assert self._messages(repo) == ["third commit", "second commit", "first commit"]
        assert self._content(repo, "HEAD", "file3.txt") == "Fixed content"
        assert self._status(repo) == [" M file2.txt", "?? file4.txt"]

    def test_fixup_last_commit_with_all_changes(self, repo, bin):
        """Test that all changes, untracked files included, are added if nothing is staged."""

        # Arrange.
        self._three_commits(repo)
        repo.write("file3.txt", "Fixed content\n")
        repo.write("file4.txt", "New file\n")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert result.stdout.startswith("success: Fixed up commit ")
        assert self._files(repo) == ["file3.txt", "file4.txt"]
        assert self._messages(repo) == ["third commit", "second commit", "first commit"]
        assert self._status(repo) == []

    def test_fixup_head_is_amend(self, repo, bin):
        """Test that fixing up HEAD amends it, so that 'git unamend' can undo it."""

        # Arrange.
        self._three_commits(repo)
        old_head = repo.git.rev_parse("HEAD")
        repo.write("file3.txt", "Fixed content\n")

        # Act.
        result = repo.run(bin, "HEAD")

        # Assert.
        assert result.returncode == 0
        assert repo.git.reflog("-1", "--format=%gs").startswith("commit (amend): ")
        assert repo.git.rev_parse("HEAD@{1}") == old_head

    def test_fixup_only_commit(self, repo, bin):
        """Test that the only commit, which has no parent, can be fixed up."""

        # Arrange.
        self._commit(repo, "file1.txt", "first commit")
        repo.write("file2.txt", "New file\n")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._messages(repo) == ["first commit"]
        assert self._files(repo) == ["file1.txt", "file2.txt"]

    def test_fixup_last_merge_commit(self, repo, bin):
        """Test that a merge commit can be fixed up if it is the last commit."""

        # Arrange.
        self._commit(repo, "file1.txt", "first commit")
        repo.git.checkout("-b", "feature")
        self._commit(repo, "feature.txt", "feature commit")
        repo.git.checkout("main")
        self._commit(repo, "file2.txt", "second commit")
        repo.git.merge("--no-ff", "-m", "merge feature", "feature")
        parents = repo.git.rev_parse("HEAD^1", "HEAD^2")
        repo.write("file3.txt", "New file\n")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 0
        assert self._messages(repo)[0] == "merge feature"
        assert repo.git.rev_parse("HEAD^1", "HEAD^2") == parents
        assert self._content(repo, "HEAD", "file3.txt") == "New file"

    def test_nothing_to_fix_up(self, repo, bin):
        """Test that nothing is changed if the working tree is clean."""

        # Arrange.
        self._three_commits(repo)
        repo.write(".git/info/exclude", "*.log\n")
        repo.write("debug.log", "Ignored file\n")
        old_head = repo.git.rev_parse("HEAD")

        for args in ([], ["HEAD~2"]):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 0
            assert result.stdout == (
                "There's nothing to fix up. The working tree is clean.\n"
            )
            assert result.stderr == ""
            assert repo.git.rev_parse("HEAD") == old_head

    # Fixing up an earlier commit.

    def test_fixup_earlier_commit(self, repo, bin):
        """Test that the changes are added to an earlier commit, and the later commits recreated."""

        # Arrange.
        self._three_commits(repo)
        old_target = repo.git.rev_parse("HEAD~1")
        root = repo.git.rev_parse("HEAD~2")
        authors = self._authors(repo)
        repo.write("file2.txt", "Fixed content\n")
        repo.git.add("file2.txt")

        # Act.
        result = repo.run(bin, "HEAD~1")

        # Assert.
        new_target = repo.git.rev_parse("HEAD~1")
        assert result.returncode == 0
        assert result.stdout == (
            f"success: Fixed up commit {old_target[:7]} as {new_target[:7]}.\n"
            "1 later commit was recreated on top of it.\n"
        )
        assert result.stderr == ""
        assert new_target != old_target
        assert self._messages(repo) == ["third commit", "second commit", "first commit"]
        assert self._authors(repo) == authors
        assert self._content(repo, "HEAD~1", "file2.txt") == "Fixed content"
        assert self._files(repo, "HEAD") == ["file3.txt"]
        assert repo.git.rev_parse("HEAD~2") == root
        assert repo.git.branch("--show-current") == "main"
        assert self._status(repo) == []

    def test_fixup_earlier_commit_with_all_changes(self, repo, bin):
        """Test that all changes, untracked files included, are added to an earlier commit."""

        # Arrange.
        self._three_commits(repo)
        repo.write("file2.txt", "Fixed content\n")
        repo.write("file4.txt", "New file\n")

        # Act.
        result = repo.run(bin, "HEAD~1")

        # Assert.
        assert result.returncode == 0
        assert self._files(repo, "HEAD~1") == ["file2.txt", "file4.txt"]
        assert self._files(repo, "HEAD") == ["file3.txt"]
        assert self._status(repo) == []

    def test_fixup_earlier_commit_keeps_other_changes(self, repo, bin):
        """Test that unstaged changes and untracked files are kept, and not added."""

        # Arrange.
        self._three_commits(repo)
        repo.write("file1.txt", "Fixed content\n")
        repo.git.add("file1.txt")
        repo.write("file3.txt", "Unstaged content\n")
        repo.write("file4.txt", "Untracked file\n")

        # Act.
        result = repo.run(bin, "HEAD~2")

        # Assert.
        assert result.returncode == 0
        assert self._content(repo, "HEAD~2", "file1.txt") == "Fixed content"
        assert self._files(repo, "HEAD~2") == ["file1.txt"]
        assert self._status(repo) == [" M file3.txt", "?? file4.txt"]
        assert repo.read("file3.txt") == "Unstaged content\n"
        assert self._stashes(repo) == []

    def test_fixup_root_commit(self, repo, bin):
        """Test that the root commit is fixed up when given by its hash."""

        # Arrange.
        self._three_commits(repo)
        first = repo.git.rev_parse("HEAD~2")
        authors = self._authors(repo)
        repo.write("file1.txt", "Fixed content\n")

        # Act.
        result = repo.run(bin, first)

        # Assert.
        assert result.returncode == 0
        assert "2 later commits were recreated on top of it.\n" in result.stdout
        assert self._messages(repo) == ["third commit", "second commit", "first commit"]
        assert self._authors(repo) == authors
        assert self._content(repo, "HEAD~2", "file1.txt") == "Fixed content"
        assert repo.git.rev_list("--max-parents=0", "HEAD") != first

    def test_fixup_commit_found_by_message(self, repo, bin):
        """Test that a commit can be named by a search of the commit messages."""

        # Arrange.
        self._three_commits(repo)
        repo.write("file2.txt", "Fixed content\n")

        # Act.
        result = repo.run(bin, ":/second")

        # Assert.
        assert result.returncode == 0
        assert self._content(repo, "HEAD~1", "file2.txt") == "Fixed content"

    def test_fixup_annotated_tag(self, repo, bin):
        """Test that an annotated tag is peeled to the commit that it tags."""

        # Arrange.
        self._three_commits(repo)
        repo.git.tag("-a", "v1.0.0", "-m", "Version 1.0.0", "HEAD~2")
        repo.write("file1.txt", "Fixed content\n")

        # Act.
        result = repo.run(bin, "v1.0.0")

        # Assert.
        assert result.returncode == 0
        assert self._content(repo, "HEAD~2", "file1.txt") == "Fixed content"

    def test_fixup_commit_with_duplicate_subject(self, repo, bin):
        """Test that the named commit is fixed up, even if a later commit has the same subject."""

        # Arrange.
        self._commit(repo, "file1.txt", "first commit")
        self._commit(repo, "file2.txt", "Update")
        self._commit(repo, "file3.txt", "Update")
        repo.write("file2.txt", "Fixed content\n")

        # Act.
        result = repo.run(bin, "HEAD~1")

        # Assert.
        assert result.returncode == 0
        assert self._files(repo, "HEAD~1") == ["file2.txt"]
        assert self._files(repo, "HEAD") == ["file3.txt"]

    def test_fixup_from_subdirectory(self, repo, bin):
        """Test that all changes in the working tree are added, when run from a subdirectory."""

        # Arrange.
        self._three_commits(repo)
        repo.mkdir("sub")
        self._commit(repo, "sub/file4.txt", "fourth commit")
        repo.write("file2.txt", "Fixed content\n")

        # Act.
        result = repo.run(bin, "HEAD~2", cwd=repo.path("sub"))

        # Assert.
        assert result.returncode == 0
        assert self._content(repo, "HEAD~2", "file2.txt") == "Fixed content"
        assert self._status(repo) == []

    def test_fixup_without_editor(self, repo, bin):
        """Test that no editor is opened, even if the configured editors would fail."""

        # Arrange.
        self._three_commits(repo)
        repo.git.config("--local", "core.editor", "false")
        repo.git.config("--local", "sequence.editor", "false")
        repo.write("file2.txt", "Fixed content\n")
        env = {k: v for k, v in os.environ.items() if k != "GIT_EDITOR"}

        # Act.
        result = repo.run(bin, "HEAD~1", env=env)

        # Assert.
        assert result.returncode == 0
        assert self._content(repo, "HEAD~1", "file2.txt") == "Fixed content"

    def test_reflog_entry(self, repo, bin):
        """Test that the fixup is recorded in the reflog, so that it can be undone."""

        # Arrange.
        self._three_commits(repo)
        old_head = repo.git.rev_parse("HEAD")
        repo.write("file2.txt", "Fixed content\n")

        # Act.
        result = repo.run(bin, "HEAD~1")

        # Assert.
        assert result.returncode == 0
        assert repo.git.reflog("-1", "--format=%gs", "main").startswith(
            "fixup (finish): "
        )
        assert repo.git.rev_parse("main@{2}") == old_head

    def test_other_branches_not_moved(self, repo, bin):
        """Test that other branches in the rewritten history are left alone."""

        # Arrange.
        self._three_commits(repo)
        repo.git.branch("other", "HEAD~1")
        other = repo.git.rev_parse("other")
        repo.git.config("--local", "rebase.updateRefs", "true")
        repo.write("file1.txt", "Fixed content\n")

        # Act.
        result = repo.run(bin, "HEAD~2")

        # Assert.
        assert result.returncode == 0
        assert repo.git.rev_parse("other") == other

    def test_fixup_in_detached_head(self, repo, bin):
        """Test that a commit can be fixed up with a detached HEAD, leaving the branch alone."""

        # Arrange.
        self._three_commits(repo)
        main = repo.git.rev_parse("main")
        repo.git.checkout("--detach", "HEAD")
        repo.write("file2.txt", "Fixed content\n")

        # Act.
        result = repo.run(bin, "HEAD~1")

        # Assert.
        assert result.returncode == 0
        assert self._content(repo, "HEAD~1", "file2.txt") == "Fixed content"
        assert repo.git.rev_parse("main") == main
        assert repo.git.branch("--show-current") == ""

    def test_warning_if_already_pushed(self, repo, bin):
        """Test that a warning is shown if the original commit had been pushed."""

        # Arrange.
        self._three_commits(repo)
        remote = tempfile.mkdtemp()
        repo.git.init("--quiet", "--bare", remote)
        repo.git.remote("add", "origin", remote)

        for args in (["HEAD~1"], []):
            repo.git.push("--quiet", "--force", "origin", "main")
            repo.write("file2.txt", f"Fixed content {args}\n")

            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == (
                "warning: The original commit had already been pushed.\n"
                "Force-push the branch to replace it, eg. with 'git push --force-with-lease'.\n"
            )

    def test_no_warning_if_not_pushed(self, repo, bin):
        """Test that no warning is shown if only earlier commits had been pushed."""

        # Arrange.
        self._three_commits(repo)
        remote = tempfile.mkdtemp()
        repo.git.init("--quiet", "--bare", remote)
        repo.git.remote("add", "origin", remote)
        repo.git.push("--quiet", "origin", "HEAD~2:refs/heads/main")
        repo.write("file2.txt", "Fixed content\n")

        # Act.
        result = repo.run(bin, "HEAD~1")

        # Assert.
        assert result.returncode == 0
        assert result.stderr == ""

    def test_warning_if_other_changes_not_restored(self, repo, bin):
        """Test that a warning is shown if the stashed changes cannot be restored cleanly."""

        # Arrange.
        self._three_commits(repo)
        self._hook(
            repo,
            "post-rewrite",
            '[ "$1" = rebase ] || exit 0\n'
            "printf 'Hook content\\n' > file3.txt && git commit --quiet -a -m hook",
        )
        repo.write("file1.txt", "Fixed content\n")
        repo.git.add("file1.txt")
        repo.write("file3.txt", "Unstaged content\n")

        # Act.
        result = repo.run(bin, "HEAD~2")

        # Assert.
        assert result.returncode == 0
        assert result.stderr.endswith(
            "warning: Your other changes could not be restored, and were saved in the stash.\n"
            "Run 'git stash pop' to restore them, and resolve any conflicts.\n"
        )
        assert len(self._stashes(repo)) == 1

    # Conflicts and failures.

    def test_conflict_restores_staged_state(self, repo, bin):
        """Test that a conflict with a later commit changes nothing, with staged changes."""

        # Arrange.
        self._conflicting_commits(repo)
        old_head = repo.git.rev_parse("HEAD")
        target = self._short(repo, "HEAD~1")
        repo.write("file1.txt", "d\n")
        repo.git.add("file1.txt")
        repo.write("file2.txt", "Unstaged content\n")
        repo.write("file4.txt", "Untracked file\n")
        status = self._status(repo)

        # Act.
        result = repo.run(bin, "HEAD~1")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            f"error: The changes conflict with the commits after commit {target}.\n"
            f"Nothing was changed. To resolve it by hand, run 'git commit --fixup={target}', "
            f"then 'git rebase -i --autosquash {target}~1'.\n"
        )
        assert repo.git.rev_parse("HEAD") == old_head
        assert (
            self._status(repo)
            == status
            == ["M  file1.txt", " M file2.txt", "?? file4.txt"]
        )
        assert repo.read("file1.txt") == "d\n"
        assert repo.read("file2.txt") == "Unstaged content\n"
        assert self._stashes(repo) == []
        assert repo.git.branch("--show-current") == "main"

    def test_conflict_restores_working_state(self, repo, bin):
        """Test that a conflict changes nothing, with unstaged changes and untracked files."""

        # Arrange.
        self._conflicting_commits(repo)
        old_head = repo.git.rev_parse("HEAD")
        repo.write("file1.txt", "d\n")
        repo.write("file4.txt", "Untracked file\n")

        # Act.
        result = repo.run(bin, ":/first")

        # Assert.
        assert result.returncode == 1
        assert result.stderr.startswith(
            "error: The changes conflict with the commits after commit "
        )
        assert "'git rebase -i --autosquash --root'.\n" in result.stderr
        assert repo.git.rev_parse("HEAD") == old_head
        assert self._status(repo) == [" M file1.txt", "?? file4.txt"]

    def test_failed_rebase_restores_state(self, repo, bin):
        """Test that Git's error from a failed rebase is shown, without its hints, and nothing is changed."""

        # Arrange.
        self._commit(repo, "file1.txt", "first commit")
        self._commit(repo, "file2.txt", "second commit")
        repo.git.rm("--quiet", "file2.txt")
        repo.git.commit("-m", "third commit")
        old_head = repo.git.rev_parse("HEAD")
        target = self._short(repo, "HEAD~2")
        repo.write("file1.txt", "Fixed content\n")
        repo.git.add("file1.txt")
        repo.write("file2.txt", "Untracked file in the way\n")

        # Act.
        result = repo.run(bin, "HEAD~2")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr.startswith(
            "error: The following untracked working tree files would be overwritten by merge:\n"
        )
        assert "hint:" not in result.stderr
        assert result.stderr.endswith(
            f"error: Failed to fix up commit {target}.\n"
            f"Nothing was changed. To resolve it by hand, run 'git commit --fixup={target}', "
            "then 'git rebase -i --autosquash --root'.\n"
        )
        assert repo.git.rev_parse("HEAD") == old_head
        assert self._status(repo) == ["M  file1.txt", "?? file2.txt"]
        assert repo.read("file2.txt") == "Untracked file in the way\n"

    def test_reject_emptied_commit(self, repo, bin):
        """Test that a commit cannot be fixed up if that would leave it with no changes."""

        # Arrange.
        self._three_commits(repo)
        old_head = repo.git.rev_parse("HEAD")
        target = self._short(repo, "HEAD~1")
        repo.git.rm("--quiet", "file2.txt")

        # Act.
        result = repo.run(bin, "HEAD~1")

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == (
            f"error: The changes would leave commit {target} empty.\n"
            f"Nothing was changed. To drop the commit instead, run 'git rebase -i {target}~1'.\n"
        )
        assert repo.git.rev_parse("HEAD") == old_head
        assert self._status(repo) == ["D  file2.txt"]

    def test_reject_failed_commit(self, repo, bin):
        """Test that Git's failure to make the commit is reported, and the history kept."""

        # Arrange.
        self._three_commits(repo)
        old_head = repo.git.rev_parse("HEAD")
        self._hook(repo, "pre-commit", "echo 'Rejected by hook.' >&2; exit 1")
        repo.write("file2.txt", "Fixed content\n")

        for args, error in (
            (["HEAD~1"], "error: Failed to commit the changes.\n"),
            ([], f"error: Failed to fix up commit {old_head[:7]}.\n"),
        ):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert result.stdout == ""
            assert result.stderr == (
                "Rejected by hook.\n"
                f"{error}"
                "The changes in the working tree were staged, and remain staged.\n"
            )
            assert repo.git.rev_parse("HEAD") == old_head
            assert self._status(repo) == ["M  file2.txt"]
            repo.git.reset("--quiet")

    def test_reject_no_commits(self, repo, bin):
        """Test that the command fails in a repository without commits."""

        # Arrange.
        repo.write("file1.txt", "New file\n")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr == "error: No commits exist to fix up.\n"
        assert self._status(repo) == ["?? file1.txt"]

    def test_reject_unknown_commit(self, repo, bin):
        """Test that a ref that does not name a commit is rejected."""

        # Arrange.
        self._three_commits(repo)
        old_head = repo.git.rev_parse("HEAD")
        repo.write("file1.txt", "Fixed content\n")

        for ref in ("nonexistent", "HEAD~5", "HEAD^{tree}", ""):
            # Act.
            result = repo.run(bin, ref)

            # Assert.
            assert result.returncode == 1
            assert result.stdout == ""
            assert result.stderr == (
                f"error: Unknown commit '{ref}'.\n"
                "Give a commit hash, or a reference such as 'HEAD~2'.\n"
            )
            assert repo.git.rev_parse("HEAD") == old_head
            assert self._status(repo) == [" M file1.txt"]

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
        repo.write("file1.txt", "Fixed content\n")

        # Act.
        result = repo.run(bin, "feature")

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            f"error: Commit {feature[:7]} is not in the checked-out history.\n"
            "Check out a branch that contains the commit, then try again.\n"
        )
        assert repo.git.rev_parse("HEAD") == old_head
        assert repo.git.rev_parse("feature") == feature

    def test_reject_merge_commit_target(self, repo, bin):
        """Test that an earlier merge commit cannot be fixed up."""

        # Arrange.
        self._commit(repo, "file1.txt", "first commit")
        repo.git.checkout("-b", "feature")
        self._commit(repo, "feature.txt", "feature commit")
        repo.git.checkout("main")
        self._commit(repo, "file2.txt", "second commit")
        repo.git.merge("--no-ff", "-m", "merge feature", "feature")
        merge = self._short(repo, "HEAD")
        self._commit(repo, "file3.txt", "third commit")
        old_head = repo.git.rev_parse("HEAD")
        repo.write("file1.txt", "Fixed content\n")

        # Act.
        result = repo.run(bin, "HEAD~1")

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            f"error: Commit {merge} is a merge commit.\n"
            "Only the last commit can be fixed up, if it is a merge commit.\n"
        )
        assert repo.git.rev_parse("HEAD") == old_head
        assert self._status(repo) == [" M file1.txt"]

    def test_reject_commit_before_merge(self, repo, bin):
        """Test that a commit followed by a merge commit cannot be fixed up."""

        # Arrange.
        self._commit(repo, "file1.txt", "first commit")
        repo.git.checkout("-b", "feature")
        self._commit(repo, "feature.txt", "feature commit")
        repo.git.checkout("main")
        self._commit(repo, "file2.txt", "second commit")
        repo.git.merge("--no-ff", "-m", "merge feature", "feature")
        merge = self._short(repo, "HEAD")
        old_head = repo.git.rev_parse("HEAD")
        repo.write("file2.txt", "Fixed content\n")

        for ref in ("HEAD^1", "HEAD^2", "HEAD~2"):
            target = self._short(repo, ref)

            # Act.
            result = repo.run(bin, ref)

            # Assert.
            assert result.returncode == 1
            assert result.stderr == (
                f"error: Commit {target} is followed by merge commit {merge}.\n"
                "Only commits after the last merge commit can be fixed up.\n"
            )
            assert repo.git.rev_parse("HEAD") == old_head
            assert self._status(repo) == [" M file2.txt"]

    @pytest.mark.parametrize("kind", ["fixup", "squash", "amend"])
    def test_reject_pending_fixup_commit(self, repo, bin, kind):
        """Test that a commit cannot be fixed up if a later commit is waiting to be squashed."""

        # Arrange.
        self._three_commits(repo)
        self._commit(repo, "file2.txt", f"{kind}! second commit", content="Later fix\n")
        pending = self._short(repo, "HEAD")
        target = self._short(repo, "HEAD~2")
        old_head = repo.git.rev_parse("HEAD")
        repo.write("file2.txt", "Fixed content\n")

        # Act.
        result = repo.run(bin, "HEAD~2")

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            f"error: Commit {pending} is a '{kind}!' commit that has not been squashed.\n"
            f"Squash it first with 'git rebase -i --autosquash {target}~1', then try again.\n"
        )
        assert repo.git.rev_parse("HEAD") == old_head
        assert self._status(repo) == [" M file2.txt"]

    def test_reject_merge_in_progress(self, repo, bin):
        """Test that the command fails while a merge is in progress."""

        # Arrange.
        self._commit(repo, "file1.txt", "first commit")
        repo.git.checkout("-b", "feature")
        repo.write("file1.txt", "Feature content\n")
        repo.git.commit("-a", "-m", "feature commit")
        repo.git.checkout("main")
        repo.write("file1.txt", "Main content\n")
        repo.git.commit("-a", "-m", "main commit")
        self._git_may_fail("merge", "feature")
        old_head = repo.git.rev_parse("HEAD")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: A merge is in progress.\n"
            "Finish or abort the merge before fixing up a commit.\n"
        )
        assert repo.git.rev_parse("HEAD") == old_head

    def test_reject_rebase_in_progress(self, repo, bin):
        """Test that the command fails while a rebase is in progress."""

        # Arrange.
        self._commit(repo, "file1.txt", "first commit")
        repo.git.checkout("-b", "feature")
        repo.write("file1.txt", "Feature content\n")
        repo.git.commit("-a", "-m", "feature commit")
        repo.git.checkout("main")
        repo.write("file1.txt", "Main content\n")
        repo.git.commit("-a", "-m", "main commit")
        repo.git.checkout("feature")
        self._git_may_fail("rebase", "main")

        # Act.
        result = repo.run(bin)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: A rebase is in progress.\n"
            "Finish or abort the rebase before fixing up a commit.\n"
        )

    def test_reject_outside_repository(self, repo, bin):
        """Test that the command fails outside a Git repository."""

        # Arrange.
        outside = tempfile.mkdtemp()
        env = {**os.environ, "GIT_CEILING_DIRECTORIES": os.path.dirname(outside)}

        # Act.
        result = repo.run(bin, cwd=outside, env=env)

        # Assert.
        assert result.returncode == 1
        assert result.stderr == "error: Not inside a Git repository.\n"

    def test_reject_outside_working_tree(self, repo, bin):
        """Test that the command fails inside the .git directory."""

        # Arrange.
        self._three_commits(repo)

        # Act.
        result = repo.run(bin, cwd=repo.path(".git"))

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: Not inside a Git working tree.\n"
            "Run 'git fixup' from inside a working tree, not a bare repository or a .git directory.\n"
        )

    # Argument validation.

    def test_reject_unknown_option(self, repo, bin):
        """Test that unknown options are rejected, in any position."""

        # Arrange.
        self._three_commits(repo)
        old_head = repo.git.rev_parse("HEAD")
        repo.write("file1.txt", "Fixed content\n")

        for option, args in (
            ("--bogus", ["--bogus"]),
            ("--bogus", ["HEAD~1", "--bogus"]),
            ("-x", ["-x", "HEAD"]),
        ):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 1
            assert result.stdout == ""
            assert result.stderr == (
                f"error: Unknown option '{option}'.\n"
                "Try 'git fixup --help' for more information.\n"
            )

        assert repo.git.rev_parse("HEAD") == old_head
        assert self._status(repo) == [" M file1.txt"]

    def test_reject_multiple_refs(self, repo, bin):
        """Test that a second positional argument is rejected."""

        # Arrange.
        self._three_commits(repo)
        old_head = repo.git.rev_parse("HEAD")
        repo.write("file1.txt", "Fixed content\n")

        # Act.
        result = repo.run(bin, "HEAD~1", "HEAD~2")

        # Assert.
        assert result.returncode == 1
        assert result.stderr == (
            "error: Unexpected argument 'HEAD~2'.\n"
            "Try 'git fixup --help' for more information.\n"
        )
        assert repo.git.rev_parse("HEAD") == old_head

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
            assert "Usage: git fixup [<ref>] [--no-color]" in result.stdout
            assert "--no-color  Disable colored output." in result.stdout

    def test_help_beats_usage_errors(self, repo, bin):
        """Test that --help beats usage errors, and changes nothing, in any position."""

        # Arrange.
        self._three_commits(repo)
        old_head = repo.git.rev_parse("HEAD")
        repo.write("file1.txt", "Fixed content\n")

        for args in (
            ["--bogus", "--help"],
            ["-h", "--bogus"],
            ["a", "b", "-h"],
            ["HEAD~2", "--help"],
        ):
            # Act.
            result = repo.run(bin, *args)

            # Assert.
            assert result.returncode == 0
            assert result.stderr == ""
            assert "Usage: git fixup" in result.stdout

        assert repo.git.rev_parse("HEAD") == old_head
        assert self._status(repo) == [" M file1.txt"]

    # Color.

    def test_force_color(self, repo, bin):
        """Test that FORCE_COLOR enables color when output is not a TTY."""

        # Arrange.
        self._three_commits(repo)
        repo.write("file1.txt", "Fixed content\n")
        env = {**os.environ, "FORCE_COLOR": "1"}

        # Act.
        result = repo.run(bin, "HEAD~2", env=env)

        # Assert.
        assert result.returncode == 0
        assert "\033[" in result.stdout

    def test_no_color_flag(self, repo, bin):
        """Test that --no-color disables color, in either position, even when FORCE_COLOR is set."""

        # Arrange.
        self._three_commits(repo)
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in (["HEAD~1", "--no-color"], ["--no-color", "HEAD"]):
            repo.write("file2.txt", f"Fixed content {args}\n")

            # Act.
            result = repo.run(bin, *args, env=env)

            # Assert.
            assert result.returncode == 0
            assert result.stdout.startswith("success: Fixed up commit ")
            assert "\033[" not in result.stdout

    def test_no_color_flag_on_error(self, repo, bin):
        """Test that --no-color applies to errors, including one from an earlier option."""

        # Arrange.
        env = {**os.environ, "FORCE_COLOR": "1"}

        for args in (["--bogus", "--no-color"], ["--no-color"]):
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
