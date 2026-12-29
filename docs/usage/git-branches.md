# `git branches`

List all the local branches, by order of last commit.

This is an alternative to `git branch`, with the most recently revised branches
at the top of the list. Each branch is shown with the relative date of its last
commit. Branches that were last revised at the same time, such as branches that
point to the same commit, are listed in alphabetical order.

The date of a branch's last commit is its committer date, not its author date.
So a branch that has just been rebased, or whose last commit has just been
amended, moves to the top of the list.

As with `git branch`, the checked-out branch is marked with `*`, and a branch
that is checked out in another worktree is marked with `+`. When `HEAD` is
detached, no branch is marked with `*`. Remote-tracking branches are omitted.

In a repository with no commits there are no branches, so nothing is listed.

## Usage

```
$ git branches [--no-color]
```

The operation fails if it is not run inside a Git repository.

Options:

- `--no-color`: Disable colored output.

The dates are colored by the same rules as the messages that GitEx prints,
whatever the `color.ui` setting in your Git configuration.

## Examples

List the branches in a repository with a few feature branches, one of which is
checked out in another worktree:

```
$ git branches
* 12 minutes ago  main
+ 3 hours ago     feature/search
  2 days ago      feature/login
  2 days ago      fix/typo
  5 months ago    experiment
```

## See also

- [`git tracking`](./git-tracking.md): Same as `git branches` but also shows the
  names of the tracked upstream branches.
- [`git current`](./git-current.md): Show the name of the current branch.
- [`git fell`](./git-fell.md): Delete all the local branches that have already
  been merged into the default branch or the specified branch.
- [git-for-each-ref](https://git-scm.com/docs/git-for-each-ref)
