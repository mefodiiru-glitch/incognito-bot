from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def gender_inline_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="👨 Мужской", callback_data="reg_gender:male"),
            InlineKeyboardButton(text="👩 Женский", callback_data="reg_gender:female"),
        ]
    ])


def agreement_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Принять соглашение", callback_data="accept_agreement")]
    ])


def captcha_retry_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🔄 Попробовать снова", callback_data="captcha_retry")]
    ])


def after_chat_kb(partner_gone: bool = False) -> InlineKeyboardMarkup:
    buttons = [
        [InlineKeyboardButton(text="➡️ Следующий чат", callback_data="next_chat")],
        [InlineKeyboardButton(text="🏠 В меню", callback_data="go_menu")],
    ]
    if not partner_gone:
        buttons.append([InlineKeyboardButton(text="⚠️ Пожаловаться", callback_data="complain")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def profile_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⚥ Изменить пол", callback_data="profile:gender")],
        [InlineKeyboardButton(text="🎂 Изменить возраст", callback_data="profile:age")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="profile:back")],
    ])


def check_subscription_kb(sponsors: list, unsubscribed_ids: list) -> InlineKeyboardMarkup:
    buttons = []
    for i, sp in enumerate(sponsors):
        if i in unsubscribed_ids:
            buttons.append([InlineKeyboardButton(
                text=f"📢 {sp.get('title', 'Канал')}",
                url=sp.get("url")
            )])
    buttons.append([InlineKeyboardButton(text="✅ Проверить подписку", callback_data="check_sub")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def filters_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⚥ Пол собеседника", callback_data="filter:gender")],
        [InlineKeyboardButton(text="🎂 Возраст собеседника", callback_data="filter:age")],
        [InlineKeyboardButton(text="🏠 Комната чата", callback_data="filter:room")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="filter:back")],
    ])


def gender_filter_kb(current: str | None) -> InlineKeyboardMarkup:
    def mark(v):
        return "✅ " if current == v else ""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text=f"{mark('male')}👨 Мужской", callback_data="fset_gender:male"),
            InlineKeyboardButton(text=f"{mark('female')}👩 Женский", callback_data="fset_gender:female"),
        ],
        [InlineKeyboardButton(text=f"{mark(None)}🚫 Любой", callback_data="fset_gender:any")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="filter:main")],
    ])


def age_filter_kb(selected: list) -> InlineKeyboardMarkup:
    groups = ["до 17", "18-29", "30-50", "51+"]
    buttons = []
    row = []
    for g in groups:
        mark = "✅ " if g in selected else ""
        row.append(InlineKeyboardButton(text=f"{mark}{g}", callback_data=f"fset_age:{g}"))
        if len(row) == 2:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)
    buttons.append([InlineKeyboardButton(text="💾 Сохранить", callback_data="fset_age:save")])
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="filter:main")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def room_filter_kb(current: str | None) -> InlineKeyboardMarkup:
    rooms = ["Общение", "Пошлости", "Ролка"]
    buttons = []
    for r in rooms:
        mark = "✅ " if current == r else ""
        buttons.append([InlineKeyboardButton(text=f"{mark}{r}", callback_data=f"fset_room:{r}")])
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="filter:main")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


# ─── Admin inline keyboards ────────────────────────────────────────────────────

def admin_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📋 Жалобы", callback_data="adm:complaints")],
        [InlineKeyboardButton(text="🛑 Завершить все чаты", callback_data="adm:end_all_chats")],
        [
            InlineKeyboardButton(text="🚫 Заблокированные", callback_data="adm:banned_list"),
            InlineKeyboardButton(text="👮 Модераторы", callback_data="adm:moder_list"),
        ],
        [InlineKeyboardButton(text="📢 Реклама", callback_data="adm:ads_menu")],
        [InlineKeyboardButton(text="🤝 Спонсоры", callback_data="adm:sponsors_menu")],
        [
            InlineKeyboardButton(text="➕ Капча", callback_data="adm:add_captcha"),
            InlineKeyboardButton(text="➖ Капча", callback_data="adm:del_captcha"),
        ],
    ])


# ─── Ads keyboards ─────────────────────────────────────────────────────────────

def ads_menu_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Создать рекламное сообщение", callback_data="adm:add_ad")],
        [InlineKeyboardButton(text="📋 Просмотреть рекламные сообщения", callback_data="adm:view_ads")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="adm:back")],
    ])


def ad_item_kb(index: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🗑 Удалить", callback_data=f"adm:del_ad:{index}"),
            InlineKeyboardButton(text="⏰ Задать таймер", callback_data=f"adm:ad_timer:{index}"),
        ],
    ])


# ─── Sponsors keyboards ────────────────────────────────────────────────────────

def sponsors_menu_kb(sponsors: list) -> InlineKeyboardMarkup:
    buttons = []
    for i, sp in enumerate(sponsors):
        buttons.append([InlineKeyboardButton(
            text=f"🤝 {sp.get('title', f'Спонсор #{i+1}')}",
            callback_data=f"adm:sponsor_view:{i}"
        )])
    buttons.append([InlineKeyboardButton(text="➕ Добавить спонсора", callback_data="adm:add_sponsor")])
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="adm:back")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def sponsor_item_kb(index: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="🗑 Удалить", callback_data=f"adm:del_sponsor:{index}"),
            InlineKeyboardButton(text="⏰ Задать таймер", callback_data=f"adm:sponsor_timer:{index}"),
        ],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="adm:sponsors_menu")],
    ])


# ─── Complaints keyboards ──────────────────────────────────────────────────────

def complaint_list_kb(complaints: list) -> InlineKeyboardMarkup:
    buttons = []
    for c in complaints[:10]:
        buttons.append([InlineKeyboardButton(
            text=f"🔍 #{c['id'][-6:]} от {c['complainant']}",
            callback_data=f"adm:view_complaint:{c['id']}"
        )])
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="adm:back")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def complaint_action_kb(complaint_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Виновен (обвиняемый)", callback_data=f"adm:guilty:{complaint_id}"),
            InlineKeyboardButton(text="❌ Не виновен (жалобщик не прав)", callback_data=f"adm:not_guilty:{complaint_id}"),
        ],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="adm:complaints")],
    ])


def ban_duration_kb(complaint_id: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⏱ 24 часа", callback_data=f"adm:ban:{complaint_id}:86400")],
        [InlineKeyboardButton(text="📅 3 дня", callback_data=f"adm:ban:{complaint_id}:259200")],
        [InlineKeyboardButton(text="♾ Навсегда", callback_data=f"adm:ban:{complaint_id}:-1")],
        [InlineKeyboardButton(text="◀️ Отмена", callback_data=f"adm:view_complaint:{complaint_id}")],
    ])


def confirm_end_all_kb() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Да, завершить все", callback_data="adm:end_all_confirm")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="adm:back")],
    ])


def banned_list_kb(banned_users: list) -> InlineKeyboardMarkup:
    buttons = []
    for uid, u in banned_users[:15]:
        username = u.get("username") or str(uid)
        until = "навсегда" if u.get("ban_until") == -1 else "врем."
        buttons.append([InlineKeyboardButton(
            text=f"🚫 @{username} ({until})",
            callback_data=f"adm:unban_view:{uid}"
        )])
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="adm:back")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def unban_confirm_kb(user_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Снять блокировку", callback_data=f"adm:unban:{user_id}")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="adm:banned_list")],
    ])


def moder_list_kb(moders: list) -> InlineKeyboardMarkup:
    buttons = []
    for uid, u in moders[:15]:
        username = u.get("username") or str(uid)
        role = "👑 Админ" if u.get("is_admin") else "👮 Модератор"
        buttons.append([InlineKeyboardButton(
            text=f"{role} @{username}",
            callback_data=f"adm:moder_view:{uid}"
        )])
    buttons.append([InlineKeyboardButton(text="👮 Назначить модератора", callback_data="adm:add_moder")])
    buttons.append([InlineKeyboardButton(text="◀️ Назад", callback_data="adm:back")])
    return InlineKeyboardMarkup(inline_keyboard=buttons)


def moder_action_kb(user_id: int, is_admin: bool) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Снять с должности", callback_data=f"adm:demote:{user_id}")],
        [InlineKeyboardButton(text="◀️ Назад", callback_data="adm:moder_list")],
    ])
