import telebot
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo

def menu_markup(app_url: str) -> InlineKeyboardMarkup:
    markup = InlineKeyboardMarkup()
    button = InlineKeyboardButton(text="🌸 Открыть ManiMagic", web_app=WebAppInfo(url=app_url))
    markup.add(button)
    return markup

def portfolio_markup() -> InlineKeyboardMarkup:
    # Simple back button, could be extended
    markup = InlineKeyboardMarkup()
    btn = InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_menu")
    markup.add(btn)
    return markup

def loyalty_markup() -> InlineKeyboardMarkup:
    markup = InlineKeyboardMarkup()
    btn = InlineKeyboardButton(text="🔙 Назад", callback_data="back_to_menu")
    markup.add(btn)
    return markup
