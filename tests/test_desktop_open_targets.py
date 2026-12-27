from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from gui import open_targets


class OpenTargetTests(unittest.TestCase):
    def test_windows_uses_registered_application_for_file_and_folder(self):
        with TemporaryDirectory() as tmp, patch.object(open_targets.sys, "platform", "win32"), \
             patch.object(open_targets.os, "startfile", create=True) as start:
            file = Path(tmp) / "會議 記錄.md"
            file.touch()
            open_targets.open_path(file)
            start.assert_called_once_with(str(file))
            open_targets.open_path(tmp, folder=True)
            start.assert_called_with(tmp)
            start.side_effect = OSError("no application")
            with self.assertRaisesRegex(ValueError, "手動開啟"):
                open_targets.open_path(file)

    def test_missing_folder_never_launches_an_application(self):
        with TemporaryDirectory() as tmp, patch.object(open_targets.os, "startfile", create=True) as start, \
             patch.object(open_targets.subprocess, "run") as run:
            for path in (None, Path(tmp) / "missing"):
                with self.assertRaisesRegex(ValueError, "錄音資料夾"):
                    open_targets.open_path(path, folder=True)
            start.assert_not_called()
            run.assert_not_called()

    def test_platform_openers_report_nonzero_exit(self):
        with TemporaryDirectory() as tmp, patch.object(open_targets.subprocess, "run") as run:
            for platform, program in (("darwin", "open"), ("linux", "xdg-open")):
                with self.subTest(platform=platform), patch.object(open_targets.sys, "platform", platform):
                    run.side_effect = subprocess.CalledProcessError(1, program)
                    with self.assertRaisesRegex(ValueError, "手動開啟"):
                        open_targets.open_path(tmp, folder=True)
                    run.assert_called_with([program, tmp], check=True)

    def test_url_errors_have_safe_manual_fallback(self):
        url = "https://example.invalid/history"
        with patch.object(open_targets.webbrowser, "open") as launch:
            for invalid in ("", "file:///a", "https://user@example.invalid", url + "?token=example",
                            "https://example.invalid:bad", "https://[", "http://"):
                with self.assertRaises(ValueError):
                    open_targets.open_upload_page(invalid)
            launch.assert_not_called()
            launch.side_effect = [False, OSError("missing browser"), True]
            for _ in range(2):
                with self.assertRaises(ValueError) as failure:
                    open_targets.open_upload_page(url)
                self.assertIn(url, str(failure.exception))
            open_targets.open_upload_page(url)
            launch.assert_called_with(url)
