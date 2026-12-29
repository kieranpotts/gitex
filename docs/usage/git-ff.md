# `git ff`

Fast-forward the current branch to the default branch, or to the specified
branch.

The current branch is moved forward to the latest commit of the target branch.
No merge commit is ever made, whatever your `merge.ff` setting. This only works
if every commit in the current branch is already in the target branch. If each
branch has commits the other lacks, the branches have diverged, and
`git ff` refuses to merge them. Rebase one branch onto the other first, then
try again.

Your staged and working changes are kept. If the fast-forward would overwrite
any of them, or any untracked files, Git refuses, and nothing is changed.

## Usage

```
$ git ff [<branch>] [--no-color]
```

The target branch may be a local branch, or a remote-tracking branch such as
`origin/main`. If a local branch and a remote-tracking branch have the same
name, the local branch is used. Tags and other commits are not accepted.

If no branch is provided, the default branch is used. That is the branch that
your local `origin/HEAD` ref points to or, if that ref is not set, a local
`main` or `master` branch. If there is no local copy of the default branch, its
remote-tracking branch is used instead, eg. `origin/main`. The remote is not
contacted, so `origin/HEAD` can be out of date. To update it, run
`git remote set-head origin --auto`.

If the current branch already contains all the commits of the target branch,
there is nothing to do, and the command succeeds without changing anything.

The operation fails if the branches have diverged, if the target branch does
not exist, or if no branch is provided and the default branch cannot be
determined. It also fails if `HEAD` is detached, if the current branch has no
commits yet, or if a merge, rebase, cherry-pick, or revert is in progress.

Options:

- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).
- `--help`, `-h`: Show usage instructions.

## Examples

Fast-forward `main` to a feature branch that was rebased onto it:

```
$ git switch main
$ git ff feature/login
success: Fast-forwarded branch 'main' to 'feature/login' (7cf24b8..2b1e9d0, 3 commits).
```

Bring a local branch up to date with the remote, after fetching the latest
changes:

```
$ git fetch
$ git ff origin/main
success: Fast-forwarded branch 'main' to 'origin/main' (2b1e9d0..59fecad, 1 commit).
```

Catch up a branch that has no commits of its own with the default branch:

```
$ git ff
success: Fast-forwarded branch 'feature/search' to 'main' (2b1e9d0..59fecad, 2 commits).
```

If the branches have diverged, nothing is merged:

```
$ git ff feature/login
error: Branch 'main' cannot be fast-forwarded to 'feature/login'.
Branch 'main' has commits that are not in 'feature/login'. Rebase one branch onto the other first.
```

If the current branch is already up to date, nothing is changed:

```
$ git ff feature/login
Nothing to fast-forward. Branch 'main' already contains 'feature/login'.
```

## See also

- [`git squash`](./git-squash.md): Squash-merge a branch into the current
  branch, staging its changes to be committed as one commit.
- [`git pick`](./git-pick.md): Shortcut for `git cherry-pick`. Pick one or more
  commits onto the current branch.
- [`git default`](./git-default.md): Show the name of the default branch.
- [`git backup`](./git-backup.md): Create a backup of the current branch or
  another specified branch.
- [git-merge `--ff-only`](https://git-scm.com/docs/git-merge#Documentation/git-merge.txt---ff-only)
