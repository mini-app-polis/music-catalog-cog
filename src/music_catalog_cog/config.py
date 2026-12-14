import os

# Settings come from the process environment only: Doppler locally
# (`doppler run -- …`), SSM and the function environment on Lambda. No .env
# file is read.

# Google Drive folder IDs
MUSIC_UPLOAD_SOURCE_FOLDER_ID = os.getenv(
    "MUSIC_UPLOAD_SOURCE_FOLDER_ID",
    "1Iu5TwzOXVqCDef2X8S5TZcFo1NdSHpRU",
)

# SPOTIPY_REDIRECT_URI and LOGGING_LEVEL are read by common-python-utils
# (mini_app_polis.config, mini_app_polis.logger), not here.


def effective_settings() -> dict[str, object]:
    """The settings above by environment variable name, as resolved."""
    return {
        "MUSIC_UPLOAD_SOURCE_FOLDER_ID": MUSIC_UPLOAD_SOURCE_FOLDER_ID,
    }
