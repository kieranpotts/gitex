# `git filelog`

Show the history of a file, starting at `HEAD`.

The graph uses the format of [`git history`](./git-history.md). Git follows
renames it can detect with `git log --follow`. A deleted file can still have
a history. A path with no matching commits produces no entries.

## Usage

```
$ git filelog [<path>] [--no-color]
```

Supply one literal path relative to the current directory, or omit it to be
prompted. Use `--` before a path that starts with a dash. An empty path or
an empty response is an error. The current branch must have a commit.

- `--no-color`: Disable colored output. See [Colored output](../configuration.md#colored-output).

## Examples

Look up a file by name.

```
$ git filelog notes
* a3abd4f  Extend notes                                                  1 year, 1 month ago  Alex Lee (HEAD -> main)
* f565e99  Start notes                                                   1 year, 1 month ago  Alex Lee
```

Quote paths that contain spaces. Put options before the `--` separator.

```
$ git filelog --no-color -- "-draft notes"
```

## See also

- [`git history`](./git-history.md) shows the full history of `HEAD`.
- [`git changes`](./git-changes.md) summarizes uncommitted changes or a single commit.
