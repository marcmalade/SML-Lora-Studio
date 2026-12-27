"""Sauvegardes de catalogue indépendantes des fichiers de poids."""

import hashlib
import json
import uuid
import os
import tempfile
from pathlib import Path
from contextlib import contextmanager
from zipfile import ZIP_STORED, BadZipFile, ZipFile

from . import policy
from .identity import LEGACY_ID, STUDIO_ID
from .catalog import (
    DamagedCard,
    stored_fields,
    FIELDS,
    ID,
    card_categories,
    dump,
    file_name,
    now,
    parse_stack,
    read_category_names,
    require_category_name,
    save_category_names,
    valid_fields,
)
from .civitai import API_HOSTS, IMAGE_HOSTS, allowed, image_key, number
from .media import Media, IMAGE_CONTENT_TYPES, MAX_IMAGE, VIDEO_CONTENT_TYPES, generation_data

MANIFEST_LIMIT = 128 * 1024 * 1024
MEMBER_LIMIT = 350_000
PACK_LIMIT = 32 * 1024 * 1024 * 1024


def export_card(catalog, row):
    try:
        model = catalog.card(row)
        model.pop("data")
        model.pop("present")
        return model
    except DamagedCard:
        # Keep the raw fields together. Older importers must reject this record,
        # not treat a damaged private card as a new, unlinked public candidate.
        return {"id": row["id"], "file": row["path"], "cover": row["cover"], "updated": row["updated"],
                "recovery": {k: row[k] for k in ("user_overrides", "remote_metadata")}}


def snapshot(catalog):
    catalog.scan()
    with catalog.connection() as conn:
        if policy.enabled(conn):
            raise ValueError("Turn off SFW before exporting a full library.")
        models = [export_card(catalog, row) for row in conn.execute("SELECT * FROM loras ORDER BY path")]
        galleries = {model["id"]: [] for model in models}
        for row in conn.execute("SELECT * FROM media ORDER BY lora_id,position,id"):
            entry = dict(row)
            entry["details"] = json.loads(entry["details"])
            entry["generation"] = json.loads(entry["generation"])
            entry["remote_generation"] = json.loads(entry["remote_generation"])
            galleries[entry["lora_id"]].append(entry)
        for model in models:
            model["media"] = galleries[model["id"]]
        presets = [{"name": row["name"], "stack": json.loads(row["stack"])}
                   for row in conn.execute("SELECT * FROM presets ORDER BY name")]
        categories = read_category_names(conn)
        hidden = sorted(policy.hidden_categories(conn))
    return {"format": STUDIO_ID, "version": 1, "loras": models, "presets": presets,
            "categories": categories, "hidden_categories": hidden}


def check_structure(manifest):
    # Bound allocations on arrays of tiny values as well as total encoded bytes.
    if manifest.count(b"{") + manifest.count(b"[") > 2_000_000 or manifest.count(b",") > 8_000_000:
        raise ValueError("The backup exceeds the manifest complexity budget.")


def serialize(catalog, media, target=None):
    # Keep the v1 envelope. Bound the encoded buffer while reading one gallery at a time.
    catalog.scan()
    manifest = bytearray()
    required, blobs = set(), set()

    def append(value):
        chunk = value.encode("utf-8")
        if len(manifest) + len(chunk) > MANIFEST_LIMIT:
            raise ValueError("The catalog exceeds the manifest size limit.")
        manifest.extend(chunk)

    with catalog.connection() as conn:
        if policy.enabled(conn):
            raise ValueError("Turn off SFW before exporting a full library.")
        header = {"format": STUDIO_ID, "version": 1}
        append(dump(header)[:-1] + ',"loras":[')
        for index, row in enumerate(conn.execute("SELECT * FROM loras ORDER BY path")):
            model = export_card(catalog, row)
            append(("," if index else "") + dump(model)[:-1] + ',"media":[')
            for position, item in enumerate(conn.execute(
                    "SELECT * FROM media WHERE lora_id=? ORDER BY position,id", (row["id"],))):
                entry = dict(item)
                for field in ("generation", "remote_generation", "details"):
                    entry[field] = json.loads(entry[field])
                append(("," if position else "") + dump(entry))
                if target is not None:
                    if entry["source"] == "local" and not entry["hidden"]:
                        required.add(entry["original"])
                    blobs.update(entry[k] for k in ("original", "thumbnail") if entry[k])
            append("]}")
        append('],"presets":[')
        for index, row in enumerate(conn.execute("SELECT * FROM presets ORDER BY name")):
            append(("," if index else "") + dump({"name": row["name"], "stack": json.loads(row["stack"])}))
        append('],"categories":[')
        for index, row in enumerate(conn.execute("SELECT name FROM categories ORDER BY name COLLATE NOCASE")):
            append(("," if index else "") + dump(row["name"]))
        append('],"hidden_categories":' + dump(sorted(policy.hidden_categories(conn))) + "}")
    check_structure(manifest)
    if target is None:
        return bytes(manifest)
    if len(blobs) + 1 > MEMBER_LIMIT:
        raise ValueError("Too many files in backup.")
    paths = {blob: media.path(blob) for blob in sorted(blobs)}
    if any(not blob or not paths[blob].is_file() for blob in required):
        raise ValueError("ZIP export stopped: at least one original from the local gallery is missing. "
                         "Recover or replace it first, or export JSON for catalog metadata only.")
    if any(path.stat().st_size > MAX_IMAGE for path in paths.values() if path.is_file()):
        raise ValueError("Media file exceeds the import limit.")
    if sum(path.stat().st_size for path in paths.values() if path.is_file()) + len(manifest) > PACK_LIMIT:
        raise ValueError("The backup exceeds 32 GiB.")
    with ZipFile(target, "w", compression=ZIP_STORED) as archive:
        archive.writestr("catalog.json", bytes(manifest))
        for blob, path in paths.items():
            if blob in required or path.is_file():
                try:
                    with path.open("rb") as source, archive.open("media/" + path.name, "w") as member:
                        digest = hashlib.sha256()
                        while chunk := source.read(512 * 1024):
                            digest.update(chunk)
                            member.write(chunk)
                        if digest.hexdigest() != blob.split(".")[0]:
                            raise ValueError("Media changed or is damaged. Repair it before exporting ZIP.")
                except FileNotFoundError as error:
                    if blob in required:
                        raise ValueError("ZIP export stopped: a local gallery original disappeared during export.") from error


def identifier(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ValueError("Invalid backup identifier.")
    return value


def same_media(entry, item, source, normalized):
    if entry["source"] != source:
        return False
    if source == "local":
        return entry["original"] == item["original"]
    if item["remote_id"] and entry["remote_id"]:
        return item["remote_id"] == entry["remote_id"]
    return ((item["remote_id"] and item["remote_id"] == entry["remote_id"]) or
            (normalized and entry["url"] and normalized == image_key(entry["url"])))


@contextmanager
def install(catalog, media, staged, blobs):
    promoted = []
    try:
        with catalog.connection(write=True) as conn:
            if policy.enabled(conn):
                raise ValueError("Turn off SFW before restoring a full catalog.")
            yield conn
            used = {value for row in conn.execute("SELECT original,thumbnail FROM media")
                    for value in row if value in blobs}
            for blob in used:
                target = media.path(blob)
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    os.replace(staged.path(blob), target)
                    promoted.append(target)
    except BaseException:
        # Another writer can acquire the lock between rollback and cleanup.
        # Never unlink a file adopted by that writer.
        if promoted:
            with catalog.connection(write=True) as conn:
                referenced = {name for row in conn.execute("SELECT original,thumbnail FROM media") for name in row}
                for path in promoted:
                    if path.name not in referenced:
                        path.unlink(missing_ok=True)
        raise


def restore_data(catalog, media, raw, archive=None):
    catalog.directory.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=catalog.directory) as directory:
        staged = Media(catalog)
        staged.directory = Path(directory)
        return _restore(catalog, media, raw, archive, staged)


def _restore(catalog, media, raw, archive, staged):
    if len(raw) > MANIFEST_LIMIT:
        raise ValueError("Backup manifest is too large.")
    if archive and (len(archive.infolist()) > MEMBER_LIMIT or len(set(archive.namelist())) != len(archive.infolist())
                    or sum(member.file_size for member in archive.infolist()) > PACK_LIMIT):
        raise ValueError("Duplicate members or oversized backup.")
    check_structure(raw)
    data = json.loads(raw)
    if (not isinstance(data, dict) or data.get("format") not in (STUDIO_ID, LEGACY_ID) or
            data.get("version") != 1 or not isinstance(data.get("loras"), list) or
            not isinstance(data.get("presets"), list)):
        raise ValueError("Unsupported SML Lora Studio backup format.")
    categories = data.get("categories", [])
    if not isinstance(categories, list):
        raise ValueError("Invalid categories in backup.")
    category_names = [require_category_name(name, maximum=65536) for name in categories]
    hidden = data.get("hidden_categories", [])
    if not isinstance(hidden, list):
        raise ValueError("Invalid hidden categories in backup.")
    hidden_names = {require_category_name(name, maximum=65536) for name in hidden}
    if not hidden_names.issubset(category_names):
        raise ValueError("Unknown hidden category in backup.")
    available = set(archive.namelist()) if archive else set()
    restored = set()
    verified = set()
    posters = {}

    def restore_blob(blob, video=False):
        if blob is None:
            return None
        path = media.path(blob)
        if path.suffix not in (VIDEO_CONTENT_TYPES if video else IMAGE_CONTENT_TYPES):
            raise ValueError("Media format does not match the backup manifest.")
        if blob in restored or blob in verified:
            return blob
        if path.is_file():
            if path.stat().st_size > MAX_IMAGE or hashlib.sha256(path.read_bytes()).hexdigest() != blob.split(".")[0]:
                raise ValueError("Existing media file does not match its reference.")
            verified.add(blob)
            return blob
        member = "media/" + blob
        if member not in available:
            return None
        info = archive.getinfo(member)
        if info.file_size > MAX_IMAGE:
            raise ValueError("Media file in backup exceeds the size limit.")
        with archive.open(info) as stream:
            content = stream.read(MAX_IMAGE + 1)
        if hashlib.sha256(content).hexdigest() != blob.split(".")[0]:
            raise ValueError("Media hash in backup does not match.")
        if video:
            original = staged.store_video(content)
        else:
            original, preview = staged.decode(content)
            posters[original] = preview
        if original != blob:
            raise ValueError("Media format does not match the backup manifest.")
        restored.add(blob)
        return blob

    # Older batch edits could persist >2,000 memberships. Keep them recoverable.
    models = []
    missing_local = 0
    recovery = {}
    seen_names, seen_ids, seen_media = set(), set(), set()
    for model in data["loras"]:
        old_id = identifier(model["id"])
        name = file_name(model["file"])
        if old_id in seen_ids or name in seen_names:
            raise ValueError("Duplicate card in backup.")
        seen_ids.add(old_id)
        seen_names.add(name)
        if "recovery" in model:
            raw_fields = model["recovery"]
            if (not isinstance(raw_fields, dict) or set(raw_fields) != {"user_overrides", "remote_metadata"}
                    or not all(isinstance(value, str) for value in raw_fields.values())
                    or "user_overrides" in model or "remote_metadata" in model):
                raise ValueError("Invalid recovery record.")
            try:
                stored_fields(raw_fields)
            except DamagedCard:
                recovery[old_id] = raw_fields
            else:
                raise ValueError("Only damaged metadata belongs in a recovery record.")
            overrides, remote = {}, {}
        else:
            overrides = valid_fields(model["user_overrides"], category_limit=65536)
            remote = model["remote_metadata"]
        if not isinstance(remote, dict):
            raise ValueError("Invalid Civitai metadata in backup.")
        safe_remote = valid_fields({k: v for k, v in remote.items() if k in FIELDS}, category_limit=65536)
        if remote.get("red") is True:
            safe_remote["red"] = True
        for field in ("version_rating", "model_rating"):
            if remote.get(field) in ("safe", "explicit", "mature", "unknown"):
                safe_remote[field] = remote[field]
        if remote.get("extended") is True:
            safe_remote["extended"] = True
        for field in ("version_id", "model_id"):
            if number(remote.get(field)):
                safe_remote[field] = number(remote[field])
        for field in ("base_model", "synced_at"):
            if isinstance(remote.get(field), str):
                safe_remote[field] = remote[field][:500]
        if remote.get("url"):
            parts = allowed(remote["url"], API_HOSTS | {"civitai.red", "www.civitai.red"})
            if parts.hostname.endswith(".red"):
                safe_remote["red"] = True
            safe_remote["url"] = remote["url"]
        if not isinstance(model["media"], list):
            raise ValueError("Invalid gallery in backup.")
        entries = []
        for item in model["media"]:
            media_id = identifier(item["id"])
            if media_id in seen_media:
                raise ValueError("Duplicate gallery ID in backup.")
            seen_media.add(media_id)
            source = item["source"]
            kind = item.get("kind", "image")
            if source not in ("local", "civitai") or not isinstance(item["caption"], str):
                raise ValueError("Invalid gallery entry in backup.")
            if kind not in ("image", "video"):
                raise ValueError("Invalid media type in backup.")
            original = restore_blob(item["original"], video=kind == "video")
            if source == "local" and not original:
                if item["hidden"] != 1 or (item.get("details") or {}).get("awaiting_original"):
                    missing_local += 1
                # Preserve annotations by content digest without exposing a broken local slot.
                if not item["original"]:
                    continue
                original = item["original"]
            thumb = restore_blob(item["thumbnail"])
            details = item.get("details", {})
            if not isinstance(details, dict) or len(dump(details)) > 262144:
                raise ValueError("Invalid media provenance.")
            if any(field in details and type(details[field]) is not bool
                   for field in ("animated", "sensitive", "red", "awaiting_original")):
                raise ValueError("Invalid media flags.")
            if any(name in details and not isinstance(details[name], str)
                   for name in ("provenance", "state", "date", "rating", "version", "poster")):
                raise ValueError("Invalid media provenance fields.")
            if "checked" in details and type(details["checked"]) not in (int, float):
                raise ValueError("Invalid lookup timestamp.")
            if details.get("poster"):
                allowed(details["poster"], IMAGE_HOSTS)
            unavailable = source == "local" and original not in restored and not media.path(original).is_file()
            if unavailable:
                details["awaiting_original"] = True
                thumb = None
            else:
                details.pop("awaiting_original", None)
            if details.get("animated") and not thumb:
                thumb = posters.get(original)
                if thumb:
                    restored.add(thumb)
            if not unavailable and not thumb and kind == "image" and not details.get("animated"):
                thumb = original
            url = item["url"] if source == "civitai" else None
            normalized = image_key(url) if url else None
            entries.append({"id": media_id, "source": source, "details": details, "kind": kind, "caption": item["caption"][:16384],
                            "original": original, "thumbnail": thumb, "url": url,
                            "remote_id": number(item["remote_id"]), "normalized": normalized,
                            "scope": item["scope"] if item["scope"] in ("version", "extended") else None,
                            "attribution": str(item["attribution"] or "")[:500], "hidden": int(unavailable or (item["hidden"] == 1 and not item.get("details", {}).get("awaiting_original"))),
                            "generation": generation_data(item.get("generation", {}), keep_empty=True),
                            "remote_generation": generation_data(item.get("remote_generation", {}))})
        models.append((old_id, name, overrides, safe_remote, entries, model.get("cover")))

    catalog.scan()
    ids = {}
    file_count = 0
    with install(catalog, media, staged, restored) as conn:
        save_category_names(conn, category_names)
        # Importing a library never unmasks categories in the receiving catalog.
        conn.executemany("INSERT OR IGNORE INTO hidden_categories VALUES (?)", ((name,) for name in hidden_names))
        for old_id, name, overrides, remote, entries, cover in models:
            row = conn.execute("SELECT * FROM loras WHERE id=? OR path=? ORDER BY (id=?) DESC LIMIT 1",
                               (old_id, name, old_id)).fetchone()
            key = row["id"] if row else old_id
            ids[old_id] = key
            merged = overrides
            if old_id in recovery:
                damaged = recovery[old_id]
                raw = damaged["user_overrides"], damaged["remote_metadata"]
                if row:
                    current = row["user_overrides"], row["remote_metadata"]
                    if current != raw and current != ("{}", "{}"):
                        raise ValueError("Recovery record conflicts with existing metadata. Restore to a new catalog.")
                    conn.execute("UPDATE loras SET user_overrides=?,remote_metadata=? WHERE id=?", (*raw, key))
                else:
                    conn.execute("INSERT INTO loras(id,path,updated,user_overrides,remote_metadata) VALUES (?,?,?,?,?)",
                                 (key, name, now(), *raw))
            elif row:
                local, prior = stored_fields(row)
                if "category" in local or "categories" in local:
                    overrides = {field: value for field, value in overrides.items() if field not in {"category", "categories"}}
                merged = overrides | local
                remote = prior | {"red": True} if prior and remote.get("red") else prior or remote
                conn.execute("UPDATE loras SET user_overrides=?,remote_metadata=?,updated=? WHERE id=?",
                             (dump(merged), dump(remote), now(), key))
            else:
                conn.execute("INSERT INTO loras(id,path,updated,user_overrides,remote_metadata) VALUES (?,?,?,?,?)",
                             (key, name, now(), dump(overrides), dump(remote)))
            save_category_names(conn, card_categories(merged, remote))
            existing = {entry["id"]: entry for entry in conn.execute(
                "SELECT * FROM media WHERE lora_id=? ORDER BY position,id", (key,))}
            # Match alternate identities only against unclaimed destination entries, not
            # against other rows in the same backup. Distinct slots may share the same pixels.
            reserved = {item["id"] for item in entries}
            for item in entries:
                media_id = item.pop("id")
                normalized = item.pop("normalized")
                source = item.pop("source")
                other = existing.get(media_id)
                if other is not None and (other["source"] != source or
                        (source == "local" and other["original"] != item["original"]) or
                        (source == "civitai" and other["remote_id"] and item["remote_id"]
                         and other["remote_id"] != item["remote_id"])):
                    other = None
                if other is None:
                    other = next((entry for entry in existing.values()
                                  if entry["id"] not in reserved and same_media(entry, item, source, normalized)), None)
                actual = other["id"] if other else media_id
                if other:
                    reserved.add(actual)
                    if other["hidden"]:
                        prior = json.loads(other["details"])
                        if not prior.get("awaiting_original") or item["hidden"] or other["original"] != item["original"]:
                            continue
                        prior.pop("awaiting_original")
                        conn.execute("UPDATE media SET hidden=0,details=? WHERE id=?", (dump(prior), actual))
                        other = dict(other) | {"details": dump(prior)}
                        file_count += 1
                    present = other["generation"]
                    local_generation = json.loads(present) if isinstance(present, str) else present
                    generation = item["generation"] | local_generation
                    old_details = json.loads(other["details"])
                    details = item["details"] | old_details
                    if item["details"].get("rating") == "explicit":
                        details["rating"] = "explicit"
                    if item["details"].get("sensitive"):
                        details["sensitive"] = True
                    conn.execute("UPDATE media SET details=? WHERE id=?", (dump(details), actual))
                    previous_remote = other["remote_generation"]
                    remote_generation = item["remote_generation"] | (json.loads(previous_remote) if isinstance(previous_remote, str) else previous_remote)
                    kind = other["kind"]
                    original = other["original"]
                    if kind == item["kind"]:
                        original = original or item["original"]
                    elif other["source"] == source == "civitai" and item["kind"] == "video":
                        kind, original = "video", item["original"]
                    thumbnail = other["thumbnail"]
                    if not thumbnail or not media.path(thumbnail).is_file():
                        if kind == "image" and original and original != item["original"]:
                            thumbnail = original
                        else:
                            thumbnail = item["thumbnail"] or thumbnail
                    conn.execute("""UPDATE media SET original=?,thumbnail=?,
                        generation=?,remote_generation=?,kind=?,caption=COALESCE(NULLIF(caption,''),?) WHERE id=?""",
                                 (original, thumbnail, dump(generation), dump(remote_generation), kind,
                                  item["caption"], actual))
                else:
                    if conn.execute("SELECT 1 FROM media WHERE id=?", (actual,)).fetchone():
                        actual = uuid.uuid4().hex
                    media.insert(conn, key, actual, source, **item)
                    file_count += int(not item["details"].get("awaiting_original"))
                if media_id == cover and (not item["hidden"] or item["details"].get("awaiting_original")):
                    conn.execute("UPDATE loras SET cover=COALESCE(cover,?) WHERE id=?", (actual, key))
        for preset in data["presets"]:
            stack = parse_stack(preset["stack"])
            name = preset["name"]
            if not isinstance(name, str) or not name.strip() or len(name) > 120:
                raise ValueError("Invalid preset name in backup.")
            for row in stack["rows"]:
                row["id"] = ids.get(row["id"], row["id"])
            conn.execute("INSERT OR IGNORE INTO presets VALUES (?,?)", (name, dump(stack)))
    result = {"loras": len(models), "media": file_count}
    if recovery:
        result["damaged"] = len(recovery)
    if missing_local:
        result["missing_local"] = missing_local
    return result


def restore(catalog, media, source, zipped):
    try:
        if not zipped:
            with open(source, "rb") as stream:
                return restore_data(catalog, media, stream.read(MANIFEST_LIMIT + 1))
        with ZipFile(source) as archive:
            if len(archive.infolist()) > MEMBER_LIMIT or len(archive.namelist()) != len(set(archive.namelist())):
                raise ValueError("Duplicate or too many ZIP members.")
            if sum(member.file_size for member in archive.infolist()) > PACK_LIMIT:
                raise ValueError("Uncompressed backup exceeds 32 GiB.")
            with archive.open("catalog.json") as stream:
                raw = stream.read(MANIFEST_LIMIT + 1)
            return restore_data(catalog, media, raw, archive)
    except (BadZipFile, KeyError, TypeError, AttributeError, UnicodeError, RecursionError, RuntimeError) as error:
        raise ValueError("Invalid or damaged SML Lora Studio backup.") from error
