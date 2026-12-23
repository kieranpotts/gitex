# `git remotes`

List the URLs of all remotes.

This is an alternative to `git remote -v`. Each remote is listed on one line,
with its name and its URL, and the remotes are listed in alphabetical order of
name. The URLs line up with each other.

Git fetches from a remote's first URL, and pushes to its push URLs, which are
the same as its URLs unless a separate push URL is set, eg. with
`git remote set-url --push`. A remote that is pushed to a different URL than it
is fetched from, or to more than one URL, is listed on more than one line: one
line for the fetch URL, marked `(fetch)`, then one line for each push URL,
marked `(push)`. The name of the remote is repeated on every line, so the
output can be filtered with tools like `grep`. A remote that has no URL at all
is listed by its name alone.

The URLs are shown as Git uses them, after any rewriting by the
`url.<base>.insteadOf` setting in your Git configuration.

The remotes are not contacted, so a remote is listed even if its URL is wrong
or the remote repository no longer exists. In a repository with no remotes,
nothing is listed.

## Hidden credentials

A URL can include a password or an access token, eg.
`https://user:token@example.com/repo.git`. So that the list is safe to share,
eg. in a bug report or a screen recording, these credentials are replaced with
`***`.

- In any URL with a scheme, such as `https://` or `ssh://`, a password is
  hidden, and the user name is kept, eg. `https://user:***@example.com/repo.git`.

- In an HTTP or HTTPS URL that has a user name but no password, the user name
  is hidden too, because it is often an access token, eg.
  `https://***@example.com/repo.git`.

- Other user names are kept, eg. `git` in `ssh://git@example.com/repo.git` and
  in `git@example.com:owner/repo.git`.

Credentials are hidden from the output only. Your configuration is not
changed. Use `git remote get-url <name>` to get a URL in full.

## Usage

```
$ git remotes [--no-color]
```

The operation fails if it is not run inside a Git repository. It also fails if
Git cannot read the remotes, eg. because a remote setting in your Git
configuration has no value. Then Git's own error is printed first.

Options:

- `--no-color`: Disable colored output. See [Colored output](../configuration.md#colored-output).

The list of remotes is never colored, so the option applies only to the error
messages.

## Examples

List the remotes of a fork, where `origin` is your fork and `upstream` is the
repository that it was forked from:

```
$ git remotes
origin    git@github.com:octocat/project.git
upstream  https://github.com/example/project.git
```

List the remotes when one of them is pushed to a different URL than it is
fetched from, and another one has a token in its URL:

```
$ git remotes
backup  https://***@git.example.com/project.git
origin  https://github.com/example/project.git (fetch)
origin  git@github.com:example/project.git (push)
```

## See also

- [`git download`](./git-download.md): Download and prune local objects, tags, and branches to match all remotes.
- [`git tracking`](./git-tracking.md): Same as `git branches` but also shows the names of the tracked upstream branches.
- [`git upstream`](./git-upstream.md): Show the name of the upstream branch that is tracked by the current branch.
- [git-remote](https://git-scm.com/docs/git-remote)
