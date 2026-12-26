"""Regression scenarios use disposable storage and mocked Civitai responses."""
import io
import json
import unittest
from contextlib import closing
from unittest.mock import patch
from zipfile import ZipFile

from aiohttp.test_utils import TestClient, TestServer
from PIL import Image, PngImagePlugin

from backend import backup, policy
from backend.catalog import Catalog, dump
from backend.civitai import Civitai, RemoteError
from backend.generation import import_json
from backend.media import Media
from test_studio import Storage, image
import test_studio as studio

photo = {"id": 10, "url": "https://image.civitai.com/test/reference/width=300/file.jpeg",
         "browsingLevel": 1, "type": "image"}
remote = {"version_id": "42", "model_id": "5", "model_rating": "safe", "version_rating": "safe"}


class Changes(Storage, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.setup_storage()
        self.service = Civitai(self.catalog, self.media)

    def test_limit_transaction_and_old_memberships(self):
        names = [str(n) for n in range(2000)]
        self.catalog.edit(self.key, {"categories": names})
        with self.assertRaises(ValueError):
            self.catalog.change_categories([self.key], ["Overflow"], [])
        self.assertNotIn("Overflow", self.catalog.categories())
        self.assertEqual(self.catalog.change_categories([self.key] * 2, ["B"], ["1"]), {"updated": 1})
        previous = backup.snapshot(self.catalog)
        previous["loras"][0]["user_overrides"]["categories"] = names + ["Old"]
        other = Catalog(self.root / "older", self.folders)
        backup.restore_data(other, Media(other), dump(previous).encode())
        key = other.cards()[0]["id"]
        self.assertEqual(len(other.get(key)["data"]["categories"]), 2001)
        other.change_categories([key], [], ["Old"])
        self.assertEqual(len(other.get(key)["data"]["categories"]), 2000)

    def test_staged_failure_and_manifest_budget(self):
        self.media.add(self.key, image(3))
        archive = self.root / "data.zip"
        backup.serialize(self.catalog, self.media, archive)
        target = Catalog(self.root / "other", self.folders)
        with ZipFile(archive) as pack:
            raw = json.loads(pack.read("catalog.json"))
            raw["presets"] = [{"name": "", "stack": {"rows": []}}]
            with self.assertRaises(ValueError):
                backup.restore_data(target, Media(target), dump(raw).encode(), pack)
        self.assertFalse(list((target.directory / "media").glob("*")))
        with patch.object(backup, "MANIFEST_LIMIT", 15):
            with self.assertRaises(ValueError):
                backup.serialize(self.catalog, self.media)
            with self.assertRaises(ValueError):
                backup.restore(target, Media(target), archive, True)

    def test_embedded_png_and_replacement(self):
        settings = PngImagePlugin.PngInfo()
        settings.add_text("parameters", "mist\nNegative prompt: rain\nSteps: 23, Seed: 42", zip=True)
        raw = io.BytesIO()
        Image.new("RGB", (18, 30)).save(raw, "PNG", pnginfo=settings)
        mid = self.media.add(self.key, raw.getvalue())
        self.assertEqual(self.media.generation(self.key, mid)["negative_prompt"], "rain")
        self.media.change(self.key, mid, action="generation", value={"prompt": "manual"})
        self.media.add(self.key, image(82), replace=mid)
        self.assertEqual(self.media.generation(self.key, mid), {})

    def test_graph_branches_and_utf8_bom(self):
        graph = {"1": {"class_type": "CLIPTextEncode", "inputs": {"text": "étoiles"}},
                 "2": {"class_type": "KSampler", "inputs": {"positive": ["1", 0], "seed": 12}}}
        graph["3"] = graph["2"]
        result = import_json(dump(graph).encode("utf-8-sig"))
        self.assertEqual(len(result), 2)
        self.assertEqual(result[0]["prompt"], "étoiles")
        self.assertEqual(json.loads(result[0]["settings"])["seed"], 12)
        with self.assertRaises(ValueError):
            import_json(b"[" * 2000)

    def test_gallery_roundtrip(self):
        images = [Image.new("RGB", (5, 15), color) for color in ("red", "blue")]
        for fmt in ("GIF", "WEBP"):
            stream = io.BytesIO()
            images[0].save(stream, fmt, save_all=True, append_images=images[1:], duration=100, loop=0)
            mid = self.media.add(self.key, stream.getvalue())
            self.assertEqual(self.media.file(mid, "original").read_bytes(), stream.getvalue())
            entry = next(item for item in self.media.page(self.key, 0, 40)["items"] if item["id"] == mid)
            self.assertTrue(entry["animated"])
            if entry["preview"]:
                with Image.open(self.media.file(mid, "thumbnail")) as poster:
                    self.assertFalse(getattr(poster, "is_animated", False))
        with self.assertRaises(ValueError):
            self.media.add(self.key, b"GIF89a" + bytes(8))
        dest = Catalog(self.root / "other", self.folders)
        path = self.root / "demo.zip"
        backup.serialize(self.catalog, self.media, path)
        self.assertEqual(backup.restore(dest, Media(dest), path, True)["media"], 2)
        self.assertTrue(all(i["animated"] for i in Media(dest).page(dest.cards()[0]["id"], 0, 15)["items"]))

    async def test_exact_lookup_manual_blank_and_conflicting_ids(self):
        self.service.record(self.key, remote, [photo], "", "version")
        mid = self.media.page(self.key, 0, 10)["items"][0]["id"]
        self.media.change(self.key, mid, action="generation", value={"prompt": ""})
        async def mock(session, url):
            self.assertIn("imageId=10", url)
            return {"items": [photo | {"meta": {"prompt": "remote", "negativePrompt": "fog", "steps": 23}}]}
        with patch.object(self.service, "json", mock):
            await self.service.recover(self.key, mid, None, False)
            await self.service.recover(self.key, mid, None, False)
        self.service.record(self.key, None, [photo | {"meta": {"seed": 20}}], "", "version")
        fields = self.media.generation(self.key, mid)
        self.assertEqual(fields["prompt"], "")
        self.assertEqual(fields["negative_prompt"], "fog")
        self.assertEqual(json.loads(fields["settings"])["steps"], 23)
        self.service.record(self.key, None, [photo | {"id": 11, "meta": {"prompt": "another"}}], "", "version")
        self.assertEqual(self.media.read(self.key, mid)["remote_id"], "10")
        self.service.record(self.key, None, [photo | {"id": 12, "modelVersionIds": [77],
            "url": "https://image.civitai.com/test/other/a.png"}], "", "version")
        self.assertEqual(self.media.page(self.key, 0, 10)["total"], 1)

    async def test_policy_persistence_direct_access_and_reversal(self):
        self.service.record(self.key, remote, [photo, photo | {"id": 12, "url": "https://image.civitai.com/test/m/x.png",
                            "browsingLevel": 8, "meta": {"prompt": "restricted sample"}}], "", "version")
        items = self.media.page(self.key, 0, 15)["items"]
        mid = items[-1]["id"]
        self.media.cache_remote(self.key, mid, items[-1]["url"], image(17), False, "image")
        self.media.change(self.key, mid, action="cover")
        self.catalog.set_safe_mode(True)
        self.assertTrue(Catalog(self.catalog.directory, self.folders).safe_mode())
        self.assertEqual(self.media.page(self.key, 0, 15)["total"], 1)
        self.assertIsNone(self.catalog.get(self.key)["cover"])
        with self.assertRaises(KeyError):
            self.media.file(mid, "original")
        with self.assertRaises(KeyError):
            self.media.generation(self.key, mid)
        self.catalog.set_safe_mode(False)
        self.assertEqual(self.catalog.get(self.key)["cover"], mid)
        self.assertEqual(self.media.generation(self.key, mid)["prompt"], "restricted sample")

    async def test_policy_api_legacy_and_private(self):
        self.service.record(self.key, {"version_id": "42"}, [], "", "version")
        headers = {"X-SML-Studio": "1"}
        async with TestClient(TestServer(studio.ServiceTest().studio_app(self.catalog))) as http:
            response = await http.post("/sml-lora/policy", headers=headers, json={"sfw": True})
            self.assertEqual(response.status, 200)
            self.assertEqual((await (await http.get("/sml-lora/catalog")).json())[0]["id"], self.key)
            self.assertEqual((await http.get("/sml-lora/cards/" + self.key)).status, 200)
            self.assertEqual((await http.get("/sml-lora/backup/json")).status, 400)
            self.assertEqual((await http.get("/sml-lora/catalog?view=stack")).status, 200)
        self.catalog.set_safe_mode(False)
        self.catalog.edit(self.key, {"offline": True})
        self.assertEqual(self.catalog.recheckable(), [])
        with patch.object(self.service, "session", side_effect=AssertionError):
            with self.assertRaises(RemoteError):
                await self.service.recover(self.key, "0" * 32, None, True)

    def test_optional_ratings_and_manual_exclusion(self):
        for value in (1, 2, 3, "PG", "PG-13"):
            self.assertEqual(policy.level({"browsingLevel": value}), "safe")
        for value in (False, 0, "future", [], None):
            self.assertEqual(policy.level({"browsingLevel": value}), "unknown")
        self.assertNotEqual(policy.level({"browsingLevel": 1, "nsfwLevel": 8}), "safe")
        self.catalog.edit(self.key, {"sensitive": True, "notes": "private text"})
        self.catalog.set_safe_mode(True)
        self.assertEqual(self.catalog.visibility_status()["restricted"], 1)
        self.assertEqual(self.catalog.cards("stack"), [])
        self.assertEqual(self.catalog.unmatched_files(), [])
        with self.assertRaises(KeyError):
            self.catalog.get_by_path(self.weight.name)
        self.catalog.set_safe_mode(False)
        self.assertEqual(self.catalog.get(self.key)["data"]["notes"], "private text")

    async def test_old_version_recheck_uses_only_numeric_ids(self):
        self.service.record(self.key, {"version_id": "42", "model_id": "5"}, [photo], "", "version")
        self.catalog.set_safe_mode(True)
        self.assertEqual(self.catalog.recheckable(), [self.key])
        queried = []
        async def sample(session, url):
            queried.append(url.split("/api/v1/")[1])
            if url.endswith("/42"):
                return {"id": 42, "modelId": 5, "nsfw": False, "images": [photo]}
            return {"id": 5, "nsfw": False}
        with patch.object(self.service, "json", sample), patch.object(self.catalog, "hash", side_effect=AssertionError):
            self.assertTrue(await self.service.reclassify(self.key))
        self.assertEqual(queried, ["model-versions/42", "models/5"])
        self.assertEqual(self.catalog.cards("stack")[0]["id"], self.key)

    def test_workspace_restrictions_and_restore(self):
        self.service.record(self.key, remote | {"red": True, "version_rating": "explicit"}, [photo], "", "version")
        self.catalog.edit(self.key, {"origin": "Privé"})
        payload = backup.serialize(self.catalog, self.media)
        other = Catalog(self.root / "other", self.folders)
        backup.restore_data(other, Media(other), payload)
        other.set_safe_mode(True)
        self.assertEqual(other.cards("stack"), [])
        self.assertEqual(other.recheckable(), [])
        self.assertEqual(other.presets(), [])
        with self.assertRaises(ValueError):
            backup.serialize(other, Media(other))
        other.set_safe_mode(False)
        self.assertEqual(len(other.cards()), 1)

    def test_metadata_redaction_and_tightened_media_rating(self):
        self.service.record(self.key, remote | {"description": "remote prose"}, [photo], "", "version")
        mid = self.media.page(self.key, 0, 20)["items"][0]["id"]
        self.catalog.set_safe_mode(True)
        self.assertNotIn("remote prose", dump(self.catalog.get(self.key)))
        self.service.record(self.key, None, [photo | {"browsingLevel": 8}], "", "version")
        self.assertEqual(self.media.page(self.key, 0, 20)["items"], [])
        with self.assertRaises(KeyError):
            self.media.read(self.key, mid)
        self.catalog.set_safe_mode(False)
        self.assertEqual(self.catalog.get(self.key)["data"]["description"], "remote prose")
        self.assertEqual(self.media.read(self.key, mid)["id"], mid)

    def test_rollback_after_second_promotion(self):
        self.media.add(self.key, image(34))
        self.media.add(self.key, image(36))
        path = self.root / "archive.zip"
        backup.serialize(self.catalog, self.media, path)
        other = Catalog(self.root / "after", self.folders)
        import os
        move = os.replace
        promoted = []
        def failing_move(source, target):
            if target.parent == other.directory / "media":
                if promoted:
                    raise OSError("Simulated storage error")
                promoted.append(target)
            return move(source, target)
        with patch.object(backup.os, "replace", failing_move):
            with self.assertRaises(OSError):
                backup.restore(other, Media(other), path, True)
        self.assertEqual(len(promoted), 1)
        self.assertFalse(promoted[0].exists())
        self.assertEqual(other.get(other.cards()[0]["id"])["image_count"], 0)

    def test_category_rollback_late_in_batch(self):
        extra = self.weight.with_name("another.safetensors")
        extra.write_bytes(b"synthetic")
        self.catalog.scan(True)
        second = next(c["id"] for c in self.catalog.cards() if c["id"] != self.key)
        self.catalog.edit(second, {"categories": [str(i) for i in range(2000)]})
        with self.assertRaises(ValueError):
            self.catalog.change_categories([self.key, second], ["Novel", "Test"], [])
        self.assertEqual(self.catalog.get(self.key)["data"]["categories"], [])
        self.assertNotIn("Novel", self.catalog.categories())
        self.assertEqual(self.catalog.change_categories([self.key], ["Novel", "Test"], [])["updated"], 1)
        self.assertEqual(self.catalog.change_categories([self.key], ["Test"], [])["updated"], 0)
        self.assertEqual(self.catalog.change_categories([self.key], [], ["Test"])["updated"], 1)

    def test_ui_workflow_png_and_archive_reopen(self):
        graph = {"nodes": [{"id": 1, "type": "CLIPTextEncode", "widgets_values": ["overcast"]},
                           {"id": 2, "type": "KSampler", "widgets_values": [12, "fixed", 23, 7, "Euler", "normal", 1],
                            "inputs": [{"name": "positive", "link": 53}]}],
                 "links": [[53, 1, 0, 2, 1, "CONDITIONING"]]}
        png = PngImagePlugin.PngInfo()
        png.add_itxt("workflow", dump(graph), zip=True)
        stream = io.BytesIO()
        Image.new("RGB", (18, 30)).save(stream, "PNG", pnginfo=png)
        mid = self.media.add(self.key, stream.getvalue())
        self.assertEqual(self.media.generation(self.key, mid)["prompt"], "overcast")
        self.media.change(self.key, mid, action="generation", value={"prompt": ""})
        self.assertEqual(self.media.generation_sources(self.key, mid)["automatic"]["prompt"], "overcast")
        self.assertEqual(self.media.generation(self.key, mid)["prompt"], "")

    def test_restart_after_v4_extension_and_rollback_on_copy(self):
        import sqlite3
        self.media.add(self.key, image(54))
        with closing(sqlite3.connect(self.catalog.db)) as db, db:
            db.execute("ALTER TABLE media DROP COLUMN details")
            db.execute("DROP TABLE studio_settings")
            self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 4)
        legacy = self.root / "legacy.sqlite"
        with closing(sqlite3.connect(self.catalog.db)) as db, closing(sqlite3.connect(legacy)) as dest:
            db.backup(dest)
        new = Catalog(self.catalog.directory, self.folders)
        self.assertEqual(Media(new).page(self.key, 0, 30)["total"], 1)
        self.assertFalse(new.safe_mode())
        new.set_safe_mode(True)
        self.assertTrue(Catalog(new.directory, self.folders).safe_mode())
        with closing(sqlite3.connect(legacy)) as before, closing(sqlite3.connect(new.db)) as after:
            self.assertEqual(before.execute("SELECT id,original FROM media").fetchall(),
                             after.execute("SELECT id,original FROM media").fetchall())
            self.assertNotIn("details", [row[1] for row in before.execute("PRAGMA table_info(media)")])
            self.assertEqual([row[1] for row in after.execute("PRAGMA table_info(media)")].count("details"), 1)
