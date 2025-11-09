# boarding_handler.py
import logging
from telegram import Update
from telegram.ext import ContextTypes, ConversationHandler, MessageHandler, filters, CallbackQueryHandler
from database_models import BoardingRequest
from keyboards import Keyboards
from config import config, MESSAGES

logger = logging.getLogger(__name__)

DOG_NAME, DOG_BREED, DOG_AGE, START_DATE, END_DATE, SPECIAL_REQUIREMENTS, CONFIRM_BOARDING = range(7)

class BoardingHandler:
    def __init__(self):
        self.user_boarding_data = {}

    def get_conversation_handler(self):
        return ConversationHandler(
            entry_points=[CallbackQueryHandler(self.start_boarding_request, pattern='^create_boarding_request$')],
            states={
                DOG_NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, self.get_dog_name),
                           CallbackQueryHandler(self.cancel_boarding_request, pattern='^cancel_boarding$')],
                DOG_BREED: [MessageHandler(filters.TEXT & ~filters.COMMAND, self.get_dog_breed),
                            CallbackQueryHandler(self.cancel_boarding_request, pattern='^cancel_boarding$')],
                DOG_AGE: [MessageHandler(filters.TEXT & ~filters.COMMAND, self.get_dog_age),
                          CallbackQueryHandler(self.cancel_boarding_request, pattern='^cancel_boarding$')],
                START_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, self.get_start_date),
                             CallbackQueryHandler(self.cancel_boarding_request, pattern='^cancel_boarding$')],
                END_DATE: [MessageHandler(filters.TEXT & ~filters.COMMAND, self.get_end_date),
                           CallbackQueryHandler(self.cancel_boarding_request, pattern='^cancel_boarding$')],
                SPECIAL_REQUIREMENTS: [MessageHandler(filters.TEXT & ~filters.COMMAND, self.get_special_requirements),
                                       CallbackQueryHandler(self.cancel_boarding_request, pattern='^cancel_boarding$')],
                CONFIRM_BOARDING: [CallbackQueryHandler(self.confirm_boarding_request, pattern='^confirm_boarding$'),
                                   CallbackQueryHandler(self.cancel_boarding_request, pattern='^cancel_boarding$')],
            },
            fallbacks=[CallbackQueryHandler(self.cancel_boarding_request, pattern='^cancel_boarding$')],
            allow_reentry=True
        )

    async def show_boarding_info(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        kb = Keyboards.KeyboardUtils.create_inline_keyboard([
            [{"text": "📝 Оставить заявку", "callback_data": "create_boarding_request"}],
            [{"text": "📞 Связаться с нами", "callback_data": "contact_support"}],
            [{"text": "🏠 Главное меню", "callback_data": "main_menu"}]
        ])
        if update.callback_query:
            await update.callback_query.edit_message_text(MESSAGES['boarding_info'], reply_markup=kb, parse_mode='Markdown')
        else:
            await context.bot.send_message(update.effective_chat.id, MESSAGES['boarding_info'], reply_markup=kb, parse_mode='Markdown')

    async def start_boarding_request(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        user_id = update.effective_user.id
        self.user_boarding_data[user_id] = {}
        await update.callback_query.edit_message_text(
            "🐕 Заявка на передержку\n\nШаг 1/6: Как зовут питомца?",
            reply_markup=Keyboards.boarding_step_controls()
        )
        return DOG_NAME

    async def get_dog_name(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        user_id = update.effective_user.id
        name = update.message.text.strip()
        if not (1 <= len(name) <= 50):
            await update.message.reply_text("❌ Имя 1–50 символов. Попробуйте ещё раз:", reply_markup=Keyboards.boarding_step_controls())
            return DOG_NAME
        self.user_boarding_data[user_id]['dog_name'] = name
        await update.message.reply_text("🐶 Шаг 2/6: Укажите породу (или «Метис»):", reply_markup=Keyboards.boarding_step_controls())
        return DOG_BREED

    async def get_dog_breed(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        user_id = update.effective_user.id
        breed = update.message.text.strip()
        if not (2 <= len(breed) <= 50):
            await update.message.reply_text("❌ Порода 2–50 символов. Попробуйте ещё раз:", reply_markup=Keyboards.boarding_step_controls())
            return DOG_BREED
        self.user_boarding_data[user_id]['dog_breed'] = breed
        await update.message.reply_text("🎂 Шаг 3/6: Возраст (например: 3 года, 8 месяцев):", reply_markup=Keyboards.boarding_step_controls())
        return DOG_AGE

    async def get_dog_age(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        user_id = update.effective_user.id
        age = update.message.text.strip()
        if not (1 <= len(age) <= 20):
            await update.message.reply_text("❌ Возраст 1–20 символов. Попробуйте ещё раз:", reply_markup=Keyboards.boarding_step_controls())
            return DOG_AGE
        self.user_boarding_data[user_id]['dog_age'] = age
        await update.message.reply_text("📅 Шаг 4/6: Дата начала (например: 15.01.2026):", reply_markup=Keyboards.boarding_step_controls())
        return START_DATE

    async def get_start_date(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        user_id = update.effective_user.id
        start_date = update.message.text.strip()
        if not (5 <= len(start_date) <= 30):
            await update.message.reply_text("❌ Уточните дату (5–30 символов):", reply_markup=Keyboards.boarding_step_controls())
            return START_DATE
        self.user_boarding_data[user_id]['start_date'] = start_date
        await update.message.reply_text("📅 Шаг 5/6: Дата окончания:", reply_markup=Keyboards.boarding_step_controls())
        return END_DATE

    async def get_end_date(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        user_id = update.effective_user.id
        end_date = update.message.text.strip()
        if not (5 <= len(end_date) <= 30):
            await update.message.reply_text("❌ Уточните дату (5–30 символов):", reply_markup=Keyboards.boarding_step_controls())
            return END_DATE
        self.user_boarding_data[user_id]['end_date'] = end_date
        await update.message.reply_text("📝 Шаг 6/6: Особые требования (необязательно, «Нет» если отсутствуют):", reply_markup=Keyboards.boarding_step_controls())
        return SPECIAL_REQUIREMENTS

    async def get_special_requirements(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        user_id = update.effective_user.id
        txt = update.message.text.strip()
        self.user_boarding_data[user_id]['special_requirements'] = "" if txt.lower() in ("нет", "no") else txt
        return await self._show_confirmation(update, context, user_id)

    async def _show_confirmation(self, update: Update, context: ContextTypes.DEFAULT_TYPE, user_id: int):
        d = self.user_boarding_data[user_id]
        msg = (
            "📋 Подтверждение заявки\n\n"
            f"🐕 Имя: {d['dog_name']}\n"
            f"🐶 Порода: {d['dog_breed']}\n"
            f"🎂 Возраст: {d['dog_age']}\n"
            f"📅 Период: {d['start_date']} — {d['end_date']}\n"
            f"📝 Особые требования: {d['special_requirements'] or '—'}\n\n"
            "Нажмите «Подтвердить заявку»."
        )
        kb = Keyboards.KeyboardUtils.create_inline_keyboard([
            [{"text": "✅ Подтвердить заявку", "callback_data": "confirm_boarding"}],
            [{"text": "❌ Отменить", "callback_data": "cancel_boarding"}]
        ])
        await update.message.reply_text(msg, reply_markup=kb)
        return CONFIRM_BOARDING

    async def confirm_boarding_request(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        user_id = update.effective_user.id
        req_id = BoardingRequest.create(user_id, self.user_boarding_data.get(user_id, {}))
        if req_id:
            # уведомление админам
            d = self.user_boarding_data[user_id]
            admin_text = (f"🏠 Новая заявка №{req_id}\n"
                          f"Питомец: {d['dog_name']} / {d['dog_breed']} / {d['dog_age']}\n"
                          f"Период: {d['start_date']} — {d['end_date']}\n"
                          f"Требования: {d['special_requirements'] or '—'}")
            for admin_id in config.ADMIN_IDS:
                try:
                    await context.bot.send_message(admin_id, admin_text)
                except Exception:
                    pass
            await update.callback_query.edit_message_text(
                f"✅ Заявка №{req_id} принята! Менеджер свяжется для подтверждения.",
                reply_markup=Keyboards.categories_selection()
            )
            self.user_boarding_data.pop(user_id, None)
        else:
            await update.callback_query.edit_message_text("❌ Не удалось создать заявку.", reply_markup=Keyboards.categories_selection())
        return ConversationHandler.END

    async def cancel_boarding_request(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> int:
        self.user_boarding_data.pop(update.effective_user.id, None)
        if update.callback_query:
            await update.callback_query.edit_message_text("❌ Заявка отменена.", reply_markup=Keyboards.categories_selection())
        else:
            await update.message.reply_text("❌ Заявка отменена.", reply_markup=Keyboards.categories_selection())
        return ConversationHandler.END
