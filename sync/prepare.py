import os
import json
import zipfile
import time
import requests
from tqdm import tqdm
from .config import DOWNLOADS_DIR
from .status import update_status
from .e621_client import E621Client
from .utils import ensure_dirs, format_folder_name, format_tags_list


def background_prepare(tags, orig_user, orig_key, proxy_url):
    ensure_dirs()
    update_status("Получаем список постов с e621...", 0, 0, True)
    
    client = E621Client(orig_user, orig_key, proxy_url)
    all_posts = client.fetch_all_posts(tags)
    
    total = len(all_posts)
    update_status(f"Найдено постов: {total}", 0, total, True)
    
    folder_name = format_folder_name(tags)
    target_dir = os.path.join(DOWNLOADS_DIR, folder_name)
    os.makedirs(target_dir, exist_ok=True)
    
    all_posts = list(reversed(all_posts))
    skipped = 0
    downloaded = 0
    
    for idx, post in enumerate(all_posts, 1):
        post_id = post["id"]
        file_info = post.get("file", {})
        file_url = file_info.get("url")
        
        zip_path = os.path.join(target_dir, f"e621_{post_id}.zip")
        if os.path.exists(zip_path):
            skipped += 1
            update_status(f"Пропуск {skipped}, скачано {downloaded} из {total}", idx, total, True)
            continue
        
        if not file_url:
            update_status(f"Пропуск поста #{post_id} (нет файла)", idx, total, True)
            continue
        
        update_status(f"Скачивание поста {idx} из {total}", idx, total, True)
        
        try:
            res = requests.get(
                file_url, 
                headers=client.headers, 
                proxies=client.proxies, 
                stream=True, 
                timeout=30
            )
            
            if res.status_code == 200:
                total_size = int(res.headers.get('content-length', 0))
                filename = file_url.split("/")[-1].split("?")[0]
                
                with tqdm(
                    total=total_size, 
                    unit='B', 
                    unit_scale=True, 
                    desc=f"[{idx}/{total}] Пост #{post_id}", 
                    leave=False
                ) as pbar:
                    file_data = bytearray()
                    for chunk in res.iter_content(chunk_size=65536):
                        if chunk:
                            file_data.extend(chunk)
                            pbar.update(len(chunk))
                
                # === ДОБАВЛЕНО: сохраняем MD5 ===
                metadata = {
                    "post_id": post_id,
                    "source": f"https://e621.net/posts/{post_id}",
                    "rating": post.get("rating", "q"),
                    "filename": filename,
                    "md5": file_info.get("md5", ""),  # <-- MD5 хеш файла
                    "tags": format_tags_list(post.get("tags", {}))
                }
                
                with zipfile.ZipFile(zip_path, 'w', compression=zipfile.ZIP_STORED) as zf:
                    zf.writestr("metadata.json", json.dumps(metadata, ensure_ascii=False, indent=2))
                    zf.writestr(filename, bytes(file_data))
                
                downloaded += 1
                print(f"[+] Создан архив: e621_{post_id}.zip ({os.path.getsize(zip_path) / (1024*1024):.2f} MB)")
            else:
                print(f"[-] Ошибка скачивания поста #{post_id}: HTTP {res.status_code}")
                
        except Exception as e:
            print(f"[-] Ошибка обработки поста #{post_id}: {e}")
        
        time.sleep(0.2)
    
    update_status(f"Готово! Скачано: {downloaded}, пропущено: {skipped}, всего: {total}", total, total, False)
    print(f"\n[✓] Prepare завершён. Скачано: {downloaded}, Пропущено: {skipped}")