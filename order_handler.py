# order_handler.py
import logging
from typing import Optional, List
from telegram import Update
from telegram.ext import (
    ContextTypes, ConversationHandler, CallbackQueryHandler, MessageHandler, filters
)
from database_models import Cart, Order
from keyboards import Keyboards
from config import config

logger = logging.getLogger(__name__)

# Этапы сценария
NAME, PHONE, DELIVERY_METHOD, PUDO_INPUT, COMMENT, CONFIRM = range(6)

class OrderHandler:
    def __init__(self):
        pass

    def get_conversation_handler(self) -> ConversationHandler:
        return ConversationHandler(
            entry_points=[CallbackQueryHandler(self.start_order, pattern="^create_order$")],
            states={
                NAME: [MessageHandler(filters.TEXT & ~filters.COMMAND, self.get_name),
                       CallbackQueryHandler(self.cancel, pattern="^cancel_order$")],
                PHONE: [MessageHandler(filters.TEXT & ~filters.COMMAND, self.get_phone),
                        CallbackQueryHandler(self.cancel, pattern="^cancel_order$")],
                DELIVERY_METHOD: [
                    CallbackQueryHandler(self.choose_method, pattern="^select_delivery_(ozon|yandex|pickup)$"),
                    CallbackQueryHandler(self.cancel, pattern="^cancel_order$"),
                ],
                PUDO_INPUT: [MessageHandler(filters.TEXT & ~filters.COMMAND, self.get_pudo),
                             CallbackQueryHandler(self.cancel, pattern="^cancel_order$")],
                COMMENT: [MessageHandler(filters.TEXT & ~filters.COMMAND, self.get_comment),
                          CallbackQueryHandler(self.skip_comment, pattern="^skip_comment$"),
                          CallbackQueryHandler(self.cancel, pattern="^cancel_order$")],
                CONFIRM: [
                    CallbackQueryHandler(self.confirm, pattern="^confirm_order$"),
                    CallbackQueryHandler(self.cancel, pattern="^cancel_order$"),
                ],
            },
            fallbacks=[CallbackQueryHandler(self.cancel, pattern="^cancel_order$")],
            name="checkout_flow",
            persistent=False,
        )

    # Старт оформления
    async def start_order(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        q = update.callback_query
        user_id = update.effective_user.id
        items = Cart.get_items(user_id)
        if not items:
            await q.answer("Корзина пуста", show_alert=True)
            return ConversationHandler.END

        total = sum(i["total_price"] for i in items)
        summary = self._format_summary(items, total)
        context.user_data["checkout"] = {"items": items, "total": total}

        text = f"🧾 Оформление заказа\n\n{summary}\n\nВведите ФИО получателя:"
        try:
            await q.edit_message_text(text, reply_markup=Keyboards.order_step_controls())
        except Exception:
            await context.bot.send_message(update.effective_chat.id, text, reply_markup=Keyboards.order_step_controls())
        return NAME

    async def get_name(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        context.user_data["checkout"]["name"] = update.message.text.strip()
        await update.message.reply_text("Введите телефон (например, +7XXXXXXXXXX):", reply_markup=Keyboards.order_step_controls())
        return PHONE

    async def get_phone(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        phone = update.message.text.strip()
        context.user_data["checkout"]["phone"] = phone
        # Выбор метода доставки
        await update.message.reply_text(
            "Выберите способ доставки:",
            reply_markup=Keyboards.delivery_method_select()
        )
        return DELIVERY_METHOD

    async def choose_method(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        method = update.callback_query.data.split("_")[-1]  # ozon|yandex|pickup
        co = context.user_data["checkout"]
        co["delivery_method"] = method
        # ПВЗ → просим ссылку/адрес ПВЗ; Самовывоз → сразу к комментарию
        if method in ("ozon", "yandex"):
            prov = "OZON" if method == "ozon" else "Яндекс"
            text = f"📦 ПВЗ {prov}\nПришлите ссылку на ПВЗ (из карты/приложения) или точный адрес/код точки."
            try:
                await update.callback_query.edit_message_text(text, reply_markup=Keyboards.order_step_controls())
            except Exception:
                await update.callback_query.message.reply_text(text, reply_markup=Keyboards.order_step_controls())
            return PUDO_INPUT
        else:
            # Самовывоз
            pickup_addr = getattr(config, "PICKUP_ADDRESS", "Точка самовывоза (адрес уточним в чате)")
            co["address"] = f"Самовывоз: {pickup_addr}"
            co["delivery_cost_override"] = 0.0
            text = "Оставьте комментарий к заказу (или нажмите «Пропустить»)."
            try:
                await update.callback_query.edit_message_text(text, reply_markup=Keyboards.comment_or_skip())
            except Exception:
                await update.callback_query.message.reply_text(text, reply_markup=Keyboards.comment_or_skip())
            return COMMENT

    async def get_pudo(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        co = context.user_data["checkout"]
        prov = "OZON" if co["delivery_method"] == "ozon" else "Яндекс"
        co["address"] = f"ПВЗ {prov}: {update.message.text.strip()}"
        co["delivery_cost_override"] = 0.0
        await update.message.reply_text(
            "Оставьте комментарий к заказу (или нажмите «Пропустить»).",
            reply_markup=Keyboards.comment_or_skip()
        )
        return COMMENT

    async def get_comment(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        context.user_data["checkout"]["comment"] = update.message.text.strip()
        return await self._show_confirmation(update, context)

    async def skip_comment(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        context.user_data["checkout"]["comment"] = ""
        return await self._show_confirmation(update, context)

    async def _show_confirmation(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        co = context.user_data["checkout"]
        items = co["items"]
        total = co["total"]
        method = co["delivery_method"]
        addr = co.get("address", "")
        method_h = "ПВЗ OZON" if method == "ozon" else ("ПВЗ Яндекс" if method == "yandex" else "Самовывоз")
        comment = co.get("comment", "")

        summary = self._format_summary(items, total)
        text = (
            f"✅ Подтверждение заказа\n\n{summary}\n"
            f"🚚 Способ: {method_h}\n"
            f"📍 Адрес/ссылка: {addr}\n"
            f"📝 Комментарий: {comment or '—'}\n\n"
            f"Нажмите «Подтвердить» для оформления."
        )
        try:
            if update.callback_query:
                await update.callback_query.edit_message_text(text, reply_markup=Keyboards.order_confirmation())
            else:
                await update.message.reply_text(text, reply_markup=Keyboards.order_confirmation())
        except Exception:
            if update.callback_query:
                await update.callback_query.message.reply_text(text, reply_markup=Keyboards.order_confirmation())
            else:
                await context.bot.send_message(update.effective_chat.id, text, reply_markup=Keyboards.order_confirmation())
        return CONFIRM

    async def confirm(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        co = context.user_data.get("checkout", {})
        user_id = update.effective_user.id
        customer = {
            "name": co.get("name"),
            "phone": co.get("phone"),
            "address": co.get("address"),
            "notes": f"Метод доставки: {co.get('delivery_method') or '—'}; Комментарий: {co.get('comment') or '—'}",
            "delivery_cost_override": co.get("delivery_cost_override"),
        }
        order_id = Order.create(user_id, customer)
        if not order_id:
            if update.callback_query:
                await update.callback_query.edit_message_text("❌ Не удалось оформить заказ. Попробуйте позже.",
                                                             reply_markup=Keyboards.categories_selection())
            else:
                await update.message.reply_text("❌ Не удалось оформить заказ. Попробуйте позже.",
                                                reply_markup=Keyboards.categories_selection())
            return ConversationHandler.END

        # 1) Сообщение покупателю
        notify_text = f"🎉 Заказ №{order_id} оформлен! Мы свяжемся для подтверждения."
        if update.callback_query:
            await update.callback_query.edit_message_text(notify_text, reply_markup=Keyboards.categories_selection())
        else:
            await update.message.reply_text(notify_text, reply_markup=Keyboards.categories_selection())

        # 2) Уведомление администраторам
        try:
            items = co.get("items", [])
            total = co.get("total", 0)
            method = co.get("delivery_method") or "—"
            address = co.get("address") or "—"
            comment = co.get("comment") or "—"
            lines = [f"🆕 Новый заказ №{order_id}",
                     f"👤 Пользователь: id {user_id} (@{update.effective_user.username or '—'})",
                     f"🧾 Состав:"]
            for it in items:
                lines.append(f"• {it['name']} — {int(it['price'])} ₽ × {it['quantity']} = {int(it['total_price'])} ₽")
            lines += [
                f"💳 Сумма товаров: {int(total)} ₽",
                f"🚚 Способ: {('ПВЗ OZON' if method=='ozon' else ('ПВЗ Яндекс' if method=='yandex' else 'Самовывоз'))}",
                f"📍 Адрес/ПВЗ: {address}",
                f"📞 Телефон: {customer.get('phone') or '—'}",
                f"👤 ФИО: {customer.get('name') or '—'}",
                f"📝 Комментарий: {comment}",
            ]
            admin_msg = "\n".join(lines)
            for admin_id in config.ADMIN_IDS:
                try:
                    await context.bot.send_message(admin_id, admin_msg)
                except Exception as e:
                    logger.warning(f"Не удалось уведомить админа {admin_id}: {e}")
        except Exception as e:
            logger.error(f"Ошибка уведомления админов о заказе {order_id}: {e}")

        # 3) Очистить состояние
        context.user_data.pop("checkout", None)
        return ConversationHandler.END

    async def cancel(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        context.user_data.pop("checkout", None)
        if update.callback_query:
            await update.callback_query.edit_message_text("❎ Оформление заказа отменено.",
                                                          reply_markup=Keyboards.categories_selection())
        else:
            await update.message.reply_text("❎ Оформление заказа отменено.",
                                            reply_markup=Keyboards.categories_selection())
        return ConversationHandler.END

    def _format_summary(self, items: List[dict], total: float) -> str:
        lines = []
        for it in items:
            lines.append(f"• {it['name']} — {int(it['price'])} ₽ × {it['quantity']} = {int(it['total_price'])} ₽")
        lines.append(f"\n💳 Сумма товаров: {int(total)} ₽")
        return "\n".join(lines)
