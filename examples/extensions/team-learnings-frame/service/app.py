"""Companion service for the team-learnings-frame extension.

Serves ``/learnings/`` behind the same ingress as Omnigent. It learns who is
signed in by asking Omnigent about the request's own session cookie, maps that
user to a team, and reads or deletes only that team's rows. Environment:

- ``OMNIGENT_URL``: where to reach Omnigent, default ``http://localhost:8000``.
- ``TEAMS_FILE``: JSON mapping a user id to a team.
- ``LEARNINGS_DB``: SQLite file.
- ``PORT``: listen port, default ``9100``.
"""

import json
import os
import sqlite3
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

OMNIGENT_URL = os.environ.get("OMNIGENT_URL", "http://localhost:8000")
TEAMS_FILE = os.environ.get("TEAMS_FILE", "teams.json")
DATABASE = os.environ.get("LEARNINGS_DB", "learnings.db")
SEED_ROWS = (
    ("growth", "Shorter onboarding emails lifted activation."),
    ("growth", "Referral credits worked best when shown at checkout."),
    ("platform", "Canary deploys caught the config regression early."),
    ("platform", "Pinning base images removed a class of flaky builds."),
)
PAGE = """<!doctype html>
<meta charset="utf-8">
<title>Learnings</title>
<style>
  body { font: 14px system-ui, sans-serif; margin: 24px; color: #222; }
  li { display: flex; gap: 12px; align-items: center; padding: 6px 0; }
  .error { color: #b00020; }
</style>
<h2>Learnings <small id="team"></small></h2>
<p id="error" class="error"></p>
<ul id="rows"></ul>
<script>
async function call(path, options) {
  const response = await fetch(path, options);
  const body = await response.json();
  if (!response.ok) throw new Error(body.error || response.statusText);
  return body;
}
async function load() {
  const error = document.getElementById("error");
  error.textContent = "";
  try {
    const data = await call("api/list");
    document.getElementById("team").textContent = "(" + data.team + ")";
    const list = document.getElementById("rows");
    list.replaceChildren(...data.rows.map((row) => {
      const item = document.createElement("li");
      const text = document.createElement("span");
      text.textContent = row.text;
      const button = document.createElement("button");
      button.textContent = "Delete";
      button.onclick = async () => {
        const init = {
          method: "POST",
          headers: {"content-type": "application/json"},
          body: JSON.stringify({id: row.id}),
        };
        try { await call("api/delete", init); }
        catch (failure) { error.textContent = failure.message; }
        load();
      };
      item.append(text, button);
      return item;
    }));
  } catch (failure) {
    error.textContent = failure.message;
  }
}
load();
</script>
"""


def connect() -> sqlite3.Connection:
    connection = sqlite3.connect(DATABASE)
    if connection.execute("PRAGMA user_version").fetchone()[0] == 0:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS learnings ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, team TEXT NOT NULL, text TEXT NOT NULL)"
        )
        connection.executemany("INSERT INTO learnings (team, text) VALUES (?, ?)", SEED_ROWS)
        connection.execute("PRAGMA user_version = 1")
        connection.commit()
    return connection


def signed_in_user(cookie: str | None) -> str | None:
    """Ask Omnigent who owns this session cookie; ``None`` when nobody."""
    if not cookie:
        return None
    request = urllib.request.Request(f"{OMNIGENT_URL}/v1/me", headers={"Cookie": cookie})
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return json.load(response).get("user_id")
    except (urllib.error.URLError, ValueError):
        return None


def team_of(user: str) -> str | None:
    teams = json.loads(Path(TEAMS_FILE).read_text(encoding="utf-8"))
    team = teams.get(user)
    return team if isinstance(team, str) else None


class Handler(BaseHTTPRequestHandler):
    def reply(self, status: int, body: object, content_type: str = "application/json") -> None:
        payload = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def caller_team(self) -> str | None:
        """Return the signed-in user's team, replying with the refusal otherwise."""
        user = signed_in_user(self.headers.get("Cookie"))
        if user is None:
            self.reply(401, {"error": "Sign in to Omnigent first"})
            return None
        team = team_of(user)
        if team is None:
            self.reply(403, {"error": "You are not on a team"})
        return team

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/learnings/":
            if signed_in_user(self.headers.get("Cookie")) is None:
                self.reply(401, "Sign in to Omnigent first", "text/plain")
            else:
                self.reply(200, PAGE, "text/html; charset=utf-8")
        elif path == "/learnings/api/list":
            team = self.caller_team()
            if team is not None:
                connection = connect()
                rows = connection.execute(
                    "SELECT id, text FROM learnings WHERE team = ? ORDER BY id", (team,)
                ).fetchall()
                connection.close()
                self.reply(200, {"team": team, "rows": [{"id": r[0], "text": r[1]} for r in rows]})
        else:
            self.reply(404, {"error": "Not found"})

    def do_POST(self) -> None:
        if urlsplit(self.path).path != "/learnings/api/delete":
            self.reply(404, {"error": "Not found"})
            return
        team = self.caller_team()
        if team is None:
            return
        try:
            row_id = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))["id"]
        except (ValueError, KeyError, TypeError):
            self.reply(400, {"error": "'id' is required"})
            return
        connection = connect()
        deleted = connection.execute(
            "DELETE FROM learnings WHERE id = ? AND team = ?", (row_id, team)
        ).rowcount
        connection.commit()
        connection.close()
        self.reply(
            200 if deleted else 404,
            {"deleted": row_id} if deleted else {"error": "No such learning"},
        )


if __name__ == "__main__":
    ThreadingHTTPServer(("0.0.0.0", int(os.environ.get("PORT", "9100"))), Handler).serve_forever()
