import time
from typing import Callable, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import Message, CallbackQuery, TelegramObject

from utils.storage import get_user, is_banned, get_sponsors, save_user
from utils.helpers import ban_until_text
from keyboards.inline import check_subscription_kb


MONETIZATION_BYPASS_CALLBACKS = {"check_sub", "accept_agreement", "captcha_retry"}
ADMIN_BYPASS_CALLBACKS_PREFIX = "adm:"

# Обходные хендлеры (не нуждаются в проверке бана и монетизации)
BYPASS_COMMANDS = {"/start"}


class BanCheckMiddleware(BaseMiddleware):
    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict], Awaitable[Any]],
        event: TelegramObject,
        data: dict,
    ) -> Any:
        user_id = None
        if isinstance(event, Message):
            user_id = event.from_user.id
        elif isinstance(event, CallbackQuery):
            user_id = event.from_user.id

        if user_id:
            u = get_user(user_id)
            if is_banned(user_id):
                remaining = ban_until_text(u["ban_until"])
                msg = (
                    f"🚫 <b>Вы заблокированы</b>\n\n"
                    f"📋 Причина: {u['ban_reason'] or 'нарушение правил'}\n"
                    f"⏳ До снятия: <b>{remaining}</b>"
                )
                if isinstance(event, Message):
                    await event.answer(msg, parse_mode="HTML")
                elif isinstance(event, CallbackQuery):
                    await event.answer("🚫 Вы заблокированы", show_alert=True)
                return
        return await handler(event, data)


class MonetizationMiddleware(BaseMiddleware):
    def __init__(self, bot):
        self.bot = bot

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict], Awaitable[Any]],
        event: TelegramObject,
        data: dict,
    ) -> Any:
        sponsors = get_sponsors()
        if not sponsors:
            return await handler(event, data)

        user_id = None
        if isinstance(event, Message):
            # Пропускаем команды
            if event.text and event.text.startswith("/"):
                return await handler(event, data)
            user_id = event.from_user.id
        elif isinstance(event, CallbackQuery):
            # Пропускаем служебные коллбэки
            if event.data and (
                event.data in MONETIZATION_BYPASS_CALLBACKS
                or event.data.startswith(ADMIN_BYPASS_CALLBACKS_PREFIX)
                or event.data == "check_sub"
            ):
                return await handler(event, data)
            user_id = event.from_user.id

        if user_id:
            u = get_user(user_id)
            # Админы и модераторы не проходят монетизацию
            if u.get("is_admin") or u.get("is_moderator"):
                return await handler(event, data)

            unsubscribed = await self._check_sponsors(user_id, sponsors)
            if unsubscribed:
                kb = check_subscription_kb(sponsors, unsubscribed)
                text = (
                    "📢 <b>Для использования бота подпишитесь на наших спонсоров:</b>\n\n"
                    + "\n".join(f"• {sponsors[i].get('title', 'Канал')}" for i in unsubscribed)
                )
                if isinstance(event, Message):
                    await event.answer(text, reply_markup=kb, parse_mode="HTML")
                elif isinstance(event, CallbackQuery):
                    await event.message.edit_text(text, reply_markup=kb, parse_mode="HTML")
                return

        return await handler(event, data)

    async def _check_sponsors(self, user_id: int, sponsors: list) -> list:
        unsubscribed = []
        for i, sp in enumerate(sponsors):
            try:
                member = await self.bot.get_chat_member(sp["channel_id"], user_id)
                if member.status in ("left", "kicked", "banned"):
                    unsubscribed.append(i)
            except Exception:
                # Если бот не может проверить — пропускаем
                pass
        return unsubscribed
