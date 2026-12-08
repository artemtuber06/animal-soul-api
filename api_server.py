import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import uvicorn

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

BOT_TOKEN = "9138926739:AAGDdEV7Uy_w9J8sf_uZbf5DMyD8jN6R-Xs"
ADMIN_ID = 1085019303

BASE_DIR = Path(__file__).resolve().parent
PLAYERS_FILE = BASE_DIR / "players.json"
SUPPORT_FILE = BASE_DIR / "support_tickets.json"

app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class StatsPayload(BaseModel):
    tg_id: str
    nickname: str
    username: str = ""
    record: int = 0
    wins: int = 0
    losses: int = 0


class SupportPayload(BaseModel):
    tg_id: str
    nickname: str = ""
    username: str = ""
    message: str


def load_json(path: Path, default: Any) -> Any:
    if not path.exists():
        path.write_text(json.dumps(default, ensure_ascii=False, indent=2), encoding="utf-8")
        return json.loads(json.dumps(default))
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, data: Any) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


@app.get("/api/leaderboard")
def get_leaderboard(tg_id: str = "") -> dict[str, Any]:
    db = load_json(PLAYERS_FILE, {"users": {}})
    users = list(db.get("users", {}).values())
    players = [
        {
            "tg_id": u.get("tg_id"),
            "nickname": u.get("nickname"),
            "record": int(u.get("record", 0)),
            "wins": int(u.get("wins", 0)),
            "losses": int(u.get("losses", 0)),
        }
        for u in users
        if u.get("nickname")
    ]
    me = db.get("users", {}).get(tg_id) if tg_id else None
    return {"players": players, "me": me}


@app.post("/api/player/stats")
def post_player_stats(payload: StatsPayload) -> dict[str, Any]:
    db = load_json(PLAYERS_FILE, {"users": {}})
    users = db.setdefault("users", {})
    clean_nick = payload.nickname.strip().lstrip("@")[:24]
    existing = users.get(payload.tg_id, {})

    locked_nick = existing.get("nickname") if existing.get("nick_locked") and existing.get("nickname") else clean_nick
    users[payload.tg_id] = {
        "tg_id": payload.tg_id,
        "username": payload.username or existing.get("username", ""),
        "full_name": existing.get("full_name", ""),
        "nickname": locked_nick,
        "nick_locked": bool(locked_nick),
        "record": max(int(existing.get("record", 0)), int(payload.record)),
        "wins": max(int(existing.get("wins", 0)), int(payload.wins)),
        "losses": max(int(existing.get("losses", 0)), int(payload.losses)),
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }
    save_json(PLAYERS_FILE, db)
    return {"ok": True, "nickname": locked_nick}


@app.post("/api/support")
async def post_support(payload: SupportPayload) -> dict[str, Any]:
    tickets = load_json(SUPPORT_FILE, [])
    ticket = {
        "id": len(tickets) + 1,
        "tg_id": payload.tg_id,
        "username": payload.username,
        "nickname": payload.nickname,
        "message": payload.message.strip(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    tickets.append(ticket)
    save_json(SUPPORT_FILE, tickets)

    tg_handle = f"@{payload.username}" if payload.username else "без @username"
    text = (
        f"📩 <b>Нове звернення #{ticket['id']}</b>\n"
        f"TG ID: <code>{payload.tg_id}</code> ({tg_handle})\n"
        f"Нік: <b>{payload.nickname or 'не задано'}</b>\n"
        f"Текст: {ticket['message']}\n\n"
        f"Відповісти: <code>/reply {payload.tg_id} Текст</code>\n"
        f"Змінити нік: <code>/set_nick {payload.tg_id} НовийНік</code>"
    )
    async with httpx.AsyncClient(timeout=10) as client:
        await client.post(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            json={"chat_id": ADMIN_ID, "text": text, "parse_mode": "HTML"},
        )
    return {"ok": True, "ticket_id": ticket["id"]}
if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)