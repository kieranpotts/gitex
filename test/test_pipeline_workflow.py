"""
End-to-end test of the pipeline workflow commands, used one after the other.
"""

from pathlib import Path

BIN = Path(__file__).resolve().parent.parent / "bin"


class TestPipelineWorkflow:
    """Test case for taking work from a new branch through to a release."""

    def test_branch_to_release(self, project, shell):
        """Test temp, epic, integrate, bump, and release work on each other's results."""

        def run(name, *args, cwd=None):
            result = project.run(str(BIN / f"git-{name}"), *args, cwd=cwd, shell=shell)
            assert result.returncode == 0, result.stderr
            return result.stdout.splitlines()

        project.git().tag("-a", "v1.4.2", "-m", "Release 1.4.2")
        project.commit(
            project.default, "package.json", "step: a", '{\n"version": "1.4.2"\n}\n'
        )

        # Cut both branches from the same commit, so that each has to be
        # reconciled with the trunk.
        epic = run("epic", "billing")[1]
        temp = run("temp", "typo", "--id", "42")[1]
        project.commit(epic, "invoice.txt", "step: extract invoice")
        project.commit(epic, "tax.txt", "behavior: replace tax rules - BREAKING")
        project.commit(temp, "typo.txt", "fix: correct a typo")

        run("integrate", cwd=temp)
        run("integrate", "-m", "rewrite billing", cwd=epic)

        assert run("bump")[0] == "2.0.0"
        run("integrate", "test")
        assert run("release", "2.0.0")[0] == "v2.0.0"

        tips = {project.tip(ref) for ref in ("latest/dev", "latest/release", "v2.0.0")}
        assert len(tips) == 1
        assert project.git().log("--format=%s", "v1.4.2..v2.0.0").splitlines() == [
            "version: 2.0.0",
            "behavior: rewrite billing - BREAKING",
            "fix: correct a typo",
            "step: a",
        ]
