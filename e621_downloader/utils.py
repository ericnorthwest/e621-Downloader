"""Utility functions for tag formatting and path operations."""

from __future__ import annotations

import re

from .config import CATEGORY_MAPPING, DOWNLOADS_DIR, TMP_DIR


def ensure_dirs() -> None:
    """Create required directories if they do not exist."""
    DOWNLOADS_DIR.mkdir(parents=True, exist_ok=True)
    TMP_DIR.mkdir(parents=True, exist_ok=True)


def format_folder_name(tags_string: str) -> str:
    """Convert a tag string into a safe folder name.

    Spaces are replaced with underscores and illegal filesystem characters
    are stripped.
    """
    name = tags_string.strip().replace(" ", "_")
    name = re.sub(r'[<>:"/\\|?*]', '', name)
    return name or "untitled"


def format_tags_list(tags_dict: dict[str, list[str]]) -> list[str]:
    """Format a nested tag dictionary into a flat list with category prefixes.

    Tags in ``artist``, ``copyright``, ``character``, ``species`` receive
    a ``<category>:`` prefix.  Tags in ``general``, ``meta``, ``lore`` are
    kept as-is.
    """
    result: list[str] = []
    for category in ("artist", "copyright", "character", "species"):
        for tag in tags_dict.get(category, []):
            result.append(f"{category}:{tag}")
    for category in ("general", "meta", "lore"):
        for tag in tags_dict.get(category, []):
            result.append(tag)
    return result


def format_upload_tag_string(tags_dict: dict[str, list[str]]) -> str:
    """Build a space-separated tag string suitable for e621ng upload API."""
    parts: list[str] = []
    for category in ("artist", "copyright", "character", "species"):
        for tag in tags_dict.get(category, []):
            parts.append(f"{category}:{tag}")
    for category in ("general", "meta", "lore"):
        for tag in tags_dict.get(category, []):
            parts.append(tag)
    return " ".join(parts)


def parse_tags_from_list(tags_list: list[str]) -> dict[str, list[str]]:
    """Parse a flat tag list back into a nested dictionary."""
    tags_dict: dict[str, list[str]] = {cat: [] for cat in CATEGORY_MAPPING.keys()}
    for tag in tags_list:
        if ":" in tag:
            cat, name = tag.split(":", 1)
            if cat in tags_dict:
                tags_dict[cat].append(name)
        else:
            tags_dict["general"].append(tag)
    return tags_dict
