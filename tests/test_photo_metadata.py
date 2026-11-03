"""Verify the real CLI rejects unsafe files even when index sizes match."""

import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

from PIL import Image, TiffImagePlugin

ROOT = Path(__file__).resolve().parents[1]


class PhotoMetadataTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.pool = self.root / "public/images/backgrounds"
        self.pool.mkdir(parents=True)
        (self.root / "scripts").mkdir()
        (self.root / "src/backgrounds").mkdir(parents=True)
        for script in ["background-photos.mjs", "check_photo_metadata.py"]:
            shutil.copy(ROOT / "scripts" / script, self.root / "scripts" / script)
        shutil.copy(ROOT / "src/backgrounds/config.ts", self.root / "src/backgrounds/config.ts")
        for name in ["default", "green-valley", "colorful-danxia"]:
            Image.new("RGB", (16, 16), (20, 30, 40)).save(self.pool / f"{name}.jpg")
        self.index = self.root / "src/backgrounds/generated.ts"
        self.assertEqual(self.cli("sync").returncode, 0)

    def cli(self, command, interpreter=None):
        return subprocess.run(
            ["node", "scripts/background-photos.mjs", command],
            cwd=self.root,
            env={**os.environ, "PHOTO_PYTHON": interpreter or sys.executable},
            capture_output=True,
            text=True,
            timeout=20,
        )

    def unsafe_photo(self, gps=False, xmp=False):
        exif = Image.Exif()
        exif[0x013B] = "synthetic-private-audit-value"
        if gps:
            zero = TiffImagePlugin.IFDRational(0)
            exif[0x8825] = {1: "N", 2: (zero,) * 3, 3: "E", 4: (zero,) * 3}
        options = {"xmp": b"synthetic-private-xmp"} if xmp else {"exif": exif}
        Image.new("RGB", (16, 16)).save(self.pool / "default.jpg", **options)

    def match_index_size(self):
        size = (self.pool / "default.jpg").stat().st_size
        text = self.index.read_text()
        text, count = re.subn(r"(id: 'default', bytes: )\d+", rf"\g<1>{size}", text)
        self.assertEqual(count, 1)
        self.index.write_text(text)

    def test_clean_check_is_read_only(self):
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        result = self.cli("check")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("EXIF/GPS/XMP clean", result.stdout)
        self.assertEqual(before, {p: p.read_bytes() for p in before})

    def test_gps_rejected_even_with_matching_index(self):
        self.unsafe_photo(gps=True)
        self.match_index_size()
        result = self.cli("check")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("GPS 4 fields", result.stderr)
        self.assertNotIn("synthetic-private-audit-value", result.stdout + result.stderr)

    def test_exif_without_gps_is_rejected(self):
        self.unsafe_photo()
        self.match_index_size()
        result = self.cli("check")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("EXIF 1 tags", result.stderr)

    def test_sync_rejects_unsafe_photo_without_rewriting_index(self):
        before = self.index.read_bytes()
        self.unsafe_photo(gps=True)
        result = self.cli("sync")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("metadata check failed", result.stderr)
        self.assertEqual(self.index.read_bytes(), before)

    def test_xmp_is_rejected(self):
        self.unsafe_photo(xmp=True)
        self.match_index_size()
        result = self.cli("check")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("XMP present", result.stderr)
        self.assertNotIn("synthetic-private-xmp", result.stdout + result.stderr)

    def test_corrupt_image_is_rejected(self):
        (self.pool / "default.jpg").write_bytes(b"not an image")
        result = self.cli("check")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("cannot verify image", result.stderr)

    def test_missing_interpreter_does_not_skip_verification(self):
        result = self.cli("check", str(self.root / "missing-python"))
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("could not run Python", result.stderr)


if __name__ == "__main__":
    unittest.main()
