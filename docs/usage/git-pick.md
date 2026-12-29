# `git pick`

Shortcut for `git cherry-pick`. Pick one or more commits onto the current
branch. Parameters are forwarded.

Every argument except `--no-color`, `--help`, and `-h` is forwarded to
`git cherry-pick`, so you can use its options, such as `-x`, `-n`, and
`-m <parent-number>`, and ranges of commits, such as `main..feature/login`.
Git's own output is shown, followed by a summary of what was picked. A detached
`HEAD` is allowed.

Your working tree must have no staged or working changes to tracked files, so
that the picked changes are not mixed in with other work. Untracked files are
kept. Unlike a plain `git cherry-pick`, a pick that causes conflicts is not left
in progress. The whole cherry-pick is aborted, the conflicting files are
listed, and nothing is changed, even if some of the commits had already been
picked. You can then run `git cherry-pick` with the same parameters, and
resolve the conflicts yourself.

## Usage

```
$ git pick <commit>... [<option>...] [--no-color]
$ git pick (--continue | --skip | --abort | --quit) [--no-color]
```

The commits are picked in the order given. See
[git-cherry-pick](https://git-scm.com/docs/git-cherry-pick) for the options
that are forwarded.

If you give only one commit, and its changes are already in `HEAD`, there is
nothing to pick, and the command succeeds without changing anything. If you
give several commits, and one of them has no changes to pick, the command
fails, and nothing is changed. Leave that commit out, or pass
`--keep-redundant-commits` to pick it as an empty commit.

A merge commit can only be picked with `-m <parent-number>`, which names the
parent that its changes are taken relative to, usually `1`.

The operation fails if a commit does not exist, if a pick causes conflicts, or
if there are staged or working changes to tracked files. It also fails if the
current branch has no commits yet, or if a merge, rebase, cherry-pick, or revert
is in progress.

The sequencer options `--continue`, `--skip`, `--abort`, and `--quit` are
forwarded as they are, without any of these checks. They manage a cherry-pick
that you started with `git cherry-pick`.

Options:

- `--no-color`: Disable colored output. It is not forwarded to
  `git cherry-pick`. See [Colored output](../configuration.md#colored-output).
- `--help`, `-h`: Show usage instructions. It is not forwarded to
  `git cherry-pick`.

## Examples

Pick a commit onto the current branch:

```
$ git pick a1b2c3d
[main 9f8e7d6] Fix the login form
 Date: Tue Dec 8 10:12:44 2026 +0000
 1 file changed, 2 insertions(+), 1 deletion(-)
success: Picked 1 commit onto 'main'.
```

Pick every commit in `feature/login` that is not in `main`, recording where
each one came from:

```
$ git pick -x main..feature/login
```

Pick the changes of two commits without committing them:

```
$ git pick -n a1b2c3d e4f5a6b
success: Picked the changes onto 'main'.
The changes are staged, but not committed. Run 'git commit' to commit them, or 'git reset --merge' to undo the pick.
```

If a pick causes conflicts, nothing is changed:

```
$ git pick e4f5a6b
Auto-merging src/search.js
CONFLICT (content): Merge conflict in src/search.js
error: could not apply e4f5a6b... Add search filters
error: Picking commit e4f5a6b onto 'main' causes conflicts.
  src/search.js
Nothing was changed. To resolve the conflicts by hand, run 'git cherry-pick' with the same arguments.
```

If the commit's changes are already in the current branch, nothing is changed:

```
$ git pick a1b2c3d
Nothing to pick. The changes in commit a1b2c3d are already in 'main'.
```

## See also

- [`git ff`](./git-ff.md): Fast-forward the current branch to the default branch
  or the specified branch.
- [`git squash`](./git-squash.md): Squash-merge a branch into the current
  branch, staging its changes to be committed as one commit.
- [`git backup`](./git-backup.md): Create a backup of the current branch or
  another specified branch.
- [git-cherry-pick](https://git-scm.com/docs/git-cherry-pick)
