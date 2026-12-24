"""Server handler for the team-learnings extension.

The handler maps the signed-in user to a team and reads or deletes only that
team's rows. Environment:

- ``TEAM_LEARNINGS_DB``: SQLite file, default ``~/.omnigent/team-learnings.db``.
- ``TEAM_LEARNINGS_TEAMS``: JSON file mapping a user id to a team, for example
  ``{"alice@example.com": "growth"}``. Unlisted users have no team.
"""

import json
import os
import sqlite3
from pathlib import Path

from omnigent.extensions import ExtensionCall, ExtensionCallError

_SEED_ROWS = (
    ("growth", "Shorter onboarding emails lifted activation."),
    ("growth", "Referral credits worked best when shown at checkout."),
    ("platform", "Canary deploys caught the config regression early."),
    ("platform", "Pinning base images removed a class of flaky builds."),
)


def _database_path() -> Path:
    configured = os.environ.get("TEAM_LEARNINGS_DB")
    return Path(configured) if configured else Path.home() / ".omnigent" / "team-learnings.db"


def _connect() -> sqlite3.Connection:
    path = _database_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    # Seed once, with the table: rows a team deletes must not come back.
    if connection.execute("PRAGMA user_version").fetchone()[0] == 0:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS learnings ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, team TEXT NOT NULL, text TEXT NOT NULL)"
        )
        connection.executemany("INSERT INTO learnings (team, text) VALUES (?, ?)", _SEED_ROWS)
        connection.execute("PRAGMA user_version = 1")
        connection.commit()
    return connection


def _team_of(user_id: str | None) -> str | None:
    """Return the team of *user_id*, or ``None`` when they have none."""
    configured = os.environ.get("TEAM_LEARNINGS_TEAMS")
    if user_id is None or not configured:
        return None
    teams = json.loads(Path(configured).read_text(encoding="utf-8"))
    team = teams.get(user_id)
    return team if isinstance(team, str) else None


def handle(call: ExtensionCall) -> dict[str, object]:
    """Serve ``whoami``, ``list`` and ``delete`` for the caller's team."""
    team = _team_of(call.user_id)
    if call.name == "whoami":
        return {"user": call.user_id, "team": team}
    if team is None:
        raise ExtensionCallError("You are not on a team", code="forbidden")
    connection = _connect()
    try:
        if call.name == "list":
            rows = connection.execute(
                "SELECT id, text FROM learnings WHERE team = ? ORDER BY id", (team,)
            ).fetchall()
            return {"team": team, "rows": [{"id": row[0], "text": row[1]} for row in rows]}
        if call.name == "delete":
            row_id = call.params.get("id")
            if not isinstance(row_id, int) or isinstance(row_id, bool):
                raise ExtensionCallError("'id' must be an integer")
            deleted = connection.execute(
                "DELETE FROM learnings WHERE id = ? AND team = ?", (row_id, team)
            ).rowcount
            connection.commit()
            if deleted == 0:
                raise ExtensionCallError("No such learning", code="not_found")
            return {"deleted": row_id}
    finally:
        connection.close()
    raise ExtensionCallError(f"Unknown call '{call.name}'", code="not_found")
