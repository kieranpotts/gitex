# `git current`

Show the name of the current branch.

The name of the branch that is checked out in the current worktree is printed,
and nothing else. The name is never colored, so the output can be captured by
scripts, eg. `branch="$(git current)"`.

A new branch with no commits yet, such as the branch in a freshly initialized
repository or a branch created by [`git orphan`](./git-orphan.md), is still the
current branch, so its name is printed.

Use [`git upstream`](./git-upstream.md) to get the name of the upstream branch
that is tracked by the current branch, and [`git default`](./git-default.md) to
get the name of the default branch. Use [`git branches`](./git-branches.md) to
list all the local branches.

## Usage

```
$ git current [--no-color]
```

The operation fails if it is not run inside a Git repository, or if `HEAD` is
detached, eg. after checking out a tag or a commit, or in the middle of a
rebase. In that case no branch is checked out, so nothing is printed to stdout.
An error is printed to stderr instead, and the exit status is non-zero, so a
script can tell that there is no current branch.

Options:

- `--no-color`: Disable colored output.

The branch name itself is never colored. The option applies only to the error
messages.

## Examples

Show the name of the current branch:

```
$ git current
feature/login
```

In a script, push only if `git current` succeeds. Use the full branch ref to
avoid ambiguity if a tag has the same name.

```sh
branch=$(git current) && git push --set-upstream origin "refs/heads/$branch"
```

With `HEAD` detached, the command fails:

```
$ git switch --detach v1.2.0
$ git current
error: HEAD is detached, so no branch is checked out.
Run 'git status' to see what is checked out instead.
```

## See also

- [`git upstream`](./git-upstream.md): Show the name of the upstream branch that
  is tracked by the current branch.
- [`git default`](./git-default.md): Show the name of the default branch, as
  configured in the "origin" repo.
- [`git branches`](./git-branches.md): List all the local branches, by order of
  last commit.
- [git-symbolic-ref](https://git-scm.com/docs/git-symbolic-ref)
