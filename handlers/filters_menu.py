from aiogram import Router, F
from aiogram.types import Message, CallbackQuery

from utils.storage import get_user, save_user
from keyboards.inline import (
    filters_menu_kb, gender_filter_kb, age_filter_kb, room_filter_kb
)
from keyboards.reply import main_menu_kb

router = Router()


@router.message(F.text == "⚙️ Фильтры поиска")
async def show_filters_menu(message: Message):
    user_id = message.from_user.id
    u = get_user(user_id)
    f = u.get("search_filters", {})

    text = (
        "⚙️ <b>Фильтры поиска</b>\n\n"
        f"⚥ Пол: {_gender_text(f.get('gender'))}\n"
        f"🎂 Возраст: {', '.join(f.get('age_groups', [])) or 'любой'}\n"
        f"🏠 Комната: {f.get('room_type', 'Общение')}\n\n"
        "Выберите параметр для изменения:"
    )
    await message.answer(text, reply_markup=filters_menu_kb(), parse_mode="HTML")


@router.callback_query(F.data == "filter:main")
async def cb_filter_main(callback: CallbackQuery):
    user_id = callback.from_user.id
    u = get_user(user_id)
    f = u.get("search_filters", {})

    text = (
        "⚙️ <b>Фильтры поиска</b>\n\n"
        f"⚥ Пол: {_gender_text(f.get('gender'))}\n"
        f"🎂 Возраст: {', '.join(f.get('age_groups', [])) or 'любой'}\n"
        f"🏠 Комната: {f.get('room_type', 'Общение')}\n\n"
        "Выберите параметр для изменения:"
    )
    await callback.message.edit_text(text, reply_markup=filters_menu_kb(), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data == "filter:gender")
async def cb_filter_gender(callback: CallbackQuery):
    user_id = callback.from_user.id
    u = get_user(user_id)
    current = u.get("search_filters", {}).get("gender")
    await callback.message.edit_text(
        "⚥ <b>Выберите пол собеседника:</b>",
        reply_markup=gender_filter_kb(current),
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("fset_gender:"))
async def cb_set_gender(callback: CallbackQuery):
    user_id = callback.from_user.id
    value = callback.data.split(":")[1]
    u = get_user(user_id)
    u["search_filters"]["gender"] = None if value == "any" else value
    save_user(user_id)
    await callback.answer("✅ Сохранено")
    await cb_filter_gender(callback)


@router.callback_query(F.data == "filter:age")
async def cb_filter_age(callback: CallbackQuery):
    user_id = callback.from_user.id
    u = get_user(user_id)
    selected = u.get("search_filters", {}).get("age_groups", [])
    await callback.message.edit_text(
        "🎂 <b>Выберите возрастные группы</b> (можно несколько):",
        reply_markup=age_filter_kb(selected),
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("fset_age:"))
async def cb_set_age(callback: CallbackQuery):
    user_id = callback.from_user.id
    value = callback.data.split(":")[1]
    u = get_user(user_id)
    selected = u.get("search_filters", {}).get("age_groups", [])

    if value == "save":
        save_user(user_id)
        await callback.answer("✅ Возраст сохранён!")
        await cb_filter_main(callback)
        return

    if value in selected:
        selected.remove(value)
    else:
        selected.append(value)
    u["search_filters"]["age_groups"] = selected
    save_user(user_id)

    await callback.message.edit_reply_markup(reply_markup=age_filter_kb(selected))
    await callback.answer()


@router.callback_query(F.data == "filter:room")
async def cb_filter_room(callback: CallbackQuery):
    user_id = callback.from_user.id
    u = get_user(user_id)
    current = u.get("search_filters", {}).get("room_type")
    await callback.message.edit_text(
        "🏠 <b>Выберите комнату чата:</b>",
        reply_markup=room_filter_kb(current),
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("fset_room:"))
async def cb_set_room(callback: CallbackQuery):
    user_id = callback.from_user.id
    value = callback.data.split(":")[1]
    u = get_user(user_id)
    u["search_filters"]["room_type"] = value
    save_user(user_id)
    await callback.answer(f"✅ Комната: {value}")
    await cb_filter_main(callback)


@router.callback_query(F.data == "filter:back")
async def cb_filter_back(callback: CallbackQuery):
    u = get_user(callback.from_user.id)
    await callback.message.delete()
    await callback.message.answer(
        "🏠 <b>Главное меню</b>",
        reply_markup=main_menu_kb(u.get("is_admin"), u.get("is_moderator")),
        parse_mode="HTML"
    )
    await callback.answer()


def _gender_text(g):
    return {"male": "👨 Мужской", "female": "👩 Женский"}.get(g, "🚫 Любой")
