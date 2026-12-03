"""The release workflow: ``publish.yml`` publishes ddigraph and ddigraph-core together."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

PUBLISH = Path(__file__).resolve().parents[1] / ".github" / "workflows" / "publish.yml"

#: The three ways a release happens: a GitHub release of a ``v*`` tag, a pushed
#: ``v*`` tag, or a version bump pushed to main.
RELEASE = (
    "(github.event_name == 'release' && startsWith(github.event.release.tag_name, 'v'))",
    "(github.event_name == 'push' && startsWith(github.ref, 'refs/tags/v'))",
    "(github.event_name == 'push' && github.ref == 'refs/heads/main' && "
    "needs.detect-release.result == 'success' && "
    "needs.detect-release.outputs.should_release == 'true')",
)

#: The jobs that build ddigraph-core for the release.
CORE_JOBS = ("core-pgo", "core-wheels", "core-sdist", "core-fallback")


def _jobs() -> dict[str, Any]:
    yaml = pytest.importorskip("yaml")
    jobs: dict[str, Any] = yaml.safe_load(PUBLISH.read_text(encoding="utf-8"))["jobs"]
    return jobs


@pytest.mark.parametrize("job", ["publish", "docs"])
def test_publish_acts_on_releases_of_its_own_tags_only(job: str) -> None:
    """A release of a tag that is not ``v*`` must not publish ddigraph or its docs."""
    condition = _jobs()[job]["if"]

    assert "github.event_name == 'release'" in condition
    assert condition.count("github.event_name == 'release'") == condition.count(RELEASE[0])


@pytest.mark.parametrize("job", CORE_JOBS)
def test_the_engine_is_built_only_for_a_release(job: str) -> None:
    """A pull request or a plain push to main never builds the ten wheels."""
    condition = " ".join(_jobs()[job]["if"].split())

    assert all(" ".join(clause.split()) in condition for clause in RELEASE)
    assert "pull_request" not in condition
    assert "workflow_dispatch" not in condition


def test_publish_uploads_the_engine_with_ddigraph() -> None:
    """The package pins ddigraph-core at its version: neither goes up without the other."""
    publish = _jobs()["publish"]

    assert {"core-wheels", "core-sdist", "core-fallback"} <= set(publish["needs"])
    for job in ("core-wheels", "core-sdist", "core-fallback"):
        assert f"needs.{job}.result == 'success'" in publish["if"]


# -- what a run costs ---------------------------------------------------------------------

CI = PUBLISH.with_name("ci.yml")
MUTATION = PUBLISH.with_name("mutation.yml")


def _workflow(path: Path) -> dict[str, Any]:
    yaml = pytest.importorskip("yaml")
    workflow: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    return workflow


def test_the_release_s_test_matrix_runs_for_a_release_only() -> None:
    """ci.yml tests each pull request and push; publish.yml repeats it only to gate a release."""
    condition = " ".join(_jobs()["tests"]["if"].split())

    assert all(" ".join(clause.split()) in condition for clause in RELEASE)
    assert "pull_request" not in condition
    # The dry-run, a pull request's only job here, does not wait for it.
    assert "needs" not in _jobs()["dry-run"]


@pytest.mark.parametrize("path", [CI, PUBLISH], ids=lambda path: path.name)
def test_a_push_cancels_only_its_own_pull_request_s_run(path: Path) -> None:
    """A run on main, a tag or a release has a group of its own, so none is ever cancelled."""
    concurrency = _workflow(path)["concurrency"]

    assert concurrency["cancel-in-progress"] is True
    assert concurrency["group"] == (
        "${{ github.workflow }}-${{ github.event_name == 'pull_request' && "
        "github.event.pull_request.number || github.run_id }}"
    )


def test_a_pull_request_tests_the_edges_and_main_tests_every_leg() -> None:
    """Windows, which bills two minutes for one, runs on main and by hand."""
    import json
    import re

    matrix = _workflow(CI)["jobs"]["build"]["strategy"]["matrix"]
    found = re.fullmatch(
        r"\$\{\{ fromJSON\(github\.event_name == 'pull_request' && '(.+)' \|\| '(.+)'\) \}\}",
        matrix,
    )
    assert found, matrix
    pull_request, everything = (json.loads(text) for text in found.groups())

    assert pull_request == {"os": ["ubuntu-latest"], "python-version": ["3.12", "3.15"]}
    assert everything["python-version"] == ["3.12", "3.13", "3.14.10", "3.15"]
    assert {"os": "windows-latest", "python-version": "3.12"} in everything["include"]


@pytest.mark.parametrize("path", [CI, PUBLISH, MUTATION], ids=lambda path: path.name)
def test_every_job_has_a_timeout(path: Path) -> None:
    """GitHub's default is six hours, which a hung job would bill in full."""
    jobs = _workflow(path)["jobs"]

    assert [name for name, job in jobs.items() if "timeout-minutes" not in job] == []


def test_a_push_to_main_releases_from_the_release_repository_only() -> None:
    """PyPI's Trusted Publisher names pbisson44/ddigraph; a copy builds no release."""
    condition = _jobs()["detect-release"]["if"]

    assert condition.startswith("github.repository == 'pbisson44/ddigraph' && ")


def test_mutation_testing_runs_only_when_started_by_hand() -> None:
    """A mutmut run takes a long time, so it never starts on a push or a pull request."""
    workflow = _workflow(MUTATION)
    # PyYAML reads the "on" key as True.
    keys: dict[Any, Any] = workflow
    triggers = keys["on"] if "on" in keys else keys[True]
    assert set(triggers) == {"workflow_dispatch"}
    assert workflow["permissions"] == {"contents": "read"}
