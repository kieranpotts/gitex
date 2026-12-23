# `git cl`

`git cl` passes all arguments to `git clone` unchanged.

## Usage

```
$ git cl [<options>] <repository> [<directory>]
```

## Examples

Clone a repository into a new directory named after the repository.

```
$ git cl https://github.com/<user>/<repo>.git
```

Choose a destination directory.

```
$ git cl https://github.com/<user>/<repo>.git <dir>
```

Create a shallow clone with just the latest commit.

```
$ git cl --depth 1 https://github.com/<user>/<repo>.git
```

Check out a specific branch after cloning.

```
$ git cl --branch develop https://github.com/<user>/<repo>.git
```

See [git-clone](https://git-scm.com/docs/git-clone) for further documentation.
