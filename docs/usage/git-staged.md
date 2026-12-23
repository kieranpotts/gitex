# `git staged`

List the files with changes staged for committing.

Each file whose copy in the staging index differs from its copy in the last
commit is listed on its own line, with a count of the lines changed and a graph
of the lines added and removed. A summary line follows the list. This is the
same as `git diff --cached --stat`.

A file whose changes have not been staged is not listed, and a file whose
changes have only partly been staged is listed with just its staged changes.
New files that have been added, files that have been removed with `git rm`,
and files that have been renamed with `git mv` are all listed. A new file that
has been added with `git add --intent-to-add` is not listed, because its
content has not been staged yet. Untracked and ignored files are not listed.
If there are no staged changes, then nothing is listed.

In a repository with no commits yet, every file in the staging index is listed
as a new file.

The whole working tree is listed, even when the command is run from a
subdirectory. Paths are shown relative to the root of the working tree, unless
`diff.relative` is set in your Git configuration. The list is printed straight
to the terminal, not through Git's pager.

Use [`git working`](./git-working.md) to list the files with unstaged changes
instead, and [`git state`](./git-state.md) to see staged, unstaged, and
untracked changes together.

## Usage

```
$ git staged [--no-color]
```

The operation fails if it is not run inside a Git working tree, eg. outside a
Git repository, in a bare repository, or inside a `.git` directory.

Options:

- `--no-color`: Disable colored output. See [Colored output](../configuration.md#colored-output).

The output is colored by the same rules as the messages that GitEx prints,
whatever the `color.ui` and `color.diff` settings in your Git configuration.

## Examples

List the staged changes on a branch with a modified file, a file that is
partly staged, a removed file, a new file that has been added, and a new file
that is not yet tracked. The untracked file is not listed, and only the staged
part of the partly staged file is counted:

```
$ git state
## feature/login
MM src/auth.js
M  src/login.js
D  src/legacy.js
A  src/session.js
?? src/notes.txt

$ git staged
 src/auth.js    |  2 +-
 src/legacy.js  | 12 ------------
 src/login.js   |  4 ++--
 src/session.js | 20 ++++++++++++++++++++
 4 files changed, 23 insertions(+), 15 deletions(-)
```

List the staged changes after they have all been committed:

```
$ git commit --message "Add sessions to the login"
$ git staged
```

## See also

- [`git working`](./git-working.md): List the files with unstaged changes in the working tree.
- [`git state`](./git-state.md): Concise view of `git status`.
- [`git changes`](./git-changes.md): Show the changes introduced in a specified commit, or introduced to the working tree plus staging index since the last commit.
- [`git unstage`](./git-unstage.md): Remove all changes from the staging index, keeping them in the working tree.
- [git-diff](https://git-scm.com/docs/git-diff)
