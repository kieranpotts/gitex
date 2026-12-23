# `git cm`

Commit changes, staging them first if nothing has been staged. This is a
shortcut for `git add --all && git commit`.

- If you have **staged changes**, only those changes are committed. Other
  changes, both unstaged and untracked, are left in the working tree.

- If you have **no staged changes**, every change in the whole working tree is
  staged and committed, including new (untracked) files and deleted files. This
  is so even when the command is run from a subdirectory. Ignored files are not
  committed. Add files that should stay untracked to your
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

Quote a message that contains spaces, eg. `git cm "Fix the login form"`.

If there is nothing to commit, the command says so and succeeds, without
prompting for a message. The operation fails if the message is empty, in
which case nothing is staged or committed. It also fails if Git cannot stage
or commit the changes, eg. if a `pre-commit` hook rejects the commit. Git's own
error message is shown above the command's error. Changes that the command
staged remain staged after a failed commit. It also fails if it is not run
inside a Git working tree, eg. outside a Git repository, in a bare repository,
or inside a `.git` directory.

Options:

- `--no-color`: Disable colored output. See [Colored output](../configuration.md#colored-output).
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

- [`git wip`](./git-wip.md): Save work-in-progress, as a commit that can be resumed later.
- [`git amend`](./git-amend.md): Amend the last commit with new changes.
- [`git uncommit`](./git-uncommit.md): Undo the last commit but keep the changes.
- [`git state`](./git-state.md): Concise view of `git status`.
- [`git staged`](./git-staged.md): List the files with changes staged for committing.
- [git-commit](https://git-scm.com/docs/git-commit)
