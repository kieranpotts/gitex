# `git sw`

Use `git sw` to switch branches. It passes all arguments unchanged to
[`git switch`](https://git-scm.com/docs/git-switch), available since Git 2.23.

## Usage

```
$ git sw [...]
```

## Examples

Switch to an existing branch.

```
$ git sw feature-branch
```

Create a new branch and switch to it.

```
$ git sw -c new-feature
```

Create `hotfix` or reset it to the current commit, then switch to it.

```
$ git sw -C hotfix
```

Switch to the previous branch.

```
$ git sw -
```

Check out a specific commit with a detached `HEAD`.

```
$ git sw --detach a1b2c3d
```

## See also

- [git-checkout](https://git-scm.com/docs/git-checkout): Legacy command with
  broader functionality.
- [git-restore](https://git-scm.com/docs/git-restore): Modern alternative for
  restoring files.
- [`git co`](./git-co.md): GitEx shortcut for `git checkout`.
