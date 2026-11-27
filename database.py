import aiosqlite
import os

DB_PATH = "shop_bot.db"

REGIONS_DATA = [
    ("Республика Ингушетия", 1.0), ("Республика Тыва", 1.0), ("Республика Алтай", 1.0),
    ("Еврейская автономная область", 1.05), ("Курганская область", 1.05),
    ("Республика Дагестан", 1.03), ("Республика Калмыкия", 1.03), ("Чеченская Республика", 1.03),
    ("Кабардино-Балкарская Республика", 1.06), ("Карачаево-Черкесская Республика", 1.06),
    ("Забайкальский край", 1.05), ("Республика Бурятия", 1.05),
    ("Псковская область", 1.08), ("Орловская область", 1.08), ("Тамбовская область", 1.08),
    ("Смоленская область", 1.08), ("Ульяновская область", 1.08), ("Пензенская область", 1.08),
    ("Кировская область", 1.08), ("Костромская область", 1.08), ("Брянская область", 1.08),
    ("Ивановская область", 1.08), ("Астраханская область", 1.08), ("Амурская область", 1.08),
    ("Республика Марий Эл", 1.08), ("Республика Мордовия", 1.08), ("Республика Адыгея", 1.08),
    ("Алтайский край", 1.08), ("Севастополь", 1.08), ("Чувашская Республика", 1.11),
    ("Республика Хакасия", 1.08), ("Оренбургская область", 1.14), ("Омская область", 1.14),
    ("Саратовская область", 1.14), ("Волгоградская область", 1.14), ("Вологодская область", 1.14),
    ("Владимирская область", 1.14), ("Липецкая область", 1.14), ("Рязанская область", 1.14),
    ("Тверская область", 1.14), ("Новгородская область", 1.14), ("Ставропольский край", 1.14),
    ("Приморский край", 1.14), ("Архангельская область", 1.14), ("Томская область", 1.16),
    ("Тульская область", 1.16), ("Ярославская область", 1.16), ("Воронежская область", 1.16),
    ("Хабаровский край", 1.16), ("Мурманская область", 1.16), ("Республика Карелия", 1.16),
    ("Удмуртская Республика", 1.16), ("Курская область", 1.16), ("Белгородская область", 1.19),
    ("Калининградская область", 1.19), ("Калужская область", 1.19), ("Кемеровская область", 1.19),
    ("Иркутская область", 1.19), ("Ростовская область", 1.19), ("Челябинская область", 1.19),
    ("Пермский край", 1.19), ("Камчатский край", 1.24), ("Магаданская область", 1.24),
    ("Республика Северная Осетия — Алания", 1.08), ("Самарская область", 1.24),
    ("Свердловская область", 1.24), ("Новосибирская область", 1.24), ("Нижегородская область", 1.24),
    ("Красноярский край", 1.27), ("Ленинградская область", 1.27), ("Сахалинская область", 1.3),
    ("Республика Башкортостан", 1.3), ("Республика Коми", 1.3), ("Краснодарский край", 1.3),
    ("Тюменская область", 1.35), ("Республика Саха (Якутия)", 1.32),
    ("Ханты-Мансийский автономный округ — Югра", 1.41), ("Ямало-Ненецкий автономный округ", 1.41),
    ("Ненецкий автономный округ", 1.35), ("Чукотский автономный округ", 1.27),
    ("Республика Татарстан", 1.35), ("Санкт-Петербург", 1.41), ("Московская область", 1.41),
    ("Москва", 1.46)
]

class Database:
    def __init__(self):
        self.db_path = DB_PATH

    async def init_db(self):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute('''CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, username TEXT, first_name TEXT, is_verified BOOLEAN DEFAULT FALSE, balance REAL DEFAULT 0.0)''')
            await db.execute('''CREATE TABLE IF NOT EXISTS cities (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE, price_factor REAL DEFAULT 1.0)''')
            count = await db.execute("SELECT COUNT(*) FROM cities")
            row = await count.fetchone()
            if row[0] == 0:
                print("🌍 Загрузка базы регионов...")
                for name, factor in REGIONS_DATA:
                    await db.execute("INSERT INTO cities (name, price_factor) VALUES (?, ?)", (name, factor))
                print(f"✅ Загружено {len(REGIONS_DATA)} регионов.")
            await db.commit()

    async def add_user(self, user_id: int, username: str, first_name: str):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("INSERT OR IGNORE INTO users (user_id, username, first_name, balance) VALUES (?, ?, ?, 0.0)", (user_id, username, first_name))
            await db.commit()

    async def is_verified(self, user_id: int) -> bool:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT is_verified FROM users WHERE user_id = ?", (user_id,))
            row = await cursor.fetchone()
            return row[0] == 1 if row else False

    async def set_verified(self, user_id: int):
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("UPDATE users SET is_verified = TRUE WHERE user_id = ?", (user_id,))
            await db.commit()

    async def get_user_balance(self, user_id: int) -> float:
        async with aiosqlite.connect(self.db_path) as db:
            cursor = await db.execute("SELECT balance FROM users WHERE user_id = ?", (user_id,))
            row = await cursor.fetchone()
            return row[0] if row else 0.0

    async def find_city(self, city_name: str):
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM cities WHERE name LIKE ?", (f"%{city_name}%",))
            rows = await cursor.fetchall()
            if rows:
                return dict(rows[0])
            return None

db = Database()