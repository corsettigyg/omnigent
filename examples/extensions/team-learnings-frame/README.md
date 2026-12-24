# Team learnings, framed

Example of a page that frames a companion service (`frame_path`). The service
serves `/learnings/` behind the same ingress as Omnigent, asks Omnigent who owns
the request's session cookie (`/v1/me`), maps that user to a team, and lists or
deletes only that team's rows.

- `src/omnigent_team_learnings_frame/plugin.py` adds the sidebar page with `frame_path="/learnings/"`.
- `service/app.py` is the companion service (standard library only).

The store is a SQLite file and the user-to-team map is a JSON file. They stand in
for a warehouse table and an identity provider's group claim.

## Try it

```bash
echo '{"alice@example.com": "growth", "bob@example.com": "platform"}' > /tmp/teams.json
uv pip install -e examples/extensions/team-learnings-frame
OMNIGENT_URL=http://localhost:8000 TEAMS_FILE=/tmp/teams.json LEARNINGS_DB=/tmp/learnings.db \
  python examples/extensions/team-learnings-frame/service/app.py
```

Route `/learnings/` to port 9100 and everything else to Omnigent on one origin
(for example with a reverse proxy), restart the server, and sign in as each user.
