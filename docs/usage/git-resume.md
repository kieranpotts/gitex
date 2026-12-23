# `git resume`

Resume the work-in-progress saved by [`git wip`](./git-wip.md). If the last
commit is a WIP commit, it is undone, and its changes are returned to the
working tree, unstaged, ready for you to carry on where you left off.

This is the reverse of `git wip`, which stages every change in the working
tree, including new (untracked) files, and commits them. So `git resume`
leaves all of the changes unstaged, and the files that were new in the WIP
commit become untracked again. The files in the working tree are not changed.

A WIP commit is recognized by its subject line, which is either `WIP` or ends
with ` - WIP`, eg. `Login form - WIP`. The match is case-sensitive. Any other
commit is left alone. Only the last commit is undone, even if the commit before
it is a WIP commit too.

If the WIP commit is the first commit of its branch, eg. in a new repository,
then the branch is returned to its unborn state, with no commits, and every
file in the working tree becomes untracked.

Under the hood, this command runs `git reset --mixed HEAD^`. The hash of the
WIP commit is shown, so it can still be recovered, eg. with `git reset <hash>`.

> [!CAUTION]
> This command rewrites commit history. If you have already pushed the WIP
> commit, it remains in the remote repository. After saving your work again
> with `git wip`, you will need to force-push to replace it.

## Usage

```
$ git resume [--no-color]
```

Changes that you have made since the WIP commit, but not staged, are kept as
they are, and untracked files are left alone. But the operation fails if there
are staged changes, because they would be unstaged and mixed in with the
changes from the WIP commit. Unstage them with `git reset`, or add them to the
WIP commit with `git wip`, then try again.

The operation also fails if the last commit is not a WIP commit, if there are
no commits, or if a merge, rebase, cherry-pick, or revert is in progress. It
fails if the WIP commit has no parent and HEAD is detached, because a detached
HEAD cannot be returned to an unborn state. If Git cannot undo the commit, eg.
because the index is locked, then Git's own error message is shown above the
command's error. It also fails if it is not run inside a Git working tree, eg.
outside a Git repository, in a bare repository, or inside a `.git` directory.

Options:

- `--no-color`: Disable colored output. See [Colored output](../configuration.md#colored-output).
- `--help`, `-h`: Show usage instructions.

## Examples

Pick up the work that you saved yesterday:

```
$ git log --oneline -2
3f2a1b7 (HEAD -> feature/login) Login form - WIP
9c8d7e6 Add login route

$ git resume
success: Resumed work-in-progress from 'Login form - WIP' (was 3f2a1b7).

$ git state
## feature/login
 M src/auth.js
 M src/form.js
?? src/session.js
```

Nothing is undone if the last commit is not a WIP commit:

```
$ git resume
error: The last commit is not a WIP commit.
A WIP commit's subject line is 'WIP' or ends with ' - WIP'. Save one with 'git wip'.
```

Nothing is undone if there are staged changes:

```
$ git resume
error: There are staged changes.
Unstage them with 'git reset', or add them to the WIP commit with 'git wip', then try again.
```

## See also

- [`git wip`](./git-wip.md): Save work-in-progress, as a WIP commit of all changes, to resume later.
- [`git uncommit`](./git-uncommit.md): Undo the last commit but keep the changes.
- [`git state`](./git-state.md): Show a concise view of the working tree's status.
- [git-reset](https://git-scm.com/docs/git-reset)
