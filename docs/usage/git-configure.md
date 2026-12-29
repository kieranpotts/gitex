# `git configure`

Open your global Git configuration in Git's editor.

This is a shortcut for `git config --global --edit`. It works inside or
outside a repository. Changes you save apply across repositories, although
individual repositories can override those settings.

Git normally opens `~/.gitconfig`. If that file is missing, Git uses an
existing `$XDG_CONFIG_HOME/git/config` (usually `~/.config/git/config`).
If neither file exists, Git can create `~/.gitconfig`. Set
`GIT_CONFIG_GLOBAL` to select a different file.

## Usage

```
$ git configure [--no-color]
```

Git selects the editor using `GIT_EDITOR`, `core.editor`, `VISUAL`, or
`EDITOR`, in that order, before falling back to its default editor.

- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).

The option applies to GitEx messages. The editor controls its own colors.

> [!NOTE]
> Check Git's error messages if the editor fails to open. Some Git versions
> report an editor failure but still return a successful exit status.

## Examples

Edit your global settings, then check the identity in effect in the current
repository.

```
$ git configure
$ git whoami
name:  Alex Lee
email: alex@example.com
```

Use a different editor for this invocation only.

```
$ GIT_EDITOR=nano git configure
```

## See also

- [`git whoami`](./git-whoami.md) shows the configured Git user.
