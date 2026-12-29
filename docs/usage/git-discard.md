# `git discard`

Discard the working changes to one or more files. The changes are lost
permanently.

This is the equivalent of the "Discard Changes" operation in VS Code's built-in
Git GUI, for tracked files. Each tracked file at the given paths is restored to
its staged version, if it has one, or else to its version in the last commit,
as for `git checkout -- <path>`. A tracked file that was deleted from the
working tree is restored.

Only working changes are discarded. Staged changes are kept, so use
[`git unstage`](./git-unstage.md) first to discard those too. Untracked files
and ignored files are never touched, not even inside a named directory, so new
files are not deleted. To discard all staged and working changes in a way that
can be undone, use [`git undo`](./git-undo.md) instead.

Before anything is discarded, the command lists the files with working changes
and asks you to confirm. Type `y`, `Y`, `yes`, `Yes`, or `YES` to discard the
changes. Press Enter or give any other answer to keep them.

> [!CAUTION]
> This command permanently deletes uncommitted work. The discarded changes were
> never committed, so they cannot be recovered with `git reflog` or any other
> Git command. Check the list of files carefully before you confirm, and run
> `git diff` to review the changes first if you are unsure.

## Usage

```
$ git discard <path>... [--no-color]
```

At least one path is required, and several paths may be given. Each path is
relative to the current directory, as for `git checkout`, and it may be a file,
a directory, or a glob pattern. Quote patterns such as `'*.css'` so Git expands
them. The command lists changed files relative to the repository root and
leaves other files alone. If a filename starts with a dash, prefix it with
`./` so GitEx treats it as a path, as in `git discard ./-notes.txt`.

If none of the files at the paths have working changes, the command says so
and exits successfully, without asking anything.

The command fails, without discarding anything, if any path does not match a
tracked file, including when it names an untracked file. Git's own error
message is shown above the command's error. It also fails if any of the files
have unresolved merge conflicts, if Git cannot update the working tree, or if
it is not run inside a Git working tree, e.g., outside a Git repository, in a
bare repository, or inside a `.git` directory. It exits with status 1 if you
decline the confirmation.

Options:

- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).
- `--help`, `-h`: Show usage instructions.

## Examples

Discard the working changes to one file:

```
$ git discard README.md
  README.md
warning: The working changes to 1 file will be lost permanently.
Staged changes, untracked files, and ignored files are kept.

Discard the working changes to 1 file? [y/N]
> y
success: Discarded the working changes to 1 file.
```

Discard the working changes to every tracked file in a directory, and to
another file. New files in the directory are kept:

```
$ git discard src docs/index.md
  docs/index.md
  src/app.js
  src/style.css
warning: The working changes to 3 files will be lost permanently.
Staged changes, untracked files, and ignored files are kept.

Discard the working changes to 3 files? [y/N]
> y
success: Discarded the working changes to 3 files.
```

Answer anything other than yes to keep the changes:

```
$ git discard README.md
  README.md
warning: The working changes to 1 file will be lost permanently.
Staged changes, untracked files, and ignored files are kept.

Discard the working changes to 1 file? [y/N]
> n
Aborted. Nothing was changed.
```

A path that does not match any tracked files is an error:

```
$ git discard notes.txt
error: pathspec 'notes.txt' did not match any file(s) known to git
Did you forget to 'git add'?
error: Every path must match at least one tracked file.
Untracked files are never discarded. Delete them yourself if they are not wanted.
```

## See also

- [`git unstage`](./git-unstage.md): Remove changes from the staging index,
  keeping them in the working tree.
- [`git undo`](./git-undo.md): Discard all staged and working changes, keeping a
  save-point commit from which they can be restored.
- [`git working`](./git-working.md): List the files with unstaged changes in the
  working tree.
- [`git state`](./git-state.md): Concise view of `git status`.
- [git-checkout](https://git-scm.com/docs/git-checkout)
