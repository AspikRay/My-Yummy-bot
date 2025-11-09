# keyboards.py
from typing import List, Dict, Any, Optional
from telegram import InlineKeyboardMarkup, InlineKeyboardButton
from config import config

class KeyboardUtils:
    @staticmethod
    def create_inline_keyboard(rows: List[List[Dict[str, str]]]) -> InlineKeyboardMarkup:
        """
        Утилита: из массива словарей {"text","callback_data","url"} собрать InlineKeyboardMarkup.
        Если указан url, callback_data игнорируется по правилам Telegram.
        """
        kb_rows: List[List[InlineKeyboardButton]] = []
        for row in rows:
            one_row: List[InlineKeyboardButton] = []
            for b in row:
                one_row.append(
                    InlineKeyboardButton(
                        b["text"],
                        url=b.get("url"),
                        callback_data=None if "url" in b else b.get("callback_data"),
                    )
                )
            kb_rows.append(one_row)
        return InlineKeyboardMarkup(kb_rows)

class Keyboards:
    KeyboardUtils = KeyboardUtils

    # ---------- Клиентские клавиатуры ----------
    @staticmethod
    def categories_selection() -> InlineKeyboardMarkup:
        """
        Главное меню каталога для пользователя.
        Категории «Вкусняшки» (id=1) и «Игрушки» (id=2),
        корзина, передержка, поддержка и возврат в главное меню.
        """
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("🦴 Вкусняшки", callback_data="category_1"),
             InlineKeyboardButton("🎾 Игрушки", callback_data="category_2")],
            [InlineKeyboardButton("🛒 Корзина", callback_data="show_cart"),
             InlineKeyboardButton("🏠 Передержка", callback_data="boarding_info")],
            [InlineKeyboardButton("📞 Поддержка", callback_data="contact_support")],
            [InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")],
        ])

    @staticmethod
    def treats_submenu() -> InlineKeyboardMarkup:
        """
        Подменю «Вкусняшки» для пользователя: подкатегории по тегам.
        """
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("1. Долгоиграющие", callback_data="treats_tag_chew")],
            [InlineKeyboardButton("2. Для дрессировки", callback_data="treats_tag_train")],
            [InlineKeyboardButton("3. Все", callback_data="treats_all")],
            [InlineKeyboardButton("🔙 Назад", callback_data="back_to_categories")],
        ])

    @staticmethod
    def catalog_pagination(category_id: int, page: int, total_pages: int,
                           items: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
        """
        Список товаров с пагинацией, 2 товара в строке + навигация + «К категориям».
        """
        rows: List[List[InlineKeyboardButton]] = []
        # сами товары
        for i in range(0, len(items), 2):
            r: List[InlineKeyboardButton] = []
            for j in range(i, min(i + 2, len(items))):
                it = items[j]
                name = it['name'] if len(it['name']) <= 25 else it['name'][:25] + "…"
                r.append(InlineKeyboardButton(f"🛍️ {name}", callback_data=f"product_{it['id']}"))
            rows.append(r)
        # пагинация
        if total_pages > 1:
            nav: List[InlineKeyboardButton] = []
            if page > 1:
                nav.append(InlineKeyboardButton("◀️ Назад", callback_data=f"page_{category_id}_{page-1}"))
            nav.append(InlineKeyboardButton(f"{page}/{total_pages}", callback_data="noop"))
            if page < total_pages:
                nav.append(InlineKeyboardButton("Вперёд ▶️", callback_data=f"page_{category_id}_{page+1}"))
            rows.append(nav)
        # возврат
        rows.append([InlineKeyboardButton("🔙 К категориям", callback_data="back_to_categories")])
        return InlineKeyboardMarkup(rows)

    @staticmethod
    def product_detail(product_id: int) -> InlineKeyboardMarkup:
        """
        Кнопки карточки товара.
        """
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("🛒 Добавить в корзину", callback_data=f"add_to_cart_{product_id}")],
            [InlineKeyboardButton("🔙 Назад к списку", callback_data="back_to_list")],
        ])

    @staticmethod
    def cart_management(cart_items: List[Dict[str, Any]]) -> InlineKeyboardMarkup:
        """
        Управление корзиной: удаление позиций, оформить, очистить, продолжить.
        """
        rows: List[List[InlineKeyboardButton]] = []
        for it in cart_items:
            title = it['name'] if len(it['name']) <= 22 else it['name'][:22] + "…"
            rows.append([InlineKeyboardButton(f"🗑️ {title} ×{it['quantity']}",
                                              callback_data=f"remove_from_cart_{it['product_id']}")])
        rows.append([InlineKeyboardButton("🛒 Оформить заказ", callback_data="create_order")])
        rows.append([InlineKeyboardButton("🗑️ Очистить корзину", callback_data="clear_cart"),
                     InlineKeyboardButton("🛍️ Продолжить покупки", callback_data="back_to_categories")])
        rows.append([InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")])
        return InlineKeyboardMarkup(rows)

    @staticmethod
    def order_step_controls() -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup([[InlineKeyboardButton("❌ Отменить", callback_data="cancel_order")]])

    @staticmethod
    def order_confirmation() -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("✅ Подтвердить", callback_data="confirm_order"),
             InlineKeyboardButton("❌ Отменить", callback_data="cancel_order")],
            [InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")],
        ])

    @staticmethod
    def boarding_step_controls() -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup([[InlineKeyboardButton("❌ Отменить", callback_data="cancel_boarding")]])

    @staticmethod
    def contact_support() -> InlineKeyboardMarkup:
        """
        Экран поддержки без кнопки «Показать телефон».
        """
        rows: List[List[InlineKeyboardButton]] = []
        if config.SUPPORT_USERNAME and config.SUPPORT_USERNAME.startswith("@") and len(config.SUPPORT_USERNAME) > 1:
            rows.append([InlineKeyboardButton(f"💬 Написать {config.SUPPORT_USERNAME}",
                                              url=f"https://t.me/{config.SUPPORT_USERNAME[1:]}")])
        rows.append([InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")])
        return InlineKeyboardMarkup(rows)

    # ---------- Выбор способа доставки в оформлении заказа ----------
    @staticmethod
    def delivery_method_select() -> InlineKeyboardMarkup:
        """
        Шаг выбора способа доставки: ПВЗ OZON / ПВЗ Яндекс / Самовывоз.
        """
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("📦 ПВЗ OZON", callback_data="select_delivery_ozon")],
            [InlineKeyboardButton("📦 ПВЗ Яндекс", callback_data="select_delivery_yandex")],
            [InlineKeyboardButton("🏬 Самовывоз", callback_data="select_delivery_pickup")],
            [InlineKeyboardButton("❌ Отменить", callback_data="cancel_order")],
        ])

    @staticmethod
    def comment_or_skip() -> InlineKeyboardMarkup:
        """
        Кнопки после ввода ПВЗ/самовывоза: оставить комментарий или пропустить.
        """
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("⏭ Пропустить", callback_data="skip_comment")],
            [InlineKeyboardButton("❌ Отменить", callback_data="cancel_order")],
        ])

    # ---------- Админские клавиатуры ----------
    @staticmethod
    def admin_panel(user_id: int) -> Optional[InlineKeyboardMarkup]:
        """
        Главная админ‑панель; отображается только администраторам.
        """
        if user_id not in config.ADMIN_IDS:
            return None
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("📊 Статистика", callback_data="admin_stats")],
            [InlineKeyboardButton("🧾 Заявки на передержку", callback_data="admin_boarding")],
            [InlineKeyboardButton("📦 Товары", callback_data="admin_products"),
             InlineKeyboardButton("🗂 Категории", callback_data="admin_categories")],
            [InlineKeyboardButton("⚙️ Доставка", callback_data="admin_delivery_settings"),
             InlineKeyboardButton("📋 Заказы", callback_data="admin_orders")],
            [InlineKeyboardButton("👥 Пользователи", callback_data="admin_users")],
            [InlineKeyboardButton("🏠 Главное меню", callback_data="main_menu")],
        ])

    @staticmethod
    def admin_boarding_card() -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("◀️", callback_data="admin_b_prev"),
             InlineKeyboardButton("▶️", callback_data="admin_b_next")],
            [InlineKeyboardButton("📨 Связаться", callback_data="admin_b_contact"),
             InlineKeyboardButton("❌ Отклонить", callback_data="admin_b_decline")],
            [InlineKeyboardButton("🔙 Назад", callback_data="admin_boarding")],
        ])

    @staticmethod
    def admin_boarding_contact(username: Optional[str], user_id: int) -> InlineKeyboardMarkup:
        rows: List[List[InlineKeyboardButton]] = []
        if username:
            rows.append([InlineKeyboardButton(f"💬 Открыть @{username}", url=f"https://t.me/{username}")])
        rows.append([InlineKeyboardButton("🔙 Назад к заявке", callback_data="admin_boarding")])
        return InlineKeyboardMarkup(rows)

    @staticmethod
    def admin_treats_submenu(cat_id: int = 1) -> InlineKeyboardMarkup:
        """
        Админ‑подменю «Вкусняшек» с теми же подкатегориями, что у пользователя.
        """
        return InlineKeyboardMarkup([
            [InlineKeyboardButton("1. Долгоиграющие", callback_data=f"admin_treats_tag_chew_{cat_id}")],
            [InlineKeyboardButton("2. Для дрессировки", callback_data=f"admin_treats_tag_train_{cat_id}")],
            [InlineKeyboardButton("3. Все", callback_data=f"admin_treats_all_{cat_id}")],
            [InlineKeyboardButton("🔙 Назад", callback_data="admin_products")],
        ])
