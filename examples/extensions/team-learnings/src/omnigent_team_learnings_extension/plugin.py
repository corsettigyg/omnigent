"""Lightweight manifest entry point for the team-learnings extension."""

from omnigent.extensions import (
    EXTENSION_API_VERSION,
    ExtensionEntrypoints,
    ExtensionManifest,
    ExtensionPermission,
    PageContribution,
    PrimaryNavigationContribution,
)

_EXTENSION_ID = "omnigent.team-learnings"
_PAGE_ID = f"{_EXTENSION_ID}.home"


def get_manifest() -> ExtensionManifest:
    """Return the extension's page, sidebar link and server handler."""
    return ExtensionManifest(
        id=_EXTENSION_ID,
        display_name="Learnings",
        distribution="omnigent-team-learnings-extension",
        version="0.1.0",
        requires_omnigent=">=0.28.0.dev0,<1",
        extension_api=EXTENSION_API_VERSION,
        entrypoints=ExtensionEntrypoints(
            browser="dist/extension.js",
            browser_css="dist/extension.css",
            server="handlers:handle",
        ),
        permissions=frozenset({ExtensionPermission.SERVER_CALL}),
        activation_events=(f"onPage:{_PAGE_ID}",),
        pages=(
            PageContribution(
                id=_PAGE_ID,
                title="Learnings",
                route="learnings",
                view="learnings",
            ),
        ),
        primary_navigation=(
            PrimaryNavigationContribution(
                id=f"{_EXTENSION_ID}.primary-nav",
                label="Learnings",
                page=_PAGE_ID,
                icon="puzzle",
            ),
        ),
    )
