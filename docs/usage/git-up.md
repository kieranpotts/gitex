# `git up`

Push the new commits of the current branch up to its upstream branch, together
with any annotated tags that point to them. If the branch does not track an
upstream branch yet, it is pushed to a new branch of the same name, and set to
track it.

The remote is fetched first, with `--prune`, so that the command knows the
state of the upstream branch, and remote-tracking branches whose branches have
been deleted from the remote are removed. If the upstream branch has commits
that are not in the current branch, nothing is pushed. If the current branch is
only behind its upstream branch, there is nothing to push, and you are told so.
If the two branches have diverged, the command fails. Pull the new commits
first, with [`git down`](./git-down.md) or `git pull --rebase`, then try again.

Annotated tags that point to the pushed commits, and that are missing from the
remote, are pushed too, with `--follow-tags`. Lightweight tags are not pushed.
A new tag is pushed even if the branch itself has no new commits. Uncommitted
changes are left alone, and are not pushed.

Add the `--force` option to overwrite the upstream branch, removing any commits
from it that are not in the current branch. Use it after you have amended,
rebased, or reset commits that were already pushed. It runs
`git push --force-with-lease --force-if-includes`, so the push is refused if
the upstream branch has commits that the current branch never had, which
someone else has probably pushed. Tags are never force-pushed.

> [!CAUTION]
> With `--force`, this command rewrites the history of the upstream branch.
> It only protects commits that the current branch never had. Commits that it
> once had, including other people's commits that you pulled and then dropped,
> are removed. Anyone who has already pulled the removed commits must reconcile
> their branch with the rewritten one. Avoid force-pushing branches that others
> work on.

## Usage

```
$ git up [--force] [--no-color]
```

The current branch's upstream branch is pushed to, whatever its name and
whichever remote it is on. To see it, run [`git tracking`](./git-tracking.md).

> [!NOTE]
> A branch created with `git switch -c <branch> origin/main`, or the
> equivalent `git checkout -b`, tracks `origin/main`, so `git up` pushes it to
> `main`. To push such a branch to a branch of its own name, first stop
> tracking `main` with `git branch --unset-upstream`.

If the current branch does not track an upstream branch, it is pushed to the
branch of the same name on the default remote, and set to track that branch.
The remote branch is created if it does not exist yet. The default remote is
`origin`, unless the
[`GITEX_DEFAULT_REMOTE_NAME`](../configuration.md#gitex_default_remote_name)
environment variable names another one. A configured upstream branch always
takes precedence over the default remote.

The operation fails if the upstream branch no longer exists on the remote, or
if the upstream branch is a local branch. It also fails if there is no upstream
branch and no default remote, or if the fetch or the push fails. It also fails
if `HEAD` is detached, if the current branch has no commits yet, or if a merge,
rebase, cherry-pick, or revert is in progress.

The `--force` option needs Git 2.30 or later.

Options:

- `--force`: Overwrite the upstream branch, removing commits that are not in the current branch, as long as the current branch once had them.
- `--no-color`: Disable colored output. See [Colored output](../configuration.md#colored-output).
- `--help`, `-h`: Show usage instructions.

## Examples

Push new commits to the upstream branch:

```
$ git up
success: Pushed 2 commits from 'main' to 'origin/main' (18feab5..866f4a1).
```

Push a new branch, which then tracks the remote branch:

```
$ git up
Branch 'feature' has no upstream branch, so pushing to 'origin/feature'.
success: Pushed 3 commits from 'feature' to new branch 'origin/feature' (c2d5e17).
Branch 'feature' now tracks 'origin/feature'.
```

Push a new commit together with the release tag that points to it:

```
$ git up
success: Pushed 1 commit from 'main' to 'origin/main' (866f4a1..1b4e955).
Pushed 1 tag to 'origin': v1.2.0.
```

If there is nothing new to push, nothing is changed:

```
$ git up
Already up to date. Branch 'main' has no new commits to push to 'origin/main'.
```

If someone else has pushed commits that you have not pulled yet, nothing is
pushed:

```
$ git up
error: Branch 'main' and 'origin/main' have diverged.
Nothing was pushed. Run 'git pull --rebase' to rebase onto 'origin/main', then try again. If you rewrote commits that were already pushed, run 'git up --force' instead.
```

Replace a pushed commit that you have amended:

```
$ git up --force
success: Force-pushed 1 commit from 'feature' to 'origin/feature' (7cf24b8...e4f5a6b).
1 commit was removed from 'origin/feature'.
```

The force-push is refused if it would remove commits that you never had:

```
$ git up --force
error: Refusing to force-push, because 'origin/feature' has commits that were never in 'feature'.
Someone else may have pushed them. Run 'git pull --rebase' to keep them, then try again.
```

## See also

- [`git down`](./git-down.md): Pull the latest commits down from the upstream branch, the mirror of `git up`.
- [`git sync`](./git-sync.md): Sync the current branch with its upstream branch, pulling and then pushing.
- [`git push-all`](./git-push-all.md): Push the new commits of all local branches to their upstream branches on a remote.
- [`git br`](./git-br.md): Create a new branch, switch to it, and push it with tracking established.
- [`git tracking`](./git-tracking.md): List all local branches, with the upstream branches they track.
- [git-push `--force-with-lease`](https://git-scm.com/docs/git-push#Documentation/git-push.txt---force-with-leaseltrefnamegt)
- [git-push `--force-if-includes`](https://git-scm.com/docs/git-push#Documentation/git-push.txt---force-if-includes)
