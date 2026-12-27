"""Catalog continuity and backup compatibility for SML Lora Studio."""

import json
import unittest

from backend import backup
from backend.catalog import Catalog
from backend.identity import LEGACY_ID, STUDIO_ID, catalog_directory
from backend.media import Media
from test_studio import Storage


class StudioIdentityTest(Storage, unittest.TestCase):
    def setUp(self):
        self.setup_storage()

    def test_move_catalog_and_media_once(self):
        user = self.root / "user"
        old = user / LEGACY_ID
        new = user / STUDIO_ID
        self.assertEqual(catalog_directory(user), new)
        self.assertFalse(new.exists())
        old.parent.mkdir()
        self.catalog.directory.rename(old)
        (old / "media").mkdir(exist_ok=True)
        (old / "media" / "sample").write_bytes(b"preview")
        self.assertEqual(catalog_directory(user), new)
        reopened = Catalog(catalog_directory(user), self.folders)
        self.assertEqual(reopened.cards()[0]["id"], self.key)
        self.assertEqual((new / "media" / "sample").read_bytes(), b"preview")

    def test_existing_destination_is_never_merged(self):
        for folder in (LEGACY_ID, STUDIO_ID):
            dest = self.root / folder
            dest.mkdir()
            (dest / "catalog.sqlite3").write_text(folder)
        self.assertEqual(catalog_directory(self.root), self.root / STUDIO_ID)
        for folder in (LEGACY_ID, STUDIO_ID):
            self.assertEqual((self.root / folder / "catalog.sqlite3").read_text(), folder)

    def test_prior_format_imports_and_export_uses_new_name(self):
        data = json.loads(backup.serialize(self.catalog, self.media))
        self.assertEqual(data["format"], STUDIO_ID)
        data["format"] = LEGACY_ID
        other = Catalog(self.root / "other", self.folders)
        result = backup.restore_data(other, Media(other), json.dumps(data).encode())
        self.assertEqual(result["loras"], 1)
        data["format"] = "unknown"
        with self.assertRaises(ValueError):
            backup.restore_data(other, Media(other), json.dumps(data).encode())
