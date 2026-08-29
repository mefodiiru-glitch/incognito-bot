import time
import logging
from datetime import datetime
from aiogram import Router, F, Bot
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError

from utils.storage import (
    get_user, save_user, save_users, users,
    get_sponsors, add_sponsor, remove_sponsor, set_sponsor_timer,
    get_ads, add_ad, remove_ad, set_ad_timer,
    get_captchas, add_captcha, remove_captcha,
    get_pending_complaints, complaints, resolve_complaint,
    ban_user, unban_user, active_chats, end_chat, update_activity
)
from utils.helpers import format_timestamp, ban_until_text
from keyboards.inline import (
    admin_menu_kb, complaint_list_kb, complaint_action_kb,
    ban_duration_kb, confirm_end_all_kb,
    banned_list_kb, unban_confirm_kb,
    moder_list_kb, moder_action_kb,
    ads_menu_kb, ad_item_kb,
    sponsors_menu_kb, sponsor_item_kb,
)
from keyboards.reply import main_menu_kb

router = Router()
logger = logging.getLogger(__name__)

HELP_TEXT_STAFF = (
    "❓ <b>Инструкция для модератора/администратора</b>\n\n"
    "📋 <b>Жалобы</b> — просматривайте жалобы пользователей, изучайте лог чата и выносите решение.\n\n"
    "🚫 <b>Заблокированные</b> — список заблокированных пользователей, снятие бана досрочно.\n\n"
    "👮 <b>Модераторы</b> — список модераторов, их активность, снятие с должности (только для админа).\n\n"
    "📢 <b>Реклама</b> — создание и управление рекламными сообщениями. Можно задать дату авто-удаления.\n\n"
    "🤝 <b>Спонсоры</b> — добавление спонсоров. Каждый новый чат проверяет подписку пользователей.\n\n"
    "🛑 <b>Завершить все чаты</b> — экстренная остановка всех активных диалогов.\n\n"
    "🔄 <b>/reset</b> — сброс зависшего состояния.\n\n"
    "📌 <b>Формат даты таймера:</b> <code>ДД.ММ.ГГГГ</code>\nПример: <code>31.12.2025</code>"
)


def is_staff(user_id: int) -> bool:
    u = get_user(user_id)
    return u.get("is_admin") or u.get("is_moderator")


# ─── States ───────────────────────────────────────────────────────────────────

class AdminStates(StatesGroup):
    # Спонсоры
    add_sponsor_url = State()
    add_sponsor_channel = State()
    add_sponsor_title = State()
    sponsor_timer = State()
    # Реклама
    add_ad_content = State()
    ad_timer = State()
    # Капчи
    add_captcha_photo = State()
    add_captcha_answer = State()
    # Модератор
    add_moderator = State()
    # Бан
    ban_reason = State()


# ─── Main panel ───────────────────────────────────────────────────────────────

@router.message(F.text == "🛡 Админ-панель")
async def admin_panel(message: Message):
    if not is_staff(message.from_user.id):
        return
    update_activity(message.from_user.id)
    u = get_user(message.from_user.id)
    if u.get("is_moderator") and not u.get("is_admin"):
        u["moderation_actions"] = u.get("moderation_actions", 0) + 1
        save_user(message.from_user.id)
    await message.answer(
        "🛡 <b>Панель управления</b>\n\nВыберите раздел:",
        reply_markup=admin_menu_kb(),
        parse_mode="HTML"
    )


@router.message(F.text == "❓ Помощь")
async def help_staff(message: Message):
    user_id = message.from_user.id
    if is_staff(user_id):
        await message.answer(HELP_TEXT_STAFF, parse_mode="HTML")
        return
    # Для обычных пользователей — обработается в chat.py


@router.callback_query(F.data == "adm:back")
async def cb_adm_back(callback: CallbackQuery):
    if not is_staff(callback.from_user.id):
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return
    await callback.message.edit_text(
        "🛡 <b>Панель управления</b>\n\nВыберите раздел:",
        reply_markup=admin_menu_kb(),
        parse_mode="HTML"
    )
    await callback.answer()


# ─── Ads menu ─────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "adm:ads_menu")
async def cb_ads_menu(callback: CallbackQuery):
    if not is_staff(callback.from_user.id):
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return
    await callback.message.edit_text(
        "📢 <b>Управление рекламой</b>\n\nВыберите действие:",
        reply_markup=ads_menu_kb(),
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data == "adm:add_ad")
async def cb_add_ad(callback: CallbackQuery, state: FSMContext):
    if not is_staff(callback.from_user.id):
        return
    await state.set_state(AdminStates.add_ad_content)
    await callback.message.edit_text(
        "➕ <b>Создать рекламное сообщение</b>\n\n"
        "Отправьте сообщение которое должно стать рекламным.\n"
        "Можно текст, фото с подписью или видео с подписью.\n\n"
        "Это следующее сообщение которое вы отправите — станет рекламным.",
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(AdminStates.add_ad_content)
async def handle_add_ad(message: Message, state: FSMContext, bot: Bot):
    ad = {}
    if message.photo:
        ad["media"] = message.photo[-1].file_id
        ad["media_type"] = "photo"
        ad["text"] = message.caption or ""
    elif message.video:
        ad["media"] = message.video.file_id
        ad["media_type"] = "video"
        ad["text"] = message.caption or ""
    elif message.text:
        ad["text"] = message.text
    else:
        await message.answer("⚠️ Поддерживается текст, фото или видео.")
        return

    ad["created_at"] = int(time.time())
    add_ad(ad)
    await state.clear()

    ads = get_ads()
    await message.answer(
        f"✅ <b>Рекламное сообщение создано!</b>\n\n"
        f"Всего рекламных сообщений: {len(ads)}\n"
        f"Они чередуются по очереди для каждого пользователя каждые {5} чатов.",
        reply_markup=admin_menu_kb(),
        parse_mode="HTML"
    )


@router.callback_query(F.data == "adm:view_ads")
async def cb_view_ads(callback: CallbackQuery, bot: Bot):
    if not is_staff(callback.from_user.id):
        return
    ads = get_ads()
    if not ads:
        await callback.message.edit_text(
            "📢 <b>Рекламных сообщений нет.</b>",
            reply_markup=ads_menu_kb(),
            parse_mode="HTML"
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        f"📢 <b>Рекламные сообщения</b> ({len(ads)} шт.)\n\nОтправляю каждое отдельно 👇",
        reply_markup=ads_menu_kb(),
        parse_mode="HTML"
    )
    await callback.answer()

    for i, ad in enumerate(ads):
        expires = ""
        if ad.get("expires_at"):
            expires = f"\n⏰ Удалится: {format_timestamp(ad['expires_at'])}"

        caption = f"📢 <b>Реклама #{i+1}</b>{expires}"

        try:
            if ad.get("media"):
                if ad.get("media_type") == "photo":
                    await bot.send_photo(
                        callback.from_user.id,
                        ad["media"],
                        caption=f"{caption}\n\n{ad.get('text', '')}",
                        reply_markup=ad_item_kb(i),
                        parse_mode="HTML"
                    )
                else:
                    await bot.send_video(
                        callback.from_user.id,
                        ad["media"],
                        caption=f"{caption}\n\n{ad.get('text', '')}",
                        reply_markup=ad_item_kb(i),
                        parse_mode="HTML"
                    )
            else:
                await bot.send_message(
                    callback.from_user.id,
                    f"{caption}\n\n{ad.get('text', '')}",
                    reply_markup=ad_item_kb(i),
                    parse_mode="HTML"
                )
        except Exception as e:
            logger.error(f"Error sending ad preview: {e}")


@router.callback_query(F.data.startswith("adm:del_ad:"))
async def cb_del_ad(callback: CallbackQuery):
    if not is_staff(callback.from_user.id):
        return
    idx = int(callback.data.split(":")[2])
    remove_ad(idx)
    await callback.message.delete()
    await callback.answer("✅ Реклама удалена")


@router.callback_query(F.data.startswith("adm:ad_timer:"))
async def cb_ad_timer(callback: CallbackQuery, state: FSMContext):
    if not is_staff(callback.from_user.id):
        return
    idx = int(callback.data.split(":")[2])
    await state.update_data(ad_index=idx)
    await state.set_state(AdminStates.ad_timer)
    await callback.message.answer(
        "⏰ <b>Введите дату авто-удаления</b>\n\n"
        "Формат: <code>ДД.ММ.ГГГГ</code>\nПример: <code>31.12.2025</code>",
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(AdminStates.ad_timer)
async def handle_ad_timer(message: Message, state: FSMContext):
    try:
        dt = datetime.strptime(message.text.strip(), "%d.%m.%Y")
        expires_at = int(dt.timestamp())
    except ValueError:
        await message.answer("⚠️ Неверный формат. Используйте ДД.ММ.ГГГГ")
        return

    data = await state.get_data()
    set_ad_timer(data["ad_index"], expires_at)
    await state.clear()
    await message.answer(
        f"✅ Таймер установлен. Реклама удалится {message.text.strip()}",
        reply_markup=admin_menu_kb()
    )


# ─── Sponsors menu ────────────────────────────────────────────────────────────

@router.callback_query(F.data == "adm:sponsors_menu")
async def cb_sponsors_menu(callback: CallbackQuery):
    if not is_staff(callback.from_user.id):
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return
    sponsors = get_sponsors()
    await callback.message.edit_text(
        f"🤝 <b>Спонсоры</b> ({len(sponsors)} шт.)\n\n"
        "Каждый новый чат бот проверяет подписку пользователя на всех спонсоров.",
        reply_markup=sponsors_menu_kb(sponsors),
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data == "adm:add_sponsor")
async def cb_add_sponsor(callback: CallbackQuery, state: FSMContext):
    if not is_staff(callback.from_user.id):
        return
    await state.set_state(AdminStates.add_sponsor_url)
    await callback.message.edit_text(
        "➕ <b>Добавить спонсора — Шаг 1/3</b>\n\n"
        "Отправьте <b>ссылку</b> на канал или бота спонсора.\n"
        "Пример: <code>https://t.me/mychannel</code>",
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(AdminStates.add_sponsor_url)
async def handle_sponsor_url(message: Message, state: FSMContext):
    url = message.text.strip()
    if not url.startswith("http") and not url.startswith("@"):
        await message.answer("⚠️ Отправьте корректную ссылку. Пример: https://t.me/channel")
        return
    await state.update_data(sponsor_url=url)
    await state.set_state(AdminStates.add_sponsor_channel)
    await message.answer(
        "➕ <b>Шаг 2/3</b>\n\n"
        "Отправьте <b>username канала</b> для проверки подписки.\n"
        "Пример: <code>@mychannel</code>\n\n"
        "⚠️ Бот должен быть администратором в этом канале чтобы проверять подписки.",
        parse_mode="HTML"
    )


@router.message(AdminStates.add_sponsor_channel)
async def handle_sponsor_channel(message: Message, state: FSMContext, bot: Bot):
    raw = message.text.strip()
    channel_id = raw if raw.startswith("@") else "@" + raw

    # Валидируем канал
    await message.answer("⏳ Проверяю канал...")
    try:
        chat = await bot.get_chat(channel_id)
        verified_title = chat.title or channel_id
        await state.update_data(sponsor_channel_id=channel_id, verified_title=verified_title)
        await state.set_state(AdminStates.add_sponsor_title)
        await message.answer(
            f"✅ Канал найден: <b>{verified_title}</b>\n\n"
            f"➕ <b>Шаг 3/3</b>\n"
            f"Введите <b>название</b> которое будут видеть пользователи:",
            parse_mode="HTML"
        )
    except Exception:
        await message.answer(
            f"❌ <b>Канал {channel_id} не найден.</b>\n\n"
            "Убедитесь что:\n"
            "• Username введён верно\n"
            "• Бот добавлен в канал как администратор\n\n"
            "Попробуйте ещё раз:",
            parse_mode="HTML"
        )


@router.message(AdminStates.add_sponsor_title)
async def handle_sponsor_title(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    title = message.text.strip()

    new_sponsor = {
        "title": title,
        "url": data["sponsor_url"],
        "channel_id": data["sponsor_channel_id"],
        "verified_title": data.get("verified_title", title),
        "created_at": int(time.time()),
    }
    add_sponsor(new_sponsor)
    await state.clear()

    await message.answer(
        f"✅ <b>Спонсор добавлен!</b>\n\n"
        f"📢 Название: {title}\n"
        f"🔗 Ссылка: {new_sponsor['url']}\n"
        f"📋 Канал: {new_sponsor['channel_id']}\n\n"
        f"⏳ Уведомляю всех пользователей...",
        reply_markup=admin_menu_kb(),
        parse_mode="HTML"
    )

    # Уведомляем всех зарегистрированных пользователей
    from utils.storage import users
    from keyboards.inline import check_subscription_kb, get_sponsors
    sponsors = get_sponsors()
    notified = 0
    failed = 0
    for uid, u in users.items():
        if not u.get("is_registered"):
            continue
        if u.get("is_admin"):
            continue
        # Проверяем подписан ли пользователь
        try:
            member = await bot.get_chat_member(new_sponsor["channel_id"], uid)
            if member.status not in ("left", "kicked", "banned"):
                continue  # Уже подписан
        except Exception:
            continue

        # Не подписан — отправляем уведомление
        try:
            kb = check_subscription_kb(sponsors, [sponsors.index(new_sponsor)])
            await bot.send_message(
                uid,
                f"📢 <b>Новый спонсор!</b>\n\n"
                f"Для продолжения использования бота подпишитесь на канал:\n"
                f"<b>{title}</b>\n\n"
                f"Подписка будет проверена при следующем запуске чата.",
                reply_markup=kb,
                parse_mode="HTML"
            )
            notified += 1
        except Exception:
            failed += 1

    if notified > 0:
        await message.answer(
            f"📊 <b>Уведомления отправлены</b>\n"
            f"Отправлено: {notified} пользователям\n"
            f"Не доставлено: {failed} (заблокировали бота)",
            parse_mode="HTML"
        )


@router.callback_query(F.data.startswith("adm:sponsor_view:"))
async def cb_sponsor_view(callback: CallbackQuery):
    if not is_staff(callback.from_user.id):
        return
    idx = int(callback.data.split(":")[2])
    sponsors = get_sponsors()
    if idx >= len(sponsors):
        await callback.answer("⚠️ Спонсор не найден", show_alert=True)
        return
    sp = sponsors[idx]
    expires = f"\n⏰ Удалится: {format_timestamp(sp['expires_at'])}" if sp.get("expires_at") else ""
    text = (
        f"🤝 <b>{sp.get('title', '—')}</b>\n\n"
        f"🔗 {sp.get('url', '—')}\n"
        f"📋 ID: {sp.get('channel_id', '—')}"
        f"{expires}"
    )
    await callback.message.edit_text(text, reply_markup=sponsor_item_kb(idx), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data.startswith("adm:del_sponsor:"))
async def cb_del_sponsor(callback: CallbackQuery):
    if not is_staff(callback.from_user.id):
        return
    idx = int(callback.data.split(":")[2])
    remove_sponsor(idx)
    await callback.answer("✅ Спонсор удалён")
    # Обновляем список
    sponsors = get_sponsors()
    await callback.message.edit_text(
        f"🤝 <b>Спонсоры</b> ({len(sponsors)} шт.)",
        reply_markup=sponsors_menu_kb(sponsors),
        parse_mode="HTML"
    )


@router.callback_query(F.data.startswith("adm:sponsor_timer:"))
async def cb_sponsor_timer(callback: CallbackQuery, state: FSMContext):
    if not is_staff(callback.from_user.id):
        return
    idx = int(callback.data.split(":")[2])
    await state.update_data(sponsor_index=idx)
    await state.set_state(AdminStates.sponsor_timer)
    await callback.message.answer(
        "⏰ <b>Введите дату авто-удаления спонсора</b>\n\n"
        "Формат: <code>ДД.ММ.ГГГГ</code>\nПример: <code>31.12.2025</code>",
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(AdminStates.sponsor_timer)
async def handle_sponsor_timer(message: Message, state: FSMContext):
    try:
        dt = datetime.strptime(message.text.strip(), "%d.%m.%Y")
        expires_at = int(dt.timestamp())
    except ValueError:
        await message.answer("⚠️ Неверный формат. Используйте ДД.ММ.ГГГГ")
        return

    data = await state.get_data()
    set_sponsor_timer(data["sponsor_index"], expires_at)
    await state.clear()
    await message.answer(
        f"✅ Таймер установлен. Спонсор удалится {message.text.strip()}",
        reply_markup=admin_menu_kb()
    )


# ─── Captchas ─────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "adm:add_captcha")
async def cb_add_captcha(callback: CallbackQuery, state: FSMContext):
    if not is_staff(callback.from_user.id):
        return
    await state.set_state(AdminStates.add_captcha_photo)
    await callback.message.edit_text(
        "➕ <b>Добавить капчу</b>\n\nОтправьте изображение капчи:",
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(AdminStates.add_captcha_photo, F.photo)
async def handle_captcha_photo(message: Message, state: FSMContext, bot: Bot):
    import os
    from config import CAPTCHAS_DIR

    file_id = message.photo[-1].file_id
    file = await bot.get_file(file_id)
    captcha_id = f"captcha_{int(time.time())}"
    path = os.path.join(CAPTCHAS_DIR, f"{captcha_id}.jpg")

    await bot.download_file(file.file_path, path)
    await state.update_data(captcha_path=path, captcha_id=captcha_id)
    await state.set_state(AdminStates.add_captcha_answer)
    await message.answer("✅ Фото получено. Теперь введите правильный ответ:")


@router.message(AdminStates.add_captcha_answer)
async def handle_captcha_answer(message: Message, state: FSMContext):
    data = await state.get_data()
    add_captcha({"id": data.get("captcha_id"), "path": data.get("captcha_path"), "answer": message.text.strip()})
    await state.clear()
    await message.answer("✅ Капча добавлена!", reply_markup=admin_menu_kb())


@router.callback_query(F.data == "adm:del_captcha")
async def cb_del_captcha(callback: CallbackQuery):
    if not is_staff(callback.from_user.id):
        return
    captchas = get_captchas()
    if not captchas:
        await callback.answer("Список капч пуст", show_alert=True)
        return

    from keyboards.inline import InlineKeyboardMarkup, InlineKeyboardButton
    buttons = []
    for i, c in enumerate(captchas):
        buttons.append([InlineKeyboardButton(
            text=f"🗑 Капча #{i+1} (ответ: {c.get('answer', '?')})",
            callback_data=f"adm:del_cap_i:{i}"
        )])
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="adm:back")])
    kb = InlineKeyboardMarkup(inline_keyboard=buttons)

    await callback.message.edit_text("➖ <b>Удалить капчу:</b>", reply_markup=kb, parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data.startswith("adm:del_cap_i:"))
async def cb_del_cap_confirm(callback: CallbackQuery):
    idx = int(callback.data.split(":")[2])
    remove_captcha(idx)
    await callback.answer("✅ Капча удалена")
    await cb_del_captcha(callback)


# ─── Complaints ───────────────────────────────────────────────────────────────

@router.callback_query(F.data == "adm:complaints")
async def cb_complaints(callback: CallbackQuery):
    if not is_staff(callback.from_user.id):
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return
    pending = get_pending_complaints()
    if not pending:
        await callback.message.edit_text(
            "📋 <b>Жалобы</b>\n\n✅ Нет активных жалоб.",
            reply_markup=admin_menu_kb(),
            parse_mode="HTML"
        )
    else:
        await callback.message.edit_text(
            f"📋 <b>Жалобы</b>\n\nОжидает рассмотрения: {len(pending)}",
            reply_markup=complaint_list_kb(pending),
            parse_mode="HTML"
        )
    await callback.answer()


@router.callback_query(F.data.startswith("adm:view_complaint:"))
async def cb_view_complaint(callback: CallbackQuery):
    if not is_staff(callback.from_user.id):
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    complaint_id = callback.data.split(":", 2)[2]
    c = complaints.get(complaint_id)
    if not c:
        await callback.answer("⚠️ Жалоба не найдена", show_alert=True)
        return

    complainant = get_user(c["complainant"])
    accused = get_user(c["accused"])

    log_lines = []
    for entry in c.get("logs", [])[-20:]:
        uid = entry.get("user_id")
        side = "👤 Жалобщик" if uid == c["complainant"] else "⚠️ Обвиняемый"
        t = format_timestamp(entry.get("time", 0))
        log_lines.append(f"<code>[{t}]</code> {side}: {entry.get('text', '')[:100]}")

    log_text = "\n".join(log_lines) or "— лог пуст —"

    text = (
        f"📋 <b>Жалоба #{complaint_id[-6:]}</b>\n\n"
        f"👤 <b>Жалобщик:</b> @{complainant.get('username') or c['complainant']}\n"
        f"   Необоснованных жалоб: {complainant.get('unfounded_complaints', 0)}\n\n"
        f"⚠️ <b>Обвиняемый:</b> @{accused.get('username') or c['accused']}\n"
        f"   Получено жалоб: {accused.get('complaints_received', 0)}\n"
        f"   Банов: {accused.get('ban_count', 0)}\n\n"
        f"💬 <b>Лог чата (последние 20):</b>\n{log_text}"
    )

    await callback.message.edit_text(text, reply_markup=complaint_action_kb(complaint_id), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data.startswith("adm:guilty:"))
async def cb_guilty(callback: CallbackQuery, state: FSMContext):
    if not is_staff(callback.from_user.id):
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    complaint_id = callback.data.split(":", 2)[2]
    await state.update_data(complaint_id=complaint_id)

    c = complaints.get(complaint_id)
    accused = get_user(c["accused"])

    await callback.message.edit_text(
        f"⚠️ <b>Обвиняемый виновен</b>\n\n"
        f"Пользователь: @{accused.get('username') or c['accused']}\n"
        f"Жалоб получено: {accused.get('complaints_received', 0)}\n\n"
        f"Выберите срок блокировки:",
        reply_markup=ban_duration_kb(complaint_id),
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data.startswith("adm:ban:"))
async def cb_ban_accused(callback: CallbackQuery, state: FSMContext):
    if not is_staff(callback.from_user.id):
        return
    parts = callback.data.split(":")
    complaint_id = parts[2]
    duration = int(parts[3])
    await state.update_data(complaint_id=complaint_id, ban_duration=duration)
    await state.set_state(AdminStates.ban_reason)
    await callback.message.edit_text("📝 <b>Введите причину блокировки:</b>", parse_mode="HTML")
    await callback.answer()


@router.message(AdminStates.ban_reason)
async def handle_ban_reason(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    complaint_id = data.get("complaint_id")
    duration = data.get("ban_duration", 86400)
    reason = message.text

    c = complaints.get(complaint_id)
    if not c:
        await state.clear()
        await message.answer("⚠️ Жалоба не найдена.")
        return

    accused_id = c["accused"]
    accused = get_user(accused_id)

    # Нельзя забанить модератора или администратора через жалобы
    if accused.get("is_moderator") or accused.get("is_admin"):
        resolve_complaint(complaint_id, "resolved_guilty")
        await state.clear()
        await message.answer(
            f"⚠️ <b>Нельзя забанить модератора/администратора через жалобы.</b>\n\n"
            f"Пользователь: @{accused.get('username') or accused_id}\n"
            f"Жалоба закрыта без наказания.",
            reply_markup=admin_menu_kb(),
            parse_mode="HTML"
        )
        return

    ban_user(accused_id, reason, duration)
    resolve_complaint(complaint_id, "resolved_guilty")

    # Считаем действие модератора
    mod_id = message.from_user.id
    mu = get_user(mod_id)
    mu["moderation_actions"] = mu.get("moderation_actions", 0) + 1
    save_user(mod_id)

    await state.clear()
    dur_text = "навсегда" if duration == -1 else f"{duration // 3600}ч"

    await message.answer(
        f"✅ <b>Пользователь заблокирован</b>\nСрок: {dur_text}\nПричина: {reason}",
        reply_markup=admin_menu_kb(),
        parse_mode="HTML"
    )
    try:
        await bot.send_message(accused_id, f"🚫 <b>Вы заблокированы</b>\n\nПричина: {reason}\nСрок: {dur_text}", parse_mode="HTML")
    except Exception:
        pass
    try:
        await bot.send_message(c["complainant"], "✅ <b>Ваша жалоба рассмотрена.</b>\nНарушитель получил наказание.", parse_mode="HTML")
    except Exception:
        pass


@router.callback_query(F.data.startswith("adm:not_guilty:"))
async def cb_not_guilty(callback: CallbackQuery, bot: Bot):
    if not is_staff(callback.from_user.id):
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    complaint_id = callback.data.split(":", 2)[2]
    c = complaints.get(complaint_id)
    if not c:
        await callback.answer("⚠️ Жалоба не найдена", show_alert=True)
        return

    complainant_id = c["complainant"]
    cu = get_user(complainant_id)

    # Модераторы и админы не получают наказания за необоснованные жалобы
    if cu.get("is_moderator") or cu.get("is_admin"):
        resolve_complaint(complaint_id, "resolved_not_guilty")
        await callback.message.edit_text(
            "✅ Жалоба закрыта. Жалобщик — модератор/администратор, наказание не применяется.",
            reply_markup=admin_menu_kb(),
            parse_mode="HTML"
        )
        await callback.answer()
        return

    cu["unfounded_complaints"] = cu.get("unfounded_complaints", 0) + 1
    save_user(complainant_id)

    # Считаем действие модератора
    mod_id = callback.from_user.id
    mu = get_user(mod_id)
    mu["moderation_actions"] = mu.get("moderation_actions", 0) + 1
    save_user(mod_id)

    unfounded = cu["unfounded_complaints"]
    resolve_complaint(complaint_id, "resolved_not_guilty")

    if unfounded < 3:
        punishment_text = f"⚠️ Предупреждение ({unfounded}/3)"
    elif unfounded < 30:
        ban_user(complainant_id, "Необоснованные жалобы", 3600)
        punishment_text = f"🚫 Бан на 1 час (жалоба №{unfounded})"
    else:
        ban_user(complainant_id, "Систематические необоснованные жалобы", 86400)
        punishment_text = "🚫 Бан на 24 часа"

    try:
        await bot.send_message(
            complainant_id,
            f"❌ <b>Ваша жалоба признана необоснованной.</b>\n\n"
            f"Всего необоснованных жалоб: {unfounded}\n{punishment_text}",
            parse_mode="HTML"
        )
    except Exception:
        pass

    await callback.message.edit_text(
        f"✅ Жалоба закрыта. Жалобщик: {punishment_text}",
        reply_markup=admin_menu_kb(),
        parse_mode="HTML"
    )
    await callback.answer()


# ─── Banned users list ────────────────────────────────────────────────────────

@router.callback_query(F.data == "adm:banned_list")
async def cb_banned_list(callback: CallbackQuery):
    if not is_staff(callback.from_user.id):
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    banned = [
        (uid, u) for uid, u in users.items()
        if u.get("is_banned") and (u.get("ban_until") == -1 or u.get("ban_until", 0) > time.time())
    ]

    if not banned:
        await callback.message.edit_text(
            "✅ <b>Заблокированных пользователей нет.</b>",
            reply_markup=admin_menu_kb(),
            parse_mode="HTML"
        )
    else:
        await callback.message.edit_text(
            f"🚫 <b>Заблокированные пользователи</b>\n\nВсего: {len(banned)}",
            reply_markup=banned_list_kb(banned),
            parse_mode="HTML"
        )
    await callback.answer()


@router.callback_query(F.data.startswith("adm:unban_view:"))
async def cb_unban_view(callback: CallbackQuery):
    if not is_staff(callback.from_user.id):
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    target_id = int(callback.data.split(":")[2])
    u = get_user(target_id)
    username = u.get("username") or str(target_id)
    until_text = "навсегда" if u.get("ban_until") == -1 else ban_until_text(u.get("ban_until", 0))

    text = (
        f"🚫 <b>Заблокированный пользователь</b>\n\n"
        f"👤 @{username} (ID: <code>{target_id}</code>)\n"
        f"📋 Причина: {u.get('ban_reason') or '—'}\n"
        f"⏳ До снятия: <b>{until_text}</b>\n"
        f"🔢 Всего банов: {u.get('ban_count', 0)}\n"
        f"📩 Жалоб получено: {u.get('complaints_received', 0)}"
    )
    await callback.message.edit_text(text, reply_markup=unban_confirm_kb(target_id), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data.startswith("adm:unban:"))
async def cb_unban(callback: CallbackQuery, bot: Bot):
    if not is_staff(callback.from_user.id):
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    target_id = int(callback.data.split(":")[2])
    unban_user(target_id)
    u = get_user(target_id)
    username = u.get("username") or str(target_id)

    try:
        await bot.send_message(target_id, "✅ <b>Ваша блокировка снята досрочно администратором.</b>\n\nДобро пожаловать обратно!", parse_mode="HTML")
    except Exception:
        pass

    await callback.message.edit_text(
        f"✅ Пользователь @{username} разблокирован.",
        reply_markup=admin_menu_kb(),
        parse_mode="HTML"
    )
    await callback.answer("✅ Блокировка снята")


# ─── Moderators list ──────────────────────────────────────────────────────────

@router.callback_query(F.data == "adm:moder_list")
async def cb_moder_list(callback: CallbackQuery):
    if not is_staff(callback.from_user.id):
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    caller_id = callback.from_user.id
    staff = [
        (uid, u) for uid, u in users.items()
        if (u.get("is_admin") or u.get("is_moderator")) and uid != caller_id
    ]

    if not staff:
        await callback.message.edit_text(
            "👮 <b>Других модераторов и администраторов нет.</b>",
            reply_markup=moder_list_kb([]),
            parse_mode="HTML"
        )
    else:
        await callback.message.edit_text(
            f"👮 <b>Модераторы и администраторы</b>\n\nВсего: {len(staff)}",
            reply_markup=moder_list_kb(staff),
            parse_mode="HTML"
        )
    await callback.answer()


@router.callback_query(F.data.startswith("adm:moder_view:"))
async def cb_moder_view(callback: CallbackQuery):
    if not is_staff(callback.from_user.id):
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    target_id = int(callback.data.split(":")[2])
    u = get_user(target_id)
    username = u.get("username") or str(target_id)
    role = "👑 Администратор" if u.get("is_admin") else "👮 Модератор"

    last_active = u.get("last_active", 0)
    if last_active:
        now = int(time.time())
        diff = now - last_active
        if diff < 60:
            active_text = "🟢 Только что"
        elif diff < 3600:
            active_text = f"🟡 {diff // 60} мин назад"
        elif diff < 86400:
            active_text = f"🟠 {diff // 3600} ч назад"
        else:
            active_text = f"🔴 {diff // 86400} дн назад ({format_timestamp(last_active)})"
    else:
        active_text = "⚪ Нет данных"

    text = (
        f"{role}\n\n"
        f"👤 @{username} (ID: <code>{target_id}</code>)\n"
        f"🕐 Последняя активность: {active_text}\n"
        f"⚖️ Решений по жалобам: {u.get('moderation_actions', 0)}\n"
        f"📩 Жалоб получено: {u.get('complaints_received', 0)}"
    )

    await callback.message.edit_text(text, reply_markup=moder_action_kb(target_id, u.get("is_admin", False)), parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data == "adm:add_moder")
async def cb_add_moder(callback: CallbackQuery, state: FSMContext):
    u = get_user(callback.from_user.id)
    if not u.get("is_admin"):
        await callback.answer("⛔ Только для администраторов", show_alert=True)
        return
    await state.set_state(AdminStates.add_moderator)
    await callback.message.edit_text(
        "👮 <b>Назначить модератора</b>\n\n"
        "Введите <b>@username</b> или <b>user_id</b> пользователя:",
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(AdminStates.add_moderator)
async def handle_add_moderator(message: Message, state: FSMContext, bot: Bot):
    text = message.text.strip()
    if not text:
        await message.answer("⚠️ Введите @username или user_id.")
        return

    target_id = None
    target_username = None

    if text.startswith("@"):
        target_username = text[1:].lower()
        # Ищем пользователя по username в базе
        for uid, u in users.items():
            if u.get("username", "").lower() == target_username:
                target_id = uid
                break
        if target_id is None:
            await message.answer(f"⚠️ Пользователь @{target_username} не найден в базе бота.\nОн должен хотя бы раз запустить бота (/start).")
            return
    elif text.isdigit():
        target_id = int(text)
    else:
        await message.answer("⚠️ Введите @username или числовой user_id.")
        return

    tu = get_user(target_id)
    if tu.get("is_moderator") or tu.get("is_admin"):
        await message.answer("⚠️ Этот пользователь уже является модератором или администратором.")
        return

    tu["is_moderator"] = True
    save_user(target_id)
    await state.clear()

    username_display = f"@{tu.get('username')}" if tu.get("username") else str(target_id)
    await message.answer(f"✅ Пользователь {username_display} назначен модератором!", reply_markup=admin_menu_kb())

    try:
        await bot.send_message(target_id, "👮 <b>Вы назначены модератором!</b>", parse_mode="HTML")
    except Exception:
        pass


@router.callback_query(F.data.startswith("adm:demote:"))
async def cb_demote(callback: CallbackQuery, bot: Bot):
    caller = get_user(callback.from_user.id)
    if not caller.get("is_admin"):
        await callback.answer("⛔ Только главный администратор может снимать с должности", show_alert=True)
        return

    target_id = int(callback.data.split(":")[2])
    u = get_user(target_id)
    username = u.get("username") or str(target_id)
    was_admin = u.get("is_admin")

    u["is_admin"] = False
    u["is_moderator"] = False
    save_user(target_id)

    role_text = "администратора" if was_admin else "модератора"

    try:
        await bot.send_message(target_id, f"❌ <b>Вы сняты с должности {role_text}.</b>", parse_mode="HTML")
    except Exception:
        pass

    await callback.message.edit_text(
        f"✅ Пользователь @{username} снят с должности {role_text}.",
        reply_markup=admin_menu_kb(),
        parse_mode="HTML"
    )
    await callback.answer("✅ Готово")


# ─── End all chats ────────────────────────────────────────────────────────────

@router.callback_query(F.data == "adm:end_all_chats")
async def cb_end_all_chats(callback: CallbackQuery):
    if not is_staff(callback.from_user.id):
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    count = len(active_chats)
    if count == 0:
        await callback.answer("✅ Активных чатов нет", show_alert=True)
        return

    await callback.message.edit_text(
        f"🛑 <b>Завершить все чаты?</b>\n\nСейчас активно: <b>{count}</b>",
        reply_markup=confirm_end_all_kb(),
        parse_mode="HTML"
    )
    await callback.answer()


@router.callback_query(F.data == "adm:end_all_confirm")
async def cb_end_all_confirm(callback: CallbackQuery, bot: Bot):
    if not is_staff(callback.from_user.id):
        await callback.answer("⛔ Нет доступа", show_alert=True)
        return

    chats_snapshot = list(active_chats.items())
    count = len(chats_snapshot)
    active_chats.clear()

    notified = set()
    for cid, chat in chats_snapshot:
        u1_id = chat.get("user1")
        u2_id = chat.get("user2")
        for target in [u1_id, u2_id]:
            if not target or target in notified:
                continue
            notified.add(target)
            if target in users:
                users[target]["current_chat_partner"] = None
                users[target]["chats_completed"] = users[target].get("chats_completed", 0) + 1
            u = get_user(target)
            try:
                await bot.send_message(
                    target,
                    "🛑 <b>Чат завершён администратором.</b>\n\nВы можете начать новый чат в главном меню.",
                    reply_markup=main_menu_kb(u.get("is_admin"), u.get("is_moderator")),
                    parse_mode="HTML"
                )
            except Exception:
                pass

    save_users()

    await callback.message.edit_text(
        f"✅ <b>Готово!</b>\n\nЗавершено чатов: <b>{count}</b>\nУведомлено: <b>{len(notified)}</b>",
        reply_markup=admin_menu_kb(),
        parse_mode="HTML"
    )
    await callback.answer("✅ Все чаты завершены")


# ─── Check subscription callback ─────────────────────────────────────────────

@router.callback_query(F.data == "check_sub")
async def cb_check_sub(callback: CallbackQuery, bot: Bot):
    from utils.storage import get_sponsors
    from keyboards.inline import check_subscription_kb

    user_id = callback.from_user.id
    sponsors = get_sponsors()

    unsubscribed = []
    for i, sp in enumerate(sponsors):
        try:
            member = await bot.get_chat_member(sp["channel_id"], user_id)
            if member.status in ("left", "kicked", "banned"):
                unsubscribed.append(i)
        except Exception:
            pass

    if unsubscribed:
        kb = check_subscription_kb(sponsors, unsubscribed)
        await callback.message.edit_text(
            "📢 <b>Ещё не все подписки выполнены!</b>\n\n"
            + "\n".join(f"• {sponsors[i].get('title', 'Канал')}" for i in unsubscribed),
            reply_markup=kb,
            parse_mode="HTML"
        )
        await callback.answer("⚠️ Подпишитесь на всех спонсоров", show_alert=True)
    else:
        u = get_user(user_id)
        try:
            await callback.message.delete()
        except Exception:
            pass
        await callback.message.answer(
            "✅ <b>Спасибо! Все подписки подтверждены.</b>",
            reply_markup=main_menu_kb(u.get("is_admin"), u.get("is_moderator")),
            parse_mode="HTML"
        )
        await callback.answer("✅ Доступ открыт!")
