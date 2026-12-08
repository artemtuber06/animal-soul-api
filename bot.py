import asyncio
import json
import random
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from aiogram import Bot, Dispatcher
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    MenuButtonWebApp,
    Message,
    WebAppInfo,
)

BOT_TOKEN = "9138926739:AAGDdEV7Uy_w9J8sf_uZbf5DMyD8jN6R-Xs"
WEB_APP_URL = "https://animal-soul-app.vercel.app"
BOT_USERNAME = "animal_soul_bot"
ADMIN_ID = 1085019303

BASE_DIR = Path(__file__).resolve().parent
DATA_FILE = BASE_DIR / "collections.json"
PLAYERS_FILE = BASE_DIR / "players.json"
SUPPORT_FILE = BASE_DIR / "support_tickets.json"
FRONTEND_DATA_FILE = (
    BASE_DIR.parent / "animal-soul-app" / "public" / "data" / "collections.json"
)

bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def default_catalog() -> dict[str, Any]:
    return {
        "botUsername": BOT_USERNAME,
        "sets": [
            {
                "id": "crocodiles",
                "code": "CRO",
                "title": "Crocodile Set",
                "subtitle": "12 карток • 3D Ready",
                "cards": [
                    {
                        "id": "AS-CRO-001-0001",
                        "num": "#001",
                        "name": "Inferno Croc",
                        "rarity": "Rare",
                        "element": "Fire",
                        "owner": "Artem",
                        "stars": 1,
                        "maxStars": 5,
                        "description": "Вогняний крокодил із набору ANIMAL SOUL.",
                        "image": "",
                        "model3d": "",
                        "stats": {"power": 85, "speed": 70, "defense": 80},
                    }
                ],
            }
        ],
    }


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        save_json(path, default)
        return json.loads(json.dumps(default))
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


def load_catalog() -> dict[str, Any]:
    return load_json(DATA_FILE, default_catalog())


def save_catalog(data: dict[str, Any]) -> None:
    save_json(DATA_FILE, data)
    if FRONTEND_DATA_FILE.parent.exists():
        save_json(FRONTEND_DATA_FILE, data)


def load_players() -> dict[str, Any]:
    return load_json(PLAYERS_FILE, {"users": {}})


def save_players(data: dict[str, Any]) -> None:
    save_json(PLAYERS_FILE, data)


def load_support() -> list[dict[str, Any]]:
    return load_json(SUPPORT_FILE, [])


def save_support(tickets: list[dict[str, Any]]) -> None:
    save_json(SUPPORT_FILE, tickets)


def upsert_user_from_message(message: Message) -> dict[str, Any] | None:
    if not message.from_user:
        return None
    tg_id = str(message.from_user.id)
    username = message.from_user.username or ""
    full_name = message.from_user.full_name or ""

    db = load_players()
    users = db.setdefault("users", {})
    user = users.get(tg_id)

    if not user:
        user = {
            "tg_id": tg_id,
            "username": username,
            "full_name": full_name,
            "nickname": username or "",
            "nick_locked": bool(username),
            "record": 0,
            "wins": 0,
            "losses": 0,
            "updated_at": now_iso(),
        }
        users[tg_id] = user
    else:
        user["username"] = username or user.get("username", "")
        user["full_name"] = full_name or user.get("full_name", "")
        if not user.get("nickname") and username:
            user["nickname"] = username
            user["nick_locked"] = True
        user["updated_at"] = now_iso()

    save_players(db)
    return user


def is_admin(message: Message) -> bool:
    return bool(message.from_user and message.from_user.id == ADMIN_ID)


def find_card_by_id(
    data: dict[str, Any], card_id: str
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    for s in data.get("sets", []):
        for c in s.get("cards", []):
            if c.get("id", "").lower() == card_id.lower():
                return s, c
    return None, None


def build_share_url(card_id: str) -> str:
    return f"https://t.me/{BOT_USERNAME}?startapp=card_{card_id}"


def build_open_3d_keyboard(url: str = WEB_APP_URL) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Відкрити 3D", web_app=WebAppInfo(url=url))]
        ]
    )


def build_card_keyboard(card_id: str) -> InlineKeyboardMarkup:
    card_url = f"{WEB_APP_URL}/?card={card_id}"
    game_url = f"{WEB_APP_URL}/?mode=game&card={card_id}"
    share_url = build_share_url(card_id)

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text="Відкрити 3D", web_app=WebAppInfo(url=card_url))],
            [InlineKeyboardButton(text="Гра / Арена", web_app=WebAppInfo(url=game_url))],
            [InlineKeyboardButton(text="Посилання картки", url=share_url)],
        ]
    )


def generate_card_id(code: str, num_str: str) -> str:
    clean_code = "".join(ch for ch in code.upper() if ch.isalnum())[:4] or "NFT"
    clean_num = num_str.lstrip("#").zfill(3)
    suffix = random.randint(1000, 9999)
    return f"AS-{clean_code}-{clean_num}-{suffix}"


def parse_quoted_tokens(raw: str) -> list[str]:
    tokens: list[str] = []
    current = ""
    in_quotes = False
    for ch in raw:
        if ch == '"':
            in_quotes = not in_quotes
        elif ch.isspace() and not in_quotes:
            if current:
                tokens.append(current)
                current = ""
        else:
            current += ch
    if current:
        tokens.append(current)
    return tokens


@dp.message(CommandStart())
async def cmd_start(message: Message) -> None:
    user = upsert_user_from_message(message)
    nick_hint = (
        f"Ваш нік у рейтингу: <b>{user['nickname']}</b>"
        if user and user.get("nickname")
        else "Нік ще не задано — введіть його у вкладці «Рейтинг»."
    )
    await message.answer(
        text=f"Привіт! Я ваш крокодильчик 🐊\n{nick_hint}",
        reply_markup=build_open_3d_keyboard(WEB_APP_URL),
        parse_mode="HTML",
    )


@dp.message(Command("support"))
async def cmd_support(message: Message) -> None:
    user = upsert_user_from_message(message)
    if not user:
        return

    raw = (message.text or "").removeprefix("/support").strip()
    if not raw:
        await message.answer(
            "Напиши звернення або запит на зміну ніка:\n<code>/support Хочу змінити нік на ...</code>",
            parse_mode="HTML",
        )
        return

    tickets = load_support()
    ticket = {
        "id": len(tickets) + 1,
        "tg_id": user["tg_id"],
        "username": user.get("username", ""),
        "nickname": user.get("nickname", ""),
        "message": raw,
        "created_at": now_iso(),
    }
    tickets.append(ticket)
    save_support(tickets)

    await message.answer("✅ Звернення надіслано адміністратору. Очікуй відповіді в цьому чаті.")

    tg_handle = f"@{user['username']}" if user.get("username") else "без @username"
    admin_text = (
        f"📩 <b>Нове звернення #{ticket['id']}</b>\n"
        f"TG ID: <code>{user['tg_id']}</code> ({tg_handle})\n"
        f"Поточний нік: <b>{user.get('nickname') or 'не задано'}</b>\n"
        f"Текст: {raw}\n\n"
        f"Відповісти: <code>/reply {user['tg_id']} Ваша відповідь</code>\n"
        f"Змінити нік: <code>/set_nick {user['tg_id']} НовийНік</code>"
    )
    try:
        await bot.send_message(chat_id=ADMIN_ID, text=admin_text, parse_mode="HTML")
    except Exception:
        pass


@dp.message(Command("reply"))
async def cmd_reply(message: Message) -> None:
    if not is_admin(message):
        await message.answer("⛔ Доступ заборонено.")
        return

    parts = (message.text or "").split(maxsplit=2)
    if len(parts) < 3:
        await message.answer("Формат: <code>/reply TG_ID Текст відповіді</code>", parse_mode="HTML")
        return

    target_tg_id = parts[1].strip()
    reply_text = parts[2].strip()

    try:
        await bot.send_message(
            chat_id=int(target_tg_id),
            text=f"💬 <b>Відповідь підтримки ANIMAL SOUL:</b>\n{reply_text}",
            parse_mode="HTML",
        )
        await message.answer(f"✅ Відповідь надіслано користувачу <code>{target_tg_id}</code>.", parse_mode="HTML")
    except Exception as exc:
        await message.answer(f"❌ Не вдалося надіслати повідомлення: {exc}")


@dp.message(Command("set_nick"))
async def cmd_set_nick(message: Message) -> None:
    if not is_admin(message):
        await message.answer("⛔ Доступ заборонено.")
        return

    parts = (message.text or "").split(maxsplit=2)
    if len(parts) < 3:
        await message.answer("Формат: <code>/set_nick TG_ID НовийНік</code>", parse_mode="HTML")
        return

    target_tg_id = parts[1].strip()
    new_nick = parts[2].strip().lstrip("@")[:24]
    if len(new_nick) < 2:
        await message.answer("Нік має бути не коротшим за 2 символи.")
        return

    db = load_players()
    users = db.setdefault("users", {})
    user = users.get(target_tg_id)
    if not user:
        user = {
            "tg_id": target_tg_id,
            "username": "",
            "full_name": "",
            "nickname": new_nick,
            "nick_locked": True,
            "record": 0,
            "wins": 0,
            "losses": 0,
            "updated_at": now_iso(),
        }
        users[target_tg_id] = user
    else:
        user["nickname"] = new_nick
        user["nick_locked"] = True
        user["updated_at"] = now_iso()

    save_players(db)
    await message.answer(
        f"✅ Для TG ID <code>{target_tg_id}</code> встановлено нік <b>{new_nick}</b>.",
        parse_mode="HTML",
    )


@dp.message(Command("stats"))
async def cmd_stats(message: Message) -> None:
    if not is_admin(message):
        await message.answer("⛔ Доступ заборонено.")
        return

    db = load_players()
    users = list(db.get("users", {}).values())
    tickets = load_support()

    total_users = len(users)
    total_wins = sum(int(u.get("wins", 0)) for u in users)
    total_losses = sum(int(u.get("losses", 0)) for u in users)
    top_record = max((int(u.get("record", 0)) for u in users), default=0)

    text = (
        "📊 <b>Статистика ANIMAL SOUL</b>\n\n"
        f"• Гравців у базі: <b>{total_users}</b>\n"
        f"• Найвищий рекорд: <b>{top_record}</b>\n"
        f"• Усього виграшів: <b>{total_wins}</b>\n"
        f"• Усього програшів: <b>{total_losses}</b>\n"
        f"• Звернень у підтримку: <b>{len(tickets)}</b>\n\n"
        "Список людей: <code>/users</code>"
    )
    await message.answer(text, parse_mode="HTML")


@dp.message(Command("users"))
async def cmd_users(message: Message) -> None:
    if not is_admin(message):
        await message.answer("⛔ Доступ заборонено.")
        return

    db = load_players()
    users = list(db.get("users", {}).values())
    if not users:
        await message.answer("Користувачів поки немає.")
        return

    users.sort(key=lambda u: int(u.get("record", 0)), reverse=True)
    lines = ["👥 <b>Користувачі ANIMAL SOUL (TG):</b>"]
    for u in users[:30]:
        tg_handle = f"@{u['username']}" if u.get("username") else "без @username"
        nick = u.get("nickname") or "—"
        lines.append(
            f"• <code>{u['tg_id']}</code> ({tg_handle}) • Нік: <b>{nick}</b> • "
            f"Рекорд: {u.get('record', 0)} • В/П: {u.get('wins', 0)}/{u.get('losses', 0)}"
        )

    await message.answer("\n".join(lines), parse_mode="HTML")


@dp.message(Command("card"))
async def cmd_card(message: Message) -> None:
    upsert_user_from_message(message)
    data = load_catalog()
    parts = (message.text or "").split(maxsplit=1)
    if len(parts) < 2 or not parts[1].strip():
        await message.answer("Вкажи ID картки: <code>/card AS-CRO-001-0001</code>", parse_mode="HTML")
        return

    query_id = parts[1].strip()
    current_set, card = find_card_by_id(data, query_id)
    if not card:
        await message.answer(f"Картку з ID <code>{query_id}</code> не знайдено.", parse_mode="HTML")
        return

    await message.answer(
        text=(
            f"<b>{card['name']}</b> {card.get('num', '')}\n"
            f"Набір: {current_set['title'] if current_set else '—'}\n"
            f"Рідкість: {card.get('rarity', 'Rare')} • Стихія: {card.get('element', '—')}\n"
            f"ID: <code>{card['id']}</code>"
        ),
        reply_markup=build_card_keyboard(card["id"]),
        parse_mode="HTML",
    )


@dp.message(Command("sets"))
async def cmd_sets(message: Message) -> None:
    upsert_user_from_message(message)
    data = load_catalog()
    sets = data.get("sets", [])
    if not sets:
        await message.answer("Наборів поки немає.")
        return

    lines = ["<b>Доступні набори ANIMAL SOUL:</b>"]
    for s in sets:
        count = len(s.get("cards", []))
        lines.append(
            f"• <b>{s['title']}</b> (<code>{s['id']}</code>, код <code>{s['code']}</code>) — {count} карток"
        )
    await message.answer("\n".join(lines), parse_mode="HTML")


@dp.message(Command("admin"))
async def cmd_admin(message: Message) -> None:
    if not is_admin(message):
        await message.answer("⛔ Доступ заборонено.")
        return

    text = (
        "🛠 <b>Адмін-панель ANIMAL SOUL</b>\n\n"
        "<b>Статистика та гравці:</b>\n"
        "• <code>/stats</code> — загальна статистика\n"
        "• <code>/users</code> — список гравців та їх TG\n"
        "• <code>/set_nick TG_ID НовийНік</code> — змінити нік гравцю\n"
        "• <code>/reply TG_ID Текст</code> — відповісти на звернення\n\n"
        "<b>Колекції:</b>\n"
        "• <code>/gen_set crocodiles CRO \"Crocodile Set\" Fire</code>\n"
        "• <code>/add_card crocodiles #013 \"Shadow Croc\" Mythic Shadow</code>\n"
        "• <code>/edit_card ID name=\"Нова назва\" rarity=Epic new_id=true</code>\n"
        "• <code>/sets</code>"
    )
    await message.answer(text, parse_mode="HTML")


@dp.message(Command("gen_set"))
async def cmd_gen_set(message: Message) -> None:
    if not is_admin(message):
        await message.answer("⛔ Доступ заборонено.")
        return

    raw = (message.text or "").removeprefix("/gen_set").strip()
    tokens = parse_quoted_tokens(raw)
    if len(tokens) < 3:
        await message.answer(
            "Формат: <code>/gen_set crocodiles CRO \"Crocodile Set\" Fire</code>",
            parse_mode="HTML",
        )
        return

    set_id = tokens[0].lower()
    code = tokens[1].upper()
    title = tokens[2]
    element = tokens[3] if len(tokens) >= 4 else "Fire"

    rarities = ["Common", "Rare", "Epic", "Legendary", "Mythic"]
    cards = []
    for idx in range(1, 13):
        num_str = f"#{idx:03d}"
        card_id = generate_card_id(code, num_str)
        rarity = rarities[min((idx - 1) // 3, len(rarities) - 1)]
        cards.append(
            {
                "id": card_id,
                "num": num_str,
                "name": f"{element} {title.split()[0]} {num_str}",
                "rarity": rarity,
                "element": element,
                "owner": "Artem",
                "stars": 1,
                "maxStars": 5,
                "description": f"Автозгенерована картка {num_str} набору {title}.",
                "image": "",
                "model3d": "",
                "stats": {
                    "power": 60 + idx * 5,
                    "speed": 55 + idx * 4,
                    "defense": 58 + idx * 4,
                },
            }
        )

    data = load_catalog()
    new_set_obj = {
        "id": set_id,
        "code": code,
        "title": title,
        "subtitle": f"12 карток • Стихія: {element} • 3D Ready",
        "cards": cards,
    }

    existing_set = next((s for s in data.get("sets", []) if s["id"] == set_id), None)
    if existing_set:
        existing_set.update(new_set_obj)
    else:
        data.setdefault("sets", []).append(new_set_obj)

    save_catalog(data)
    first_id = cards[0]["id"]

    await message.answer(
        text=(
            f"✅ Згенеровано набір <b>{title}</b> (<code>{set_id}</code>) — 12 карток.\n"
            f"Перша картка: <code>{first_id}</code>\n"
            f"Посилання: {build_share_url(first_id)}"
        ),
        reply_markup=build_card_keyboard(first_id),
        parse_mode="HTML",
    )


@dp.message(Command("add_card"))
async def cmd_add_card(message: Message) -> None:
    if not is_admin(message):
        await message.answer("⛔ Доступ заборонено.")
        return

    raw = (message.text or "").removeprefix("/add_card").strip()
    tokens = parse_quoted_tokens(raw)
    if len(tokens) < 3:
        await message.answer(
            "Формат: <code>/add_card crocodiles #013 \"Shadow Croc\" Mythic Shadow</code>",
            parse_mode="HTML",
        )
        return

    set_id = tokens[0].lower()
    num_str = tokens[1] if tokens[1].startswith("#") else f"#{tokens[1]}"
    name = tokens[2]
    rarity = tokens[3] if len(tokens) >= 4 else "Rare"
    element = tokens[4] if len(tokens) >= 5 else "Fire"

    data = load_catalog()
    target_set = next((s for s in data.get("sets", []) if s["id"] == set_id), None)
    if not target_set:
        await message.answer(f"Набір <code>{set_id}</code> не знайдено.", parse_mode="HTML")
        return

    card_id = generate_card_id(target_set.get("code", "NFT"), num_str)
    new_card = {
        "id": card_id,
        "num": num_str,
        "name": name,
        "rarity": rarity,
        "element": element,
        "owner": "Artem",
        "stars": 1,
        "maxStars": 5,
        "description": f"{name} ({rarity}, {element}).",
        "image": "",
        "model3d": "",
        "stats": {"power": 90, "speed": 85, "defense": 85},
    }
    target_set.setdefault("cards", []).append(new_card)
    save_catalog(data)

    await message.answer(
        text=(
            f"✅ Додано картку <b>{name}</b> ({num_str}) у <b>{target_set['title']}</b>\n"
            f"ID: <code>{card_id}</code>"
        ),
        reply_markup=build_card_keyboard(card_id),
        parse_mode="HTML",
    )


@dp.message(Command("edit_card"))
async def cmd_edit_card(message: Message) -> None:
    if not is_admin(message):
        await message.answer("⛔ Доступ заборонено.")
        return

    raw = (message.text or "").removeprefix("/edit_card").strip()
    parts = raw.split()
    if not parts:
        await message.answer(
            "Формат: <code>/edit_card ID name=\"Нова назва\" rarity=Epic new_id=true</code>",
            parse_mode="HTML",
        )
        return

    target_id = parts[0]
    data = load_catalog()
    current_set, card = find_card_by_id(data, target_id)
    if not card:
        await message.answer(f"Картку <code>{target_id}</code> не знайдено.", parse_mode="HTML")
        return

    rest = raw[len(target_id) :].strip()
    i = 0
    n = len(rest)
    while i < n:
        while i < n and rest[i].isspace():
            i += 1
        eq_pos = rest.find("=", i)
        if eq_pos == -1:
            break
        key = rest[i:eq_pos].strip().lower()
        val_start = eq_pos + 1
        if val_start < n and rest[val_start] == '"':
            end_quote = rest.find('"', val_start + 1)
            if end_quote == -1:
                val = rest[val_start + 1 :]
                i = n
            else:
                val = rest[val_start + 1 : end_quote]
                i = end_quote + 1
        else:
            next_space = rest.find(" ", val_start)
            if next_space == -1:
                val = rest[val_start:]
                i = n
            else:
                val = rest[val_start:next_space]
                i = next_space + 1

        if key == "name" and val:
            card["name"] = val
        elif key == "rarity" and val:
            card["rarity"] = val
        elif key == "element" and val:
            card["element"] = val
        elif key == "new_id" and val.lower() in ("1", "true", "yes", "так"):
            code = current_set.get("code", "NFT") if current_set else "NFT"
            card["id"] = generate_card_id(code, card.get("num", "#001"))

    save_catalog(data)
    await message.answer(
        text=(
            f"✅ Оновлено картку <b>{card['name']}</b>\n"
            f"Рідкість: {card.get('rarity')} • Стихія: {card.get('element')}\n"
            f"Актуальний ID: <code>{card['id']}</code>"
        ),
        reply_markup=build_card_keyboard(card["id"]),
        parse_mode="HTML",
    )


async def main() -> None:
    load_catalog()
    load_players()
    await bot.set_chat_menu_button(
        menu_button=MenuButtonWebApp(
            text="Відкрити 3D",
            web_app=WebAppInfo(url=WEB_APP_URL),
        )
    )
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())