import json
import os
import time
import asyncio
from typing import Optional
from config import DATA_DIR, USERS_FILE, SPONSORS_FILE, ADS_FILE, CAPTCHAS_FILE, CAPTCHAS_DIR

# ─── In-memory state ───────────────────────────────────────────────────────────
users: dict = {}
active_chats: dict = {}
search_queue: list = []
complaints: dict = {}
_chat_counter = 0

# ─── Helpers ───────────────────────────────────────────────────────────────────

def _ensure_files():
    os.makedirs(DATA_DIR, exist_ok=True)
    os.makedirs(CAPTCHAS_DIR, exist_ok=True)
    for path, default in [
        (USERS_FILE, {}),
        (SPONSORS_FILE, []),
        (ADS_FILE, []),
        (CAPTCHAS_FILE, []),
    ]:
        if not os.path.exists(path):
            with open(path, "w", encoding="utf-8") as f:
                json.dump(default, f, ensure_ascii=False)


def _read_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def _write_json(path, data):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ─── Load / Save ───────────────────────────────────────────────────────────────

async def load_all_data():
    global users
    _ensure_files()
    raw = _read_json(USERS_FILE, {})
    users.update({int(k): v for k, v in raw.items()})
    # Чистим просроченные таймеры при старте
    _cleanup_expired()


def _cleanup_expired():
    """Удаляем рекламу и спонсоров с истёкшим таймером"""
    now = int(time.time())

    ads = get_ads()
    ads_changed = False
    for ad in ads[:]:
        if ad.get("expires_at") and now > ad["expires_at"]:
            ads.remove(ad)
            ads_changed = True
    if ads_changed:
        _write_json(ADS_FILE, ads)

    sponsors = get_sponsors()
    sp_changed = False
    for sp in sponsors[:]:
        if sp.get("expires_at") and now > sp["expires_at"]:
            sponsors.remove(sp)
            sp_changed = True
    if sp_changed:
        _write_json(SPONSORS_FILE, sponsors)


def save_users():
    _write_json(USERS_FILE, {str(k): v for k, v in users.items()})


# ─── Sponsors ──────────────────────────────────────────────────────────────────

def get_sponsors() -> list:
    sponsors = _read_json(SPONSORS_FILE, [])
    # Фильтруем просроченные
    now = int(time.time())
    valid = [s for s in sponsors if not s.get("expires_at") or now <= s["expires_at"]]
    if len(valid) != len(sponsors):
        _write_json(SPONSORS_FILE, valid)
    return valid


def add_sponsor(sponsor: dict):
    s = _read_json(SPONSORS_FILE, [])
    s.append(sponsor)
    _write_json(SPONSORS_FILE, s)


def remove_sponsor(index: int):
    s = _read_json(SPONSORS_FILE, [])
    if 0 <= index < len(s):
        s.pop(index)
        _write_json(SPONSORS_FILE, s)


def set_sponsor_timer(index: int, expires_at: int):
    s = _read_json(SPONSORS_FILE, [])
    if 0 <= index < len(s):
        s[index]["expires_at"] = expires_at
        _write_json(SPONSORS_FILE, s)


# ─── Ads ───────────────────────────────────────────────────────────────────────

def get_ads() -> list:
    ads = _read_json(ADS_FILE, [])
    now = int(time.time())
    valid = [a for a in ads if not a.get("expires_at") or now <= a["expires_at"]]
    if len(valid) != len(ads):
        _write_json(ADS_FILE, valid)
    return valid


def add_ad(ad: dict):
    a = _read_json(ADS_FILE, [])
    a.append(ad)
    _write_json(ADS_FILE, a)


def remove_ad(index: int):
    a = _read_json(ADS_FILE, [])
    if 0 <= index < len(a):
        a.pop(index)
        _write_json(ADS_FILE, a)


def set_ad_timer(index: int, expires_at: int):
    a = _read_json(ADS_FILE, [])
    if 0 <= index < len(a):
        a[index]["expires_at"] = expires_at
        _write_json(ADS_FILE, a)


def get_next_ad_for_user(user_id: int) -> Optional[dict]:
    """Возвращает следующую рекламу по очереди для пользователя"""
    ads = get_ads()
    if not ads:
        return None
    u = get_user(user_id)
    idx = u.get("ad_index", 0) % len(ads)
    u["ad_index"] = (idx + 1) % len(ads)
    save_users()
    return ads[idx]


# ─── Captchas ──────────────────────────────────────────────────────────────────

def get_captchas() -> list:
    return _read_json(CAPTCHAS_FILE, [])


def add_captcha(captcha: dict):
    c = get_captchas()
    c.append(captcha)
    _write_json(CAPTCHAS_FILE, c)


def remove_captcha(index: int):
    c = get_captchas()
    if 0 <= index < len(c):
        item = c.pop(index)
        try:
            os.remove(item.get("path", ""))
        except Exception:
            pass
        _write_json(CAPTCHAS_FILE, c)


# ─── User helpers ──────────────────────────────────────────────────────────────

DEFAULT_USER = {
    "is_registered": False,
    "gender": None,
    "age_group": None,
    "is_banned": False,
    "ban_reason": "",
    "ban_until": 0,
    "is_admin": False,
    "is_moderator": False,
    "failed_captcha_attempts": 0,
    "used_captchas": [],
    "last_captcha_attempt_time": 0,
    "search_filters": {
        "gender": None,
        "age_groups": [],
        "room_type": "Общение"
    },
    "current_chat_partner": None,
    "chat_start_time": 0,
    "message_count_in_window": 0,
    "first_message_time": 0,
    "ban_count": 0,
    "unfounded_complaints": 0,
    "complaints_received": 0,
    "last_complaint_time": 0,
    "chats_completed": 0,
    "username": None,
    "ad_index": 0,
    # Для отслеживания активности модераторов
    "last_active": 0,
    "moderation_actions": 0,
}


def get_user(user_id: int) -> dict:
    if user_id not in users:
        users[user_id] = dict(DEFAULT_USER)
    # Добавляем новые поля если их нет (для старых пользователей)
    for k, v in DEFAULT_USER.items():
        if k not in users[user_id]:
            users[user_id][k] = v
    return users[user_id]


def save_user(user_id: int):
    save_users()


def update_activity(user_id: int):
    u = get_user(user_id)
    u["last_active"] = int(time.time())
    save_users()


def is_banned(user_id: int) -> bool:
    u = get_user(user_id)
    if not u["is_banned"]:
        return False
    if u["ban_until"] != -1 and time.time() > u["ban_until"]:
        u["is_banned"] = False
        u["ban_reason"] = ""
        u["ban_until"] = 0
        save_user(user_id)
        return False
    return True


def ban_user(user_id: int, reason: str, duration: int):
    u = get_user(user_id)
    u["is_banned"] = True
    u["ban_reason"] = reason
    u["ban_until"] = -1 if duration == -1 else int(time.time()) + duration
    save_user(user_id)


def unban_user(user_id: int):
    u = get_user(user_id)
    u["is_banned"] = False
    u["ban_reason"] = ""
    u["ban_until"] = 0
    save_user(user_id)


def get_ban_info(user_id: int) -> str:
    u = get_user(user_id)
    if u["ban_until"] == -1:
        return "навсегда"
    remaining = int(u["ban_until"] - time.time())
    if remaining <= 0:
        return "истёк"
    hours = remaining // 3600
    minutes = (remaining % 3600) // 60
    if hours > 0:
        return f"{hours}ч {minutes}мин"
    return f"{minutes}мин"


# ─── Chat helpers ───────────────────────────────────────────────────────────────

def new_chat_id() -> str:
    global _chat_counter
    _chat_counter += 1
    return f"chat_{int(time.time())}_{_chat_counter}"


def get_partner(user_id: int) -> Optional[int]:
    u = get_user(user_id)
    return u.get("current_chat_partner")


def create_chat(user1: int, user2: int) -> str:
    cid = new_chat_id()
    active_chats[cid] = {
        "user1": user1,
        "user2": user2,
        "logs": [],
        "start_time": int(time.time()),
    }
    users[user1]["current_chat_partner"] = user2
    users[user2]["current_chat_partner"] = user1
    users[user1]["chat_start_time"] = int(time.time())
    users[user2]["chat_start_time"] = int(time.time())
    save_users()
    return cid


def find_chat_id(user_id: int) -> Optional[str]:
    for cid, chat in active_chats.items():
        if user_id in (chat["user1"], chat["user2"]):
            return cid
    return None


def end_chat(user_id: int):
    cid = find_chat_id(user_id)
    if not cid:
        if user_id in users:
            users[user_id]["current_chat_partner"] = None
            save_users()
        return (None, None, [])
    chat = active_chats.pop(cid, {})
    u1, u2 = chat.get("user1"), chat.get("user2")
    logs = chat.get("logs", [])
    for uid in [u1, u2]:
        if uid and uid in users:
            users[uid]["current_chat_partner"] = None
            users[uid]["chats_completed"] = users[uid].get("chats_completed", 0) + 1
    save_users()
    return (u1, u2, logs)


def force_reset_user(user_id: int):
    remove_from_queue(user_id)
    cid = find_chat_id(user_id)
    if cid:
        active_chats.pop(cid, None)
    if user_id in users:
        users[user_id]["current_chat_partner"] = None
        users[user_id]["message_count_in_window"] = 0
        users[user_id]["first_message_time"] = 0
        save_users()


def append_chat_log(user_id: int, text: str):
    cid = find_chat_id(user_id)
    if cid and cid in active_chats:
        active_chats[cid]["logs"].append({
            "user_id": user_id,
            "text": text,
            "time": int(time.time())
        })


# ─── Complaints ────────────────────────────────────────────────────────────────

_complaint_counter = 0


def add_complaint(complainant_id: int, accused_id: int, logs: list) -> str:
    global _complaint_counter
    _complaint_counter += 1
    cid = f"complaint_{int(time.time())}_{_complaint_counter}"
    complaints[cid] = {
        "id": cid,
        "complainant": complainant_id,
        "accused": accused_id,
        "logs": logs,
        "status": "pending",
        "time": int(time.time()),
    }
    u = get_user(accused_id)
    u["complaints_received"] = u.get("complaints_received", 0) + 1
    save_users()
    return cid


def get_pending_complaints() -> list:
    return [c for c in complaints.values() if c["status"] == "pending"]


def resolve_complaint(complaint_id: str, status: str):
    if complaint_id in complaints:
        complaints[complaint_id]["status"] = status


# ─── Queue helpers ─────────────────────────────────────────────────────────────

def add_to_queue(user_id: int):
    if user_id not in search_queue:
        search_queue.append(user_id)


def remove_from_queue(user_id: int):
    if user_id in search_queue:
        search_queue.remove(user_id)


def filters_match(u1_id: int, u2_id: int) -> bool:
    u1 = get_user(u1_id)
    u2 = get_user(u2_id)
    f1 = u1.get("search_filters", {})
    f2 = u2.get("search_filters", {})

    if f1.get("room_type") != f2.get("room_type"):
        return False
    if f1.get("gender") and f1["gender"] != u2.get("gender"):
        return False
    if f2.get("gender") and f2["gender"] != u1.get("gender"):
        return False
    if f1.get("age_groups") and u2.get("age_group") not in f1["age_groups"]:
        return False
    if f2.get("age_groups") and u1.get("age_group") not in f2["age_groups"]:
        return False
    return True


def find_match(user_id: int) -> Optional[int]:
    if is_banned(user_id):
        return None
    for other_id in search_queue:
        if other_id == user_id:
            continue
        if is_banned(other_id):
            continue
        if get_user(other_id).get("current_chat_partner") is not None:
            continue
        if filters_match(user_id, other_id):
            return other_id
    return None
