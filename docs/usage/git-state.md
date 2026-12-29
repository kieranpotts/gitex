# `git state`

Show the current branch and changed files in short format.

The state of the working tree and the staging index is shown in the short
format of `git status`, with a header line that adds branch and tracking
information. This is the same as `git status --short --branch`.

The header line starts with `##`, followed by the name of the current branch.
If the branch tracks an upstream branch, then the name of the upstream branch
follows, and how far the two have diverged, eg.
`## main...origin/main [ahead 1, behind 2]`. The ahead and behind counts are
worked out from the remote-tracking branches as they were last fetched, so run
`git fetch` first for up-to-date counts. In a repository with no commits, the
header reads `## No commits yet on <branch>`, and if `HEAD` is detached, it
reads `## HEAD (no branch)`.

Each changed file is then listed on its own line, after a two-letter status
code. The first letter is the status of the file in the staging index, and the
second letter is its status in the working tree. The most common codes are as
follows.

| Code | Meaning                                                     |
| ---- | ----------------------------------------------------------- |
| `M ` | Modified, and the change is staged.                         |
| ` M` | Modified, and the change is not staged.                     |
| `MM` | Modified, with some changes staged and some changes not.    |
| `A ` | A new file, added to the staging index.                     |
| `D ` | Deleted, and the deletion is staged.                        |
| ` D` | Deleted, and the deletion is not staged.                    |
| `R ` | Renamed, and the rename is staged.                          |
| `UU` | Both sides of a merge modified the file, so it conflicts.   |
| `??` | Untracked.                                                  |

If the working tree is clean, then only the header line is shown. Ignored files
are never listed. Paths are shown relative to the current directory, and a
directory that holds only untracked files is listed as one entry. These and
other details follow your Git configuration, eg. `status.relativePaths` and
`status.showUntrackedFiles`. See
[short format](https://git-scm.com/docs/git-status#_short_format) in the
`git status` documentation for the full list of status codes.

Use [`git staged`](./git-staged.md) to list only the files with staged
changes, and [`git working`](./git-working.md) to list only the files with
unstaged changes.

## Usage

```
$ git state [--no-color]
```

The operation fails if it is not run inside a Git working tree, eg. outside a
Git repository, in a bare repository, or inside a `.git` directory.

Options:

- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).

The output is colored by the same rules as the messages that GitEx prints,
whatever the `color.ui` and `color.status` settings in your Git configuration.

## Examples

Show the state of a feature branch that has one unpushed commit, a staged
change, a change that is partly staged, an unstaged deletion, and a new file
that is not yet tracked:

```
$ git state
## feature/login...origin/feature/login [ahead 1]
M  src/auth.js
MM src/login.js
 D src/legacy.js
?? src/session.js
```

Show the state of a clean working tree, on a branch that tracks nothing:

```
$ git state
## fix/typo
```

## See also

- [`git staged`](./git-staged.md): List files with changes staged for
  committing.
- [`git working`](./git-working.md): List all changed files in the working
  directory.
- [`git tracking`](./git-tracking.md): Same as `git branches` but also shows the
  names of the tracked upstream branches.
- [git-status](https://git-scm.com/docs/git-status)
