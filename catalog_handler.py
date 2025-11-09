# catalog_handler.py
"""
Обработчик каталога товаров
"""
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from database_models import Category, Product
from keyboards import Keyboards
from config import config, MESSAGES

logger = logging.getLogger(__name__)

class CatalogHandler:
    """Обработчик каталога товаров"""

    # Подменю «Вкусняшки»
    async def show_treats_menu(self, update: Update, context: ContextTypes.DEFAULT_TYPE, category_id: int = 1) -> None:
        text = "🦴 Вкусняшки\nВыберите раздел:"
        kb = Keyboards.treats_submenu()
        if update.callback_query:
            await update.callback_query.edit_message_text(text, reply_markup=kb)
        else:
            await context.bot.send_message(update.effective_chat.id, text, reply_markup=kb)

    # Показ категории с фильтром по тегу (chew/train/None)
    async def show_category_with_tag(self, update: Update, context: ContextTypes.DEFAULT_TYPE,
                                     category_id: int, tag: str = None, page: int = 1) -> None:
        try:
            context.user_data['last_category'] = category_id
            context.user_data['last_page'] = page

            offset = (page - 1) * config.ITEMS_PER_PAGE
            products = Product.get_by_category(category_id, config.ITEMS_PER_PAGE, offset, tag=tag)
            if not products:
                tagname = "Все" if not tag else ("Долгоиграющие" if tag == "chew" else "Для дрессировки")
                msg = f"Товаров не найдено.\nКатегория: Вкусняшки ({tagname})"
                if update.callback_query:
                    await update.callback_query.edit_message_text(msg, reply_markup=Keyboards.treats_submenu())
                else:
                    await context.bot.send_message(update.effective_chat.id, msg, reply_markup=Keyboards.treats_submenu())
                return

            total = Product.count_by_category(category_id, tag=tag)
            total_pages = (total + config.ITEMS_PER_PAGE - 1) // config.ITEMS_PER_PAGE

            tag_label = "" if not tag else (" • Долгоиграющие" if tag == "chew" else " • Для дрессировки")
            text = f"🦴 Вкусняшки{tag_label}\n\nНайдено: {total}\nСтр. {page} из {total_pages}\n\n"
            for i, p in enumerate(products, 1):
                text += f"{i + offset}. {p['name']}\n💰 {p['price']:.0f} ₽\n"
                if p.get('description'):
                    d = p['description'][:100] + ("…" if len(p['description']) > 100 else "")
                    text += f"📝 {d}\n"
                text += "\n"
            text += "👆 Выберите товар"

            # Базовая клавиатура и добавление строки «Вкусняшки»
            base_kb = Keyboards.catalog_pagination(category_id, page, total_pages, products)
            rows = [list(r) for r in base_kb.inline_keyboard]  # кортежи -> списки
            rows.append([InlineKeyboardButton("🔙 Вкусняшки", callback_data="treats_menu")])
            kb = InlineKeyboardMarkup(rows)

            if update.callback_query:
                try:
                    await update.callback_query.edit_message_text(text, reply_markup=kb)
                except Exception:
                    await update.callback_query.edit_message_caption(caption=text, reply_markup=kb)
            else:
                await context.bot.send_message(update.effective_chat.id, text, reply_markup=kb)

        except Exception as e:
            logger.error(f"Ошибка в show_category_with_tag: {e}")
            await self._send_error_message(update, context)

    # Обычный показ категории (без тега)
    async def show_category(self, update: Update, context: ContextTypes.DEFAULT_TYPE,
                            category_id: int, page: int = 1) -> None:
        try:
            context.user_data['last_category'] = category_id
            context.user_data['last_page'] = page

            offset = (page - 1) * config.ITEMS_PER_PAGE
            products = Product.get_by_category(category_id, config.ITEMS_PER_PAGE, offset)
            if not products:
                await self._send_empty_category_message(update, context, category_id)
                return

            total_products = Product.count_by_category(category_id)
            total_pages = (total_products + config.ITEMS_PER_PAGE - 1) // config.ITEMS_PER_PAGE

            category_name = products[0]['category_name']
            category_emoji = products[0]['category_emoji']
            message_text = f"{category_emoji} {category_name}\n\n"
            message_text += f"Найдено: {total_products}\nСтр. {page} из {total_pages}\n\n"
            for i, product in enumerate(products, 1):
                price_text = f"{product['price']:.0f} ₽"
                message_text += f"{i + offset}. {product['name']}\n"
                message_text += f"💰 {price_text}\n"
                if product['description']:
                    description = product['description'][:100] + ("…" if len(product['description']) > 100 else "")
                    message_text += f"📝 {description}\n"
                message_text += "\n"
            message_text += "👆 Выберите товар"

            keyboard = Keyboards.catalog_pagination(category_id, page, total_pages, products)
            if update.callback_query:
                await update.callback_query.edit_message_text(message_text, reply_markup=keyboard)
            else:
                await context.bot.send_message(update.effective_chat.id, message_text, reply_markup=keyboard)
        except Exception as e:
            logger.error(f"Ошибка в show_category: {e}")
            await self._send_error_message(update, context)

    # Карточка товара
    async def show_product(self, update: Update, context: ContextTypes.DEFAULT_TYPE, product_id: int) -> None:
        try:
            product = Product.get_by_id(product_id)
            if not product:
                await update.callback_query.edit_message_text("❌ Товар не найден", reply_markup=Keyboards.categories_selection())
                return

            if 'category_id' in product:
                context.user_data['last_category'] = product['category_id']

            message_text = f"{product['category_emoji']} {product['name']}\n\n"
            message_text += f"💰 Цена: {product['price']:.0f} ₽\n"
            message_text += f"📦 Категория: {product['category_name']}\n\n"
            if product['description']:
                message_text += f"📝 Описание:\n{product['description']}\n\n"

            keyboard = Keyboards.product_detail(product_id)

            if product.get('photo_url'):
                try:
                    await update.callback_query.delete_message()
                except Exception:
                    pass
                await context.bot.send_photo(update.effective_chat.id, product['photo_url'],
                                             caption=message_text, reply_markup=keyboard)
            else:
                await update.callback_query.edit_message_text(message_text, reply_markup=keyboard)
        except Exception as e:
            logger.error(f"Ошибка в show_product: {e}")
            await self._send_error_message(update, context)

    # Назад к списку
    async def back_to_list(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        category_id = context.user_data.get('last_category') or 1
        page = context.user_data.get('last_page') or 1
        try:
            offset = (page - 1) * config.ITEMS_PER_PAGE
            products = Product.get_by_category(category_id, config.ITEMS_PER_PAGE, offset)
            total = Product.count_by_category(category_id)
            total_pages = (total + config.ITEMS_PER_PAGE - 1) // config.ITEMS_PER_PAGE
            if not products:
                await self._send_empty_category_message(update, context, category_id)
                return

            category_name = products[0]['category_name']
            category_emoji = products[0]['category_emoji']
            text = f"{category_emoji} {category_name}\n\nНайдено: {total}\nСтр. {page} из {total_pages}\n\n"
            for i, p in enumerate(products, 1):
                text += f"{i + offset}. {p['name']}\n💰 {p['price']:.0f} ₽\n\n"

            kb = Keyboards.catalog_pagination(category_id, page, total_pages, products)
            await update.callback_query.message.reply_text(text, reply_markup=kb)
        except Exception as e:
            logger.error(f"Ошибка в back_to_list: {e}")
            await self._send_error_message(update, context)

    # Пустая категория
    async def _send_empty_category_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE,
                                           category_id: int) -> None:
        cats = Category.get_all_active()
        name = next((c['name'] for c in cats if c['id'] == category_id), "Категория")
        text = f"{MESSAGES['catalog_empty']}\n\nКатегория: {name}"
        kb = Keyboards.categories_selection()
        if update.callback_query:
            try:
                await update.callback_query.edit_message_text(text, reply_markup=kb)
            except Exception:
                await update.callback_query.message.reply_text(text, reply_markup=kb)
        else:
            await context.bot.send_message(update.effective_chat.id, text, reply_markup=kb)

    # Сообщение об ошибке
    async def _send_error_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        text = "❌ Ошибка каталога. Попробуйте еще раз."
        try:
            if update.callback_query:
                await update.callback_query.message.reply_text(text, reply_markup=Keyboards.categories_selection())
            else:
                await context.bot.send_message(update.effective_chat.id, text, reply_markup=Keyboards.categories_selection())
        except Exception:
            pass
