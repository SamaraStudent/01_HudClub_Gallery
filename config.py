from pathlib import Path
import re

# ID администраторов, которых не нужно добавлять в ученики
ADMIN_IDS = [
    "user8572520785",  # Олег Зак Бизнес
    "user420003870",   # Олег Леонидович Зак
    "user1041961475",  # Вова Юсупов (Владимир Юсупов)
    "user8112758386",  # VovaYus
]


# --- НАСТРОЙКИ ПУТЕЙ ---
SCRIPT_DIR = Path(__file__).parent
BASE_DATA_DIR = Path(r"D:\PRJ_Python\00_TelegaJSON\02_HudClub")

# Главная база (все ученики)
SPISOK_JSON = BASE_DATA_DIR / "SpisokHudClub_2.0.json"

# Название сайта сверху
SITE_TEXTS_JSON = BASE_DATA_DIR / "site_texts.json"

# Желтые плашки (новички)
PENDING_STUDENTS_JSON = BASE_DATA_DIR / "pending_students.json"

# список активных студентов
TELEGRAM_EXPORT_JSON = BASE_DATA_DIR / "telegram_export.json"

# Папки с картинами и хештегами
CHATS_ROOT = BASE_DATA_DIR / "02_ExportedChats"
HASHTAGS_JSON = BASE_DATA_DIR / "ListOfHashtags.json"
IGNORED_HASHTAGS_JSON = BASE_DATA_DIR / "ignored_hashtags.json"
PENDING_HASHTAGS_JSON = BASE_DATA_DIR / "pending_hashtags.json" 

TELEGRAM_GROUPS_CACHE_JSON = BASE_DATA_DIR / "telegram_groups_cache.json"

PRESETS_JSON = BASE_DATA_DIR / "presets.json"
# ---  ЗАЩИТА TELEGRAM ---
try:
    from secretConfig import TELEGRAM_SECRETS_DIR
    TELEGRAM_ENV_PATH = TELEGRAM_SECRETS_DIR / ".env"
    TELEGRAM_SESSION_NAME = TELEGRAM_SECRETS_DIR / "my_session"
except ImportError:
    print("[WARN] Файл secretConfig.py не найден. Синхронизация с Telegram API будет недоступна.")
    TELEGRAM_SECRETS_DIR = None
    TELEGRAM_ENV_PATH = None
    TELEGRAM_SESSION_NAME = None

# Папка для генерации сайта
WWW_ROOT = SCRIPT_DIR / "Gallery_Web"
IMG_DIR_NAME = "assets"

# --- КОНСТАНТЫ ---
SAFE_ID_RE = re.compile(r'^[A-Za-z0-9_]+$')
NEW_COLORS = ["#1e7a1e", "#8b1e8b", "#1e4a8b", "#8b4a1e", "#8b1e1e", "#1e8b8b", "#5a1e8b"]

_WS_REPLACEMENTS = [
    ('\u00a0', ' '), ('\u202f', ' '), ('\u2007', ' '), ('\u2009', ' '), ('\u200a', ' '),
    ('\u2002', ' '), ('\u2003', ' '), ('\u2004', ' '), ('\u2005', ' '), ('\u2006', ' '),
    ('\u2008', ' '), ('\u205f', ' '), ('\u3000', ' '), ('\u200b', ''), ('\u200c', ''),
    ('\u200d', ''), ('\ufeff', '')
]