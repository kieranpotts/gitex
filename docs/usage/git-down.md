# `git down`

Pull the latest commits down from the upstream branch into the current branch,
rebasing any local commits on top of them. A shortcut for `git pull --rebase`.

The remote of the upstream branch is fetched first, with `--prune`, so that
remote-tracking branches whose branches have been deleted from the remote are
removed. Then the current branch is rebased onto the upstream branch, with
`git rebase --fork-point`, as `git pull --rebase` does. If the current branch
has no commits of its own, it is simply fast-forwarded. No merge commit is ever
made, whatever your `pull.rebase` setting. If the upstream branch has no new
commits, there is nothing to do, and nothing is changed.

Your staged and working changes to tracked files are stashed before the rebase,
and restored with their staging intact if possible. Untracked files are left
in place. If the rebase would overwrite an untracked file, Git refuses, and
your branch stays unchanged.

If restoring your changes causes conflicts, the pull still succeeds. You get
a warning and a copy of your changes stays in the stash. If only the staged
changes conflict, Git restores the working tree without restoring the original
staging index. If the working changes conflict, resolve the conflicts in the
working tree. Check `git status` before committing. Existing stash entries
are never touched.

If the rebase causes conflicts, it is aborted, and the branch, the staging
index, and the working tree are restored to how they were before. The
conflicting files are listed, so that you can resolve them by hand with
`git pull --rebase`. The fetched commits are kept in the remote-tracking
branches.

> [!CAUTION]
> This command rewrites commit history. Local commits that are not in the
> upstream branch are recreated on top of the pulled commits, and get new
> hashes. If you have pushed them to another branch or remote, they will need
> to be force-pushed there. To undo a pull, find the branch's previous position
> with `git reflog`, and `git reset --keep` to it.

## Usage

```
$ git down [--no-color]
```

The current branch's upstream branch is used, whatever its name and whichever
remote it is on. To see it, run [`git tracking`](./git-tracking.md). If the
upstream branch is a local branch, nothing is fetched.

If the current branch does not track an upstream branch, the branch of the same
name on the default remote is used instead, if there is one. The default remote
is `origin`, unless the
[`GITEX_DEFAULT_REMOTE_NAME`](../configuration.md#gitex_default_remote_name)
environment variable names another one. The branch's tracking configuration is
not changed. To track the remote branch, use [`git up`](./git-up.md), or
`git branch --set-upstream-to`.

The operation fails if the upstream branch no longer exists on the remote, if
there is no upstream branch to fall back on, or if the fetch fails. It also
fails if `HEAD` is detached, if the current branch has no commits yet, or if a
merge, rebase, cherry-pick, or revert is in progress.

Options:

- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).
- `--help`, `-h`: Show usage instructions.

## Examples

Pull a teammate's new commits into a branch that has no commits of its own:

```
$ git down
success: Pulled 3 commits from 'origin/main' into 'main' (18feab5..866f4a1).
```

Pull new commits into a branch with unpushed local commits, which are rebased
on top of them:

```
$ git down
success: Pulled 1 commit from 'origin/main' into 'main' (7cf24b8..c2d5e17).
2 local commits were rebased on top of them.
```

If there is nothing new upstream, nothing is changed:

```
$ git down
Already up to date. Branch 'main' contains 'origin/main'.
```

Pull from the branch of the same name on another remote, for a branch that
tracks no upstream branch:

```
$ GITEX_DEFAULT_REMOTE_NAME=upstream git down
Branch 'main' has no upstream branch, so pulling from 'upstream/main'.
success: Pulled 2 commits from 'upstream/main' into 'main' (1b4e955..866f4a1).
```

If the rebase causes conflicts, nothing is changed:

```
$ git down
error: Rebasing 'main' onto 'origin/main' causes conflicts.
  src/app.js
Nothing was changed. To resolve the conflicts by hand, run 'git pull --rebase'.
```

## See also

- [`git up`](./git-up.md): Push new commits up to the tracked upstream branch,
  the mirror of `git down`.
- [`git sync`](./git-sync.md): Sync the current branch with its upstream branch,
  pulling and then pushing.
- [`git tracking`](./git-tracking.md): List all local branches, with the
  upstream branches they track.
- [`git ff`](./git-ff.md): Fast-forward the current branch to the default
  branch, or to the specified branch.
- [git-pull `--rebase`](https://git-scm.com/docs/git-pull#Documentation/git-pull.txt---rebasefalsetruemergesinteractive)
