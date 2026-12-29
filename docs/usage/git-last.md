# `git last`

Show the commit at `HEAD` and summarize the files it changed.

The output includes the full commit hash, author, date, message, and file
statistics. For a merge, Git compares the result with the first parent. For
the first commit, Git compares it with an empty tree. Uncommitted changes
are excluded.

## Usage

```
$ git last [--no-color]
```

Run the command in a repository where `HEAD` points to a commit.

- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).

## Examples

Inspect the last commit on the current branch.

```
$ git last
commit a3abd4f6eacd6cb222e608ee3f88d70b34b43344
Author: Alex Lee <alex@example.com>
Date:   Sat Nov 1 09:00:00 2025 +0000

    Extend notes

 notes | 1 +
 1 file changed, 1 insertion(+)
```

## See also

- [`git changes`](./git-changes.md) summarizes uncommitted changes or a single
  commit.
- [`git recent`](./git-recent.md) shows up to 25 commits without paging.
