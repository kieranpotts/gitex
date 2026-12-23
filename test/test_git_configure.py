"""Integration tests for git-configure."""

import os
import subprocess

import pytest


@pytest.fixture
def editor_env(tmp_path):
    """Redirect Git's global configuration and editor to temporary files."""
    editor = tmp_path / "editor.sh"
    editor.write_text(
        'printf "%s\\n" "$1" > "$HOME/opened"\n'
        'printf "[example]\\n    edited = true\\n" >> "$1"\n'
    )
    env = {
        **os.environ,
        "HOME": str(tmp_path),
        "XDG_CONFIG_HOME": str(tmp_path / "xdg"),
        "GIT_EDITOR": 'sh "$HOME/editor.sh"',
        "GIT_CONFIG_NOSYSTEM": "1",
    }
    for name in ("GIT_CONFIG", "GIT_CONFIG_GLOBAL"):
        env.pop(name, None)
    return env


class TestGitConfigure:
    """Check that Git selects the global file and launches its editor."""

    def test_global_config(self, repo, bin, tmp_path, editor_env):
        """Edit the existing global configuration without changing local settings."""
        config = tmp_path / ".gitconfig"
        config.write_text("[user]\n    name = Global User\n")
        local = repo.read(".git/config")

        result = repo.run(bin, env=editor_env)

        assert result.returncode == 0
        assert result.stdout == result.stderr == ""
        assert (tmp_path / "opened").read_text().strip() == str(config)
        assert "Global User" in config.read_text()
        assert "edited = true" in config.read_text()
        assert repo.read(".git/config") == local

    def test_outside_repository(self, repo, bin, tmp_path, editor_env):
        """Let Git create a missing configuration outside any repository."""
        result = repo.run(bin, "--no-color", "--no-color", cwd=tmp_path, env=editor_env)

        assert result.returncode == 0
        assert "edited = true" in (tmp_path / ".gitconfig").read_text()

    def test_override(self, repo, bin, tmp_path, editor_env):
        """Honor a global file override containing spaces."""
        config = tmp_path / "custom config"
        config.touch()
        env = {**editor_env, "GIT_CONFIG_GLOBAL": str(config)}

        result = repo.run(bin, env=env)

        assert result.returncode == 0
        assert (tmp_path / "opened").read_text().strip() == str(config)
        assert "edited = true" in config.read_text()
        assert not (tmp_path / ".gitconfig").exists()

    def test_xdg_config(self, repo, bin, tmp_path, editor_env):
        """Use an existing XDG configuration when there is no home file."""
        config = tmp_path / "xdg/git/config"
        config.parent.mkdir(parents=True)
        config.touch()

        result = repo.run(bin, env=editor_env)

        assert result.returncode == 0
        assert "edited = true" in config.read_text()
        assert not (tmp_path / ".gitconfig").exists()

    def test_editor_failure(self, repo, bin, tmp_path, editor_env):
        """Preserve Git's editor diagnostic even when Git itself returns zero."""
        config = tmp_path / ".gitconfig"
        config.touch()
        env = {**editor_env, "GIT_EDITOR": "false", "FORCE_COLOR": "1"}

        # Git 2.43 reports editor failures on stderr but exits successfully.
        native = subprocess.run(
            ["git", "config", "--global", "--edit"],
            env=env,
            capture_output=True,
            text=True,
        )
        result = repo.run(bin, "--no-color", env=env)

        assert result.returncode == (1 if native.returncode else 0)
        assert native.stderr and native.stderr in result.stderr
        assert config.read_text() == ""

    def test_missing_home(self, repo, bin, editor_env):
        """Fail when Git cannot determine the global configuration path."""
        env = {**editor_env, "FORCE_COLOR": "1"}
        env.pop("HOME")
        env.pop("XDG_CONFIG_HOME")

        result = repo.run(bin, "--no-color", env=env)

        assert result.returncode == 1
        assert "Check your Git editor" in result.stderr
        assert "\033[" not in result.stderr

    @pytest.mark.parametrize("args", [("--local",), ("file",), ("",), ("", "extra")])
    def test_unexpected_argument(self, repo, bin, tmp_path, editor_env, args):
        """Report the first unexpected argument without opening any file."""
        result = repo.run(
            bin, *args, "--no-color", env={**editor_env, "FORCE_COLOR": "1"}
        )

        assert result.returncode == 1
        assert result.stdout == ""
        assert result.stderr.startswith(f"error: Unexpected argument '{args[0]}'.")
        assert "\033[" not in result.stderr
        assert not (tmp_path / "opened").exists()
        assert not (tmp_path / ".gitconfig").exists()
