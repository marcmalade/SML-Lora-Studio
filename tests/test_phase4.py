"""Fault injection, migration, file identity, visibility and concurrency regressions."""

import asyncio
import json
import os
import sqlite3
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from unittest.mock import patch
from zipfile import ZipFile

from aiohttp.test_utils import TestClient, TestServer

from backend import backup
from backend.api import Job
from backend.catalog import Catalog, DamagedCard, SCHEMA, dump
from backend.civitai import Civitai, RemoteError
from backend.loaders import create_nodes
from backend.media import MAX_IMAGE, Media
from test_phase3 import photo, remote
from test_studio import Storage, image
import test_studio as studio

HEADERS = {"X-SML-Studio": "1"}


class Robustness(Storage, unittest.TestCase):
    def setUp(self):
        self.setup_storage()

    def test_bad_card_preserved_in_both_backups_and_rejected_on_conflict(self):
        self.media.add(self.key, image(6))
        broken = '{"origin":"Privé","notes":"é'
        with self.catalog.connection(write=True) as db:
            db.execute("UPDATE loras SET user_overrides=?", (broken,))
        self.assertEqual(self.catalog.cards("stack"), [])
        self.assertEqual(self.catalog.unmatched_files(), [])
        with self.assertRaises(DamagedCard):
            self.catalog.edit(self.key, {"notes": "unsafe"})
        for zipped in (False, True):
            path = self.root / str(zipped)
            if zipped:
                backup.serialize(self.catalog, self.media, path)
            else:
                path.write_bytes(backup.serialize(self.catalog, self.media))
            other = Catalog(self.root / ("dest" + str(zipped)), self.folders)
            result = backup.restore(other, Media(other), path, zipped)
            self.assertEqual(result["damaged"], 1)
            with other.connection() as conn:
                self.assertEqual(conn.execute("SELECT user_overrides FROM loras").fetchone()[0], broken)
                self.assertEqual(conn.execute("SELECT COUNT(*) FROM media").fetchone()[0], 1)
            clean = Catalog(self.root / ("clean" + str(zipped)), self.folders)
            key = clean.cards()[0]["id"]
            clean.edit(key, {"notes": "keep"})
            with self.assertRaisesRegex(ValueError, "conflicts"):
                backup.restore(clean, Media(clean), path, zipped)
            self.assertEqual(clean.get(key)["data"]["notes"], "keep")

    def test_bad_legacy_row_does_not_prevent_migration(self):
        path = self.root / "legacy"
        path.mkdir()
        with closing(sqlite3.connect(path / "catalog.sqlite3")) as conn:
            conn.executescript(SCHEMA)
            conn.executemany("INSERT INTO loras(id,path,user_overrides,updated) VALUES(?,?,?,'')",
                             [("a"*32, "bad.pt", "[]"), ("b"*32, "good.pt", '{"category":"Vintage"}')])
            conn.commit()
        other = Catalog(path, self.folders)
        self.assertIn("Vintage", other.categories())
        self.assertEqual(len(other.cards()), 2)
        other.set_safe_mode(True)
        self.assertEqual(other.visibility_status()["unknown"], 1)
        self.assertNotIn("a"*32, other.recheckable())

    def test_rollback_invalid_batch_after_second_chunk(self):
        keys = [f"{i:032x}" for i in range(501)]
        with self.catalog.connection(write=True) as db:
            db.executemany("INSERT INTO loras(id,path,updated) VALUES(?,?,'')",
                           [(k, k+".pt") for k in keys])
        self.catalog.edit(keys[-1], {"categories": [str(i) for i in range(2000)]})
        with self.assertRaises(ValueError):
            self.catalog.assign_category(keys, "Extra")
        self.assertEqual(self.catalog.get(keys[0])["data"]["categories"], [])
        self.assertNotIn("Extra", self.catalog.categories())

    def test_racing_writers_and_readers_keep_snapshot_and_union(self):
        gate = threading.Barrier(6)
        def worker(n):
            other = Catalog(self.catalog.directory, self.folders)
            gate.wait(timeout=10)
            for i in range(12):
                if n < 4:
                    other.assign_category([self.key, self.key], f"{n}/{i}")
                else:
                    self.assertEqual(len(other.cards("stack")), 1)
        with ThreadPoolExecutor(6) as pool:
            list(pool.map(worker, range(6)))
        self.assertEqual(len(self.catalog.get(self.key)["data"]["categories"]), 48)

    def test_original_damaged_on_disk_aborts_zip_and_merge(self):
        mid = self.media.add(self.key, image(12))
        content = backup.serialize(self.catalog, self.media)
        path = self.media.file(mid, "original")
        path.write_bytes(b"damaged")
        with self.assertRaisesRegex(ValueError, "damaged"):
            backup.serialize(self.catalog, self.media, self.root / "test.zip")
        with self.assertRaisesRegex(ValueError, "does not match"):
            backup.restore_data(self.catalog, self.media, content)
        self.assertEqual(path.read_bytes(), b"damaged")

    def test_missing_original_survives_two_json_imports_then_returns_with_cover(self):
        pixels = image(12)
        mid = self.media.add(self.key, pixels)
        self.media.change(self.key, mid, action="caption", value="saved")
        self.media.change(self.key, mid, action="cover")
        current = self.catalog
        for name in ("target", "next"):
            raw = backup.serialize(current, Media(current))
            current = Catalog(self.root / name, self.folders)
            result = backup.restore_data(current, Media(current), raw)
            self.assertEqual(result["missing_local"], 1)
            self.assertEqual(current.cards()[0]["image_count"], 0)
        key = current.cards()[0]["id"]
        media = Media(current)
        self.assertEqual(media.add(key, pixels), mid)
        self.assertEqual(current.get(key)["cover"], mid)
        self.assertEqual(media.read(key, mid)["caption"], "saved")

    def test_weight_changes_invalidate_hash_negative_result_and_loader(self):
        digest = self.catalog.hash(self.key, lambda: None)
        self.catalog.mark_civitai_checked(self.key, self.catalog.unmatched_files()[0][1])
        self.assertEqual(self.catalog.unmatched_files(), [])
        stack = {"rows": [{"id": self.key, "file": "x.pt"}]}
        loaders = create_nodes(self.catalog)
        before = [cls.IS_CHANGED(stack) for cls in loaders]
        self.weight.write_bytes(b"new")
        with self.assertRaisesRegex(ValueError, "changed"):
            self.catalog.hash(self.key, lambda: None)
        self.catalog.scan(True)
        self.assertEqual(self.catalog.unmatched_files()[0][0], self.key)
        self.assertNotEqual(digest, self.catalog.hash(self.key, lambda: None))
        for cls, value in zip(loaders, before):
            self.assertNotEqual(value, cls.IS_CHANGED(stack))

    def test_ambiguous_hard_links_do_not_steal_annotations(self):
        self.catalog.edit(self.key, {"notes": "first"})
        one, two = self.folders.root / "one.pt", self.folders.root / "two.pt"
        os.link(self.weight, one)
        self.weight.rename(two)
        self.catalog.scan(True)
        self.assertFalse(self.catalog.get(self.key)["present"])
        self.assertEqual(self.catalog.get(self.key)["data"]["notes"], "first")
        for path in (one, two):
            self.assertNotIn("notes", self.catalog.get_by_path(path.name)["data"])

    def test_symlink_weight_and_blob_boundaries(self):
        link = self.folders.root / "other.pt"
        try:
            link.symlink_to(self.weight)
        except OSError as error:
            self.skipTest("Symbolic link rights unavailable: " + type(error).__name__)
        self.catalog.scan(True)
        self.assertTrue(self.catalog.get_by_path(link.name)["present"])
        self.media.directory.mkdir()
        blob = "0"*64 + ".png"
        self.media.path(blob).symlink_to(self.weight)
        with self.assertRaises(ValueError):
            self.media.path(blob)
        self.assertEqual(self.weight.read_bytes(), b"test-local")

    def test_video_budget_rejects_oversized_and_truncated_files(self):
        with patch("backend.media.MAX_IMAGE", 1024):
            with self.assertRaises(ValueError):
                self.media.store_video(b"x"*1025)
        for data in (b"\x00\x00\x00\x20ftypisom" + bytes(8), b"\x1a\x45\xdf\xa3", b""):
            with self.assertRaises(ValueError):
                self.media.store_video(data)
        self.assertEqual(MAX_IMAGE, 48*1024*1024)

    def test_invalid_last_preset_rolls_back_without_touching_shared_blob(self):
        content = image(42)
        self.media.add(self.key, content)
        self.media.add(self.key, image(43))
        archive = self.root / "test.zip"
        backup.serialize(self.catalog, self.media, archive)
        other = Catalog(self.root / "target", self.folders)
        target = Media(other)
        mid = target.add(other.cards()[0]["id"], content)
        files = set(target.directory.iterdir())
        with ZipFile(archive) as pack:
            data = json.loads(pack.read("catalog.json"))
            data["presets"] = [{"name": "new", "stack": {}}, {"name": "", "stack": {}}]
            with self.assertRaises(ValueError):
                backup.restore_data(other, target, dump(data).encode(), pack)
        self.assertEqual(set(target.directory.iterdir()), files)
        self.assertEqual(target.file(mid, "original").read_bytes(), content)
        self.assertEqual(other.presets(), [])


class Service(Storage, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.setup_storage()
        self.civitai = Civitai(self.catalog, self.media)
        self.http = TestClient(TestServer(studio.ServiceTest().studio_app(self.catalog)))
        await self.http.start_server()
        self.addAsyncCleanup(self.http.close)
        self.endpoint = "/sml-lora/cards/" + self.key + "/civitai"

    async def post(self, method, **extra):
        return await self.http.post(self.endpoint, json={"method": method, **extra}, headers=HEADERS)

    async def test_unreadable_metadata_isolated_and_reported(self):
        (self.folders.root / "other.pt").write_bytes(b"healthy")
        self.catalog.scan(True)
        for column, value in (("user_overrides", "bad"), ("remote_metadata", "null"),
                              ("user_overrides", '{"tags":[{}]}'), ("user_overrides", "[" * 1500)):
            with self.catalog.connection(write=True) as db:
                db.execute("UPDATE loras SET user_overrides='{}',remote_metadata='{}'")
                db.execute(f"UPDATE loras SET {column}=? WHERE id=?", (value, self.key))
            for view in ("stack", "library"):
                response = await self.http.get("/sml-lora/catalog?view=" + view)
                self.assertEqual(response.status, 200)
                self.assertEqual(response.headers["X-SML-Damaged"], "1")
                self.assertEqual([card["file"] for card in await response.json()], ["other.pt"])
            response = await self.http.get("/sml-lora/cards/" + self.key)
            self.assertEqual(response.status, 400)
            self.assertIn("repair", (await response.json())["error"])

    async def test_job_deduplicates_only_equivalent_operations(self):
        started = asyncio.Event()
        async def hold(*args):
            started.set()
            await asyncio.Event().wait()

        with patch.object(Civitai, "sync", hold):
            first = (await (await self.post("url", value="42")).json())["job"]
            await asyncio.wait_for(started.wait(), 2)
            equivalent = await self.post("url", value="https://civitai.com/api/v1/model-versions/42")
            self.assertEqual((await equivalent.json())["job"], first)
            for request in [dict(method="hash"), dict(method="offline"), dict(method="url", value="43"),
                            dict(method="url", value="42", extended=True),
                            dict(method="url", value="https://civitai.red/api/v1/model-versions/42")]:
                conflict = await self.post(**request)
                self.assertEqual(conflict.status, 409)
                self.assertEqual((await conflict.json())["active"], "url")
            status = await self.http.get("/sml-lora/jobs/" + first)
            self.assertEqual((await status.json())["method"], "url")
            cancelled = await self.http.delete("/sml-lora/jobs/" + first, headers=HEADERS)
            self.assertEqual((await cancelled.json())["state"], "cancelled")
            second = (await (await self.post("hash")).json())["job"]
            self.assertNotEqual(second, first)
            await self.http.delete("/sml-lora/jobs/" + second, headers=HEADERS)

    async def test_cancel_during_transaction_waits_for_worker_and_rolls_back(self):
        started, release = threading.Event(), threading.Event()

        def write(*, check_cancel):
            with self.catalog.connection(write=True) as db:
                db.execute("UPDATE loras SET remote_metadata='{}',user_overrides=?", (dump({"name":"partial"}),))
                started.set()
                release.wait(5)
                check_cancel()

        async def sync(service, job, *args):
            await job.write(write)

        with patch.object(Civitai, "sync", sync):
            first = (await (await self.post("hash")).json())["job"]
            self.assertTrue(await asyncio.to_thread(started.wait, 2))
            cancel = asyncio.ensure_future(self.http.delete("/sml-lora/jobs/" + first, headers=HEADERS))
            try:
                await asyncio.sleep(.05)
                self.assertFalse(cancel.done())
                self.assertEqual((await self.post("offline")).status, 409)
            finally:
                release.set()
            self.assertEqual((await (await cancel).json())["state"], "cancelled")
            self.assertEqual(self.catalog.get(self.key)["user_overrides"], {})

    async def test_stale_hash_lookup_cannot_link_replaced_weights(self):
        async def replace(session, url):
            self.weight.write_bytes(b"changed while fetching")
            return {"id": 42}
        with patch.object(self.civitai, "json", replace):
            with self.assertRaisesRegex(RemoteError, "changed"):
                await self.civitai.sync(Job(self.key), self.key, "hash", None, False)
        self.assertEqual(self.catalog.get(self.key)["remote_metadata"], {})

    async def test_recovery_revokes_newly_restricted_preview(self):
        self.civitai.record(self.key, remote, [photo], "", "version")
        mid = self.media.page(self.key, 0, 1)["items"][0]["id"]
        self.media.cache_remote(self.key, mid, photo["url"], image(4), False, "image")
        self.catalog.set_safe_mode(True)
        with patch.object(self.civitai, "json", return_value={"items": [photo | {"browsingLevel": 4}]}):
            with self.assertRaises(RemoteError):
                await self.civitai.recover(self.key, mid, None, True)
        with self.assertRaises(KeyError):
            self.media.file(mid, "thumbnail")
        self.catalog.set_safe_mode(False)
        self.assertTrue(self.media.file(mid, "thumbnail").is_file())

    async def test_policy_toggle_during_download_blocks_cache_and_fallback(self):
        self.civitai.record(self.key, remote, [photo | {"browsingLevel": 4}], "", "version")
        entry = self.media.page(self.key, 0, 1)["items"][0]
        calls = []
        async def received(session, url, **kwargs):
            calls.append(url)
            self.catalog.set_safe_mode(True)
            return image(3)
        with patch.object(self.civitai, "request", received):
            with self.assertRaises(KeyError):
                await self.civitai.download(None, self.key, entry, True)
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.catalog.cards("library")[0]["image_count"], 0)
        self.assertFalse(self.media.directory.exists())
        self.catalog.set_safe_mode(False)
        self.assertFalse(self.media.page(self.key, 0, 1)["items"][0]["preview"])

    async def test_sfw_rejects_stale_response_and_direct_media_access(self):
        mid = self.media.add(self.key, image(32))
        self.catalog.edit(self.key, {"sensitive": True})
        started, release = threading.Event(), threading.Event()
        original = self.catalog.cards

        def delayed(*args, **kwargs):
            result = original(*args, **kwargs)
            started.set()
            release.wait(5)
            return result
        with patch.object(self.catalog, "cards", delayed):
            pending = asyncio.ensure_future(self.http.get("/sml-lora/catalog?view=stack"))
            try:
                self.assertTrue(await asyncio.to_thread(started.wait, 2))
                response = await self.http.post("/sml-lora/policy", headers=HEADERS, json={"sfw": True})
                self.assertEqual(response.status, 200)
            finally:
                release.set()
            self.assertEqual((await pending).status, 400)
        for path in (f"/images/{mid}/original", f"/images/{mid}/thumbnail",
                     f"/cards/{self.key}/media/{mid}/sources"):
            self.assertEqual((await self.http.get("/sml-lora" + path)).status, 404)
        self.assertEqual((await self.http.get("/sml-lora/catalog")).headers["X-SML-SFW"], "1")

    async def test_policy_toggle_blocks_a_pending_zip_before_first_byte(self):
        started, release = threading.Event(), threading.Event()
        serialize = backup.serialize
        def delayed(*args):
            serialize(*args)
            started.set()
            release.wait(5)
        with patch.object(backup, "serialize", delayed):
            export = asyncio.ensure_future(self.http.get("/sml-lora/backup/zip"))
            try:
                self.assertTrue(await asyncio.to_thread(started.wait, 2))
                response = await self.http.post("/sml-lora/policy", headers=HEADERS, json={"sfw": True})
                self.assertEqual(response.status, 200)
            finally:
                release.set()
            response = await export
            self.assertEqual(response.status, 400)
            self.assertNotIn("Content-Disposition", response.headers)
