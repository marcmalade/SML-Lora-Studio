"""Catalogue local et résolution des noms reconnus par ComfyUI."""

from . import policy

import hashlib
import json
import re
import sqlite3
import threading
import time
import uuid
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

ORIGINS = ("Civitai", "Privé", "Hybride")
PROMPT_FIELDS = {"default_prompt", "default_negative_prompt"}
TEXT_FIELDS = PROMPT_FIELDS | {
    "name", "display_name", "version", "author", "category", "description", "notes",
}
FIELDS = TEXT_FIELDS | {"categories", "sensitive", "offline", "type", "origin", "triggers", "strength", "tags", "favorite"}
REMOTE_FIELDS = FIELDS - PROMPT_FIELDS
ID = re.compile(r"[a-f0-9]{32}\Z")
KREA_CATEGORY = re.compile(r"krea[\s_-]*2(?:[\s_-]*turbo)?", re.IGNORECASE)
NSFW = "NSFW"
DEFAULT_CATEGORIES = ("Artistic", "Characters", NSFW, "Styles")
GALLERY_LIMIT = 15
GALLERY_ORDER = """(id=?) DESC, (source='local') DESC, (generation<>'{}' OR caption<>'') DESC,
                   (kind='video') DESC, position,id"""
SCHEMA = """
CREATE TABLE IF NOT EXISTS loras (
    id TEXT PRIMARY KEY, path TEXT UNIQUE NOT NULL, present INTEGER NOT NULL DEFAULT 0,
    identity TEXT, fingerprint TEXT, sha256 TEXT, suggested_type TEXT,
    user_overrides TEXT NOT NULL DEFAULT '{}', remote_metadata TEXT NOT NULL DEFAULT '{}',
    cover TEXT, updated TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS media (
    id TEXT PRIMARY KEY, lora_id TEXT NOT NULL REFERENCES loras(id) ON DELETE CASCADE,
    position INTEGER NOT NULL, source TEXT NOT NULL, caption TEXT NOT NULL DEFAULT '',
    original TEXT, thumbnail TEXT, url TEXT, remote_id TEXT, attribution TEXT, scope TEXT,
    hidden INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS media_order ON media(lora_id, position, id);
CREATE TABLE IF NOT EXISTS presets (name TEXT PRIMARY KEY, stack TEXT NOT NULL);
PRAGMA user_version=1;
"""


def now():
    return datetime.now(UTC).isoformat(timespec="seconds")


def dump(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def file_name(value):
    if not isinstance(value, str) or not value or len(value) > 1024:
        raise ValueError("Invalid LoRA filename.")
    name = value.replace("\\", "/")
    if any(not part or part.rstrip(" .") != part for part in name.split("/")) or any(
        ord(char) < 32 or char in ':<>|?*"' for char in name
    ):
        raise ValueError("A relative LoRA path is required.")
    return name


def resolve(folders, value):
    name = file_name(value)
    _, extensions = getattr(folders, "folder_names_and_paths", {}).get("loras", ((), None))
    if extensions and PurePosixPath(name).suffix.lower() not in extensions:
        return None
    result = folders.get_full_path("loras", name)
    if result is None:
        return None
    # ComfyUI résout les collisions par priorité des racines et suit leurs liens.
    return Path(result)


def signature(stat):
    identity = f"{stat.st_dev}:{stat.st_ino}" if stat.st_ino else None
    fingerprint = f"{identity}:{stat.st_size}:{stat.st_mtime_ns}"
    return identity, fingerprint


class DamagedCard(ValueError):
    """Stored metadata must be repaired from a copy, never silently replaced."""


def stored_fields(row):
    try:
        local = {} if row["user_overrides"] == "{}" else json.loads(row["user_overrides"])
        remote = {} if row["remote_metadata"] == "{}" else json.loads(row["remote_metadata"])
        if not isinstance(local, dict) or not isinstance(remote, dict):
            raise ValueError
        for data in (local, remote):
            if not data:
                continue
            for key in ("categories", "triggers", "tags"):
                if key in data and (not isinstance(data[key], list) or
                                    not all(isinstance(item, str) for item in data[key])):
                    raise ValueError
            for key in ("name", "display_name", "category", "type", "origin", "base_model", "author"):
                if data.get(key) is not None and not isinstance(data[key], str):
                    raise ValueError
        return local, remote
    except (ValueError, TypeError, RecursionError) as error:
        raise DamagedCard("Unreadable card metadata. Export a backup and repair the original record.") from error


def readable_fields(rows, diagnostics=None):
    for row in rows:
        try:
            yield row, stored_fields(row)
        except DamagedCard:
            if diagnostics is not None:
                diagnostics["damaged"] += 1


def file_details(row):
    size = modified_ms = None
    if row["present"] and row["fingerprint"]:
        # The scan already records these in the signature, including for existing catalogs.
        try:
            _, size_bytes, modified_ns = row["fingerprint"].rsplit(":", 2)
            size, modified_ms = int(size_bytes), int(modified_ns) // 1_000_000
        except (ValueError, AttributeError):
            pass  # Transient scan cache. It will be refreshed on the next scan.
    return {"file_size_bytes": size, "file_modified_ms": modified_ms}


def category_name(value):
    if not isinstance(value, str):
        return value
    name = value.strip()
    if name.casefold() == "character":
        return "Characters"
    if KREA_CATEGORY.fullmatch(name):
        return "Krea 2"
    return next((preset for preset in DEFAULT_CATEGORIES if preset.casefold() == name.casefold()), name)


def normalize_card_category(data):
    category_fields = {}
    if "category" in data:
        category_fields["category"] = category_name(data["category"])
    if isinstance(data.get("categories"), list):
        category_fields["categories"] = card_categories(data, {})
    return data | category_fields


def card_categories(overrides, remote):
    source = overrides if "category" in overrides or "categories" in overrides else remote
    names = source.get("categories", [source.get("category")])
    return list(dict.fromkeys(name for value in (names or []) if (name := category_name(value))))


def display_categories(local, remote, path):
    names = card_categories(local, remote)
    automatic = policy.detected(remote, local, path)
    manual = bool(local.get("sensitive") or NSFW in names)
    if (automatic or manual) and NSFW not in names:
        names.append(NSFW)
    return names, automatic, manual


def set_categories(data, names):
    data.pop("category", None)
    data["categories"] = names


def save_category_names(conn, names):
    conn.executemany("INSERT OR IGNORE INTO categories(name) VALUES (?)",
                     ((name,) for value in names if (name := category_name(value))))


def read_category_names(conn):
    return [row["name"] for row in conn.execute("SELECT name FROM categories ORDER BY name COLLATE NOCASE")]


def require_category_name(value, maximum=120):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= maximum:
        raise ValueError(f"Enter a category name of 1–{maximum} characters.")
    return category_name(value)


def valid_fields(data, *, category_limit=2000):
    if not isinstance(data, dict) or data.keys() - FIELDS:
        raise ValueError("Invalid card fields.")
    for key, value in data.items():
        if value is None:
            continue
        valid = True
        if key in TEXT_FIELDS:
            valid = isinstance(value, str) and len(value) <= 65536
        elif key == "categories":
            valid = isinstance(value, list) and len(value) <= category_limit and all(
                isinstance(item, str) and 1 <= len(item.strip()) <= 65536 for item in value)
        elif key in {"triggers", "tags"}:
            valid = isinstance(value, list) and len(value) <= 2000 and all(
                isinstance(item, str) and len(item) <= 4096 for item in value
            )
        elif key == "type":
            valid = isinstance(value, str) and len(value) <= 500 and bool(value.strip())
        elif key == "origin":
            valid = value in ORIGINS
        elif key in ("favorite", "sensitive", "offline"):
            valid = type(value) is bool
        elif key == "strength":
            valid = type(value) in (float, int) and -100 <= value <= 100
        if not valid:
            raise ValueError(f"Invalid card value for {key}.")
    return normalize_card_category(data)


def parse_stack(raw):
    try:
        data = json.loads(raw) if isinstance(raw, str) else raw
    except (ValueError, RecursionError) as error:
        raise ValueError("Invalid LoRA stack JSON.") from error
    if not isinstance(data, dict) or data.get("version", 1) != 1:
        raise ValueError("Unsupported stack version.")
    enabled, rows = data.get("enabled", True), data.get("rows", [])
    if type(enabled) is not bool or not isinstance(rows, list):
        raise ValueError("Invalid LoRA stack.")
    result = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Invalid LoRA entry.")
        key = row.get("id")
        if key is not None and (not isinstance(key, str) or not ID.fullmatch(key)):
            raise ValueError("Invalid card ID.")
        on, strength = row.get("enabled", True), row.get("strength", 1)
        if type(on) is not bool or type(strength) not in (int, float) or not -100 <= strength <= 100:
            raise ValueError("Invalid activation or LoRA strength (−100 to 100).")
        triggers = row.get("triggers", [])
        valid_fields({"triggers": triggers})
        item = {"id": key, "file": file_name(row.get("file")), "enabled": on,
                "strength": strength, "triggers": triggers or []}
        if "strength_clip" in row:
            clip_strength = row["strength_clip"]
            if type(clip_strength) not in (int, float) or not -100 <= clip_strength <= 100:
                raise ValueError("Invalid text encoder strength (−100 to 100).")
            item["strength_clip"] = clip_strength
        category = row.get("category")
        if category is not None:
            if not isinstance(category, str) or len(category) > 120:
                raise ValueError("Invalid stack category name.")
            item["category"] = category_name(category)
        result.append(item)
    stack = {"version": 1, "enabled": enabled, "rows": result}
    if "layout" in data:
        layout = data["layout"]
        if not isinstance(layout, dict) or type(layout.get("grouped")) is not bool:
            raise ValueError("Invalid stack layout.")
        collapsed = layout.get("collapsed", [])
        if not isinstance(collapsed, list) or any(not isinstance(name, str) or len(name) > 120 for name in collapsed):
            raise ValueError("Invalid collapsed categories.")
        stack["layout"] = {"grouped": layout["grouped"], "collapsed": list(dict.fromkeys(map(category_name, collapsed)))}
    return stack


class _PresetAccess:
    """Resolve all preset references against one snapshot of the library filter."""

    def __init__(self, conn):
        self.filtered = policy.enabled(conn)
        self.conn = conn
        self.resolved = {}

    def lookup(self, key, path):
        # Both lookups are indexed. Only classify the references used by presets.
        # A known hidden ID or path cannot be bypassed with a visible fallback.
        primary = fallback = None
        for card in self.conn.execute("""SELECT l.id,l.path,l.present,a.id IS NOT NULL AS visible
                FROM loras l LEFT JOIN allowed_cards a ON a.id=l.id
                WHERE l.id=? OR l.path=?""", (key, path)):
            if not card["visible"]:
                return None
            if card["id"] == key:
                primary = card
            if card["path"] == path:
                fallback = card
        return primary if primary is not None and primary["present"] else fallback

    def resolve(self, stack):
        if not self.filtered:
            return stack
        # A preset is indivisible. Disabled rows can be re-enabled after loading.
        for item in stack["rows"]:
            ref = item["id"], item["file"]
            if ref not in self.resolved:
                self.resolved[ref] = self.lookup(*ref)
            card = self.resolved[ref]
            if card is None or not card["present"]:
                return None
            # Return the current path after a rename, without rewriting stored presets.
            item.update(id=card["id"], file=card["path"])
        return stack

    def read(self, raw):
        if not self.filtered:
            return json.loads(raw)
        try:
            return self.resolve(parse_stack(raw))
        except ValueError:
            # A damaged preset cannot be checked and must not hide valid presets.
            return None


class Catalog:
    def __init__(self, directory, folders, *, start_session=False):
        self._start_session = start_session
        self.directory = Path(directory)
        self.db = self.directory / "catalog.sqlite3"
        self.folders = folders
        self._ready = False
        self._init_lock = threading.Lock()
        self._scan_lock = threading.Lock()

    @contextmanager
    def connection(self, write=False):
        if not self._ready:
            with self._init_lock:
                if not self._ready:
                    self.directory.mkdir(parents=True, exist_ok=True)
                    with self._open() as conn:
                        conn.execute("PRAGMA journal_mode=WAL")
                        with conn:
                            conn.execute("BEGIN IMMEDIATE")
                            version = conn.execute("PRAGMA user_version").fetchone()[0]
                            if version == 0:
                                for statement in SCHEMA.split(";"):
                                    if statement.strip():
                                        conn.execute(statement)
                                version = 1
                            if version == 1:
                                conn.execute("ALTER TABLE media ADD COLUMN generation TEXT NOT NULL DEFAULT '{}'")
                                conn.execute("PRAGMA user_version=2")
                                version = 2
                            if version == 2:
                                conn.execute("ALTER TABLE media ADD COLUMN remote_generation TEXT NOT NULL DEFAULT '{}'")
                                version = 3
                            if version == 3:
                                conn.execute("CREATE TABLE categories (name TEXT PRIMARY KEY NOT NULL)")
                                save_category_names(conn, DEFAULT_CATEGORIES)
                                save_category_names(conn, (
                                    name
                                    for _, fields in readable_fields(conn.execute("SELECT user_overrides,remote_metadata FROM loras"))
                                    for name in card_categories(*fields)
                                ))
                                conn.execute("PRAGMA user_version=4")
                                version = 4
                            if version != 4:
                                raise ValueError("Unsupported catalog version.")
                            if "kind" not in {row[1] for row in conn.execute("PRAGMA table_info(media)")}:
                                conn.execute("ALTER TABLE media ADD COLUMN kind TEXT NOT NULL DEFAULT 'image'")
                            # Older catalogs could delete this category before it controlled SFW.
                            save_category_names(conn, [NSFW])
                            conn.execute("""CREATE TABLE IF NOT EXISTS hidden_categories (
                                name TEXT PRIMARY KEY NOT NULL REFERENCES categories(name) ON DELETE CASCADE)""")
                            conn.execute("INSERT OR IGNORE INTO hidden_categories VALUES (?)", (NSFW,))
                            # Additive extension to v4, readable by the previous release.
                            columns = {row[1] for row in conn.execute("PRAGMA table_info(media)")}
                            if "details" not in columns:
                                conn.execute("ALTER TABLE media ADD COLUMN details TEXT NOT NULL DEFAULT '{}'")
                            conn.execute("CREATE TABLE IF NOT EXISTS studio_settings (name TEXT PRIMARY KEY, value TEXT NOT NULL)")
                            # Apply the startup preference once, before any view can read a card.
                            # Standalone readers (migration, diagnostics) keep the current policy.
                            if self._start_session:
                                value = "1" if policy.startup_enabled(conn) else "0"
                                conn.execute("INSERT OR REPLACE INTO studio_settings VALUES ('sfw',?)", (value,))
                            conn.execute("""CREATE TABLE IF NOT EXISTS civitai_checks (
                                lora_id TEXT PRIMARY KEY REFERENCES loras(id) ON DELETE CASCADE,
                                fingerprint TEXT NOT NULL, checked_at REAL NOT NULL)""")
                    self._ready = True
        with self._open() as conn, conn:
            conn.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            policy.setup(conn, policy.enabled(conn))
            yield conn

    def safe_mode(self):
        with self.connection() as conn:
            return policy.enabled(conn)

    def recheckable(self):
        with self.connection() as conn:
            rows = conn.execute("SELECT id,user_overrides,remote_metadata FROM allowed_cards WHERE remote_metadata<>'{}'")
            keys = []
            for row, (local, remote) in readable_fields(rows):
                needs_check = any(remote.get(field) not in ("safe", "explicit")
                                  for field in ("version_rating", "model_rating"))
                if (remote.get("version_id") and not local.get("offline") and local.get("origin") != "Privé"
                        and needs_check):
                    keys.append(row["id"])
            return keys

    def set_safe_mode(self, value):
        if type(value) is not bool:
            raise ValueError("SFW must be a boolean.")
        with self.connection(write=True) as conn:
            conn.execute("INSERT OR REPLACE INTO studio_settings VALUES ('sfw',?)", ("1" if value else "0",))
        return {"sfw": value}

    def set_safe_startup(self, value):
        if type(value) is not bool:
            raise ValueError("SFW Startup must be a boolean.")
        with self.connection(write=True) as conn:
            conn.execute("INSERT OR REPLACE INTO studio_settings VALUES ('sfw_startup',?)", ("1" if value else "0",))
        return {"sfw_startup": value}

    def set_hidden_categories(self, names, *, startup=None, merge=False):
        if not isinstance(names, list) or type(merge) is not bool:
            raise ValueError("Invalid hidden category list.")
        if startup is not None and type(startup) is not bool:
            raise ValueError("SFW Startup must be a boolean.")
        requested = {require_category_name(name, maximum=65536) for name in names} | {NSFW}
        with self.connection(write=True) as conn:
            prior = policy.hidden_categories(conn)
            known = set(read_category_names(conn))
            if merge:
                # Earlier builds stored hidden names per browser. Never unhide another user's choices.
                requested = prior | (requested & known)
            elif requested - known:
                raise ValueError("Categories changed. Reopen Hidden categories and try again.")
            if startup is not None:
                conn.execute("INSERT OR REPLACE INTO studio_settings VALUES ('sfw_startup',?)", ("1" if startup else "0",))
            if requested != prior:
                conn.executemany("DELETE FROM hidden_categories WHERE name=?", ((name,) for name in prior - requested))
                conn.executemany("INSERT INTO hidden_categories VALUES (?)", ((name,) for name in requested - prior))
            return {"hidden_categories": sorted(requested), "sfw_startup": policy.startup_enabled(conn),
                    "sfw": policy.enabled(conn), "changed": requested != prior}

    def visibility_status(self):
        with self.connection() as conn:
            hidden = policy.hidden_categories(conn)
            status = {"sfw": policy.enabled(conn), "sfw_startup": policy.startup_enabled(conn),
                      "hidden_categories": sorted(hidden)}
            if not status["sfw"]:
                return status
            groups = {"unknown": 0, "restricted": 0}
            for row in conn.execute("""SELECT path,remote_metadata,user_overrides FROM loras
                                       WHERE id NOT IN (SELECT id FROM allowed_cards)"""):
                try:
                    stored_fields(row)
                    label = "restricted"
                except DamagedCard:
                    label = "unknown"
                groups[label] += 1
            return status | groups

    @contextmanager
    def _open(self):
        conn = sqlite3.connect(self.db, timeout=15)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys=ON")
            yield conn
        finally:
            conn.close()

    def scan(self, force=False):
        with self._scan_lock:
            if not force and time.monotonic() - getattr(self, "_scanned_at", -100) < 8:
                return
            seen = {}
            for entry in self.folders.get_filename_list("loras"):
                try:
                    name = file_name(entry)
                    path = resolve(self.folders, name)
                    if path:
                        seen[name] = signature(path.stat())
                except (OSError, ValueError):
                    continue
            with self.connection(write=True) as conn:
                known = {row["path"]: row for row in conn.execute(
                    "SELECT id, path, present, identity, fingerprint, sha256 FROM loras")}
                identities = {}
                seen_identities = {}
                for name, sig in seen.items():
                    if sig[0]:
                        seen_identities[sig[0]] = seen_identities.get(sig[0], 0) + 1
                missing = []
                for name, row in known.items():
                    if name not in seen:
                        if row["identity"]:
                            identities.setdefault(row["identity"], []).append(row)
                        if row["present"]:
                            missing.append((row["id"],))
                if missing:
                    conn.executemany("UPDATE loras SET present=0 WHERE id=?", missing)
                for name, (identity, fingerprint) in seen.items():
                    row = known.get(name)
                    if row is None and identity and seen_identities[identity] == 1:
                        candidates = identities.get(identity, [])
                        if len(candidates) == 1 and candidates[0]["fingerprint"] == fingerprint:
                            row = candidates[0]
                    if row:
                        if (row["path"] == name and row["present"] and row["identity"] == identity
                                and row["fingerprint"] == fingerprint):
                            continue
                        digest = row["sha256"] if row["fingerprint"] == fingerprint else None
                        conn.execute("""UPDATE loras SET path=?,present=1,identity=?,fingerprint=?,
                                        sha256=? WHERE id=?""",
                                     (name, identity, fingerprint, digest, row["id"]))
                    else:
                        conn.execute("""INSERT INTO loras
                            (id,path,present,identity,fingerprint,updated)
                            VALUES (?,?,1,?,?,?)""",
                                     (uuid.uuid4().hex, name, identity, fingerprint, now()))
            self._scanned_at = time.monotonic()

    @staticmethod
    def row(conn, key):
        row = conn.execute("SELECT * FROM allowed_cards WHERE id=?", (key,)).fetchone()
        if row is None:
            raise KeyError("LoRA card not found.")
        return row

    @staticmethod
    def card(row, local_media=False, fields=None):
        if fields is None:
            local, remote = stored_fields(row)
            local, remote = normalize_card_category(local), normalize_card_category(remote)
        else:
            # List responses discard both raw fields. Normalize the merged categories just once.
            local, remote = fields
        merged = {"name": PurePosixPath(row["path"]).stem, "type": remote.get("base_model") or row["suggested_type"],
                  "origin": "Privé", "triggers": [], "tags": [], "favorite": False}
        merged.update({key: value for key, value in remote.items() if key in REMOTE_FIELDS})
        if remote.get("version_id") and (local or local_media):
            merged["origin"] = "Hybride"
        merged.update(local)
        merged["categories"], automatic, manual = display_categories(local, remote, row["path"])
        if merged["categories"]:
            merged["category"] = merged["categories"][0]
        else:
            merged.pop("category", None)
        return {"id": row["id"], "file": row["path"], "present": bool(row["present"]),
                "cover": row["cover"], "updated": row["updated"], "data": merged,
                "user_overrides": local, "remote_metadata": remote,
                "nsfw_auto": automatic, "nsfw_manual": manual,
                "unlinked": not remote.get("version_id") and local.get("origin") != "Privé"}

    def cards(self, view=None, *, rescan=False, diagnostics=None):
        self.scan(force=rescan)
        with self.connection() as conn:
            safe = policy.enabled(conn)
            if diagnostics is not None:
                diagnostics.update(damaged=0, sfw=safe)
            if view == "stack":
                # Stack labels need neither gallery queries nor the full card payload.
                labels = []
                rows = conn.execute("SELECT id,path,present,user_overrides,remote_metadata FROM allowed_cards")
                for row, (local, remote) in readable_fields(rows, diagnostics):
                    data = {field: local[field] if field in local else remote[field]
                            for field in ("name", "display_name") if field in local or field in remote}
                    if "name" not in data:
                        data["name"] = PurePosixPath(row["path"]).stem
                    names, _, _ = display_categories(local, remote, row["path"])
                    if names:
                        data["category"] = names[0]
                    labels.append({"id": row["id"], "file": row["path"], "present": bool(row["present"]),
                                   "data": data})
                return labels
            rows = conn.execute("""SELECT loras.*, (SELECT COUNT(*) FROM allowed_media WHERE lora_id=loras.id
                AND hidden=0) AS image_count, EXISTS(SELECT 1 FROM allowed_media WHERE lora_id=loras.id
                AND source='local' AND hidden=0) AS local_media, COALESCE(
                (SELECT id FROM allowed_media WHERE lora_id=loras.id AND id=loras.cover
                    AND hidden=0 AND thumbnail IS NOT NULL),
                (SELECT id FROM allowed_media WHERE lora_id=loras.id AND hidden=0
                    AND thumbnail IS NOT NULL ORDER BY position,id LIMIT 1), '') AS tile
                FROM allowed_cards AS loras""").fetchall()
        cards = []
        for row, fields in readable_fields(rows, diagnostics):
            card = self.card(row, row["local_media"], fields)
            card.pop("user_overrides")
            card.pop("remote_metadata")
            prompts = [card["data"].pop(key, "") for key in PROMPT_FIELDS]
            if safe:
                card["cover"] = row["tile"] or None
                card["data"].pop("description", None)
                card["data"].pop("notes", None)
                card["data"].pop("triggers", None)
            if view == "library":
                for key in ("notes", "description", "triggers", "version"):
                    card["data"].pop(key, None)
            card.update(file_details(row), tile=row["tile"], image_count=min(GALLERY_LIMIT, row["image_count"]),
                        has_prompt=any(prompts))
            cards.append(card)
        return cards

    def get(self, key):
        with self.connection() as conn:
            row = self.row(conn, key)
            count, local = conn.execute("""SELECT COUNT(*),SUM(source='local') FROM allowed_media
                WHERE lora_id=? AND hidden=0""", (key,)).fetchone()
            card = self.card(row, local)
            if policy.enabled(conn):
                if not conn.execute("SELECT 1 FROM allowed_media WHERE id=? AND lora_id=? AND hidden=0", (card["cover"], key)).fetchone():
                    card["cover"] = None
                if card["remote_metadata"]:
                    for field in ("description", "notes", "triggers", *PROMPT_FIELDS):
                        if field not in card["user_overrides"]:
                            card["data"].pop(field, None)
                        card["remote_metadata"].pop(field, None)
        return card | file_details(row) | {
            "image_count": min(GALLERY_LIMIT, count), "local_images": local or 0,
            "archived_images": max(0, count - GALLERY_LIMIT),
        }

    def unmatched_files(self):
        if self.safe_mode():
            return []
        self.scan()
        with self.connection() as conn:
            rows = conn.execute("""SELECT loras.id, loras.fingerprint, user_overrides, remote_metadata
                FROM loras LEFT JOIN civitai_checks ON loras.id=civitai_checks.lora_id
                AND loras.fingerprint=civitai_checks.fingerprint WHERE present=1
                AND (checked_at IS NULL OR checked_at<?) ORDER BY loras.path""", (time.time() - 7 * 86400,))
            return [(row["id"], row["fingerprint"]) for row, (local, remote) in readable_fields(rows)
                    if not local.get("offline") and local.get("origin") != "Privé" and not remote.get("version_id")]

    def mark_civitai_checked(self, key, fingerprint):
        with self.connection(write=True) as conn:
            conn.execute("""INSERT OR REPLACE INTO civitai_checks
                SELECT id,fingerprint,? FROM loras WHERE id=? AND fingerprint=?""", (time.time(), key, fingerprint))

    def get_by_path(self, name):
        self.scan()
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM allowed_cards WHERE path=?", (file_name(name),)).fetchone()
            if row is None:
                raise KeyError("LoRA file not found in the catalog.")
            key = row["id"]
        return self.get(key)

    def edit(self, key, data):
        data = valid_fields(data)
        with self.connection(write=True) as conn:
            row = self.row(conn, key)
            local, remote = stored_fields(row)
            merged = normalize_card_category(local)
            if "category" in data:
                merged.pop("categories", None)
            if "categories" in data:
                merged.pop("category", None)
            for field, value in data.items():
                if value is None:
                    merged.pop(field, None)
                else:
                    merged[field] = value
            names = card_categories(merged, remote)
            masked = policy.hidden_categories(conn)
            hidden = policy.enabled(conn) and policy.classification(remote, merged, row["path"], masked) != "allowed"
            if hidden and not (merged.get("sensitive") or masked.intersection(names)):
                raise ValueError("Turn off SFW before restricting this card.")
            save_category_names(conn, names)
            conn.execute("UPDATE loras SET user_overrides=?,updated=? WHERE id=?", (dump(merged), now(), key))
        return {"hidden_by_sfw": True} if hidden else self.get(key)

    def categories(self):
        with self.connection() as conn:
            # Editing and visibility need the complete directory, including empty categories.
            return read_category_names(conn)

    def create_category(self, category):
        name = require_category_name(category)
        with self.connection(write=True) as conn:
            save_category_names(conn, [name])
        return {"category": name}

    def delete_category(self, category):
        name = require_category_name(category, maximum=65536)
        if name == NSFW:
            raise ValueError("NSFW controls SFW mode. Remove it from selected LoRAs instead.")
        orphaned = 0
        with self.connection(write=True) as conn:
            if policy.enabled(conn):
                raise ValueError("Global deletion is locked in SFW mode.")
            conn.execute("DELETE FROM categories WHERE name=?", (name,))
            updated = now()
            rows = conn.execute("SELECT id, user_overrides, remote_metadata FROM loras").fetchall()
            for row in rows:
                overrides, remote = stored_fields(row)
                local_names, remote_names = card_categories(overrides, {}), card_categories({}, remote)
                if name not in local_names and name not in remote_names:
                    continue
                if card_categories(overrides, remote) == [name]:
                    orphaned += 1
                if name in remote_names:
                    set_categories(remote, [item for item in remote_names if item != name])
                if name in local_names:
                    set_categories(overrides, [item for item in local_names if item != name])
                conn.execute("UPDATE loras SET user_overrides=?,remote_metadata=?,updated=? WHERE id=?",
                             (dump(overrides), dump(remote), updated, row["id"]))
        return {"updated": orphaned}

    def assign_category(self, keys, category):
        return self.change_categories(keys, [require_category_name(category)], [])

    def change_categories(self, keys, additions, removals):
        if not isinstance(keys, list) or not keys or any(
            not isinstance(key, str) or not ID.fullmatch(key) for key in keys
        ):
            raise ValueError("Select valid LoRA cards.")
        if not isinstance(additions, list) or not isinstance(removals, list):
            raise ValueError("Invalid category selection.")
        additions = [require_category_name(name) for name in additions]
        removals = {require_category_name(name, maximum=65536) for name in removals}
        changes = []
        with self.connection(write=True) as conn:
            save_category_names(conn, additions)
            hidden = policy.enabled(conn) and bool(policy.hidden_categories(conn).intersection(additions))
            unique = list(dict.fromkeys(keys))
            for start in range(0, len(unique), 500):
                batch = unique[start:start + 500]
                params = ",".join("?" for _ in batch)
                rows = conn.execute(f"""SELECT id,user_overrides,remote_metadata FROM allowed_cards
                                        WHERE id IN ({params})""", batch).fetchall()
                if len(rows) != len(batch):
                    raise KeyError("LoRA card not found.")
                for row in rows:
                    overrides, remote = stored_fields(row)
                    current = card_categories(overrides, remote)
                    names = list(dict.fromkeys([name for name in current if name not in removals] + additions))
                    clear_sensitive = NSFW in removals and NSFW not in additions and overrides.get("sensitive")
                    if clear_sensitive:
                        overrides.pop("sensitive")
                    if names != current:
                        if len(names) > 2000 and len(names) >= len(current):
                            raise ValueError("A LoRA can have up to 2,000 categories. Remove categories first.")
                        set_categories(overrides, names)
                    if names != current or clear_sensitive:
                        changes.append((dump(overrides), row["id"]))
            if changes:
                updated = now()
                conn.executemany("UPDATE loras SET user_overrides=?,updated=? WHERE id=?",
                                 ((overrides, updated, key) for overrides, key in changes))
        result = {"updated": len(changes)}
        if hidden:
            result["hidden_by_sfw"] = True
        return result

    def relink(self, key, name):
        name = file_name(name)
        self.scan(force=True)
        with self.connection(write=True) as conn:
            source = self.row(conn, key)
            if source["present"]:
                raise ValueError("Only cards with missing files can be relinked.")
            row = conn.execute("SELECT * FROM allowed_cards WHERE path=? AND present=1", (name,)).fetchone()
            if row is None:
                raise ValueError("Replacement file not found.")
            references = conn.execute("SELECT 1 FROM media WHERE lora_id=?", (row["id"],)).fetchone()
            if references or json.loads(row["user_overrides"]) or json.loads(row["remote_metadata"]):
                raise ValueError("The replacement file already has card data.")
            conn.execute("DELETE FROM loras WHERE id=?", (row["id"],))
            conn.execute("""UPDATE loras SET path=?,present=1,identity=?,fingerprint=?,sha256=?,
                suggested_type=?,updated=? WHERE id=?""", (name, row["identity"], row["fingerprint"],
                row["sha256"], row["suggested_type"], now(), key))
        return self.get(key)

    def work_files(self, rows):
        """Resolve renamed files in one snapshot, keeping portable workflow paths as fallback."""
        keys = list(dict.fromkeys(row["id"] for row in rows if row["id"]))
        paths = {}
        if keys and self.db.is_file():
            with self.connection() as conn:
                for start in range(0, len(keys), 500):
                    batch = keys[start:start + 500]
                    params = ",".join("?" for _ in batch)
                    paths.update(conn.execute(f"SELECT id,path FROM loras WHERE present=1 AND id IN ({params})", batch))
        return [paths.get(row["id"], row["file"]) for row in rows]

    def hash(self, key, check_cancel):
        with self.connection() as conn:
            row = self.row(conn, key)
        path = resolve(self.folders, row["path"])
        if path is None:
            raise ValueError("LoRA file is missing.")
        _, fingerprint = signature(path.stat())
        check_cancel()
        if not row["present"] or row["fingerprint"] != fingerprint:
            raise ValueError("LoRA file changed. Rescan files and retry.")
        if row["sha256"]:
            return row["sha256"]
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            while block := stream.read(4 * 1024 * 1024):
                check_cancel()
                digest.update(block)
        if signature(path.stat())[1] != fingerprint:
            raise ValueError("The LoRA file changed while calculating its SHA-256 hash.")
        result = digest.hexdigest()
        with self.connection(write=True) as conn:
            check_cancel()
            if not conn.execute("UPDATE loras SET sha256=? WHERE id=? AND fingerprint=? AND present=1",
                                (result, key, fingerprint)).rowcount:
                raise ValueError("The LoRA file changed while calculating its SHA-256 hash.")
        return result

    def presets(self, name=None, *, names_only=False):
        self.scan()
        with self.connection() as conn:
            access = _PresetAccess(conn)
            if name is not None:
                row = conn.execute("SELECT stack FROM presets WHERE name=?", (name,)).fetchone()
                stack = access.read(row["stack"]) if row else None
                if stack is None:
                    raise KeyError("Preset unavailable.")
                return {"name": name, "stack": stack}
            entries = []
            for row in conn.execute("SELECT name,stack FROM presets ORDER BY name COLLATE NOCASE"):
                stack = access.read(row["stack"])
                if stack is not None:
                    entries.append({"name": row["name"]} if names_only else {"name": row["name"], "stack": stack})
            return entries

    def save_preset(self, name, stack, *, acknowledge=False):
        if not isinstance(name, str) or not name.strip() or len(name) > 120:
            raise ValueError("Preset names must contain 1 to 120 characters.")
        name = name.strip()
        stack = parse_stack(stack)
        self.scan()
        with self.connection(write=True) as conn:
            access = _PresetAccess(conn)
            if access.filtered:
                if access.resolve(stack) is None:
                    raise ValueError("Remove hidden or missing LoRAs from this stack before saving it in SFW mode.")
                previous = conn.execute("SELECT stack FROM presets WHERE name=?", (name,)).fetchone()
                if previous and access.read(previous["stack"]) is None:
                    raise ValueError("This preset name is unavailable. Choose a different name.")
            conn.execute("INSERT OR REPLACE INTO presets VALUES (?,?)", (name, dump(stack)))
        return {"ok": True} if acknowledge else self.presets()

    def delete_preset(self, name):
        self.scan()
        with self.connection(write=True) as conn:
            access = _PresetAccess(conn)
            if access.filtered:
                row = conn.execute("SELECT stack FROM presets WHERE name=?", (name,)).fetchone()
                if not row or access.read(row["stack"]) is None:
                    raise KeyError("Preset unavailable.")
            conn.execute("DELETE FROM presets WHERE name=?", (name,))
