"""Pick the entries that fit what the user remembers: part of the name, the type, how recent."""

from __future__ import annotations

import difflib
import re
import unicodedata

from file_finder_mcp.scan import Entry

KINDS: dict[str, set[str]] = {
    "document": set("pdf doc docx odt rtf txt md tex epub pages".split()),
    "spreadsheet": set("xls xlsx xlsm ods csv tsv".split()),
    "presentation": set("ppt pptx odp key".split()),
    "image": set("jpg jpeg png gif webp heic bmp svg tif tiff raw psd".split()),
    "video": set("mp4 mkv mov avi webm wmv m4v".split()),
    "audio": set("mp3 wav flac m4a ogg aac wma".split()),
    "archive": set("zip rar 7z tar gz tgz bz2 xz iso".split()),
    "code": set("py js ts svelte html css java c cpp h cs go rs php rb sh ps1 sql json yaml yml toml ipynb".split()),
}


def fold(text: str) -> str:
    """Lower case without accents, so 'βιογραφικο' matches 'Βιογραφικό'."""
    plain = "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c))
    return plain.replace("ς", "σ")


def words(text: str) -> list[str]:
    return [w for w in re.split(r"[\W_]+", fold(text)) if w]


def extension(name: str) -> str:
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def of_kind(entry: Entry, kind: str) -> bool:
    if kind == "any":
        return True
    if kind == "folder":
        return entry.is_folder
    return not entry.is_folder and extension(entry.name) in KINDS[kind]


def _score(entry: Entry, query: list[str], joined: str) -> int:
    name = fold(entry.name)
    if joined and re.sub(r"[\W_]+", "", name.rsplit(".", 1)[0]) == joined:
        return 4  # the whole name
    if all(w in name for w in query):
        return 3 if set(query) <= set(words(entry.name)) else 2
    # Every word somewhere in the path, at least one of them in the name.
    path = fold(entry.path)
    if any(w in name for w in query) and all(w in path for w in query):
        return 1
    return 0


def _is_typo(entry: Entry, query: list[str]) -> bool:
    parts = words(entry.name)
    return all(len(w) >= 4 and difflib.get_close_matches(w, parts, 1, 0.8) for w in query)


def _order(entry: Entry) -> tuple[bool, float]:
    return entry.in_project, -entry.modified


def search(entries: list[Entry], name: str, kind: str, newer_than: float) -> tuple[list[Entry], bool]:
    """Best matches first. The flag says they are only similar names."""
    pool = [e for e in entries if of_kind(e, kind) and e.modified >= newer_than]
    query = words(name)
    if not query:
        return sorted(pool, key=_order), False
    joined = "".join(query)
    scored = [(s, e) for e in pool if (s := _score(e, query, joined))]
    if scored:
        return [e for _, e in sorted(scored, key=lambda x: (-x[0], *_order(x[1])))], False
    return sorted((e for e in pool if _is_typo(e, query)), key=_order), True
