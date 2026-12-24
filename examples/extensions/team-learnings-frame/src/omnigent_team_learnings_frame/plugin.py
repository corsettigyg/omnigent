"""Manifest for the team-learnings-frame extension."""

from omnigent.extensions import (
    EXTENSION_API_VERSION,
    ExtensionEntrypoints,
    ExtensionManifest,
    PageContribution,
    PrimaryNavigationContribution,
)

_EXTENSION_ID = "omnigent.team-learnings-frame"
_PAGE_ID = f"{_EXTENSION_ID}.home"


def get_manifest() -> ExtensionManifest:
    """Return a sidebar page that frames the companion service at ``/learnings/``."""
    return ExtensionManifest(
        id=_EXTENSION_ID,
        display_name="Learnings",
        distribution="omnigent-team-learnings-frame",
        version="0.1.0",
        requires_omnigent=">=0.28.0.dev0,<1",
        extension_api=EXTENSION_API_VERSION,
        entrypoints=ExtensionEntrypoints(),
        pages=(
            PageContribution(
                id=_PAGE_ID,
                title="Learnings",
                route="learnings",
                view="learnings",
                frame_path="/learnings/",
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
