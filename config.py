import os
from dotenv import load_dotenv

# Загружаем переменные окружения из файла .env
load_dotenv()

# 🔑 ОСНОВНЫЕ НАСТРОЙКИ
BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID_STR = os.getenv("ADMIN_ID")
if ADMIN_ID_STR:
    ADMIN_ID = int(ADMIN_ID_STR)
else:
    ADMIN_ID = 0

# 💰 ПЛАТЁЖНЫЕ РЕКВИЗИТЫ
WALLET_USDT = os.getenv("WALLET_USDT", "")
WALLET_BTC = os.getenv("WALLET_BTC", "")
CARD_NUM = os.getenv("CARD_NUM", "")

# 💱 КУРСЫ ВАЛЮТ
USDT_RATE = float(os.getenv("USDT_RATE", "82"))
BTC_RATE = float(os.getenv("BTC_RATE", "5050101"))

# 💳 КОМИССИЯ КАРТЫ
CARD_COMMISSION = float(os.getenv("CARD_COMMISSION", "15"))

# 🔗 ССЫЛКИ
SUPPORT_URL = os.getenv("SUPPORT_URL", "https://t.me/supspr1")
REVIEWS_BOT_URL = os.getenv("REVIEWS_BOT_URL", "https://t.me/username_бота_с_отзывами")

# Простая проверка, чтобы бот не запустился без токена
if not BOT_TOKEN:
    raise ValueError("❌ Ошибка: Не найден BOT_TOKEN в файле .env. Проверь настройки!")