"""Routes ComfyUI sous /sml-lora. Les lectures ne déclenchent aucun accès réseau."""

import asyncio
import logging
import sqlite3
import tempfile
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from aiohttp import web

from . import backup
from .generation import image_candidates, import_json, LIMIT
from .civitai import Civitai, RemoteError, association
from .media import MAX_IMAGE, MEDIA_CONTENT_TYPES, Media

logger = logging.getLogger(__name__)


@dataclass
class Job:
    key: str
    method: str = "auto"
    options: tuple = ()
    state: str = "running"
    message: str = "Starting…"
    warnings: list = field(default_factory=list)
    cancelled: threading.Event = field(default_factory=threading.Event)
    task: asyncio.Task = None

    def check(self):
        if self.cancelled.is_set():
            raise asyncio.CancelledError

    def info(self):
        return {"method": self.method, "state": self.state, "message": self.message, "warnings": self.warnings}

    async def write(self, callback, *args, **kwargs):
        # to_thread keeps running after Task.cancel(). Hold the card reservation
        # until the worker has checked cancellation and left its transaction.
        self.check()
        worker = asyncio.create_task(asyncio.to_thread(callback, *args, **kwargs, check_cancel=self.check))
        try:
            return await asyncio.shield(worker)
        except asyncio.CancelledError:
            self.cancelled.set()
            await asyncio.gather(worker, return_exceptions=True)
            raise


def register(routes, catalog):
    media = Media(catalog)
    civitai = Civitai(catalog, media)
    jobs = {}
    active = {}
    network = asyncio.Semaphore(3)
    policy_lock = asyncio.Lock()
    policy_revision = 0
    automatic = {"running": False, "revision": 0, "checked": 0, "total": 0}
    auto_task = None
    metadata = {"running": False}
    metadata_task = None
    retry_after = 0

    def route(method, path):
        def wrapper(handler):
            async def handle(request):
                nonlocal policy_revision
                try:
                    origin = request.headers.get("Origin")
                    if (request.headers.get("Sec-Fetch-Site") == "cross-site" or
                            (origin and urlsplit(origin).netloc.lower() != request.host.lower())):
                        return web.json_response({"error": "Cross-origin request denied."}, status=403)
                    if method != "GET" and request.headers.get("X-SML-Studio") != "1":
                        return web.json_response({"error": "X-SML-Studio header required."}, status=403)
                    if path.startswith("/backup/") and await asyncio.to_thread(catalog.safe_mode):
                        raise ValueError("Full backups are locked while SFW mode is active.")
                    revision = policy_revision
                    response = await handler(request)
                    if isinstance(response, dict) and response.get("hidden_by_sfw"):
                        # Do not let an older read return a newly hidden card or example.
                        policy_revision += 1
                    if (revision != policy_revision and (method == "GET" or path in ("/scan", "/presets")) and
                            not (isinstance(response, web.StreamResponse) and response.prepared)):
                        raise ValueError("Visibility changed. Retry this request.")
                    if isinstance(response, web.StreamResponse):
                        return response
                    return web.json_response(response, headers={"Cache-Control": "no-store"})
                except KeyError as error:
                    return web.json_response({"error": error.args[0]}, status=404)
                except ValueError as error:
                    return web.json_response({"error": str(error)}, status=400)
                except sqlite3.Error:
                    logger.exception("Catalog operation failed")
                    return web.json_response({"error": "Could not access the catalog. Check disk space and permissions, then retry."}, status=500)
                except OSError:
                    logger.exception("Storage operation failed")
                    return web.json_response({"error": "Could not access local storage."}, status=500)
            routes.route(method, "/sml-lora" + path)(handle)
            return handle
        return wrapper

    @route("GET", "/policy")
    async def preferences(request):
        return await asyncio.to_thread(catalog.visibility_status)

    def visibility_changed():
        nonlocal policy_revision
        policy_revision += 1
        if auto_task and not auto_task.done():
            auto_task.cancel()
        stop_metadata()
        for job in jobs.values():
            if job.state == "running" and not job.cancelled.is_set():
                job.cancelled.set()
                job.task.cancel()

    @route("POST", "/policy")
    async def set_preferences(request):
        value = (await object_body(request)).get("sfw")
        async with policy_lock:
            if type(value) is bool and value == await asyncio.to_thread(catalog.safe_mode):
                return {"sfw": value}
            result = await asyncio.to_thread(catalog.set_safe_mode, value)
            visibility_changed()
            return result

    @route("POST", "/policy/categories")
    async def set_hidden_categories(request):
        data = await object_body(request)
        async with policy_lock:
            result = await asyncio.to_thread(catalog.set_hidden_categories, data.get("hidden_categories"),
                                             startup=data.get("sfw_startup"), merge=data.get("merge", False))
            if result["changed"] and result["sfw"]:
                visibility_changed()
            return result

    @route("POST", "/policy/startup")
    async def set_startup(request):
        value = (await object_body(request)).get("sfw_startup")
        return await asyncio.to_thread(catalog.set_safe_startup, value)

    @route("POST", "/policy/recheck")
    async def recheck(request):
        if not await asyncio.to_thread(catalog.safe_mode):
            raise ValueError("Enable SFW first.")
        keys = await asyncio.to_thread(catalog.recheckable)
        counts = {"remaining": len(keys), "classified": 0, "unavailable": 0}
        async with network:
            for key in keys[:20]:
                try:
                    if await civitai.reclassify(key):
                        counts["classified"] += 1
                except RemoteError as error:
                    counts["unavailable"] += 1
                    if error.status in (401, 403, 429):
                        break
        counts["remaining"] -= counts["classified"]
        return counts

    async def listing(request, rescan=False):
        status = {}
        rows = await asyncio.to_thread(catalog.cards, request.query.get("view"), rescan=rescan, diagnostics=status)
        return web.json_response(rows, headers={"Cache-Control": "no-store",
            "X-SML-Damaged": str(status["damaged"]), "X-SML-SFW": str(int(status["sfw"]))})

    @route("GET", "/catalog")
    async def cards(request):
        return await listing(request)

    @route("GET", "/categories")
    async def categories(request):
        return await asyncio.to_thread(catalog.categories)

    @route("POST", "/categories")
    async def create_category(request):
        data = await object_body(request)
        return await asyncio.to_thread(catalog.create_category, data.get("category"))

    @route("DELETE", "/categories")
    async def delete_category(request):
        data = await object_body(request)
        return await asyncio.to_thread(catalog.delete_category, data.get("category"))

    @route("POST", "/categories/assign")
    async def assign_category(request):
        data = await object_body(request)
        if "categories" in data:
            return await asyncio.to_thread(catalog.change_categories, data.get("ids"), data["categories"], data.get("remove", []))
        return await asyncio.to_thread(catalog.assign_category, data.get("ids"), data.get("category"))

    @route("POST", "/scan")
    async def scan(request):
        return await listing(request, rescan=True)

    @route("GET", "/lookup")
    async def lookup(request):
        return await asyncio.to_thread(catalog.get_by_path, request.query.get("file"))

    @route("GET", "/cards/{key}")
    async def get(request):
        await asyncio.to_thread(catalog.scan)
        return await asyncio.to_thread(catalog.get, request.match_info["key"])

    @route("PATCH", "/cards/{key}")
    async def edit(request):
        return await asyncio.to_thread(catalog.edit, request.match_info["key"], await request.json())

    @route("PATCH", "/cards/{key}/categories")
    async def edit_categories(request):
        key = request.match_info["key"]
        data = await object_body(request)
        result = await asyncio.to_thread(catalog.change_categories, [key], data.get("add"), data.get("remove"))
        if result.get("hidden_by_sfw"):
            return result
        return await asyncio.to_thread(catalog.get, key)

    @route("POST", "/cards/{key}/relink")
    async def relink(request):
        data = await object_body(request)
        return await asyncio.to_thread(catalog.relink, request.match_info["key"], data.get("file"))

    @route("GET", "/cards/{key}/media")
    async def gallery(request):
        offset = max(0, min(2**31, int(request.query.get("offset", 0))))
        limit = max(1, min(100, int(request.query.get("limit", 40))))
        return await asyncio.to_thread(media.page, request.match_info["key"], offset, limit)

    @route("POST", "/cards/{key}/media")
    async def add(request):
        content = bytearray()
        async for block in request.content.iter_chunked(128 * 1024):
            content.extend(block)
            if len(content) > MAX_IMAGE:
                raise ValueError("Images must be 48 MiB or smaller.")
        mid = await asyncio.to_thread(media.add, request.match_info["key"], bytes(content), request.query.get("replace"))
        return {"id": mid}

    @route("PATCH", "/cards/{key}/media/{mid}")
    async def change(request):
        data = await object_body(request)
        await asyncio.to_thread(media.change, request.match_info["key"], request.match_info["mid"],
                                action=data.get("action"), value=data.get("value"))
        return {"ok": True}

    @route("GET", "/cards/{key}/media/{mid}/generation")
    async def generation(request):
        return await asyncio.to_thread(media.generation, request.match_info["key"], request.match_info["mid"])

    @route("GET", "/cards/{key}/media/{mid}/sources")
    async def sources(request):
        return await asyncio.to_thread(media.generation_sources, request.match_info["key"], request.match_info["mid"])

    @route("POST", "/cards/{key}/media/{mid}/inspect")
    async def inspect(request):
        key, mid = request.match_info["key"], request.match_info["mid"]
        await asyncio.to_thread(media.read, key, mid)
        image = request.query.get("image") == "1"
        raw = bytearray()
        async for part in request.content.iter_chunked(65536):
            raw.extend(part)
            if len(raw) > (MAX_IMAGE if image else LIMIT):
                raise ValueError("Images must be 48 MiB or smaller." if image else "JSON must be 1 MiB or smaller.")
        variants = await asyncio.to_thread(image_candidates if image else import_json, bytes(raw))
        if not variants:
            raise ValueError("No supported generation metadata found in this image.")
        return {"candidates": variants}

    @route("GET", "/civitai/metadata")
    async def metadata_keys(request):
        return {"keys": await asyncio.to_thread(civitai.metadata_keys)}

    async def enrich_card(key):
        async with network:
            if key in active:
                raise ValueError("This card is already syncing.")
            active[key] = "metadata"
            try:
                return await civitai.enrich(key, job=Job(key, "metadata"))
            finally:
                active.pop(key, None)

    @route("POST", "/cards/{key}/metadata")
    async def enrich(request):
        try:
            return await enrich_card(request.match_info["key"])
        except RemoteError as error:
            if error.status in (401, 403, 429):
                return web.json_response({"error": str(error)}, status=error.status)
            raise

    async def import_examples():
        nonlocal policy_revision
        try:
            keys = await asyncio.to_thread(civitai.metadata_keys)
            metadata["total"] = len(keys)
            for key in keys:
                if metadata["checked"]:
                    await asyncio.sleep(.35)
                try:
                    result = await enrich_card(key)
                    metadata["updated"] += result["updated"]
                    if result.get("hidden_by_sfw"):
                        policy_revision += 1
                        metadata["restricted"] += 1
                except (KeyError, ValueError, TimeoutError) as error:
                    metadata["skipped"] += 1
                    if isinstance(error, RemoteError) and error.status in (401, 403, 429):
                        metadata["error"] = str(error)
                metadata["checked"] += 1
                if metadata.get("error"):
                    break
        except Exception:
            logger.exception("Example metadata import failed")
            metadata["error"] = "Could not finish importing metadata. Check the ComfyUI log."

    def finish_metadata(task):
        # Also runs if cancelled before the coroutine starts.
        if task is metadata_task:
            metadata.update(running=False, stopped=task.cancelled(), stopping=False)

    def stop_metadata():
        if metadata_task and not metadata_task.done() and not metadata["stopping"]:
            metadata["stopping"] = True
            metadata_task.cancel()

    @route("POST", "/civitai/metadata/import")
    async def start_metadata(request):
        nonlocal metadata_task
        # A retry, another tab or a reopened panel can join the same import.
        async with policy_lock:
            if not metadata["running"]:
                metadata.clear()
                metadata.update(running=True, stopping=False, total=0, checked=0, updated=0, skipped=0, restricted=0)
                metadata_task = asyncio.create_task(import_examples())
                metadata_task.add_done_callback(finish_metadata)
            return metadata.copy()

    @route("GET", "/civitai/metadata/import")
    async def metadata_status(request):
        return metadata.copy()

    @route("DELETE", "/civitai/metadata/import")
    async def cancel_metadata(request):
        stop_metadata()
        return metadata.copy()

    @route("POST", "/cards/{key}/media/{mid}/recover")
    async def recover(request):
        key, mid = request.match_info["key"], request.match_info["mid"]
        data = await object_body(request)
        async with network:
            return await civitai.recover(key, mid, data.get("link"), data.get("retry") is True)

    @route("GET", "/images/{mid}/{variant:original|thumbnail}")
    async def image(request):
        path = await asyncio.to_thread(media.file, request.match_info["mid"], request.match_info["variant"])
        return web.FileResponse(path, headers={"Cache-Control": "private, no-store",
                                               "Content-Type": MEDIA_CONTENT_TYPES[path.suffix],
                                               "Content-Security-Policy": "default-src 'none'; sandbox",
                                               "X-Content-Type-Options": "nosniff"})

    @route("POST", "/cards/{key}/media/{mid}/download")
    async def download(request):
        key, mid = request.match_info["key"], request.match_info["mid"]
        row = await asyncio.to_thread(media.read, key, mid)
        if row["source"] == "civitai":
            async with network, civitai.session() as session:
                await civitai.download(session, key, row, thumbnail_only=False)
        return {"ok": True}

    @route("GET", "/presets")
    async def presets(request):
        return await asyncio.to_thread(catalog.presets, request.query.get("name"),
                                       names_only=request.query.get("view") == "names")

    @route("POST", "/presets")
    async def save_preset(request):
        data = await object_body(request)
        return await asyncio.to_thread(catalog.save_preset, data.get("name"), data.get("stack"),
                                       acknowledge=request.query.get("view") == "ack")

    @route("DELETE", "/presets")
    async def remove_preset(request):
        await asyncio.to_thread(catalog.delete_preset, request.query.get("name"))
        return {"ok": True}

    async def find_matches(first):
        nonlocal retry_after
        try:
            candidates = await asyncio.to_thread(catalog.unmatched_files)
            if first:
                candidates.sort(key=lambda item: item[0] != first)
            automatic["total"] = len(candidates)
            for key, fingerprint in candidates:
                if key in active:
                    continue
                active[key] = "auto"
                try:
                    card = await asyncio.to_thread(catalog.get, key)
                    if not card["present"] or card["user_overrides"].get("origin") == "Privé":
                        continue
                    job = Job(key)
                    try:
                        async with network:
                            if await civitai.sync(job, key, "auto", None, False):
                                automatic["revision"] += 1
                    except asyncio.CancelledError:
                        # Cancelling the coroutine alone leaves the hashing thread reading the file.
                        job.cancelled.set()
                        raise
                except RemoteError as error:
                    if error.status == 404:
                        await asyncio.to_thread(catalog.mark_civitai_checked, key, fingerprint)
                    else:
                        retry_after = time.monotonic() + 300
                        break
                except (OSError, KeyError, ValueError):
                    # An index entry can disappear or change while a file is being read.
                    continue
                finally:
                    active.pop(key, None)
                    automatic["checked"] += 1
                await asyncio.sleep(0.35)
        except Exception:
            retry_after = time.monotonic() + 300
            logger.exception("Automatic Civitai lookup failed")
        finally:
            automatic["running"] = False

    @route("POST", "/civitai/auto")
    async def start_automatic(request):
        nonlocal auto_task
        if await asyncio.to_thread(catalog.safe_mode):
            return automatic
        data = await object_body(request)
        if (auto_task is None or auto_task.done()) and time.monotonic() >= retry_after:
            automatic.update(running=True, checked=0, total=0)
            auto_task = asyncio.create_task(find_matches(data.get("first")))
        return automatic.copy()

    @route("DELETE", "/civitai/auto")
    async def stop_automatic(request):
        if auto_task and not auto_task.done():
            auto_task.cancel()
            try:
                await auto_task
            except asyncio.CancelledError:
                automatic["running"] = False
        return automatic.copy()

    @route("GET", "/civitai/auto")
    async def automatic_progress(request):
        return automatic.copy()

    @route("POST", "/cards/{key}/civitai")
    async def start_job(request):
        key = request.match_info["key"]
        card = await asyncio.to_thread(catalog.get, key)
        overrides = card["user_overrides"]
        if overrides.get("origin") == "Privé" or overrides.get("offline"):
            raise ValueError("Remote access is disabled for this LoRA.")
        data = await object_body(request)
        action = data.get("method")
        if action not in ("url", "hash", "refresh", "offline"):
            raise ValueError("Unknown Civitai action.")
        value = data.get("value") if action == "url" else None
        extended = action != "offline" and data.get("extended") is True
        options = (association(value), ".red/" in value.lower(), extended) if action == "url" else (extended,)
        if key in active:
            running = jobs.get(active[key])
            if (running and running.method == action and running.options == options
                    and not running.cancelled.is_set()):
                return {"job": active[key]}
            method = running.method if running else "auto"
            return web.json_response({"error": f"Civitai {method} is running. Retry {action} once it finishes.",
                                      "active": method}, status=409, headers={"Cache-Control": "no-store"})
        for previous, old in list(jobs.items()):
            if len(jobs) < 64:
                break
            if old.state != "running":
                del jobs[previous]
        job = Job(key, method=action, options=options)
        job_id = uuid.uuid4().hex
        jobs[job_id] = job
        active[key] = job_id

        async def run():
            try:
                async with network:
                    if action == "offline":
                        await civitai.offline(job, key)
                    else:
                        await civitai.sync(job, key, action, value, extended)
                job.state = "partial" if job.warnings else "done"
            except asyncio.CancelledError:
                job.state = "cancelled"
                job.message = "Sync cancelled. Previously saved data is retained."
            except ValueError as error:
                job.state = "error"
                job.message = str(error)
            except Exception:
                logger.exception("Civitai sync failed")
                job.state = "error"
                job.message = "Civitai sync failed."

        def finished(task):
            # Also runs if cancelled before run() starts.
            if task.cancelled():
                job.state = "cancelled"
                job.message = "Sync cancelled. Previously saved data is retained."
            if active.get(key) == job_id:
                active.pop(key)

        job.task = asyncio.create_task(run())
        job.task.add_done_callback(finished)
        return {"job": job_id}

    @route("GET", "/jobs/{job}")
    async def get_job(request):
        return fetch_job(jobs, request).info()

    @route("DELETE", "/jobs/{job}")
    async def cancel_job(request):
        job = fetch_job(jobs, request)
        if job.state == "running":
            if not job.cancelled.is_set():
                job.cancelled.set()
                job.task.cancel()
            await asyncio.gather(asyncio.shield(job.task), return_exceptions=True)
        return job.info()

    @route("GET", "/backup/{kind:json|zip}")
    async def export(request):
        kind = request.match_info["kind"]
        revision = policy_revision
        headers = {"Content-Disposition": f'attachment; filename="seventh-moon-lora-studio.{kind}"',
                   "Cache-Control": "no-store"}
        if kind == "json":
            content = await asyncio.to_thread(backup.serialize, catalog, media)
            return web.Response(body=content, content_type="application/json", headers=headers)
        catalog.directory.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=catalog.directory) as directory:
            path = Path(directory) / "catalog.zip"
            await asyncio.to_thread(backup.serialize, catalog, media, path)
            if revision != policy_revision or await asyncio.to_thread(catalog.safe_mode):
                raise ValueError("Visibility changed. Retry this export.")
            view = web.StreamResponse(headers=headers | {"Content-Type": "application/zip",
                                                        "Content-Length": str(path.stat().st_size)})
            await view.prepare(request)
            with path.open("rb") as stream:
                while chunk := await asyncio.to_thread(stream.read, 512 * 1024):
                    if revision != policy_revision:
                        # Headers were sent. End the transfer as incomplete, never as a valid ZIP.
                        view.force_close()
                        break
                    await view.write(chunk)
            await view.write_eof()
            return view

    @route("POST", "/backup/{kind:json|zip}")
    async def import_backup(request):
        zipped = request.match_info["kind"] == "zip"
        limit = backup.PACK_LIMIT if zipped else backup.MANIFEST_LIMIT
        catalog.directory.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=catalog.directory) as directory:
            path = Path(directory) / "upload"
            size = 0
            with path.open("wb") as stream:
                async for chunk in request.content.iter_chunked(512 * 1024):
                    size += len(chunk)
                    if size > limit:
                        raise ValueError("Backup file is too large.")
                    await asyncio.to_thread(stream.write, chunk)
            return await asyncio.to_thread(backup.restore, catalog, media, path, zipped)


async def object_body(request):
    data = await request.json()
    if not isinstance(data, dict):
        raise ValueError("A JSON object is required.")
    return data


def fetch_job(jobs, request):
    job = jobs.get(request.match_info["job"])
    if job is None:
        raise KeyError("Job not found.")
    return job
