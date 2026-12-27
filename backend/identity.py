"""Product identifiers and compatibility with catalogs written before 0.6.0."""

from pathlib import Path

STUDIO_ID = "sml-lora-studio"
LEGACY_ID = "seventh-moon-lora-studio"


def catalog_directory(user_directory):
    user = Path(user_directory)
    current = user / STUDIO_ID
    previous = user / LEGACY_ID
    if (previous / "catalog.sqlite3").is_file() and not current.exists():
        # Keep SQLite, WAL and media together. An existing destination always wins.
        try:
            previous.rename(current)
        except OSError as error:
            if not (current / "catalog.sqlite3").is_file():
                raise RuntimeError("Could not migrate the SML Lora Studio catalog. "
                                   "Close ComfyUI and check the user directory permissions.") from error
    return current
