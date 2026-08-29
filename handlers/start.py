from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from utils.storage import (
    get_user, save_user, users, save_users,
    remove_from_queue, search_queue, active_chats
)
from keyboards.reply import main_menu_kb
from keyboards.inline import gender_inline_kb, profile_kb

router = Router()


class ProfileStates(StatesGroup):
    waiting_gender = State()
    waiting_age = State()


@router.message(CommandStart())
async def cmd_start(message: Message):
    user_id = message.from_user.id
    u = get_user(user_id)
    u["username"] = message.from_user.username

    # Первый пользователь становится админом
    if len(users) == 1 and not u.get("is_admin"):
        u["is_admin"] = True
        save_user(user_id)
        await message.answer(
            "👑 <b>Добро пожаловать, первый администратор!</b>\n\n"
            "Вы автоматически получили права администратора.",
            parse_mode="HTML"
        )

    save_user(user_id)

    if u.get("is_registered"):
        await message.answer(
            f"👋 <b>Добро пожаловать обратно!</b>\n\n"
            f"🔹 Пол: {_gender_text(u.get('gender'))}\n"
            f"🔹 Возраст: {u.get('age_group', '—')}\n"
            f"🔹 Фильтры: {_filters_text(u.get('search_filters', {}))}\n\n"
            f"Выберите действие 👇",
            reply_markup=main_menu_kb(u.get("is_admin"), u.get("is_moderator")),
            parse_mode="HTML"
        )
    else:
        from handlers.register import start_registration
        await start_registration(message)


@router.message(Command("reset"))
async def cmd_reset(message: Message):
    """Принудительный сброс состояния — если застряли в чате"""
    user_id = message.from_user.id

    # Убираем из очереди поиска
    remove_from_queue(user_id)

    # Принудительно удаляем из активных чатов
    to_remove = [
        cid for cid, chat in active_chats.items()
        if user_id in (chat.get("user1"), chat.get("user2"))
    ]
    for cid in to_remove:
        chat = active_chats.pop(cid, {})
        # Сбрасываем партнёра тоже
        for uid in [chat.get("user1"), chat.get("user2")]:
            if uid and uid in users:
                users[uid]["current_chat_partner"] = None
                users[uid]["message_count_in_window"] = 0
                users[uid]["first_message_time"] = 0

    # Сбрасываем себя
    u = get_user(user_id)
    u["current_chat_partner"] = None
    u["message_count_in_window"] = 0
    u["first_message_time"] = 0

    save_users()

    await message.answer(
        "🔄 <b>Состояние сброшено!</b>\n\n"
        "Теперь вы можете начать новый чат.",
        reply_markup=main_menu_kb(u.get("is_admin"), u.get("is_moderator")),
        parse_mode="HTML"
    )


def _gender_text(g):
    return {"male": "👨 Мужской", "female": "👩 Женский"}.get(g, "—")


def _filters_text(f: dict) -> str:
    parts = []
    g = f.get("gender")
    if g:
        parts.append(_gender_text(g))
    ages = f.get("age_groups", [])
    if ages:
        parts.append(", ".join(ages))
    room = f.get("room_type", "Общение")
    parts.append(f"🏠 {room}")
    return " | ".join(parts) if parts else "любые"


# ─── Profile handlers ──────────────────────────────────────────────────────────────


@router.message(F.text == "👤 Профиль")
async def show_profile(message: Message):
    user_id = message.from_user.id
    u = get_user(user_id)

    if not u.get("is_registered"):
        await message.answer("⚠️ Сначала пройдите регистрацию. Отправьте /start")
        return

    gender_text = _gender_text(u.get("gender"))
    age_text = u.get("age_group", "—")
    filters_text = _filters_text(u.get("search_filters", {}))
    chats_completed = u.get("chats_completed", 0)
    username = u.get("username") or "—"

    text = (
        f"👤 <b>Ваш профиль</b>\n\n"
        f"🆔 ID: <code>{user_id}</code>\n"
        f"👤 Username: @{username}\n"
        f"⚥ Пол: {gender_text}\n"
        f"🎂 Возрастная группа: {age_text}\n"
        f"🔍 Фильтры поиска: {filters_text}\n"
        f"💬 Завершено чатов: {chats_completed}\n\n"
        f"Выберите, что хотите изменить:"
    )
    await message.answer(text, reply_markup=profile_kb(), parse_mode="HTML")


@router.callback_query(F.data == "profile:gender")
async def profile_edit_gender(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    u = get_user(user_id)
    current = u.get("gender")
    await callback.message.edit_text(
        "⚥ <b>Выберите ваш пол:</b>",
        reply_markup=gender_inline_kb(),
        parse_mode="HTML"
    )
    await state.set_state(ProfileStates.waiting_gender)
    await callback.answer()


@router.callback_query(ProfileStates.waiting_gender, F.data.startswith("reg_gender:"))
async def profile_set_gender(callback: CallbackQuery, state: FSMContext):
    gender = callback.data.split(":")[1]
    user_id = callback.from_user.id
    u = get_user(user_id)
    u["gender"] = gender
    save_user(user_id)

    await state.clear()
    await show_profile_callback(callback)


@router.callback_query(F.data == "profile:age")
async def profile_edit_age(callback: CallbackQuery, state: FSMContext):
    await callback.message.edit_text(
        "🎂 <b>Введите ваш возраст</b> (число):",
        parse_mode="HTML"
    )
    await state.set_state(ProfileStates.waiting_age)
    await callback.answer()


@router.message(ProfileStates.waiting_age)
async def profile_set_age(message: Message, state: FSMContext):
    text = message.text.strip()
    if not text.isdigit():
        await message.answer("⚠️ Пожалуйста, введите возраст числом.")
        return

    age = int(text)
    from utils.helpers import age_to_group
    group = age_to_group(age)
    if not group:
        await message.answer("⚠️ Введите корректный возраст (0-120).")
        return

    user_id = message.from_user.id
    u = get_user(user_id)
    u["age_group"] = group
    save_user(user_id)

    await state.clear()
    await message.answer(f"✅ Возраст обновлён: {group}")
    # Показываем профиль снова
    u = get_user(user_id)
    gender_text = _gender_text(u.get("gender"))
    age_text = u.get("age_group", "—")
    filters_text = _filters_text(u.get("search_filters", {}))
    chats_completed = u.get("chats_completed", 0)
    username = u.get("username") or "—"
    profile_text = (
        f"👤 <b>Ваш профиль</b>\n\n"
        f"🆔 ID: <code>{user_id}</code>\n"
        f"👤 Username: @{username}\n"
        f"⚥ Пол: {gender_text}\n"
        f"🎂 Возрастная группа: {age_text}\n"
        f"🔍 Фильтры поиска: {filters_text}\n"
        f"💬 Завершено чатов: {chats_completed}\n\n"
        f"Выберите, что хотите изменить:"
    )
    await message.answer(profile_text, reply_markup=profile_kb(), parse_mode="HTML")


async def show_profile_callback(callback: CallbackQuery):
    user_id = callback.from_user.id
    u = get_user(user_id)

    gender_text = _gender_text(u.get("gender"))
    age_text = u.get("age_group", "—")
    filters_text = _filters_text(u.get("search_filters", {}))
    chats_completed = u.get("chats_completed", 0)
    username = u.get("username") or "—"

    text = (
        f"👤 <b>Ваш профиль</b>\n\n"
        f"🆔 ID: <code>{user_id}</code>\n"
        f"👤 Username: @{username}\n"
        f"⚥ Пол: {gender_text}\n"
        f"🎂 Возрастная группа: {age_text}\n"
        f"🔍 Фильтры поиска: {filters_text}\n"
        f"💬 Завершено чатов: {chats_completed}\n\n"
        f"Выберите, что хотите изменить:"
    )
    await callback.message.edit_text(text, reply_markup=profile_kb(), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data == "profile:back")
async def profile_back(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    user_id = callback.from_user.id
    u = get_user(user_id)
    await callback.message.delete()
    await callback.message.answer(
        "🏠 <b>Главное меню</b>",
        reply_markup=main_menu_kb(u.get("is_admin"), u.get("is_moderator")),
        parse_mode="HTML"
    )
    await callback.answer()
