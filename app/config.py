import os
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

# ━━━ Секреты и адреса (из .env или панели хостинга) ━━━
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
# Адрес сайта игры (GitHub Pages), который открывает кнопка в боте. Например https://nick.github.io/ascend/
WEBAPP_URL = os.getenv("WEBAPP_URL", "")
# Telegram ID админов через запятую: /give, /stats, /testpack
ADMIN_IDS = {int(x) for x in os.getenv("ADMIN_IDS", "").replace(" ", "").split(",") if x.strip().isdigit()}

# ━━━ Сервер ━━━
HOST = "0.0.0.0"
# bothost.ru передаёт порт в PORT, панели на Pterodactyl (bot-hosting.net) — в SERVER_PORT
PORT = int(os.getenv("PORT") or os.getenv("SERVER_PORT") or 8080)

# Папка data/ сохраняется между деплоями на bothost (/app/data). Локально — просто ./data
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = str(DATA_DIR / "ascend.db")

# Пусто — бои в памяти. "redis://host:6379/0" — бои и PvP-очередь в Redis (переживают рестарт)
REDIS_URL = ""

# Откуда фронтенду разрешено ходить в API (CORS). Адрес из WEBAPP_URL добавляется автоматически.
EXTRA_ORIGINS = ["http://localhost:5500", "http://127.0.0.1:5500"]


def _origin(url):
    p = urlparse(url)
    return f"{p.scheme}://{p.netloc}" if p.scheme and p.netloc else ""


ALLOWED_ORIGINS = {o for o in [_origin(WEBAPP_URL), *EXTRA_ORIGINS] if o}

# True — можно открыть игру в обычном браузере без Telegram (тестовый игрок id=1). На проде — False!
DEV_MODE = False
INIT_DATA_MAX_AGE = 86400
