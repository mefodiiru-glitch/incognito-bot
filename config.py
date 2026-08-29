import os

BOT_TOKEN = "8672729016:AAGmikpJ3kp_5bGVK56ORXR1QXG8jMtm-qk"

# Антифлуд настройки
FLOOD_WINDOW = 30          # секунд
FLOOD_MAX_MESSAGES = 20   # сообщений в окне
FLOOD_MAX_LENGTH = 1000   # символов в одном сообщении
FLOOD_BAN_TIME = 3600     # 1 час бан за флуд
FLOOD_LONG_BAN_TIME = 86400  # 24 часа при ban_count >= 3
FLOOD_BAN_THRESHOLD = 3   # порог для длинного бана

# Капча
CAPTCHA_MAX_ATTEMPTS = 5
CAPTCHA_BAN_TIME = 86400  # 24 часа

# Реклама
AD_EVERY_N_CHATS = 5

# Пути к файлам
DATA_DIR = "data"
USERS_FILE = f"{DATA_DIR}/users.json"
SPONSORS_FILE = f"{DATA_DIR}/sponsors.json"
ADS_FILE = f"{DATA_DIR}/ads.json"
CAPTCHAS_FILE = f"{DATA_DIR}/captchas.json"
CAPTCHAS_DIR = f"{DATA_DIR}/captchas"
