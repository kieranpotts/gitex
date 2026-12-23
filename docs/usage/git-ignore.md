# `git ignore`

Ignore local changes to tracked files, by marking them "assume unchanged" in
the staging index. This is an alias for `git update-index --assume-unchanged`
and the opposite of the [`git unignore`](./git-unignore.md) alias.

Git stops checking the marked files for changes, so changes made to them are
not shown by `git status` and are not staged by `git add` or `git commit -a`.
This is useful, for example, for local changes to a configuration file that is
checked in to source control, which should never be committed. The files stay
tracked, and their committed content is unchanged. The mark is kept in your
local staging index only. It is not committed, and it is not shared with other
clones of the repository.

The path is relative to the current directory, as for `git add`, and it may be
a file, a directory, or a glob pattern, eg. `'*.local.yml'`. Every tracked file
at the path is marked. Files outside the path are left as they are. When it is
done, the command says how many files it marked. Use
[`git ignored`](./git-ignored.md) to list every file whose changes are ignored.

> [!NOTE]
> This command is not related to `.gitignore` files, which keep untracked
> files from being tracked. It works on tracked files only. To ignore an
> untracked file, add it to a `.gitignore` file instead.

> [!WARNING]
> Use this command sparingly. Git's documentation describes the "assume
> unchanged" mark as a hint to improve performance, not as a way to ignore
> changes to tracked files, and Git does not always respect it. If a merge, a
> pull, or a checkout needs to update a marked file, eg. because the file was
> changed upstream, then Git fails rather than overwrite your changes, and you
> must deal with the file by hand. `git stash` does not stash the changes
> either. Run `git unignore` on the file to see its changes again.

## Usage

```
$ git ignore <path> [--no-color]
```

A path is required, and only one path may be given. A file whose name begins
with a dash must be named with a leading `./`, eg. `git ignore ./-notes.txt`,
so that it is not taken for an option. Ignoring a file that is already ignored
is not an error.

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

Ignore local changes to a configuration file. Its changes are no longer shown
by `git state`:

```
$ git state
## main
 M .env
 M src/app.js

$ git ignore .env
success: Ignoring changes to 1 file.

$ git state
## main
 M src/app.js

$ git ignored
.env
```

Ignore local changes to every tracked file in a directory:

```
$ git ignore config
success: Ignoring changes to 3 files.
```

Ignore local changes to the tracked files that match a glob pattern. Quote
the pattern, so that Git expands it rather than the shell:

```
$ git ignore '*.local.yml'
success: Ignoring changes to 2 files.
```

An untracked file cannot be ignored with this command:

```
$ git ignore notes.txt
error: No tracked files match 'notes.txt'.
Only tracked files can be ignored. Use a .gitignore file to ignore untracked files.
```

## See also

- [`git unignore`](./git-unignore.md): Stop ignoring local changes to tracked files, by clearing their "assume unchanged" mark.
- [`git ignored`](./git-ignored.md): List the tracked files whose local changes are ignored.
- [`git untrack`](./git-untrack.md): Stop tracking files, by removing them from the index while keeping them in the working tree.
- [`git state`](./git-state.md): Concise view of `git status`.
- [git-update-index](https://git-scm.com/docs/git-update-index#_using_assume_unchanged_bit)
- [gitignore](https://git-scm.com/docs/gitignore)
