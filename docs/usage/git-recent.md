# `git recent`

Show up to 25 commits from the history of `HEAD`, starting with the latest.

The graph uses the same format as [`git history`](./git-history.md), with the
abbreviated hash, subject, relative age, author, and refs. Merge commits count
toward the limit. Lines that connect branches in the graph do not. The output
goes straight to the terminal without opening a pager.

## Usage

```
$ git recent [--no-color]
```

Run the command in a repository where `HEAD` points to a commit.

- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).

## Examples

If the history contains 25 commits or fewer, the graph shows them all.

```
$ git recent
* a3abd4f  Extend notes                                                  1 year, 1 month ago  Alex Lee (HEAD -> main)
* f565e99  Start notes                                                   1 year, 1 month ago  Alex Lee
```

## See also

- [`git history`](./git-history.md) shows the full history of `HEAD`.
- [`git last`](./git-last.md) shows the last commit and its file statistics.
