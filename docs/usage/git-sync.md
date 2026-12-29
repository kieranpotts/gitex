# `git sync`

Sync the current branch with its upstream branch, keeping a linear history.
The latest commits are pulled down from the upstream branch, with any local
commits rebased on top of them, and then the new commits are pushed up. This
is the equivalent of [`git down`](./git-down.md) followed by
[`git up`](./git-up.md), and of the branch sync operation of VS Code.

The remote of the upstream branch is fetched once, with `--prune`, so that
remote-tracking branches whose branches have been deleted from the remote are
removed. If the upstream branch has new commits, the current branch is rebased
onto it, with `git rebase --fork-point`, as `git pull --rebase` does. No merge
commit is ever made, whatever your `pull.rebase` setting. The command then
pushes new commits with `--follow-tags`. This also pushes missing annotated
tags on commits reachable from the current branch, even when the branches are
already in sync. Lightweight tags are skipped. The push is never forced.

Your staged and working changes to tracked files are stashed before the rebase,
and restored afterwards. Staged changes stay staged. Untracked files are left
in place. Uncommitted changes are never pushed. If your changes conflict with
the pulled commits, they are restored with conflict markers, and also kept in
the stash, and a warning is shown. The rebased commits are still pushed.
Existing stash entries are never touched.

If the rebase causes conflicts, it is aborted, and nothing is pushed. The
branch, the staging index, and the working tree are restored to how they were
before. The conflicting files are listed, so that you can resolve them by hand
with `git pull --rebase`. The fetched commits are kept in the remote-tracking
branches.

> [!CAUTION]
> This command rewrites commit history. Local commits that are not in the
> upstream branch are recreated on top of the pulled commits, and get new
> hashes, before they are pushed. If you have pushed them to another branch or
> remote, they will need to be force-pushed there. To undo a pull, find the
> branch's previous position with `git reflog`, and `git reset --keep` to it.

## Usage

```
$ git sync [--no-color]
```

The current branch's upstream branch is used, whatever its name and whichever
remote it is on. To see it, run [`git tracking`](./git-tracking.md).

If the current branch does not track an upstream branch, it is synced with the
branch of the same name on the default remote, and set to track that branch.
The remote branch is created if it does not exist yet. The default remote is
`origin`, unless the
[`GITEX_DEFAULT_REMOTE_NAME`](../configuration.md#gitex_default_remote_name)
environment variable names another one. A configured upstream branch always
takes precedence over the default remote.

If the push fails after a successful rebase, the rebased commits are kept, and
you can run `git sync` again. To overwrite the upstream branch after you have
rewritten commits that were already pushed, use `git up --force` instead.

The operation fails if the upstream branch no longer exists on the remote, or
if the upstream branch is a local branch. To pull from a local branch, use
`git down`. It also fails if there is no upstream branch and no default remote,
or if the fetch or the push fails. It also fails if `HEAD` is detached, if the
current branch has no commits yet, or if a merge, rebase, cherry-pick, or
revert is in progress.

Options:

- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).
- `--help`, `-h`: Show usage instructions.

## Examples

Push new local commits, when there is nothing new upstream:

```
$ git sync
success: Pushed 2 commits from 'main' to 'origin/main' (18feab5..866f4a1).
```

Pull a teammate's new commits, when there is nothing new to push:

```
$ git sync
success: Pulled 3 commits from 'origin/main' into 'main' (18feab5..866f4a1).
```

Pull new commits into a branch with unpushed local commits, which are rebased
on top of them, and then pushed:

```
$ git sync
success: Pulled 1 commit from 'origin/main' into 'main' (7cf24b8..c2d5e17).
2 local commits were rebased on top of them.
success: Pushed 2 commits from 'main' to 'origin/main' (b3a9d01..c2d5e17).
```

Sync a new branch, which then tracks the remote branch:

```
$ git sync
Branch 'feature' has no upstream branch, so syncing with 'origin/feature'.
success: Pushed 3 commits from 'feature' to new branch 'origin/feature' (c2d5e17).
Branch 'feature' now tracks 'origin/feature'.
```

If the branches are already in sync and there are no tags to push:

```
$ git sync
Already up to date. Branch 'main' is in sync with 'origin/main'.
```

If the rebase causes conflicts, nothing is changed or pushed:

```
$ git sync
error: Rebasing 'main' onto 'origin/main' causes conflicts.
  src/app.js
Nothing was changed or pushed. To resolve the conflicts by hand, run 'git pull --rebase', then 'git sync' again.
```

## See also

- [`git down`](./git-down.md): Pull the latest commits down from the upstream
  branch, the first half of `git sync`.
- [`git up`](./git-up.md): Push new commits up to the tracked upstream branch,
  the second half of `git sync`.
- [`git tracking`](./git-tracking.md): List all local branches, with the
  upstream branches they track.
- [git-pull `--rebase`](https://git-scm.com/docs/git-pull#Documentation/git-pull.txt---rebasefalsetruemergesinteractive)
