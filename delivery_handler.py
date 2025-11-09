# delivery_handler.py
import logging
from telegram import Update
from telegram.ext import ContextTypes
from keyboards import Keyboards
from config import config, MESSAGES

logger = logging.getLogger(__name__)

class DeliveryHandler:
    async def show_delivery_info(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        try:
            keyboard = [
                [{"text": "🔙 Назад к заказу", "callback_data": "back_to_order"}],
                [{"text": "🗺️ Зоны доставки", "callback_data": "delivery_zones"},
                 {"text": "⏰ Время доставки", "callback_data": "delivery_time"}],
                [{"text": "💰 Стоимость доставки", "callback_data": "delivery_cost"},
                 {"text": "📦 Самовывоз", "callback_data": "pickup_info"}],
                [{"text": "🏠 Главное меню", "callback_data": "main_menu"}]
            ]
            text = MESSAGES['delivery_info']
            markup = Keyboards.KeyboardUtils.create_inline_keyboard(keyboard)
            if update.callback_query:
                await update.callback_query.edit_message_text(text, reply_markup=markup, parse_mode='Markdown')
            else:
                await context.bot.send_message(update.effective_chat.id, text, reply_markup=markup, parse_mode='Markdown')
        except Exception as e:
            logger.error(f"Ошибка в show_delivery_info: {e}")
            await self._send_error_message(update, context)

    async def show_delivery_zones(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        try:
            zones_text = (
                f"🗺️ Зоны доставки\n\n"
                f"Зона 1: центр, {int(config.DELIVERY_COST)}₽, 1–2 ч\n"
                f"Зона 2: районы, {int(config.DELIVERY_COST)}₽, 2–4 ч\n"
                f"Зона 3: пригород, {int(config.DELIVERY_COST*1.5)}₽, 4–6 ч\n"
                f"Бесплатно от {int(config.FREE_DELIVERY_FROM)}₽"
            )
            kb = Keyboards.KeyboardUtils.create_inline_keyboard([
                [{"text": "🔙 Назад к доставке", "callback_data": "delivery_info"},
                 {"text": "🔙 Назад к заказу", "callback_data": "back_to_order"}],
                [{"text": "📞 Связаться с менеджером", "callback_data": "contact_support"}]
            ])
            await update.callback_query.edit_message_text(zones_text, reply_markup=kb)
        except Exception as e:
            logger.error(f"Ошибка в show_delivery_zones: {e}")
            await self._send_error_message(update, context)

    async def show_delivery_time(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        try:
            time_text = "⏰ Время доставки: Пн‑Пт 10:00–20:00, Сб 10:00–18:00; экспресс до 2 ч +200₽"
            kb = Keyboards.KeyboardUtils.create_inline_keyboard([
                [{"text": "🔙 Назад к доставке", "callback_data": "delivery_info"},
                 {"text": "🔙 Назад к заказу", "callback_data": "back_to_order"}]
            ])
            await update.callback_query.edit_message_text(time_text, reply_markup=kb)
        except Exception as e:
            logger.error(f"Ошибка в show_delivery_time: {e}")
            await self._send_error_message(update, context)

    async def show_delivery_cost(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        try:
            cost_text = (
                f"💰 Стоимость: {int(config.DELIVERY_COST)}₽ по городу\n"
                f"🆓 Бесплатно от {int(config.FREE_DELIVERY_FROM)}₽\n"
                f"⚡ Экспресс: {int(config.DELIVERY_COST+200)}₽"
            )
            kb = Keyboards.KeyboardUtils.create_inline_keyboard([
                [{"text": "🔙 Назад к доставке", "callback_data": "delivery_info"},
                 {"text": "🔙 Назад к заказу", "callback_data": "back_to_order"}],
                [{"text": "🛍️ Продолжить покупки", "callback_data": "back_to_categories"}]
            ])
            await update.callback_query.edit_message_text(cost_text, reply_markup=kb)
        except Exception as e:
            logger.error(f"Ошибка в show_delivery_cost: {e}")
            await self._send_error_message(update, context)

    async def show_pickup_info(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        try:
            pickup_text = "📦 Самовывоз: ул. Примерная, 123; Пн‑Пт 9:00–19:00, Сб 10:00–16:00"
            kb = Keyboards.KeyboardUtils.create_inline_keyboard([
                [{"text": "🔙 Назад к доставке", "callback_data": "delivery_info"},
                 {"text": "🔙 Назад к заказу", "callback_data": "back_to_order"}]
            ])
            await update.callback_query.edit_message_text(pickup_text, reply_markup=kb)
        except Exception as e:
            logger.error(f"Ошибка в show_pickup_info: {e}")
            await self._send_error_message(update, context)

    async def _send_error_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        msg = "❌ Ошибка доставки. Попробуйте ещё раз."
        try:
            if update.callback_query:
                await update.callback_query.edit_message_text(msg, reply_markup=Keyboards.categories_selection())
            else:
                await context.bot.send_message(update.effective_chat.id, msg, reply_markup=Keyboards.categories_selection())
        except Exception as e:
            logger.error(f"Ошибка при отправке сообщения об ошибке: {e}")
