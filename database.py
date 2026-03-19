import json
import os
from datetime import datetime, date


DATA_DIR = "data"
os.makedirs(DATA_DIR, exist_ok=True)

USERS_FILE = f"{DATA_DIR}/users.json"
HISTORY_FILE = f"{DATA_DIR}/history.json"
SETTINGS_FILE = f"{DATA_DIR}/settings.json"
STATS_FILE = f"{DATA_DIR}/stats.json"


def _load(file):
    if not os.path.exists(file):
        return {}
    with open(file, "r", encoding="utf-8") as f:
        return json.load(f)


def _save(file, data):
    with open(file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


class Database:
    # ───────────────────────── USERS ────────────────────────────────────────────────
    def add_user(self, user_id: int, username: str, full_name: str):
        users = _load(USERS_FILE)
        uid = str(user_id)
        if uid not in users:
            users[uid] = {
                "user_id": user_id,
                "username": username or "",
                "full_name": full_name or "",
                "blocked": False,
                "joined": datetime.now().isoformat(),
            }
        else:
            users[uid]["username"] = username or ""
            users[uid]["full_name"] = full_name or ""
        _save(USERS_FILE, users)

    def get_all_users(self, limit=None):
        users = _load(USERS_FILE)
        result = list(users.values())
        if limit:
            result = result[-limit:]
        return result

    def get_users_count(self):
        return len(_load(USERS_FILE))

    def get_blocked_count(self):
        users = _load(USERS_FILE)
        return sum(1 for u in users.values() if u.get("blocked"))

    def is_blocked(self, user_id: int) -> bool:
        users = _load(USERS_FILE)
        return users.get(str(user_id), {}).get("blocked", False)

    def block_user(self, user_id: int):
        users = _load(USERS_FILE)
        uid = str(user_id)
        if uid in users:
            users[uid]["blocked"] = True
            _save(USERS_FILE, users)
            return True
        return False

    def unblock_user(self, user_id: int):
        users = _load(USERS_FILE)
        uid = str(user_id)
        if uid in users:
            users[uid]["blocked"] = False
            _save(USERS_FILE, users)
            return True
        return False

    def get_blocked_users(self):
        users = _load(USERS_FILE)
        return [u for u in users.values() if u.get("blocked")]

    # ───────────────────────── CHAT HISTORY ─────────────────────────────────────────
    def add_chat_history(self, user_id: int, role: str, content: str):
        history = _load(HISTORY_FILE)
        uid = str(user_id)
        if uid not in history:
            history[uid] = []
        history[uid].append({
            "role": role,
            "content": content,
            "time": datetime.now().isoformat(),
        })
        # Faqat oxirgi 50 ta saqlanadi
        history[uid] = history[uid][-50:]
        _save(HISTORY_FILE, history)

    def get_chat_history(self, user_id: int, limit=10):
        history = _load(HISTORY_FILE)
        uid = str(user_id)
        return history.get(uid, [])[-limit:]

    def clear_history(self, user_id: int):
        history = _load(HISTORY_FILE)
        uid = str(user_id)
        if uid in history:
            history[uid] = []
            _save(HISTORY_FILE, history)

    # ───────────────────────── SETTINGS ─────────────────────────────────────────────
    def get_setting(self, key: str):
        settings = _load(SETTINGS_FILE)
        return settings.get(key)

    def set_setting(self, key: str, value: str):
        settings = _load(SETTINGS_FILE)
        settings[key] = value
        _save(SETTINGS_FILE, settings)

    # ───────────────────────── STATS ────────────────────────────────────────────────
    def increment_stats(self):
        stats = _load(STATS_FILE)
        today = str(date.today())
        stats["total_messages"] = stats.get("total_messages", 0) + 1
        if stats.get("today_date") != today:
            stats["today_date"] = today
            stats["today_messages"] = 0
        stats["today_messages"] = stats.get("today_messages", 0) + 1
        _save(STATS_FILE, stats)

    def get_stats(self):
        stats = _load(STATS_FILE)
        today = str(date.today())
        if stats.get("today_date") != today:
            stats["today_messages"] = 0
        return stats


db = Database()