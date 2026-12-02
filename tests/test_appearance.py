import unittest
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from universal_scraper_builder.core.appearance import (PRESETS,validate_appearance,contrast,foreground,contrast_warnings)
from universal_scraper_builder.core.preferences import Preferences,validate_preferences,save_preferences,load_preferences

class AppearanceTests(unittest.TestCase):
    def test_old_settings(self):
        p=validate_preferences({"workers":3})
        self.assertEqual(p.appearance_mode,"System")
        self.assertEqual(p.workers,3)

    def test_presets(self):
        for mode,colors in PRESETS.items():
            self.assertEqual(validate_appearance(mode,colors,10),colors)

    def test_invalid_color(self):
        colors=dict(PRESETS["Dark"],text="red;")
        with self.assertRaises(ValueError):
            validate_appearance("Custom",colors,10)

    def test_missing_color(self):
        with self.assertRaises(ValueError):
            validate_appearance("Custom",{},10)

    def test_unknown_mode(self):
        with self.assertRaises(ValueError):
            validate_appearance("Other",PRESETS["Dark"],10)

    def test_font_bounds(self):
        for size in (8,19,True):
            with self.assertRaises(ValueError):
                validate_appearance("Dark",PRESETS["Dark"],size)

    def test_contrast(self):
        self.assertAlmostEqual(contrast("#FFFFFF","#000000"),21)
        self.assertAlmostEqual(contrast("#FFFFFF","#FFFFFF"),1)

    def test_foreground(self):
        self.assertEqual(foreground("#FFFFFF"),"#000000")
        self.assertEqual(foreground("#000000"),"#FFFFFF")

    def test_warning(self):
        self.assertTrue(contrast_warnings(dict(PRESETS["Dark"],text="#20242B")))

    def test_roundtrip(self):
        with TemporaryDirectory() as tmp:
            path=Path(tmp)/"preferences.json"
            p=replace(Preferences(),appearance_mode="Custom",appearance_colors=dict(PRESETS["Midnight"]),font_size=13,workers=2)
            save_preferences(path,p)
            self.assertEqual(load_preferences(path),(p,""))

    def test_independent_defaults(self):
        a,b=Preferences(),Preferences()
        a.appearance_colors["text"]="#000000"
        self.assertNotEqual(a.appearance_colors,b.appearance_colors)

    def test_normalization(self):
        colors=dict(PRESETS["Dark"],text="#abcdef")
        self.assertEqual(validate_appearance("Custom",colors,10)["text"],"#ABCDEF")
