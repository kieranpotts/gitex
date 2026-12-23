# `git upstream`

Show the name of the upstream branch that is tracked by the current branch.

The name of the upstream branch of the branch that is checked out in the
current worktree is printed, and nothing else. The name is never colored, so
the output can be captured by scripts, eg. `upstream="$(git upstream)"`.

An upstream branch on a remote is named after its remote-tracking branch, with
the name of the remote first, eg. `origin/main`. A branch can also track
another local branch, eg. one that was created with
`git branch --track feature main`. Then the name of that local branch is
printed without a remote, eg. `main`. The names are the same as those shown by
[`git tracking`](./git-tracking.md).

The remote is not contacted, so the answer comes from your local configuration
and from the remote-tracking branches as they were last fetched. If an upstream
branch is configured, but it no longer exists, eg. because it was deleted from
the remote after its pull request was merged, then its name is still printed,
and the exit status is still zero. A warning is printed to stderr as well. A
script can check that the upstream branch exists with
`git rev-parse --verify --quiet "$(git upstream)"`.

Use [`git current`](./git-current.md) to get the name of the current branch,
and [`git default`](./git-default.md) to get the name of the default branch.
Use [`git tracking`](./git-tracking.md) to list all the local branches with
the upstream branches that they track.

## Usage

```
$ git upstream [--no-color]
```

The operation fails if it is not run inside a Git repository, if `HEAD` is
detached, or if the current branch tracks no upstream branch. It also fails if
an upstream branch is configured but Git cannot find its remote-tracking
branch, eg. because the remote has been removed, or if the current branch has
no commits yet and its upstream branch does not exist. In each case nothing is
printed to stdout. An error is printed to stderr instead, and the exit status
is non-zero, so a script can tell that there is no upstream branch.

Options:

- `--no-color`: Disable colored output. See [Colored output](../configuration.md#colored-output).

The upstream name itself is never colored. The option applies only to the
error and warning messages.

## Examples

Show the name of the upstream branch:

```
$ git upstream
origin/main
```

Show the commits on the upstream branch that have not been pulled yet:

```
$ git log --oneline HEAD.."$(git upstream)"
```

If the current branch tracks no upstream branch, the command fails:

```
$ git switch -c feature/login
Switched to a new branch 'feature/login'
$ git upstream
error: Branch 'feature/login' has no upstream branch.
Set an upstream branch with 'git branch --set-upstream-to=<remote>/<branch>'.
```

If the upstream branch has been deleted from the remote, its name is still
printed, with a warning:

```
$ git fetch --prune
$ git upstream
origin/feature/login
warning: The upstream branch 'origin/feature/login' no longer exists.
Push the branch again, or stop tracking it with 'git branch --unset-upstream'.
```

## See also

- [`git current`](./git-current.md): Show the name of the current branch.
- [`git default`](./git-default.md): Show the name of the default branch, as configured in the "origin" repo.
- [`git tracking`](./git-tracking.md): Same as `git branches` but also shows the names of the tracked upstream branches.
- [git-rev-parse](https://git-scm.com/docs/git-rev-parse)
