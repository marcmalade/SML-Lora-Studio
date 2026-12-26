"""Regression coverage for mixed Civitai galleries and metadata-only enrichment."""
import io
import json
import unittest
from unittest.mock import patch

from aiohttp.test_utils import TestClient, TestServer
from PIL import Image, PngImagePlugin

import test_studio as studio
from backend import policy
from backend.civitai import Civitai, RemoteError
from backend.generation import example_generation, image_candidates, import_json
from test_phase3 import photo, remote
from test_studio import Storage


def embedded(fmt, text):
    buf = io.BytesIO()
    options = {}
    if fmt == "PNG":
        info = PngImagePlugin.PngInfo()
        info.add_itxt("parameters", text, zip=True)
        options["pnginfo"] = info
    else:
        exif = Image.Exif()
        exif[34665] = {37510: b"UNICODE\0" + text.encode("utf-16-be")}
        options["exif"] = exif.tobytes()
    Image.new("RGB", (20, 20)).save(buf, fmt, **options)
    return buf.getvalue()


options = {"prompt": "evening light", "negativePrompt": "clouds", "sampler": "euler",
           "scheduler": "normal", "steps": 16, "cfgScale": 0, "seed": 9007199254740993}


class ExampleTests(Storage, unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.setup_storage()
        self.svc = Civitai(self.catalog, self.media)

    def test_art_and_mixed_ratings(self):
        for mask in (3, 4, 7, 11, 15, 60):
            self.assertEqual(policy.level({"nsfwLevel": mask, "nsfw": True}, aggregate=True), "safe")
        for value in (8, 16, 32, "X", "XXX", "8", "18+"):
            self.assertEqual(policy.level({"nsfwLevel": value}), "explicit")
        self.assertEqual(policy.level({"nsfwLevel": "Mature", "nsfw": True, "browsingLevel": 4}), "safe")
        for item in ({}, {"nsfw": True}, {"nsfwLevel": 0}):
            self.assertEqual(policy.level(item), "unknown")
        self.svc.record(self.key, {"model_rating": "mature", "version_rating": "mature",
                                   "tags": ["horror", "fashion", "blood", "occult", "dark fantasy"]}, [
            {"id": i + 1, "url": f"https://image.civitai.com/test/img{i}/a.jpg", **data}
            for i, data in enumerate([{}, {"nsfwLevel": 4}, {"nsfwLevel": 8}, {"nsfwLevel": 16},
                {"meta": {"prompt": "graphic gore"}}, {"meta": {"prompt": "night", "negativePrompt": "gore"}},
                {"meta": {"prompt": "a sign reading XXX"}}, {"meta": {"prompt": "explicit sex"}}])], "", "version")
        self.catalog.set_safe_mode(True)
        self.assertEqual(self.catalog.cards("library")[0]["image_count"], 4)
        self.assertEqual([x["position"] for x in self.media.page(self.key, 0, 15)["items"]], [0, 1, 5, 6])
        self.catalog.set_safe_mode(False)
        self.assertEqual(self.media.page(self.key, 0, 15)["total"], 8)

    def test_classification_never_uses_a_filename_whitelist(self):
        self.assertEqual(policy.classification({"tags": ["graphic gore"]}, {}, "kr2-DC_sky"), "restricted")
        self.assertEqual(policy.classification({"version_rating": "explicit"}, {}), "restricted")
        self.assertEqual(policy.classification({"red": True, "tags": ["photography"]}, {}), "allowed")
        self.assertEqual(policy.classification({}, {}, "analysis.pt"), "allowed")
        self.assertEqual(policy.classification({}, {}, "art_porn_style.pt"), "restricted")

    def test_real_civitai_envelope(self):
        nested = {"id": 10, "meta": {"id": 10, "meta": options}}
        fields = example_generation(nested)
        self.assertEqual(fields["prompt"], options["prompt"])
        self.assertEqual(json.loads(fields["settings"])["cfgScale"], 0)
        self.assertEqual(json.loads(fields["settings"])["seed"], options["seed"])
        self.assertEqual(example_generation(nested | {"id": 9}), {})
        self.assertEqual(example_generation({"meta": {"id": 10, "meta": None}}), {})
        self.assertEqual(import_json(json.dumps(nested).encode())[0], fields)

    def test_real_metadata_absence_does_not_invent_settings(self):
        self.assertEqual(example_generation({"meta": None, "metadata": {"size": 500, "hash": "abc"},
                                             "width": 500, "height": 600}), {})
        self.assertEqual(image_candidates(embedded("JPEG", "standard camera description")), [])
        self.assertEqual(image_candidates(b"RIFFaaaaWEBPEXIF\xff\xff\xff\xff"), [])

    def test_png_jpeg_webp_and_existing_files(self):
        for fmt in ("PNG", "JPEG", "WEBP"):
            raw = embedded(fmt, "été\nNegative prompt: wind\nSteps: 30, Sampler: euler, Schedule type: simple, CFG scale: 4")
            mid = self.media.add(self.key, raw)
            fields = self.media.generation(self.key, mid)
            self.assertEqual(fields["prompt"], "été", fmt)
            self.assertIn("CFG scale: 4", fields["settings"])
            self.assertEqual(fields["negative_prompt"], "wind")
            with self.catalog.connection(write=True) as db:
                db.execute("UPDATE media SET remote_generation='{}',details='{}' WHERE id=?", (mid,))
            self.assertEqual(self.media.generation(self.key, mid), fields)

    def test_sampler_custom_and_settings_without_prompt(self):
        graph = {
            "1": {"class_type": "CLIPTextEncode", "inputs": {"text": "lights"}},
            "2": {"class_type": "BasicGuider", "inputs": {"conditioning": ["1", 0]}},
            "3": {"class_type": "KSamplerSelect", "inputs": {"sampler_name": "euler"}},
            "4": {"class_type": "BasicScheduler", "inputs": {"scheduler": "simple", "steps": 27}},
            "5": {"class_type": "RandomNoise", "inputs": {"noise_seed": 5}},
            "6": {"class_type": "SamplerCustomAdvanced", "inputs": {"guider": ["2", 0], "sampler": ["3", 0],
                  "noise": ["5", 0], "sigmas": ["4", 0]}}}
        fields = example_generation({"meta": {"comfy": json.dumps(graph)}})
        self.assertEqual(fields["prompt"], "lights")
        self.assertEqual(json.loads(fields["settings"])["scheduler"], "simple")
        del graph["1"]
        fields = import_json(json.dumps(graph).encode())[0]
        self.assertNotIn("prompt", fields)
        self.assertEqual(json.loads(fields["settings"])["noise_seed"], 5)

    async def test_old_gallery_without_ids_is_enriched_by_exact_image(self):
        self.svc.record(self.key, remote, [photo | {"id": None, "meta": {"seed": 7}},
                        photo | {"id": 20, "url": "https://image.civitai.com/test/other/a.jpg"}], "", "version")
        first, second = self.media.page(self.key, 0, 15)["items"]
        self.media.change(self.key, first["id"], action="generation", value={"prompt": "", "negative_prompt": "local"})
        async def fetch(session, url):
            if "model-versions" in url:
                return {"id": 42, "modelId": 5, "images": [photo | {"id": None, "meta": {"steps": 16}}]}
            return {"items": [photo | {"url": photo["url"].replace("width=300", "original=true"),
                                       "meta": {"id": 10, "meta": options}},
                              photo | {"id": 20, "url": second["url"], "modelVersionIds": [77], "meta": options},
                              photo | {"id": 40, "url": "https://image.civitai.com/test/third/a.jpg", "meta": options}]}
        with patch.object(self.svc, "json", fetch):
            self.assertEqual((await self.svc.recover(self.key, first["id"], None, False))["updated"], 1)
            self.assertEqual((await self.svc.enrich(self.key))["updated"], 0)
        values = self.media.generation_sources(self.key, first["id"])
        self.assertEqual(values["values"]["prompt"], "")
        self.assertEqual(values["values"]["negative_prompt"], "local")
        self.assertEqual(values["automatic"]["prompt"], options["prompt"])
        self.assertEqual(values["remote_id"], "10")
        self.assertEqual(self.media.generation(self.key, second["id"]), {})
        self.assertEqual(self.media.read(self.key, second["id"])["remote_id"], "20")
        self.assertEqual(self.media.page(self.key, 0, 15)["total"], 2)

    async def test_older_example_not_in_first_page(self):
        self.svc.record(self.key, remote, [photo], "", "version")
        mid = self.media.page(self.key, 0, 15)["items"][0]["id"]
        replies = [{"id": 42}, {"items": []}, {"items": [photo | {"meta": {"id": 10, "meta": options}}]}]
        with patch.object(self.svc, "json", side_effect=replies) as lookup:
            self.assertEqual((await self.svc.enrich(self.key))["updated"], 1)
            self.assertIn("imageId=10", lookup.call_args.args[1])
        self.assertEqual(self.media.generation(self.key, mid)["prompt"], options["prompt"])

    async def test_recheck_uses_url_for_version_examples(self):
        self.svc.record(self.key, {"version_id": "42", "model_id": "5"}, [photo], "", "version")
        self.catalog.set_safe_mode(True)
        version = {"id": 42, "modelId": 5, "nsfwLevel": 15, "images": [
            {"url": photo["url"].replace("width=300", "original=true"), "nsfwLevel": 8}]}
        with patch.object(self.svc, "json", side_effect=[version, {"id": 5, "nsfwLevel": 15}]):
            self.assertTrue(await self.svc.reclassify(self.key))
        self.assertEqual(self.media.page(self.key, 0, 15)["total"], 0)

    async def test_no_id_conflict_or_offline_access(self):
        self.svc.record(self.key, remote, [photo], "", "version")
        mid = self.media.page(self.key, 0, 15)["items"][0]["id"]
        bad = photo | {"url": "https://image.civitai.com/test/unrelated/a.jpg", "meta": options}
        with patch.object(self.svc, "json", return_value={"items": [bad]}):
            with self.assertRaises(RemoteError):
                await self.svc.recover(self.key, mid, None, False)
        self.assertEqual(self.media.generation(self.key, mid), {})
        self.assertEqual(self.svc.metadata_keys(), [self.key])
        self.catalog.edit(self.key, {"offline": True})
        self.assertEqual(self.svc.metadata_keys(), [])
        self.assertFalse(self.media.generation_sources(self.key, mid)["online"])
        with patch.object(self.svc, "session", side_effect=AssertionError):
            with self.assertRaises(RemoteError):
                await self.svc.enrich(self.key)

    async def test_import_image_inspection_and_batch_route(self):
        self.svc.record(self.key, remote, [photo], "", "version")
        mid = self.media.page(self.key, 0, 15)["items"][0]["id"]
        base = f"/sml-lora/cards/{self.key}"
        headers = {"X-SML-Studio": "1"}
        async with TestClient(TestServer(studio.ServiceTest().studio_app(self.catalog))) as http:
            response = await http.post(base + f"/media/{mid}/inspect?image=1", headers=headers,
                                       data=embedded("WEBP", "mountains\nSteps: 22"))
            self.assertEqual((await response.json())["candidates"][0]["prompt"], "mountains")
            self.assertEqual(self.media.generation(self.key, mid), {})
            self.assertEqual(await (await http.get("/sml-lora/civitai/metadata")).json(), {"keys": [self.key]})
            with patch.object(Civitai, "json", side_effect=[{"id": 42}, {"items": [photo | {"meta": options}]}]):
                response = await http.post(base + "/metadata", headers=headers, json={})
            self.assertEqual((await response.json())["updated"], 1)
            payload = await (await http.get(base + f"/media/{mid}/sources")).json()
            self.assertEqual(payload["values"]["prompt"], "evening light")
