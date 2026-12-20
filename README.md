# ASCEND · бэкенд (бот + API)

Бот на aiogram 3 и API для сайта игры в одном процессе. Python 3.11.9.

## Деплой на bothost.ru
1. Загрузи этот архив (или подключи репозиторий с ним).
2. **Главный файл:** `main.py`.
3. **Использовать домен:** включи. Адрес вида `https://<id>.bothost.ru` и есть адрес API.
4. **Порт:** любой, например 8080. Хостинг сам передаёт его в переменной `PORT`.
5. **Переменные окружения:**
   ```
   BOT_TOKEN=токен от @BotFather
   WEBAPP_URL=https://<ник>.github.io/<репозиторий>/   ← адрес сайта на GitHub Pages
   ADMIN_IDS=твой Telegram ID
   ```
6. Проверка: `https://<id>.bothost.ru/health` отвечает `{"ok": true}`.

Сервер принимает запросы только с адреса из `WEBAPP_URL`. Если сайт переедет, поменяй переменную и перезапусти бота.

База лежит в `data/ascend.db` (на bothost это `/app/data`). На бесплатном тарифе данные могут стираться при перезапуске.

## Локально
```bash
python -m venv venv && source venv/bin/activate     # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env     # впиши значения
python main.py
```

## Админ-команды
- `/testpack [user_id]` — все карты со всеми формами, LV5, 10000💎, 50000🪙
- `/give <user_id> <кристаллы> [зени]`
- `/stats` — число игроков

## Где что лежит
- `app/content.py` — бойцы, формы, ульты, пассивки, сюжет, миссии, баланс
- `app/engine.py` — боевой движок и ИИ
- `app/api.py` — API для сайта
- `app/config.py` — порт, база, Redis, разрешённые адреса сайта
- `app/bot.py` — команды бота
