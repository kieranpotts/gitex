# `git contrib`

List contributors in descending order by the number of commits they authored.
Each line shows the commit count, author name, and email address.

`git contrib` counts commits reachable from `HEAD`. If the current branch has
no commits, the command succeeds without printing anything.

## Usage

```
$ git contrib [--no-color]
```

Options:

- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).

## Examples

```
$ git contrib
     3	Jane Smith <jane.smith@example.com>
     2	Bob Johnson <bob@example.com>
     1	Alice Wong <alice@example.com>
```

## See also

- [`git author`](./git-author.md): Change the author of a commit.
- [`git whoami`](./git-whoami.md): Display your currently configured Git user
  identity.
