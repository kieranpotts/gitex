# `git backup`

Create a backup of the current branch or another specified branch.

The backup is a new local branch, named `backup/<branch>`, that points to the
same commit as the branch you back up. Nothing else is changed. You stay on the
branch you were on, your staged and working changes are left alone, and the
backup branch does not track any upstream branch.

Make a backup before an operation that rewrites history, such as a rebase or
[`git fixup`](./git-fixup.md). If the operation goes wrong, you can easily
restore the branch from its backup.

> [!TIP]
> To restore a branch from its backup, check out the branch and run
> `git reset --hard backup/<branch>`. This discards any uncommitted changes.

An existing backup is never overwritten. If `backup/<branch>` already exists,
the command fails. Delete the old backup first, eg. with
[`git delete`](./git-delete.md) or `git branch -D backup/<branch>`, then try
again.

## Usage

```
$ git backup [<branch>] [--no-color]
```

If no branch is provided, the current branch is backed up. Only local branches
can be backed up, not remote-tracking branches such as `origin/main`.

The operation fails if the branch does not exist or its backup already exists.
If `HEAD` is detached or the current branch has no commits, name an existing
local branch explicitly, for example `git backup main`.

Options:

- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).
- `--help`, `-h`: Show usage instructions.

## Examples

Back up the current branch:

```
$ git backup
success: Backed up branch 'feature/login' to 'backup/feature/login' (at 7cf24b8).
```

Back up another branch:

```
$ git backup develop
success: Backed up branch 'develop' to 'backup/develop' (at 59fecad).
```

If a backup of the branch already exists, it is kept:

```
$ git backup
error: Backup branch 'backup/feature/login' already exists (at 2b1e9d0).
Run 'git branch -D backup/feature/login' to delete it, then try again.
```

Restore a branch from its backup, after a rebase went wrong:

```
$ git switch feature/login
$ git reset --hard backup/feature/login
```

## See also

- [`git branch`](https://git-scm.com/docs/git-branch)
- [`git branches`](./git-branches.md): List all the local branches, by order of
  last commit.
- [`git delete`](./git-delete.md): Delete a local branch, but only if its
  changes have been merged elsewhere.
- [`git current`](./git-current.md): Show the name of the current branch.
