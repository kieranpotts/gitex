# `git history`

Show the history of the current branch as a graph, starting at `HEAD`.

Each entry shows the abbreviated commit hash, subject, relative age, author,
and any branch or tag names. Git shortens long subjects to fit a 60-column
field. The graph includes merged branches. With a detached `HEAD`, the graph
starts at the checked-out commit.

Git uses its pager when you run the command in a terminal.

## Usage

```
$ git history [--no-color]
```

Run the command in a repository where `HEAD` points to a commit.

- `--no-color`: Disable colored output. See [Colored output](../configuration.md#colored-output).

## Examples

Review the full history of a branch with two commits.

```
$ git history
* a3abd4f  Extend notes                                                  1 year, 1 month ago  Alex Lee (HEAD -> main)
* f565e99  Start notes                                                   1 year, 1 month ago  Alex Lee
```

## See also

- [`git recent`](./git-recent.md) shows up to 25 commits without paging.
- [`git graph`](./git-graph.md) shows commits across all refs.
- [`git filelog`](./git-filelog.md) limits the history to one file.
