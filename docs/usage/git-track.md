# `git track`

Start tracking new files, by staging them in the index. This is an alias for
`git add` and the opposite of the [`git untrack`](./git-untrack.md) alias.

If a path is given, then the changes to the files at that path are staged:
new untracked files, modified files, and deleted files. The path is relative
to the current directory, as for `git add`, and it may be a file, a directory,
or a glob pattern, eg. `'*.md'`. Changes outside the path are left as they
are.

If no path is given, or if the `--all` option is given, then every change in
the whole working tree is staged, even when the command is run from a
subdirectory. Use `git track .` to stage just the changes in the current
directory.

Ignored files are not tracked. They are skipped when a directory or the whole
working tree is staged, and naming an ignored file explicitly is an error. Use
`git add --force` to track an ignored file anyway.

When it is done, the command says how many files it staged. Use
[`git staged`](./git-staged.md) to list them.

## Usage

```
$ git track [<path>] [--all|-A] [--no-color]
```

Only one path may be given. A file whose name begins with a dash must be
named with a leading `./`, eg. `git track ./-notes.txt`, so that it is not
taken for an option.

If there are no changes to stage, then the command says so and succeeds. The
operation fails if the path does not match any files, if the path names an
ignored file, or if Git cannot update the index. Git's own error message is
shown above the command's error. It also fails if it is not run inside a Git
working tree, eg. outside a Git repository, in a bare repository, or inside a
`.git` directory.

Options:

- `--all`, `-A`: Stage every change in the whole working tree. This is the
  default if no path is given. It cannot be combined with a path.
- `--no-color`: Disable colored output. See [Colored output](../configuration.md#colored-output).
- `--help`, `-h`: Show usage instructions.

## Examples

Track a new file. Other changes are not staged:

```
$ git state
## feature/login
 M src/auth.js
?? src/session.js

$ git track src/session.js
success: Staged changes to 1 file.

$ git state
## feature/login
 M src/auth.js
A  src/session.js
```

Stage every change in the whole working tree:

```
$ git track
success: Staged changes to 2 files.
```

Stage the changes in the current directory only:

```
$ cd src
$ git track .
success: Staged changes to 3 files.
```

Nothing is staged if there are no changes:

```
$ git track src/auth.js
No changes to stage.
```

A path that does not match any files is an error:

```
$ git track src/sesion.js
fatal: pathspec 'src/sesion.js' did not match any files
error: Failed to track 'src/sesion.js'.
```

## See also

- [`git untrack`](./git-untrack.md): Stop tracking files, by removing them from the index while keeping them in the working tree.
- [`git staged`](./git-staged.md): List the files with changes staged for committing.
- [`git state`](./git-state.md): Concise view of `git status`.
- [`git unstage`](./git-unstage.md): Remove all changes from the staging index, keeping them in the working tree.
- [git-add](https://git-scm.com/docs/git-add)
