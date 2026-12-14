"""The Spotify client the library's second opinion searches with.

Copied from deejay-cog's ``spotify_sync`` (set history), which stays with
music-history-cog: the library needs only the client, built from the same
three credentials, and none of the playlist sync. The fingerprint
function's second opinion uses Spotify's search for a recording's length
(:func:`music_catalog_cog.fingerprint.build_track_search`).
"""

from __future__ import annotations

import os

from mini_app_polis import logger as logger_mod
from mini_app_polis.spotify import SpotifyAPI

log = logger_mod.get_logger()

# Credentials are read lazily, on every access, the way mini_app_polis.config
# reads its own. A module-level constant frozen at import diverged from it in
# any process that outlives its import.
SPOTIFY_CREDENTIAL_ENV = (
    "SPOTIPY_CLIENT_ID",
    "SPOTIPY_CLIENT_SECRET",
    "SPOTIPY_REFRESH_TOKEN",
)


def missing_spotify_credentials() -> list[str]:
    """Credential env vars this path needs and does not have.

    The one "is Spotify usable" check. There were three: two copies in the
    flow over these three names, and one in ``get_spotify_client`` over two
    of them, so a run missing only ``SPOTIPY_CLIENT_SECRET`` passed.
    """
    return [name for name in SPOTIFY_CREDENTIAL_ENV if not os.getenv(name)]


def get_spotify_client() -> SpotifyAPI | None:
    """Return SpotifyAPI.from_env() or None if it cannot be built."""
    missing = missing_spotify_credentials()
    if missing:
        log.warning(
            "Spotify credentials incomplete (%s not set) — "
            "skipping Spotify client initialization.",
            ", ".join(missing),
        )
        return None
    try:
        return SpotifyAPI.from_env()
    except Exception as e:
        log.error("Failed to initialize Spotify client: %s", e)
        return None
