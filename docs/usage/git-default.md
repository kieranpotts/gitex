# `git default`

Show the name of the default branch, as configured in the "origin" repo.

The name of the branch that your local `origin/HEAD` ref points to is printed,
and nothing else. The name is never colored, so the output can be captured by
scripts, eg. `branch="$(git default)"`. The result does not depend on which
branch is checked out.

The remote is not contacted, so the answer can be out of date. `origin/HEAD` is
set when you clone a repository, and it is not updated by `git fetch` or
`git pull`. If the default branch is later changed in the upstream repository,
or if you added the "origin" remote by hand rather than cloning it, then run the
following command. It looks up the default branch on the remote, and updates
`origin/HEAD` to match.

```
$ git remote set-head origin --auto
```

Use [`git current`](./git-current.md) to get the name of the current branch.

## Usage

```
$ git default [--no-color]
```

The operation fails if it is not run inside a Git repository, if there is no
remote named "origin", or if `origin/HEAD` is not set. The default branch is
never guessed from the names of your local branches, such as `main` or
`master`. Instead, nothing is printed to stdout, an error is printed to stderr,
and the exit status is non-zero, so a script can tell that the default branch is
not known.

Options:

- `--no-color`: Disable colored output.

The branch name itself is never colored. The option applies only to the error
messages.

## Examples

Show the name of the default branch:

```
$ git default
main
```

Switch to the default branch from a script:

```
$ git switch "$(git default)"
```

If `origin/HEAD` is not set, the command fails:

```
$ git default
error: The default branch of 'origin' is not known.
Run 'git remote set-head origin --auto' to look it up on the remote.
$ git remote set-head origin --auto
origin/HEAD set to main
$ git default
main
```

## See also

- [`git current`](./git-current.md): Show the name of the current branch.
- [`git fell`](./git-fell.md): Delete all the local branches that have already been merged into the default branch.
- [git-remote](https://git-scm.com/docs/git-remote)
