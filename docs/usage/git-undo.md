# `git undo`

Undo all staged and working changes, returning the working tree to the last
commit. A save-point commit records the working tree before the reset. If a
file has both staged and unstaged changes, only its working copy is saved.

This is a safer alternative to `git reset --hard`, whose effects cannot be
undone. Every change in the working tree, including new (untracked) files, is
first saved in a commit with the message `--SAVEPOINT--`, on top of the last
commit. Then the working tree and the staging index are reset to the last
commit. New files, whether staged or untracked, are deleted, and deleted files
are restored. Ignored files are never touched. Changes inside submodules are not
undone.

The save-point commit is not part of the branch's history, but it is recorded
in the reflog, as `undo: --SAVEPOINT--`, and its hash is shown when the changes
are undone. To restore the changes, apply the save-point commit with
`git cherry-pick --no-commit <commit>`. The changes are restored staged, and the
files that were untracked become staged new files. Run
[`git unstage`](./git-unstage.md) afterwards to unstage them.

The save-point commit is made without running any commit hooks, and without
signing. It is made without changing the staging index, so nothing is changed if
it cannot be made.

Before anything is undone, the command lists the files with changes and asks you
to confirm. Type `y`, `Y`, `yes`, `Yes`, or `YES` to undo the changes. Any other
answer, or no answer, aborts the command without changing anything.

To undo the last commit, rather than the changes made since, use
[`git uncommit`](./git-uncommit.md). To discard the working changes to some
files only, use [`git discard`](./git-discard.md).

> [!CAUTION]
> This command deletes uncommitted work, including new files that were never
> staged. The work can be restored from the save-point commit, but only until
> Git expires the reflog entry and garbage-collects the commit, after 30 days by
> default. Keep a note of the save-point commit's hash if you might need it
> later. Ignored files are not saved, but they are not deleted either.

## Usage

```
$ git undo [--no-color]
```

The command acts on the whole working tree, even when it is run from a
subdirectory. The files are listed relative to the root of the repository.
If there are no changes to undo, the command says so and exits successfully,
without asking anything.

The command fails, without changing anything, if there are no commits to return
to, or if a merge, rebase, cherry-pick, or revert is in progress, because the
reset would lose the state of the operation. Finish or abort the operation
instead, eg. with `git merge --abort`. It also fails if it is not run inside a
Git working tree, eg. outside a Git repository, in a bare repository, or inside
a `.git` directory. It exits with status 1 if you decline the confirmation.

If Git cannot save or undo the changes, eg. because the index is locked, then
Git's own error message is shown above the command's error.

Options:

- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).
- `--help`, `-h`: Show usage instructions.

## Examples

Undo all changes since the last commit:

```
$ git state
## main
M  src/app.js
 D README.md
?? notes.txt

$ git undo
  README.md
  notes.txt
  src/app.js
warning: The staged and working changes to 3 files will be undone.
They are saved in a save-point commit first, so that they can be restored. Ignored files are kept.

Undo the changes to 3 files? [y/N]
> y
success: Undid the changes to 3 files, saving them in commit 4e5f6a7.
To restore them, run 'git cherry-pick --no-commit 4e5f6a7'.
```

Restore the changes that were undone:

```
$ git cherry-pick --no-commit 4e5f6a7

$ git state
## main
M  src/app.js
D  README.md
A  notes.txt
```

Find a save-point commit later, in the reflog:

```
$ git reflog
9c8d7e6 (HEAD -> main) HEAD@{0}: reset: moving to 9c8d7e6b1f0a4c2d8e3b5a7c9d1e2f3a4b5c6d7e
4e5f6a7 HEAD@{1}: undo: --SAVEPOINT--
9c8d7e6 (HEAD -> main) HEAD@{2}: commit: Add login route
```

Answer anything other than yes to keep the changes:

```
$ git undo
  src/app.js
warning: The staged and working changes to 1 file will be undone.
They are saved in a save-point commit first, so that they can be restored. Ignored files are kept.

Undo the changes to 1 file? [y/N]
> n
Aborted. Nothing was changed.
```

## See also

- [`git discard`](./git-discard.md): Discard the working changes to one or more
  files, permanently, keeping staged changes and untracked files.
- [`git unstage`](./git-unstage.md): Remove all changes from the staging index,
  keeping them in the working tree.
- [`git uncommit`](./git-uncommit.md): Undo the last commit but keep the
  changes.
- [`git wip`](./git-wip.md): Save work-in-progress in a WIP commit, to resume
  later, instead of undoing it.
- [`git state`](./git-state.md): Show a concise view of the working tree's
  status.
- [git-reset](https://git-scm.com/docs/git-reset)
- [git-reflog](https://git-scm.com/docs/git-reflog)
