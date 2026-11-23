import requests
import time
from .config import USER_AGENT


class E621Client:
    """Клиент для работы с оригинальным e621"""
    
    def __init__(self, user, key, proxy_url=None):
        self.user = user
        self.key = key
        self.proxies = {"http": proxy_url, "https": proxy_url} if proxy_url else None
        self.headers = {"User-Agent": USER_AGENT}
    
    def fetch_all_posts(self, tags):
        """Получает все посты по тегам с пагинацией"""
        all_posts = []
        page = 1
        while True:
            url = f"https://e621.net/posts.json?tags={tags}&page={page}&limit=320"
            try:
                res = requests.get(
                    url, 
                    headers=self.headers, 
                    auth=(self.user, self.key), 
                    proxies=self.proxies, 
                    timeout=15
                )
                if res.status_code == 200:
                    posts = res.json().get("posts", [])
                    if not posts:
                        break
                    all_posts.extend(posts)
                    page += 1
                    time.sleep(0.2)
                else:
                    break
            except Exception as e:
                print(f"[!] Ошибка получения постов: {e}")
                break
        return all_posts
    
    def download_file(self, url, timeout=30):
        """Скачивает файл, возвращает (bytes, filename, content_type) или None"""
        try:
            res = requests.get(
                url, 
                headers=self.headers, 
                proxies=self.proxies, 
                stream=True, 
                timeout=timeout
            )
            if res.status_code == 200:
                file_data = bytearray()
                for chunk in res.iter_content(chunk_size=65536):
                    if chunk:
                        file_data.extend(chunk)
                filename = url.split("/")[-1].split("?")[0]
                content_type = res.headers.get("Content-Type", "application/octet-stream")
                return bytes(file_data), filename, content_type
            return None
        except Exception as e:
            print(f"[!] Ошибка скачивания {url}: {e}")
            return None
    
    def calculate_stats(self, tags):
        """Подсчитывает количество постов и общий размер"""
        total_bytes = 0
        total_count = 0
        page = 1
        while True:
            url = f"https://e621.net/posts.json?tags={tags}&page={page}&limit=320"
            try:
                res = requests.get(
                    url, 
                    headers=self.headers, 
                    auth=(self.user, self.key), 
                    proxies=self.proxies, 
                    timeout=15
                )
                if res.status_code == 200:
                    posts = res.json().get("posts", [])
                    if not posts:
                        break
                    total_count += len(posts)
                    for p in posts:
                        total_bytes += p.get("file", {}).get("size", 0)
                    page += 1
                    time.sleep(0.1)
                else:
                    raise Exception(f"HTTP {res.status_code}")
            except Exception as e:
                raise Exception(str(e))
        return total_count, total_bytes