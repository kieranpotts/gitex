# `git br`

Create a new branch from the current HEAD position, switch to it, and
immediately push it to the remote with tracking established.

This command combines three operations into one:

1.  Create a new branch from current position (`git branch <name>`)
2.  Switch to the new branch (`git checkout <name>`)
3.  Push to the remote and set up tracking
    (`git push --set-upstream origin HEAD`)

## Usage

```
$ git br [<branch>] [--no-color]
```

If no branch name is provided, you will be prompted to enter one interactively.

If the local branch already exists, Git reports an error and skips checkout.
The script still attempts to push the current HEAD. If the push fails after
a successful checkout, the new branch remains checked out.

Options:

- `--no-color`: Disable colored output. See
  [Colored output](../configuration.md#colored-output).

## Configuration

By default, `git br` pushes to `origin` and sets up tracking.

```
$ git push --set-upstream origin HEAD
```

If you use a different naming convention for your upstream repositories, you can
set an environment variable named `GITEX_DEFAULT_REMOTE_NAME` to tell GitEx what
it is. For example, if you use the name "upstream" instead, set this in your
shell configuration file (~/.bashrc, ~/.zshrc, etc.):

```
$ export GITEX_DEFAULT_REMOTE_NAME=upstream
```

Now, `git br` will push new branches to the remote named "upstream" instead of
"origin":

```
$ git br my-branch
```

To override this setting for a single command, specify the remote inline.

```
$ GITEX_DEFAULT_REMOTE_NAME=origin git br my-feature
```

## Examples

Create a new feature branch and push it:

```
$ git br feature/user-authentication
```

Create a branch interactively:

```
$ git br
Enter branch name:
> my-feature
```

## See also

- [git-branch](https://git-scm.com/docs/git-branch)
- [git-checkout](https://git-scm.com/docs/git-checkout)
- [git-push](https://git-scm.com/docs/git-push)
