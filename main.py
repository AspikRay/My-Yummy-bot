# main.py
import logging
from telegram import Update
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from telegram.error import BadRequest

from config import config, MESSAGES
from database_models import User, db_manager, Category, Product, BoardingRequest, Order
from keyboards import Keyboards
from catalog_handler import CatalogHandler
from cart_handler import CartHandler
from order_handler import OrderHandler
from delivery_handler import DeliveryHandler
from boarding_handler import BoardingHandler

# Логи
logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
    handlers=[logging.FileHandler("bot.log", encoding="utf-8"), logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

# Отдельный лог нажатий
import logging as _logging
clicks = _logging.getLogger("clicks")
clicks.setLevel(_logging.INFO)
_fh = _logging.FileHandler("clicks.log", encoding="utf-8")
_fmt = _logging.Formatter("%(asctime)s - %(levelname)s - %(message)s")
_fh.setFormatter(_fmt)
clicks.addHandler(_fh)

class Bot:
    def __init__(self):
        self.catalog = CatalogHandler()
        self.cart = CartHandler()
        self.order = OrderHandler()
        self.delivery = DeliveryHandler()
        self.boarding = BoardingHandler()
        self.admin_wait = {}  # uid -> {mode, ...}

    # Команды
    async def start(self, update: Update, context):
        u = update.effective_user
        User.get_or_create(telegram_id=u.id, username=u.username, first_name=u.first_name, last_name=u.last_name)
        await context.bot.send_message(update.effective_chat.id, MESSAGES["start"],
                                       reply_markup=Keyboards.categories_selection())

    async def admin(self, update: Update, context):
        uid = update.effective_user.id
        if uid in config.ADMIN_IDS:
            await update.message.reply_text("🛠 Админка:", reply_markup=Keyboards.admin_panel(uid))
        else:
            await update.message.reply_text("⛔ Доступ запрещён")

    # Безопасный вывод: пытаемся редактировать, затем caption, затем отправляем новое
    async def _safe_show(self, update: Update, context, text: str, reply_markup):
        q = update.callback_query
        chat_id = update.effective_chat.id
        if q:
            try:
                return await q.edit_message_text(text, reply_markup=reply_markup)
            except BadRequest:
                try:
                    return await q.edit_message_caption(caption=text, reply_markup=reply_markup)
                except BadRequest:
                    try:
                        await q.delete_message()
                    except Exception:
                        pass
                    return await context.bot.send_message(chat_id, text, reply_markup=reply_markup)
        else:
            return await context.bot.send_message(chat_id, text, reply_markup=reply_markup)

    # ===== Админ: ввод текстом =====
    async def handle_text(self, update: Update, context):
        uid = update.effective_user.id
        if uid not in self.admin_wait or uid not in config.ADMIN_IDS:
            return
        payload = self.admin_wait[uid]
        mode = payload.get('mode')

        # Настройки доставки
        if mode == 'set_delivery':
            field = payload['field']
            txt = update.message.text.strip().replace(",", ".")
            try:
                val = float(txt)
            except ValueError:
                await update.message.reply_text("❗ Нужна цифра, попробуйте ещё раз /admin")
                return
            if field == 'cost':
                config.DELIVERY_COST = max(0.0, val)
            else:
                config.FREE_DELIVERY_FROM = max(0.0, val)
            self.admin_wait.pop(uid, None)
            await update.message.reply_text(
                f"Готово. Стоимость: {config.DELIVERY_COST:.0f} ₽, бесплатно от {config.FREE_DELIVERY_FROM:.0f} ₽",
                reply_markup=Keyboards.admin_panel(uid)
            )
            return

        # Редактирование полей товара
        if mode == 'edit_product_field':
            product_id = payload['product_id']
            field = payload['field']
            text = update.message.text.strip()
            if field == 'price':
                try:
                    text = float(text.replace(",", "."))
                except ValueError:
                    await update.message.reply_text("❗ Цена должна быть числом. Попробуйте снова.")
                    return
            if field == 'tag':
                allowed = ("chew", "train", "")
                if text not in allowed:
                    await update.message.reply_text("Тег: 'chew' (долгоиграющие), 'train' (для дрессировки) или пусто.")
                    return
                text = text or None
            Product.update_field(product_id, field, text)
            self.admin_wait.pop(uid, None)
            await update.message.reply_text("✅ Обновлено.", reply_markup=Keyboards.admin_panel(uid))
            return

        # Добавление товара
        if mode == 'add_product':
            step = payload['step']
            cat_id = payload['cat_id']
            draft = payload.setdefault('draft', {})
            ans = update.message.text.strip()
            if step == 'name':
                draft['name'] = ans
                payload['step'] = 'price'
                await update.message.reply_text("Введите цену (число):")
                return
            if step == 'price':
                try:
                    draft['price'] = float(ans.replace(",", "."))
                except ValueError:
                    await update.message.reply_text("❗ Цена должна быть числом. Введите снова:")
                    return
                payload['step'] = 'desc'
                await update.message.reply_text("Введите описание (можно кратко):")
                return
            if step == 'desc':
                draft['description'] = ans
                payload['step'] = 'photo'
                await update.message.reply_text("Отправьте фото товара или напишите «пропустить».")
                return
            if step == 'photo' and ans.lower() in ("пропустить", "skip"):
                pid = Product.create(cat_id, draft['name'], draft['price'], draft.get('description', ""), None, payload.get('tag'))
                self.admin_wait.pop(uid, None)
                await update.message.reply_text(f"✅ Товар добавлен (ID {pid}).", reply_markup=Keyboards.admin_panel(uid))
                return

        # Категории
        if mode == 'add_category':
            name = update.message.text.strip()
            cat_id = Category.create(name)
            self.admin_wait.pop(uid, None)
            await update.message.reply_text(f"✅ Категория добавлена (ID {cat_id}).", reply_markup=Keyboards.admin_panel(uid))
            return

        if mode == 'edit_category_name':
            cat_id = payload['cat_id']
            name = update.message.text.strip()
            Category.update_field(cat_id, 'name', name)
            self.admin_wait.pop(uid, None)
            await update.message.reply_text("✅ Название категории обновлено.", reply_markup=Keyboards.admin_panel(uid))
            return

    # ===== Админ: ввод фото =====
    async def handle_photo(self, update: Update, context):
        uid = update.effective_user.id
        if uid not in self.admin_wait or uid not in config.ADMIN_IDS:
            return
        payload = self.admin_wait[uid]
        mode = payload.get('mode')

        if mode == 'edit_product_photo':
            product_id = payload['product_id']
            file_id = update.message.photo[-1].file_id
            Product.update_field(product_id, 'photo_url', file_id)
            self.admin_wait.pop(uid, None)
            await update.message.reply_text("🖼 Фото обновлено.", reply_markup=Keyboards.admin_panel(uid))
            return

        if mode == 'add_product' and payload.get('step') == 'photo':
            draft = payload.setdefault('draft', {})
            draft['photo_url'] = update.message.photo[-1].file_id
            pid = Product.create(payload['cat_id'], draft['name'], draft['price'], draft.get('description', ""), draft['photo_url'], payload.get('tag'))
            self.admin_wait.pop(uid, None)
            await update.message.reply_text(f"✅ Товар добавлен (ID {pid}).", reply_markup=Keyboards.admin_panel(uid))
            return

    # ===== Роутер =====
    async def callback(self, update: Update, context):
        q = update.callback_query
        await q.answer()
        data = q.data
        clicks.info("user=%s username=%s chat=%s data=%s", q.from_user.id, q.from_user.username, update.effective_chat.id, data)

        # Главное меню
        if data == "main_menu":
            await self._safe_show(update, context, "🛍️ Выберите категорию товаров:", Keyboards.categories_selection())
            return

        # Каталог и подменю «Вкусняшки»
        if data.startswith("category_"):
            cid = int(data.split("_")[1])
            if cid == 1:
                await self.catalog.show_treats_menu(update, context, category_id=1)
            else:
                await self.catalog.show_category(update, context, cid)
        elif data == "treats_menu":
            await self.catalog.show_treats_menu(update, context, category_id=1)
        elif data == "treats_all":
            await self.catalog.show_category_with_tag(update, context, category_id=1, tag=None, page=1)
        elif data == "treats_tag_chew":
            await self.catalog.show_category_with_tag(update, context, category_id=1, tag="chew", page=1)
        elif data == "treats_tag_train":
            await self.catalog.show_category_with_tag(update, context, category_id=1, tag="train", page=1)
        elif data.startswith("product_"):
            await self.catalog.show_product(update, context, int(data.split("_")[1]))
        elif data.startswith("page_"):
            _, cid, page = data.split("_")
            await self.catalog.show_category(update, context, int(cid), int(page))
        elif data == "back_to_categories":
            await self._safe_show(update, context, "🛍️ Выберите категорию товаров:", Keyboards.categories_selection())
        elif data == "back_to_list":
            await self.catalog.back_to_list(update, context)

        # Корзина
        elif data == "show_cart":
            await self.cart.show_cart(update, context)
        elif data.startswith("add_to_cart_"):
            await self.cart.add_to_cart(update, context, int(data.rsplit("_", 1)[1]))
        elif data.startswith("remove_from_cart_"):
            await self.cart.remove_from_cart(update, context, int(data.rsplit("_", 1)[1]))
        elif data == "clear_cart":
            await self.cart.clear_cart(update, context)
        elif data == "confirm_clear_cart":
            await self.cart.confirm_clear_cart(update, context)
        elif data == "continue_shopping":
            await self._safe_show(update, context, "🛍️ Выберите категорию товаров:", Keyboards.categories_selection())

        # Передержка (пользовательское меню)
        elif data == "boarding_info":
            await self.boarding.show_boarding_info(update, context)

        # Оформление заказа (сценарий conversation в OrderHandler)
        elif data == "create_order":
            pass
        elif data == "cancel_order":
            await self._safe_show(update, context, "❎ Оформление заказа отменено.", Keyboards.categories_selection())

        # Доставка (информационные экраны)
        elif data == "delivery_info":
            await self.delivery.show_delivery_info(update, context)
        elif data == "delivery_zones":
            await self.delivery.show_delivery_zones(update, context)
        elif data == "delivery_time":
            await self.delivery.show_delivery_time(update, context)
        elif data == "delivery_cost":
            await self.delivery.show_delivery_cost(update, context)
        elif data == "pickup_info":
            await self.delivery.show_pickup_info(update, context)

        # Поддержка
        elif data == "contact_support":
            text = (f"📞 Связь с поддержкой\n\nТелефон: {config.PHONE_NUMBER}\n"
                    f"Время работы: {config.WORKING_HOURS}\nTelegram: {config.SUPPORT_USERNAME}")
            await self._safe_show(update, context, text, Keyboards.contact_support())

        # ===== АДМИН: статистика =====
        elif update.effective_user.id in config.ADMIN_IDS and data == "admin_stats":
            with db_manager.get_connection() as conn:
                cur = conn.cursor()
                cur.execute("SELECT COUNT(*) FROM users")
                users = cur.fetchone()[0]
                cur.execute("SELECT COUNT(*) FROM orders")
                orders = cur.fetchone()[0]
                cur.execute("SELECT COUNT(*) FROM boarding_requests")
                boarding_cnt = cur.fetchone()[0]
            await self._safe_show(
                update, context,
                f"📊 Статистика\n\nПользователей: {users}\nЗаказов: {orders}\nЗаявок на передержку: {boarding_cnt}",
                Keyboards.admin_panel(update.effective_user.id)
            )

        # ===== АДМИН: заявки на передержку (починено, безопасно) =====
        elif update.effective_user.id in config.ADMIN_IDS and data == "admin_boarding":
            with db_manager.get_connection() as conn:
                cur = conn.cursor()
                cur.execute("""
                    SELECT br.id, br.user_id, br.dog_name, br.dog_breed, br.dog_age,
                           br.start_date, br.end_date, br.special_requirements, br.created_at,
                           u.username
                    FROM boarding_requests br
                    LEFT JOIN users u ON u.telegram_id = br.user_id
                    ORDER BY br.id DESC
                    LIMIT 20
                """)
                rows = [dict(r) for r in cur.fetchall()]
            if not rows:
                await self._safe_show(update, context, "Заявок пока нет.", Keyboards.admin_panel(update.effective_user.id))
            else:
                context.user_data['admin_boarding_rows'] = rows
                context.user_data['admin_boarding_idx'] = 0
                await self._show_admin_boarding_card(update, context)

        elif update.effective_user.id in config.ADMIN_IDS and data in ("admin_b_prev", "admin_b_next"):
            rows = context.user_data.get('admin_boarding_rows', [])
            if not rows:
                await q.answer()
                return
            idx = context.user_data.get('admin_boarding_idx', 0)
            idx = (idx - 1) % len(rows) if data == "admin_b_prev" else (idx + 1) % len(rows)
            context.user_data['admin_boarding_idx'] = idx
            await self._show_admin_boarding_card(update, context)

        elif update.effective_user.id in config.ADMIN_IDS and data == "admin_b_contact":
            rows = context.user_data.get('admin_boarding_rows', [])
            idx = context.user_data.get('admin_boarding_idx', 0)
            if not rows:
                await q.answer()
                return
            r = rows[idx]
            username = r.get('username')
            text = (f"Связаться с заявителем:\n"
                    f"User ID: {r['user_id']}\n"
                    f"Username: @{username or '—'}\n\n"
                    f"Открыть диалог: https://t.me/{username}" if username else
                    f"Напишите пользователю по ID: {r['user_id']}")
            await self._safe_show(update, context, text, Keyboards.admin_boarding_contact(username, r['user_id']))

        elif update.effective_user.id in config.ADMIN_IDS and data == "admin_b_decline":
            rows = context.user_data.get('admin_boarding_rows', [])
            idx = context.user_data.get('admin_boarding_idx', 0)
            if not rows:
                await q.answer()
                return
            r = rows[idx]
            req_id = r['id']
            ok = BoardingRequest.delete(req_id)
            if ok:
                try:
                    await context.bot.send_message(
                        chat_id=r['user_id'],
                        text=(f"❌ Заявка на передержку №{req_id} отклонена и удалена.\n"
                              f"Если есть вопросы, пишите {config.SUPPORT_USERNAME}.")
                    )
                except Exception as e:
                    logger.warning(f"Не удалось уведомить пользователя {r['user_id']}: {e}")
                rows.pop(idx)
                if not rows:
                    await self._safe_show(update, context, "Заявок больше нет.", Keyboards.admin_panel(update.effective_user.id))
                else:
                    context.user_data['admin_boarding_rows'] = rows
                    context.user_data['admin_boarding_idx'] = idx % len(rows)
                    await self._show_admin_boarding_card(update, context)
            else:
                await q.answer("Не удалось удалить заявку", show_alert=True)

        # ===== АДМИН: заказы =====
        elif update.effective_user.id in config.ADMIN_IDS and data == "admin_orders":
            rows = self._load_admin_orders(limit=20)
            if not rows:
                await self._safe_show(update, context, "Заказов пока нет.", Keyboards.admin_panel(update.effective_user.id))
            else:
                context.user_data['admin_orders_rows'] = rows
                context.user_data['admin_orders_idx'] = 0
                await self._show_admin_order_card(update, context)

        elif update.effective_user.id in config.ADMIN_IDS and data in ("admin_o_prev", "admin_o_next"):
            rows = context.user_data.get('admin_orders_rows', [])
            if not rows:
                await q.answer()
                return
            idx = context.user_data.get('admin_orders_idx', 0)
            idx = (idx - 1) % len(rows) if data == "admin_o_prev" else (idx + 1) % len(rows)
            context.user_data['admin_orders_idx'] = idx
            await self._show_admin_order_card(update, context)

        elif update.effective_user.id in config.ADMIN_IDS and data == "admin_o_contact":
            rows = context.user_data.get('admin_orders_rows', [])
            idx = context.user_data.get('admin_orders_idx', 0)
            if not rows:
                await q.answer()
                return
            r = rows[idx]
            username = r.get('username')
            text = (f"Связаться с покупателем:\n"
                    f"User ID: {r['user_id']}\n"
                    f"Username: @{username or '—'}\n\n"
                    f"Открыть диалог: https://t.me/{username}" if username else
                    f"Напишите пользователю по ID: {r['user_id']}")
            await self._safe_show(update, context, text, Keyboards.admin_boarding_contact(username, r['user_id']))

        elif update.effective_user.id in config.ADMIN_IDS and data.startswith("admin_o_status_"):
            rows = context.user_data.get('admin_orders_rows', [])
            idx = context.user_data.get('admin_orders_idx', 0)
            if not rows:
                await q.answer()
                return
            r = rows[idx]
            new_status = data.split("_")[-1]  # new|confirmed|cancelled
            with db_manager.get_connection() as conn:
                cur = conn.cursor()
                cur.execute("UPDATE orders SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?", (new_status, r['id']))
                conn.commit()
            r['status'] = new_status
            rows[idx] = r
            context.user_data['admin_orders_rows'] = rows
            await self._show_admin_order_card(update, context)

        elif update.effective_user.id in config.ADMIN_IDS and data == "admin_o_delete":
            rows = context.user_data.get('admin_orders_rows', [])
            idx = context.user_data.get('admin_orders_idx', 0)
            if not rows:
                await q.answer()
                return
            r = rows[idx]
            context.user_data['confirm_delete_order_id'] = r['id']
            await self._safe_show(update, context,
                                  f"Удалить заказ №{r['id']}? Это действие необратимо.",
                                  Keyboards.KeyboardUtils.create_inline_keyboard([
                                      [{"text": "✅ Да, удалить", "callback_data": "admin_o_delete_confirm"}],
                                      [{"text": "❌ Отмена", "callback_data": "admin_orders"}]
                                  ]))

        elif update.effective_user.id in config.ADMIN_IDS and data == "admin_o_delete_confirm":
            order_id = context.user_data.pop('confirm_delete_order_id', None)
            if order_id is None:
                await self._safe_show(update, context, "Нечего удалять.", Keyboards.admin_panel(update.effective_user.id))
                return
            ok = Order.delete(order_id)
            if not ok:
                await self._safe_show(update, context, "❌ Не удалось удалить заказ.", Keyboards.admin_panel(update.effective_user.id))
                return
            rows = context.user_data.get('admin_orders_rows', [])
            rows = [r for r in rows if r['id'] != order_id]
            context.user_data['admin_orders_rows'] = rows
            if not rows:
                await self._safe_show(update, context, "Заказ удалён. Других заказов нет.", Keyboards.admin_panel(update.effective_user.id))
            else:
                context.user_data['admin_orders_idx'] = 0
                await self._show_admin_order_card(update, context)

        # ===== АДМИН: категории =====
        elif update.effective_user.id in config.ADMIN_IDS and data == "admin_categories":
            cats = Category.list_all()
            rows = [[{"text": f"{'🟢' if c['is_active'] else '🔴'} {c['id']}: {c['name']}",
                      "callback_data": f"admin_cat_{c['id']}"}] for c in cats]
            rows += [[{"text": "➕ Добавить категорию", "callback_data": "admin_cat_add"}],
                     [{"text": "🔙 Назад", "callback_data": "admin_stats"}]]
            await self._safe_show(update, context, "🗂 Категории:", Keyboards.KeyboardUtils.create_inline_keyboard(rows))

        elif update.effective_user.id in config.ADMIN_IDS and data.startswith("admin_cat_") and data != "admin_cat_add":
            cat_id = int(data.split("_")[-1])
            rows = [
                [{"text": "✏️ Переименовать", "callback_data": f"admin_cat_rename_{cat_id}"}],
                [{"text": "🗑 Удалить", "callback_data": f"admin_cat_delete_{cat_id}"}],
                [{"text": "📦 Товары этой категории", "callback_data": f"admin_products_cat_{cat_id}"}],
                [{"text": "🔙 Назад", "callback_data": "admin_categories"}]
            ]
            await self._safe_show(update, context, f"Категория #{cat_id}", Keyboards.KeyboardUtils.create_inline_keyboard(rows))

        elif update.effective_user.id in config.ADMIN_IDS and data == "admin_cat_add":
            self.admin_wait[uid := update.effective_user.id] = {'mode': 'add_category'}
            await self._safe_show(update, context, "Введите название новой категории:", Keyboards.admin_panel(uid))

        elif update.effective_user.id in config.ADMIN_IDS and data.startswith("admin_cat_rename_"):
            cat_id = int(data.split("_")[-1])
            self.admin_wait[uid := update.effective_user.id] = {'mode': 'edit_category_name', 'cat_id': cat_id}
            await self._safe_show(update, context, "Введите новое название категории:", Keyboards.admin_panel(uid))

        elif update.effective_user.id in config.ADMIN_IDS and data.startswith("admin_cat_delete_"):
            cat_id = int(data.split("_")[-1])
            Category.delete(cat_id)
            await self._safe_show(update, context, "✅ Категория удалена (вместе с её товарами).", Keyboards.admin_panel(update.effective_user.id))

        # ===== АДМИН: товары =====
        elif update.effective_user.id in config.ADMIN_IDS and data == "admin_products":
            cats = Category.list_all()
            rows = [[{"text": f"{c['id']}: {c['name']}", "callback_data": f"admin_products_cat_{c['id']}"}] for c in cats]
            rows.append([{"text": "🔙 Назад", "callback_data": "admin_stats"}])
            await self._safe_show(update, context, "Выберите категорию:", Keyboards.KeyboardUtils.create_inline_keyboard(rows))

        elif update.effective_user.id in config.ADMIN_IDS and data.startswith("admin_products_cat_"):
            cat_id = int(data.split("_")[-1])
            if cat_id == 1:
                await self._safe_show(update, context, "🦴 Вкусняшки (админ)\nВыберите раздел:",
                                      Keyboards.admin_treats_submenu(cat_id=cat_id))
            else:
                await self._show_admin_products_list(update, context, cat_id, tag=None)

        elif update.effective_user.id in config.ADMIN_IDS and data.startswith("admin_treats_all_"):
            cat_id = int(data.split("_")[-1])
            await self._show_admin_products_list(update, context, cat_id, tag=None)

        elif update.effective_user.id in config.ADMIN_IDS and data.startswith("admin_treats_tag_chew_"):
            cat_id = int(data.split("_")[-1])
            await self._show_admin_products_list(update, context, cat_id, tag="chew")

        elif update.effective_user.id in config.ADMIN_IDS and data.startswith("admin_treats_tag_train_"):
            cat_id = int(data.split("_")[-1])
            await self._show_admin_products_list(update, context, cat_id, tag="train")

        elif update.effective_user.id in config.ADMIN_IDS and data.startswith("admin_add_product_in_cat_tag_"):
            parts = data.split("_")
            cat_id = int(parts[-2])
            tag = parts[-1]
            self.admin_wait[uid := update.effective_user.id] = {'mode': 'add_product', 'cat_id': cat_id, 'step': 'name', 'tag': tag}
            await self._safe_show(update, context, "Введите название товара:", Keyboards.admin_panel(uid))

        elif update.effective_user.id in config.ADMIN_IDS and data.startswith("admin_add_product_in_cat_"):
            cat_id = int(data.split("_")[-1])
            self.admin_wait[uid := update.effective_user.id] = {'mode': 'add_product', 'cat_id': cat_id, 'step': 'name'}
            await self._safe_show(update, context, "Введите название товара:", Keyboards.admin_panel(uid))

        elif update.effective_user.id in config.ADMIN_IDS and data.startswith("admin_prod_") and not any(x in data for x in ["add_", "edit_", "photo_", "delete_", "toggle_"]):
            prod_id = int(data.split("_")[-1])
            rows = [
                [{"text": "✏️ Имя", "callback_data": f"admin_prod_edit_name_{prod_id}"},
                 {"text": "💰 Цена", "callback_data": f"admin_prod_edit_price_{prod_id}"}],
                [{"text": "📝 Описание", "callback_data": f"admin_prod_edit_description_{prod_id}"},
                 {"text": "🖼 Фото", "callback_data": f"admin_prod_photo_{prod_id}"}],
                [{"text": "🏷 Тег", "callback_data": f"admin_prod_edit_tag_{prod_id}"},
                 {"text": "🔁 Вкл/Выкл", "callback_data": f"admin_prod_toggle_{prod_id}"}],
                [{"text": "🗑 Удалить", "callback_data": f"admin_prod_delete_{prod_id}"}],
                [{"text": "🔙 Назад", "callback_data": "admin_products"}]
            ]
            await self._safe_show(update, context, f"Товар #{prod_id}: выберите действие", Keyboards.KeyboardUtils.create_inline_keyboard(rows))

        elif update.effective_user.id in config.ADMIN_IDS and data.startswith("admin_prod_edit_"):
            suffix = data[len("admin_prod_edit_"):]
            try:
                field, prod_id_str = suffix.rsplit("_", 1)
                prod_id = int(prod_id_str)
            except ValueError:
                await q.answer("Некорректный формат команды", show_alert=True)
                return
            self.admin_wait[uid := update.effective_user.id] = {'mode': 'edit_product_field', 'product_id': prod_id, 'field': field}
            prompt = "Введите новое значение поля «{}»:".format("Цена" if field == "price" else ("Тег (chew/train/пусто)" if field == "tag" else field))
            await self._safe_show(update, context, prompt, Keyboards.admin_panel(uid))

        elif update.effective_user.id in config.ADMIN_IDS and data.startswith("admin_prod_photo_"):
            prod_id = int(data.split("_")[-1])
            self.admin_wait[uid := update.effective_user.id] = {'mode': 'edit_product_photo', 'product_id': prod_id}
            await self._safe_show(update, context, "Отправьте новое фото товара:", Keyboards.admin_panel(uid))

        elif update.effective_user.id in config.ADMIN_IDS and data.startswith("admin_prod_toggle_"):
            Product.toggle_active(int(data.split("_")[-1]))
            await self._safe_show(update, context, "✅ Статус товара переключён.", Keyboards.admin_panel(update.effective_user.id))

        elif update.effective_user.id in config.ADMIN_IDS and data.startswith("admin_prod_delete_"):
            Product.delete(int(data.split("_")[-1]))
            await self._safe_show(update, context, "🗑 Товар удалён.", Keyboards.admin_panel(update.effective_user.id))

        elif update.effective_user.id in config.ADMIN_IDS and data == "admin_users":
            await self._safe_show(update, context, "Раздел пользователей в разработке.", Keyboards.admin_panel(update.effective_user.id))
        else:
            await q.answer("Команда в разработке", show_alert=False)

    # ===== Вспомогательные экраны =====
    async def _show_admin_boarding_card(self, update: Update, context):
        rows = context.user_data.get('admin_boarding_rows', [])
        idx = context.user_data.get('admin_boarding_idx', 0)
        if not rows:
            await self._safe_show(update, context, "Заявок пока нет.", Keyboards.admin_panel(update.effective_user.id))
            return

        r = rows[idx]
        card = (
            f"🏠 Заявка №{r['id']} • {r.get('created_at','')}\n"
            f"👤 Пользователь: @{r.get('username') or '—'} (id {r['user_id']})\n"
            f"🐶 Питомец: {r.get('dog_name') or '—'} / {r.get('dog_breed') or '—'} / {r.get('dog_age') or '—'}\n"
            f"📅 Период: {r.get('start_date') or '—'} — {r.get('end_date') or '—'}\n"
            f"📝 Требования: {r.get('special_requirements') or '—'}"
        )
        # Безопасная перерисовка
        try:
            await update.callback_query.edit_message_text(card, reply_markup=Keyboards.admin_boarding_card())
        except BadRequest:
            try:
                await update.callback_query.edit_message_caption(caption=card, reply_markup=Keyboards.admin_boarding_card())
            except BadRequest:
                try:
                    await update.callback_query.delete_message()
                except Exception:
                    pass
                await context.bot.send_message(update.effective_chat.id, card, reply_markup=Keyboards.admin_boarding_card())

    async def _show_admin_order_card(self, update: Update, context):
        rows = context.user_data.get('admin_orders_rows', [])
        idx = context.user_data.get('admin_orders_idx', 0)
        if not rows:
            await self._safe_show(update, context, "Заказов пока нет.", Keyboards.admin_panel(update.effective_user.id))
            return
        r = rows[idx]
        order_id = r['id']
        with db_manager.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("""SELECT oi.product_id, oi.quantity, oi.price, p.name
                           FROM order_items oi
                           JOIN products p ON p.id = oi.product_id
                           WHERE oi.order_id = ?""", (order_id,))
            items = [dict(x) for x in cur.fetchall()]
        total_items = int(r['total_amount'])
        delivery_cost = int(r['delivery_cost'] or 0)
        grand = total_items + delivery_cost
        method = "Самовывоз"
        notes = r.get('notes') or ""
        if "ozon" in notes:
            method = "ПВЗ OZON"
        elif "yandex" in notes:
            method = "ПВЗ Яндекс"
        lines = [
            f"🧾 Заказ №{order_id} • {r['status']}",
            f"👤 Пользователь: @{r.get('username') or '—'} (id {r['user_id']})",
            f"📅 Создан: {r['created_at']}",
            f"👥 Получатель: {r.get('customer_name') or '—'}",
            f"📞 Телефон: {r.get('customer_phone') or '—'}",
            f"🚚 Способ: {method}",
            f"📍 Адрес/ПВЗ: {r.get('customer_address') or '—'}",
            f"📝 Примечание: {notes or '—'}",
            "",
            "Состав:"
        ]
        for it in items:
            lines.append(f"• {it['name']} — {int(it['price'])} ₽ × {it['quantity']} = {int(it['price']) * it['quantity']} ₽")
        lines += ["", f"💳 Товары: {total_items} ₽", f"🚚 Доставка: {delivery_cost} ₽", f"Итого: {grand} ₽"]
        text = "\n".join(lines)
        kb_rows = [
            [{"text": "◀️", "callback_data": "admin_o_prev"},
             {"text": "▶️", "callback_data": "admin_o_next"}],
            [{"text": "📨 Связаться", "callback_data": "admin_o_contact"}],
            [{"text": "🟡 New", "callback_data": "admin_o_status_new"},
             {"text": "🟢 Confirmed", "callback_data": "admin_o_status_confirmed"},
             {"text": "🔴 Cancelled", "callback_data": "admin_o_status_cancelled"}],
            [{"text": "🗑 Удалить", "callback_data": "admin_o_delete"}],
            [{"text": "🔙 Назад", "callback_data": "admin_stats"}]
        ]
        await self._safe_show(update, context, text, Keyboards.KeyboardUtils.create_inline_keyboard(kb_rows))

    def _load_admin_orders(self, limit: int = 20):
        with db_manager.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("""SELECT o.id, o.user_id, o.total_amount, o.delivery_cost, o.status,
                                  o.customer_name, o.customer_phone, o.customer_address, o.notes, o.created_at,
                                  u.username
                           FROM orders o
                           LEFT JOIN users u ON u.telegram_id = o.user_id
                           ORDER BY o.id DESC LIMIT ?""", (limit,))
            return [dict(r) for r in cur.fetchall()]

    async def _show_admin_products_list(self, update: Update, context, cat_id: int, tag: str | None):
        prods = Product.list_by_category_admin(cat_id)
        if tag:
            prods = [p for p in prods if (p.get('tag') == tag)]
        title = "Все" if not tag else ("Долгоиграющие" if tag == "chew" else "Для дрессировки")
        rows = []
        for p in prods:
            line = f"{'🟢' if p['is_active'] else '🔴'} {p['id']}: {p['name']} • {int(p['price'])}₽ • {p.get('tag') or '—'}"
            rows.append([{"text": line, "callback_data": f"admin_prod_{p['id']}"}])
            rows.append([
                {"text": "✏ Имя", "callback_data": f"admin_prod_edit_name_{p['id']}"},
                {"text": "💰 Цена", "callback_data": f"admin_prod_edit_price_{p['id']}"},
                {"text": "🏷 Тег", "callback_data": f"admin_prod_edit_tag_{p['id']}"}
            ])
        # Добавить товар
        if tag in ("chew", "train"):
            rows.append([{"text": "➕ Добавить товар (сюда)", "callback_data": f"admin_add_product_in_cat_tag_{cat_id}_{tag}"}])
        else:
            rows.append([{"text": "➕ Добавить товар (сюда)", "callback_data": f"admin_add_product_in_cat_{cat_id}"}])
        # Навигация
        if cat_id == 1 and tag is not None:
            rows.append([{"text": "🔙 Подменю «Вкусняшки»", "callback_data": f"admin_products_cat_{cat_id}"}])
        rows.append([{"text": "🔙 Назад", "callback_data": "admin_products"}])

        await self._safe_show(update, context, f"Товары #{cat_id} • {title}:", Keyboards.KeyboardUtils.create_inline_keyboard(rows))

def main():
    app = Application.builder().token(config.BOT_TOKEN).build()
    bot = Bot()
    # Сценарии (ConversationHandler)
    app.add_handler(bot.order.get_conversation_handler())
    app.add_handler(bot.boarding.get_conversation_handler())
    # Роутер и команды
    app.add_handler(CallbackQueryHandler(bot.callback))
    app.add_handler(CommandHandler("start", bot.start))
    app.add_handler(CommandHandler("admin", bot.admin))
    # Админские вводы
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, bot.handle_text))
    app.add_handler(MessageHandler(filters.PHOTO, bot.handle_photo))
    logger.info("Бот запущен")
    app.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
