# `git unstage`

Remove all changes from the staging index, keeping them in the working tree.
This is an alias for `git reset`, and it undoes [`git track`](./git-track.md).

Every staged change in the whole repository is unstaged, even when the command
is run from a subdirectory, so that the index matches the last commit again.
The changes themselves are kept in the working tree, where they can be staged
again, so nothing is lost. Staged modifications and deletions become unstaged
changes, and newly staged files become untracked again. Changes that were not
staged, and untracked files, are left as they are. In a repository with no
commits yet, every file is removed from the index.

Unlike `git reset` with no arguments, the command does not cancel a merge,
cherry-pick, or revert that is in progress. Unstaging resolved files during a
merge leaves the merge in progress, so you can stage them again and commit.

When it is done, the command says how many files it unstaged. A renamed file
counts as two files, the old and the new. Use
[`git working`](./git-working.md) to list them.

Unstaging only removes changes from the index. Use
[`git untrack`](./git-untrack.md) instead to stop tracking a file, so that its
deletion is committed while the file is kept on disk.

## Usage

```
$ git unstage [--no-color]
```

The command takes no path, and always unstages every staged change. Use
`git restore --staged <path>` to unstage the changes to particular files.

If there are no staged changes, then the command says so and succeeds. The
operation fails, without unstaging anything, if there are unresolved merge
conflicts, because unstaging would lose the record of the conflicts. Resolve
the conflicts first, or abort the merge with `git merge --abort`. It also fails
if Git cannot update the index, in which case Git's own error message is shown
above the command's error, or if it is not run inside a Git working tree, eg.
outside a Git repository, in a bare repository, or inside a `.git` directory.

Options:

- `--no-color`: Disable colored output. See [Colored output](../configuration.md#colored-output).
- `--help`, `-h`: Show usage instructions.

## Examples

Unstage every staged change:

```
$ git state
## feature/login
M  src/auth.js
A  src/session.js
 M README.md

$ git unstage
success: Unstaged changes to 2 files.

$ git state
## feature/login
 M README.md
 M src/auth.js
?? src/session.js
```

Nothing is unstaged if there are no staged changes:

```
$ git unstage
No changes to unstage.
```

The command refuses to run while there are merge conflicts:

```
$ git unstage
error: Cannot unstage changes while there are unresolved merge conflicts.
Resolve the conflicts first, or abort the operation that caused them, eg. with 'git merge --abort'.
```

## See also

- [`git track`](./git-track.md): Start tracking new files, by staging them in the index.
- [`git untrack`](./git-untrack.md): Stop tracking files, by removing them from the index while keeping them in the working tree.
- [`git discard`](./git-discard.md): Discard the working changes to one or more files.
- [`git staged`](./git-staged.md): List the files with changes staged for committing.
- [`git working`](./git-working.md): List the files with unstaged changes in the working tree.
- [git-reset](https://git-scm.com/docs/git-reset)
