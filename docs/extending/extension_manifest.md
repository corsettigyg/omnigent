# Extension manifest

An extension registers a lightweight factory under the
`omnigent.extensions` Python entry-point group:

```toml
[project.entry-points."omnigent.extensions"]
review = "acme_review.plugin:get_manifest"
```

The factory returns immutable values from `omnigent.extensions` and should not
import runtime or UI implementation modules.

```python
from omnigent.extensions import (
    EXTENSION_API_VERSION,
    ExtensionEntrypoints,
    ExtensionManifest,
    ExtensionPermission,
    PageContribution,
    PrimaryNavigationContribution,
)


def get_manifest() -> ExtensionManifest:
    return ExtensionManifest(
        id="acme.review",
        display_name="Acme Review",
        distribution="omnigent-acme-review",
        version="1.0.0",
        requires_omnigent=">=0.11,<1",
        extension_api=EXTENSION_API_VERSION,
        entrypoints=ExtensionEntrypoints(
            browser="dist/extension.js",
            browser_css="dist/extension.css",
        ),
        permissions=frozenset({ExtensionPermission.NAVIGATION}),
        pages=(
            PageContribution(
                id="acme.review.dashboard",
                title="Reviews",
                route="reviews",
                view="dashboard",
            ),
        ),
        primary_navigation=(
            PrimaryNavigationContribution(
                id="acme.review.primary-nav",
                label="Reviews",
                page="acme.review.dashboard",
                icon="search",
                order=500,
            ),
        ),
    )
```

## Rules

- IDs are lowercase, publisher-qualified, immutable, and globally collision
  checked. Contribution IDs begin with the owning extension ID.
- Page routes contain exactly one safe segment and are always namespaced.
  A page's `view` reaches its bundle as `context.view`, so one bundle can
  serve several pages.
- A navigation `icon` is `dashboard`, `panels-top-left`, `puzzle` or `search`;
  any other value shows `puzzle`.
- The manifest distribution/version must match installed package metadata.
- `requires_omnigent` is a PEP 440 release-line range.
- Browser paths are fixed to `dist/extension.js` and optional
  `dist/extension.css` inside the entry point's verified import package.
- Built-ins are reserved. All community extensions participating in a collision
  are disabled deterministically.
- One invalid field rejects the whole extension; one rejected extension does not
  prevent others from loading.

## Compatibility

The extension API major is independent of the Omnigent package version. V1
changes are additive; authors must ignore unknown catalog fields. Breaking
changes require a new extension API major. Deprecations name the Omnigent
release in which removal is planned and remain supported through the stated
window.

## Server handlers

A page runs without network access. To reach data on the server, such as a
warehouse table, declare a handler and the permission together. The handler runs
with the server's trust: install only vetted packages, and take identity only
from `call.user_id`.

```python
entrypoints=ExtensionEntrypoints(browser="dist/extension.js", server="handlers:handle"),
permissions=frozenset({ExtensionPermission.SERVER_CALL}),
```

`server` is `module:function` inside the extension's import package, imported
on the first call. The page calls `context.server.call(name, params)`. The
server authenticates the request, then runs the handler in a worker thread:

```python
from omnigent.extensions import ExtensionCall, ExtensionCallError


def handle(call: ExtensionCall) -> dict:
    team = team_of(call.user_id)  # your mapping
    if call.name == "delete" and not owns(team, call.params.get("id")):
        raise ExtensionCallError("not your team's row", code="forbidden")
    ...
```

- `call.user_id` is the signed-in user, or `None` when the server has no auth
  provider. `call.params` comes from page code and is untrusted. The handler
  decides what the user may read or change.
- Results are JSON within 64 KiB. `ExtensionCallError` (`code`:
  `invalid_params`, `forbidden` or `not_found`) shows its message to the page.
  Any other exception is logged, and the page sees a generic failure.
- At most four calls run at once per server process; more get a rate-limit
  error. A handler runs to completion after the page gives up, so set timeouts
  on outbound requests.
- A page that refreshes on a timer should poll no faster than every 30 seconds,
  cache in the handler, and back off on a rate-limit error.
- Each call is logged at INFO with the extension, call name and user.

Extension packages can run the same manifest and bundle checks in their own
focused tests without starting a server:

```python
from pathlib import Path
from omnigent.extensions import check_extension_package

check_extension_package(
    get_manifest(),
    project_root=Path(__file__).parents[2],
    package_root=Path(__file__).parent,
)
```

`activation_events`, `when`, and command records are reserved metadata only in
V1. Do not rely on them until a later API explicitly documents execution.
