import re
import time

URL_PATTERN = re.compile(
    r'(https?://|www\.)\S+|t\.me/\S+',
    re.IGNORECASE
)


def contains_url(text: str) -> bool:
    return bool(URL_PATTERN.search(text))


def age_to_group(age: int) -> str | None:
    if age < 0:
        return None
    if age <= 17:
        return "до 17"
    if age <= 29:
        return "18-29"
    if age <= 50:
        return "30-50"
    return "51+"


def format_timestamp(ts: int) -> str:
    from datetime import datetime
    return datetime.fromtimestamp(ts).strftime("%d.%m.%Y %H:%M")


def ban_until_text(ban_until: int) -> str:
    if ban_until == -1:
        return "навсегда"
    remaining = ban_until - int(time.time())
    if remaining <= 0:
        return "истёк"
    hours = remaining // 3600
    minutes = (remaining % 3600) // 60
    if hours >= 24:
        days = hours // 24
        return f"{days}д {hours % 24}ч"
    if hours > 0:
        return f"{hours}ч {minutes}мин"
    return f"{minutes}мин"
