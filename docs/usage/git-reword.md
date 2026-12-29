# `git reword`

Change the message of the last commit, or of an earlier commit in the
checked-out history.

Only the message is changed. Unlike [`git amend`](./git-amend.md), staged
changes are not added to the commit. The staging index and the working tree
are left exactly as they are, so you can reword a commit even when you have
changes in progress.

Git recreates the reworded commit and its descendants in the checked-out
history. Each commit keeps its content and author. Merge commits retain
parent order and point to the new hashes of any rewritten parents.
Because only messages change, the commits are recreated directly from
their original content, without checking anything out, so there can be no
conflicts. Git's commit hooks are not run. Other branches that contain the
original commits are not changed.

The new message is tidied as `git commit` tidies a message: trailing
whitespace, and leading, trailing, and repeated blank lines, are removed. If
the tidied message is the same as the commit's current message, nothing is
changed.

> [!CAUTION]
> This command rewrites commit history. The reworded commit and every later
> commit get new hashes. If you have already pushed the original commits, then
> you will need to force-push the branch to replace them, which can disrupt
> other people's work. A warning is shown if the original commit is in the
> history of a remote-tracking branch. To undo a reword, run
> `git reset --soft HEAD@{1}` straight afterwards.

## Usage

```
$ git reword [<ref>] [--message <msg>] [--no-color]
```

`<ref>` is the commit to reword. It can be a commit hash, or any reference to a
commit, such as `HEAD~2` or `:/login`. It defaults to `HEAD`, the last commit.
The commit must be in the history of the checked-out branch, or of `HEAD` if it
is detached.

If no message is given with `--message`, then you are prompted to enter a
one-line message. A message that spans several lines may be given with
`--message`. A message that begins with two dashes must be entered at the
prompt, so that it is not taken for an option.

The operation fails if the message is empty, if there are no commits, if
`<ref>` does not name a commit in the checked-out history, or if a merge,
rebase, cherry-pick, or revert is in progress. It also fails if Git cannot make
the new commits, eg. if your user identity is not configured, or cannot update
the branch. Git's own error message is shown above the command's error. In
every case, nothing is changed.

Options:

- `--message <msg>`, `-m <msg>`: Use the given message, rather than prompting
  for one. Quote a message that contains spaces. Can be given only once.
- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).
- `--help`, `-h`: Show usage instructions.

## Examples

Reword the last commit:

```
$ git reword --message "Fix the login form"
success: Reworded commit 3f2a1b7 as 8c4d2e9.
```

Reword an earlier commit. The later commits are recreated on top of it:

```
$ git log --oneline
5e7f9a1 Document session handling
8c4d2e9 Fix teh login form
1a2b3c4 Add session handling

$ git reword HEAD~1 --message "Fix the login form"
success: Reworded commit 8c4d2e9 as 6b1d0f3.
1 later commit was recreated on top of it.

$ git log --oneline
9d3e2c8 Document session handling
6b1d0f3 Fix the login form
1a2b3c4 Add session handling
```

Enter the message at the prompt:

```
$ git reword

New message for commit 9d3e2c8:
> Document the session handling
success: Reworded commit 9d3e2c8 as 4a8c7e2.
```

Reword a commit that has already been pushed:

```
$ git reword HEAD~1 --message "Fix the login form"
success: Reworded commit 8c4d2e9 as 6b1d0f3.
1 later commit was recreated on top of it.
warning: The original commit had already been pushed.
Force-push the branch to replace it, eg. with 'git push --force-with-lease'.
```

## See also

- [`git amend`](./git-amend.md): Amend the last commit with new changes.
- [`git author`](./git-author.md): Change the author of the last commit or an
  earlier specified commit.
- [`git fixup`](./git-fixup.md): Fix something in the most recent commit or an
  earlier specified commit.
- [`git unamend`](./git-unamend.md): Undo the last `git amend` operation.
- [git-commit](https://git-scm.com/docs/git-commit)
