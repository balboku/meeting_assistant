"""Shared path checks for files that must not be reached through links."""
import os
from pathlib import Path
import stat


def is_direct_path(path: Path) -> bool:
    """Allow Windows 8.3 aliases without treating links as ordinary files."""
    if not path.is_absolute() or ".." in path.parts:
        return False
    resolved = path.resolve()
    if path == resolved:
        return True
    if (os.name != "nt" or "~" not in str(path)
            or path.anchor.casefold() != resolved.anchor.casefold()
            or len(path.parts) != len(resolved.parts)):
        return False

    # resolve() expands short names as well as following links. Check the
    # original components without following links, including aliased parents.
    for given, actual in zip((path, *path.parents), (resolved, *resolved.parents)):
        if given == actual:
            break
        renamed = given.name.casefold() != actual.name.casefold()
        try:
            info = given.lstat()
        except FileNotFoundError:
            if renamed:  # A new destination may only have a literal suffix.
                return False
            continue
        if info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            return False
        if renamed and ("~" not in given.name or not os.path.samestat(info, actual.lstat())):
            return False
    return True
