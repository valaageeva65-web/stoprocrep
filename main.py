import asyncio, math, aiosqlite, random
from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton
from database import db
from config import (
    BOT_TOKEN, ADMIN_ID,
    WALLET_USDT, WALLET_BTC, CARD_NUM,
    USDT_RATE, BTC_RATE, CARD_COMMISSION,
    SUPPORT_URL, REVIEWS_BOT_URL
)

user_states = {}
captcha_answers = {}

EMOJI_DB = {
    "🍎": "Яблоко", "🍌": "Банан", "🚀": "Ракета", "🐱": "Котик", "🌞": "Солнце",
    "⚽": "Мяч", "🎸": "Гитара", "🍕": "Пицца", "🚗": "Машина", "📱": "Телефон"
}

BASE_LIC = {"A": 18000, "A1": 13000, "B": 37000, "C": 40000, "C1": 55000, "D": 55000, "D1": 45000}
MULT_LIC = {"A", "A1", "B", "C", "C1", "D", "D1"}
FIX_LIC = {"BE": 5000, "CE": 15000, "C1E": 20000, "DE": 20000, "D1E": 15000, "Tm": 70000, "Tb": 60000}
BASE_SCH = {"scat_aa1": 10000, "scat_bb1": 18000, "scat_cc1": 20000, "scat_dd1": 27000}

def round_p(p):
    return round(p / 100) * 100

def fmt_crypto(rub, t):
    if t == 'usdt': return round(rub / USDT_RATE, 2)
    if t == 'btc': return round(rub / BTC_RATE, 6)
    return 0

def kb_main():
    return ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton(text="Профиль 👤"), KeyboardButton(text="Каталог 📦")],
        [KeyboardButton(text="Поддержка 🧑‍💻"), KeyboardButton(text="Покупки 🛍️")],
        [KeyboardButton(text="Работа 💼"), KeyboardButton(text="Отзывы ⭐")]
    ], resize_keyboard=True)

def make_captcha(uid):
    emoji = random.choice(list(EMOJI_DB.keys()))
    correct = EMOJI_DB[emoji]
    captcha_answers[uid] = correct
    all_names = list(EMOJI_DB.values())
    options = [correct]
    while len(options) < 4:
        wrong = random.choice(all_names)
        if wrong not in options: options.append(wrong)
    random.shuffle(options)
    buttons = []
    for i in range(0, len(options), 2):
        row = [InlineKeyboardButton(text=options[i], callback_data=f"cap_{options[i]}")]
        if i + 1 < len(options):
            row.append(InlineKeyboardButton(text=options[i+1], callback_data=f"cap_{options[i+1]}"))
        buttons.append(row)
    text = f"🤖 <b>Подтвердите, что вы не робот</b>\n\nЧто изображено?\n\n<b>{emoji}</b>\n\n<i>Выберите название:</i>"
    return text, InlineKeyboardMarkup(inline_keyboard=buttons)

# ================= НОВЫЕ ФУНКЦИИ ДЛЯ РАБОТЫ С РЕГИОНОМ =================
async def ensure_region_column():
    """Автоматически добавляет колонки для региона, если их нет"""
    async with aiosqlite.connect(db.db_path) as conn:
        try:
            await conn.execute("ALTER TABLE users ADD COLUMN region_name TEXT")
            await conn.execute("ALTER TABLE users ADD COLUMN region_factor REAL DEFAULT 1.0")
            await conn.commit()
        except aiosqlite.OperationalError:
            pass # Колонки уже существуют

async def set_user_region(uid, region_name, factor):
    async with aiosqlite.connect(db.db_path) as conn:
        await conn.execute(
            "UPDATE users SET region_name = ?, region_factor = ? WHERE user_id = ?",
            (region_name, factor, uid)
        )
        await conn.commit()

async def get_user_region(uid):
    async with aiosqlite.connect(db.db_path) as conn:
        cur = await conn.execute("SELECT region_name, region_factor FROM users WHERE user_id = ?", (uid,))
        return await cur.fetchone()
# ========================================================================

async def cmd_start(m, bot):
    uid = m.from_user.id
    await db.add_user(uid, m.from_user.username or "", m.from_user.first_name or "User")
    if uid in user_states: del user_states[uid]
    
    if await db.is_verified(uid):
        await check_region_on_start(uid, m, bot)
    else:
        text, kb = make_captcha(uid)
        await m.answer(text, parse_mode="HTML", reply_markup=kb)

async def check_region_on_start(uid, message, bot):
    region_data = await get_user_region(uid)
    if not region_data or not region_data[0]:
        user_states[uid] = {"step": "set_initial_region"}
        await message.answer(
            "🌍 <b>Добро пожаловать!</b>\n\n"
            "Для корректной работы бота укажите ваш регион получения документов.\n"
            "✍️ <i>Введите название региона:</i>",
            parse_mode="HTML"
        )
    else:
        await message.answer(f"👋 С возвращением! Ваш регион: <b>{region_data[0]}</b>", parse_mode="HTML", reply_markup=kb_main())

async def check_captcha(c, bot):
    uid = c.from_user.id
    if uid not in captcha_answers:
        await c.answer("⏰ Время истекло. Напишите /start", show_alert=True)
        return
    user_answer = c.data.replace("cap_", "")
    correct = captcha_answers[uid]
    if user_answer == correct:
        await db.set_verified(uid)
        del captcha_answers[uid]
        await c.message.delete()
        await c.message.answer("✅ Верно! Доступ разрешен.", reply_markup=kb_main())
        await check_region_on_start(uid, c.message, bot)
    else:
        text, kb = make_captcha(uid)
        emoji = text.split("<b>")[1].split("</b>")[0]
        await c.message.edit_text(f"❌ Неверно! Попробуйте ещё раз:\n\nЧто изображено?\n\n<b>{emoji}</b>\n\n<i>Выберите название:</i>", parse_mode="HTML", reply_markup=kb)
    await c.answer()

async def h_profile(m):
    if not await db.is_verified(m.from_user.id): return
    uid = m.from_user.id
    username = f"@{m.from_user.username}" if m.from_user.username else "Не указан"
    first_name = m.from_user.first_name
    balance = await db.get_user_balance(uid)
    region_data = await get_user_region(uid)
    region_str = region_data[0] if region_data and region_data[0] else "Не указан"
    
    try:
        async with aiosqlite.connect(db.db_path) as conn:
            cur = await conn.execute("SELECT COUNT(*) FROM orders WHERE user_id = ? AND status = 'completed'", (uid,))
            completed_orders = await cur.fetchone()
            completed_count = completed_orders[0] if completed_orders else 0
    except:
        completed_count = 0
    
    text = (
        f"👤 <b>Профиль пользователя</b>\n\n"
        f"━━━━━━━━━━━━━━━━━━━\n\n"
        f"📛 <b>Имя:</b> {first_name}\n"
        f"🔖 <b>Никнейм:</b> {username}\n"
        f"🆔 <b>ID:</b> <code>{uid}</code>\n"
        f"🌍 <b>Регион:</b> <code>{region_str}</code>\n\n"
        f"━━━━━━━━━━━━━━━━━━━\n\n"
        f"📅 <b>Статус:</b> ✅ Верифицирован\n"
        f"💰 <b>Баланс:</b> {balance:.2f} ₽\n\n"
        f"━━━━━━━━━━━━━━━━━━━\n\n"
        f"📦 <b>Заказы:</b>\n"
        f"✅ Завершённых: {completed_count}\n"
        f"⏳ Активных: 0\n\n"
        f"━━━━━━━━━━━━━━━━━━━\n\n"
        f"💳 <b>Реквизиты:</b>\n"
        f"🔸 USDT (TON):\n<code>{WALLET_USDT}</code>\n\n"
        f"🔸 BTC:\n<code>{WALLET_BTC}</code>\n\n"
        f"🔸 Карта РФ:\n<code>{CARD_NUM}</code>\n\n"
        f"<i>💡 Нажмите на адрес для копирования</i>"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🌍 Изменить регион", callback_data="change_region_profile")],
        [InlineKeyboardButton(text="📞 Поддержка", url=SUPPORT_URL)],
        [InlineKeyboardButton(text="🔙 Назад в меню", callback_data="back_to_menu")]
    ])
    await m.answer(text, parse_mode="HTML", reply_markup=kb)

async def h_catalog(m):
    if not await db.is_verified(m.from_user.id): return
    if m.from_user.id in user_states: del user_states[m.from_user.id]
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚗 Водительское удостоверение", callback_data="cat_license")],
        [InlineKeyboardButton(text="🏥 Медицинская справка", callback_data="cat_medical")],
        [InlineKeyboardButton(text="🎓 Свидетельство об окончании автошколы", callback_data="cat_school")]
    ])
    await m.answer("Выберите категорию:", reply_markup=kb)

async def show_region_confirmation(c, item_name):
    uid = c.from_user.id
    region_data = await get_user_region(uid)
    region_name = region_data[0] if region_data and region_data[0] else "Не указан"

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Да, верно", callback_data="region_confirm_yes")],
        [InlineKeyboardButton(text="🌍 Изменить регион", callback_data="region_confirm_change")],
        [InlineKeyboardButton(text="❌ Отмена", callback_data="cancel")]
    ])
    await c.message.edit_text(
        f"📦 <b>{item_name}</b>\n\n"
        f"📍 <b>Ваш текущий регион:</b> <code>{region_name}</code>\n\n"
        f"Получить документ в этом регионе?",
        parse_mode="HTML", reply_markup=kb
    )

async def h_cat_cb(c, bot):
    uid = c.from_user.id
    if c.data == "cat_license":
        cats = ["A", "A1", "B", "BE", "C", "C1", "CE", "C1E", "D", "D1", "DE", "D1E", "Tm", "Tb"]
        rows = []
        for i in range(0, len(cats), 2):
            if i + 1 < len(cats):
                rows.append([InlineKeyboardButton(text=cats[i], callback_data=f"lic_{cats[i]}"), InlineKeyboardButton(text=cats[i+1], callback_data=f"lic_{cats[i+1]}")])
            else:
                rows.append([InlineKeyboardButton(text=cats[i], callback_data=f"lic_{cats[i]}")])
        rows.append([InlineKeyboardButton(text="🔙 Назад", callback_data="catalog_back")])
        await c.message.edit_text("🚗 Выберите категорию водительского удостоверения:", reply_markup=InlineKeyboardMarkup(inline_keyboard=rows))
        
    elif c.data == "cat_medical":
        user_states[uid] = {"step": "confirm_region", "type": "med", "base": 7000, "name": "Медицинская справка"}
        await show_region_confirmation(c, "Медицинская справка")
        
    elif c.data == "cat_school":
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="A / A1", callback_data="scat_aa1")],
            [InlineKeyboardButton(text="B / B1", callback_data="scat_bb1")],
            [InlineKeyboardButton(text="C / C1", callback_data="scat_cc1")],
            [InlineKeyboardButton(text="D / D1", callback_data="scat_dd1")],
            [InlineKeyboardButton(text="🔙 Назад", callback_data="catalog_back")]
        ])
        await c.message.edit_text("🎓 Свидетельство об окончании автошколы. Выберите категорию:", reply_markup=kb)
        
    elif c.data == "catalog_back" or c.data == "cancel":
        if uid in user_states: del user_states[uid]
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🚗 Водительское удостоверение", callback_data="cat_license")],
            [InlineKeyboardButton(text="🏥 Медицинская справка", callback_data="cat_medical")],
            [InlineKeyboardButton(text="🎓 Свидетельство об окончании автошколы", callback_data="cat_school")]
        ])
        await c.message.edit_text("Выберите категорию:", reply_markup=kb)
    await c.answer()

async def h_lic_cb(c, bot):
    if c.data.startswith("lic_"):
        uid = c.from_user.id
        cat = c.data.split("_")[1]
        user_states[uid] = {"step": "confirm_region", "type": "lic", "cat": cat}
        await show_region_confirmation(c, f"Водительское удостоверение категории {cat}")
    await c.answer()

async def h_sch_cb(c, bot):
    if c.data.startswith("scat_"):
        uid = c.from_user.id
        base = BASE_SCH[c.data]
        name = c.data.replace("scat_", "").upper().replace("_", " / ")
        user_states[uid] = {"step": "confirm_region", "type": "sch", "base": base, "name": f"Свидетельство категории {name}"}
        await show_region_confirmation(c, f"Свидетельство категории {name}")
    await c.answer()

# ================= НОВЫЕ ХЕНДЛЕРЫ ПОДТВЕРЖДЕНИЯ РЕГИОНА =================
async def h_region_confirm_yes(c, bot):
    uid = c.from_user.id
    state = user_states.get(uid)
    if not state or state.get("step") != "confirm_region":
        return

    region_data = await get_user_region(uid)
    if not region_data or not region_data[0]:
        await c.answer("Сначала укажите регион в профиле!", show_alert=True)
        return

    await process_to_payment(uid, state, region_data[0], region_data[1], c.message, bot)
    await c.answer()

async def h_region_confirm_change(c, bot):
    uid = c.from_user.id
    if uid not in user_states: return
    user_states[uid]["step"] = "waiting_region_input"
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="❌ Отмена", callback_data="cancel")]])
    await c.message.edit_text(
        "🌍 <b>Введите название нового региона</b>\n"
        "<i>(без ошибок, как в базе серверов, например: Москва)</i>:",
        parse_mode="HTML", reply_markup=kb
    )
    await c.answer()

async def h_change_region_profile(c, bot):
    uid = c.from_user.id
    user_states[uid] = {"step": "set_initial_region"}
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="❌ Отмена", callback_data="back_to_menu")]])
    await c.message.edit_text(
        "🌍 <b>Введите название нового региона</b>\n"
        "<i>(без ошибок, как в базе серверов):</i>",
        parse_mode="HTML", reply_markup=kb
    )
    await c.answer()
# ========================================================================

async def process_to_payment(uid, state, region_name, factor, message_or_callback, bot):
    if state.get("type") == "lic":
        cat = state["cat"]
        item = f"Водительское удостоверение категории {cat}"
        base = BASE_LIC.get(cat, FIX_LIC.get(cat, 0))
        price = round_p(base * factor) if cat in MULT_LIC else base
        delivery, receive = "7-14 дней", "✉️ Доставка / 🏛️ ГИБДД"
    elif state.get("type") == "sch":
        item = state["name"]
        price = round_p(state["base"] * factor)
        delivery, receive = "5-10 дней", "✉️ Доставка"
    elif state.get("type") == "med":
        item = "Медицинская справка"
        price = round_p(state["base"] * factor)
        delivery, receive = "5-10 дней", "✉️ Доставка"
    else:
        return

    user_states[uid] = {"step": "pay", "item": item, "region": region_name, "price": price}

    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💎 USDT (TON)", callback_data="pay_usdt")],
        [InlineKeyboardButton(text="₿ Bitcoin", callback_data="pay_btc")],
        [InlineKeyboardButton(text="💳 Банковская карта (+15%)", callback_data="pay_card")],
        [InlineKeyboardButton(text="🔙 Отмена", callback_data="cancel")]
    ])

    txt = (
        f"📋 <b>ОФОРМЛЕНИЕ ЗАКАЗА</b>\n\n"
        f"━━━━━━━━━━━━━━━━━━━\n"
        f"📦 <b>Товар:</b>\n{item}\n\n"
        f"📍 <b>Регион получения:</b>\n<code>{region_name}</code>\n\n"
        f"✉️ <b>Способ получения:</b>\n{receive}\n\n"
        f"⏱️ <b>Срок изготовления:</b>\n{delivery}\n"
        f"━━━━━━━━━━━━━━━━━━━\n\n"
        f"✅ <b>ГАРАНТИИ:</b>\n"
        f"• Официальное оформление через ГИБДД\n"
        f"• Внесение в федеральные базы данных\n"
        f"• Проверка через Госуслуги\n"
        f"• 100% подлинность документов\n"
        f"━━━━━━━━━━━━━━━━━━━\n\n"
        f"💰 <b>Итого к оплате:</b>\n{price} ₽\n"
        f"━━━━━━━━━━━━━━━━━━━\n\n"
        f"💳 <b>Выберите способ оплаты:</b>"
    )

    if isinstance(message_or_callback, types.CallbackQuery):
        await message_or_callback.message.edit_text(txt, parse_mode="HTML", reply_markup=kb)
    else:
        await message_or_callback.answer(txt, parse_mode="HTML", reply_markup=kb)

async def h_region(m, bot):
    uid = m.from_user.id
    state = user_states.get(uid)
    if not state: return

    city = await db.find_city(m.text.strip())
    if not city:
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="🔙 Назад", callback_data="cancel")]])
        await m.answer("❌ Регион не найден. Введите название своего региона без ошибок.", reply_markup=kb)
        return

    await set_user_region(uid, city['name'], city['price_factor'])

    if state.get("step") == "set_initial_region":
        del user_states[uid]
        await m.answer(f"✅ Регион <b>{city['name']}</b> успешно сохранен в вашем профиле!", parse_mode="HTML", reply_markup=kb_main())
        return

    if state.get("step") == "waiting_region_input":
        state["step"] = "ready_for_payment"
        user_states[uid] = state
        await process_to_payment(uid, state, city['name'], city['price_factor'], m, bot)

async def h_pay(c, bot):
    uid = c.from_user.id
    if uid not in user_states or user_states[uid].get("step") != "pay": return
    o = user_states[uid]
    card_p = math.ceil(o['price'] * (1 + CARD_COMMISSION / 100))
    
    if c.data == "pay_usdt":
        amt = fmt_crypto(o['price'], 'usdt')
        txt = f"💎 <b>ОПЛАТА USDT (TON)</b>\n\n━━━━━━━━━━━━━━━━━━━\n📦 <b>Товар:</b> {o['item']}\n📍 <b>Регион:</b> {o['region']}\n━━━━━━━━━━━━━━━━━━━\n\n💰 <b>Сумма:</b>\n<code>{amt} USDT</code>\n\n👛 <b>Кошелек:</b>\n<code>{WALLET_USDT}</code>\n\n<i>💡 Нажмите для копирования</i>"
    elif c.data == "pay_btc":
        amt = fmt_crypto(o['price'], 'btc')
        txt = f"₿ <b>ОПЛАТА BITCOIN</b>\n\n━━━━━━━━━━━━━━━━━━━\n📦 <b>Товар:</b> {o['item']}\n📍 <b>Регион:</b> {o['region']}\n━━━━━━━━━━━━━━━━━━━\n\n💰 <b>Сумма:</b>\n<code>{amt} BTC</code>\n\n👛 <b>Кошелек:</b>\n<code>{WALLET_BTC}</code>\n\n<i>💡 Нажмите для копирования</i>"
    else:
        txt = f"💳 <b>ОПЛАТА КАРТОЙ РФ</b>\n\n━━━━━━━━━━━━━━━━━━━\n📦 <b>Товар:</b> {o['item']}\n📍 <b>Регион:</b> {o['region']}\n━━━━━━━━━━━━━━━━━━━\n\n💰 <b>Сумма:</b>\n<code>{card_p} ₽</code> <i>(+{int(CARD_COMMISSION)}% комиссии)</i>\n\n👛 <b>Карта:</b>\n<code>{CARD_NUM}</code>\n\n<i>💡 Нажмите для копирования</i>"
        
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Я оплатил", callback_data="check_pay")],
        [InlineKeyboardButton(text="🔙 Изменить способ", callback_data="back_pay")]
    ])
    await c.message.edit_text(txt, parse_mode="HTML", reply_markup=kb)
    await c.answer()

async def h_back_pay(c, bot):
    uid = c.from_user.id
    if uid not in user_states: return
    o = user_states[uid]
    
    delivery = "7-14 дней" if "Водительское" in o['item'] or "Права" in o['item'] else "5-10 дней"
    receive = "✉️ Доставка / 🏛️ ГИБДД" if "Водительское" in o['item'] or "Права" in o['item'] else "✉️ Доставка"
    
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="💎 USDT (TON)", callback_data="pay_usdt")],
        [InlineKeyboardButton(text="₿ Bitcoin", callback_data="pay_btc")],
        [InlineKeyboardButton(text="💳 Банковская карта (+15%)", callback_data="pay_card")],
        [InlineKeyboardButton(text="🔙 Отмена", callback_data="cancel")]
    ])
    
    txt = (
        f"📋 <b>ОФОРМЛЕНИЕ ЗАКАЗА</b>\n\n━━━━━━━━━━━━━━━━━━━\n"
        f"📦 <b>Товар:</b>\n{o['item']}\n\n📍 <b>Регион:</b>\n{o['region']}\n\n"
        f"✉️ <b>Получение:</b>\n{receive}\n\n⏱️ <b>Срок:</b>\n{delivery}\n━━━━━━━━━━━━━━━━━━━\n\n"
        f"✅ <b>ГАРАНТИИ:</b>\n• Официальное оформление через ГИБДД\n• Внесение в федеральные базы\n• Проверка через Госуслуги\n• 100% подлинность\n━━━━━━━━━━━━━━━━━━━\n\n"
        f"💰 <b>Итого:</b>\n{o['price']} ₽\n━━━━━━━━━━━━━━━━━━━\n\n💳 <b>Выберите способ оплаты:</b>"
    )
    await c.message.edit_text(txt, parse_mode="HTML", reply_markup=kb)
    await c.answer()

async def h_check_pay(c, bot):
    uid = c.from_user.id
    if uid not in user_states or user_states[uid].get("step") != "pay": return
    o = user_states[uid]
    link = f"<a href='tg://user?id={uid}'>{c.from_user.first_name}</a>"
    txt = f"💰 ЗАЯВКА!\n👤 {link}\n🆔 {uid}\n📦 {o['item']}\n📍 {o['region']}\n💰 {o['price']} ₽"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтв.", callback_data=f"adm_ok_{uid}"), InlineKeyboardButton(text="❌ Откл.", callback_data=f"adm_no_{uid}")]
    ])
    try:
        await bot.send_message(ADMIN_ID, txt, parse_mode="HTML", reply_markup=kb)
        await c.message.edit_text("✅ Заявка создана! Ждите ответа менеджера.")
        del user_states[uid]
    except Exception as e:
        print(f"Ошибка: {e}")
        await c.answer("Ошибка.")
    await c.answer()

async def h_adm_ok(c, bot):
    if c.from_user.id != ADMIN_ID: return
    tid = int(c.data.split("_")[2])
    try:
        await bot.send_message(tid, "🎉 Оплата подтверждена!")
        await c.message.edit_text(c.message.text + "\n\n✅ ПОДТВЕРЖДЕНО")
    except: pass
    await c.answer()

async def h_adm_no(c, bot):
    if c.from_user.id != ADMIN_ID: return
    tid = int(c.data.split("_")[2])
    try:
        await bot.send_message(tid, "❌ Оплата отклонена.")
        await c.message.edit_text(c.message.text + "\n\n❌ ОТКЛОНЕНО")
    except: pass
    await c.answer()

async def h_copy(c, bot):
    data = c.data.replace("copy_", "")
    await c.answer(f"📋 Скопировано: {data}", show_alert=True)

async def h_back_to_menu(c, bot):
    uid = c.from_user.id
    if uid in user_states: del user_states[uid]
    await c.message.answer("📖 Меню:", reply_markup=kb_main())
    await c.answer()

async def cmd_send(m, bot):
    if m.from_user.id != ADMIN_ID: return
    args = m.text.split(maxsplit=2)
    if len(args) < 3:
        await m.answer("❌ /send [ID] [Текст]")
        return
    try:
        await bot.send_message(int(args[1]), args[2])
        await m.answer("✅ Отправлено!")
    except:
        await m.answer("❌ Ошибка")

async def cmd_sendall(m, bot):
    if m.from_user.id != ADMIN_ID: return
    args = m.text.split(maxsplit=1)
    if len(args) < 2:
        await m.answer("❌ /sendall [Текст]")
        return
    async with aiosqlite.connect(db.db_path) as conn:
        cur = await conn.execute("SELECT user_id FROM users")
        users = await cur.fetchall()
    ok = 0
    await m.answer(f"🚀 Рассылка для {len(users)}...")
    for u in users:
        try:
            await bot.send_message(u[0], args[1])
            ok += 1
            await asyncio.sleep(0.05)
        except: pass
    await m.answer(f"✅ Отправлено: {ok}")

async def cmd_users(m, bot):
    if m.from_user.id != ADMIN_ID: return
    async with aiosqlite.connect(db.db_path) as conn:
        cur = await conn.execute("SELECT COUNT(*) FROM users")
        count = await cur.fetchone()
    await m.answer(f"📊 Пользователей: {count[0]}")

async def h_support(m):
    if not await db.is_verified(m.from_user.id): return
    text = (
        f"🧑‍💻 <b>СЛУЖБА ПОДДЕРЖКИ</b>\n\n━━━━━━━━━━━━━━━━━━━\n\n"
        f"👋 <b>Здравствуйте!</b>\nМы всегда рады помочь вам.\n\n"
        f"📌 <b>По каким вопросам писать:</b>\n• Вопросы по заказам и оплате\n• Проблемы с получением товара\n• Возврат средств\n• Сотрудничество и работа\n\n"
        f"⏰ <b>Время работы:</b>\nЕжедневно с 10:00 до 23:00\n⚡ <b>Отвечаем в течение 15 минут</b>\n\n━━━━━━━━━━━━━━━━━━━\n\n✉️ <b>Напишите нам, и мы поможем!</b>"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✉️ Написать оператору", url=SUPPORT_URL)],
        [InlineKeyboardButton(text="📖 Отзывы о нас", url=REVIEWS_BOT_URL)]
    ])
    await m.answer(text, parse_mode="HTML", reply_markup=kb)

async def h_purchases(m):
    if not await db.is_verified(m.from_user.id): return
    await m.answer("🛍️ К сожалению, у вас нет завершённых заказов...")

async def h_work(m):
    if not await db.is_verified(m.from_user.id): return
    text = (
        f"💼 <b>РАБОТА В НАШЕМ МАГАЗИНЕ</b>\n\n━━━━━━━━━━━━━━━━━━━\n\n"
        f"📌 <b>Вакансия:</b> Промоутер-расклейщик\n\n"
        f"📋 <b>Обязанности:</b>\n• Наклеивать объявления-наклейки\n• Распространять рекламные материалы\n• Привлекать новых клиентов\n\n"
        f"💰 <b>Оплата:</b> Сдельная\n⏰ <b>График:</b> Свободный\n\n━━━━━━━━━━━━━━━━━━━\n\n✉️ <b>Заинтересовались?</b> Напишите нам!"
    )
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✉️ Написать менеджеру", url=SUPPORT_URL)],
        [InlineKeyboardButton(text="🔙 Назад в меню", callback_data="back_to_menu")]
    ])
    await m.answer(text, parse_mode="HTML", reply_markup=kb)

async def h_reviews(m):
    if not await db.is_verified(m.from_user.id): return
    await m.answer("⭐ Отзывы", reply_markup=InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="📖 Отзывы", url=REVIEWS_BOT_URL)]]))

async def main():
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    await db.init_db()
    await ensure_region_column() # Добавляем колонку региона автоматически
    print("✅ БД готова.")
    
    dp.message.register(cmd_start, Command("start"))
    dp.callback_query.register(check_captcha, F.data.startswith("cap_"))
    
    dp.message.register(h_profile, F.text == "Профиль 👤")
    dp.message.register(h_catalog, F.text == "Каталог 📦")
    dp.message.register(h_support, F.text == "Поддержка 🧑‍💻")
    dp.message.register(h_purchases, F.text == "Покупки 🛍️")
    dp.message.register(h_work, F.text == "Работа 💼")
    dp.message.register(h_reviews, F.text == "Отзывы ⭐")
    
    dp.callback_query.register(h_cat_cb, F.data.in_(["cat_license", "cat_medical", "cat_school", "catalog_back", "cancel"]))
    dp.callback_query.register(h_lic_cb, F.data.startswith("lic_"))
    dp.callback_query.register(h_sch_cb, F.data.startswith("scat_"))
    
    # Новые хендлеры для работы с регионом
    dp.callback_query.register(h_region_confirm_yes, F.data == "region_confirm_yes")
    dp.callback_query.register(h_region_confirm_change, F.data == "region_confirm_change")
    dp.callback_query.register(h_change_region_profile, F.data == "change_region_profile")
    
    dp.callback_query.register(h_pay, F.data.in_(["pay_usdt", "pay_btc", "pay_card"]))
    dp.callback_query.register(h_back_pay, F.data == "back_pay")
    dp.callback_query.register(h_check_pay, F.data == "check_pay")
    dp.callback_query.register(h_adm_ok, F.data.startswith("adm_ok_"))
    dp.callback_query.register(h_adm_no, F.data.startswith("adm_no_"))
    dp.callback_query.register(h_copy, F.data.startswith("copy_"))
    dp.callback_query.register(h_back_to_menu, F.data == "back_to_menu")
    
    dp.message.register(h_region, F.text) # Обработка ввода текста региона
    
    dp.message.register(cmd_send, Command("send"))
    dp.message.register(cmd_sendall, Command("sendall"))
    dp.message.register(cmd_users, Command("users"))
    
    print("🚀 Бот запущен!")
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())