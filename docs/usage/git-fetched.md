# `git fetched`

Show incoming commits from the latest fetch that are missing from `HEAD`.

GitEx reads every tip recorded in `FETCH_HEAD`, including branches other
than the current upstream. It lists each reachable commit once and excludes
commits already reachable from `HEAD`. On a branch with no commits yet, the
graph includes the entire fetched history.

The command reads local data without contacting a remote or changing your
branch. A repeated fetch can show the same commits until you integrate them.
A fetch normally replaces `FETCH_HEAD`. If you use `git fetch --append`,
the graph also includes the tips retained from previous fetches.

## Usage

```
$ git fetched [--no-color]
```

Run `git fetch` first. A missing or empty `FETCH_HEAD` is an error. If all
the fetched commits are already in your history, the command prints nothing.

- `--no-color`: Disable colored output. See [Colored output](../configuration.md#colored-output).

## Examples

Inspect incoming commits before deciding what to merge.

```
$ git fetched
* c23a22e  Add guide                                                     1 year, 1 month ago  Alex Lee (topic)
```

## See also

- [`git history`](./git-history.md) shows the full history of `HEAD`.
- [`git graph`](./git-graph.md) shows commits across all refs.
