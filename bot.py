"""Дневник здоровья — Telegram-бот. Управление максимально кнопками.

Главное меню — reply-клавиатура (🏋️🥗😴🪞📊). Внутри каждого пункта всё
структурированное вводится inline-кнопками: тип тренировки, приём пищи,
часы сна, качество, категория фото. Печатать нужно только описание
тренировки (можно «Пропустить») и что съел.

Telegram не регистрирует кириллические /команды — поэтому вход через кнопки,
а латинские шорткаты /tren /eda /son /foto /stats продублированы.
"""

import logging
import os
import re

from telegram import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
    Update,
)
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    ConversationHandler,
    MessageHandler,
    filters,
)

import db

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s", level=logging.INFO
)

# Состояния диалога
(
    WORKOUT_TYPE,
    WORKOUT_DESC,
    MEAL_TYPE,
    MEAL_DESC,
    SLEEP_NIGHT,
    SLEEP_DAY,
    SLEEP_QUALITY,
    PHOTO_CAT,
    PHOTO_UPLOAD,
) = range(9)

# Главное меню (reply-клавиатура)
BTN_WORKOUT, BTN_MEAL, BTN_SLEEP, BTN_PHOTO, BTN_STATS = (
    "🏋️ Тренировка", "🥗 Еда", "😴 Сон", "🪞 Фото", "📊 Статистика"
)
MENU = ReplyKeyboardMarkup(
    [[BTN_WORKOUT, BTN_MEAL], [BTN_SLEEP, BTN_PHOTO], [BTN_STATS]],
    resize_keyboard=True,
)


def ikb(rows) -> InlineKeyboardMarkup:
    """rows: список рядов, каждый ряд — список (текст, callback_data)."""
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton(t, callback_data=d) for t, d in row] for row in rows]
    )


# Инлайн-клавиатуры
WORKOUT_TYPE_KB = ikb([
    [("🏋️ Силовая", "wt:strength"), ("⚽ Футбол", "wt:football")],
    [("🎾 Падел", "wt:padel"), ("🤸 Функционал", "wt:strength")],
])
SKIP_KB = ikb([[("Пропустить →", "skip")]])
MEAL_TYPE_KB = ikb([
    [("🌅 Завтрак", "mt:breakfast"), ("☀️ Обед", "mt:lunch")],
    [("🌙 Ужин", "mt:dinner"), ("🍎 Перекус", "mt:snack")],
])
SLEEP_NIGHT_KB = ikb([
    [(str(h), f"sn:{h}") for h in (5, 6, 7, 8)],
    [(str(h), f"sn:{h}") for h in (9, 10, 11)],
    [(str(h), f"sn:{h}") for h in (5.5, 6.5, 7.5, 8.5)],
])
SLEEP_DAY_KB = ikb([[(str(h), f"sd:{h}") for h in (0, 0.5, 1, 1.5, 2)]])
SLEEP_QUALITY_KB = ikb([
    [(str(q), f"sq:{q}") for q in range(1, 6)],
    [(str(q), f"sq:{q}") for q in range(6, 11)],
])
PHOTO_CAT_KB = ikb([[("🙂 Лицо", "pc:face"), ("💪 Тело", "pc:body")]])

TYPE_ICON = {"strength": "🏋️", "football": "⚽", "padel": "🎾", "other": "•"}
MEAL_RU = {"breakfast": "завтрак", "lunch": "обед", "dinner": "ужин", "snack": "перекус"}


def profile_id(update: Update) -> str:
    u = update.effective_user
    return db.get_or_create_profile(u.id, u.full_name if u else None)


async def cbq(update: Update):
    """Подтвердить нажатие inline-кнопки и вернуть её данные (после ':')."""
    q = update.callback_query
    await q.answer()
    return q


# --- /start ---------------------------------------------------
async def start(update: Update, _ctx: ContextTypes.DEFAULT_TYPE) -> int:
    profile_id(update)
    await update.message.reply_text(
        "Привет! Это твой дневник здоровья.\nЖми кнопку — дальше всё выбором.",
        reply_markup=MENU,
    )
    return ConversationHandler.END


# --- Тренировка -----------------------------------------------
async def ask_workout(update: Update, _ctx) -> int:
    await update.message.reply_text("Тип тренировки?", reply_markup=WORKOUT_TYPE_KB)
    return WORKOUT_TYPE


async def workout_type_chosen(update: Update, ctx) -> int:
    q = await cbq(update)
    ctx.user_data["wtype"] = q.data.split(":")[1]
    await q.edit_message_text(f"{TYPE_ICON[ctx.user_data['wtype']]} Тип выбран.")
    await q.message.reply_text(
        "Опиши тренировку одним сообщением — или пропусти.", reply_markup=SKIP_KB
    )
    return WORKOUT_DESC


async def _save_workout(update: Update, ctx, text: str):
    wtype = ctx.user_data.get("wtype", "strength")
    title = text.split("\n")[0][:80] if text else TYPE_ICON[wtype] + " тренировка"
    db.add_workout(profile_id(update), wtype, title, text)


async def workout_desc_text(update: Update, ctx) -> int:
    await _save_workout(update, ctx, update.message.text.strip())
    await update.message.reply_text("Записал тренировку. 💪", reply_markup=MENU)
    return ConversationHandler.END


async def workout_desc_skip(update: Update, ctx) -> int:
    q = await cbq(update)
    await _save_workout(update, ctx, "")
    await q.edit_message_text("Записал тренировку. 💪")
    await q.message.reply_text("Готово.", reply_markup=MENU)
    return ConversationHandler.END


# --- Еда ------------------------------------------------------
async def ask_meal(update: Update, _ctx) -> int:
    await update.message.reply_text("Какой приём пищи?", reply_markup=MEAL_TYPE_KB)
    return MEAL_TYPE


async def meal_type_chosen(update: Update, ctx) -> int:
    q = await cbq(update)
    ctx.user_data["meal_type"] = q.data.split(":")[1]
    await q.edit_message_text(f"Приём: {MEAL_RU[ctx.user_data['meal_type']]}.")
    await q.message.reply_text("Что съел? Напиши одним сообщением.")
    return MEAL_DESC


async def meal_desc(update: Update, ctx) -> int:
    mt = ctx.user_data.get("meal_type", "snack")
    db.add_meal(profile_id(update), mt, update.message.text.strip())
    await update.message.reply_text("Записал. 🥗", reply_markup=MENU)
    return ConversationHandler.END


# --- Сон ------------------------------------------------------
async def ask_sleep(update: Update, _ctx) -> int:
    await update.message.reply_text(
        "Сколько спал ночью (часов)?", reply_markup=SLEEP_NIGHT_KB
    )
    return SLEEP_NIGHT


async def sleep_night_chosen(update: Update, ctx) -> int:
    q = await cbq(update)
    ctx.user_data["night"] = float(q.data.split(":")[1])
    await q.edit_message_text(f"Ночью: {ctx.user_data['night']}ч.")
    await q.message.reply_text("Сколько спал днём?", reply_markup=SLEEP_DAY_KB)
    return SLEEP_DAY


async def sleep_day_chosen(update: Update, ctx) -> int:
    q = await cbq(update)
    ctx.user_data["day"] = float(q.data.split(":")[1])
    await q.edit_message_text(f"Днём: {ctx.user_data['day']}ч.")
    await q.message.reply_text("Качество сна?", reply_markup=SLEEP_QUALITY_KB)
    return SLEEP_QUALITY


async def sleep_quality_chosen(update: Update, ctx) -> int:
    q = await cbq(update)
    quality = int(q.data.split(":")[1])
    night = ctx.user_data.get("night", 0.0)
    day = ctx.user_data.get("day", 0.0)
    db.add_sleep(profile_id(update), night, day, quality)
    await q.edit_message_text(
        f"😴 Сон записан: {night}ч ночью, {day}ч днём, качество {quality}/10."
    )
    await q.message.reply_text("Готово.", reply_markup=MENU)
    return ConversationHandler.END


# --- Фото -----------------------------------------------------
async def ask_photo(update: Update, _ctx) -> int:
    await update.message.reply_text("Фото чего?", reply_markup=PHOTO_CAT_KB)
    return PHOTO_CAT


async def photo_cat_chosen(update: Update, ctx) -> int:
    q = await cbq(update)
    ctx.user_data["photo_cat"] = q.data.split(":")[1]
    label = "лицо" if ctx.user_data["photo_cat"] == "face" else "тело"
    await q.edit_message_text(f"Категория: {label}.")
    await q.message.reply_text("Теперь пришли фото.")
    return PHOTO_UPLOAD


async def photo_upload(update: Update, ctx) -> int:
    if not update.message.photo:
        await update.message.reply_text("Это не фото. Пришли картинку.")
        return PHOTO_UPLOAD
    cat = ctx.user_data.get("photo_cat", "body")
    tg_file = await update.message.photo[-1].get_file()
    data = bytes(await tg_file.download_as_bytearray())
    uid = profile_id(update)
    path = db.upload_photo_bytes(uid, data)
    db.add_photo(uid, cat, path)
    await update.message.reply_text(
        f"🪞 Фото сохранил ({'лицо' if cat == 'face' else 'тело'}).", reply_markup=MENU
    )
    return ConversationHandler.END


# --- Статистика / отмена --------------------------------------
async def stats(update: Update, _ctx) -> int:
    s = db.workout_stats(profile_id(update))
    await update.message.reply_text(
        f"📊 Тренировок: {s['total']}\n"
        f"🏋️ Силовых/функц.: {s['strength']}\n"
        f"⚽ Футбол: {s['football']}\n"
        f"🎾 Падел: {s['padel']}",
        reply_markup=MENU,
    )
    return ConversationHandler.END


async def cancel(update: Update, _ctx) -> int:
    await update.message.reply_text("Ок, отменил.", reply_markup=MENU)
    return ConversationHandler.END


def build_app() -> Application:
    app = Application.builder().token(os.environ["BOT_TOKEN"]).build()

    # Вход в каждый поток: кнопка меню ИЛИ латинский шорткат
    entries = [
        (BTN_WORKOUT, "tren", ask_workout),
        (BTN_MEAL, "eda", ask_meal),
        (BTN_SLEEP, "son", ask_sleep),
        (BTN_PHOTO, "foto", ask_photo),
    ]

    conv = ConversationHandler(
        entry_points=[CommandHandler("start", start)]
        + [MessageHandler(filters.Regex(f"^{re.escape(b)}$"), fn) for b, _c, fn in entries]
        + [CommandHandler(c, fn) for _b, c, fn in entries],
        states={
            WORKOUT_TYPE: [CallbackQueryHandler(workout_type_chosen, pattern="^wt:")],
            WORKOUT_DESC: [
                CallbackQueryHandler(workout_desc_skip, pattern="^skip$"),
                MessageHandler(filters.TEXT & ~filters.COMMAND, workout_desc_text),
            ],
            MEAL_TYPE: [CallbackQueryHandler(meal_type_chosen, pattern="^mt:")],
            MEAL_DESC: [MessageHandler(filters.TEXT & ~filters.COMMAND, meal_desc)],
            SLEEP_NIGHT: [CallbackQueryHandler(sleep_night_chosen, pattern="^sn:")],
            SLEEP_DAY: [CallbackQueryHandler(sleep_day_chosen, pattern="^sd:")],
            SLEEP_QUALITY: [CallbackQueryHandler(sleep_quality_chosen, pattern="^sq:")],
            PHOTO_CAT: [CallbackQueryHandler(photo_cat_chosen, pattern="^pc:")],
            PHOTO_UPLOAD: [MessageHandler(filters.PHOTO | filters.TEXT, photo_upload)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        allow_reentry=True,
    )

    app.add_handler(conv)
    app.add_handler(MessageHandler(filters.Regex(f"^{re.escape(BTN_STATS)}$"), stats))
    app.add_handler(CommandHandler("stats", stats))
    return app


if __name__ == "__main__":
    build_app().run_polling()
