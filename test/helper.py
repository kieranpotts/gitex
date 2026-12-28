"""
Helper functions for tests.
"""

import os
import subprocess
import tempfile

# https://github.com/gitpython-developers/GitPython
# https://gitpython.readthedocs.io/en/stable/tutorial.html
from git import Git
from git import Repo as GitRepo


class TestRepo:
    """Class to create and manage a temporary Git repository for testing purposes."""

    def __init__(self):
        # /tmp/* directory in which the test repository will be created.
        self._dir = tempfile.mkdtemp()

        # Initialize a Git repository in the temporary directory.
        # Default branch = main.
        self._repo = GitRepo.init(self._dir, b="main")

        # Maintain a list of files that will be written to the test repo directory.
        self._files = []

        # Expose Git interface.
        self.git = self._repo.git

    def cd(self):
        """Change the current working directory to the test repository's root."""

        os.chdir(self._dir)
        print(f"The current work directory has switched to {self._dir}")

    def dir(self):
        """
        Get the full path to the temporary repository's root directory.

        Returns:
            The absolute path to the repository directory.
        """

        return self._dir

    def dirname(self):
        """
        Get the directory name of the temporary repository (basename only).

        Returns:
            The repo's directory basename without the full path to the /tmp directory.
        """

        system_tmpdir = tempfile.gettempdir()

        return self._dir[len(system_tmpdir) + 1 :]

    def exists(self, filename):
        """
        Check if a file or directory exists in the temporary repository.

        Args:
            filename: Name of the file or directory to check.

        Returns:
            True if the file or directory exists, False otherwise.
        """

        file_path = os.path.join(self._dir, filename)

        return os.path.exists(file_path)

    def files(self):
        """
        Get the list of files that have been written to the repository.

        Returns:
            A list of filenames that were created using the write() method.
        """

        return self._files

    def isdir(self, dirname):
        """
        Check if a directory exists in the temporary repository.

        Args:
            dirname: Name of the directory to check.

        Returns:
            True if the directory exists and is a directory, False otherwise.
        """

        dir_path = os.path.join(self._dir, dirname)

        return os.path.isdir(dir_path)

    def mkdir(self, dirname):
        """
        Create a directory in the temporary repository.

        Args:
            dirname: Name of the directory to create.

        Returns:
            The full path to the created directory.
        """

        dir_path = os.path.join(self._dir, dirname)
        os.makedirs(dir_path)

        return dir_path

    def path(self, filename):
        """
        Get the full path to a file or directory in the temporary repository.

        Args:
            filename: Name of the file or directory.

        Returns:
            The absolute path to the file or directory.
        """

        return os.path.join(self._dir, filename)

    def read(self, filename):
        """
        Read content from a file in the temporary repository.

        Args:
            filename: Name of the file to read.

        Returns:
            The content of the file as a string.
        """

        file_path = os.path.join(self._dir, filename)

        with open(file_path, "r") as f:
            return f.read()

    def remove(self, filename):
        """
        Remove a file from the temporary repository.

        Args:
            filename: Name of the file to remove.
        """

        file_path = os.path.join(self._dir, filename)
        os.remove(file_path)

    def run(self, bin, *args, input=None, env=None, cwd=None):
        """
        Run a git extension script in the context of the rest repository,
        and return the result.

        Args:
            bin: Path to the script to run.
            *args: Optional arguments to pass to the script.
            input: Optional input to pass to the script via stdin.
            env: Optional environment variables to pass to the script.
            cwd: Optional directory to run the script from. Defaults to the
                repository's root directory.

        Returns:
            subprocess.CompletedProcess with returncode, stdout, and stderr.
        """

        # Explicitly use bash to execute the script. This is required for the tests
        # to run in the dev container, and it should help resolve shebang
        # interpretation issues in other dev environments, too.
        return subprocess.run(
            ["bash", bin, *args],
            cwd=cwd or self._dir,
            capture_output=True,
            text=True,
            input=input,
            env=env,
        )

    def write(self, filename, content):
        """
        Write content to a file in the temporary repository.

        Args:
            filename: Name of the file to write.
            content: Content to write to the file.
        """

        file_path = os.path.join(self._dir, filename)
        with open(file_path, "w") as f:
            f.write(content)
        self._files.append(filename)


class PipelineProject:
    """
    Class to create a temporary project laid out for the pipeline workflow.

    The project is a bare clone in `<project>/.bare`, with a `default` worktree
    beside it. Its `origin` remote is a bare repository, to which a separate
    clone, `colleague`, can push commits.
    """

    def __init__(self, branches):
        # Resolve symlinks, so that paths can be compared with Git's output.
        self._dir = os.path.realpath(tempfile.mkdtemp())
        self.origin = os.path.join(self._dir, "origin.git")
        self.colleague = os.path.join(self._dir, "colleague")
        self.project = os.path.join(self._dir, "acme")

        # Seed the remote with one commit, shared by every branch.
        GitRepo.init(self.origin, bare=True, b=branches[0])
        GitRepo.init(self.colleague, b=branches[0])
        self._identify(self.colleague)
        self.git(self.colleague).remote("add", "origin", self.origin)
        self.commit(self.colleague, "file1.txt", "chore: add first file")
        for branch in branches[1:]:
            self.git(self.colleague).branch(branch)
        self.git(self.colleague).push("--quiet", "origin", *branches)

        # Clone the project. As with any bare clone, every branch on the remote
        # gets a local copy, and no fetch refspec is configured.
        bare = os.path.join(self.project, ".bare")
        os.mkdir(self.project)
        self.git(self._dir).clone("--quiet", "--bare", self.origin, bare)
        self._identify(bare)
        with open(os.path.join(self.project, ".git"), "w") as f:
            f.write("gitdir: ./.bare\n")
        self.default = self.add_worktree("default", branches[0])

    def _identify(self, path):
        """Set the minimum required Git config."""

        self.git(path).config("--local", "user.name", "John Doe")
        self.git(path).config("--local", "user.email", "john.doe@example.com")

    def git(self, path=None):
        """Get the Git interface for a directory. Defaults to the `default` worktree."""

        return Git(path or self.default)

    def path(self, name):
        """Get the full path to a file or directory in the project directory."""

        return os.path.join(self.project, name)

    def add_worktree(self, name, branch):
        """Check out a branch in a new worktree, and return the worktree's path."""

        self.git(self.path(".bare")).worktree("add", "--quiet", self.path(name), branch)
        return self.path(name)

    def write(self, worktree, filename, content="Content"):
        """Write a file in a worktree, without committing it."""

        with open(os.path.join(worktree, filename), "w") as f:
            f.write(content)

    def commit(self, worktree, filename, message, content="Content"):
        """Commit a file in a worktree, and return the commit's hash."""

        self.write(worktree, filename, content)
        self.git(worktree).add(filename)
        self.git(worktree).commit("--quiet", "-m", message)
        return self.tip("HEAD", worktree)

    def commit_on_origin(self, branch, filename="remote.txt", content="Content"):
        """Push a colleague's commit to a branch on the remote, and return its hash."""

        self.git(self.colleague).switch("--quiet", branch)
        commit = self.commit(self.colleague, filename, f"fix: add {filename}", content)
        self.git(self.colleague).push("--quiet", "origin", branch)
        return commit

    def tip(self, ref, path=None):
        """Get the full hash of the commit that a ref points to."""

        return self.git(path).rev_parse("--verify", f"{ref}^{{commit}}")

    def refs(self, path=None):
        """List every branch and tag in a repository, with the hash of each."""

        return self.git(path).for_each_ref("refs/heads", "refs/tags")

    def run(self, bin, *args, cwd=None, env=None, shell="bash"):
        """
        Run a git extension script in the project, and return the result.

        Args:
            bin: Path to the script to run.
            *args: Optional arguments to pass to the script.
            cwd: Directory to run the script from. Defaults to the `default`
                worktree.
            env: Environment variables to add to the current environment.
            shell: The shell to run the script in.

        Returns:
            subprocess.CompletedProcess with returncode, stdout, and stderr.
        """

        return subprocess.run(
            [shell, bin, *args],
            cwd=cwd or self.default,
            capture_output=True,
            text=True,
            env={**os.environ, **(env or {})},
        )
