# `git untrack`

Stop tracking files, by removing them from the index while keeping them in the
working tree. This is an alias for `git rm --cached` and the opposite of the
[`git track`](./git-track.md) alias.

The files at the given path are removed from the index, so their deletion is
staged for the next commit. When that commit is made, the files are removed
from the repository, but they are not deleted from your filesystem. From then
on Git lists them as untracked files, unless they match a `.gitignore` rule.
This is useful for a file that was committed by mistake, such as a local
configuration file or a build output. Add the file to `.gitignore` as well, so
that it is not tracked again by accident.

The path is relative to the current directory, as for `git rm`, and it may be
a file, a directory, or a glob pattern, eg. `'*.log'`. Every tracked file at
the path is untracked. Files outside the path are left as they are.

When it is done, the command says how many files it untracked. Use
[`git staged`](./git-staged.md) to list them.

## Usage

```
$ git untrack <path> [--no-color]
```

A path is required, and only one path may be given. Unlike `git track`, there
is no form of the command that acts on the whole working tree, because
committing the result would empty the repository. Use `git untrack .` to
untrack everything in the current directory deliberately. A file whose name
begins with a dash must be named with a leading `./`, eg.
`git untrack ./-notes.txt`, so that it is not taken for an option.

The operation fails if the path does not match any tracked files, including
when it names a file that is not tracked, or if Git cannot update the index.
It also fails if a file has staged changes that are in neither the working
tree nor the last commit, because those changes would be lost. Commit or
unstage them first, or use `git rm --cached --force` to untrack the file
anyway. Git's own error message is shown above the command's error. The
command also fails if it is not run inside a Git working tree, eg. outside a
Git repository, in a bare repository, or inside a `.git` directory.

Options:

- `--no-color`: Disable colored output. See [Colored output](../configuration.md#colored-output).
- `--help`, `-h`: Show usage instructions.

## Examples

Stop tracking a file that was committed by mistake. The file is kept in the
working tree:

```
$ git untrack .env
success: Stopped tracking 1 file.

$ git state
## main
D  .env
?? .env
```

Add the file to `.gitignore` and commit, to remove it from the repository:

```
$ echo .env >> .gitignore
$ git track .gitignore
success: Staged changes to 1 file.

$ git commit -m "Stop tracking .env"
```

Stop tracking a whole directory:

```
$ git untrack build
success: Stopped tracking 12 files.
```

Stop tracking the files that match a glob pattern. Quote the pattern, so that
Git expands it rather than the shell:

```
$ git untrack '*.log'
success: Stopped tracking 3 files.
```

A path that does not match any tracked files is an error:

```
$ git untrack notes.txt
fatal: pathspec 'notes.txt' did not match any files
error: Failed to untrack 'notes.txt'.
```

## See also

- [`git track`](./git-track.md): Start tracking new files, by staging them in the index.
- [`git unstage`](./git-unstage.md): Remove changes from the staging index, without untracking any files. Use it to undo `git track` for changes to files that should stay tracked.
- [`git ignore`](./git-ignore.md): Keep a file tracked, but ignore local changes made to it.
- [`git staged`](./git-staged.md): List the files with changes staged for committing.
- [`git state`](./git-state.md): Concise view of `git status`.
- [git-rm](https://git-scm.com/docs/git-rm)
