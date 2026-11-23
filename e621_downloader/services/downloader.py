"""Download logic: fetch posts from e621.net and package into ZIP archives."""

from __future__ import annotations

import json
import logging
import time
import zipfile
from collections.abc import Callable

import requests

from ..config import DOWNLOADS_DIR
from ..utils import format_folder_name, format_tags_list
from .client import E621Client

logger = logging.getLogger(__name__)


# Type alias for progress callbacks
ProgressCallback = Callable[[int, int, str], None]


def prepare_downloads(
    tags: str,
    orig_user: str,
    orig_key: str,
    proxy_url: str | None = None,
    progress_cb: ProgressCallback | None = None,
) -> dict:
    """Download posts matching *tags* and package them as ZIP archives.

    Returns a dict with ``downloaded``, ``skipped``, ``total`` counts.
    """
    client = E621Client(orig_user, orig_key, proxy_url)

    if progress_cb:
        progress_cb(0, 0, "Получаем список постов с e621…")

    all_posts = client.fetch_all_posts(tags)
    total = len(all_posts)

    if progress_cb:
        progress_cb(0, total, f"Найдено постов: {total}")

    folder_name = format_folder_name(tags)
    target_dir = DOWNLOADS_DIR / folder_name
    target_dir.mkdir(parents=True, exist_ok=True)

    # Process in reverse chronological order (oldest first)
    all_posts = list(reversed(all_posts))
    skipped = 0
    downloaded = 0

    for idx, post in enumerate(all_posts, 1):
        post_id = post["id"]
        file_info = post.get("file", {})
        file_url = file_info.get("url")

        zip_path = target_dir / f"e621_{post_id}.zip"
        if zip_path.exists():
            skipped += 1
            if progress_cb:
                progress_cb(idx, total, f"Пропуск {skipped}, скачано {downloaded} из {total}")
            continue

        if not file_url:
            logger.debug("Пост #%d — нет URL файла", post_id)
            if progress_cb:
                progress_cb(idx, total, f"Пропуск поста #{post_id} (нет файла)")
            continue

        if progress_cb:
            progress_cb(idx, total, f"Скачивание поста {idx} из {total}")

        try:
            res = requests.get(
                file_url,
                headers=client.headers,
                proxies=client.proxies,
                stream=True,
                timeout=30,
            )

            if res.status_code == 200:
                total_size = int(res.headers.get("content-length", 0))
                filename = file_url.split("/")[-1].split("?")[0]

                file_data = bytearray()
                downloaded_bytes = 0
                for chunk in res.iter_content(chunk_size=65536):
                    if chunk:
                        file_data.extend(chunk)
                        downloaded_bytes += len(chunk)
                        if progress_cb and total_size:
                            progress_cb(
                                idx,
                                total,
                                f"Скачивание #{post_id}: {downloaded_bytes}/{total_size} B",
                            )

                metadata = {
                    "post_id": post_id,
                    "source": f"https://e621.net/posts/{post_id}",
                    "rating": post.get("rating", "q"),
                    "filename": filename,
                    "md5": file_info.get("md5", ""),
                    "tags": format_tags_list(post.get("tags", {})),
                }

                with zipfile.ZipFile(
                    zip_path, "w", compression=zipfile.ZIP_STORED
                ) as zf:
                    zf.writestr("metadata.json", json.dumps(metadata, ensure_ascii=False, indent=2))
                    zf.writestr(filename, bytes(file_data))

                downloaded += 1
                logger.info("Создан архив: %s (%.2f MB)", zip_path.name, zip_path.stat().st_size / (1024 * 1024))
            else:
                logger.warning("Ошибка скачивания поста #%d: HTTP %d", post_id, res.status_code)

        except Exception as exc:
            logger.error("Ошибка обработки поста #%d: %s", post_id, exc)

        time.sleep(0.2)

    final_text = f"Готово! Скачано: {downloaded}, пропущено: {skipped}, всего: {total}"
    if progress_cb:
        progress_cb(total, total, final_text)

    logger.info("Prepare завершён. Скачано: %d, Пропущено: %d", downloaded, skipped)
    return {"downloaded": downloaded, "skipped": skipped, "total": total}
