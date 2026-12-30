"""Snapshot original media that has no meeting or training record yet."""
from __future__ import annotations

import os
from pathlib import Path, PureWindowsPath
import re
import shutil
import stat

from backend.snapshot_media import file_digest
from backend.source_audio import SUPPORTED_MEDIA_FORMATS, is_source_audio_temp_segment_name


def _eligible(name: str) -> bool:
    return (
        not name.startswith(".")
        and Path(name).suffix.lower() in SUPPORTED_MEDIA_FORMATS
        and not is_source_audio_temp_segment_name(name)
    )


def _check_name(name: str) -> None:
    if (not isinstance(name, str) or not _eligible(name)
            or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
            or PureWindowsPath(name).name != name
            or (os.path.isreserved(name) if hasattr(os.path, "isreserved")
                else PureWindowsPath(name).is_reserved())):
        raise ValueError("未關聯影音檔名無效")


def original_files(directory):
    if directory is None or not Path(directory).exists():
        return
    for path in Path(directory).iterdir():
        if _eligible(path.name) and stat.S_ISREG(path.lstat().st_mode) and not path.is_symlink():
            yield path


def snapshot_retained(directory, archive, entries, archived_sources):
    linked = {Path(e["source_path"]).resolve() for e in entries if e.get("category") == "source_media"}
    retained = []
    for path in sorted(original_files(directory)):
        if path.resolve() in linked:
            continue
        _check_name(path.name)
        size = path.stat().st_size
        digest = file_digest(path)
        if re.fullmatch("[0-9a-f]{64}", path.stem) and path.stem != digest:
            raise ValueError("未關聯影音內容與來源雜湊不符")
        arcname = archived_sources.get(digest)
        if arcname is None:
            arcname = f"source_media/{digest[:2]}/{digest}{path.suffix.lower()}"
            archive.write(path, arcname)
            archived_sources[digest] = arcname
            entries.append({"category": "source_media", "archive_path": arcname,
                            "source_path": str(path), "sha256": digest, "bytes": size})
        retained.append({"name": path.name, "archive_path": arcname, "sha256": digest})
    return retained


def validate_retained(manifest):
    rows = manifest.get("retained_sources", [])
    if not isinstance(rows, list):
        raise ValueError("未關聯影音清單無效")
    if not rows:
        return []
    entries = {e["archive_path"]: e["sha256"] for e in manifest["entries"]
               if e["category"] == "source_media"}
    seen = set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("未關聯影音項目無效")
        name, arcname, digest = row["name"], row["archive_path"], row["sha256"]
        _check_name(name)
        if (name.casefold() in seen or not isinstance(arcname, str)
                or not re.fullmatch(r"source_media/[0-9a-f]{2}/[0-9a-f]{64}\.[a-z0-9]+", arcname)
                or entries.get(arcname) != digest or Path(arcname).stem != digest):
            raise ValueError("未關聯影音檔名重複或來源不符")
        seen.add(name.casefold())
    return rows


def restore_retained(manifest, target: Path, directory: Path) -> int:
    count = 0
    for row in validate_retained(manifest):
        destination = directory / row["name"]
        if destination.exists():
            if file_digest(destination) != row["sha256"]:
                raise ValueError("未關聯影音與已還原的來源檔衝突")
            continue
        with (target / row["archive_path"]).open("rb") as src, destination.open("xb") as dst:
            shutil.copyfileobj(src, dst)
        if file_digest(destination) != row["sha256"]:
            raise ValueError("未關聯影音還原校驗失敗")
        count += 1
    return count
