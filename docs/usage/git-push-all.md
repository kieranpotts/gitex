# `git push-all`

Push the new commits of all local branches up to their upstream branches on a
remote, together with any annotated tags that point to them. The remote is the
default remote, unless you name another one.

The remote is fetched first, with `--prune`, so that the command knows the
state of each upstream branch, and remote-tracking branches whose branches have
been deleted from the remote are removed. Then every local branch that tracks a
branch of the same name on the remote, and has new commits, is pushed to it, in
a single `git push`. No branch is checked out, so the current branch, your
uncommitted changes, and any merge or rebase in progress are left alone.
Uncommitted changes are never pushed.

Annotated tags that point to the pushed commits, and that are missing from the
remote, are pushed too, with `--follow-tags`. Lightweight tags are not pushed.
A new annotated tag is pushed even if its branch is up to date.

Nothing is ever force-pushed. If a branch's upstream branch has commits that are
not in the branch, the branch is not pushed. If the branch is only behind its
upstream branch, there is nothing to push, and you are told so. If the two
branches have diverged, the branch fails. Pull the new commits first, with
[`git down`](./git-down.md) or `git pull --rebase`, then try again. To
overwrite an upstream branch after you have rewritten commits that were already
pushed, use [`git up --force`](./git-up.md) on that branch instead.

## Usage

```
$ git push-all [<remote>] [--no-color]
```

The remote to push to is `<remote>`, if it is given. Otherwise it is the default
remote, which is `origin`, unless the
[`GITEX_DEFAULT_REMOTE_NAME`](../configuration.md#gitex_default_remote_name)
environment variable names another one.

Only the branches that track a branch of the same name on that remote are
pushed. The others are skipped, and nothing is pushed from them:

- A branch that has no upstream branch. It is not pushed to a new remote
  branch, so that local branches stay private until you push them yourself,
  eg. with [`git up`](./git-up.md).
- A branch that tracks a local branch, or a branch on another remote.
- A branch that tracks a branch with a different name, eg. one created with
  `git switch -c feature origin/main`. This is the rule of Git's
  `push.default=simple` setting, and it stops such a branch from being pushed to
  `main` by accident. To push it to its upstream branch, switch to it and run
  `git up`.
- A branch whose upstream branch no longer exists on the remote, which is
  usually a branch that has been merged and deleted. To delete such branches,
  see [`git fell`](./git-fell.md).

Each branch is reported on its own line, in the order of their names: pushed,
already up to date, behind, skipped with the reason, or failed. A branch that
fails does not stop the other branches from being pushed. The command exits
with status 1 if any branch or tag fails to push, which includes a branch that
has diverged from its upstream branch, or a branch or tag that the remote
refuses.

The operation fails, and nothing is pushed, if the remote does not exist, or if
the fetch fails. It also fails outside a Git working tree.

Options:

- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).
- `--help`, `-h`: Show usage instructions.

## Examples

Push the new commits of every branch that tracks a branch on `origin`:

```
$ git push-all
success: Pushed 2 commits from 'feature' to 'origin/feature' (9261c5b..18feab5).
success: Pushed 2 commits from 'main' to 'origin/main' (1b4e955..866f4a1).
Nothing to push from 'old', which is 3 commits behind 'origin/old'.
Skipped 'scratch', which has no upstream branch.
Skipped 'topic', which tracks 'origin/main', a branch with a different name.
```

Push a new commit together with the release tag that points to it:

```
$ git push-all
Already up to date. Branch 'feature' has no new commits to push to 'origin/feature'.
success: Pushed 1 commit from 'main' to 'origin/main' (866f4a1..1b4e955).
Pushed 1 tag to 'origin': v1.2.0.
```

Push the branches that track a branch on another remote:

```
$ git push-all upstream
success: Pushed 1 commit from 'feature' to 'upstream/feature' (c2d5e17..e4f5a6b).
Skipped 'main', which tracks a branch on remote 'origin'.
```

If someone else has pushed commits to a branch that you have not pulled yet,
that branch is not pushed, but the other branches are:

```
$ git push-all
error: Branch 'feature' and 'origin/feature' have diverged.
Nothing was pushed from 'feature'. Switch to it, and run 'git pull --rebase' to rebase onto 'origin/feature', then try again.
success: Pushed 1 commit from 'main' to 'origin/main' (18feab5..866f4a1).
```

## See also

- [`git up`](./git-up.md): Push the new commits of the current branch to its
  upstream branch, or to a new branch of the same name, which is then tracked.
- [`git sync`](./git-sync.md): Sync the current branch with its upstream branch,
  pulling and then pushing.
- [`git tracking`](./git-tracking.md): List all local branches, with the
  upstream branches they track.
- [`git fell`](./git-fell.md): Delete all local branches merged into the default
  or given branch.
