from __future__ import annotations

import importlib.util
import json
import threading
import urllib.error
import urllib.request
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from types import ModuleType

import pytest

from omnigent.extensions import check_extension_package

_EXAMPLE_ROOT = Path(__file__).parents[2] / "examples" / "extensions" / "team-learnings-frame"
_PACKAGE_ROOT = _EXAMPLE_ROOT / "src" / "omnigent_team_learnings_frame"
_SESSIONS = {"session=alice": "alice@example.com", "session=bob": "bob@example.com"}


class _FakeOmnigent(BaseHTTPRequestHandler):
    """Answers ``/v1/me`` the way a server in any auth mode does."""

    def do_GET(self) -> None:
        user = _SESSIONS.get(self.headers.get("Cookie", ""))
        body = json.dumps({"user_id": user} if user else {"error": "not authenticated"}).encode()
        self.send_response(200 if user else 401)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        pass


def _load_module(name: str, path: Path) -> ModuleType:
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def service_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    omnigent = ThreadingHTTPServer(("127.0.0.1", 0), _FakeOmnigent)
    teams = tmp_path / "teams.json"
    teams.write_text(json.dumps({"alice@example.com": "growth", "bob@example.com": "platform"}))
    monkeypatch.setenv("OMNIGENT_URL", f"http://127.0.0.1:{omnigent.server_port}")
    monkeypatch.setenv("TEAMS_FILE", str(teams))
    monkeypatch.setenv("LEARNINGS_DB", str(tmp_path / "learnings.db"))
    module = _load_module("learnings_service", _EXAMPLE_ROOT / "service" / "app.py")
    service = ThreadingHTTPServer(("127.0.0.1", 0), module.Handler)
    for server in (omnigent, service):
        threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{service.server_port}"
    for server in (omnigent, service):
        server.shutdown()
        server.server_close()


def _request(url: str, cookie: str | None = None, body: dict[str, object] | None = None):
    request = urllib.request.Request(url, data=None if body is None else json.dumps(body).encode())
    if cookie:
        request.add_header("Cookie", cookie)
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.load(response)
    except urllib.error.HTTPError as error:
        return error.code, json.load(error)


def test_package_passes_extension_conformance() -> None:
    manifest = _load_module("learnings_plugin", _PACKAGE_ROOT / "plugin.py").get_manifest()

    assert manifest.pages[0].frame_path == "/learnings/"
    check_extension_package(manifest, package_root=_PACKAGE_ROOT, project_root=_EXAMPLE_ROOT)


def test_each_user_lists_only_their_team(service_url: str) -> None:
    _, growth = _request(f"{service_url}/learnings/api/list", "session=alice")
    _, platform = _request(f"{service_url}/learnings/api/list", "session=bob")

    assert (growth["team"], platform["team"]) == ("growth", "platform")
    assert {row["id"] for row in growth["rows"]}.isdisjoint(row["id"] for row in platform["rows"])


def test_signed_out_and_unknown_sessions_are_refused(service_url: str) -> None:
    assert _request(f"{service_url}/learnings/api/list")[0] == 401
    assert _request(f"{service_url}/learnings/api/list", "session=forged")[0] == 401
    assert _request(f"{service_url}/learnings/api/delete", None, {"id": 1})[0] == 401


def test_a_user_cannot_delete_another_teams_row(service_url: str) -> None:
    _, growth = _request(f"{service_url}/learnings/api/list", "session=alice")
    row_id = growth["rows"][0]["id"]

    refused, _ = _request(f"{service_url}/learnings/api/delete", "session=bob", {"id": row_id})
    _, after = _request(f"{service_url}/learnings/api/list", "session=alice")
    deleted, _ = _request(f"{service_url}/learnings/api/delete", "session=alice", {"id": row_id})

    assert refused == 404
    assert row_id in {row["id"] for row in after["rows"]}
    assert deleted == 200
