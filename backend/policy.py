"""One reversible gallery policy shared by API, previews, sync and offline reads."""
import json


def level(item):
    if not isinstance(item, dict):
        return "unknown"
    mask = item.get("browsingLevel", item.get("nsfwLevel"))
    if item.get("nsfwLevel") is not None and "browsingLevel" in item:
        label = level({"nsfwLevel": item["nsfwLevel"]})
        if label != "safe":
            return label
    if type(mask) is int:
        return "safe" if mask in (1, 2, 3) else "mature" if mask > 3 else "unknown"
    if isinstance(mask, str):
        name = mask.upper().replace("-", "")
        if name in ("NONE", "SOFT", "PG", "PG13", "G"):
            return "safe"
        if name in ("MATURE", "R", "X", "XXX"):
            return "mature"
        return "unknown"
    if mask is not None:
        return "unknown"
    if item.get("nsfw") is True:
        return "mature"
    return "safe" if item.get("nsfw") is False else "unknown"


def classification(remote, local):
    if local.get("sensitive") or remote.get("red") or ".red/" in str(remote.get("url", "")).lower():
        return "restricted"
    if remote:
        flags = remote.get("model_rating"), remote.get("version_rating")
        if "mature" in flags:
            return "restricted"
        if flags != ("safe", "safe"):
            return "unknown"
    elif local.get("origin") in ("Civitai", "Hybride"):
        return "unknown"
    return "allowed"


def setup(conn, enabled):
    from .catalog import stored_fields

    def card_allowed(metadata, overrides):
        try:
            local, remote = stored_fields({"user_overrides": overrides, "remote_metadata": metadata})
            return classification(remote, local) == "allowed"
        except (ValueError, TypeError, AttributeError, RecursionError):
            return False

    def media_allowed(source, raw):
        try:
            details = json.loads(raw)
        except (ValueError, TypeError, RecursionError):
            return False
        if not isinstance(details, dict):
            return False
        return not details.get("red") and not details.get("sensitive") and (
            source == "local" or details.get("rating") == "safe")

    conn.create_function("sml_card", 2, card_allowed, deterministic=True)
    conn.create_function("sml_media", 2, media_allowed, deterministic=True)
    # Historical entries may retain only examples after a relink or a manual change of origin.
    condition = """WHERE sml_card(remote_metadata,user_overrides)
        AND (remote_metadata<>'{}' OR NOT EXISTS
            (SELECT 1 FROM media WHERE lora_id=loras.id AND source='civitai'))""" if enabled else ""
    conn.execute("CREATE TEMP VIEW allowed_cards AS SELECT * FROM loras " + condition)
    condition = "WHERE sml_media(source,details) AND EXISTS (SELECT 1 FROM allowed_cards WHERE id=media.lora_id)" if enabled else ""
    conn.execute("CREATE TEMP VIEW allowed_media AS SELECT * FROM media " + condition)


def enabled(conn):
    row = conn.execute("SELECT value FROM studio_settings WHERE name='sfw'").fetchone()
    return bool(row and row[0] == "1")
