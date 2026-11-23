"""Import logic: register tags and upload archives to a local e621ng instance."""

from __future__ import annotations

import json
import logging
import os
import shutil
import zipfile
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

from ..config import CATEGORY_MAPPING, DOWNLOADS_DIR, TMP_DIR
from ..models.archive import ArchiveInfo
from ..utils import parse_tags_from_list

logger = logging.getLogger(__name__)

ProgressCallback = Callable[[int, int, str], None]


# ---------------------------------------------------------------------------
# Scanning
# ---------------------------------------------------------------------------


def scan_archives() -> list[ArchiveInfo]:
    """Scan the Downloads directory and return metadata for every ZIP file."""
    archives: list[ArchiveInfo] = []
    if not DOWNLOADS_DIR.exists():
        return archives

    for root, _dirs, files in os.walk(DOWNLOADS_DIR):
        for fname in files:
            if not fname.lower().endswith(".zip"):
                continue
            full_path = Path(root) / fname
            rel_path = full_path.relative_to(DOWNLOADS_DIR)
            size = full_path.stat().st_size

            post_id: int | None = None
            md5 = ""

            try:
                with zipfile.ZipFile(full_path, "r") as zf:
                    if "metadata.json" in zf.namelist():
                        with zf.open("metadata.json") as meta_file:
                            meta = json.load(meta_file)
                            post_id = meta.get("post_id")
                            md5 = meta.get("md5", "")
            except Exception as exc:
                logger.warning("Ошибка чтения metadata из %s: %s", fname, exc)

            archives.append(
                ArchiveInfo(
                    path=full_path,
                    rel_path=rel_path,
                    name=fname,
                    post_id=post_id,
                    md5=md5,
                    size_bytes=size,
                )
            )

    return archives


# ---------------------------------------------------------------------------
# MD5 checking
# ---------------------------------------------------------------------------


def _check_single_post(
    md5_hash: str,
    dest_url: str,
    local_key: str,
    local_user: str = "admin",
) -> bool | None:
    """Check whether a post with the given MD5 exists on the local server.

    Returns ``True`` if found, ``False`` if not, ``None`` on error.
    """
    if not md5_hash or len(md5_hash) != 32:
        return None

    try:
        res = requests.get(
            f"{dest_url}/posts.json",
            params={"tags": f"md5:{md5_hash}", "limit": "1"},
            auth=(local_user, local_key),
            timeout=10,
        )

        if res.status_code == 200:
            posts = res.json().get("posts", [])
            return len(posts) > 0

        if res.status_code in (401, 403):
            logger.warning(
                "Ошибка авторизации (HTTP %d). Проверь логин '%s' и ключ.",
                res.status_code,
                local_user,
            )
            return None

        logger.warning("Неожиданный ответ при проверке MD5: HTTP %d", res.status_code)
        return None

    except requests.exceptions.RequestException as exc:
        logger.error("Сетевая ошибка при проверке MD5 %s: %s", md5_hash, exc)
        return None


def check_archives_status(
    archives: list[ArchiveInfo],
    local_key: str,
    dest_url: str,
    local_user: str = "admin",
    max_workers: int = 5,
) -> dict[str, bool | None]:
    """Check which archives already exist on the local server by MD5.

    Returns a mapping of archive absolute path → ``True``/``False``/``None``.
    """
    to_check: list[tuple[Path, str]] = []
    results: dict[str, bool | None] = {}

    for arc in archives:
        if arc.md5 and len(arc.md5) == 32:
            to_check.append((arc.path, arc.md5))
        else:
            results[str(arc.path)] = None

    if not to_check:
        return results

    logger.info("Начинаем проверку %d постов по MD5 на сервере %s", len(to_check), dest_url)

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_map = {
            executor.submit(_check_single_post, md5, dest_url, local_key, local_user): path
            for path, md5 in to_check
        }

        done = 0
        for future in as_completed(future_map):
            path = future_map[future]
            done += 1
            try:
                result = future.result()
                results[str(path)] = result
                if done % 20 == 0 or done == len(to_check):
                    exists = sum(1 for v in results.values() if v is True)
                    logger.info("    [%d/%d] Проверено: %d есть", done, len(to_check), exists)
            except Exception as exc:
                logger.error("Ошибка при проверке %s: %s", path, exc)
                results[str(path)] = None

    exists_count = sum(1 for v in results.values() if v is True)
    missing_count = sum(1 for v in results.values() if v is False)
    unknown_count = sum(1 for v in results.values() if v is None)
    logger.info("Проверка завершена: %d есть, %d нет, %d ошибка", exists_count, missing_count, unknown_count)

    return results


# ---------------------------------------------------------------------------
# Tag registration
# ---------------------------------------------------------------------------


def register_tags(
    session: requests.Session,
    dest_url: str,
    tags_list: list[str],
    local_user: str = "admin",
) -> None:
    """Register categories of tags on the local e621ng instance."""
    tags_dict = parse_tags_from_list(tags_list)
    for category_name, category_id in CATEGORY_MAPPING.items():
        for tag_name in tags_dict.get(category_name, []):
            try:
                session.post(
                    f"{dest_url}/tags.json",
                    data={"tag[name]": tag_name, "tag[category]": category_id},
                    params={"login": local_user},
                    timeout=5,
                )
            except Exception as exc:
                logger.warning("Не удалось зарегистрировать тег %s: %s", tag_name, exc)


# ---------------------------------------------------------------------------
# Upload
# ---------------------------------------------------------------------------


def upload_archive(
    archive_path: Path,
    local_key: str,
    dest_url: str,
    local_user: str = "admin",
    progress_cb: ProgressCallback | None = None,
) -> tuple[bool, str]:
    """Extract a single archive and upload it to the local server.

    Returns ``(success, message)``.
    """
    session = requests.Session()
    archive_basename = archive_path.stem  # without .zip
    extract_dir = TMP_DIR / archive_basename

    try:
        if extract_dir.exists():
            shutil.rmtree(extract_dir)
        extract_dir.mkdir(parents=True, exist_ok=True)

        with zipfile.ZipFile(archive_path, "r") as zf:
            zf.extractall(extract_dir)

        metadata_path = extract_dir / "metadata.json"
        if not metadata_path.exists():
            return False, f"Не найден metadata.json в {archive_path.name}"

        with metadata_path.open("r", encoding="utf-8") as f:
            meta = json.load(f)

        post_id = meta.get("post_id")
        source = meta.get("source", "")
        rating = meta.get("rating", "q")
        filename = meta.get("filename")
        tags_list = meta.get("tags", [])

        if not filename:
            return False, f"Нет имени файла в metadata для поста #{post_id}"

        file_path = extract_dir / filename
        if not file_path.exists():
            return False, f"Файл {filename} не найден в архиве"

        register_tags(session, dest_url, tags_list, local_user)

        tag_string = " ".join(tags_list)
        payload = {
            "upload[tag_string]": tag_string,
            "upload[source]": source,
            "upload[rating]": rating,
            "upload[parent_id]": "",
        }

        with open(file_path, "rb") as f:
            files = {"upload[file]": (filename, f, "application/octet-stream")}
            res = session.post(
                f"{dest_url}/uploads.json",
                params={"login": local_user, "api_key": local_key},
                data=payload,
                files=files,
                timeout=120,
            )

        if res.status_code in (200, 201, 202):
            logger.info("Пост #%d успешно импортирован", post_id)
            return True, f"Пост #{post_id} успешно импортирован"
        else:
            msg = res.text[:300]
            logger.error("Ошибка импорта #%d: %d - %s", post_id, res.status_code, msg)
            return False, f"Ошибка импорта #{post_id}: {res.status_code}"

    except Exception as exc:
        logger.error("Ошибка обработки %s: %s", archive_path, exc)
        return False, str(exc)
    finally:
        shutil.rmtree(extract_dir, ignore_errors=True)
