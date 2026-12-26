"""Reversible gallery filtering shared by API, previews, sync and offline reads."""
import json
import re
from functools import lru_cache

# Include R. A model's level is often the union of many different examples.
BROWSING = 7
EXPLICIT = re.compile(
    r"\b(?:porn(?:o|ography|ographic)?|hardcore sex|sex(?:ual intercourse| tape)?|"
    r"blow ?jobs?|hand ?jobs?|deep ?throat|fellatio|cunnilingus|anal(?: sex)?|"
    r"creampie|cum(?:shot|shots|ming)?|ejaculat(?:e|ing|ion)|semen|bukkake|"
    r"gang ?bang|double penetration|doggy ?style|masturbat(?:e|ing|ion)|"
    r"orgasm|hentai|penis|vagina|pussy|erect cock|genitals|penetration|blowbang|cock face slap|"
    r"reverse cowgirl vaginal|vaginal sex|hard cock|orgy|threesome|fucking|fisting|anilingus|"
    r"hardcore gore|graphic gore|extreme gore|gore|dismember(?:ed|ment)|"
    r"disembowel(?:ed|led|ment)|exposed (?:entrails|intestines|organs)|"
    r"sexe explicite|pornographie|démembrement|éviscération)\b")


def explicit_text(value):
    if not isinstance(value, str):
        return False
    text = value.lower().replace("_", " ").replace("-", " ")
    for match in EXPLICIT.finditer(text):
        before = text[max(0, match.start() - 12):match.start()]
        if not before.endswith(("no ", "without ", "avoid ", "sans ", "non ", "not ")):
            return True
    return False


def level(item, *, aggregate=False):
    if not isinstance(item, dict):
        return "unknown"
    result = "unknown"
    for mask in (item.get("browsingLevel"), item.get("nsfwLevel")):
        if isinstance(mask, str):
            name = mask.strip().upper().replace("-", "")
            if name in ("X", "XXX", "18+", "EXPLICIT", "BLOCKED"):
                return "explicit"
            if name in ("NONE", "SOFT", "PG", "PG13", "G", "MATURE", "R"):
                result = "safe"
            elif name.isascii() and name.isdecimal() and len(name) <= 2:
                mask = int(name)
        if type(mask) is int and 0 < mask <= 63:
            if mask & 56 and not (aggregate and mask & BROWSING):
                return "explicit"
            result = "safe"
    # nsfw=true also occurs for Soft and Mature examples. It is not an X rating.
    return "safe" if item.get("nsfw") is False and result == "unknown" else result


def detected(remote, local, path):
    """Automatic signals are recomputed, never written into manual categories."""
    # The old "mature" value combined R, mixed masks and X. Keep legacy cards
    # available and recheck them by ID instead of treating them all as explicit.
    if "explicit" in (remote.get("version_rating"), remote.get("model_rating")):
        return True
    for data in (remote, local):
        if any(tag.lower() == "xxx" for tag in data.get("tags", [])):
            return True
        if any(explicit_text(value) for value in (data.get("name"), data.get("display_name"), *data.get("tags", []))):
            return True
    if explicit_text(path.rsplit("/", 1)[-1]):
        return True
    return False


def hidden_categories(conn):
    return frozenset(row[0] for row in conn.execute("SELECT name FROM hidden_categories"))


def classification(remote, local, path="", hidden=frozenset()):
    from .catalog import display_categories

    names, automatic, manual = display_categories(local, remote, path)
    return "restricted" if automatic or manual or not hidden.isdisjoint(names) else "allowed"


def setup(conn, enabled):
    from .catalog import stored_fields

    hidden = hidden_categories(conn) if enabled else frozenset()

    @lru_cache(maxsize=32)
    def card_allowed(metadata, overrides, path):
        try:
            local, remote = stored_fields({"user_overrides": overrides, "remote_metadata": metadata})
            return classification(remote, local, path, hidden) == "allowed"
        except (ValueError, TypeError, AttributeError, RecursionError):
            return False

    def media_allowed(raw, positive, caption):
        try:
            details = json.loads(raw)
        except (ValueError, TypeError, RecursionError):
            return False
        return (isinstance(details, dict) and not details.get("sensitive")
                and details.get("rating") != "explicit"
                and not explicit_text(positive) and not explicit_text(caption))

    conn.create_function("sml_card", 3, card_allowed, deterministic=True)
    conn.create_function("sml_media", 3, media_allowed, deterministic=True)
    condition = "WHERE sml_card(remote_metadata,user_overrides,path)" if enabled else ""
    conn.execute("CREATE TEMP VIEW allowed_cards AS SELECT * FROM loras " + condition)
    # Inspect the positive prompt only. Negative prompts often exclude adult content.
    condition = """WHERE EXISTS (SELECT 1 FROM allowed_cards WHERE id=media.lora_id)
                   AND sml_media(details, CASE WHEN json_valid(remote_generation)
                     THEN json_extract(remote_generation,'$.prompt') END, caption)""" if enabled else ""
    conn.execute("CREATE TEMP VIEW allowed_media AS SELECT * FROM media " + condition)


def startup_enabled(conn):
    # Existing catalogs and unknown values default to filtered.
    row = conn.execute("SELECT value FROM studio_settings WHERE name='sfw_startup'").fetchone()
    return not row or row[0] != "0"


def enabled(conn):
    row = conn.execute("SELECT value FROM studio_settings WHERE name='sfw'").fetchone()
    return bool(row and row[0] == "1")
