import os
import re
from .config import DOWNLOADS_DIR, TMP_DIR, CATEGORY_MAPPING


def ensure_dirs():
    """Создает необходимые директории при запуске"""
    os.makedirs(DOWNLOADS_DIR, exist_ok=True)
    os.makedirs(TMP_DIR, exist_ok=True)


def format_folder_name(tags_string):
    """Формирует имя папки из тегов (заменяет пробелы на _)"""
    name = tags_string.strip().replace(" ", "_")
    # Удаляем небезопасные символы
    name = re.sub(r'[<>:"/\\|?*]', '', name)
    return name or "untitled"


def format_tags_list(tags_dict):
    """Формирует список тегов для metadata.json"""
    result = []
    for category in ["artist", "copyright", "character", "species"]:
        for tag in tags_dict.get(category, []):
            result.append(f"{category}:{tag}")
    for category in ["general", "meta", "lore"]:
        for tag in tags_dict.get(category, []):
            result.append(tag)
    return result


def format_upload_tag_string(tags_dict):
    """Формирует строку тегов для upload[tag_string]"""
    parts = []
    for category in ["artist", "copyright", "character", "species"]:
        for tag in tags_dict.get(category, []):
            parts.append(f"{category}:{tag}")
    for category in ["general", "meta", "lore"]:
        for tag in tags_dict.get(category, []):
            parts.append(tag)
    return " ".join(parts)


def parse_tags_from_list(tags_list):
    """Преобразует список тегов из metadata.json обратно в словарь"""
    tags_dict = {cat: [] for cat in CATEGORY_MAPPING.keys()}
    for tag in tags_list:
        if ":" in tag:
            cat, name = tag.split(":", 1)
            if cat in tags_dict:
                tags_dict[cat].append(name)
        else:
            tags_dict["general"].append(tag)
    return tags_dict