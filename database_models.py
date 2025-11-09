# database_models.py
import sqlite3
import logging
from typing import List, Optional, Dict, Any
from config import config

logger = logging.getLogger(__name__)

class DatabaseManager:
    def __init__(self, db_path: str = None):
        self.db_path = db_path or config.DATABASE_PATH
        self.init_database()

    def get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def init_database(self):
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute("""
            CREATE TABLE IF NOT EXISTS users (
              id INTEGER PRIMARY KEY,
              telegram_id INTEGER UNIQUE NOT NULL,
              username TEXT,
              first_name TEXT,
              last_name TEXT,
              created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
              is_active BOOLEAN DEFAULT 1
            )""")
            c.execute("""
            CREATE TABLE IF NOT EXISTS categories (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              name TEXT NOT NULL,
              description TEXT,
              emoji TEXT DEFAULT '📦',
              is_active BOOLEAN DEFAULT 1
            )""")
            c.execute("""
            CREATE TABLE IF NOT EXISTS products (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              category_id INTEGER NOT NULL,
              name TEXT NOT NULL,
              description TEXT,
              price REAL NOT NULL,
              photo_url TEXT,
              tag TEXT,
              is_active BOOLEAN DEFAULT 1,
              created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
              FOREIGN KEY (category_id) REFERENCES categories (id)
            )""")
            c.execute("""
            CREATE TABLE IF NOT EXISTS cart_items (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              user_id INTEGER NOT NULL,
              product_id INTEGER NOT NULL,
              quantity INTEGER DEFAULT 1,
              added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
              FOREIGN KEY (user_id) REFERENCES users (telegram_id),
              FOREIGN KEY (product_id) REFERENCES products (id),
              UNIQUE(user_id, product_id)
            )""")
            c.execute("""
            CREATE TABLE IF NOT EXISTS orders (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              user_id INTEGER NOT NULL,
              total_amount REAL NOT NULL,
              delivery_cost REAL DEFAULT 0,
              status TEXT DEFAULT 'new',
              customer_name TEXT,
              customer_phone TEXT,
              customer_address TEXT,
              notes TEXT,
              created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
              updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
              FOREIGN KEY (user_id) REFERENCES users (telegram_id)
            )""")
            c.execute("""
            CREATE TABLE IF NOT EXISTS order_items (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              order_id INTEGER NOT NULL,
              product_id INTEGER NOT NULL,
              quantity INTEGER NOT NULL,
              price REAL NOT NULL,
              FOREIGN KEY (order_id) REFERENCES orders (id),
              FOREIGN KEY (product_id) REFERENCES products (id)
            )""")
            c.execute("""
            CREATE TABLE IF NOT EXISTS boarding_requests (
              id INTEGER PRIMARY KEY AUTOINCREMENT,
              user_id INTEGER NOT NULL,
              dog_name TEXT,
              dog_breed TEXT,
              dog_age TEXT,
              start_date TEXT,
              end_date TEXT,
              special_requirements TEXT,
              status TEXT DEFAULT 'new',
              created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
              FOREIGN KEY (user_id) REFERENCES users (telegram_id)
            )""")
            try:
                c.execute("CREATE INDEX IF NOT EXISTS idx_products_category_tag ON products(category_id, tag)")
            except Exception:
                pass
            conn.commit()
        self._populate_initial_data()
        logger.info("База данных успешно инициализирована")

    def _populate_initial_data(self):
        with self.get_connection() as conn:
            c = conn.cursor()
            c.execute("SELECT COUNT(*) FROM categories")
            if c.fetchone()[0] == 0:
                categories = [
                    ('Вкусняшки', 'Лакомства и угощения для собак', '🦴'),
                    ('Игрушки', 'Развивающие и игровые игрушки', '🎾')
                ]
                c.executemany("INSERT INTO categories (name, description, emoji) VALUES (?, ?, ?)", categories)
                treats = [
                    (1, 'Косточки из говядины', 'Натуральные сушеные косточки, богатые коллагеном', 450.0, None, 'chew'),
                    (1, 'Печенье с курицей', 'Хрустящее печенье с натуральной курицей', 280.0, None, 'train'),
                    (1, 'Лакомство с олениной', 'Деликатесное угощение', 520.0, None, None),
                ]
                toys = [
                    (2, 'Мячик для активных игр', 'Прочный резиновый мячик', 320.0, None, None),
                    (2, 'Канат для перетягивания', 'Хлопковый канат', 240.0, None, None),
                ]
                c.executemany("INSERT INTO products (category_id, name, description, price, photo_url, tag) VALUES (?, ?, ?, ?, ?, ?)", treats)
                c.executemany("INSERT INTO products (category_id, name, description, price, photo_url, tag) VALUES (?, ?, ?, ?, ?, ?)", toys)
                conn.commit()
        logger.info("Начальные данные добавлены")

db_manager = DatabaseManager()

class User:
    @staticmethod
    def get_or_create(telegram_id: int, username: str = None, first_name: str = None, last_name: str = None) -> int:
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            c.execute("SELECT id FROM users WHERE telegram_id = ?", (telegram_id,))
            row = c.fetchone()
            if row:
                return row['id']
            c.execute("INSERT INTO users (telegram_id, username, first_name, last_name) VALUES (?, ?, ?, ?)",
                      (telegram_id, username, first_name, last_name))
            conn.commit()
            return c.lastrowid

class Category:
    @staticmethod
    def get_all_active() -> List[Dict[str, Any]]:
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            c.execute("SELECT id, name, description, emoji FROM categories WHERE is_active = 1 ORDER BY id")
            return [dict(r) for r in c.fetchall()]

    @staticmethod
    def list_all() -> List[Dict[str, Any]]:
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            c.execute("SELECT id, name, is_active FROM categories ORDER BY id")
            return [dict(r) for r in c.fetchall()]

    @staticmethod
    def create(name: str, description: str = "", emoji: str = "📦") -> int:
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            c.execute("INSERT INTO categories (name, description, emoji, is_active) VALUES (?, ?, ?, 1)",
                      (name, description, emoji))
            conn.commit()
            return c.lastrowid

    @staticmethod
    def update_field(cat_id: int, field: str, value):
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            c.execute(f"UPDATE categories SET {field} = ? WHERE id = ?", (value, cat_id))
            conn.commit()
            return c.rowcount > 0

    @staticmethod
    def delete(cat_id: int):
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            c.execute("DELETE FROM products WHERE category_id = ?", (cat_id,))
            c.execute("DELETE FROM categories WHERE id = ?", (cat_id,))
            conn.commit()
            return True

class Product:
    @staticmethod
    def get_by_category(category_id: int, limit: int = None, offset: int = 0, tag: str = None) -> List[Dict[str, Any]]:
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            base = """SELECT p.id, p.name, p.description, p.price, p.photo_url, p.tag,
                             c.name as category_name, c.emoji as category_emoji
                      FROM products p
                      JOIN categories c ON p.category_id = c.id
                      WHERE p.category_id = ? AND p.is_active = 1"""
            params: List[Any] = [category_id]
            if tag:
                base += " AND p.tag = ?"
                params.append(tag)
            base += " ORDER BY p.id"
            if limit:
                base += " LIMIT ? OFFSET ?"
                params.extend([limit, offset])
            c.execute(base, params)
            return [dict(r) for r in c.fetchall()]

    @staticmethod
    def count_by_category(category_id: int, tag: str = None) -> int:
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            if tag:
                c.execute("SELECT COUNT(*) FROM products WHERE category_id = ? AND is_active = 1 AND tag = ?",
                          (category_id, tag))
            else:
                c.execute("SELECT COUNT(*) FROM products WHERE category_id = ? AND is_active = 1",
                          (category_id,))
            return c.fetchone()[0]

    @staticmethod
    def get_by_id(product_id: int) -> Optional[Dict[str, Any]]:
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            c.execute("""SELECT p.id, p.category_id, p.name, p.description, p.price, p.photo_url, p.tag,
                         c.name as category_name, c.emoji as category_emoji
                         FROM products p JOIN categories c ON p.category_id = c.id
                         WHERE p.id = ?""", (product_id,))
            row = c.fetchone()
            return dict(row) if row else None

    @staticmethod
    def list_by_category_admin(category_id: int) -> List[Dict[str, Any]]:
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            c.execute("SELECT id, name, price, is_active, tag FROM products WHERE category_id = ? ORDER BY id", (category_id,))
            return [dict(r) for r in c.fetchall()]

    @staticmethod
    def create(category_id: int, name: str, price: float, description: str = "", photo_url: str = None, tag: str = None) -> int:
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            c.execute("""INSERT INTO products (category_id, name, description, price, photo_url, tag, is_active)
                         VALUES (?, ?, ?, ?, ?, ?, 1)""",
                      (category_id, name, description, price, photo_url, tag))
            conn.commit()
            return c.lastrowid

    @staticmethod
    def update_field(product_id: int, field: str, value):
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            c.execute(f"UPDATE products SET {field} = ? WHERE id = ?", (value, product_id))
            conn.commit()
            return c.rowcount > 0

    @staticmethod
    def toggle_active(product_id: int):
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            c.execute("UPDATE products SET is_active = CASE is_active WHEN 1 THEN 0 ELSE 1 END WHERE id = ?", (product_id,))
            conn.commit()
            return True

    @staticmethod
    def delete(product_id: int):
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            c.execute("DELETE FROM products WHERE id = ?", (product_id,))
            conn.commit()
            return True

class Cart:
    @staticmethod
    def add_item(user_id: int, product_id: int, quantity: int = 1) -> bool:
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            try:
                c.execute("""
                INSERT OR REPLACE INTO cart_items (user_id, product_id, quantity)
                VALUES (?, ?, COALESCE((SELECT quantity FROM cart_items WHERE user_id=? AND product_id=?),0)+?)
                """, (user_id, product_id, user_id, product_id, quantity))
                conn.commit()
                return True
            except sqlite3.Error as e:
                logger.error(f"Ошибка добавления товара в корзину: {e}")
                return False

    @staticmethod
    def remove_item(user_id: int, product_id: int) -> bool:
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            try:
                c.execute("DELETE FROM cart_items WHERE user_id = ? AND product_id = ?", (user_id, product_id))
                conn.commit()
                return c.rowcount > 0
            except sqlite3.Error as e:
                logger.error(f"Ошибка удаления товара из корзины: {e}")
                return False

    @staticmethod
    def get_items(user_id: int) -> List[Dict[str, Any]]:
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            c.execute("""
            SELECT ci.product_id, ci.quantity, p.name, p.price, p.description, (ci.quantity*p.price) as total_price
            FROM cart_items ci JOIN products p ON ci.product_id = p.id
            WHERE ci.user_id = ? ORDER BY ci.added_at
            """, (user_id,))
            return [dict(r) for r in c.fetchall()]

    @staticmethod
    def clear(user_id: int) -> bool:
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            try:
                c.execute("DELETE FROM cart_items WHERE user_id = ?", (user_id,))
                conn.commit()
                return True
            except sqlite3.Error as e:
                logger.error(f"Ошибка очистки корзины: {e}")
                return False

    @staticmethod
    def get_total(user_id: int) -> float:
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            c.execute("""
            SELECT COALESCE(SUM(ci.quantity*p.price),0)
            FROM cart_items ci JOIN products p ON ci.product_id = p.id
            WHERE ci.user_id = ?""", (user_id,))
            return c.fetchone()[0]

class Order:
    @staticmethod
    def create(user_id: int, customer_data: Dict[str, str]) -> Optional[int]:
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            try:
                cart_items = Cart.get_items(user_id)
                if not cart_items:
                    return None
                total_amount = sum(i['total_price'] for i in cart_items)

                override = customer_data.get('delivery_cost_override')
                if override is not None:
                    try:
                        delivery_cost = float(override)
                    except Exception:
                        delivery_cost = 0.0
                else:
                    delivery_cost = config.DELIVERY_COST if total_amount < config.FREE_DELIVERY_FROM else 0.0

                c.execute("""INSERT INTO orders
                             (user_id,total_amount,delivery_cost,customer_name,customer_phone,customer_address,notes)
                             VALUES (?,?,?,?,?,?,?)""",
                          (user_id, total_amount, delivery_cost,
                           customer_data.get('name'), customer_data.get('phone'),
                           customer_data.get('address'), customer_data.get('notes')))
                order_id = c.lastrowid
                for i in cart_items:
                    c.execute("INSERT INTO order_items (order_id, product_id, quantity, price) VALUES (?,?,?,?)",
                              (order_id, i['product_id'], i['quantity'], i['price']))
                c.execute("DELETE FROM cart_items WHERE user_id = ?", (user_id,))
                conn.commit()
                return order_id
            except sqlite3.Error as e:
                logger.error(f"Ошибка создания заказа: {e}")
                conn.rollback()
                return None

    @staticmethod
    def delete(order_id: int) -> bool:
        with db_manager.get_connection() as conn:
            try:
                cur = conn.cursor()
                cur.execute("DELETE FROM order_items WHERE order_id = ?", (order_id,))
                cur.execute("DELETE FROM orders WHERE id = ?", (order_id,))
                conn.commit()
                return cur.rowcount > 0
            except Exception as e:
                logger.error(f"Ошибка удаления заказа {order_id}: {e}")
                conn.rollback()
                return False

    @staticmethod
    def exists(order_id: int) -> bool:
        with db_manager.get_connection() as conn:
            cur = conn.cursor()
            cur.execute("SELECT 1 FROM orders WHERE id = ? LIMIT 1", (order_id,))
            return cur.fetchone() is not None

class BoardingRequest:
    @staticmethod
    def create(user_id: int, request_data: Dict[str, str]) -> Optional[int]:
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            try:
                c.execute("""INSERT INTO boarding_requests
                             (user_id,dog_name,dog_breed,dog_age,start_date,end_date,special_requirements,status)
                             VALUES (?,?,?,?,?,?,?, 'new')""",
                          (user_id, request_data.get('dog_name'), request_data.get('dog_breed'),
                           request_data.get('dog_age'), request_data.get('start_date'),
                           request_data.get('end_date'), request_data.get('special_requirements')))
                conn.commit()
                return c.lastrowid
            except sqlite3.Error as e:
                logger.error(f"Ошибка создания заявки на передержку: {e}")
                return None

    @staticmethod
    def delete(request_id: int) -> bool:
        with db_manager.get_connection() as conn:
            c = conn.cursor()
            try:
                c.execute("DELETE FROM boarding_requests WHERE id = ?", (request_id,))
                conn.commit()
                return c.rowcount > 0
            except sqlite3.Error as e:
                logger.error(f"Ошибка удаления заявки {request_id}: {e}")
                return False
