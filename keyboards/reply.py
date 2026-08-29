from aiogram.types import ReplyKeyboardMarkup, KeyboardButton


def main_menu_kb(is_admin: bool = False, is_moderator: bool = False) -> ReplyKeyboardMarkup:
    buttons = [
        [KeyboardButton(text="🔍 Начать чат")],
        [KeyboardButton(text="⚙️ Фильтры поиска"), KeyboardButton(text="👤 Профиль")],
        [KeyboardButton(text="❓ Помощь"), KeyboardButton(text="💬 Поддержка")],
    ]
    if is_admin or is_moderator:
        buttons.append([KeyboardButton(text="🛡 Админ-панель")])
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True)


def chat_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="❌ Закончить чат")],
            [KeyboardButton(text="📱 Поделиться контактом")],
        ],
        resize_keyboard=True
    )


def searching_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text="🚫 Отменить поиск")]],
        resize_keyboard=True
    )


def gender_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [KeyboardButton(text="👨 Мужской"), KeyboardButton(text="👩 Женский")]
        ],
        resize_keyboard=True,
        one_time_keyboard=True
    )
