from __future__ import annotations

import importlib.util
import json
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from omnigent.extensions import ExtensionCall, ExtensionCallError, check_extension_package

_EXAMPLE_ROOT = Path(__file__).parents[2] / "examples" / "extensions" / "team-learnings"
_PACKAGE_ROOT = _EXAMPLE_ROOT / "src" / "omnigent_team_learnings_extension"

Caller = Callable[[str, str | None, dict[str, object] | None], Any]


def _load_module(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        f"omnigent_team_learnings_extension.{name}", _PACKAGE_ROOT / f"{name}.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def call(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Caller:
    teams = tmp_path / "teams.json"
    teams.write_text(
        json.dumps({"alice@example.com": "growth", "bob@example.com": "platform"}),
        encoding="utf-8",
    )
    monkeypatch.setenv("TEAM_LEARNINGS_DB", str(tmp_path / "learnings.db"))
    monkeypatch.setenv("TEAM_LEARNINGS_TEAMS", str(teams))
    handle = _load_module("handlers").handle

    def invoke(name: str, user_id: str | None, params: dict[str, object] | None = None) -> Any:
        return handle(
            ExtensionCall(
                extension_id="omnigent.team-learnings",
                name=name,
                params=params or {},
                user_id=user_id,
            )
        )

    return invoke


def test_package_passes_conformance() -> None:
    manifest = _load_module("plugin").get_manifest()

    assert (
        check_extension_package(manifest, package_root=_PACKAGE_ROOT, project_root=_EXAMPLE_ROOT)
        is not None
    )


def test_list_returns_only_the_callers_team(call: Caller) -> None:
    growth = call("list", "alice@example.com", None)
    platform = call("list", "bob@example.com", None)

    assert growth["team"] == "growth"
    assert platform["team"] == "platform"
    assert {row["text"] for row in growth["rows"]}.isdisjoint(
        {row["text"] for row in platform["rows"]}
    )


def test_delete_removes_a_row_of_the_callers_team(call: Caller) -> None:
    row_id = call("list", "alice@example.com", None)["rows"][0]["id"]

    call("delete", "alice@example.com", {"id": row_id})

    remaining = call("list", "alice@example.com", None)["rows"]
    assert row_id not in [row["id"] for row in remaining]


def test_delete_cannot_reach_another_teams_row(call: Caller) -> None:
    other_row = call("list", "bob@example.com", None)["rows"][0]

    with pytest.raises(ExtensionCallError) as refused:
        call("delete", "alice@example.com", {"id": other_row["id"]})

    assert refused.value.code == "not_found"
    assert other_row in call("list", "bob@example.com", None)["rows"]


def test_deleted_rows_stay_deleted_even_when_a_table_empties(call: Caller) -> None:
    for user in ("alice@example.com", "bob@example.com"):
        for row in call("list", user, None)["rows"]:
            call("delete", user, {"id": row["id"]})

    assert call("list", "alice@example.com", None)["rows"] == []
    assert call("list", "bob@example.com", None)["rows"] == []


def test_user_without_a_team_is_forbidden(call: Caller) -> None:
    with pytest.raises(ExtensionCallError) as refused:
        call("list", "carol@example.com", None)

    assert refused.value.code == "forbidden"


@pytest.mark.parametrize("row_id", ["1", True, 1.5, None])
def test_delete_requires_an_integer_id(call: Caller, row_id: object) -> None:
    with pytest.raises(ExtensionCallError) as refused:
        call("delete", "alice@example.com", {"id": row_id})

    assert refused.value.code == "invalid_params"


def test_whoami_reports_the_caller_and_team(call: Caller) -> None:
    assert call("whoami", "alice@example.com", None) == {
        "user": "alice@example.com",
        "team": "growth",
    }
