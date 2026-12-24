# Team learnings extension

Example of a page backed by a server handler (`server.call`). The page lists
the signed-in user's team's learnings and lets them delete a row.

- `handlers.py` maps the user to a team and serves `list`, `delete` and
  `whoami`. It reads and deletes only rows of the caller's team.
- `web/src/main.ts` renders the rows with `context.server.call(...)`.

The store is a SQLite file and the user-to-team map is a JSON file. They stand
in for a warehouse table and an identity provider's group claim.

## Try it

```bash
echo '{"alice@example.com": "growth", "bob@example.com": "platform"}' > /tmp/teams.json
export TEAM_LEARNINGS_TEAMS=/tmp/teams.json
uv pip install -e examples/extensions/team-learnings
uv run omnigent extensions doctor omnigent.team-learnings
```

Restart the server and sign in as each user. Each sees only their team's rows.

## Rebuild the page

```bash
cd examples/extensions/team-learnings/web
../../../../web/node_modules/.bin/vite build && node scripts/ensure-newline.mjs
```
