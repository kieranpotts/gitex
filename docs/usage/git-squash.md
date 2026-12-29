# `git squash`

Squash-merge a branch into the current branch, staging all its changes to be
committed as one commit.

All the changes made in the given branch, since it diverged from the current
branch, are applied to your working tree and staged, as with
`git merge --squash`. No commit is made. Review the staged changes, then run
`git commit` to commit them as one new commit. Git prepares a commit message
that lists the squashed commits, for you to edit. The new commit is an ordinary
commit, not a merge commit, so the history of the current branch stays linear.
Neither branch's existing history is rewritten, and the squashed branch is left
as it was.

`git squash` runs `git merge --squash --ff` to override your `merge.ff` setting
for this operation. Without `--ff`, Git would reject the squash whenever
`merge.ff` is `false`, or when `merge.ff` is `only` and the branches have
diverged.

Your working tree must have no staged or working changes to tracked files, so
that the squashed changes are not mixed in with other work. Untracked files are
kept. If the squash causes conflicts, it is undone, the conflicting files are
listed, and nothing is changed. You can then squash the branch by hand with
`git merge --squash --ff <branch>`, and resolve the conflicts yourself.

## Usage

```
$ git squash [<branch>] [--no-color]
```

The branch may be a local branch, or a remote-tracking branch such as
`origin/feature/login`. If a local branch and a remote-tracking branch have the
same name, the local branch is used. Tags and other commits are not accepted.
If no branch is provided, you are prompted for one.

If the current branch already contains all the commits of the given branch, or
all its changes, there is nothing to squash, and the command succeeds without
changing anything.

The operation fails if the branch does not exist, if it is the current branch,
if it has no history in common with the current branch, or if the squash
causes conflicts. It also fails if there are staged or working changes to
tracked files, including the staged result of an earlier `git squash` that has
not been committed yet. And it fails if `HEAD` is detached, if the current
branch has no commits yet, or if a merge, rebase, cherry-pick, or revert is in
progress.

Options:

- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).
- `--help`, `-h`: Show usage instructions.

## Examples

Squash a feature branch into `main`, then commit the result:

```
$ git switch main
$ git squash feature/login
success: Squashed 3 commits from 'feature/login' into 'main'.
The changes are staged, but not committed. Run 'git commit' to commit them as one commit, or 'git reset --merge' to undo the squash.
$ git commit
```

Prompt for the branch to squash:

```
$ git squash

Branch to squash into 'main':
> feature/login
success: Squashed 3 commits from 'feature/login' into 'main'.
The changes are staged, but not committed. Run 'git commit' to commit them as one commit, or 'git reset --merge' to undo the squash.
```

If the squash causes conflicts, nothing is changed:

```
$ git squash feature/search
error: Squashing 'feature/search' into 'main' causes conflicts.
  src/search.js
Nothing was changed. To resolve the conflicts by hand, run 'git merge --squash --ff feature/search'.
```

If the current branch already contains the branch, nothing is changed:

```
$ git squash feature/login
Nothing to squash. Branch 'main' already contains 'feature/login'.
```

## See also

- [`git ff`](./git-ff.md): Fast-forward the current branch to the default branch
  or the specified branch.
- [`git pick`](./git-pick.md): Shortcut for `git cherry-pick`. Pick one or more
  commits onto the current branch.
- [`git backup`](./git-backup.md): Create a backup of the current branch or
  another specified branch.
- [`git delete`](./git-delete.md): Delete a local branch. A squashed branch does
  not count as merged, so you are asked to confirm.
- [git-merge `--squash`](https://git-scm.com/docs/git-merge#Documentation/git-merge.txt---squash)
