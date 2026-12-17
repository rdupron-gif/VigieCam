"""Tests du cœur métier (sans interface graphique).

    python -m unittest discover -s tests -v
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vigiecam import brands, layouts, rtsp, secrets  # noqa: E402
from vigiecam.config import Store  # noqa: E402
from vigiecam.models import MAX_TILES, Camera, Settings  # noqa: E402


def cam(**kwargs) -> Camera:
    base = dict(name="Test", brand="hikvision", host="192.168.1.50", port=554,
                username="admin", password="Passw0rd")
    base.update(kwargs)
    return Camera(**base)


class UrlTests(unittest.TestCase):
    def test_hikvision_main_and_sub(self) -> None:
        self.assertEqual(cam().url(),
                         "rtsp://admin:Passw0rd@192.168.1.50:554/Streaming/Channels/101")
        self.assertEqual(cam(stream="sub", channel=2).url(),
                         "rtsp://admin:Passw0rd@192.168.1.50:554/Streaming/Channels/202")

    def test_dahua_channel_and_subtype(self) -> None:
        url = cam(brand="dahua", channel=3, stream="sub").url()
        self.assertEqual(url, "rtsp://admin:Passw0rd@192.168.1.50:554/cam/realmonitor?channel=3&subtype=1")

    def test_tapo_streams(self) -> None:
        self.assertTrue(cam(brand="tapo").url().endswith("/stream1"))
        self.assertTrue(cam(brand="tapo", stream="sub").url().endswith("/stream2"))

    def test_reolink_zero_padded_channel(self) -> None:
        self.assertTrue(cam(brand="reolink", channel=2).url().endswith("/h264Preview_02_main"))

    def test_geovision_three_digits(self) -> None:
        # Port à 0 → le port par défaut de la marque (8554) s'applique.
        self.assertTrue(cam(brand="geovision", port=0).url().endswith(":8554/CH001.sdp"))

    def test_special_characters_in_password(self) -> None:
        url = cam(password="p@ss:word/1").url()
        # Les caractères structurants sont échappés, l'URL reste analysable.
        from urllib.parse import urlsplit
        parts = urlsplit(url)
        self.assertEqual(parts.hostname, "192.168.1.50")
        self.assertEqual(parts.port, 554)
        self.assertEqual(parts.path, "/Streaming/Channels/101")
        self.assertIn("p%40ss%3Aword%2F1", url)

    def test_no_credentials(self) -> None:
        self.assertEqual(cam(username="", password="").url(),
                         "rtsp://192.168.1.50:554/Streaming/Channels/101")

    def test_host_with_inline_port(self) -> None:
        c = cam(host="192.168.1.60:8554", port=554)
        self.assertIn("@192.168.1.60:8554/", c.url())

    def test_custom_url_placeholders(self) -> None:
        c = cam(brand="custom", custom_url="rtsp://{user}:{password}@{host}:{port}/live/ch{channel}")
        self.assertEqual(c.url(), "rtsp://admin:Passw0rd@192.168.1.50:554/live/ch1")

    def test_custom_url_passthrough(self) -> None:
        c = cam(brand="custom", custom_url="rtsp://10.0.0.9:554/stream1")
        self.assertEqual(c.url(), "rtsp://10.0.0.9:554/stream1")

    def test_mask_credentials(self) -> None:
        masked = rtsp.mask_credentials(cam().url())
        self.assertNotIn("Passw0rd", masked)
        self.assertIn("admin:••••@", masked)

    def test_validation(self) -> None:
        self.assertEqual(rtsp.validate(cam()), [])
        self.assertTrue(rtsp.validate(cam(host="", name="")))


class BrandTests(unittest.TestCase):
    def test_every_brand_has_paths(self) -> None:
        for brand in brands.BRANDS:
            if brand.is_custom:
                continue
            self.assertTrue(brand.main_path.startswith("/"), brand.key)
            if brand.sub_path:
                self.assertTrue(brand.sub_path.startswith("/"), brand.key)

    def test_known_keys(self) -> None:
        for key in ("hikvision", "dahua", "tapo", "reolink", "uniview", "axis", "custom"):
            self.assertEqual(brands.get(key).key, key)
        self.assertEqual(brands.get("inconnu").key, brands.CUSTOM_KEY)


class SecretTests(unittest.TestCase):
    def test_roundtrip(self) -> None:
        for value in ("", "simple", "p@ss w0rd/!:#é", "a" * 200):
            self.assertEqual(secrets.unprotect(secrets.protect(value)), value)

    def test_stored_value_hides_password(self) -> None:
        token = secrets.protect("MonMotDePasse")
        self.assertNotIn("MonMotDePasse", token)
        self.assertTrue(token.startswith(secrets.PREFIX_DPAPI) or token.startswith(secrets.PREFIX_PLAIN))


class StoreTests(unittest.TestCase):
    def test_save_and_load(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            store = Store(path=path)
            store.add(cam(name="Entrée", password="s3cret"))
            store.add(cam(name="Jardin", brand="tapo", password="autre"))
            store.settings.layout = "3 × 3"
            self.assertTrue(store.save())
            self.assertNotIn("s3cret", path.read_text(encoding="utf-8"))

            reloaded = Store.load(path)
            self.assertEqual([c.name for c in reloaded.sorted_cameras()], ["Entrée", "Jardin"])
            self.assertEqual(reloaded.get(reloaded.cameras[0].id).password, "s3cret")
            self.assertEqual(reloaded.settings.layout, "grid-3x3")

    def test_ordering_and_removal(self) -> None:
        store = Store(path=Path(tempfile.gettempdir()) / "unused.json")
        a = store.add(cam(name="A"))
        b = store.add(cam(name="B"))
        self.assertEqual([c.name for c in store.sorted_cameras()], ["A", "B"])
        store.move(b.id, -1)
        self.assertEqual([c.name for c in store.sorted_cameras()], ["B", "A"])
        store.remove(a.id)
        self.assertEqual([c.name for c in store.sorted_cameras()], ["B"])

    def test_settings_layout_keys(self) -> None:
        self.assertEqual(Settings(layout="grid-3x3").arrangement.leaves, 9)
        self.assertEqual(Settings(layout="big-left-2").arrangement.leaves, 3)
        # Ancienne valeur (libellé de grille) toujours acceptée.
        self.assertEqual(Settings(layout="3 × 3").arrangement.key, "grid-3x3")
        self.assertEqual(Settings(layout="inexistant").arrangement.key, layouts.DEFAULT_KEY)

    def test_mosaic_state_round_trip(self) -> None:
        settings = Settings(layout="big-left-2", mosaic_state={"big-left-2": ["AAA=", "BBB="]})
        restored = Settings.from_dict(settings.to_dict())
        self.assertEqual(restored.layout, "big-left-2")
        self.assertEqual(restored.mosaic_state, {"big-left-2": ["AAA=", "BBB="]})

    def test_mosaic_state_is_sanitised(self) -> None:
        restored = Settings.from_dict(
            {
                "layout": "3 × 2",
                "mosaic_state": {"3 × 2": ["AAA="], "inconnu": "pas une liste", "grid-2x2": ["BBB="]},
            }
        )
        self.assertEqual(restored.layout, "grid-3x2")
        self.assertEqual(restored.mosaic_state, {"grid-3x2": ["AAA="], "grid-2x2": ["BBB="]})

    def test_corrupt_file_is_tolerated(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "config.json"
            path.write_text("{ pas du json", encoding="utf-8")
            store = Store.load(path)
            self.assertEqual(store.cameras, [])


class ArrangementTests(unittest.TestCase):
    """Les dispositions décrites dans `layouts` (arbres de séparateurs)."""

    def test_keys_are_unique(self) -> None:
        self.assertEqual(len(set(layouts.keys())), len(layouts.ARRANGEMENTS))

    def test_each_arrangement_fits_the_tile_pool(self) -> None:
        for arrangement in layouts.ARRANGEMENTS:
            self.assertGreaterEqual(arrangement.leaves, 1, arrangement.key)
            self.assertLessEqual(arrangement.leaves, MAX_TILES, arrangement.key)
            self.assertEqual(
                layouts.count_leaves(arrangement.tree), arrangement.leaves, arrangement.key
            )

    def test_splitters_count(self) -> None:
        # Une grille 2 × 2 : une rangée de colonnes par ligne, soit trois nœuds.
        self.assertEqual(layouts.count_splitters(layouts.grid(2, 2)), 3)
        self.assertEqual(layouts.count_splitters(layouts.get("grid-1x1").tree), 0)
        self.assertEqual(layouts.count_splitters(layouts.get("big-left-2").tree), 2)

    def test_grid_shapes(self) -> None:
        self.assertEqual(layouts.get("grid-3x2").leaves, 6)
        self.assertEqual(layouts.get("grid-4x4").leaves, 16)
        self.assertEqual(layouts.get("big-left-4").leaves, 5)

    def test_unknown_key_falls_back(self) -> None:
        self.assertEqual(layouts.get("n'importe quoi").key, layouts.DEFAULT_KEY)
        self.assertEqual(layouts.get("2 × 2").key, layouts.DEFAULT_KEY)

    def test_split_validates_its_children(self) -> None:
        with self.assertRaises(ValueError):
            layouts.Split("x", (layouts.Leaf(), layouts.Leaf()))
        with self.assertRaises(ValueError):
            layouts.Split("h", (layouts.Leaf(),))
        with self.assertRaises(ValueError):
            layouts.Split("h", (layouts.Leaf(), layouts.Leaf()), (1.0,))


if __name__ == "__main__":
    unittest.main(verbosity=2)
