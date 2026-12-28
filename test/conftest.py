# Sharing fixtures
# Ref: https://docs.pytest.org/en/6.2.x/fixture.html#scope-sharing-fixtures-across-classes-modules-packages-or-session

import os
import shutil
from pathlib import Path

import pytest

from helper import PipelineProject, TestRepo


@pytest.fixture(autouse=True)
def no_color_env(monkeypatch):
    """
    Clear the color-control environment variables, so that the developer's
    own shell settings do not leak into the scripts under test.
    """

    for name in ("NO_COLOR", "GITEX_NO_COLOR", "FORCE_COLOR"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(scope="function")
def repo():
    """
    Create a temporary Git repository that is reset for each test
    function call.
    """

    # Create a Git repository for testing purposes.
    # Change to its root directory.
    repo = TestRepo()
    repo.cd()

    # Set minimum required Git config.
    repo.git.config("--local", "user.name", "John Doe")
    repo.git.config("--local", "user.email", "john.doe@example.com")

    return repo


@pytest.fixture
def make_project(monkeypatch):
    """
    Get a function that creates a temporary project laid out for the pipeline
    workflow, with the given branches. The first is checked out in `default`.
    The developer's own Git configuration is kept out of it.
    """

    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_EDITOR", "true")
    monkeypatch.delenv("GITEX_DEFAULT_REMOTE_NAME", raising=False)

    def _make_project(*branches):
        return PipelineProject(branches)

    return _make_project


@pytest.fixture
def project(make_project):
    """Create a temporary project with every trunk of the "latest" pipeline."""

    return make_project("latest/dev", "latest/test", "latest/ready", "latest/release")


@pytest.fixture(params=["bash", "dash"])
def shell(request):
    """Run a test under each shell. Dash catches most bashisms."""

    if shutil.which(request.param) is None:
        pytest.skip(f"{request.param} is not installed.")

    return request.param


@pytest.fixture
def bin(request):
    """
    Get the path to a git extension script.
    Automatically derives the script name from the test file name.
    """

    # Get the test file name (eg. 'test_git_whoami.py').
    test_file = Path(request.fspath)

    # Extract script name from test file name,
    # eg. 'test_git_whoami.py' -> 'git-whoami'.
    script_name = test_file.stem.replace("test_", "").replace("_", "-")

    # Get the repo directory path. Resolve symlinks to ensure we get the real path.
    repo_dir = test_file.parent.parent.resolve()
    bin = repo_dir / "bin" / script_name

    assert bin.exists(), f"{script_name} script not found at {bin}"
    assert bin.is_file(), f"{bin} exists but is not a file"

    # Ensure the script is executable.
    bin.chmod(0o755)

    return str(bin)
