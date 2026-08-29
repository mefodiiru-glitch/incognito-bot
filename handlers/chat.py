import asyncio
import time
import logging
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError

from utils.storage import (
    get_user, save_user, is_banned, ban_user,
    add_to_queue, remove_from_queue, search_queue,
    create_chat, end_chat, get_partner, find_chat_id,
    append_chat_log, find_match, get_ads, get_next_ad_for_user, get_sponsors,
    add_complaint, complaints, active_chats, update_activity
)
from utils.helpers import contains_url
from keyboards.reply import main_menu_kb, chat_kb, searching_kb
from keyboards.inline import after_chat_kb, check_subscription_kb
from config import (
    FLOOD_WINDOW, FLOOD_MAX_MESSAGES, FLOOD_MAX_LENGTH,
    FLOOD_BAN_TIME, FLOOD_LONG_BAN_TIME, FLOOD_BAN_THRESHOLD,
    AD_EVERY_N_CHATS
)

router = Router()
logger = logging.getLogger(__name__)

_pending_complaint_data: dict = {}

MENU_BUTTONS = {
    "❌ Закончить чат",
    "📱 Поделиться контактом",
    "🚫 Отменить поиск",
    "🔍 Начать чат",
    "⚙️ Фильтры поиска",
    "👤 Профиль",
    "💬 Поддержка",
    "❓ Помощь",
    "🛡 Админ-панель",
}

HELP_TEXT = (
    "❓ <b>Инструкция по использованию бота</b>\n\n"
    "🔍 <b>Начать чат</b> — найти случайного собеседника по вашим фильтрам.\n\n"
    "⚙️ <b>Фильтры поиска</b> — настроить пол, возраст и комнату чата собеседника.\n\n"
    "👤 <b>Профиль</b> — просмотр и изменение вашего пола и возраста.\n\n"
    "💬 <b>Поддержка</b> — связаться с администратором при проблемах.\n\n"
    "📱 <b>Поделиться контактом</b> — во время чата отправить собеседнику ваш username.\n\n"
    "❌ <b>Закончить чат</b> — завершить текущий разговор.\n\n"
    "⚠️ <b>Пожаловаться</b> — после чата пожаловаться на нарушителя.\n\n"
    "🔄 <b>/reset</b> — сбросить состояние если бот завис.\n\n"
    "📌 <b>Правила:</b>\n"
    "• Ссылки в чате запрещены\n"
    "• Флуд (20+ сообщений за 30 сек) ведёт к бану\n"
    "• Уважайте собеседника\n"
)


async def check_sponsors_for_user(user_id: int, bot: Bot) -> list:
    """Возвращает список индексов спонсоров, на которых не подписан пользователь"""
    sponsors = get_sponsors()
    if not sponsors:
        return []
    unsubscribed = []
    for i, sp in enumerate(sponsors):
        try:
            member = await bot.get_chat_member(sp["channel_id"], user_id)
            if member.status in ("left", "kicked", "banned"):
                unsubscribed.append(i)
        except Exception:
            pass
    return unsubscribed


# ─── Help ────────────────────────────────────────────────────────────────────────

@router.message(F.text == "❓ Помощь")
async def show_help(message: Message):
    update_activity(message.from_user.id)
    await message.answer(HELP_TEXT, parse_mode="HTML")


# ─── Start search ───────────────────────────────────────────────────────────────

@router.message(F.text == "🔍 Начать чат")
async def start_search(message: Message, bot: Bot):
    user_id = message.from_user.id
    u = get_user(user_id)
    update_activity(user_id)

    if not u.get("is_registered"):
        await message.answer("⚠️ Сначала пройдите регистрацию. Отправьте /start")
        return

    if u.get("current_chat_partner"):
        await message.answer("💬 Вы уже в чате! Сначала завершите его.")
        return

    if user_id in search_queue:
        await message.answer("🔍 Вы уже в очереди поиска.")
        return

    # Проверка подписки на спонсоров (админы и модераторы проходят без проверки)
    if not u.get("is_admin") and not u.get("is_moderator"):
        sponsors = get_sponsors()
        if sponsors:
            unsubscribed = await check_sponsors_for_user(user_id, bot)
            if unsubscribed:
                kb = check_subscription_kb(sponsors, unsubscribed)
                await message.answer(
                    "📢 <b>Для начала чата подпишитесь на спонсоров:</b>\n\n"
                    + "\n".join(f"• {sponsors[i].get('title', 'Канал')}" for i in unsubscribed),
                    reply_markup=kb,
                    parse_mode="HTML"
                )
                return

    add_to_queue(user_id)
    await message.answer(
        "🔍 <b>Ищем собеседника...</b>\n\nФильтры применены. Ожидайте!",
        reply_markup=searching_kb(),
        parse_mode="HTML"
    )
    await try_match(user_id, bot)


@router.message(F.text == "🚫 Отменить поиск")
async def cancel_search(message: Message):
    user_id = message.from_user.id
    remove_from_queue(user_id)
    u = get_user(user_id)
    await message.answer(
        "❌ <b>Поиск отменён.</b>",
        reply_markup=main_menu_kb(u.get("is_admin"), u.get("is_moderator")),
        parse_mode="HTML"
    )


async def try_match(user_id: int, bot: Bot):
    partner_id = find_match(user_id)
    if not partner_id:
        return

    remove_from_queue(user_id)
    remove_from_queue(partner_id)
    create_chat(user_id, partner_id)

    msg = (
        "✅ <b>Собеседник найден!</b>\n\n"
        "🗨 Начинайте общаться анонимно!\n"
        "Нажмите «❌ Закончить чат» чтобы завершить."
    )
    for uid in [user_id, partner_id]:
        try:
            await bot.send_message(uid, msg, reply_markup=chat_kb(), parse_mode="HTML")
        except (TelegramForbiddenError, TelegramBadRequest):
            pass


# ─── End chat ───────────────────────────────────────────────────────────────────

@router.message(F.text == "❌ Закончить чат")
async def end_chat_handler(message: Message, bot: Bot):
    user_id = message.from_user.id

    result = end_chat(user_id)
    if not result or not result[0]:
        u = get_user(user_id)
        await message.answer(
            "❌ Вы не в чате.",
            reply_markup=main_menu_kb(u.get("is_admin"), u.get("is_moderator")),
            parse_mode="HTML"
        )
        return

    u1, u2, logs = result
    partner_id = u2 if u1 == user_id else u1

    _pending_complaint_data[user_id] = {"accused_id": partner_id, "logs": logs}

    u = get_user(user_id)
    await message.answer(
        "💬 <b>Чат завершён.</b>\n\nЧто делаем дальше?",
        reply_markup=main_menu_kb(u.get("is_admin"), u.get("is_moderator")),
        parse_mode="HTML"
    )
    await message.answer("👇 Выберите действие:", reply_markup=after_chat_kb())

    if partner_id:
        _pending_complaint_data[partner_id] = {"accused_id": user_id, "logs": logs}
        try:
            await bot.send_message(
                partner_id,
                "💬 <b>Собеседник завершил чат.</b>\n\nЧто делаем дальше?",
                reply_markup=after_chat_kb(),
                parse_mode="HTML"
            )
        except Exception:
            pass

    await maybe_send_ad(user_id, bot)
    if partner_id:
        await maybe_send_ad(partner_id, bot)


# ─── Share contact ───────────────────────────────────────────────────────────────

@router.message(F.text == "📱 Поделиться контактом")
async def share_contact(message: Message, bot: Bot):
    user_id = message.from_user.id
    partner_id = get_partner(user_id)
    if not partner_id:
        await message.answer("⚠️ Вы не в чате.")
        return

    u = get_user(user_id)
    username = u.get("username")

    if username:
        contact_text = f"📱 <b>Собеседник хочет познакомиться!</b>\n\n👤 @{username}"
    else:
        contact_text = (
            f"📱 <b>Собеседник хочет познакомиться!</b>\n\n"
            f"👤 У пользователя нет username.\n"
            f"Его Telegram ID: <code>{user_id}</code>"
        )

    try:
        await bot.send_message(partner_id, contact_text, parse_mode="HTML")
    except Exception:
        pass

    await message.answer("✅ <b>Контакт отправлен собеседнику!</b>", parse_mode="HTML")


# ─── Support ─────────────────────────────────────────────────────────────────────

@router.message(F.text == "💬 Поддержка")
async def support(message: Message):
    await message.answer(
        "💬 <b>Поддержка</b>\n\n"
        "Если у вас возникли проблемы — обратитесь к администратору.\n\n"
        "📋 Правила: нажмите кнопку <b>❓ Помощь</b> или отправьте /start",
        parse_mode="HTML"
    )


# ─── In-chat media ───────────────────────────────────────────────────────────────

@router.message(F.photo | F.video | F.voice | F.sticker | F.document | F.animation)
async def handle_chat_media(message: Message, bot: Bot):
    await _forward_message(message, bot)


@router.message(F.text)
async def handle_chat_text(message: Message, bot: Bot):
    if message.text in MENU_BUTTONS:
        return
    if message.text.startswith("/"):
        return
    await _forward_message(message, bot)


async def _forward_message(message: Message, bot: Bot):
    user_id = message.from_user.id
    partner_id = get_partner(user_id)
    if not partner_id:
        return

    text_content = message.text or message.caption or ""
    if contains_url(text_content):
        await message.answer("🚫 <b>Реклама запрещена!</b> Ссылки не пересылаются.", parse_mode="HTML")
        return

    if await check_flood(message, user_id, bot):
        return

    log_text = text_content or f"[{message.content_type}]"
    append_chat_log(user_id, log_text)

    try:
        await message.copy_to(partner_id)
    except (TelegramForbiddenError, TelegramBadRequest):
        logger.info(f"Cannot send to {partner_id}")


async def check_flood(message: Message, user_id: int, bot: Bot) -> bool:
    u = get_user(user_id)

    # Модераторы и админы не подлежат антифлуду
    if u.get("is_moderator") or u.get("is_admin"):
        return False

    now = int(time.time())

    if now - u.get("first_message_time", 0) > FLOOD_WINDOW:
        u["message_count_in_window"] = 0
        u["first_message_time"] = now

    text = message.text or message.caption or ""

    if len(text) > FLOOD_MAX_LENGTH:
        await _apply_flood_ban(user_id, bot, message)
        return True

    u["message_count_in_window"] = u.get("message_count_in_window", 0) + 1

    if u["message_count_in_window"] >= FLOOD_MAX_MESSAGES:
        await _apply_flood_ban(user_id, bot, message)
        return True

    save_user(user_id)
    return False


async def _apply_flood_ban(user_id: int, bot: Bot, message: Message):
    u = get_user(user_id)
    u["ban_count"] = u.get("ban_count", 0) + 1
    partner_id = get_partner(user_id)

    end_chat(user_id)

    ban_duration = FLOOD_LONG_BAN_TIME if u["ban_count"] >= FLOOD_BAN_THRESHOLD else FLOOD_BAN_TIME
    ban_user(user_id, "Флуд в чате", ban_duration)

    hours = ban_duration // 3600
    await message.answer(
        f"⚠️ <b>Обнаружен флуд!</b>\n\n"
        f"Чат разорван. Вы заблокированы на {hours} час(а/ов).\n"
        f"Предупреждений: {u['ban_count']}/{FLOOD_BAN_THRESHOLD}",
        parse_mode="HTML"
    )

    if partner_id:
        try:
            pu = get_user(partner_id)
            await bot.send_message(
                partner_id,
                "⚠️ <b>Собеседник нарушил правила.</b>\n\nЧат завершён.",
                reply_markup=main_menu_kb(pu.get("is_admin"), pu.get("is_moderator")),
                parse_mode="HTML"
            )
        except Exception:
            pass


async def maybe_send_ad(user_id: int, bot: Bot):
    u = get_user(user_id)
    if u.get("is_admin"):
        return
    completed = u.get("chats_completed", 0)
    if completed > 0 and completed % AD_EVERY_N_CHATS == 0:
        ad = get_next_ad_for_user(user_id)
        if ad:
            try:
                if ad.get("media"):
                    if ad.get("media_type") == "photo":
                        await bot.send_photo(user_id, ad["media"], caption=ad.get("text", ""))
                    else:
                        await bot.send_video(user_id, ad["media"], caption=ad.get("text", ""))
                else:
                    await bot.send_message(user_id, f"📢 {ad.get('text', '')}")
            except Exception:
                pass


# ─── After chat callbacks ────────────────────────────────────────────────────────

@router.callback_query(F.data == "next_chat")
async def cb_next_chat(callback: CallbackQuery, bot: Bot):
    user_id = callback.from_user.id
    u = get_user(user_id)

    # Проверяем подписку перед новым чатом (админы и модераторы проходят без проверки)
    if not u.get("is_admin") and not u.get("is_moderator"):
        sponsors = get_sponsors()
        if sponsors:
            unsubscribed = await check_sponsors_for_user(user_id, bot)
            if unsubscribed:
                kb = check_subscription_kb(sponsors, unsubscribed)
                await callback.message.edit_text(
                    "📢 <b>Для начала чата подпишитесь на спонсоров:</b>",
                    reply_markup=kb,
                    parse_mode="HTML"
                )
                await callback.answer()
                return

    await callback.message.edit_reply_markup()
    await callback.message.answer(
        "🔍 <b>Ищем нового собеседника...</b>",
        reply_markup=searching_kb(),
        parse_mode="HTML"
    )
    add_to_queue(user_id)
    await try_match(user_id, bot)
    await callback.answer()


@router.callback_query(F.data == "go_menu")
async def cb_go_menu(callback: CallbackQuery):
    u = get_user(callback.from_user.id)
    await callback.message.edit_reply_markup()
    await callback.message.answer(
        "🏠 <b>Главное меню</b>",
        reply_markup=main_menu_kb(u.get("is_admin"), u.get("is_moderator")),
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data == "complain")
async def cb_complain(callback: CallbackQuery):
    user_id = callback.from_user.id
    pending = _pending_complaint_data.get(user_id)

    if not pending:
        await callback.answer("⚠️ Данные о чате не найдены.", show_alert=True)
        return

    complaint_id = add_complaint(
        complainant_id=user_id,
        accused_id=pending["accused_id"],
        logs=pending["logs"]
    )

    u = get_user(user_id)
    unfounded = u.get("unfounded_complaints", 0)

    await callback.message.edit_text(
        f"📝 <b>Жалоба принята!</b>\n\n"
        f"Мы рассмотрим её в ближайшее время.\n"
        f"⚠️ Если жалоба необоснована — это будет учтено.\n"
        + (f"У вас уже {unfounded} необоснованных жалоб.\n" if unfounded > 0 else ""),
        reply_markup=after_chat_kb(partner_gone=True),
        parse_mode="HTML"
    )
    await callback.answer("📝 Жалоба отправлена")


# ─── Periodic match check ────────────────────────────────────────────────────────

async def periodic_match_check(bot: Bot):
    while True:
        await asyncio.sleep(5)
        queue_copy = list(search_queue)
        matched = set()
        for uid in queue_copy:
            if uid in matched:
                continue
            partner = find_match(uid)
            if partner and partner not in matched:
                matched.add(uid)
                matched.add(partner)
                remove_from_queue(uid)
                remove_from_queue(partner)
                create_chat(uid, partner)
                msg = (
                    "✅ <b>Собеседник найден!</b>\n\n"
                    "🗨 Начинайте общаться анонимно!\n"
                    "Нажмите «❌ Закончить чат» чтобы завершить."
                )
                for send_uid in [uid, partner]:
                    try:
                        await bot.send_message(send_uid, msg, reply_markup=chat_kb(), parse_mode="HTML")
                    except Exception:
                        pass
