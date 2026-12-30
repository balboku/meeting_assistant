import os
from pathlib import Path
import tempfile
import unittest

from backend.path_safety import is_direct_path


class DirectPathTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.folder = self.root / "Long backup directory"
        self.folder.mkdir()
        self.source = self.folder / "source.zip"
        self.source.touch()

    def test_direct_paths_and_literal_new_destination(self):
        self.assertTrue(is_direct_path(self.source))
        self.assertTrue(is_direct_path(self.folder / "new" / "copy.zip"))
        self.assertFalse(is_direct_path(Path("relative.zip")))
        self.assertFalse(is_direct_path(self.folder / ".." / "copy.zip"))

    def test_linked_source_or_destination_parent_is_not_an_alias(self):
        link = self.root / "BACKUP~1"
        try:
            link.symlink_to(self.folder, target_is_directory=True)
        except OSError as exc:
            if os.name != "nt" or exc.winerror != 1314:
                raise
            # A standard Windows runner may not have permission to make symlinks.
            import _winapi
            _winapi.CreateJunction(str(self.folder), str(link))
        self.assertFalse(is_direct_path(link / self.source.name))
        self.assertFalse(is_direct_path(link / "new" / "copy.zip"))

    @unittest.skipUnless(os.name == "nt", "Windows short names")
    def test_real_short_name_and_nested_junction(self):
        import ctypes
        import _winapi

        buf = ctypes.create_unicode_buffer(32768)
        size = ctypes.windll.kernel32.GetShortPathNameW(str(self.folder), buf, len(buf))
        self.assertTrue(0 < size < len(buf))
        short = Path(buf.value)
        if short == self.folder:
            self.skipTest("8.3 aliases disabled on this volume")
        self.assertTrue(is_direct_path(short / self.source.name))
        self.assertTrue(is_direct_path(short / "new" / "copy.zip"))

        target = self.root / "outside"
        target.mkdir()
        _winapi.CreateJunction(str(target), str(self.folder / "redirect"))
        self.assertFalse(is_direct_path(short / "redirect" / "copy.zip"))
