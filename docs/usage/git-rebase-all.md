# `git rebase-all`

Rebase all local branches onto the trunk branch. The trunk branch is the
default branch, unless you name another base branch.

Every local branch other than the base branch is rebased onto the base branch,
one at a time, in the order of their names, as with
`git rebase <base> <branch>`. A branch that already contains the base branch is
left as it is. A branch with no commits of its own is simply fast-forwarded.
Commits whose changes are already in the base branch are left out, as
`git rebase` always does. Nothing is fetched, so the base branch is used as it
is locally. To bring it up to date first, switch to it and run
[`git down`](./git-down.md).

Each branch is checked out in turn to be rebased. Your staged and working
changes, and your untracked files, are stashed first, and restored afterwards.
Staged changes stay staged. Ignored files are left in place. At the end, the
branch that you had checked out is checked out again, even if some branches
failed. If your changes conflict with the rebased commits of that branch, they
are restored with conflict markers, and also kept in the stash, and a warning
is shown. Existing stash entries are never touched.

If the rebase of a branch causes conflicts, it is aborted, and the branch is
left as it was. The conflicting files are listed, so that you can resolve them
by hand with `git rebase`. The other branches are still rebased.

> [!CAUTION]
> This command rewrites commit history. The commits of each rebased branch are
> recreated on top of the base branch, and get new hashes. Merge commits in a
> branch are not kept, and the branch's history is made linear. A branch built
> on another branch is rebased onto the base branch on its own, so the commits
> that the two branches share are copied into each of them. If you have already
> pushed a branch, it will need to be force-pushed, and a warning is shown for
> each such branch. To undo the rebase of a branch, find its previous position
> with `git reflog show <branch>`, and reset the branch to it.

## Usage

```
$ git rebase-all [<base>] [--no-color]
```

The base branch is `<base>`, if it is given. It may be a local branch, or a
remote-tracking branch such as `origin/main`. A local branch is preferred if
both exist with the same name. With a remote-tracking branch as the base, the
local branch of the same name is rebased onto it too.

If no base branch is given, the default branch is used. That is the branch that
the local `origin/HEAD` ref points to or, if that ref is not set, a local `main`
or `master` branch. If there is no local copy of the default branch, its
remote-tracking branch, eg. `origin/main`, is used instead. The remote is not
contacted. To update a stale `origin/HEAD`, run
`git remote set-head origin --auto`.

A branch that is checked out in another worktree is skipped, and is not
changed. Rebasing it would leave that worktree out of step with its branch.

Each branch is reported on its own line, in the order of their names: rebased,
fast-forwarded, already up to date, skipped with the reason, or failed. A
branch that fails does not stop the other branches from being rebased. The
command exits with status 1 if any branch fails.

The operation fails, and nothing is changed, if the base branch does not exist,
or if the default branch cannot be determined. It also fails outside a Git
working tree, if `HEAD` is detached, if the current branch has no commits yet,
or if a merge, rebase, cherry-pick, revert, or bisect is in progress.

Options:

- `--no-color`: Disable colored output. See [Colored output](../configuration.md#colored-output).
- `--help`, `-h`: Show usage instructions.

## Examples

Rebase every branch onto the default branch, `main`:

```
$ git rebase-all
Already up to date. Branch 'docs' contains 'main'.
success: Rebased 'feature' onto 'main' (9261c5b..18feab5, 2 commits).
success: Fast-forwarded 'old' to 'main' (1b4e955..866f4a1).
Skipped 'review', which is checked out in another worktree, at '/home/me/project-review'.
```

Rebase every branch onto another base branch:

```
$ git rebase-all develop
success: Rebased 'feature' onto 'develop' (c2d5e17..e4f5a6b, 1 commit).
success: Fast-forwarded 'main' to 'develop' (7cf24b8..c2d5e17).
```

Rebase a branch that has already been pushed:

```
$ git rebase-all
success: Rebased 'feature' onto 'main' (9261c5b..18feab5, 2 commits).
warning: Branch 'feature' had commits that were already pushed.
Force-push 'feature' to replace them, eg. by switching to it and running 'git up --force'.
```

If the rebase of one branch causes conflicts, that branch is not changed, but
the other branches are rebased:

```
$ git rebase-all
success: Rebased 'alpha' onto 'main' (9261c5b..18feab5, 1 commit).
error: Rebasing 'conflict' onto 'main' causes conflicts.
  src/app.js
Branch 'conflict' was not changed. To resolve the conflicts by hand, switch to it and run 'git rebase main'.
success: Rebased 'zulu' onto 'main' (1b4e955..866f4a1, 1 commit).
```

## See also

- [`git down`](./git-down.md): Pull upstream commits into the current branch, rebasing local commits.
- [`git push-all`](./git-push-all.md): Push the new commits of all local branches to their upstream branches.
- [`git ff`](./git-ff.md): Fast-forward the current branch to the default branch, or to the specified branch.
- [`git default`](./git-default.md): Show the name of the default branch.
- [`git up`](./git-up.md): Push the new commits of the current branch, or force-push rewritten commits with `--force`.
- [git-rebase](https://git-scm.com/docs/git-rebase)
