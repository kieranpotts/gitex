# `git versions`

List version tags in numerical order, highest first.

A version tag is a tag whose name starts with the lowercase letter "v",
followed by a digit, eg. `v1.2.0` or `v2.0.0-rc.1`. These are the release tags
made by [`git release`](./git-release.md). Other tags, such as `latest`,
`vendor`, or `V1.0.0`, are not listed. Use [`git tags`](./git-tags.md) to list
all tags.

The highest version is at the top of the list. The version numbers are compared
numerically, part by part, so `v1.10.0` is listed above `v1.9.0`. A
pre-release, such as `v1.0.0-rc.1`, is listed below the release of the same
version, `v1.0.0`, and pre-releases are ordered by their counters, so
`v1.0.0-rc.10` is listed above `v1.0.0-rc.2`.

Each tag is shown with the relative date of the commit that it points to, in
the same layout as `git tags`. An annotated tag is dated by the commit that it
points to, not by the date that the tag was created. A tag that does not point
directly to a commit is dated by the date that it was created instead, or shown
with no date if it has none.

In a repository with no version tags, nothing is listed. Use
[`git download`](./git-download.md) to download all the tags from the remote
repositories.

## Usage

```
$ git versions [--no-color]
```

The operation fails if it is not run inside a Git repository.

Options:

- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).

The dates are colored by the same rules as the messages that GitEx prints,
whatever the `color.ui` setting in your Git configuration.

## Examples

List the versions in a repository with a few releases and release candidates:

```
$ git versions
2 days ago     v2.1.0
5 days ago     v2.1.0-rc.1
6 days ago     v2.1.0-rc.0
3 weeks ago    v2.0.0
4 months ago   v1.10.0
11 months ago  v1.9.0
```

## See also

- [`git tags`](./git-tags.md): List all tags, sorted by commit date.
- [`git bump`](./git-bump.md): Work out the next semantic version, and make the
  version commit.
- [`git release`](./git-release.md): Tag the version commit, and promote it to
  the release trunks.
- [`git download`](./git-download.md): Download and prune local objects, tags,
  and branches to match all remotes.
- [git-for-each-ref](https://git-scm.com/docs/git-for-each-ref)
