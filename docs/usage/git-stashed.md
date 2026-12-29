# `git stashed`

Print the number of entries in the repository's stash.

The count is shared across branches and linked worktrees. Each entry in
`git stash list` counts once. The command prints a single number followed by
a newline, so you can use the result in a script. An empty stash gives
`0`, even before the first commit.

## Usage

```
$ git stashed [--no-color]
```

Run the command inside a Git repository. Outside a repository, the command
reports an error and prints no count.

- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).

The count is always plain text. The color settings apply to error messages
and hints.

## Examples

Check the count before and after stashing a change to a tracked file.

```
$ git stashed
0
$ git stash push -m "Draft release notes"
Saved working directory and index state On main: Draft release notes
$ git stashed
1
```

Use the count in a shell script.

```sh
count=$(git stashed) || exit 1
if [ "$count" -gt 0 ]; then
  git stash list
fi
```

## See also

- [`git state`](./git-state.md) shows the status of the working tree.
- [`git wip`](./git-wip.md) saves work in progress in a commit.
