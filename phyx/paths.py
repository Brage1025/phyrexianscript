"""Where ``bukð``, ``brøtjt`` and ``mɴyrx`` look on disk.

``bukð`` (cast) searches: the file that is casting, the working
directory, ``PHYX_PATH``, then the shipped standard library
(``phyx/lib``). A name without a suffix is tried as ``.phyx`` then
``.vphyx``.

``brøtjt`` (research) is a *read*. It searches the same places except
the standard library — herds are programs, not notes. The path is used
as written (no suffix guessing). Absolute paths are used as written.

``mɴyrx`` (spread) is a *write*. It never searches. A relative path is
resolved against the file that contains the sentence (the working
directory in the REPL). That keeps a short name from writing into
``phyx/lib`` or the first ``PHYX_PATH`` entry.

Safe mode does not use this search. ``brøtjt`` and ``mɴyrx`` are refused
by those verbs. ``classify_cast`` resolves ``bukð``: the shipped library,
or a ``.phyx`` / ``.vphyx`` file whose resolved path stays inside the
program directory. ``PHYX_PATH`` is not consulted.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

SUFFIXES = (".phyx", ".vphyx")


def stdlib_dir() -> Path:
    return Path(__file__).resolve().parent / "lib"


def search_dirs(base_dir: Path | str | None, *, include_stdlib: bool = True) -> list[Path]:
    seen: set[Path] = set()
    out: list[Path] = []

    def add(p: Path) -> None:
        try:
            key = p.resolve()
        except OSError:
            key = p
        if key in seen:
            return
        seen.add(key)
        out.append(p)

    if base_dir is not None:
        add(Path(base_dir))
    add(Path.cwd())
    for part in os.environ.get("PHYX_PATH", "").split(os.pathsep):
        if part.strip():
            add(Path(part.strip()))
    if include_stdlib:
        add(stdlib_dir())
    return out


def note_search_dirs(base_dir: Path | str | None) -> list[Path]:
    """Directories ``brøtjt`` searches. No ``phyx/lib``."""
    return search_dirs(base_dir, include_stdlib=False)


def resolve_cast(path_str: str, base_dir: Path | str | None) -> Path | None:
    """Return the file ``bukð`` should run, or ``None`` if it is not found."""
    raw = Path(path_str)
    if raw.is_absolute():
        return raw if raw.is_file() else None
    names = [path_str]
    if raw.suffix.lower() not in SUFFIXES:
        names.extend(path_str + s for s in SUFFIXES)
    for folder in search_dirs(base_dir):
        for name in names:
            cand = folder / name
            try:
                if cand.is_file():
                    return cand.resolve()
            except OSError:
                continue
    return None


def resolve_note(path_str: str, base_dir: Path | str | None) -> Path | None:
    """Return the UTF-8 note ``brøtjt`` should read, or ``None``."""
    raw = Path(path_str)
    if raw.is_absolute():
        return raw if raw.is_file() else None
    for folder in note_search_dirs(base_dir):
        cand = folder / raw
        try:
            if cand.is_file():
                return cand.resolve()
        except OSError:
            continue
    return None


def resolve_spread(path_str: str, base_dir: Path | str | None) -> Path:
    """Path ``mɴyrx`` writes. Relative names stay next to the program."""
    raw = Path(path_str)
    if raw.is_absolute():
        return raw
    root = Path(base_dir) if base_dir is not None else Path.cwd()
    return root / raw


SAFE_HINT = "run without --safe if you trust this program"
SAFE_CAST = "bukð may only cast the shipped library or files inside the program's folder in safe mode"
_CastKind = Literal["allowed", "missing", "refused"]


def _path_key(path: Path) -> str:
    return os.path.normcase(str(path))


def _within_resolved(child: Path, parent: Path) -> bool:
    """True when ``child`` is ``parent`` or a path inside it.

    Both arguments are already resolved. A sibling prefix (``proj`` and
    ``proj-evil``) is not inside.
    """
    child_key = _path_key(child)
    parent_key = _path_key(parent)
    if child_key == parent_key:
        return True
    return child_key.startswith(parent_key + os.sep)


def _resolve_dir(path: Path) -> Path | None:
    try:
        return path.resolve()
    except OSError:
        return None


def _safe_folders(base_dir: Path | str | None, root: Path, library: Path) -> list[Path]:
    """Directories ``bukð`` may search in safe mode. No ``PHYX_PATH``."""
    out: list[Path] = []
    seen: set[str] = set()

    def add(folder: Path) -> None:
        resolved = _resolve_dir(folder)
        if resolved is None:
            return
        key = _path_key(resolved)
        if key in seen:
            return
        if not (_within_resolved(resolved, root) or _within_resolved(resolved, library)):
            return
        seen.add(key)
        out.append(folder)

    if base_dir is not None:
        add(Path(base_dir))
    add(Path.cwd())
    add(library)
    return out


def _judge_candidate(cand: Path, root: Path, library: Path) -> tuple[str, Path | None]:
    """``allowed`` / ``refused`` / ``skip`` for one candidate. Does not read it."""
    resolved = _resolve_dir(cand)
    if resolved is None or not (_within_resolved(resolved, root) or _within_resolved(resolved, library)):
        return "refused", None
    try:
        if resolved.is_file() and resolved.suffix.lower() in SUFFIXES:
            return "allowed", resolved
        if resolved.is_file():
            return "refused", None
    except OSError:
        return "refused", None
    return "skip", None


def classify_cast(
    path_str: str,
    base_dir: Path | str | None,
    safe_root: Path,
) -> tuple[_CastKind, Path | None]:
    """Resolve ``bukð`` while safe mode is on.

    ``("allowed", path)`` is a ``.phyx`` / ``.vphyx`` file inside ``safe_root``
    or the shipped library. ``("refused", None)`` is an absolute path, a
    ``../`` escape, a symlink, or any other file that leaves those two
    places. ``("missing", None)`` was not found inside them. ``PHYX_PATH``
    is not searched. The file is not read.
    """
    library = _resolve_dir(stdlib_dir()) or stdlib_dir()
    root = _resolve_dir(safe_root) or safe_root
    raw = Path(path_str)
    if raw.is_absolute():
        candidates = [raw]
    else:
        names = [path_str]
        if raw.suffix.lower() not in SUFFIXES:
            names.extend(path_str + suffix for suffix in SUFFIXES)
        candidates = [folder / name for folder in _safe_folders(base_dir, root, library) for name in names]
    for cand in candidates:
        verdict, found = _judge_candidate(cand, root, library)
        if verdict == "allowed" and found is not None:
            return "allowed", found
        if verdict == "refused":
            return "refused", None
    return "missing", None


def safe_cast_hint(path_str: str, base_dir: Path | str | None, safe_root: Path) -> str:
    library = _resolve_dir(stdlib_dir()) or stdlib_dir()
    root = _resolve_dir(safe_root) or safe_root
    places = ", ".join(str(folder) for folder in _safe_folders(base_dir, root, library))
    return f"bukð looked for '{path_str}' in: {places}. python -m phyx lib    lists the standard herds."


def cast_hint(path_str: str, base_dir: Path | str | None) -> str:
    places = ", ".join(str(p) for p in search_dirs(base_dir))
    return f"bukð looked for '{path_str}' in: {places}. python -m phyx lib    lists the standard herds."


def note_hint(path_str: str, base_dir: Path | str | None) -> str:
    places = ", ".join(str(p) for p in note_search_dirs(base_dir))
    return f"brøtjt looked for '{path_str}' in: {places}. mɴyrx writes next to the program, not along this search."
