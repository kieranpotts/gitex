# `git unignore`

Stop ignoring local changes to tracked files, by clearing their "assume
unchanged" mark in the staging index. This is an alias for
`git update-index --no-assume-unchanged` and the opposite of the
[`git ignore`](./git-ignore.md) alias.

Git checks the unmarked files for changes again, so changes made to them are
shown by `git status` and are staged by `git add` or `git commit -a`, as they
were before the files were ignored. Any local changes that were made while a
file was ignored are kept, and they show up as soon as the file is unignored.

The path is relative to the current directory, as for `git add`, and it may be
a file, a directory, or a glob pattern, eg. `'*.local.yml'`. The mark is
cleared from every ignored file at the path. Use `:/` as the path to unignore
every file in the working tree, wherever you are in it. When it is done, the
command says how many files it unignored. Tracked files at the path that were
not ignored are left as they are, and they are not counted. Use
[`git ignored`](./git-ignored.md) to list every file whose changes are ignored.

> [!NOTE]
> This command is not related to `.gitignore` files. It does not make Git
> track files that a `.gitignore` file excludes. To do that, remove the
> pattern from the `.gitignore` file instead, or add the file with
> `git add --force`.

## Usage

```
$ git unignore <path> [--no-color]
```

A path is required, and only one path may be given. A file whose name begins
with a dash must be named with a leading `./`, eg. `git unignore ./-notes.txt`,
so that it is not taken for an option.

Unignoring a file that is not ignored is not an error. If the path matches
tracked files but none of them are ignored, then the command says so and
changes nothing.

The operation fails if the path does not match any tracked files, including
when it names an untracked file. It also fails if the path is outside the
repository, or if Git cannot read or update the staging index, in which case
Git's own error message is shown above the command's error. The command also
fails if it is not run inside a Git working tree, eg. outside a Git
repository, in a bare repository, or inside a `.git` directory.

Options:

- `--no-color`: Disable colored output. See [Colored output](../configuration.md#colored-output).
- `--help`, `-h`: Show usage instructions.

## Examples

See the local changes to a configuration file again, after they were ignored
with `git ignore`:

```
$ git ignored
.env

$ git state
## main
 M src/app.js

$ git unignore .env
success: No longer ignoring changes to 1 file.

$ git state
## main
 M .env
 M src/app.js
```

Unignore every ignored file in a directory. Of the tracked files in `config`,
only the two that were ignored are counted:

```
$ git unignore config
success: No longer ignoring changes to 2 files.
```

Unignore the files that match a glob pattern. Quote the pattern, so that Git
expands it rather than the shell:

```
$ git unignore '*.local.yml'
success: No longer ignoring changes to 2 files.
```

Unignore every file in the working tree:

```
$ git unignore :/
success: No longer ignoring changes to 3 files.
```

Unignore a tracked file that is not ignored. Nothing is changed:

```
$ git unignore README.md
No ignored files match 'README.md'. Nothing was changed.
```

An untracked file cannot be unignored:

```
$ git unignore notes.txt
error: No tracked files match 'notes.txt'.
Use 'git ignored' to list the files whose changes are ignored.
```

## See also

- [`git ignore`](./git-ignore.md): Ignore local changes to tracked files, by marking them "assume unchanged".
- [`git ignored`](./git-ignored.md): List the tracked files whose local changes are ignored.
- [`git state`](./git-state.md): Concise view of `git status`.
- [git-update-index](https://git-scm.com/docs/git-update-index#_using_assume_unchanged_bit)
