"""Civitai metadata and local gallery media cache."""

import asyncio
import time
from . import policy
import json
import os
import re
from html.parser import HTMLParser
from urllib.parse import parse_qs, unquote, urlencode, urljoin, urlsplit, urlunsplit
from uuid import uuid4

import aiohttp

from .catalog import GALLERY_LIMIT, dump, now, resolve, signature
from .media import MAX_IMAGE

API_HOST = "civitai.com"
BASE = f"https://{API_HOST}/api/v1/"
API_HOSTS = {API_HOST, "www.civitai.com"}
EDGE_HOSTS = {"image.civitai.com", "imagecache.civitai.com", "images.civitai.com"}
IMAGE_HOSTS = EDGE_HOSTS | {"blobs-b2.civitai.com", "image-b2.civitai.com"}
MAX_PREVIEW = 4 * 1024 * 1024
NUMBER = re.compile(r"[1-9][0-9]{0,14}\Z")
IMAGE_KEY = re.compile(r"[a-zA-Z0-9_-]+/[a-zA-Z0-9_-]+/")


class RemoteError(ValueError):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)

    def handle_starttag(self, tag, attrs):
        if tag in {"p", "br", "li", "div"}:
            self.parts.append("\n")


def text(value, maximum=65536):
    return value[:maximum] if isinstance(value, str) else ""


def number(value):
    value = str(value)
    return value if NUMBER.fullmatch(value) else None


def allowed(url, hosts):
    if not isinstance(url, str) or len(url) > 8192 or any(ord(char) < 32 or char == "\\" for char in url):
        raise RemoteError("Invalid Civitai URL.")
    try:
        parts = urlsplit(url)
        if (parts.scheme == "https" and parts.hostname in hosts and parts.username is None and
                parts.password is None and parts.port in (None, 443)):
            return parts
    except ValueError:
        pass
    raise RemoteError("URL outside supported Civitai domains.")


def association(value):
    if not isinstance(value, str):
        raise ValueError("Enter a Civitai URL or version ID.")
    value = value.strip()
    if number(value):
        return "model-versions/" + value
    parts = allowed(value, API_HOSTS | {"civitai.red", "www.civitai.red"})
    match = re.fullmatch(r"/models/([1-9][0-9]{0,14})(?:/[^/]+)?/?", parts.path)
    if match:
        raw = parse_qs(parts.query).get("modelVersionId", [None])[0]
        if raw is None:
            return f"models/{match[1]}"
        if number(raw):
            return f"model-versions/{raw}"
    match = re.fullmatch(r"/api/v1/model-versions/([1-9][0-9]{0,14})/?", parts.path)
    if match:
        return f"model-versions/{match[1]}"
    raise RemoteError("Enter a Civitai model or version URL.")


def image_key(url):
    parts = allowed(url, IMAGE_HOSTS)
    match = IMAGE_KEY.match(parts.path.lstrip("/")) if parts.hostname in EDGE_HOSTS else None
    return match[0] if match else urlunsplit((parts.scheme, parts.netloc, parts.path, "", ""))


def edge_variant(url, transform, extension=None):
    parts = allowed(url, IMAGE_HOSTS)
    path = parts.path.lstrip("/")
    match = IMAGE_KEY.match(path)
    if not match or parts.query or parts.hostname not in EDGE_HOSTS:
        return None
    name = path.rsplit("/", 1)[-1]
    if not name:
        return None
    if extension:
        name = name.rsplit(".", 1)[0] + extension
    return urlunsplit((parts.scheme, parts.netloc, f"/{match[0]}{transform}/{name}", "", ""))


def image_size(url, width=None):
    transform = f"width={width}" if width else "original=true"
    return edge_variant(url, transform) or url


def merge_generation(saved, incoming):
    result = saved | incoming
    if "settings" in saved and "settings" in incoming:
        try:
            a, b = json.loads(saved["settings"]), json.loads(incoming["settings"])
            if isinstance(a, dict) and isinstance(b, dict):
                combined = json.dumps(a | b, ensure_ascii=False, indent=2)
                if len(combined) <= 262144:
                    result["settings"] = combined
        except ValueError:
            pass
    return result


def example_generation(item):
    meta = item.get("meta")
    if not isinstance(meta, dict):
        return {}
    aliases = {"prompt": ("prompt", "positivePrompt", "positive_prompt", "Prompt", "positive", "Positive prompt"),
               "negative_prompt": ("negativePrompt", "negative_prompt", "Negative prompt", "negative", "Negative Prompt")}
    result = {}
    for key, names in aliases.items():
        value = next((meta[name] for name in names if isinstance(meta.get(name), str) and meta[name].strip()), "")
        if value:
            result[key] = value[:65536]
    names = ("seed", "sampler", "steps", "cfgScale", "Model", "Size", "Clip skip", "Schedule type",
             "sampler_name", "scheduler", "cfg", "cfg_scale", "clipSkip", "width", "height", "model",
             "denoise", "denoisingStrength", "fps", "frameRate", "duration", "frames", "numFrames",
             "motionBucketId", "guidance", "aspectRatio", "modelVersionId")
    settings = {name: meta[name] for name in names if type(meta.get(name)) in (str, int, bool) or
                (type(meta.get(name)) is float and -1e20 <= meta[name] <= 1e20)}
    for field in ("resources", "civitaiResources", "additionalNetworks"):
        resources = meta.get(field, item.get(field))
        if isinstance(resources, list):
            settings[field] = [{k: v for k, v in resource.items() if k in (
                "name", "id", "modelVersionId", "type", "weight", "strength", "hash", "modelName")
                and type(v) in (str, int, float, bool) and len(str(v)) <= 500}
                for resource in resources[:64] if isinstance(resource, dict)]
    if settings:
        encoded = json.dumps(settings, ensure_ascii=False, indent=2, allow_nan=False)
        if len(encoded) <= 262144:
            result["settings"] = encoded
    return result


class Civitai:
    def __init__(self, catalog, media):
        self.catalog = catalog
        self.media = media
        self.lookups = {}

    def network_allowed(self, key):
        card = self.catalog.get(key)
        if card["user_overrides"].get("origin") == "Privé" or card["user_overrides"].get("offline"):
            raise RemoteError("Remote access is disabled for this LoRA.")
        if self.catalog.safe_mode() and not card["remote_metadata"].get("version_id"):
            raise RemoteError("Link and classify this version before using SFW remote tools.")
        return card

    async def reclassify(self, key):
        with self.catalog.connection() as conn:
            if not policy.enabled(conn):
                return False
            row = conn.execute("SELECT * FROM loras WHERE id=?", (key,)).fetchone()
            if not row:
                return False
            prior = json.loads(row["remote_metadata"])
            local = json.loads(row["user_overrides"])
        if local.get("offline") or local.get("origin") == "Privé" or not number(prior.get("version_id")):
            return False
        async with self.session() as session:
            version = await self.json(session, BASE + "model-versions/" + prior["version_id"])
            if number(version.get("id")) != prior["version_id"]:
                return False
            if number(prior.get("model_id")) and number(version.get("modelId")) not in (None, number(prior["model_id"])):
                return False
            model_id = number(version.get("modelId")) or number(prior.get("model_id"))
            model = await self.json(session, BASE + "models/" + model_id) if model_id else version.get("model")
            if model_id and number(model.get("id")) != model_id:
                return False
        ratings = {"model_rating": policy.level(model), "version_rating": policy.level(version)}
        if "unknown" in ratings.values() and "mature" not in ratings.values():
            return False
        with self.catalog.connection(write=True) as conn:
            if not policy.enabled(conn):
                return False
            latest = conn.execute("SELECT * FROM loras WHERE id=?", (key,)).fetchone()
            if not latest or latest["remote_metadata"] != row["remote_metadata"] or latest["user_overrides"] != row["user_overrides"]:
                return False
            conn.execute("UPDATE loras SET remote_metadata=?,updated=? WHERE id=?", (dump(prior | ratings), now(), key))
            for item in version.get("images") or []:
                if isinstance(item, dict) and number(item.get("id")) and policy.level(item) != "unknown":
                    for entry in conn.execute("SELECT id,details FROM media WHERE lora_id=? AND source='civitai' AND remote_id=?",
                                              (key, number(item["id"]))):
                        info = json.loads(entry["details"]) | {"rating": policy.level(item)}
                        conn.execute("UPDATE media SET details=? WHERE id=?", (dump(info), entry["id"]))
        return True

    async def recover(self, key, mid, link, retry):
        card = await asyncio.to_thread(self.network_allowed, key)
        row = await asyncio.to_thread(self.media.read, key, mid)
        if row["source"] != "civitai":
            raise RemoteError("Only a linked Civitai example supports remote lookup.")
        remote_id = number(row["remote_id"])
        if link and not isinstance(link, str):
            raise RemoteError("Provide a valid Civitai link.")
        if link:
            parsed = allowed(link.strip(), API_HOSTS)
            match = re.fullmatch(r"/images/([1-9][0-9]{0,14})/?", parsed.path)
            if not match or (remote_id and remote_id != match[1]):
                raise RemoteError("Use the matching Civitai image URL.")
            remote_id = match[1]
        if not remote_id:
            raise RemoteError("Paste the public Civitai image link to identify this example.")
        cached = json.loads(row["details"])
        if not retry and cached.get("checked", 0) > time.time() - 86400:
            return {"status": cached.get("state", "unavailable")}
        lock = self.lookups.setdefault(mid, asyncio.Lock())
        if lock.locked():
            raise RemoteError("Lookup already in progress.")
        async with lock:
            try:
                query = {"imageId": remote_id, "withMeta": "true", "limit": 1,
                         "browsingLevel": 3 if self.catalog.safe_mode() else 31}
                async with self.session() as session:
                    result = await self.json(session, BASE + "images?" + urlencode(query))
                matches = [item for item in result.get("items", []) if isinstance(item, dict) and number(item.get("id")) == remote_id]
                if not matches:
                    state = "No matching public image. Check access or retry later."
                    with self.catalog.connection(write=True) as conn:
                        latest = self.media.row(conn, key, mid)
                        if latest["url"] == row["url"] and latest["remote_id"] == row["remote_id"]:
                            updated = json.loads(latest["details"]) | {"state": state, "checked": time.time()}
                            conn.execute("UPDATE media SET details=? WHERE id=?", (dump(updated), mid))
                    return {"status": state}
                if len(matches) != 1:
                    raise RemoteError("Several matches returned. No changes were saved.")
                item = matches[0]
                if not row["remote_id"] and image_key(item.get("url")) != image_key(row["url"]):
                    raise RemoteError("The link points to a different media file.")
                if self.catalog.safe_mode() and policy.level(item) != "safe":
                    with self.catalog.connection(write=True) as conn:
                        latest = self.media.row(conn, key, mid)
                        if latest["url"] == row["url"] and latest["remote_id"] == row["remote_id"]:
                            updated = json.loads(latest["details"]) | {"rating": policy.level(item)}
                            conn.execute("UPDATE media SET details=? WHERE id=?", (dump(updated), mid))
                    raise RemoteError("The media is unavailable in SFW mode.")
                with self.catalog.connection(write=True) as conn:
                    current = self.media.row(conn, key, mid)
                    latest = self.catalog.row(conn, key)
                    local = json.loads(latest["user_overrides"])
                    if local.get("offline") or local.get("origin") == "Privé":
                        raise RemoteError("Lookup has been disabled.")
                    if current["url"] != row["url"] or current["remote_id"] != row["remote_id"]:
                        raise RemoteError("The example changed during lookup.")
                    if current["kind"] != item.get("type", current["kind"]):
                        raise RemoteError("The media type does not match.")
                    version = card["remote_metadata"].get("version_id")
                    if current["scope"] == "version" and version and item.get("modelVersionIds") and (
                            version not in map(number, item["modelVersionIds"])):
                        raise RemoteError("The media belongs to another model version.")
                    fields = example_generation(item)
                    data = merge_generation(json.loads(current["remote_generation"]), fields)
                    state = "Saved Civitai metadata" if fields else "No public generation settings"
                    details = json.loads(current["details"]) | {"provenance": "Civitai image", "checked": time.time(),
                             "date": text(item.get("createdAt"), 100), "state": state, "rating": policy.level(item)}
                    conn.execute("UPDATE media SET remote_id=?,remote_generation=?,details=? WHERE id=?",
                                 (remote_id, dump(data), dump(details), mid))
                return {"status": state}
            except RemoteError as error:
                if error.status in (403, 404, 429):
                    state = {403: "Access denied", 404: "No public example found", 429: "Rate limited. Retry later."}[error.status]
                    with self.catalog.connection(write=True) as conn:
                        latest = self.media.row(conn, key, mid)
                        if latest["url"] == row["url"] and latest["remote_id"] == row["remote_id"]:
                            info = json.loads(latest["details"]) | {"state": state, "checked": time.time()}
                            conn.execute("UPDATE media SET details=? WHERE id=?", (dump(info), mid))
                raise
            finally:
                self.lookups.pop(mid, None)

    async def request(self, session, url, *, api=False, maximum=MAX_IMAGE):
        hosts = API_HOSTS if api else IMAGE_HOSTS
        token = os.environ.get("SML_CIVITAI_API_TOKEN") if api else None
        for _ in range(5):
            parts = allowed(url, hosts)
            if api and parts.path.rstrip("/").endswith("/images") and await asyncio.to_thread(self.catalog.safe_mode):
                url = urlunsplit(parts._replace(query=urlencode(parse_qs(parts.query) | {"browsingLevel": ["3"]}, doseq=True)))
            if api:
                path = unquote(parts.path)
                if (not parts.path.startswith("/api/v1/") or "\\" in path or
                        any(segment in (".", "..") for segment in path.split("/"))):
                    raise RemoteError("Invalid Civitai API page.")
            headers = {"Authorization": f"Bearer {token}"} if token and parts.hostname == API_HOST else {}
            for retry in range(3):
                try:
                    async with session.get(url, headers=headers, allow_redirects=False) as response:
                        status = response.status
                        if status in (301, 302, 303, 307, 308) and response.headers.get("Location"):
                            url = urljoin(url, response.headers["Location"])
                            break
                        if status in (429, 502, 503, 504) and retry < 2:
                            raw = response.headers.get("Retry-After", "")
                            delay = int(raw) if raw.isascii() and raw.isdigit() and len(raw) < 6 else 2 ** retry
                            if delay > 60:
                                raise RemoteError(f"Civitai asked to retry in {delay} seconds.", status)
                            await asyncio.sleep(max(1, delay))
                            continue
                        if status != 200:
                            message = {401: "token required or invalid", 403: "access denied",
                                       404: "not found", 429: "rate limit reached"}
                            raise RemoteError(f"Civitai ({status}) · {message.get(status, 'service unavailable')}.", status)
                        content = bytearray()
                        async for chunk in response.content.iter_chunked(128 * 1024):
                            content.extend(chunk)
                            if len(content) > maximum:
                                raise RemoteError("The Civitai response exceeds the size limit.")
                        return bytes(content)
                except (aiohttp.ClientError, TimeoutError) as error:
                    if retry == 2:
                        raise RemoteError("Civitai is unavailable or the request timed out.") from error
                    await asyncio.sleep(2 ** retry)
        raise RemoteError("Too many Civitai redirects.")

    async def json(self, session, url):
        try:
            data = json.loads(await self.request(session, url, api=True, maximum=16 * 1024 * 1024))
        except (UnicodeError, json.JSONDecodeError) as error:
            raise RemoteError("Invalid JSON response from Civitai.") from error
        if not isinstance(data, dict) or not data:
            raise RemoteError("Empty response from Civitai.")
        return data

    def record(self, key, remote, entries, author, scope, default_kind="image", *, check_cancel=None, digest=None):
        with self.catalog.connection(write=True) as conn:
            if check_cancel:
                check_cancel()
            card = self.catalog.row(conn, key)
            if digest:
                path = resolve(self.catalog.folders, card["path"])
                if (not path or not card["present"] or card["sha256"] != digest or
                        signature(path.stat())[1] != card["fingerprint"]):
                    raise RemoteError("LoRA changed during lookup. Rescan files and retry.")
            metadata = remote if remote is not None else json.loads(card["remote_metadata"])
            safe = policy.enabled(conn)
            if remote is not None and json.loads(card["remote_metadata"]).get("red"):
                remote["red"] = True
            if safe and policy.classification(metadata, json.loads(card["user_overrides"])) != "allowed":
                if remote is not None:
                    previous = json.loads(card["remote_metadata"])
                    if previous.get("version_id") and previous.get("version_id") == remote.get("version_id"):
                        previous.update({field: remote.get(field) for field in ("version_rating", "model_rating", "red")})
                        conn.execute("UPDATE loras SET remote_metadata=?,updated=? WHERE id=?", (dump(previous), now(), key))
                return 0
            overrides = json.loads(card["user_overrides"])
            if overrides.get("origin") == "Privé" or overrides.get("offline"):
                raise RemoteError("Remote access is disabled for this LoRA.")
            if remote is not None:
                conn.execute("UPDATE loras SET remote_metadata=?,updated=? WHERE id=?", (dump(remote), now(), key))
            rows = conn.execute("SELECT id,remote_id,url,scope,remote_generation,kind,hidden,details FROM media WHERE lora_id=? AND source='civitai'",
                                (key,)).fetchall()
            room, video_room = self.media.slots(conn, key, card["cover"])
            by_id = {row["remote_id"]: dict(row) for row in rows if row["remote_id"]}
            by_url = {}
            for row in rows:
                try:
                    by_url[image_key(row["url"])] = dict(row)
                except RemoteError:
                    continue
            added = []
            for item in entries:
                if not isinstance(item, dict) or item.get("type") not in (None, "image", "video"):
                    continue
                url = item.get("url")
                try:
                    normalized = image_key(url)
                except RemoteError:
                    continue
                suffix = urlsplit(url).path.lower()
                kind = item.get("type") or default_kind
                if suffix.endswith((".mp4", ".webm", ".mov", ".m4v")):
                    kind = "video"
                remote_id = number(item.get("id"))
                attribution = text(item.get("username"), 500) or author
                generation = example_generation(item)
                versions = item.get("modelVersionIds") or []
                if scope == "version" and versions and metadata.get("version_id") and (
                        not isinstance(versions, list) or metadata["version_id"] not in map(number, versions)):
                    continue
                rating = policy.level(item)
                exact = by_id.get(remote_id)
                alternate = by_url.get(normalized)
                if exact and alternate and exact["id"] != alternate["id"]:
                    continue
                existing = exact or alternate
                if existing and remote_id and existing.get("remote_id") and existing["remote_id"] != remote_id:
                    continue
                details = json.loads(existing.get("details", "{}")) if existing else {}
                if safe and (rating != "safe" or details.get("sensitive") or details.get("red")):
                    if existing and rating != "safe":
                        # Revoke even an already cached example if its current level changed.
                        conn.execute("UPDATE media SET details=? WHERE id=?",
                                     (dump(details | {"rating": rating}), existing["id"]))
                    continue
                if rating != "unknown" or "rating" not in details:
                    details["rating"] = rating
                if scope == "version" and metadata.get("version_id"):
                    if details.get("version") and details["version"] != metadata["version_id"]:
                        continue
                    details["version"] = metadata["version_id"]
                if generation or not details.get("provenance"):
                    details["provenance"] = "Civitai " + scope
                if scope == "extended" and metadata.get("model_id") and item.get("modelId") and (
                        number(item["modelId"]) != metadata["model_id"]):
                    continue
                if text(item.get("createdAt")):
                    details["date"] = text(item["createdAt"], 100)
                poster = item.get("thumbnailUrl") or item.get("thumbnail")
                if isinstance(poster, str):
                    try:
                        allowed(poster, IMAGE_HOSTS)
                        details["poster"] = poster
                    except RemoteError:
                        pass
                if existing:
                    kind = "video" if existing["kind"] == "video" else kind
                    actual_scope = "version" if "version" in (scope, existing["scope"]) else scope
                    saved = dump(merge_generation(json.loads(existing["remote_generation"]), generation))
                    conn.execute("""UPDATE media SET remote_id=COALESCE(?,remote_id),scope=?,attribution=?,url=?,
                        remote_generation=?,original=CASE WHEN kind=? THEN original END,kind=? WHERE id=?""",
                                 (remote_id, actual_scope, attribution, url, saved, kind, kind, existing["id"]))
                    if kind != existing["kind"] and not existing["hidden"]:
                        video_room = max(0, video_room - 1)
                    existing.update(url=url, scope=actual_scope, remote_generation=saved, kind=kind)
                else:
                    if (kind == "video" and not video_room) or (kind == "image" and not room):
                        continue
                    room = max(0, room - 1)
                    if kind == "video":
                        video_room = max(0, video_room - 1)
                    media_id = uuid4().hex
                    self.media.insert(conn, key, media_id, "civitai", url=url, remote_id=remote_id,
                                      attribution=attribution, scope=scope, remote_generation=generation, kind=kind)
                    existing = {"id": media_id, "url": url, "scope": scope, "kind": kind, "hidden": 0,
                                "remote_generation": dump(generation)}
                    added.append(media_id)
                existing.update(details=dump(details), remote_id=remote_id or existing.get("remote_id"))
                conn.execute("UPDATE media SET details=? WHERE id=?", (existing["details"], existing["id"]))
                if remote_id:
                    by_id[remote_id] = existing
                by_url[normalized] = existing
            if check_cancel:
                check_cancel()
        return len(added)

    @staticmethod
    def session():
        return aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=35, connect=10),
                                     cookie_jar=aiohttp.DummyCookieJar(), trust_env=False)

    async def download(self, session, key, row, thumbnail_only, job=None):
        await asyncio.to_thread(self.network_allowed, key)
        row = await asyncio.to_thread(self.media.read, key, row["id"])
        url = row["url"]
        if not thumbnail_only and row["original"] and self.media.path(row["original"]).is_file():
            return
        kind = row["kind"]
        if kind == "video":
            if thumbnail_only:
                poster = edge_variant(url, "anim=false,transcode=true,width=320,optimized=true", ".jpeg")
                candidates = tuple(dict.fromkeys(candidate for candidate in (
                    json.loads(row["details"]).get("poster"), poster) if candidate))
            else:
                stream = edge_variant(url, "transcode=true,width=800,optimized=true", ".mp4")
                candidates = (stream, url) if stream and stream != url else (url,)
        else:
            sized = image_size(url, 360 if thumbnail_only else None)
            candidates = (sized,) if thumbnail_only or sized == url else (sized, url)
            if thumbnail_only:
                still = edge_variant(url, "anim=false,width=360,optimized=true", ".jpeg")
                if still:
                    candidates = (still, sized)
        for candidate in candidates:
            try:
                if candidate != candidates[0]:
                    await asyncio.to_thread(self.network_allowed, key)
                    current = await asyncio.to_thread(self.media.read, key, row["id"])
                    if current["url"] != url or current["kind"] != kind:
                        raise RemoteError("The media changed during download.")
                content = await self.request(session, candidate, maximum=MAX_PREVIEW if thumbnail_only else MAX_IMAGE)
                write = job.write if job else asyncio.to_thread
                await write(self.media.cache_remote, key, row["id"], url, content, thumbnail_only, kind)
                return
            except ValueError:
                if candidate == candidates[-1]:
                    raise

    async def sync(self, job, key, method, value, extended):
        card = await asyncio.to_thread(self.catalog.get, key)
        prior = card["remote_metadata"]
        if card["user_overrides"].get("origin") == "Privé" or card["user_overrides"].get("offline"):
            if method == "auto":
                return False
            raise RemoteError("Disable Private or offline mode before linking this card.")
        safe = self.catalog.safe_mode()
        if safe and (method in ("auto", "hash") or ".red/" in str(value).lower()):
            raise RemoteError("Lookup is unavailable in SFW mode.")
        sha = None
        if method in ("hash", "auto"):
            job.message = "Calculating SHA-256…"
            if method == "hash":
                await asyncio.to_thread(self.catalog.scan, True)
            sha = await asyncio.to_thread(self.catalog.hash, key, job.check)
            current = await asyncio.to_thread(self.network_allowed, key)
            if self.catalog.safe_mode() or (method == "auto" and current["remote_metadata"].get("version_id")):
                return False
            endpoint = "model-versions/by-hash/" + sha
        elif method == "refresh" and number(prior.get("version_id")):
            endpoint = "model-versions/" + number(prior["version_id"])
            extended = extended or prior.get("extended") is True
        elif method == "url":
            endpoint = association(value)
        else:
            raise RemoteError("Link a Civitai version first.")
        job.check()
        job.message = "Fetching the Civitai version…"
        async with self.session() as session:
            version = await self.json(session, BASE + endpoint)
            model = {}
            if endpoint.startswith("models/"):
                model = version
                versions = model.get("modelVersions") or []
                first = versions[0] if versions else {}
                if not number(first.get("id")):
                    raise RemoteError("No accessible Civitai version for this model.")
                version = await self.json(session, BASE + "model-versions/" + number(first["id"]))
                if number(version.get("id")) != number(first["id"]):
                    raise RemoteError("Civitai version identity mismatch.")
            version_id = number(version.get("id"))
            model_id = number(version.get("modelId")) or number(model.get("id"))
            if not version_id:
                raise RemoteError("The Civitai response has no version ID.")
            if endpoint.startswith("model-versions/") and number(endpoint.split("/")[-1]) and endpoint.split("/")[-1] != version_id:
                raise RemoteError("Civitai version identity mismatch.")
            if number(model.get("id")) and model_id != number(model.get("id")):
                raise RemoteError("Civitai model identity mismatch.")
            model_summary = version.get("model") or {}
            if model_id and not model:
                try:
                    model = await self.json(session, BASE + "models/" + model_id)
                except RemoteError as error:
                    job.warnings.append(str(error))
            author = text((model.get("creator") or {}).get("username"), 500) or text(model_summary.get("creatorName"), 500)
            description = PlainText()
            description.feed(text(version.get("description") or model.get("description")))
            base = text(version.get("baseModel"), 500)
            remote = {"origin": "Civitai", "name": text(model.get("name") or model_summary.get("name")),
                      "version": text(version.get("name")), "author": author,
                      "description": "".join(description.parts).strip(),
                      "tags": [text(v, 4096) for v in (model.get("tags") or []) if isinstance(v, str)],
                      "triggers": [text(v, 4096) for v in (version.get("trainedWords") or []) if isinstance(v, str)],
                      "base_model": base, "version_id": version_id, "model_id": model_id, "extended": extended,
                      "url": f"https://civitai.com/models/{model_id}?modelVersionId={version_id}" if model_id
                      else BASE + f"model-versions/{version_id}", "synced_at": now()}
            remote.update(red=bool(prior.get("red") or ".red/" in str(value).lower()),
                          model_rating=policy.level(model or model_summary), version_rating=policy.level(version))
            if base.strip():
                remote["type"] = base.strip()
            strength = version.get("recommendedStrength")
            if type(strength) in (int, float) and -100 <= strength <= 100:
                remote["strength"] = strength
            count = await job.write(self.record, key, remote, version.get("images") or [], author, "version", digest=sha)
            if safe and policy.classification(remote, card["user_overrides"]) != "allowed":
                raise RemoteError("Unknown or restricted version. Check the ratings in Tools.")
            scopes = [("version", "modelVersionId", version_id)]
            if extended and model_id:
                scopes.append(("extended", "modelId", model_id))
            for scope, field, identifier in scopes:
                query = {field: identifier, "limit": GALLERY_LIMIT, "browsingLevel": 3 if safe else 31, "withMeta": "true"}
                url = BASE + "images?" + urlencode(query)
                seen = set()
                while len(seen) < 3:
                    room, video_room = await asyncio.to_thread(self.media.room, key)
                    if not room and not video_room:
                        break
                    if not room and "type" not in query:
                        query["type"] = "video"
                        url = BASE + "images?" + urlencode(query)
                    if not url or url in seen:
                        break
                    job.check()
                    seen.add(url)
                    job.message = f"Civitai gallery · {count} examples added"
                    try:
                        result = await self.json(session, url)
                    except RemoteError as error:
                        job.warnings.append(str(error))
                        break
                    count += await job.write(self.record, key, None, result.get("items") or [], author, scope,
                                                     query.get("type", "image"))
                    meta = result.get("metadata") or {}
                    if meta.get("nextCursor"):
                        url = BASE + "images?" + urlencode(query | {"cursor": meta["nextCursor"]})
                    elif isinstance(meta.get("nextPage"), str) and meta["nextPage"]:
                        url = urljoin(BASE, meta["nextPage"])
                    else:
                        url = None
                if url and url in seen and not job.warnings:
                    job.warnings.append("Civitai returned a duplicate page.")
            # A full gallery still needs its image metadata, independently of admission slots.
            if not (await asyncio.to_thread(self.media.room, key))[0]:
                with self.catalog.connection() as conn:
                    missing = conn.execute("""SELECT 1 FROM allowed_media WHERE lora_id=? AND source='civitai'
                        AND kind='image' AND remote_id IS NOT NULL AND hidden=0 AND remote_generation='{}' LIMIT 1""", (key,)).fetchone()
                if missing:
                    job.check()
                    try:
                        page = await self.json(session, BASE + "images?" + urlencode({
                            "modelVersionId": version_id, "limit": 100, "withMeta": "true",
                            "browsingLevel": 3 if safe else 31}))
                        await job.write(self.record, key, None, page.get("items", []), author, "version")
                    except RemoteError as error:
                        job.warnings.append(str(error))
            await self.cache_all(session, job, key, thumbnail_only=True)
            job.message = f"Sync complete · {count} new examples"
            return True

    def pending(self, key, variant):
        with self.catalog.connection() as conn:
            cover = self.catalog.row(conn, key)["cover"]
            rows = self.media.visible(conn, key, cover)
        return [dict(row) for row in rows if row["source"] == "civitai"
                and (not row[variant] or not self.media.path(row[variant]).is_file())]

    async def cache_all(self, session, job, key, thumbnail_only):
        rows = await asyncio.to_thread(self.pending, key, "thumbnail" if thumbnail_only else "original")
        failures = 0
        for index, row in enumerate(rows, 1):
            job.check()
            job.message = f"{'Previews' if thumbnail_only else 'Saving originals'} · {index} / {len(rows)}"
            try:
                await self.download(session, key, row, thumbnail_only, job=job)
            except ValueError:
                failures += 1
        if failures:
            job.warnings.append(f"{failures} media files unavailable or over the size limit.")

    async def offline(self, job, key):
        async with self.session() as session:
            await self.cache_all(session, job, key, thumbnail_only=False)
        job.message = "Offline download complete."
