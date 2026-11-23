import os
import json
import zipfile
import shutil
import time
import requests
from concurrent.futures import ThreadPoolExecutor, as_completed
from .config import TMP_DIR, DOWNLOADS_DIR, CATEGORY_MAPPING
from .status import update_status
from .utils import ensure_dirs, parse_tags_from_list


def scan_archives():
    """Сканирует Downloads и извлекает MD5 из metadata.json внутри каждого ZIP"""
    archives = []
    if not os.path.exists(DOWNLOADS_DIR):
        return archives
    
    for root, dirs, files in os.walk(DOWNLOADS_DIR):
        for f in files:
            if f.lower().endswith(".zip"):
                full_path = os.path.join(root, f)
                rel_path = os.path.relpath(full_path, DOWNLOADS_DIR)
                size = os.path.getsize(full_path)
                
                post_id = None
                md5 = None
                
                try:
                    with zipfile.ZipFile(full_path, 'r') as zf:
                        if "metadata.json" in zf.namelist():
                            with zf.open("metadata.json") as meta_file:
                                meta = json.load(meta_file)
                                post_id = meta.get("post_id")
                                md5 = meta.get("md5", "")
                except Exception as e:
                    print(f"[!] Ошибка чтения metadata из {f}: {e}")
                
                archives.append({
                    "path": full_path,
                    "rel_path": rel_path,
                    "name": f,
                    "post_id": post_id,
                    "md5": md5,
                    "size": size,
                    "size_mb": round(size / (1024 * 1024), 2)
                })
    return archives

def _check_single_post(md5_hash, dest_url, local_key, local_user="admin"):
    """Проверяет наличие поста на e621ng по MD5-хешу"""
    if not md5_hash or len(md5_hash) != 32:
        return None
    
    try:
        res = requests.get(
            f"{dest_url}/posts.json",
            params={
                "tags": f"md5:{md5_hash}",
                "limit": "1"
            },
            auth=(local_user, local_key),
            timeout=10
        )
        
        if res.status_code == 200:
            data = res.json()
            posts = data.get("posts", [])
            return len(posts) > 0
        elif res.status_code in (401, 403):
            print(f"[!] Ошибка авторизации (HTTP {res.status_code}). Проверь логин '{local_user}' и ключ.")
            return None
        else:
            print(f"[!] Неожиданный ответ при проверке MD5: HTTP {res.status_code}")
            return None
            
    except requests.exceptions.RequestException as e:
        print(f"[!] Сетевая ошибка при проверке MD5 {md5_hash}: {e}")
        return None


def check_archives_status(archives_to_check, local_key, dest_url, local_user="admin", max_workers=5):
    """Проверяет наличие постов на локальном e621ng"""
    results = {}
    to_check = []
    
    for item in archives_to_check:
        path = item["path"]
        md5 = item.get("md5")
        if md5 and len(md5) == 32:
            to_check.append((path, md5))
        else:
            results[path] = None
            
    if not to_check:
        return results
        
    print(f"\n[🔍] Начинаем проверку {len(to_check)} постов по MD5 на сервере {dest_url}")
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_info = {
            executor.submit(_check_single_post, md5, dest_url, local_key, local_user): (path, md5)
            for path, md5 in to_check
        }
        
        done_count = 0
        for future in as_completed(future_to_info):
            path, md5 = future_to_info[future]
            done_count += 1
            try:
                result = future.result()
                results[path] = result
                status_str = "✅ есть" if result is True else ("❌ нет" if result is False else "❓ ошибка")
                if done_count % 20 == 0 or done_count == len(to_check):
                    print(f"    [{done_count}/{len(to_check)}] Проверено: {status_str}")
            except Exception as e:
                print(f"[!] Ошибка при проверке: {e}")
                results[path] = None
                
    exists_count = sum(1 for v in results.values() if v is True)
    missing_count = sum(1 for v in results.values() if v is False)
    unknown_count = sum(1 for v in results.values() if v is None)
    print(f"[✓] Проверка завершена: {exists_count} есть, {missing_count} нет, {unknown_count} ошибка")
    
    return results


def _register_tags(local_session, dest_url, tags_list, local_user="admin"):
    """Регистрирует категории тегов в локальном e621ng"""
    tags_dict = parse_tags_from_list(tags_list)
    for category_name, category_id in CATEGORY_MAPPING.items():
        for tag_name in tags_dict.get(category_name, []):
            try:
                local_session.post(
                    f"{dest_url}/tags.json",
                    data={"tag[name]": tag_name, "tag[category]": category_id},
                    params={"login": local_user},
                    timeout=5
                )
            except Exception as e:
                print(f"[!] Не удалось зарегистрировать тег {tag_name}: {e}")


def _build_upload_tag_string(tags_list):
    """Формирует строку тегов для upload"""
    return " ".join(tags_list)


def background_import(archive_paths, local_key, dest_url, local_user="admin"):
    """Импортирует выбранные ZIP-архивы в локальный e621ng"""
    ensure_dirs()
    
    total = len(archive_paths)
    update_status(f"Запуск импорта {total} архивов", 0, total, True)
    
    local_session = requests.Session()
    
    imported = 0
    for idx, archive_path in enumerate(archive_paths, 1):
        update_status(f"Импорт архива {idx} из {total}", idx, total, True)
        
        archive_basename = os.path.splitext(os.path.basename(archive_path))[0]
        extract_dir = os.path.join(TMP_DIR, archive_basename)
        
        try:
            if os.path.exists(extract_dir):
                shutil.rmtree(extract_dir)
            os.makedirs(extract_dir, exist_ok=True)
            
            with zipfile.ZipFile(archive_path, 'r') as zf:
                zf.extractall(extract_dir)
            
            metadata_path = os.path.join(extract_dir, "metadata.json")
            if not os.path.exists(metadata_path):
                print(f"[-] Не найден metadata.json в {archive_path}")
                continue
            
            with open(metadata_path, "r", encoding="utf-8") as f:
                metadata = json.load(f)
            
            post_id = metadata.get("post_id")
            source = metadata.get("source", "")
            rating = metadata.get("rating", "q")
            filename = metadata.get("filename")
            tags_list = metadata.get("tags", [])
            
            if not filename:
                print(f"[-] Нет имени файла в metadata для поста #{post_id}")
                continue
            
            file_path = os.path.join(extract_dir, filename)
            if not os.path.exists(file_path):
                print(f"[-] Файл {filename} не найден в архиве")
                continue
            
            _register_tags(local_session, dest_url, tags_list, local_user)
            
            tag_string = _build_upload_tag_string(tags_list)
            payload = {
                "upload[tag_string]": tag_string,
                "upload[source]": source,
                "upload[rating]": rating,
                "upload[parent_id]": ""
            }
            
            with open(file_path, "rb") as f:
                files = {"upload[file]": (filename, f, "application/octet-stream")}
                res = local_session.post(
                    f"{dest_url}/uploads.json",
                    params={"login": local_user, "api_key": local_key},
                    data=payload,
                    files=files,
                    timeout=120
                )
            
            if res.status_code in [200, 201, 202]:
                print(f"[+] Пост #{post_id} успешно импортирован")
                imported += 1
            else:
                print(f"[-] Ошибка импорта #{post_id}: {res.status_code} - {res.text[:300]}")
            
            shutil.rmtree(extract_dir, ignore_errors=True)
            
        except Exception as e:
            print(f"[!] Ошибка обработки {archive_path}: {e}")
            if os.path.exists(extract_dir):
                shutil.rmtree(extract_dir, ignore_errors=True)
        
        time.sleep(0.2)
    
    update_status(f"Импорт завершён: {imported} из {total}", total, total, False)
    print(f"\n[✓] Import завершён: {imported}/{total}")