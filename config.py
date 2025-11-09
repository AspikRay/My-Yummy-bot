# config.py
"""
Конфигурационный файл для Telegram-бота магазина товаров для собак
"""
import os
from dataclasses import dataclass, field
from typing import Optional, List

@dataclass
class BotConfig:
    """Конфигурация бота"""
    
    # Токен бота (получить у @BotFather)
    BOT_TOKEN: str = os.getenv('BOT_TOKEN', 'ВАШ-ТОКЕН')
    
    # Настройки базы данных
    DATABASE_PATH: str = 'dog_store_bot.db'
    
    # Настройки пагинации
    ITEMS_PER_PAGE: int = 5
    
    # Настройки администратора (используем default_factory для изменяемых типов)
    ADMIN_IDS: List[int] = field(default_factory=lambda: [])
    
    # Настройки доставки
    DELIVERY_COST: float = 300.0
    FREE_DELIVERY_FROM: float = 2000.0
    
    # Настройки оплаты (для интеграции с платежными системами)
    PAYMENT_PROVIDER_TOKEN: Optional[str] = None
    
    # Валюта
    CURRENCY: str = 'RUB'
    
    # Контакты
    SUPPORT_USERNAME: str = '@coubredfire'
    PHONE_NUMBER: str = '+79018003399'
    
    # Рабочие часы
    WORKING_HOURS: str = 'Пн-Пт: 9:00-18:00, Сб-Вс: 10:00-16:00'
    
    def __post_init__(self):
        """Инициализация после создания объекта"""
        # Получаем PAYMENT_PROVIDER_TOKEN из переменных окружения
        if not self.PAYMENT_PROVIDER_TOKEN:
            self.PAYMENT_PROVIDER_TOKEN = os.getenv('PAYMENT_PROVIDER_TOKEN')

# Создаем экземпляр конфигурации
config = BotConfig()

# Проверяем наличие токена
if config.BOT_TOKEN == 'YOUR_BOT_TOKEN_HERE':
    print("⚠️  ВНИМАНИЕ: Не указан токен бота!")
    print("1. Получите токен у @BotFather в Telegram")
    print("2. Установите переменную окружения BOT_TOKEN")
    print("3. Или измените значение в config.py")
    print("")
    # Не останавливаем выполнение, чтобы дать пользователю возможность ввести токен
    new_token = input("Введите токен бота прямо сейчас (или нажмите Enter для выхода): ").strip()
    if new_token:
        config.BOT_TOKEN = new_token
        print("✅ Токен установлен!")
    else:
        raise ValueError(
            "Не указан токен бота! Установите переменную окружения BOT_TOKEN "
            "или измените значение в config.py"
        )

# Сообщения бота
MESSAGES = {
    'start': """🐾 Привет! Это My Yummy — вкусности, игрушки и забота для питомцев.

Здесь вы найдете:
🦴 Вкусняшки для ваших питомцев
🎾 Игрушки для активных игр
🏠 Услуги передержки
🚚 Удобная доставка по городу

Выберите категорию из меню ниже:""",

    'help': """ℹ️ Помощь по использованию бота:

🦴 **Вкусняшки** - каталог лакомств для собак
🎾 **Игрушки** - развивающие и игровые игрушки
🛒 **Корзина** - ваши выбранные товары
🏠 **Передержка** - информация об услуге передержки
🚚 **Доставка** - условия и стоимость доставки
📞 **Поддержка** - связь с администратором

📍 Рабочие часы: {working_hours}
📱 Телефон: {phone}""".format(
        working_hours=config.WORKING_HOURS,
        phone=config.PHONE_NUMBER
    ),

    'catalog_empty': "📦 В данной категории пока нет товаров.",
    'cart_empty': "🛒 Ваша корзина пуста.",
    'item_added_to_cart': "✅ Товар добавлен в корзину!",
    'item_removed_from_cart': "🗑️ Товар удален из корзины.",
    
    'boarding_info': """🏠 **Передержка собак**

Мы предоставляем профессиональные услуги передержки для ваших питомцев:

🔸 Индивидуальный уход за каждым питомцем
🔸 Ежедневные прогулки и игры
🔸 Качественное питание
🔸 Постоянный контроль здоровья
🔸 Фото и видео отчеты для владельцев

💰 **Стоимость**: 800₽/день
⏰ **Минимальный срок**: от 2 дней

📝 Для оформления заявки свяжитесь с нами""",

    'delivery_info': """🚚 **Информация о доставке**

🔸 **По городу**: {delivery_cost}₽
🔸 **Бесплатная доставка**: при заказе от {free_from}₽
🔸 **Время доставки**: 1-3 дня
🔸 **Доставка работает**: Пн-Пт с 10:00 до 19:00

📦 **Самовывоз** также доступен по адресу:
ул. Примерная, д. 123

🚚 При оформлении заказа укажите удобное время доставки""".format(
        delivery_cost=int(config.DELIVERY_COST),
        free_from=int(config.FREE_DELIVERY_FROM)
    ),
}