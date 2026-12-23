# `git working`

List the files with unstaged changes in the working tree.

Each tracked file whose copy in the working tree differs from its copy in the
staging index is listed on its own line, with a count of the lines changed and
a graph of the lines added and removed. A summary line follows the list. This
is the same as `git diff --stat`.

A file whose changes have all been staged is not listed, and a file whose
changes have only partly been staged is listed with just its unstaged changes.
A file that has been deleted from the working tree, but not from the staging
index, is listed, as is a new file that has been added with
`git add --intent-to-add`. Untracked and ignored files are not listed. If
there are no unstaged changes, then nothing is listed.

The whole working tree is listed, even when the command is run from a
subdirectory. Paths are shown relative to the root of the working tree, unless
`diff.relative` is set in your Git configuration. The list is printed straight
to the terminal, not through Git's pager.

Use [`git staged`](./git-staged.md) to list the files with staged changes
instead, and [`git state`](./git-state.md) to see staged, unstaged, and
untracked changes together.

## Usage

```
$ git working [--no-color]
```

The operation fails if it is not run inside a Git working tree, eg. outside a
Git repository, in a bare repository, or inside a `.git` directory.

Options:

- `--no-color`: Disable colored output. See [Colored output](../configuration.md#colored-output).

The output is colored by the same rules as the messages that GitEx prints,
whatever the `color.ui` and `color.diff` settings in your Git configuration.

## Examples

List the unstaged changes on a branch with a modified file, a file that is
partly staged, a deleted file, and a new file that is not yet tracked. The
untracked file is not listed:

```
$ git state
## feature/login
MM src/auth.js
 M src/login.js
 D src/legacy.js
?? src/session.js

$ git working
 src/auth.js   |  1 +
 src/legacy.js | 12 ------------
 src/login.js  |  4 ++--
 3 files changed, 3 insertions(+), 14 deletions(-)
```

List the unstaged changes after they have all been staged:

```
$ git add --all
$ git working
```

## See also

- [`git staged`](./git-staged.md): List the files with changes staged for committing.
- [`git state`](./git-state.md): Concise view of `git status`.
- [`git changes`](./git-changes.md): Show the changes introduced in a specified commit, or introduced to the working tree plus staging index since the last commit.
- [`git discard`](./git-discard.md): Discard working changes to one or more files.
- [git-diff](https://git-scm.com/docs/git-diff)
