# `git fell`

Delete all the local branches that have already been merged into the default
branch, or into the specified branch.

> [!CAUTION]
> This command deletes branches without asking for confirmation.

A branch counts as merged if its latest commit is reachable from the target
branch. That means all its commits are already in the target branch, so none of
them are lost when the branch is deleted. A branch with no unique commits of
its own, such as a new branch you recently created but have not yet committed
to, counts as "merged" and is deleted by `git fell`.

Branches that are not merged are left alone. To delete an unmerged branch,
use [`git delete`](./git-delete.md).

Each deleted branch is listed with the commit hash it pointed to, so you
can restore it if you need to.

> [!TIP]
> To restore a deleted branch, run `git branch <branch> <hash>`.

Some branches are never deleted, even if they are merged:

- the target branch and its local counterpart (for example, `develop` for
  `origin/develop`);
- the default branch, `main`, and `master`;
- any branch that is checked out in any worktree.

Only local branches are deleted. Their upstream branches, if any, are left
alone on the remote.

## Usage

```
$ git fell [<branch>] [--no-color]
```

The target branch may be a local branch, or a remote-tracking branch such as
`origin/main`. Use a remote-tracking branch to clean up after your branches have
been merged on the remote, without first pulling the changes into your local
copy of the branch.

If no branch is provided, the default branch is used. That is the branch that
your local `origin/HEAD` ref points to or, if that ref is not set, a local
`main` or `master` branch. If there is no local copy of the default branch, its
remote-tracking branch is used instead, eg. `origin/main`. The remote is not
contacted, so `origin/HEAD` can be out of date. To update it, run
`git remote set-head origin --auto`.

The operation fails if the target branch does not exist, or if no branch is
provided and the default branch cannot be determined.

Options:

- `--no-color`: Disable colored output.
- `--help`, `-h`: Show usage instructions.

## Examples

Delete the branches that have been merged into the default branch:

```
$ git fell
success: Deleted branch 'feature/login' (was 7cf24b8).
success: Deleted branch 'fix/typo' (was 2b1e9d0).
```

Delete the branches that have been merged into `develop`:

```
$ git fell develop
success: Deleted branch 'feature/search' (was 59fecad).
```

Delete the branches that have been merged into `main` on the remote, after
fetching the latest changes:

```
$ git fetch
$ git fell origin/main
success: Deleted branch 'feature/login' (was 7cf24b8).
```

If no branches are merged, nothing is deleted:

```
$ git fell
No branches to delete. None are merged into 'main'.
```

## See also

- [`git delete`](./git-delete.md): Delete a local branch, with confirmation if
  it has unmerged commits.
- [`git default`](./git-default.md): Show the name of the default branch.
- [`git branches`](./git-branches.md): List all branches by order of last
  commit.
- [git-branch `--merged`](https://git-scm.com/docs/git-branch#Documentation/git-branch.txt---mergedcommit)
