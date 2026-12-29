# `git whoami`

Show the name and email address configured in Git.

Git resolves `user.name` and `user.email` separately. Local settings override
global settings. An empty value appears as `[not set]`. If either key is
missing from Git's configuration, the command exits with status 1 and
prints nothing.

## Usage

```
$ git whoami [--no-color]
```

Options:

- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).

## Examples

When both name and email are set:

```
$ git whoami
name:  Kieran Potts
email: kieranpotts@users.noreply.github.com
```

When both values are empty:

```
$ git whoami
name:  [not set]
email: [not set]
```

When only the email address is empty:

```
$ git whoami
name:  John Doe
email: [not set]
```

This indicates you need to configure your identity before making commits:

```
$ git config user.name "Your Name"
$ git config user.email "your.email@example.com"
```

### Local vs global configuration

Local repository configuration overrides global settings. To check which
configuration is being used:

```
$ git config --global user.name
Alice Smith

$ git config --local user.name
Bob Jones

$ git whoami
name:  Bob Jones
email: alice@example.com
```

In this example, the `user.name` configured for the local repository (Bob Jones)
takes precedence over the global configuration (Alice Smith).

## See also

- [`git author`](./git-author.md): Show commit authorship information.
