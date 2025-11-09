# cart_handler.py
"""
Обработчик корзины покупок
"""
import logging
from telegram import Update
from telegram.ext import ContextTypes
from telegram.error import BadRequest

from database_models import Cart, Product
from keyboards import Keyboards
from config import config, MESSAGES

logger = logging.getLogger(__name__)

class CartHandler:
    """Обработчик корзины покупок"""

    async def show_cart(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Показать содержимое корзины"""
        try:
            user_id = update.effective_user.id
            cart_items = Cart.get_items(user_id)
            if not cart_items:
                await self._send_empty_cart_message(update, context)
                return

            # Сообщение о содержимом корзины
            message_text = "🛒 **Ваша корзина:**\n\n"
            total_amount = 0
            for i, item in enumerate(cart_items, 1):
                item_total = item['total_price']
                total_amount += item_total
                message_text += f"{i}. **{item['name']}**\n"
                message_text += f"  💰 {item['price']:.0f} ₽ × {item['quantity']} = {item_total:.0f} ₽\n\n"

            delivery_cost = config.DELIVERY_COST if total_amount < config.FREE_DELIVERY_FROM else 0
            message_text += f"💳 **Сумма товаров:** {total_amount:.0f} ₽\n"
            if delivery_cost > 0:
                message_text += f"🚚 **Доставка:** {delivery_cost:.0f} ₽\n"
                message_text += f"💰 **Итого:** {total_amount + delivery_cost:.0f} ₽\n\n"
                need_for_free = config.FREE_DELIVERY_FROM - total_amount
                if need_for_free > 0:
                    message_text += f"💡 Добавьте товаров на {need_for_free:.0f} ₽ для бесплатной доставки!\n\n"
            else:
                message_text += "🚚 **Доставка:** Бесплатно! 🎉\n"
                message_text += f"💰 **Итого:** {total_amount:.0f} ₽\n\n"

            message_text += "🎯 Выберите действие:"
            keyboard = Keyboards.cart_management(cart_items)

            if update.callback_query:
                try:
                    await update.callback_query.edit_message_text(
                        message_text, reply_markup=keyboard, parse_mode='Markdown'
                    )
                except BadRequest as e:
                    # Если содержимое не изменилось — просто подтверждаем нажатие
                    if "message is not modified" in str(e).lower():
                        await update.callback_query.answer("Корзина без изменений", show_alert=False)
                        return
                    # Если это было фото — пробуем обновить подпись
                    try:
                        await update.callback_query.edit_message_caption(
                            caption=message_text, reply_markup=keyboard, parse_mode='Markdown'
                        )
                    except Exception:
                        # В крайнем случае отправляем новое сообщение
                        await update.callback_query.message.reply_text(
                            message_text, reply_markup=keyboard, parse_mode='Markdown'
                        )
            else:
                await context.bot.send_message(
                    chat_id=update.effective_chat.id,
                    text=message_text,
                    reply_markup=keyboard,
                    parse_mode='Markdown'
                )
        except Exception as e:
            logger.error(f"Ошибка в show_cart: {e}")
            await self._send_error_message(update, context)

    async def add_to_cart(self, update: Update, context: ContextTypes.DEFAULT_TYPE,
                          product_id: int, quantity: int = 1) -> None:
        """Добавить товар в корзину"""
        try:
            user_id = update.effective_user.id
            product = Product.get_by_id(product_id)
            if not product:
                await update.callback_query.answer("❌ Товар не найден", show_alert=True)
                return

            success = Cart.add_item(user_id, product_id, quantity)
            if success:
                await update.callback_query.answer(
                    f"✅ {product['name']} добавлен в корзину!", show_alert=False
                )
                message_text = (
                    f"✅ **Товар добавлен в корзину!**\n\n"
                    f"🛍️ {product['name']}\n"
                    f"💰 {product['price']:.0f} ₽\n\n"
                    "Что делаем дальше?"
                )
                keyboard = [
                    [{"text": "🛒 Перейти в корзину", "callback_data": "show_cart"},
                     {"text": "🛍️ Продолжить покупки", "callback_data": "continue_shopping"}]
                ]
                try:
                    await update.callback_query.edit_message_text(
                        message_text,
                        reply_markup=Keyboards.KeyboardUtils.create_inline_keyboard(keyboard),
                        parse_mode='Markdown'
                    )
                except BadRequest as e:
                    if "message is not modified" in str(e).lower():
                        await update.callback_query.answer("Корзина без изменений", show_alert=False)
                        return
                    try:
                        await update.callback_query.edit_message_caption(
                            caption=message_text,
                            reply_markup=Keyboards.KeyboardUtils.create_inline_keyboard(keyboard),
                            parse_mode='Markdown'
                        )
                    except Exception:
                        await update.callback_query.message.reply_text(
                            message_text,
                            reply_markup=Keyboards.KeyboardUtils.create_inline_keyboard(keyboard),
                            parse_mode='Markdown'
                        )
            else:
                await update.callback_query.answer("❌ Ошибка при добавлении в корзину", show_alert=True)
        except Exception as e:
            logger.error(f"Ошибка в add_to_cart: {e}")
            await update.callback_query.answer("❌ Произошла ошибка", show_alert=True)

    async def remove_from_cart(self, update: Update, context: ContextTypes.DEFAULT_TYPE,
                               product_id: int) -> None:
        """Удалить товар из корзины"""
        try:
            user_id = update.effective_user.id
            product = Product.get_by_id(product_id)
            product_name = product['name'] if product else "Товар"

            success = Cart.remove_item(user_id, product_id)
            if success:
                await update.callback_query.answer(
                    f"🗑️ {product_name} удален из корзины", show_alert=False
                )
                await self.show_cart(update, context)
            else:
                await update.callback_query.answer("❌ Товар не найден в корзине", show_alert=True)
        except Exception as e:
            logger.error(f"Ошибка в remove_from_cart: {e}")
            await update.callback_query.answer("❌ Произошла ошибка", show_alert=True)

    async def clear_cart(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Очистить корзину (подтверждение)"""
        try:
            message_text = "❓ Вы уверены, что хотите очистить корзину?\n\n⚠️ Все товары будут удалены из корзины."
            keyboard = [
                [{"text": "✅ Да, очистить", "callback_data": "confirm_clear_cart"},
                 {"text": "❌ Отмена", "callback_data": "show_cart"}]
            ]
            try:
                await update.callback_query.edit_message_text(
                    message_text,
                    reply_markup=Keyboards.KeyboardUtils.create_inline_keyboard(keyboard),
                    parse_mode='Markdown'
                )
            except BadRequest as e:
                if "message is not modified" in str(e).lower():
                    await update.callback_query.answer("Корзина без изменений", show_alert=False)
                    return
                try:
                    await update.callback_query.edit_message_caption(
                        caption=message_text,
                        reply_markup=Keyboards.KeyboardUtils.create_inline_keyboard(keyboard),
                        parse_mode='Markdown'
                    )
                except Exception:
                    await update.callback_query.message.reply_text(
                        message_text,
                        reply_markup=Keyboards.KeyboardUtils.create_inline_keyboard(keyboard),
                        parse_mode='Markdown'
                    )
        except Exception as e:
            logger.error(f"Ошибка в clear_cart: {e}")
            await self._send_error_message(update, context)

    async def confirm_clear_cart(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Подтвердить очистку корзины"""
        try:
            user_id = update.effective_user.id
            success = Cart.clear(user_id)
            if success:
                await update.callback_query.answer("🗑️ Корзина очищена", show_alert=False)
                await self._send_empty_cart_message(update, context)
            else:
                await update.callback_query.answer("❌ Ошибка при очистке корзины", show_alert=True)
        except Exception as e:
            logger.error(f"Ошибка в confirm_clear_cart: {e}")
            await update.callback_query.answer("❌ Произошла ошибка", show_alert=True)

    async def get_cart_summary(self, user_id: int) -> dict:
        """Краткая информация о корзине"""
        try:
            cart_items = Cart.get_items(user_id)
            total_amount = Cart.get_total(user_id)
            delivery_cost = config.DELIVERY_COST if total_amount < config.FREE_DELIVERY_FROM else 0
            return {
                'items': cart_items,
                'items_count': len(cart_items),
                'total_amount': total_amount,
                'delivery_cost': delivery_cost,
                'final_total': total_amount + delivery_cost,
                'has_free_delivery': delivery_cost == 0
            }
        except Exception as e:
            logger.error(f"Ошибка в get_cart_summary: {e}")
            return {
                'items': [],
                'items_count': 0,
                'total_amount': 0,
                'delivery_cost': 0,
                'final_total': 0,
                'has_free_delivery': False
            }

    async def _send_empty_cart_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Отправить сообщение о пустой корзине"""
        message_text = f"{MESSAGES['cart_empty']}\n\n🛍️ Перейдите в каталог, чтобы выбрать товары:"
        keyboard = Keyboards.categories_selection()
        if update.callback_query:
            try:
                await update.callback_query.edit_message_text(message_text, reply_markup=keyboard)
            except BadRequest as e:
                if "message is not modified" in str(e).lower():
                    await update.callback_query.answer("Корзина пуста", show_alert=False)
                    return
                try:
                    await update.callback_query.edit_message_caption(caption=message_text, reply_markup=keyboard)
                except Exception:
                    await update.callback_query.message.reply_text(message_text, reply_markup=keyboard)
        else:
            await context.bot.send_message(chat_id=update.effective_chat.id, text=message_text, reply_markup=keyboard)

    async def _send_error_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        """Отправить сообщение об ошибке"""
        error_text = "❌ Произошла ошибка при работе с корзиной. Попробуйте еще раз."
        try:
            if update.callback_query:
                try:
                    await update.callback_query.edit_message_text(error_text, reply_markup=Keyboards.categories_selection())
                except Exception:
                    await update.callback_query.message.reply_text(error_text, reply_markup=Keyboards.categories_selection())
            else:
                await context.bot.send_message(chat_id=update.effective_chat.id, text=error_text, reply_markup=Keyboards.categories_selection())
        except Exception as e:
            logger.error(f"Ошибка при отправке сообщения об ошибке: {e}")
