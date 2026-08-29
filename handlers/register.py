import time
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from utils.storage import get_user, save_user, get_captchas, get_sponsors
from utils.helpers import age_to_group
from utils.captcha import get_random_captcha, check_captcha_answer
from keyboards.inline import gender_inline_kb, agreement_kb, captcha_retry_kb
from keyboards.reply import main_menu_kb
from config import CAPTCHA_MAX_ATTEMPTS, CAPTCHA_BAN_TIME

router = Router()


class RegStates(StatesGroup):
    waiting_gender = State()
    waiting_age = State()
    waiting_captcha = State()
    waiting_agreement = State()


async def start_registration(message: Message, state: FSMContext = None):
    await message.answer(
        "👋 <b>Добро пожаловать в анонимный чат!</b>\n\n"
        "Для начала пройдите короткую регистрацию.\n\n"
        "👤 <b>Выберите ваш пол:</b>",
        reply_markup=gender_inline_kb(),
        parse_mode="HTML"
    )


@router.callback_query(F.data.startswith("reg_gender:"))
async def cb_gender(callback: CallbackQuery, state: FSMContext):
    gender = callback.data.split(":")[1]
    user_id = callback.from_user.id
    u = get_user(user_id)
    u["gender"] = gender
    save_user(user_id)

    await callback.message.edit_text(
        f"✅ Пол выбран: {'👨 Мужской' if gender == 'male' else '👩 Женский'}\n\n"
        "🎂 <b>Введите ваш возраст</b> (число):",
        parse_mode="HTML"
    )
    await state.set_state(RegStates.waiting_age)
    await callback.answer()


@router.message(RegStates.waiting_age)
async def handle_age(message: Message, state: FSMContext):
    text = message.text.strip()
    if not text.isdigit():
        await message.answer("⚠️ Пожалуйста, введите возраст числом.")
        return

    age = int(text)
    group = age_to_group(age)
    if not group:
        await message.answer("⚠️ Введите корректный возраст (0-120).")
        return

    user_id = message.from_user.id
    u = get_user(user_id)
    u["age_group"] = group
    save_user(user_id)

    captchas = get_captchas()
    if captchas:
        await send_captcha(message, state, user_id)
    else:
        await send_agreement(message, state)


async def send_captcha(message: Message, state: FSMContext, user_id: int):
    u = get_user(user_id)
    used = u.get("used_captchas", [])
    captcha = get_random_captcha(used)

    if not captcha:
        await send_agreement(message, state)
        return

    await state.update_data(current_captcha=captcha)
    await state.set_state(RegStates.waiting_captcha)

    from aiogram.types import FSInputFile
    try:
        photo = FSInputFile(captcha["path"])
        await message.answer_photo(
            photo,
            caption=(
                "🔐 <b>Подтвердите, что вы не робот!</b>\n\n"
                f"Попытка {u.get('failed_captcha_attempts', 0) + 1}/{CAPTCHA_MAX_ATTEMPTS}\n"
                "Введите текст с картинки:"
            ),
            parse_mode="HTML"
        )
    except Exception:
        await message.answer(
            "🔐 <b>Введите ответ на капчу:</b>",
            parse_mode="HTML"
        )


@router.message(RegStates.waiting_captcha)
async def handle_captcha(message: Message, state: FSMContext):
    user_id = message.from_user.id
    u = get_user(user_id)
    data = await state.get_data()
    captcha = data.get("current_captcha")

    if not captcha:
        await send_agreement(message, state)
        return

    if check_captcha_answer(captcha, message.text or ""):
        u["failed_captcha_attempts"] = 0
        u["used_captchas"] = []
        save_user(user_id)
        await send_agreement(message, state)
    else:
        u["failed_captcha_attempts"] = u.get("failed_captcha_attempts", 0) + 1
        used = u.get("used_captchas", [])
        if captcha.get("id") not in used:
            used.append(captcha.get("id"))
        u["used_captchas"] = used
        u["last_captcha_attempt_time"] = int(time.time())
        save_user(user_id)

        attempts = u["failed_captcha_attempts"]
        if attempts >= CAPTCHA_MAX_ATTEMPTS:
            from utils.storage import ban_user
            ban_user(user_id, "Превышено число попыток капчи", CAPTCHA_BAN_TIME)
            u["failed_captcha_attempts"] = 0
            u["used_captchas"] = []
            save_user(user_id)
            await state.clear()
            await message.answer(
                "🚫 <b>Превышено число попыток!</b>\n\n"
                "Вы временно заблокированы на 24 часа.\n"
                "Нажмите кнопку ниже после истечения времени.",
                reply_markup=captcha_retry_kb(),
                parse_mode="HTML"
            )
        else:
            await message.answer(
                f"❌ <b>Неверный ответ!</b>\n\n"
                f"Осталось попыток: {CAPTCHA_MAX_ATTEMPTS - attempts}",
                parse_mode="HTML"
            )
            await send_captcha(message, state, user_id)


@router.callback_query(F.data == "captcha_retry")
async def cb_captcha_retry(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    u = get_user(user_id)

    if u["ban_until"] != -1 and time.time() > u["ban_until"]:
        u["is_banned"] = False
        u["ban_reason"] = ""
        u["ban_until"] = 0
        u["failed_captcha_attempts"] = 0
        u["used_captchas"] = []
        save_user(user_id)
        await callback.message.edit_text("✅ Время вышло! Попробуйте снова.", parse_mode="HTML")
        await send_captcha(callback.message, state, user_id)
    else:
        from utils.helpers import ban_until_text
        remaining = ban_until_text(u["ban_until"])
        await callback.answer(f"⏳ Ещё нельзя. Осталось: {remaining}", show_alert=True)


async def send_agreement(message: Message, state: FSMContext):
    await state.set_state(RegStates.waiting_agreement)
    agreement_text = (
        "📜 <b>Пользовательское соглашение</b>\n\n"
        "Используя этот бот, вы соглашаетесь:\n\n"
        "1️⃣ Не распространять незаконный контент\n"
        "2️⃣ Уважать других пользователей\n"
        "3️⃣ Не рекламировать сторонние ресурсы\n"
        "4️⃣ Не использовать бот для спама\n"
        "5️⃣ Соблюдать правила выбранной комнаты чата\n"
        "6️⃣ Пользователь принимает на себя полную ответственность за свои действия. "
        "Администрация площадки не несёт никакой ответственности за действия пользователей, "
        "не способствует незаконной деятельности и не имеет к ней никакого отношения.\n\n"
        "Нарушение правил влечёт блокировку аккаунта.\n\n"
        "Нажмите кнопку для подтверждения:"
    )
    await message.answer(agreement_text, reply_markup=agreement_kb(), parse_mode="HTML")


@router.callback_query(F.data == "accept_agreement")
async def cb_accept_agreement(callback: CallbackQuery, state: FSMContext):
    user_id = callback.from_user.id
    u = get_user(user_id)
    u["is_registered"] = True
    save_user(user_id)

    await state.clear()
    await callback.message.edit_text(
        "✅ <b>Регистрация завершена!</b>\n\n"
        "Добро пожаловать в анонимный чат! 🎉",
        parse_mode="HTML"
    )
    await callback.message.answer(
        "🏠 <b>Главное меню</b>\n\n"
        "Выберите действие:",
        reply_markup=main_menu_kb(u.get("is_admin"), u.get("is_moderator")),
        parse_mode="HTML"
    )
    await callback.answer()
