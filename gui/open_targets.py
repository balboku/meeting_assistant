"""Native open actions shared by the two desktop clients."""
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlsplit
import webbrowser


def open_path(path, *, folder=False):
    """Open an existing local target with its registered application."""
    label = "錄音資料夾" if folder else "會議記錄"
    if not path:
        raise ValueError(f"尚無可開啟的{label}，請先確認儲存已完成。")
    target = Path(path).absolute()
    try:
        exists = target.is_dir() if folder else target.is_file()
        if not exists:
            raise ValueError(f"找不到{label}，請確認路徑及存取權限：\n{target}")
        if sys.platform == "win32":
            os.startfile(str(target))
        else:
            opener = "open" if sys.platform == "darwin" else "xdg-open"
            subprocess.run([opener, str(target)], check=True)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(f"無法開啟{label}，請手動開啟以下路徑：\n{target}") from exc


def open_upload_page(url):
    """Accept a site address, never a command or a credential-bearing login URL."""
    try:
        parsed = urlsplit(url)
        valid = (parsed.scheme in ("http", "https") and parsed.hostname and
                 parsed.username is None and not parsed.query and not parsed.fragment
                 and not any(c.isspace() or c == "\\" for c in url) and parsed.port != 0)
    except ValueError:
        valid = False
    if not valid:
        raise ValueError("請使用以 http:// 或 https:// 開頭的會議首頁網址，不要附加登入憑證或查詢參數。")
    try:
        if webbrowser.open(url):
            return
    except (OSError, webbrowser.Error):
        pass
    raise ValueError(f"無法啟動瀏覽器，請手動貼上以下網址開啟上傳頁：\n{url}")
