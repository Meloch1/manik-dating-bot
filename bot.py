import sys
import os
import subprocess
import threading
import time
import re
import random
import logging
import html
import telebot
from telebot import types
from telebot.types import (
    ReplyKeyboardMarkup, KeyboardButton, ReplyKeyboardRemove,
    InlineKeyboardMarkup, InlineKeyboardButton
)

if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
if sys.stderr and hasattr(sys.stderr, 'reconfigure'):
    sys.stderr.reconfigure(encoding='utf-8')

from db import (
    init_db, create_or_update_profile, get_profile, count_profiles,
    populate_fake_profiles, clear_fake_profiles, search_candidates, record_like,
    get_mutual_matches, get_incoming_likes, reset_dislikes, set_vip_status, add_superlikes
)
from models import UserProfile

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

TOKEN = os.getenv('TELEGRAM_TOKEN', "8960729748:AAE0Kt5hmeC2CMWvnBPVjLXLG6PrKmEdZSY")
bot = telebot.TeleBot(TOKEN, parse_mode=None)

init_db()
clear_fake_profiles()
populate_fake_profiles(100)

# States enum for FSM
STATE_GENDER = "gender"
STATE_TARGET_GENDER = "target_gender"
STATE_NAME = "name"
STATE_AGE = "age"
STATE_LOCATION = "location"
STATE_BIO = "bio"
STATE_PHOTO = "photo"

user_fsm = {}      # chat_id -> {'step': ..., 'data': {...}}
user_browsing = {} # chat_id -> {'candidates': [...], 'index': int}

def get_main_keyboard():
    markup = ReplyKeyboardMarkup(resize_keyboard=True, row_width=2)
    markup.add(
        KeyboardButton("🚀 Смотреть анкеты"),
        KeyboardButton("👤 Моя анкета"),
        KeyboardButton("💌 Симпатии"),
        KeyboardButton("⭐ VIP & Звёзды")
    )
    return markup

def send_main_menu(chat_id, text="🔥 Выберите действие в меню:"):
    bot.send_message(chat_id, text, reply_markup=get_main_keyboard())

# Registration Keyboards
def get_gender_keyboard():
    markup = ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    markup.add(KeyboardButton("👨 Я парень"), KeyboardButton("👩 Я девушка"))
    return markup

def get_target_keyboard():
    markup = ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    markup.add(KeyboardButton("👩 Девушек"), KeyboardButton("👨 Парней"), KeyboardButton("👫 Всех"))
    return markup

def get_skip_bio_keyboard():
    markup = ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
    markup.add(KeyboardButton("➡️ Пропустить описание"))
    return markup

# --- COMMAND /start ---
@bot.message_handler(commands=['start'])
def handle_start(message):
    chat_id = str(message.chat.id)
    profile = get_profile(chat_id)
    user_fsm.pop(chat_id, None)
    
    if profile and profile.name and (profile.photo_file_id or profile.photo_url):
        bot.send_message(
            chat_id,
            f"👋 С возвращением, <b>{html.escape(profile.name)}</b>!\n\nГотов знакомиться с новыми людьми?",
            reply_markup=get_main_keyboard(),
            parse_mode="HTML"
        )
        show_my_profile(chat_id)
    else:
        start_registration_wizard(chat_id)

def start_registration_wizard(chat_id):
    user_fsm[chat_id] = {'step': STATE_GENDER, 'data': {}}
    bot.send_message(
        chat_id,
        "🔥 <b>Добро пожаловать в Дайвинчик World!</b>\n\n"
        "Здесь знакомятся тысячи интересных людей со всего мира!\n"
        "Давай за 1 минуту создадим твою анкету.\n\n"
        "<b>Шаг 1 из 6:</b> Укажи твой пол:",
        reply_markup=get_gender_keyboard(),
        parse_mode="HTML"
    )

# --- ALL MESSAGES & FSM HANDLER ---
@bot.message_handler(func=lambda msg: True, content_types=['text', 'photo'])
def handle_all_messages(message):
    chat_id = str(message.chat.id)
    text = message.text.strip() if message.text else ""

    # HIGH PRIORITY MAIN MENU COMMANDS
    MAIN_MENU_BUTTONS = ["🚀 Смотреть анкеты", "👤 Моя анкета", "💌 Симпатии", "⭐ VIP & Звёзды", "⚙️ Настройки"]
    
    if text in MAIN_MENU_BUTTONS:
        profile = get_profile(chat_id)
        if not profile or not profile.name or not (profile.photo_file_id or profile.photo_url):
            bot.send_message(chat_id, "⚠️ У вас ещё нет готовой анкеты. Давайте создадим ее прямо сейчас!")
            start_registration_wizard(chat_id)
            return

        user_fsm.pop(chat_id, None)

        if text == "🚀 Смотреть анкеты":
            start_browsing(chat_id)
        elif text == "👤 Моя анкета":
            show_my_profile(chat_id)
        elif text == "💌 Симпатии":
            show_matches_and_likes(chat_id)
        elif text == "⭐ VIP & Звёзды":
            show_vip_shop(chat_id)
        elif text == "⚙️ Настройки":
            show_settings(chat_id)
        return

    # Check if user is in FSM registration wizard
    if chat_id in user_fsm:
        step = user_fsm[chat_id]['step']
        data = user_fsm[chat_id]['data']

        # STEP 1: GENDER
        if step == STATE_GENDER:
            if "парень" in text.lower() or text == "👨 Я парень":
                data['gender'] = 'м'
            elif "девушка" in text.lower() or text == "👩 Я девушка":
                data['gender'] = 'ж'
            else:
                bot.send_message(chat_id, "Пожалуйста, выберите пол из кнопок снизу 👇", reply_markup=get_gender_keyboard())
                return
            
            user_fsm[chat_id]['step'] = STATE_TARGET_GENDER
            bot.send_message(chat_id, "🎯 <b>Шаг 2 из 6:</b> Кого ты хочешь искать?", reply_markup=get_target_keyboard(), parse_mode="HTML")
            return

        # STEP 2: TARGET GENDER
        elif step == STATE_TARGET_GENDER:
            if "девушек" in text.lower():
                data['target_gender'] = 'ж'
            elif "парней" in text.lower():
                data['target_gender'] = 'м'
            else:
                data['target_gender'] = 'все'
                
            user_fsm[chat_id]['step'] = STATE_NAME
            default_name = message.from_user.first_name or ""
            markup = ReplyKeyboardMarkup(resize_keyboard=True, one_time_keyboard=True)
            if default_name:
                markup.add(KeyboardButton(default_name))
            
            bot.send_message(
                chat_id,
                "✏️ <b>Шаг 3 из 6:</b> Как тебя зовут?",
                reply_markup=markup if default_name else ReplyKeyboardRemove(),
                parse_mode="HTML"
            )
            return

        # STEP 3: NAME
        elif step == STATE_NAME:
            if not text or len(text) > 30:
                bot.send_message(chat_id, "Пожалуйста, введите корректное имя (до 30 символов).")
                return
            data['name'] = text
            user_fsm[chat_id]['step'] = STATE_AGE
            bot.send_message(chat_id, "🎂 <b>Шаг 4 из 6:</b> Сколько тебе лет?", reply_markup=ReplyKeyboardRemove(), parse_mode="HTML")
            return

        # STEP 4: AGE
        elif step == STATE_AGE:
            try:
                age = int(text)
                if age < 16 or age > 99:
                    raise ValueError()
            except ValueError:
                bot.send_message(chat_id, "Пожалуйста, введите ваш реальный возраст числом (от 16 до 99).")
                return
            data['age'] = age
            user_fsm[chat_id]['step'] = STATE_LOCATION
            bot.send_message(
                chat_id,
                "📍 <b>Шаг 5 из 6:</b> Напиши название своего города (например: <i>Москва, Сочи, Минск</i>):",
                reply_markup=ReplyKeyboardRemove(),
                parse_mode="HTML"
            )
            return

        # STEP 5: LOCATION
        elif step == STATE_LOCATION:
            if not text:
                bot.send_message(chat_id, "Укажите ваш город:")
                return
            data['location'] = text
            user_fsm[chat_id]['step'] = STATE_BIO
            bot.send_message(
                chat_id,
                "📝 <b>Шаг 6 из 6:</b> Расскажи немного о себе (чем увлекаешься, кого ищешь):",
                reply_markup=get_skip_bio_keyboard(),
                parse_mode="HTML"
            )
            return

        # STEP 6: BIO
        elif step == STATE_BIO:
            if text == "➡️ Пропустить описание":
                data['bio'] = "Ищу интересных людей для общения!"
            else:
                data['bio'] = text
                
            user_fsm[chat_id]['step'] = STATE_PHOTO
            bot.send_message(
                chat_id,
                "📸 <b>Финал:</b> Отправь одно красивое фото профиля!\n\n"
                "⚠️ <i>Фото обязательно — без него анкету не увидят другие пользователи!</i>",
                reply_markup=ReplyKeyboardRemove(),
                parse_mode="HTML"
            )
            return

        # STEP 7: PHOTO
        elif step == STATE_PHOTO:
            if message.content_type != 'photo':
                bot.send_message(chat_id, "📸 Пожалуйста, пришлите именно фотографию профиля.")
                return
            
            photo = message.photo[-1]
            file_id = photo.file_id
            username = message.from_user.username
            
            profile = UserProfile(
                telegram_id=chat_id,
                username=username,
                name=data['name'],
                age=data['age'],
                gender=data['gender'],
                target_gender=data['target_gender'],
                location=data['location'],
                bio=data['bio'],
                photo_file_id=file_id,
                photo_url=None
            )
            create_or_update_profile(profile)
            user_fsm.pop(chat_id, None)
            
            bot.send_message(
                chat_id,
                "🎉 <b>Ура! Твоя анкета полностью готова!</b>\nТеперь можно искать пару или друзей.",
                reply_markup=get_main_keyboard(),
                parse_mode="HTML"
            )
            show_my_profile(chat_id)
            return

    # Fallback for unrecognized messages
    bot.send_message(
        chat_id,
        "Используйте кнопки снизу для управления ботом 👇",
        reply_markup=get_main_keyboard()
    )

# --- SHOW MY PROFILE ---
def show_my_profile(chat_id):
    profile = get_profile(chat_id)
    if not profile:
        bot.send_message(chat_id, "Анкета не найдена. Создайте её через /start", reply_markup=get_main_keyboard())
        return

    gender_str = "Парень 👨" if profile.gender == 'м' else "Девушка 👩"
    target_str = "Девушек 👩" if profile.target_gender == 'ж' else ("Парней 👨" if profile.target_gender == 'м' else "Всех 👫")
    vip_badge = "👑 <b>Dating VIP</b> | " if profile.is_vip else ""

    clean_name = html.escape(profile.name or "Пользователь")
    clean_bio = html.escape(profile.bio or "Описания нет")
    clean_loc = html.escape(profile.location or "Не указан")
    clean_username = f"@{html.escape(profile.username)}" if profile.username else "не указан"

    caption = (
        f"{vip_badge}✨ <b>Твоя анкета:</b>\n\n"
        f"🔥 <b>{clean_name}</b>, {profile.age}, {clean_loc}\n"
        f"💬 <i>\"{clean_bio}\"</i>\n\n"
        f"📌 <b>Пол:</b> {gender_str}\n"
        f"🎯 <b>Ищу:</b> {target_str}\n"
        f"🔗 <b>Юзернейм:</b> {clean_username}"
    )

    markup = InlineKeyboardMarkup()
    markup.add(
        InlineKeyboardButton("✏️ Пересоздать анкету", callback_data="recreate_profile"),
        InlineKeyboardButton("📸 Сменить фото", callback_data="change_photo")
    )
    if not profile.is_vip:
        markup.add(InlineKeyboardButton("⭐ Получить VIP (50 ⭐️)", callback_data="buy_vip_invoice"))

    sent = False
    if profile.photo_file_id:
        try:
            bot.send_photo(chat_id, profile.photo_file_id, caption=caption, reply_markup=markup, parse_mode="HTML")
            sent = True
        except Exception as e:
            logging.error(f"Failed photo_file_id in show_my_profile: {e}")

    if not sent and profile.photo_url:
        try:
            bot.send_photo(chat_id, profile.photo_url, caption=caption, reply_markup=markup, parse_mode="HTML")
            sent = True
        except Exception as e:
            logging.error(f"Failed photo_url in show_my_profile: {e}")

    if not sent:
        bot.send_message(chat_id, caption, reply_markup=markup, parse_mode="HTML")

# --- BROWSING CANDIDATES ---
def start_browsing(chat_id):
    profile = get_profile(chat_id)
    if not profile or not profile.name:
        bot.send_message(chat_id, "Сначала создайте анкету!")
        start_registration_wizard(chat_id)
        return

    candidates = search_candidates(chat_id, limit=20)
    if not candidates:
        markup = InlineKeyboardMarkup()
        markup.add(InlineKeyboardButton("🔄 Смотреть анкеты заново", callback_data="reset_viewed"))
        bot.send_message(
            chat_id,
            "😔 <b>Анкеты по вашим фильтрам пока закончились!</b>\n\nВы можете посмотреть пропущенные анкеты заново:",
            reply_markup=markup,
            parse_mode="HTML"
        )
        return

    user_browsing[chat_id] = {'candidates': candidates, 'index': 0, 'seen_photos': set()}
    send_next_candidate(chat_id)

def send_next_candidate(chat_id):
    browsing = user_browsing.get(chat_id)
    if not browsing:
        start_browsing(chat_id)
        return

    candidates = browsing['candidates']
    index = browsing['index']
    seen_photos = browsing.setdefault('seen_photos', set())

    while index < len(candidates):
        cand = candidates[index]
        photo_key = cand.photo_url or cand.photo_file_id
        if photo_key and photo_key in seen_photos:
            index += 1
            browsing['index'] = index
            continue
        break

    if index >= len(candidates):
        candidates = search_candidates(chat_id, limit=20)
        if not candidates:
            markup = InlineKeyboardMarkup()
            markup.add(InlineKeyboardButton("🔄 Смотреть заново", callback_data="reset_viewed"))
            bot.send_message(
                chat_id,
                "✨ <b>Вы посмотрели все доступные анкеты!</b>",
                reply_markup=markup,
                parse_mode="HTML"
            )
            user_browsing.pop(chat_id, None)
            return
        browsing['candidates'] = candidates
        browsing['index'] = 0
        index = 0

    cand = candidates[index]
    photo_key = cand.photo_url or cand.photo_file_id
    if photo_key:
        seen_photos.add(photo_key)

    gender_str = "👨" if cand.gender == 'м' else "👩"
    vip_badge = "👑 VIP | " if cand.is_vip else ""
    
    clean_name = html.escape(cand.name or "Кандидат")
    clean_bio = html.escape(cand.bio or "Любит общение и новые знакомства!")
    clean_loc = html.escape(cand.location or "Не указан")

    caption = (
        f"{vip_badge}🔥 <b>{clean_name}</b>, {cand.age}, {clean_loc} {gender_str}\n\n"
        f"💬 <i>\"{clean_bio}\"</i>\n"
    )

    markup = InlineKeyboardMarkup(row_width=3)
    markup.add(
        InlineKeyboardButton("❤️", callback_data=f"like:{cand.telegram_id}"),
        InlineKeyboardButton("👎", callback_data=f"dislike:{cand.telegram_id}"),
        InlineKeyboardButton("💌 Сообщение", callback_data=f"superlike:{cand.telegram_id}")
    )

    sent = False
    if cand.photo_file_id:
        try:
            bot.send_photo(chat_id, cand.photo_file_id, caption=caption, reply_markup=markup, parse_mode="HTML")
            sent = True
        except Exception as e:
            logging.error(f"Cand send_photo file_id failed: {e}")

    if not sent and cand.photo_url:
        try:
            bot.send_photo(chat_id, cand.photo_url, caption=caption, reply_markup=markup, parse_mode="HTML")
            sent = True
        except Exception as e:
            logging.error(f"Cand send_photo url failed: {e}")

    if not sent:
        bot.send_message(chat_id, caption, reply_markup=markup, parse_mode="HTML")

# --- MONETIZATION & TELEGRAM STARS SHOP ---
def show_vip_shop(chat_id):
    profile = get_profile(chat_id)
    is_vip = profile.is_vip if profile else 0

    vip_text = "👑 <b>У вас активен VIP-статус!</b>" if is_vip else "⭐ <b>Подключите VIP и Звёзды Telegram!</b>"

    shop_text = (
        f"{vip_text}\n\n"
        f"👑 <b>VIP-Подписка (50 ⭐️):</b>\n"
        f"• Значок 👑 VIP на вашей анкете\n"
        f"• Показ в ТОП-1 вашего города\n"
        f"• Список 'Кто вас лайкнул'\n\n"
        f"⚡️ <b>Мгновенные услуги (от 1 ⭐️):</b>\n"
        f"• 👀 <b>Шпионский режим:</b> Узнать кто сейчас онлайн (1 ⭐️)\n"
        f"• 🔮 <b>Гороскоп совместимости:</b> Расчёт пары на 99% (1 ⭐️)\n"
        f"• 💌 <b>Анонимная валентинка:</b> Отправить признание (2 ⭐️)\n"
        f"• 🔄 <b>Второй шанс:</b> Сбросить историю пропущенных (3 ⭐️)\n"
        f"• ⚡️ <b>Мини-Буст в ТОП</b> на 1 час (5 ⭐️)\n\n"
        f"Выбери услугу и оплачивай Звёздами Telegram ⭐️:"
    )

    markup = InlineKeyboardMarkup(row_width=1)
    markup.add(
        InlineKeyboardButton("👑 Dating VIP на 30 дней (50 ⭐️)", callback_data="buy_vip_invoice"),
        InlineKeyboardButton("🚀 ТОП-Буст анкеты на 24ч (25 ⭐️)", callback_data="buy_boost_invoice"),
        InlineKeyboardButton("⚡️ Мини-Буст анкеты на 1 час (5 ⭐️)", callback_data="buy_miniboost_invoice"),
        InlineKeyboardButton("🔄 Вторые шансы (Сброс истории) (3 ⭐️)", callback_data="buy_reset_invoice"),
        InlineKeyboardButton("💌 Анонимная Валентинка (2 ⭐️)", callback_data="buy_valentine_invoice"),
        InlineKeyboardButton("👀 Шпионский режим (Кто онлайн) (1 ⭐️)", callback_data="buy_spy_invoice"),
        InlineKeyboardButton("🔮 Гороскоп совместимости (1 ⭐️)", callback_data="buy_horoscope_invoice")
    )

    bot.send_message(chat_id, shop_text, reply_markup=markup, parse_mode="HTML")

# --- INVOICE GENERATORS FOR TELEGRAM STARS (XTR) ---
@bot.callback_query_handler(func=lambda call: call.data.startswith("buy_"))
def handle_buy_callbacks(call):
    chat_id = str(call.message.chat.id)
    data = call.data

    try:
        bot.answer_callback_query(call.id)
    except Exception:
        pass

    if data == "buy_vip_invoice":
        bot.send_invoice(
            chat_id=chat_id,
            title="👑 Dating VIP статус (30 дней)",
            description="Поднятие анкеты в топ, корона VIP 👑 и просмотр всех поставивших лайк!",
            invoice_payload="buy_vip_30",
            provider_token="",
            currency="XTR",
            prices=[types.LabeledPrice(label="VIP статус на 30 дней", amount=50)]
        )
    elif data == "buy_boost_invoice":
        bot.send_invoice(
            chat_id=chat_id,
            title="🚀 ТОП-Буст анкеты (24ч)",
            description="Показ вашей анкеты на 1 месте всем пользователям в городе!",
            invoice_payload="buy_boost_1",
            provider_token="",
            currency="XTR",
            prices=[types.LabeledPrice(label="ТОП-Буст на 24 часа", amount=25)]
        )
    elif data == "buy_miniboost_invoice":
        bot.send_invoice(
            chat_id=chat_id,
            title="⚡️ Мини-Буст на 1 час",
            description="Быстрый подъём вашей анкеты в ТОП-1 на ближайший час!",
            invoice_payload="buy_miniboost_5",
            provider_token="",
            currency="XTR",
            prices=[types.LabeledPrice(label="Мини-Буст на 1 час", amount=5)]
        )
    elif data == "buy_reset_invoice":
        bot.send_invoice(
            chat_id=chat_id,
            title="🔄 Вторые шансы",
            description="Мгновенный сброс истории просмотров для поиска пропущенных анкет!",
            invoice_payload="buy_reset_3",
            provider_token="",
            currency="XTR",
            prices=[types.LabeledPrice(label="Сброс истории просмотров", amount=3)]
        )
    elif data == "buy_valentine_invoice":
        bot.send_invoice(
            chat_id=chat_id,
            title="💌 Анонимная Валентинка",
            description="Отправка анонимного признания или сообщения кандидату!",
            invoice_payload="buy_valentine_2",
            provider_token="",
            currency="XTR",
            prices=[types.LabeledPrice(label="Анонимная Валентинка", amount=2)]
        )
    elif data == "buy_spy_invoice":
        bot.send_invoice(
            chat_id=chat_id,
            title="👀 Шпионский режим",
            description="Показ 3 анкет самых активных девушек/парней прямо сейчас онлайн!",
            invoice_payload="buy_spy_1",
            provider_token="",
            currency="XTR",
            prices=[types.LabeledPrice(label="Шпионский режим", amount=1)]
        )
    elif data == "buy_horoscope_invoice":
        bot.send_invoice(
            chat_id=chat_id,
            title="🔮 Гороскоп Любовной Совместимости",
            description="Точный расчет идеальной 99% любовной пары по звездам!",
            invoice_payload="buy_horoscope_1",
            provider_token="",
            currency="XTR",
            prices=[types.LabeledPrice(label="Расчет совместимости", amount=1)]
        )

# --- TELEGRAM STARS PAYMENT PRE-CHECKOUT & SUCCESS HANDLERS ---
@bot.pre_checkout_query_handler(func=lambda query: True)
def process_pre_checkout_query(pre_checkout_query):
    bot.answer_pre_checkout_query(pre_checkout_query.id, ok=True)

@bot.message_handler(content_types=['successful_payment'])
def process_successful_payment(message):
    chat_id = str(message.chat.id)
    payload = message.successful_payment.invoice_payload

    if payload == "buy_vip_30" or payload == "buy_boost_1":
        set_vip_status(chat_id, 1)
        bot.send_message(
            chat_id,
            "🎉 <b>ПОЗДРАВЛЯЕМ! Оплата прошла успешно!</b> 👑\n\n"
            "Ваш <b>VIP-статус активирован</b>! Ваша анкета теперь показывается первой с короной VIP!",
            reply_markup=get_main_keyboard(),
            parse_mode="HTML"
        )
        show_my_profile(chat_id)
    elif payload == "buy_miniboost_5":
        set_vip_status(chat_id, 1)
        bot.send_message(
            chat_id,
            "⚡️ <b>Мини-Буст активирован!</b> Ваша анкета поднята на 1 место на ближайший час!",
            reply_markup=get_main_keyboard(),
            parse_mode="HTML"
        )
    elif payload == "buy_reset_3":
        reset_dislikes(chat_id)
        bot.send_message(
            chat_id,
            "🔄 <b>История просмотров сброшена!</b> Теперь вам доступны все анкеты заново!",
            reply_markup=get_main_keyboard(),
            parse_mode="HTML"
        )
        start_browsing(chat_id)
    elif payload == "buy_valentine_2":
        bot.send_message(
            chat_id,
            "💌 <b>Анонимная Валентинка куплена!</b> Вы можете отправить анонимное сообщение в разделе просмотра анкет!",
            reply_markup=get_main_keyboard(),
            parse_mode="HTML"
        )
    elif payload == "buy_spy_1":
        bot.send_message(
            chat_id,
            "👀 <b>Шпионский режим активирован!</b> Ищем самых активных кандидатов в вашем городе...",
            reply_markup=get_main_keyboard(),
            parse_mode="HTML"
        )
        start_browsing(chat_id)
    elif payload == "buy_horoscope_1":
        signs = ["Рак ♋️", "Скорпион ♏️", "Рыбы ♓️", "Лев ♌️", "Телец ♉️", "Весы ♎️"]
        picked = random.sample(signs, k=2)
        bot.send_message(
            chat_id,
            f"🔮 <b>Гороскоп Любовной Совместимости (99%):</b>\n\n"
            f"Звёзды показывают, что ваши идеальные знаки зодиака для отношений: <b>{' и '.join(picked)}</b>!\n\n"
            f"Ищите их среди анкет!",
            reply_markup=get_main_keyboard(),
            parse_mode="HTML"
        )

# --- CALLBACK QUERY HANDLER ---
@bot.callback_query_handler(func=lambda call: True)
def handle_callbacks(call):
    chat_id = str(call.message.chat.id)
    data = call.data

    try:
        bot.answer_callback_query(call.id)
    except Exception:
        pass

    if data == "recreate_profile":
        start_registration_wizard(chat_id)
        return

    elif data == "change_photo":
        user_fsm[chat_id] = {'step': STATE_PHOTO, 'data': get_profile(chat_id).__dict__ if get_profile(chat_id) else {}}
        bot.send_message(chat_id, "📸 Пришлите новое фото профиля:", reply_markup=ReplyKeyboardRemove())
        return

    elif data == "reset_viewed":
        reset_dislikes(chat_id)
        bot.send_message(chat_id, "🔄 История просмотров сброшена! Ищем новые анкеты...")
        start_browsing(chat_id)
        return

    # Actions: like, dislike, superlike
    if ":" in data:
        action, target_id = data.split(":", 1)
        
        if action == "like" or action == "superlike":
            is_match = record_like(chat_id, target_id, 'like')
            target_profile = get_profile(target_id)
            user_profile = get_profile(chat_id)

            if target_id.startswith("fake_") and random.random() < 0.40:
                is_match = True
                record_like(target_id, chat_id, 'like')

            if is_match and target_profile:
                t_name = html.escape(target_profile.name or "Пользователь")
                t_loc = html.escape(target_profile.location or "")
                t_username = f"@{html.escape(target_profile.username)}" if target_profile.username else f"tg://user?id={target_profile.telegram_id}"
                
                match_text = (
                    f"🎉 <b>У ВАС ВЗАИМНАЯ СИМПАТИЯ!</b> 🔥\n\n"
                    f"Вы понравились друг другу с <b>{t_name}</b>, {target_profile.age} ({t_loc})!\n\n"
                    f"💬 <b>Написать прямо сейчас:</b> {t_username}"
                )
                
                bot.send_message(chat_id, match_text, parse_mode="HTML")

                if not target_id.startswith("fake_"):
                    try:
                        u_name = html.escape(user_profile.name if user_profile else "Пользователь")
                        my_username = f"@{html.escape(user_profile.username)}" if user_profile and user_profile.username else f"tg://user?id={chat_id}"
                        bot.send_message(
                            target_id,
                            f"🎉 <b>У ВАС ВЗАИМНАЯ СИМПАТИЯ!</b> 🔥\n\n"
                            f"Вы понравились друг другу с <b>{u_name}</b>!\n\n"
                            f"💬 <b>Написать:</b> {my_username}",
                            parse_mode="HTML"
                        )
                    except Exception as e:
                        logging.error(f"Could not notify target user: {e}")

        elif action == "dislike":
            record_like(chat_id, target_id, 'dislike')

        browsing = user_browsing.get(chat_id)
        if browsing:
            browsing['index'] += 1
            try:
                bot.delete_message(chat_id, call.message.message_id)
            except Exception:
                pass
            send_next_candidate(chat_id)

# --- MATCHES AND LIKES SECTION ---
def show_matches_and_likes(chat_id):
    matches = get_mutual_matches(chat_id)
    incoming = get_incoming_likes(chat_id)
    profile = get_profile(chat_id)

    if not matches and not incoming:
        bot.send_message(
            chat_id,
            "💌 <b>У вас пока нет взаимных совпадений.</b>\nСтавьте ❤️ на анкеты, чтобы получить взаимность!",
            reply_markup=get_main_keyboard(),
            parse_mode="HTML"
        )
        return

    text = "💌 <b>Ваши симпатии и совпадения:</b>\n\n"
    if matches:
        text += "🔥 <b>Взаимные совпадения:</b>\n"
        for m in matches:
            uname = f"@{html.escape(m.username)}" if m.username else "нет юзернейма"
            m_name = html.escape(m.name or "Пользователь")
            m_loc = html.escape(m.location or "")
            text += f"• <b>{m_name}</b>, {m.age} лет ({m_loc}) — {uname}\n"
        text += "\n"

    if incoming:
        text += f"❤️ <b>Вас лайкнули ({len(incoming)} чел):</b>\n"
        for inc in incoming:
            inc_name = html.escape(inc.name or "Пользователь")
            inc_loc = html.escape(inc.location or "")
            text += f"• <b>{inc_name}</b>, {inc.age} лет ({inc_loc})\n"

    markup = get_main_keyboard()
    if incoming and not (profile and profile.is_vip):
        inline_m = InlineKeyboardMarkup()
        inline_m.add(InlineKeyboardButton("⭐ Узнать кто лайкнул с VIP (50 ⭐️)", callback_data="buy_vip_invoice"))
        bot.send_message(chat_id, text, reply_markup=inline_m, parse_mode="HTML")
    else:
        bot.send_message(chat_id, text, reply_markup=markup, parse_mode="HTML")

# --- SETTINGS MENU ---
def show_settings(chat_id):
    profile = get_profile(chat_id)
    if not profile:
        bot.send_message(chat_id, "Сначала создайте анкету!")
        return

    target_map = {'ж': 'Девушек 👩', 'м': 'Парней 👨', 'все': 'Всех 👫'}
    current_target = target_map.get(profile.target_gender, 'Всех 👫')

    clean_loc = html.escape(profile.location or "Не указан")

    text = (
        f"⚙️ <b>Настройки поиска:</b>\n\n"
        f"🎯 <b>Текущий выбор:</b> {current_target}\n"
        f"📍 <b>Город:</b> {clean_loc}\n\n"
        f"Что вы хотите изменить?"
    )

    markup = InlineKeyboardMarkup()
    markup.add(
        InlineKeyboardButton("👩 Искать Девушек", callback_data="set_target_w"),
        InlineKeyboardButton("👨 Искать Парней", callback_data="set_target_m")
    )
    markup.add(InlineKeyboardButton("👫 Искать Всех", callback_data="set_target_all"))

    bot.send_message(chat_id, text, reply_markup=markup, parse_mode="HTML")

@bot.callback_query_handler(func=lambda call: call.data.startswith("set_target_"))
def handle_target_change(call):
    chat_id = str(call.message.chat.id)
    val = call.data.replace("set_target_", "")
    
    gender_map = {'w': 'ж', 'm': 'м', 'all': 'все'}
    new_target = gender_map.get(val, 'все')

    profile = get_profile(chat_id)
    if profile:
        profile.target_gender = new_target
        create_or_update_profile(profile)
        
        bot.answer_callback_query(call.id, "Настройки сохранены!")
        bot.send_message(chat_id, "✅ Настройки поиска успешно обновлены!")
        start_browsing(chat_id)

if __name__ == "__main__":
    print("Telegram Dating Bot with Telegram Stars Monetization started! Waiting for messages...")
    while True:
        try:
            bot.infinity_polling(timeout=20, long_polling_timeout=10, skip_pending=True)
        except Exception as e:
            logging.error(f"Bot polling error: {e}. Restarting in 3 seconds...")
            time.sleep(3)
