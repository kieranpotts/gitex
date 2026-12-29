# `git co`

Use `git co` to switch branches or restore files. It passes all arguments
unchanged to [`git checkout`](https://git-scm.com/docs/git-checkout).

## Usage

```
$ git co [...]
```

## Examples

Switch to an existing branch.

```
$ git co feature-branch
```

Create a new branch and switch to it.

```
$ git co -b new-feature
```

Create `hotfix` or reset it to the current commit, then switch to it.

```
$ git co -B hotfix
```

Switch to the previous branch.

```
$ git co -
```

Check out a specific commit with a detached `HEAD`.

```
$ git co a1b2c3d
```

Create a branch from a specific commit.

```
$ git co -b feature-x a1b2c3d
```

Restore a file from the current commit, discarding both staged and unstaged
changes to that file. Use `--` to separate paths from branch names.

```
$ git co HEAD -- "release notes.txt"
```

## See also

- [git-switch](https://git-scm.com/docs/git-switch): Modern alternative for
  switching branches.
- [git-restore](https://git-scm.com/docs/git-restore): Modern alternative for
  restoring files.
