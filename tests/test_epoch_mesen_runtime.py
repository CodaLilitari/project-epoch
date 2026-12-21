"""Independent, small synthetic Mesen sessions. No game, process or ROM needed."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import errno
import hashlib
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import epoch_mesen_runtime as runtime


class StagingTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.cache = self.root / "external cache"
        self.source = self.root / "source"
        self.source.mkdir()
        self.first = self.root / "one" / "app"
        self.second = self.root / "two" / "app"
        self.version = self.cache / "2.1.1"
        self.settings = b"{}\n"
        (self.source / "settings.json").write_bytes(self.settings)
        (self.source / "Saves").mkdir()
        (self.source / "Saves" / "actual.srm").write_bytes(b"original battery")
        self.hashes = {}
        for name in runtime.PAYLOADS:
            data = ("synthetic " + name).encode()
            (self.source / name).write_bytes(data)
            self.hashes[name] = hashlib.sha256(data).hexdigest()
        self.enterContext(mock.patch.object(runtime, "PAYLOADS", self.hashes))
        self.enterContext(mock.patch.object(runtime, "SETTINGS_SHA256", hashlib.sha256(self.settings).hexdigest()))

    def stage(self, app):
        return runtime.stage_runtime(self.source, app, cache_root=self.cache)

    def test_two_sessions_share_only_protected_cache_files(self):
        exe = self.stage(self.first)
        self.assertEqual(exe, self.first / "Mesen.exe")
        with mock.patch.object(runtime, "_publish", side_effect=AssertionError("cache warm")):
            self.stage(self.second)
        self.assertEqual({p.name for p in self.version.iterdir()}, set(self.hashes))
        for name in self.hashes:
            a, b = self.first / name, self.second / name
            self.assertTrue(a.samefile(b))
            self.assertTrue(a.samefile(self.version / name))
            self.assertFalse(a.samefile(self.source / name))
            self.assertEqual(a.stat().st_nlink, 3)
            self.assertEqual(a.read_bytes(), (self.source / name).read_bytes())
            if os.name == "nt" or os.geteuid() != 0:
                with self.assertRaises(PermissionError):
                    with a.open("ab"):
                        self.fail("staged payload could be opened for append")
        self.assertFalse((self.first / "settings.json").samefile(self.second / "settings.json"))
        (self.first / "settings.json").write_bytes(b"new settings")
        (self.first / "Saves" / "only.srm").write_bytes(b"new battery")
        self.assertEqual((self.source / "settings.json").read_bytes(), self.settings)
        self.assertEqual((self.second / "settings.json").read_bytes(), self.settings)
        self.assertEqual(list((self.second / "Saves").iterdir()), [])
        self.assertEqual((self.source / "Saves" / "actual.srm").read_bytes(), b"original battery")
        self.assertTrue(self.first.resolve().is_relative_to(self.root.resolve()))
        shutil.rmtree(self.first)
        self.assertEqual((self.second / exe.name).stat().st_nlink, 2)

    def test_cache_publication_is_safe_across_concurrent_sessions(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            a, b = pool.map(self.stage, [self.first, self.second])
        self.assertTrue(a.samefile(b))
        self.assertEqual({p.name for p in self.version.iterdir()}, set(self.hashes))

    def test_existing_destination_preserved(self):
        self.first.mkdir(parents=True)
        sentinel = self.first / "Mesen.exe"
        sentinel.write_bytes(b"existing")
        with self.assertRaises(FileExistsError):
            self.stage(self.first)
        self.assertEqual(sentinel.read_bytes(), b"existing")
        self.assertFalse(self.cache.exists())

    def test_cache_corruption_never_reaches_next_session(self):
        self.stage(self.first)
        db = self.version / "MesenNesDB.txt"
        db.unlink()
        db.write_bytes(b"corrupt")
        runtime._protect(db)
        with self.assertRaisesRegex(ValueError, "cache SHA-256 mismatch"):
            self.stage(self.second)
        self.assertFalse(self.second.exists())
        self.assertEqual((self.first / db.name).read_bytes(), (self.source / db.name).read_bytes())

    def test_changed_source_rejected_even_with_warm_cache(self):
        self.stage(self.first)
        (self.source / "Mesen.exe").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "input SHA-256 mismatch"):
            self.stage(self.second)
        self.assertFalse(self.second.exists())
        self.assertEqual((self.first / "Mesen.exe").read_bytes(), b"synthetic Mesen.exe")

    def test_writable_cache_and_links_to_source_are_rejected(self):
        self.version.mkdir(parents=True)
        shared = self.version / "Mesen.exe"
        original = self.source / shared.name
        shared.write_bytes(original.read_bytes())
        with self.assertRaisesRegex(ValueError, "writable Mesen cache"):
            self.stage(self.first)
        shared.unlink()
        os.link(original, shared)
        with self.assertRaisesRegex(ValueError, "original Mesen installation"):
            self.stage(self.first)
        self.assertFalse(self.first.exists())

    def test_cross_device_failure_never_falls_back_to_copy(self):
        self.stage(self.first)
        with mock.patch.object(runtime.os, "link", side_effect=OSError(errno.EXDEV, "cross volume")):
            with self.assertRaisesRegex(OSError, "cross volume"):
                self.stage(self.second)
        self.assertFalse(self.second.exists())

    def test_nested_source_or_checkout_paths_rejected(self):
        with self.assertRaisesRegex(ValueError, "overlapping"):
            self.stage(self.source / "test-app")
        (self.root / ".git").mkdir()
        with self.assertRaisesRegex(ValueError, "outside any checkout"):
            self.stage(self.first)
        self.assertFalse(self.first.exists())

    def test_bad_settings_or_executable_not_published(self):
        settings = self.source / "settings.json"
        settings.write_bytes(b"drift")
        with self.assertRaisesRegex(ValueError, "input SHA-256 mismatch"):
            self.stage(self.first)
        settings.write_bytes(self.settings)
        (self.source / "Mesen.exe").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "input SHA-256 mismatch"):
            self.stage(self.first)
        self.assertFalse(self.first.exists())
        self.assertEqual(list(self.version.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
