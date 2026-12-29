# Usage

GitEx adds the following commands to Git:

- [`gitex`](./gitex.md): Get help with GitEx commands.

All commands except `git cl`, `git co`, and `git sw` accept the `--no-color`
option, and respect the `NO_COLOR`, `GITEX_NO_COLOR`, and `FORCE_COLOR`
environment variables. See [Colored output](../configuration.md#colored-output).

## Cloning

- [`git cl`](./git-cl.md) ✅: Shortcut for `git clone`. Parameters are
  forwarded.

## Branching

- [`git br`](./git-br.md) ✅: Branch from current position, switch to it, and
  push upstream to setup tracking.

- [`git orphan`](./git-orphan.md) ✅: Create an orphaned branch and switch to
  it. Working changes will be added to the staging index, unless the `--fresh`
  option is provided, in which case the working tree will be cleared, except
  ignored files – careful, you may lose work-in-progress.

- [`git co`](./git-co.md) ✅: Shortcut for `git checkout`. Parameters are
  forwarded.

- [`git sw`](./git-sw.md) ✅: Alias for `git switch`. Parameters are forwarded.

- [`git delete`](./git-delete.md) ✅: Delete a local branch, but only if its
  changes have been merged elsewhere. Otherwise, prompt for confirmation before
  force-deleting it.

- [`git fell`](./git-fell.md) ✅: Delete all the local branches that have
  already been merged into the default branch or the specified branch.

- [`git branches`](./git-branches.md) ✅: List all the local branches, by order
  of last commit.

- [`git tracking`](./git-tracking.md) ✅: Same as `git branches` but also shows
  the names of the tracked upstream branches.

- [`git current`](./git-current.md) ✅: Show the name of the current branch.

- [`git default`](./git-default.md) ✅: Show the name of the default branch, as
  configured in the "origin" repo.

- [`git backup`](./git-backup.md) ✅: Create a backup of the current branch or
  another specified branch.

## Tagging

- [`git tags`](./git-tags.md) ✅: List all tags, sorted by commit date.

- [`git versions`](./git-versions.md) ✅: List the version tags, sorted
  numerically.

## Staging

- [`git state`](./git-state.md) ✅: Concise view of `git status`.

- [`git working`](./git-working.md) ✅: List the files with unstaged changes in
  the working tree.

- [`git staged`](./git-staged.md) ✅: List the files with changes staged for
  committing.

- [`git track`](./git-track.md) ✅: Start tracking a new file. This is an alias
  for `git add` and the opposite of the `git untrack` alias.

- [`git untrack`](./git-untrack.md) ✅: Stop tracking a file, by removing it
  from the index while keeping it in the working tree. This is an alias for
  `git rm --cached` and the opposite of the `git track` alias.

## Ignoring

- [`git ignored`](./git-ignored.md) ✅: List the tracked files whose local
  changes are ignored.

- [`git ignore`](./git-ignore.md) ✅: Ignore local changes to tracked files, by
  marking them "assume unchanged" in the staging index.

- [`git unignore`](./git-unignore.md) ✅: Stop ignoring local changes to tracked
  files, by clearing their "assume unchanged" mark in the staging index.

## Committing

- [`git cm`](./git-cm.md) ✅: Shortcut for `git add --all && git commit`. Commit
  the staged changes or, if nothing is staged, stage and commit all changes in
  the working tree, including new (untracked) files. If a message is provided,
  it is used as the commit message; otherwise, the user will be prompted to
  input a message.

- [`git wip`](./git-wip.md) ✅: Save work-in-progress. Creates a commit, with
  the contents of the staging index plus working directory, with the message
  `WIP` (or `<msg> - WIP` if a message is provided). If the last commit is
  already a WIP commit, it is amended instead. Continue where you left off
  tomorrow with `git resume`.

- [`git resume`](./git-resume.md) ✅: Resume work-in-progress saved by
  `git wip`. If the last commit is a WIP commit, it is undone, and its changes
  are returned to the working tree, unstaged.

## Redoing commits

- [`git amend`](./git-amend.md) ✅: Add all working changes to last commit,
  including new (untracked) files.

- [`git unamend`](./git-unamend.md) ✅: Undo the prior `git amend` or
  `git commit --amend` operation.

- [`git reword`](./git-reword.md) ✅: Change the message of the most recent
  commit or an earlier specified commit. Staged and working changes are left as
  they are, and are not added to the commit.

- [`git fixup`](./git-fixup.md) ✅: Fix something in the most recent commit or
  an earlier specified commit, by adding the staged changes or, if nothing is
  staged, all working changes to it. Rewrites history.

## Undoing changes

- [`git uncommit`](./git-uncommit.md) ✅: Undo the last commit, returning the
  changes introduced in the commit to the staging index.

- [`git discard`](./git-discard.md) ✅: Discard the working changes to one or
  more files, after confirmation. Staged changes and untracked files are kept.
  The discarded changes are lost permanently.

- [`git unstage`](./git-unstage.md) ✅: Remove all changes from the staging
  index, keeping them in the working tree. Newly staged files become untracked
  again.

- [`git undo`](./git-undo.md) ✅: Reset to the last commit, undoing all staged
  and working changes and deleting untracked files, after confirmation. A
  save-point commit is made first, so the work is recoverable using
  `git reflog`.

<!-- TODO: `git rewind` to change the HEAD of the current branch to an earlier commit. -->

## Merging

- [`git ff`](./git-ff.md) ✅: Fast-forward the current branch to the default
  branch or the specified branch. Never makes a merge commit, and refuses if the
  branches have diverged.

- [`git squash`](./git-squash.md) ✅: Squash-merge the specified branch into the
  current branch. All its changes are staged, ready to be committed as one
  commit. The working tree must be clean, and a squash that causes conflicts is
  undone.

- [`git pick`](./git-pick.md) ✅: Shortcut for `git cherry-pick`. Pick one or
  more commits onto the current branch. Parameters are forwarded. The working
  tree must be clean, and a pick that causes conflicts is undone.

## Pushing and pulling

- [`git down`](./git-down.md) ✅: Shortcut for `git pull --rebase`. Fetch the
  upstream branch, and rebase the current branch onto it. Uncommitted changes
  are stashed and restored, and a rebase that causes conflicts is undone.

- [`git up`](./git-up.md) ✅: Push the new commits of the current branch, and
  their annotated tags, to its upstream branch, or to a new branch of the same
  name, which is then tracked. Add `--force` to overwrite rewritten commits,
  without removing anyone else's.

- [`git sync`](./git-sync.md) ✅: Sync the current branch with its upstream
  branch, as `git down` then `git up`. Pull and rebase onto the upstream
  commits, then push the new commits and their annotated tags. A rebase that
  causes conflicts is undone, and nothing is pushed.

- [`git push-all`](./git-push-all.md) ✅: Push the new commits of every local
  branch that tracks a branch of the same name on the default or given remote,
  and their annotated tags. Never force-pushes, and reports each branch as
  pushed, up to date, behind, skipped, or failed.

- [`git rebase-all`](./git-rebase-all.md) ✅: Rebase every local branch onto the
  default branch or the given base branch, one at a time, returning to the
  current branch at the end. Uncommitted changes are stashed and restored, a
  rebase that causes conflicts is undone, and branches checked out in other
  worktrees are skipped.

- [`git upstream`](./git-upstream.md) ✅: Show the name of the upstream branch
  that is tracked by the current branch.

- [`git remotes`](./git-remotes.md) ✅: List the URLs of all remotes, with a
  separate line for each push URL that differs from the fetch URL. Passwords and
  access tokens in the URLs are hidden.

- [`git download`](./git-download.md) ✅: Improved `git fetch`: download and
  prune local objects, tags, and branches to match all remotes. Fetch every
  remote, delete local tags that are on no remote, create a local branch for
  each new remote branch, and fast-forward branches that are behind. Never
  rewrites a branch, and skips branches that are checked out.

## Stashing

- [`git stashed`](./git-stashed.md) ✅: Print the number of stash entries in the
  repository.

<!-- TODO: More stash aliases. -->

## Logs

- [`git history`](./git-history.md) ✅: Show the commit history of HEAD in a
  paged graph.

- [`git recent`](./git-recent.md) ✅: Show the last 25 commits in the history of
  HEAD.

- [`git graph`](./git-graph.md) ✅: Show a compact commit graph across all refs.

- [`git last`](./git-last.md) ✅: Show the last commit and its file statistics.

- [`git filelog`](./git-filelog.md) ✅: Show the commit history of a file,
  following renames.

- [`git changes`](./git-changes.md) ✅: Summarize uncommitted changes or the
  changes in one commit.

- [`git fetched`](./git-fetched.md) ✅: Show fetched commits that are missing
  from HEAD.

- [`git author`](./git-author.md) ✅: Change the author of the last commit or an
  earlier specified commit.

- [`git contrib`](./git-contrib.md) ✅: List all contributors, ordered by their
  total commit count.

## Configuration

- [`git configure`](./git-configure.md) ✅: Open your global Git configuration
  in Git's editor.

- [`git whoami`](./git-whoami.md) ✅: Show information about the configured Git
  user.

## Pipeline workflow

Unlike the rest of GitEx, these commands assume a particular way of working: a
bare clone in a `.bare` directory, with each worktree checked out beside it, and
a trunk-based branch model, in which each delivery pipeline has `dev`, `test`,
`ready`, and `release` trunks, plus short-lived `temp/*` and long-lived `epic/*`
branches. Each command's usage doc gives the details. The commands never push.
Each one prints the command to publish its work.

- [`git temp`](./git-temp.md) ✅: Start a short-lived temp branch, cut from the
  pipeline's development trunk, in a new worktree of its own.

- [`git epic`](./git-epic.md) ✅: Start a long-lived epic branch, cut from the
  pipeline's development trunk, in a new worktree of its own.

- [`git integrate`](./git-integrate.md) ✅: Integrate the checked-out branch
  into another branch of the same pipeline, using the strategy that the pair of
  branches calls for.

- [`git bump`](./git-bump.md) ✅: Work out the next semantic version from the
  commits since the last release, promote the changelog, update the version
  manifests, and commit the lot.

- [`git release`](./git-release.md) ✅: Tag a version commit, and fast-forward
  the `ready` and `release` trunks to it.
