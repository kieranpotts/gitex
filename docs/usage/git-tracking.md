# `git tracking`

Same as [`git branches`](./git-branches.md) but also shows the names of the
tracked upstream branches.

All the local branches are listed as for `git branches`, with the most recently
revised branches at the top of the list. Each branch is shown with the relative
date of its last commit. Branches that were last revised at the same time are
listed in alphabetical order. The checked-out branch is marked with `*`, and a
branch that is checked out in another worktree is marked with `+`.

Beside each branch that tracks an upstream branch is the name of that upstream
branch. If the two branches have diverged, then it is followed by the number of
commits that the local branch is ahead of and behind its upstream, as shown by
`git branch -vv`. An upstream branch that no longer exists, such as one that
was deleted after its pull request was merged, is marked as `[gone]`. A branch
that tracks nothing is listed without an upstream.

The upstream names line up with each other. The ahead and behind counts are
worked out from the remote-tracking branches as they were last fetched, so run
`git fetch` first for up-to-date counts.

Use [`git upstream`](./git-upstream.md) to get only the name of the upstream
branch that is tracked by the checked-out branch.

In a repository with no commits there are no branches, so nothing is listed.

## Usage

```
$ git tracking [--no-color]
```

The operation fails if it is not run inside a Git repository.

Options:

- `--no-color`: Disable colored output.

The dates and the upstream names are colored by the same rules as the messages
that GitEx prints, whatever the `color.ui` setting in your Git configuration.

## Examples

List the branches in a repository where most of the branches track a branch
in the `origin` remote:

```
$ git tracking
* 12 minutes ago  main            origin/main [behind 2]
+ 3 hours ago     feature/search  origin/feature/search [ahead 1]
  2 days ago      feature/login   origin/feature/login [gone]
  2 days ago      fix/typo
  5 months ago    experiment      main [ahead 4, behind 30]
```

Here `main` is two commits behind `origin/main`, `feature/search` has one
commit that has not been pushed, the upstream of `feature/login` has been
deleted, `fix/typo` has never been pushed, and `experiment` tracks the local
`main` branch.

## See also

- [`git branches`](./git-branches.md): List all the local branches, by order of last commit.
- [`git upstream`](./git-upstream.md): Show the name of the upstream branch that is tracked by the current branch.
- [`git fell`](./git-fell.md): Delete all the local branches that have already been merged into the default branch or the specified branch.
- [git-for-each-ref](https://git-scm.com/docs/git-for-each-ref)
