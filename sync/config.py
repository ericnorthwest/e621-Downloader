import os
from dotenv import load_dotenv

# Загружаем переменные из .env файла
load_dotenv()

# Базовые директории
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOWNLOADS_DIR = os.path.join(BASE_DIR, "Downloads")
TMP_DIR = os.path.join(BASE_DIR, "tmp")

# HTTP заголовки
USER_AGENT = "LocalSyncScriptFlask/1.0 (by Nexy)"

# Маппинг категорий e621 -> Danbooru/e621ng ID
CATEGORY_MAPPING = {
    "artist": 1,
    "copyright": 3,
    "character": 4,
    "species": 5,
    "general": 0,
    "meta": 0,
    "lore": 0
}

# === Значения по умолчанию из .env ===
DEFAULT_E621_ORIG_USER = os.getenv("E621_ORIG_USER", "")
DEFAULT_E621_ORIG_KEY = os.getenv("E621_ORIG_KEY", "")
DEFAULT_E621_PROXY = os.getenv("E621_PROXY", "http://127.0.0.1:1080")
DEFAULT_E621_PROXY_ENABLED = os.getenv("E621_PROXY_ENABLED", "true").lower() == "true"

DEFAULT_LOCAL_E621_URL = os.getenv("LOCAL_E621_URL", "http://10.42.4.94:3000")
DEFAULT_LOCAL_E621_USER = os.getenv("LOCAL_E621_USER", "admin")
DEFAULT_LOCAL_E621_KEY = os.getenv("LOCAL_E621_KEY", "")