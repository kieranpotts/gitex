# `git default`

Show the default branch recorded in your local `origin/HEAD` ref.

`git default` prints only the branch name, without color, regardless of which
branch is checked out. It never contacts the remote.

Git normally sets `origin/HEAD` when you clone a repository. If you added
`origin` by hand or the default branch has changed, the ref may be missing
or out of date. Fetch the remote branches, then ask Git to update `origin/HEAD`.

```
$ git fetch origin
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

In a script, switch branches only if the lookup succeeds.

```sh
branch=$(git default) && git switch "$branch"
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
- [`git fell`](./git-fell.md): Delete all the local branches that have already
  been merged into the default branch.
- [git-remote](https://git-scm.com/docs/git-remote)
