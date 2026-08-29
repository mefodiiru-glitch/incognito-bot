import random
from utils.storage import get_captchas


def get_random_captcha(used: list) -> dict | None:
    captchas = get_captchas()
    if not captchas:
        return None
    available = [c for c in captchas if c.get("id") not in used]
    if not available:
        # Все использованы — сбросить
        available = captchas
    return random.choice(available) if available else None


def check_captcha_answer(captcha: dict, answer: str) -> bool:
    correct = captcha.get("answer", "").strip().lower()
    return answer.strip().lower() == correct
