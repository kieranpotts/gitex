# `git graph`

Show a compact graph of the commits reachable from all refs and `HEAD`.

The graph includes local branches, remote-tracking branches, tags, and other
refs. You can see commits even if they haven't been merged into the current
branch. Each entry shows an abbreviated hash, any ref names, and the commit
subject. Git uses its usual pager settings.

## Usage

```
$ git graph [--no-color]
```

Run the command in a Git repository. An empty repository produces no output.

- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).

## Examples

See where the `topic` branch diverged from `main`.

```
$ git graph
* a3abd4f (HEAD -> main) Extend notes
| * c23a22e (topic) Add guide
|/
* f565e99 Start notes
```

## See also

- [`git history`](./git-history.md) shows the full history of `HEAD`.
- [`git fetched`](./git-fetched.md) shows incoming commits from the latest
  fetch.
