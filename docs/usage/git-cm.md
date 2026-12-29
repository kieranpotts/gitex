# `git cm`

Commit staged changes. If nothing is staged, `git cm` runs `git add --all`
before committing.

- If you have **staged changes**, only those changes are committed. Other
  changes, both unstaged and untracked, are left in the working tree.

- If you have **no staged changes**, every change in the whole working tree is
  staged and committed, including new (untracked) files and deleted files. This
  applies even from a subdirectory and when `status.showUntrackedFiles`
  hides new files. To keep files untracked, add them to your
  [gitignore](https://git-scm.com/docs/gitignore) rules.

- If your working tree is **clean**, a message is displayed and nothing is
  committed.

If a message is given, it is used as the commit message. Otherwise, you are
prompted to enter a one-line message. Your Git hooks run as they do for
`git commit`, and Git's summary of the new commit is shown.

## Usage

```
$ git cm [<msg>] [--no-color]
```

Quote messages that contain spaces, as in `git cm "Fix the login form"`.
If the message starts with a dash, run `git cm` and enter it at the prompt.
GitEx treats arguments that start with a dash as options.

An empty or whitespace-only message causes the command to fail before
staging any changes. If the working tree is clean and you omit the message,
the command succeeds without prompting.

Run `git cm` inside a Git working tree. It fails in a bare repository,
inside a `.git` directory, or outside a repository.

If Git fails to stage or commit changes, its diagnostics appear before
the GitEx error. Changes staged by `git cm` remain staged if the commit
fails, for example when a `pre-commit` hook rejects it.

Options:

- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).
- `--help`, `-h`: Show usage instructions.

## Examples

Commit every change in the working tree, including a new file:

```
$ git state
## feature/login
 M src/auth.js
?? src/session.js

$ git cm "Add session handling"
[feature/login 3f2a1b7] Add session handling
 2 files changed, 48 insertions(+), 3 deletions(-)
 create mode 100644 src/session.js
```

Commit only the staged changes, leaving the other changes in the working
tree:

```
$ git state
## feature/login
M  src/auth.js
 M README.md

$ git cm "Validate the session token"
[feature/login 8c4d2e9] Validate the session token
 1 file changed, 12 insertions(+), 2 deletions(-)

$ git state
## feature/login
 M README.md
```

Enter the message at the prompt:

```
$ git cm

Commit message:
> Document session handling
[feature/login 5e7f9a1] Document session handling
 1 file changed, 9 insertions(+)
```

Nothing is committed if there are no changes:

```
$ git cm "Tidy up"
There's nothing to commit. The working tree is clean.
```

## See also

- [`git wip`](./git-wip.md): Save work-in-progress, as a commit that can be
  resumed later.
- [`git amend`](./git-amend.md): Amend the last commit with new changes.
- [`git uncommit`](./git-uncommit.md): Undo the last commit but keep the
  changes.
- [`git state`](./git-state.md): Concise view of `git status`.
- [`git staged`](./git-staged.md): List the files with changes staged for
  committing.
- [git-commit](https://git-scm.com/docs/git-commit)
