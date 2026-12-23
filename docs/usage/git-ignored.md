# `git ignored`

List the tracked files whose local changes are ignored.

A file is ignored by [`git ignore`](./git-ignore.md), which marks it as
"assume unchanged" in the staging index. Git then stops checking the file for
changes, so changes made to it are not shown by `git status` and are not staged
by `git add`. Each ignored file is listed on its own line. If no files are
ignored, then nothing is listed.

The whole working tree is listed, even when the command is run from a
subdirectory. Paths are shown relative to the current directory, as for
`git status`, so that they can be passed straight to
[`git unignore`](./git-unignore.md). Paths with unusual characters are quoted,
as configured by `core.quotePath` in your Git configuration.

This command does not list untracked files that are excluded by a `.gitignore`
file. Use `git status --ignored` to see those. Files that are marked "skip
worktree", eg. by a sparse checkout, are not listed either.

## Usage

```
$ git ignored [--no-color]
```

The operation fails if it is not run inside a Git working tree, eg. outside a
Git repository, in a bare repository, or inside a `.git` directory. It also
fails if the staging index cannot be read.

Options:

- `--no-color`: Disable colored output. See [Colored output](../configuration.md#colored-output).

The list of files is never colored. The option applies to the error messages
only.

## Examples

List the ignored files, after local changes to two configuration files have
been ignored with `git ignore`:

```
$ git ignored
.env.local
config/database.yml
```

List the same files from a subdirectory:

```
$ cd config
$ git ignored
../.env.local
database.yml
```

List the ignored files after `database.yml` has been unignored with
`git unignore`:

```
$ git ignored
../.env.local
```

## See also

- [`git ignore`](./git-ignore.md): Ignore local changes to tracked files, by marking them "assume unchanged".
- [`git unignore`](./git-unignore.md): Stop ignoring local changes to tracked files, by clearing their "assume unchanged" mark.
- [`git untrack`](./git-untrack.md): Stop tracking a file, by removing it from the index while keeping it in the working tree.
- [`git state`](./git-state.md): Concise view of `git status`.
- [git-update-index](https://git-scm.com/docs/git-update-index#_using_assume_unchanged_bit)
- [git-ls-files](https://git-scm.com/docs/git-ls-files)
