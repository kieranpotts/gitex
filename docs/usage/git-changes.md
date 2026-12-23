# `git changes`

Summarize uncommitted changes or the changes introduced by one commit.

With no argument, Git compares the working tree with `HEAD`. The statistics
combine staged and unstaged edits to each file. If those edits cancel each
other out, the file disappears from the summary. Before the first commit,
the comparison starts from an empty tree.

Untracked files appear below the statistics with a `??` prefix. They do not
count toward the totals. Ignored files are omitted. Even from a subdirectory,
the summary covers the entire working tree and shows paths relative to its
root. A clean working tree produces no output.

With a commit argument, Git shows only the statistics for that commit. A
merge is compared with its first parent and a root commit with an empty tree.

## Usage

```
$ git changes [<ref>] [--no-color]
```

Use a commit hash, branch, tag, or revision such as `HEAD~2` for `<ref>`.
The argument must resolve to a single commit. Without an argument, run the
command inside a working tree.

- `--no-color`: Disable colored output.

## Examples

Check the net effect of local edits and look for new files.

```
$ git changes
 notes | 1 +
 1 file changed, 1 insertion(+)
?? draft
```

Review the changes made by the previous commit.

```
$ git changes HEAD^
 notes | 1 +
 1 file changed, 1 insertion(+)
```

## See also

- [`git last`](./git-last.md) shows the last commit and its file statistics.
- [`git staged`](./git-staged.md) lists staged changes.
- [`git working`](./git-working.md) lists unstaged changes to tracked files.
