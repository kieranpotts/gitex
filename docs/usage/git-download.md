# `git download`

Improved `git fetch`: download and prune local objects, tags, and branches to
match all remotes.

Every remote is fetched, one at a time, in the order of their names, with
`--prune` and `--tags`. All of each remote's tags are downloaded, and the
remote-tracking branches of branches that have been deleted from the remote,
such as `origin/old-feature`, are removed. A remote that cannot be fetched does
not stop the others from being fetched.

Once every fetch succeeds and Git lists the tags on every remote, the command
deletes local tags that are absent from all remotes. It keeps any tag found on
at least one remote.

Then your local branches are brought into line with the remote branches:

- A local branch is created for each remote branch that has none, and set to
  track it. If a branch of the same name is on more than one remote, the one on
  the default remote is used. If none of those remotes is the default remote,
  no branch is created, and you are told so.
- Each local branch that tracks a remote branch, and is behind it, is
  fast-forwarded to it. The command never rewrites a branch, so no local commit
  is ever lost.

No branch is checked out, so the current branch, your uncommitted changes, and
any merge or rebase in progress are left alone. A branch that is checked out in
any worktree, including the current one, is never changed. To pull new commits
into the current branch, use [`git down`](./git-down.md) or
[`git ff`](./git-ff.md). Local branches are never deleted. To delete those that
have been merged, see [`git fell`](./git-fell.md).

> [!CAUTION]
> This command deletes local tags without asking for confirmation. A tag that
> you have created but not yet pushed to any remote is deleted too. Push your
> tags first with a command such as `git push origin <tag>`. For each deleted
> tag, the command prints its original object ID and how to restore it.

## Usage

```
$ git download [--no-color]
```

The default remote is `origin`, unless the
[`GITEX_DEFAULT_REMOTE_NAME`](../configuration.md#gitex_default_remote_name)
environment variable names another one. It only decides which remote's branch
a new local branch tracks, when a branch of the same name is on more than one
remote. Every remote is fetched, whatever its name.

Each remote, deleted tag, and branch is reported on its own line. Remotes come
first, then tags, then branches, each in the order of their names. A branch is
reported as created, fast-forwarded, already up to date, ahead of its upstream
branch, skipped with the reason, or failed. These branches are skipped, and not
changed:

- A branch that has no upstream branch, or that tracks a local branch.
- A branch whose upstream branch no longer exists on the remote, which is
  usually a branch that has been merged and deleted.
- A branch that is behind its upstream branch, but is checked out in a
  worktree.
- A branch that tracks a branch on a remote that could not be fetched.

A branch that has diverged from its upstream branch is not changed, and counts
as a failure. Switch to it and run [`git down`](./git-down.md) to rebase it
onto its upstream branch. Git may also refuse to move a branch if a rebase is
in progress in a worktree. This counts as a failure too. In either case, the
command continues updating the other branches.

A tag that has been moved on a remote is not updated, and the fetch of that
remote fails. If you are sure that you want the remote's version of the tag,
update it with `git fetch --tags --force <remote>`.

The command exits with status 1 if it fails to fetch a remote, list its tags,
delete a tag, or update or create a branch. It also exits with status 1 without
changing anything if there are no remotes or you run it outside a Git working
tree.

Options:

- `--no-color`\
  Disable colored output. See
  [Colored output](../configuration.md#colored-output).

- `--help`, `-h` \
  Show usage instructions.

## Examples

Download everything that is new on `origin`:

```
$ git download
success: Fetched remote 'origin'.
success: Created branch 'bugfix', tracking 'origin/bugfix' (4e1d2a9).
success: Fast-forwarded 'feature' by 2 commits to 'origin/feature' (9261c5b..18feab5).
Skipped 'main', which is 1 commit behind 'origin/main', because it is checked out at '/home/me/project'.
Skipped 'old', because its upstream branch 'origin/old' no longer exists.
Skipped 'scratch', which has no upstream branch.
```

A local tag that has not been pushed to any remote is deleted:

```
$ git download
success: Fetched remote 'origin'.
warning: Deleted tag 'try-this', which is on no remote (was 3b8c0f2).
Restore it, if you need it, with 'git tag try-this 3b8c0f27d1a5e6b9c4f8a2d7e0b1c3f5a6d9e8b4'.
Already up to date. Branch 'main' matches 'origin/main'.
```

If a branch has diverged from its upstream branch, it is not changed, but the
other branches are still updated:

```
$ git download
success: Fetched remote 'origin'.
error: Branch 'feature' and 'origin/feature' have diverged.
Nothing was changed in 'feature'. Switch to it, and run 'git pull --rebase' to rebase onto 'origin/feature'.
Nothing to download into 'main', which is 1 commit ahead of 'origin/main'.
```

If a remote cannot be fetched, the other remotes are still fetched, but no tags
are deleted:

```
$ git download
fatal: '/srv/git/gone.git' does not appear to be a git repository
fatal: Could not read from remote repository.

Please make sure you have the correct access rights
and the repository exists.
error: Failed to fetch from remote 'backup'.
Check the remote's URL with 'git remote -v'.
success: Fetched remote 'origin'.
warning: No tags were deleted, because not every remote could be fetched.
Fix the remotes that failed, then run 'git download' again.
Already up to date. Branch 'main' matches 'origin/main'.
```

## See also

- [`git down`](./git-down.md) \
  Pull the latest commits of the current branch's upstream branch into the
  current branch, rebasing any local commits.

- [`git push-all`](./git-push-all.md) \
  Push the new commits of all local branches to their upstream branches.

- [`git remotes`](./git-remotes.md) \
  List the URLs of all remotes.

- [`git fell`](./git-fell.md) \
  Delete all local branches merged into the default or given branch.
