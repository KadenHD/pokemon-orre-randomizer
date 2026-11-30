"""Spinda skin authoring and existing-party HD cache migration regressions."""
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image

from orre_randomizer import hd_spinda_face as face
from orre_randomizer import hd_spinda_diagram as diagram
from orre_randomizer import hd_spinda_paint as paint
from orre_randomizer import play_folders as folders
from orre_randomizer.hd_packs import PACKS, PackStore


def donor(skin=(239, 219, 206)):
    result = Image.new("RGBA", (512, 512), (222, 193, 178, 255))
    result.putpixel((256, 128), (*skin, 255))
    result.paste((247, 36, 70, 255), face.PAINT_CROP)
    return result


class SpindaPaintTests(unittest.TestCase):
    def test_reference_uses_donor_specific_cream_at_the_same_scaled_UV(self):
        for skin in ((239, 219, 215), (239, 219, 206)):
            for scale in (1, 2):
                with self.subTest(skin=skin, scale=scale):
                    image = Image.new("RGBA", (512 * scale, 512 * scale), (204, 180, 174, 255))
                    image.putpixel((256 * scale, 128 * scale), (*skin, 255))
                    self.assertEqual(paint.sample_skin_rgb(image), skin)
                    recipe = paint.skin_reference_recipe(image)
                    self.assertEqual(recipe["reference_at512"], [256, 128])
                    self.assertEqual(recipe["sampled_RGB"], list(skin))

    def test_face_reauthors_the_background_and_stamp_boundary_together(self):
        image = donor()
        background, raw = face.author_paint(image)
        legacy = image.copy()
        legacy.putpixel((256, 128), image.getpixel((0, 0)))
        old_background, old_raw = face.author_paint(legacy)
        words, old_words = face._words(raw), face._words(old_raw)
        self.assertEqual(background, face._rgb565((239, 219, 206)))
        self.assertNotEqual(background, old_background)
        self.assertEqual(words[0], background)
        self.assertNotEqual(words[56 * 128 + 8], old_words[56 * 128 + 8])
        self.assertEqual(words[64 * 128 + 58], old_words[64 * 128 + 58])
        self.assertEqual(len(raw), 32768)

    def test_diagram_changes_its_skin_and_applies_the_native_rare_recipe_once(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            donor().save(root / diagram.DONOR)
            normal, normal_sources = diagram.render_spinda_diagram_layer(
                {"layer": "background", "shiny": False}, {"colosseum": root})
            rare, rare_sources = diagram.render_spinda_diagram_layer(
                {"layer": "background", "shiny": True}, {"colosseum": root})
            self.assertEqual(normal.pixelColor(20, 20).getRgb(), (239, 219, 206, 255))
            route, gain = diagram.RECIPE
            rgb = (239, 219, 206, 255)
            expected = tuple(min(255, (rgb[route[i]] * (gain[i] + 1) + 64) // 128) for i in range(3))
            self.assertEqual(rare.pixelColor(20, 20).getRgb(), (*expected, 255))
            self.assertEqual(normal.pixelColor(0, 0).alpha(), 0)
            self.assertEqual(normal_sources[0]["skin_reference"]["sampled_RGB"], [239, 219, 206])
            self.assertEqual(rare_sources[0]["skin_reference"], normal_sources[0]["skin_reference"])

    def test_existing_native_schema_one_guides_rebuild_into_a_new_HD_cache(self):
        from tests.test_hd_spinda_face import assets
        from orre_randomizer.engine.dna_spinda_face_hd import bridge_profile
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            seed = root / "seed"; seed.mkdir()
            native_face, native_stamp, _ = assets(seed)
            party = root / "Party"
            textures = party / "Textures"; textures.mkdir(parents=True)
            (textures / "orre-overlays-v2.json").write_text('{"schema":2}')
            refs = textures / "NativeReferences/SpindaFace"
            refs.parent.mkdir()
            with patch.object(face, "_capture_references", return_value=(
                    {"native-face.bin": native_face, "native-stamp.bin": native_stamp}, bridge_profile())):
                face.capture_native_face_assets(root / "not-opened.iso", refs)
            before_refs = {path.name: path.read_bytes() for path in refs.iterdir()}
            shared = root / "Shared"
            for pack in PACKS.values():
                location = shared / "TexturePacks" / pack.key
                (location / "Textures").mkdir(parents=True)
                (location / "installed.json").write_text('{}')
            donor().save(shared / "TexturePacks" / PACKS["colosseum"].key / "Textures" / face.DONOR)
            plan = {"schema": 2, "game": "colosseum", "required_packs": [], "assets": []}
            data = {"game": "colosseum", "game_id": "GC6P01", "shared": str(shared), "packs": {},
                    "features": {"overlays": plan, "spinda_face": {"reference_manifest_sha256":
                        hashlib.sha256(before_refs["native-face-assets.json"]).hexdigest()}}}
            def overlays(_native, destination, **_kwargs):
                destination.mkdir(parents=True)
                return {"schema": 2, "hd_ready": True, "texture_count": 0, "files": []}
            empty = {"files": {}, "assets": [], "active": False}
            with ExitStack() as stack:
                stack.enter_context(patch.object(face, "_capture_references", side_effect=AssertionError("Do not reopen source ROM")))
                stack.enter_context(patch.object(PackStore, "installed", return_value=True))
                stack.enter_context(patch("orre_randomizer.hd_overlays.native_asset_manifest", return_value=plan))
                stack.enter_context(patch("orre_randomizer.hd_overlays.prepare_hd_overlays", side_effect=overlays))
                stack.enter_context(patch("orre_randomizer.hd_hud.hud_recipes", return_value={}))
                stack.enter_context(patch("orre_randomizer.hd_hud.prepare_hud_overlays", return_value=empty))
                stack.enter_context(patch("orre_randomizer.hd_extra_portraits.prepare_extra_portrait_overlays", return_value=empty))
                stack.enter_context(patch("orre_randomizer.hd_form_materials.material_recipes", return_value={}))
                stack.enter_context(patch("orre_randomizer.hd_form_materials.prepare_form_materials", return_value=empty))
                with patch.object(folders, "HD_CACHE_REVISION", 8), \
                     patch.object(paint, "SKIN_REFERENCE_AT512", (0, 0)), \
                     patch.object(paint, "PAINT_RECIPE_REVISION", 1):
                    previous = folders.prepare_custom_hd(party, data)
                current = folders.prepare_custom_hd(party, data)
                again = folders.prepare_custom_hd(party, data)
            self.assertGreater(folders.HD_CACHE_REVISION, 8)
            self.assertNotEqual(previous["directory"], current["directory"])
            self.assertEqual(current["directory"], again["directory"])
            old_assets = face.FaceAssets(Path(previous["directory"]) / "SpindaFace")
            new_assets = face.FaceAssets(Path(current["directory"]) / "SpindaFace")
            self.assertEqual(old_assets.manifest["background_rgb565"], face._rgb565((222, 193, 178)))
            self.assertEqual(new_assets.manifest["background_rgb565"], face._rgb565((239, 219, 206)))
            self.assertEqual(face.ASSET_SCHEMA, 1)
            self.assertEqual(json.loads(before_refs["native-face-assets.json"])["schema"], 1)
            self.assertEqual({path.name: path.read_bytes() for path in refs.iterdir()}, before_refs)
            self.assertEqual((Path(current["directory"]) / "SpindaFace/native-face.bin").read_bytes(), native_face)
            self.assertEqual((Path(current["directory"]) / "SpindaFace/native-stamp.bin").read_bytes(), native_stamp)
