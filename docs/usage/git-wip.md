# `git wip`

Save work-in-progress, as a commit that can be resumed later. Every change in
the whole working tree is staged and committed, together with any changes that
were already staged. This includes new (untracked) files and deleted files,
even when the command is run from a subdirectory. Ignored files are not
committed.

The purpose of a WIP commit is to save, and to back up to a remote repository,
work that is not yet ready to be committed for real. Continue where you left
off with [`git resume`](./git-resume.md), which undoes the WIP commit and
returns its changes to the working tree.

A WIP commit is recognized by its message, which is a single line in one of
the following forms. The match is case-sensitive.

- `WIP`, if no message is given.

- `<msg> - WIP`, if a message is given, eg. `Login form - WIP`.

If the last commit is already a WIP commit, it is amended rather than a new WIP
commit being made. So you can keep running `git wip` to build up a single WIP
commit, saving your progress as you go. The amended commit keeps its message,
unless you give a new one.

A WIP commit holds unfinished work, which may well fail your checks. So the
`pre-commit` and `commit-msg` hooks are skipped, as for
`git commit --no-verify`. Your other Git settings, such as commit signing,
apply as usual, and Git's summary of the commit is shown.

> [!CAUTION]
> Amending a WIP commit rewrites commit history. If you have already pushed the
> WIP commit, you will need to force-push the amended commit to replace it.

## Usage

```
$ git wip [<msg>] [--no-color]
```

Quote a message that contains spaces, eg. `git wip "Login form"`. The message
must be a single line, and must not begin with a dash.

If the working tree is clean, the command says so and succeeds, without
committing anything. The operation fails if the message is empty or spans
several lines, in which case nothing is staged or committed. It also fails if a
merge, rebase, cherry-pick, or revert is in progress, because the commit would
become part of that operation. It also fails if Git cannot stage or commit the
changes, eg. if the commit cannot be signed. Git's own error message is shown
above the command's error, and the changes that were staged remain staged. It
also fails if it is not run inside a Git working tree, eg. outside a Git
repository, in a bare repository, or inside a `.git` directory.

Options:

- `--no-color`: Disable colored output. See [Colored output](../configuration.md#colored-output).
- `--help`, `-h`: Show usage instructions.

## Examples

Save your work at the end of the day, and push it to back it up:

```
$ git state
## feature/login
M  src/auth.js
 M src/form.js
?? src/session.js

$ git wip "Login form"
[feature/login 3f2a1b7] Login form - WIP
 3 files changed, 48 insertions(+), 3 deletions(-)
 create mode 100644 src/session.js

$ git push
```

Save more progress later, into the same WIP commit:

```
$ git wip
[feature/login 8c4d2e9] Login form - WIP
 Date: Fri Dec 11 17:42:10 2026 +0000
 4 files changed, 71 insertions(+), 3 deletions(-)
 create mode 100644 src/session.js
```

Without a message, the commit is simply called `WIP`:

```
$ git wip
[main 5e7f9a1] WIP
 1 file changed, 9 insertions(+)
```

Nothing is committed if there are no changes:

```
$ git wip
There's nothing to save. The working tree is clean.
```

## See also

- [`git resume`](./git-resume.md): Resume the work-in-progress saved by `git wip`, undoing the WIP commit.
- [`git cm`](./git-cm.md): Commit the staged changes, or stage and commit all changes.
- [`git amend`](./git-amend.md): Amend the last commit with new changes.
- [`git uncommit`](./git-uncommit.md): Undo the last commit but keep the changes.
- [git-commit](https://git-scm.com/docs/git-commit)
