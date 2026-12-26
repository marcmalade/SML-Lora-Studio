"""NSFW is both a category for browsing and a reversible SFW exclusion."""
import unittest
from unittest.mock import patch

from aiohttp.test_utils import TestClient, TestServer

import test_studio as studio
from backend import backup
from backend.catalog import Catalog, dump
from backend.civitai import Civitai
from backend.media import Media
from test_phase3 import photo, remote
from test_studio import Storage, image


class NsfwCategory(Storage, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.setup_storage()
        self.svc = Civitai(self.catalog, self.media)
        (self.folders.root / "other.pt").write_bytes(b"synthetic style")
        self.catalog.scan(force=True)
        self.other = self.catalog.get_by_path("other.pt")["id"]
        self.keys = [self.key, self.other]

    def test_automatic_category_is_derived_and_preserves_user_classification(self):
        self.catalog.edit(self.key, {"category": "Artistic"})
        self.svc.record(self.key, remote | {"version_rating": "explicit"}, [], "", "version")
        self.svc.record(self.other, remote, [photo | {"browsingLevel": 8}], "", "version")
        card = self.catalog.get(self.key)
        self.assertTrue(card["nsfw_auto"])
        self.assertFalse(card["nsfw_manual"])
        self.assertEqual(card["data"]["categories"], ["Artistic", "NSFW"])
        self.assertEqual(card["user_overrides"], {"category": "Artistic"})
        self.assertEqual(self.catalog.get(self.other)["data"]["categories"], [])
        self.catalog.change_categories([self.key], ["Styles"], [])
        self.assertEqual(self.catalog.get(self.key)["user_overrides"]["categories"], ["Artistic", "Styles"])
        self.catalog.set_safe_mode(True)
        self.assertEqual([x["id"] for x in self.catalog.cards("library")], [self.other])
        self.assertEqual(self.media.page(self.other, 0, 15)["total"], 0)
        self.catalog.set_safe_mode(False)
        self.svc.record(self.key, remote, [], "", "version")
        self.assertEqual(self.catalog.get(self.key)["data"]["categories"], ["Artistic", "Styles"])

    def test_manual_category_persists_after_sync_restart_and_backup(self):
        self.catalog.edit(self.key, {"categories": ["A", "B"], "notes": "unchanged"})
        self.assertEqual(self.catalog.change_categories(self.keys * 2, [" nsFw ", "NSFW"], []), {"updated": 2})
        self.assertEqual(self.catalog.assign_category(self.keys, "NSFW"), {"updated": 0})
        self.svc.record(self.key, remote, [], "", "version")
        reopened = Catalog(self.catalog.directory, self.folders)
        self.assertEqual(reopened.get(self.key)["data"]["categories"], ["A", "B", "NSFW"])
        self.assertEqual(reopened.get(self.key)["data"]["notes"], "unchanged")
        target = Catalog(self.root / "restored", self.folders)
        backup.restore_data(target, Media(target), backup.serialize(reopened, Media(reopened)))
        target.set_safe_mode(True)
        self.assertEqual(target.cards("library"), [])
        target.set_safe_mode(False)
        self.assertTrue(all(c["nsfw_manual"] for c in target.cards()))

    def test_removal_keeps_automatic_rules_and_clears_legacy_card_flags_only(self):
        self.catalog.edit(self.key, {"display_name": "graphic gore"})
        self.catalog.edit(self.other, {"sensitive": True, "category": "Styles"})
        mid = self.media.add(self.other, image(2))
        self.media.change(self.other, mid, action="sensitive", value=True)
        self.assertTrue(all("NSFW" in c["data"]["categories"] for c in self.catalog.cards()))
        self.catalog.assign_category(self.keys, "NSFW")
        self.catalog.change_categories(self.keys, [], ["nsfw"])
        self.assertEqual(self.catalog.get(self.key)["data"]["categories"], ["NSFW"])
        self.assertEqual(self.catalog.get(self.other)["data"]["categories"], ["Styles"])
        self.catalog.set_safe_mode(True)
        self.assertEqual([c["id"] for c in self.catalog.cards("stack")], [self.other])
        with self.assertRaises(KeyError):
            self.media.file(mid, "original")

    def test_legacy_assignments_and_deleted_default(self):
        with self.catalog.connection(write=True) as db:
            db.execute("DELETE FROM categories WHERE name='NSFW'")
            db.execute("UPDATE loras SET user_overrides=? WHERE id=?", (dump({"category": " nSfW "}), self.key))
        reopened = Catalog(self.catalog.directory, self.folders)
        self.assertEqual(reopened.categories().count("NSFW"), 1)
        with self.assertRaises(ValueError):
            reopened.delete_category("nsfw")
        reopened.set_safe_mode(True)
        self.assertIn("NSFW", reopened.categories())
        self.assertEqual(reopened.visibility_status()["restricted"], 1)
        with self.assertRaises(KeyError):
            reopened.change_categories(self.keys, ["NSFW"], [])
        self.assertEqual(reopened.get(self.other)["data"]["categories"], [])

    async def test_batch_while_sfw_is_active_including_existing_media_and_single_editor(self):
        app = studio.ServiceTest().studio_app(self.catalog)
        headers = {"X-SML-Studio": "1"}
        mid = self.media.add(self.key, image(12))
        card = f"/sml-lora/cards/{self.key}"
        self.catalog.set_safe_mode(True)
        with patch.object(Civitai, "session", side_effect=AssertionError("No network required")):
            async with TestClient(TestServer(app)) as http:
                result = await http.post("/sml-lora/categories/assign", headers=headers,
                                         json={"ids": self.keys, "categories": ["Styles", "NSFW"]})
                self.assertEqual(await result.json(), {"updated": 2, "hidden_by_sfw": True})
                for view in ("stack", "library"):
                    self.assertEqual(await (await http.get("/sml-lora/catalog?view=" + view)).json(), [])
                for path in (card, card + "/media", card + f"/media/{mid}/sources",
                             f"/sml-lora/images/{mid}/original", f"/sml-lora/images/{mid}/thumbnail"):
                    self.assertEqual((await http.get(path)).status, 404)
                self.catalog.set_safe_mode(False)
                await http.post("/sml-lora/categories/assign", headers=headers,
                                json={"ids": self.keys, "categories": [], "remove": ["NSFW"]})
                self.assertEqual(self.catalog.get(self.key)["data"]["categories"], ["Styles"])
                self.catalog.set_safe_mode(True)
                self.assertEqual((await http.get(f"/sml-lora/images/{mid}/original")).status, 200)
                result = await http.patch(card + "/categories", headers=headers, json={"add": ["NSFW"], "remove": []})
                self.assertEqual(result.status, 200)
                self.assertEqual(await result.json(), {"updated": 1, "hidden_by_sfw": True})
                result = await http.patch(f"/sml-lora/cards/{self.other}", headers=headers, json={"category": "NSFW"})
                self.assertEqual(await result.json(), {"hidden_by_sfw": True})
                self.assertEqual(self.catalog.cards(), [])
