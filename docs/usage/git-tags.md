# `git tags`

List all tags by commit date, newest first.

This is an alternative to `git tag`, with the tags of the most recent commits
at the top of the list. Each tag is shown with the relative date of the commit
that it points to. Tags of commits that were made at the same time, such as
tags that point to the same commit, are listed in alphabetical order.

The date of a tag's commit is its committer date, not its author date. An
annotated tag is dated by the commit that it points to, not by the date that
the tag was created. So a release tag that is added to an old commit is listed
alongside that commit's other tags, not at the top of the list.

A tag that does not point directly to a commit, such as an annotated tag of
another tag, is dated by the date that it was created instead. A lightweight
tag of something other than a commit, such as a tree, has no date, and is
listed last.

In a repository with no tags, nothing is listed. Use
[`git download`](./git-download.md) to download all the tags from the remote
repositories.

## Usage

```
$ git tags [--no-color]
```

The operation fails if it is not run inside a Git repository.

Options:

- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).

The dates are colored by the same rules as the messages that GitEx prints,
whatever the `color.ui` setting in your Git configuration.

## Examples

List the tags in a repository with a few releases, two of which point to the
same commit:

```
$ git tags
2 days ago     v2.1.0
2 days ago     v2.latest
3 weeks ago    v2.0.0
4 months ago   v1.1.0
11 months ago  v1.0.0
```

## See also

- [`git versions`](./git-versions.md): List the version tags, sorted
  numerically.
- [`git download`](./git-download.md): Download and prune local objects, tags,
  and branches to match all remotes.
- [`git branches`](./git-branches.md): List all the local branches, by order of
  last commit.
- [git-for-each-ref](https://git-scm.com/docs/git-for-each-ref)
