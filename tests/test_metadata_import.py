"""Session defaults and the non-blocking Civitai import endpoints."""
import asyncio
import unittest
from unittest.mock import patch

from aiohttp.test_utils import TestClient, TestServer

import test_studio as studio
from backend.catalog import Catalog
from backend.civitai import Civitai, RemoteError
from test_phase3 import photo, remote

IMPORT = "/sml-lora/civitai/metadata/import"
HEADERS = {"X-SML-Studio": "1"}


class ImportTests(studio.Storage, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.setup_storage()
        self.http = TestClient(TestServer(studio.ServiceTest().studio_app(self.catalog)))
        await self.http.start_server()
        self.addAsyncCleanup(self.http.close)

    async def status(self, method="GET"):
        async with self.http.request(method, IMPORT, headers=HEADERS) as response:
            self.assertEqual(response.status, 200)
            return await response.json()

    async def finished(self):
        for _ in range(150):
            result = await self.status()
            if not result["running"]:
                return result
            await asyncio.sleep(.03)
        self.fail("Import did not finish")

    def test_start_safe_on_first_read_even_after_previous_opt_out(self):
        clean = Catalog(self.root / "new", self.folders, start_session=True)
        self.assertTrue(clean.safe_mode())
        self.catalog.change_categories([self.key], ["NSFW"], [])
        self.catalog.set_safe_mode(False)
        reopened = Catalog(self.catalog.directory, self.folders, start_session=True)
        self.assertEqual(reopened.cards(), [])
        reopened.set_safe_mode(False)
        self.assertEqual(reopened.cards()[0]["id"], self.key)
        self.assertFalse(reopened.safe_mode())
        self.assertEqual(Catalog(reopened.directory, self.folders, start_session=True).cards(), [])

    async def test_opt_out_only_changes_next_session_and_persists(self):
        def launch():
            return Catalog(self.catalog.directory, self.folders, start_session=True)

        self.catalog.set_safe_mode(True)
        self.catalog.change_categories([self.key], ["NSFW"], [])
        endpoint = "/sml-lora/policy/startup"
        response = await self.http.post(endpoint, headers=HEADERS, json={"sfw_startup": "false"})
        self.assertEqual(response.status, 400)
        self.assertTrue((await (await self.http.get("/sml-lora/policy")).json())["sfw_startup"])
        response = await self.http.post(endpoint, headers=HEADERS, json={"sfw_startup": False})
        self.assertEqual(await response.json(), {"sfw_startup": False})
        self.assertEqual(self.catalog.cards(), [])
        self.assertTrue(self.catalog.safe_mode())
        next_launch = launch()
        self.assertFalse(next_launch.safe_mode())
        self.assertEqual(next_launch.cards()[0]["id"], self.key)
        next_launch.set_safe_mode(True)
        after = launch()
        self.assertEqual(after.visibility_status(), {"sfw": False, "sfw_startup": False, "hidden_categories": ["NSFW"]})
        after.set_safe_startup(True)
        self.assertFalse(after.safe_mode())
        self.assertEqual(launch().cards(), [])

    async def test_slow_card_does_not_block_status_or_duplicate_work(self):
        started, allow = asyncio.Event(), asyncio.Event()
        calls = []

        async def delayed(key, **kwargs):
            calls.append(key)
            if key == "slow":
                started.set()
                await allow.wait()
                return {"updated": 112}
            if key == "unavailable":
                raise TimeoutError()
            return {"updated": 3}

        keys = ["slow", "unavailable", "last"]
        with patch.object(Civitai, "metadata_keys", return_value=keys), patch.object(Civitai, "enrich", side_effect=delayed):
            self.assertTrue((await asyncio.wait_for(self.status("POST"), 2))["running"])
            await asyncio.wait_for(started.wait(), 2)
            self.assertEqual((await self.status())["total"], 3)
            self.assertEqual((await self.status("POST"))["checked"], 0)
            allow.set()
            result = await self.finished()
        self.assertEqual(calls, keys)
        self.assertEqual((result["checked"], result["updated"], result["skipped"]), (3, 115, 1))
        self.assertNotIn("error", result)

    async def test_stop_policy_change_and_restart(self):
        Civitai(self.catalog, self.media).record(self.key, remote, [photo], "", "version")
        started = asyncio.Event()

        async def delayed(*args):
            started.set()
            await asyncio.Event().wait()

        with patch.object(Civitai, "json", side_effect=delayed):
            for change_policy in (False, True):
                started.clear()
                await self.status("POST")
                await asyncio.wait_for(started.wait(), 2)
                if change_policy:
                    response = await self.http.post("/sml-lora/policy", headers=HEADERS, json={"sfw": True})
                    self.assertEqual(response.status, 200)
                else:
                    await self.status("DELETE")
                self.assertTrue((await self.finished())["stopped"])
        with patch.object(Civitai, "json", side_effect=[{"id": 42}, {"items": [photo | {"meta": {"steps": 23}}]}]):
            await self.status("POST")
            self.assertEqual((await self.finished())["updated"], 1)
        self.catalog.edit(self.key, {"offline": True})
        with patch.object(Civitai, "session", side_effect=AssertionError):
            await self.status("POST")
            self.assertEqual((await self.finished())["total"], 0)

    async def test_rate_limit_stops_further_calls(self):
        with patch.object(Civitai, "metadata_keys", return_value=["one", "two"]), \
                patch.object(Civitai, "enrich", side_effect=RemoteError("Rate limited", 429)) as lookup:
            await self.status("POST")
            result = await self.finished()
        self.assertEqual(result["error"], "Rate limited")
        self.assertEqual(lookup.await_count, 1)
