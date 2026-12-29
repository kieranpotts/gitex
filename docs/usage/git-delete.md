# `git delete`

Delete a local branch. The upstream branch is left untouched.

Like `git branch --delete`, this command checks whether the branch is fully
merged into its upstream, or into `HEAD` if it has no upstream. If it is,
the command deletes the branch without prompting.

If the branch has unmerged commits, you are asked to confirm a force-delete.
Enter `y`, `Y`, `yes`, `Yes`, or `YES` to proceed. Press Enter or give any other
answer to keep the branch.

After deletion, the command prints the commit hash the branch pointed to.

> [!CAUTION]
> If you confirm a force-delete, the commits that are only on that branch are
> no longer reachable from any branch. You can restore the branch with the
> command that is printed, or find its commits with `git reflog`, until Git's
> garbage collection removes them.

## Usage

```
$ git delete [<branch>] [--no-color]
```

If no branch name is provided, a numbered list of local branches is shown, the
most recently committed first, and you are prompted to enter the number of the
branch to delete. The list leaves out `main`, `master`, and any branch that is
checked out in a worktree. To delete `main` or `master`, name it explicitly.

The operation fails if the branch does not exist as a local branch, or if it is
checked out in this or any other worktree. Switch to another branch first and
try the delete operation again.

Options:

- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).
- `--help`, `-h`: Show usage instructions.

## Examples

Delete a branch that has been merged:

```
$ git delete feature/login
success: Deleted branch 'feature/login' (was 7cf24b8).
```

If the branch has commits that are not merged, you are asked to confirm a
force-delete:

```
$ git delete spike
warning: Branch 'spike' is not fully merged.
Force-deleting it may lose commits that are not in any other branch.

Force-delete branch 'spike'? [y/N]
> y
success: Deleted branch 'spike' (was 59fecad).
To restore it, run 'git branch spike 59fecad'.
```

Pick a branch from the list:

```
$ git delete
  1) feature/login
  2) spike

Number of the branch to delete:
> 1
success: Deleted branch 'feature/login' (was 7cf24b8).
```

## See also

- [`git fell`](./git-fell.md): Delete all the branches that have been merged
  into the default branch.
- [`git branches`](./git-branches.md): List all branches by order of last
  commit.
- [git-branch `--delete`](https://git-scm.com/docs/git-branch#Documentation/git-branch.txt--d)
