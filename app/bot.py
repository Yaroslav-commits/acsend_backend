from aiogram import F, Router
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo

from . import config, content as C
from .db import DB

router = Router()


def play_kb(text="⚡ Играть в ASCEND"):
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=text, web_app=WebAppInfo(url=config.WEBAPP_URL))]])


def user_name(m: Message):
    return m.from_user.first_name or m.from_user.username or "Боец"


@router.message(CommandStart())
async def start(m: Message, db: DB):
    await db.get_or_create(m.from_user.id, user_name(m))
    await m.answer(
        "<b>昇 ASCEND · Ки-Клэш</b>\n\n"
        "Карточный файтинг, где побеждает тот, кто <b>читает соперника</b>.\n\n"
        "👊 Каждый ход вы оба выбираете действие <b>вслепую</b>\n"
        "🧠 Угадал — «Прочтение» и комбо до +45% урона\n"
        "☄️ Залп на залп — клэш лучей, жми быстрее всех\n"
        "🌀 Копи ки, бей ультой, <b>трансформируйся прямо в бою</b>\n"
        "🔥 Ярость на 100 — Пробуждение\n\n"
        "📖 Сюжет · ⚔️ Арена с рейтингом · 🎴 Призыв · 🧬 Свой 3D-боец\n\n"
        "Жми кнопку 👇",
        reply_markup=play_kb())


@router.message(Command("help"))
async def help_(m: Message):
    await m.answer(
        "<b>Как драться</b>\n"
        "👊 Удар бьёт тех, кто заряжается\n🛡 Блок контрит удар\n💥 Залп (2 ки) ломает блок\n"
        "⚡ Заряд +3 ки\n🌠 Ульта (5 ки) — приём бойца, не блокируется\n🌀 Форма — трансформация\n\n"
        "Следи за подсказками «👁» над врагом в сюжете — ИИ иногда выдаёт свои намерения. Иногда — блефует.",
        reply_markup=play_kb())


@router.message(Command("profile"))
async def profile(m: Message, db: DB):
    u = await db.get_or_create(m.from_user.id, user_name(m))
    cards = await db.cards(m.from_user.id)
    await m.answer(
        f"<b>{u['name']}</b>\n🏆 Рейтинг: {u['rating']}  ({u['wins']}W / {u['losses']}L)\n"
        f"💎 {u['crystals']}   🪙 {u['zeni']}\n🎴 Карт: {len(cards)}/{len(C.CHARACTERS)}   "
        f"📖 Этапов: {len(u['cleared'])}/{len(C.STAGES)}",
        reply_markup=play_kb())


# ━━━━━━━━━━ админка ━━━━━━━━━━
@router.message(Command("give"), F.from_user.id.in_(config.ADMIN_IDS))
async def give(m: Message, command: CommandObject, db: DB):
    try:
        uid, crystals, *rest = (command.args or "").split()
        zeni = int(rest[0]) if rest else 0
        await db.add(int(uid), int(crystals), zeni)
        await m.answer(f"✅ Выдано {crystals}💎 и {zeni}🪙 игроку {uid}")
    except ValueError:
        await m.answer("Формат: /give <user_id> <кристаллы> [зени]")


@router.message(Command("testpack"), F.from_user.id.in_(config.ADMIN_IDS))
async def testpack(m: Message, command: CommandObject, db: DB):
    """Тестовый набор: все карты, все формы, 5 уровень, валюта. /testpack [user_id]"""
    uid = int(command.args) if command.args and command.args.strip().isdigit() else m.from_user.id
    u = await db.get_or_create(uid, user_name(m) if uid == m.from_user.id else "Тестер")
    for cid, ch in C.CHARACTERS.items():
        await db.set_card(uid, cid, level=5, max_form=len(ch["forms"]) - 1)
    await db.add(uid, 10000, 50000)
    await m.answer(f"🧪 Тестовый набор выдан игроку {u['name']} ({uid}): все {len(C.CHARACTERS)} карт со всеми формами, "
                   f"LV5, +10000💎 +50000🪙", reply_markup=play_kb("🧪 Открыть игру"))


@router.message(Command("stats"), F.from_user.id.in_(config.ADMIN_IDS))
async def stats(m: Message, db: DB):
    await m.answer(f"👥 Игроков: {await db.count_users()}")
