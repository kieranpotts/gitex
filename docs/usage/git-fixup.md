# `git fixup`

Fix something in the most recent commit, or in an earlier commit in the
checked-out history, by adding new changes to it.

If you have staged changes, then only those changes are added to the commit,
and your other changes are left as they are. If nothing is staged, then all
the changes in the working tree, including new untracked files, are staged and
added to the commit. Ignored files are not added. The commit keeps its message
and its author. To change the message as well, use
[`git reword`](./git-reword.md) afterwards.

Fixing up the last commit is the same as [`git amend`](./git-amend.md), so it
can be undone with [`git unamend`](./git-unamend.md).

An earlier commit is fixed up in two steps. First, the changes are committed as
a `fixup!` commit, with `git commit --fixup`. Then the `fixup!` commit is
squashed into the earlier commit with `git rebase --interactive --autosquash`,
which is run without opening an editor. The fixed-up commit, and every later
commit in the checked-out history, is recreated. Changes that are not added to
the commit, such as unstaged changes when other changes are staged, are stashed
for the rebase and restored afterwards. In the rare case that they cannot be
restored cleanly, they are kept in the stash, and a warning is shown. Untracked
files are left in place.
Other branches that contain the original commits are not changed.

If the changes conflict with a later commit, or the rebase fails for any other
reason, then the rebase is aborted, and the history, the staging index, and
the working tree are restored to how they were before. The changes that were
staged stay staged, and the changes that were not staged are unstaged again.
You can then resolve the conflicts by hand, as the command suggests.

> [!CAUTION]
> This command rewrites commit history. The fixed-up commit and every later
> commit get new hashes. If you have already pushed the original commits, then
> you will need to force-push the branch to replace them, which can disrupt
> other people's work. A warning is shown if the original commit is in the
> history of a remote-tracking branch. To undo a fixup of an earlier commit,
> find the branch's previous position with `git reflog`, and
> `git reset --soft` to it. The changes that were added come back as staged
> changes.

## Usage

```
$ git fixup [<ref>] [--no-color]
```

`<ref>` is the commit to fix up. It can be a commit hash, or any reference to a
commit, such as `HEAD~2` or `:/login`. It defaults to `HEAD`, the last commit.
The commit must be in the history of the checked-out branch, or of `HEAD` if it
is detached.

The operation fails, and changes nothing, in the following cases.

- There are no commits, or `<ref>` does not name a commit in the checked-out
  history.

- A merge, rebase, cherry-pick, or revert is in progress.

- The commit to fix up is an earlier merge commit, or is followed by a merge
  commit. The rebase would flatten the merges. Only the last commit, or
  commits after the last merge commit, can be fixed up.

- The commit to fix up, or a later commit, is itself a `fixup!`, `squash!`, or
  `amend!` commit that has not been squashed yet. The rebase would squash it
  too.

- The changes conflict with a later commit, or would leave the commit with no
  changes of its own.

- Git cannot make the commit, eg. because a pre-commit hook rejects it. Git's
  own error message is shown above the command's error. If the command had
  staged the changes in the working tree, then they remain staged.

If the working tree is clean, then a message is shown and nothing is changed.

Options:

- `--no-color`: Disable colored output. See [Colored output](../configuration.md#colored-output).
- `--help`, `-h`: Show usage instructions.

## Examples

Add a forgotten file to the last commit:

```
$ git fixup
success: Fixed up commit 3f2a1b7 as 8c4d2e9.
```

Fix a typo in an earlier commit. The later commits are recreated on top of it:

```
$ git log --oneline
5e7f9a1 Document session handling
8c4d2e9 Fix the login form
1a2b3c4 Add session handling

$ git add src/login.js
$ git fixup HEAD~1
success: Fixed up commit 8c4d2e9 as 6b1d0f3.
1 later commit was recreated on top of it.

$ git log --oneline
9d3e2c8 Document session handling
6b1d0f3 Fix the login form
1a2b3c4 Add session handling
```

Find the commit to fix up by searching the commit messages:

```
$ git fixup :/session
success: Fixed up commit 1a2b3c4 as 7f3e1d2.
2 later commits were recreated on top of it.
```

Fix up a commit whose changes conflict with a later commit:

```
$ git fixup HEAD~2
error: The changes conflict with the commits after commit 1a2b3c4.
Nothing was changed. To resolve it by hand, run 'git commit --fixup=1a2b3c4', then 'git rebase -i --autosquash 1a2b3c4~1'.
```

Fix up a commit that has already been pushed:

```
$ git fixup HEAD~1
success: Fixed up commit 8c4d2e9 as 6b1d0f3.
1 later commit was recreated on top of it.
warning: The original commit had already been pushed.
Force-push the branch to replace it, eg. with 'git push --force-with-lease'.
```

## See also

- [`git amend`](./git-amend.md): Amend the last commit with new changes.
- [`git reword`](./git-reword.md): Change the message of the last commit, or an earlier specified commit.
- [`git author`](./git-author.md): Change the author of the last commit or an earlier specified commit.
- [`git unamend`](./git-unamend.md): Undo the last `git amend` operation.
- [git-commit](https://git-scm.com/docs/git-commit)
- [git-rebase](https://git-scm.com/docs/git-rebase)
