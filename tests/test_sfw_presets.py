"""Stack presets follow the global SFW policy, independently of local search filters."""
import asyncio
import threading
import unittest
from unittest.mock import patch

from aiohttp.test_utils import TestClient, TestServer

import test_studio as studio
from backend.catalog import Catalog, parse_stack
from backend.civitai import Civitai
from test_phase3 import remote

URL = "/sml-lora/presets"
HEADERS = {"X-SML-Studio": "1"}


class PresetVisibility(studio.Storage, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.setup_storage()
        self.a = {"id": self.key, "file": self.catalog.get(self.key)["file"]}
        (self.folders.root / "other.pt").write_bytes(b"second")
        self.catalog.scan(force=True)
        self.b = {"id": self.catalog.get_by_path("other.pt")["id"], "file": "other.pt"}
        self.clean = {"enabled": False, "layout": {"grouped": True, "collapsed": ["Ink"]},
                      "rows": [self.a | {"strength": 0.75, "strength_clip": -0.5, "category": "Ink",
                                         "triggers": ["evening light"]}, self.a | {"strength": 0, "enabled": False}]}
        self.mixed = {"rows": [self.a, self.b | {"enabled": False, "category": "Ink", "triggers": ["private trigger"]}]}
        self.http = TestClient(TestServer(studio.ServiceTest().studio_app(self.catalog)))
        await self.http.start_server()
        self.addAsyncCleanup(self.http.close)

    def test_allowed_presets_are_editable_and_keep_order_controls_and_groups(self):
        self.catalog.set_safe_mode(True)
        self.catalog.save_preset("Visible", self.clean)
        self.assertEqual(self.catalog.presets("Visible")["stack"], parse_stack(self.clean))
        self.catalog.save_preset("Visible", {"rows": [self.b, self.a]})
        self.assertEqual([r["id"] for r in self.catalog.presets()[0]["stack"]["rows"]], [self.b["id"], self.key])
        self.catalog.delete_preset("Visible")
        self.assertEqual(self.catalog.presets(), [])

    def test_automatic_manual_and_custom_categories_are_rechecked(self):
        self.catalog.save_preset("Visible", self.clean)
        self.catalog.save_preset("Mixed", self.mixed)
        self.catalog.edit(self.b["id"], {"categories": ["Artistic", "Sky"]})
        self.catalog.set_hidden_categories(["Sky"])
        self.catalog.set_safe_mode(True)
        self.assertEqual(self.catalog.presets(names_only=True), [{"name": "Visible"}])
        self.catalog.set_hidden_categories([])
        self.assertEqual(len(self.catalog.presets()), 2)
        self.catalog.assign_category([self.b["id"]], "NSFW")
        self.assertEqual(self.catalog.presets(names_only=True), [{"name": "Visible"}])
        self.catalog.set_safe_mode(False)
        self.catalog.change_categories([self.b["id"]], [], ["NSFW"])
        Civitai(self.catalog, self.media).record(self.b["id"], remote | {"version_rating": "explicit"}, [], "", "version")
        reopened = Catalog(self.catalog.directory, self.folders, start_session=True)
        self.assertEqual(reopened.presets(names_only=True), [{"name": "Visible"}])
        reopened.set_safe_mode(False)
        self.assertEqual(reopened.presets("Mixed")["stack"], parse_stack(self.mixed))

    def test_hidden_mixed_stack_cannot_be_saved_replaced_or_deleted(self):
        self.catalog.save_preset("Protected", self.mixed)
        self.catalog.save_preset("Visible", self.clean)
        self.catalog.assign_category([self.b["id"]], "NSFW")
        self.catalog.set_safe_mode(True)
        with self.assertRaises(ValueError):
            self.catalog.save_preset("  Protected  ", self.clean)
        with self.assertRaises(KeyError):
            self.catalog.delete_preset("Protected")
        for blocked in (self.b, {"file": "other.pt"}, self.b | {"file": self.a["file"]},
                        self.a | {"file": "other.pt"}, {"file": "unknown.pt"}):
            with self.assertRaises(ValueError):
                self.catalog.save_preset("Visible", {"enabled": False, "rows": [self.a, blocked]})
        self.assertEqual(self.catalog.presets("Visible")["stack"], parse_stack(self.clean))
        self.catalog.set_safe_mode(False)
        self.assertEqual(self.catalog.presets("Protected")["stack"], parse_stack(self.mixed))

    def test_renamed_files_portable_paths_and_missing_files(self):
        self.catalog.save_preset("Rename", self.clean)
        self.catalog.save_preset("Portable", {"rows": [self.b | {"id": "0"*32}]})
        self.catalog.save_preset("Path only", {"rows": [{"file": "other.pt"}]})
        self.weight.rename(self.weight.with_name("new.pt"))
        self.catalog.scan(force=True)
        self.catalog.set_safe_mode(True)
        self.assertEqual(self.catalog.presets("Rename")["stack"]["rows"][0]["file"], "sous-dossier/new.pt")
        self.assertEqual(self.catalog.presets("Portable")["stack"]["rows"][0]["id"], self.b["id"])
        self.assertEqual(len(self.catalog.presets()), 3)
        (self.folders.root / "other.pt").unlink()
        self.catalog.scan(force=True)
        self.assertEqual(self.catalog.presets(names_only=True), [{"name": "Rename"}])
        self.catalog.set_safe_mode(False)
        self.assertEqual(self.catalog.presets("Rename")["stack"], parse_stack(self.clean))
        self.assertEqual(len(self.catalog.presets()), 3)

    async def test_names_and_direct_operations_do_not_expose_hidden_presets(self):
        self.catalog.save_preset("Private", self.mixed)
        self.catalog.set_safe_mode(True)
        response = await self.http.post(URL, headers=HEADERS, json={"name": "Visible", "stack": self.clean})
        self.assertEqual(response.status, 200)
        self.assertEqual(len(await (await self.http.get(URL + "?view=names")).json()), 2)
        self.catalog.assign_category([self.b["id"]], "NSFW")
        self.assertEqual(await (await self.http.get(URL + "?view=names")).json(), [{"name": "Visible"}])
        self.assertEqual((await (await self.http.get(URL + "?name=Visible")).json())["stack"], parse_stack(self.clean))
        for method in ("get", "delete"):
            response = await getattr(self.http, method)(URL + "?name=Private", headers=HEADERS)
            self.assertEqual(response.status, 404)
            self.assertNotIn("Private", await response.text())
        for name, stack in (("Private", self.clean), ("Mixed", self.mixed)):
            response = await self.http.post(URL, headers=HEADERS, json={"name": name, "stack": stack})
            self.assertEqual(response.status, 400)
        text = await (await self.http.get(URL)).text()
        for sensitive in ("Private", "private trigger", "other.pt", self.b["id"]):
            self.assertNotIn(sensitive, text)
        self.assertEqual((await self.http.delete(URL + "?name=Visible", headers=HEADERS)).status, 200)
        self.assertEqual(self.catalog.presets(), [])

    async def test_lock_during_inflight_read_rejects_stale_load(self):
        self.catalog.save_preset("Mixed", self.mixed)
        self.catalog.assign_category([self.b["id"]], "NSFW")
        before, release = threading.Event(), threading.Event()
        original = self.catalog.presets

        def delayed(*args, **kwargs):
            result = original(*args, **kwargs)
            before.set()
            release.wait(5)
            return result

        with patch.object(self.catalog, "presets", delayed):
            pending = asyncio.ensure_future(self.http.get(URL + "?name=Mixed"))
            try:
                self.assertTrue(await asyncio.to_thread(before.wait, 2))
                response = await self.http.post("/sml-lora/policy", headers=HEADERS, json={"sfw": True})
                self.assertEqual(response.status, 200)
            finally:
                release.set()
            result = await pending
            self.assertEqual(result.status, 400)
            self.assertNotIn("private trigger", await result.text())
