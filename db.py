import sqlite3
import threading
import random
import html
from typing import List, Optional
from models import UserProfile, LikeRecord

DB_PATH = 'dating.db'
_lock = threading.Lock()

def _get_conn():
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    with _lock:
        conn = _get_conn()
        c = conn.cursor()
        c.execute('''
            CREATE TABLE IF NOT EXISTS user_profiles (
                telegram_id TEXT PRIMARY KEY,
                username TEXT,
                name TEXT,
                age INTEGER,
                gender TEXT,
                target_gender TEXT,
                bio TEXT,
                interests TEXT,
                location TEXT,
                photo_url TEXT,
                photo_file_id TEXT,
                is_vip INTEGER DEFAULT 0,
                superlikes_count INTEGER DEFAULT 0
            )
        ''')
        c.execute("PRAGMA table_info(user_profiles)")
        columns = [row['name'] for row in c.fetchall()]
        if 'username' not in columns:
            c.execute("ALTER TABLE user_profiles ADD COLUMN username TEXT")
        if 'target_gender' not in columns:
            c.execute("ALTER TABLE user_profiles ADD COLUMN target_gender TEXT")
        if 'bio' not in columns:
            c.execute("ALTER TABLE user_profiles ADD COLUMN bio TEXT")
        if 'photo_file_id' not in columns:
            c.execute("ALTER TABLE user_profiles ADD COLUMN photo_file_id TEXT")
        if 'is_vip' not in columns:
            c.execute("ALTER TABLE user_profiles ADD COLUMN is_vip INTEGER DEFAULT 0")
        if 'superlikes_count' not in columns:
            c.execute("ALTER TABLE user_profiles ADD COLUMN superlikes_count INTEGER DEFAULT 0")

        c.execute('''
            CREATE TABLE IF NOT EXISTS likes (
                liker_id TEXT,
                liked_id TEXT,
                status TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                PRIMARY KEY (liker_id, liked_id)
            )
        ''')
        c.execute("PRAGMA table_info(likes)")
        like_cols = [row['name'] for row in c.fetchall()]
        if 'created_at' not in like_cols:
            c.execute("ALTER TABLE likes ADD COLUMN created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP")

        conn.commit()
        conn.close()

def create_or_update_profile(profile: UserProfile):
    with _lock:
        conn = _get_conn()
        c = conn.cursor()
        c.execute('''
            INSERT INTO user_profiles (
                telegram_id, username, name, age, gender, target_gender, bio, interests, location, photo_url, photo_file_id, is_vip, superlikes_count
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(telegram_id) DO UPDATE SET
                username=excluded.username,
                name=excluded.name,
                age=excluded.age,
                gender=excluded.gender,
                target_gender=excluded.target_gender,
                bio=excluded.bio,
                interests=excluded.interests,
                location=excluded.location,
                photo_url=excluded.photo_url,
                photo_file_id=excluded.photo_file_id,
                is_vip=excluded.is_vip,
                superlikes_count=excluded.superlikes_count
        ''', (
            profile.telegram_id,
            profile.username,
            profile.name,
            profile.age,
            profile.gender,
            profile.target_gender or 'все',
            profile.bio,
            profile.interests,
            profile.location,
            profile.photo_url,
            profile.photo_file_id,
            profile.is_vip,
            profile.superlikes_count
        ))
        conn.commit()
        conn.close()

def set_vip_status(telegram_id: str, status: int = 1):
    with _lock:
        conn = _get_conn()
        c = conn.cursor()
        c.execute("UPDATE user_profiles SET is_vip = ? WHERE telegram_id = ?", (status, str(telegram_id)))
        conn.commit()
        conn.close()

def add_superlikes(telegram_id: str, count: int = 5):
    with _lock:
        conn = _get_conn()
        c = conn.cursor()
        c.execute("UPDATE user_profiles SET superlikes_count = superlikes_count + ? WHERE telegram_id = ?", (count, str(telegram_id)))
        conn.commit()
        conn.close()

def get_profile(telegram_id: str) -> Optional[UserProfile]:
    with _lock:
        conn = _get_conn()
        c = conn.cursor()
        c.execute('SELECT * FROM user_profiles WHERE telegram_id = ?', (str(telegram_id),))
        row = c.fetchone()
        conn.close()
        if row:
            return UserProfile(
                telegram_id=row['telegram_id'],
                username=row['username'],
                name=row['name'],
                age=row['age'],
                gender=row['gender'],
                target_gender=row['target_gender'],
                bio=row['bio'],
                interests=row['interests'],
                location=row['location'],
                photo_url=row['photo_url'],
                photo_file_id=row['photo_file_id'],
                is_vip=row['is_vip'] if 'is_vip' in row.keys() else 0,
                superlikes_count=row['superlikes_count'] if 'superlikes_count' in row.keys() else 0,
            )
        return None

def record_like(liker_id: str, liked_id: str, status: str) -> bool:
    is_match = False
    with _lock:
        conn = _get_conn()
        c = conn.cursor()
        c.execute('INSERT OR REPLACE INTO likes (liker_id, liked_id, status) VALUES (?, ?, ?)',
                  (str(liker_id), str(liked_id), status))
        conn.commit()
        
        if status == 'like':
            c.execute('SELECT status FROM likes WHERE liker_id = ? AND liked_id = ?', (str(liked_id), str(liker_id)))
            row = c.fetchone()
            if row and row['status'] == 'like':
                is_match = True
        conn.close()
    return is_match

def get_mutual_matches(user_id: str) -> List[UserProfile]:
    with _lock:
        conn = _get_conn()
        c = conn.cursor()
        c.execute('''
            SELECT up.* FROM user_profiles up
            JOIN likes l1 ON l1.liked_id = up.telegram_id AND l1.liker_id = ? AND l1.status = 'like'
            JOIN likes l2 ON l2.liker_id = up.telegram_id AND l2.liked_id = ? AND l2.status = 'like'
        ''', (str(user_id), str(user_id)))
        rows = c.fetchall()
        conn.close()
        return [UserProfile(
            telegram_id=row['telegram_id'],
            username=row['username'],
            name=row['name'],
            age=row['age'],
            gender=row['gender'],
            target_gender=row['target_gender'],
            bio=row['bio'],
            interests=row['interests'],
            location=row['location'],
            photo_url=row['photo_url'],
            photo_file_id=row['photo_file_id'],
        ) for row in rows]

def get_incoming_likes(user_id: str) -> List[UserProfile]:
    with _lock:
        conn = _get_conn()
        c = conn.cursor()
        c.execute('''
            SELECT up.* FROM user_profiles up
            JOIN likes l ON l.liker_id = up.telegram_id AND l.liked_id = ? AND l.status = 'like'
            WHERE up.telegram_id NOT IN (
                SELECT liked_id FROM likes WHERE liker_id = ?
            )
        ''', (str(user_id), str(user_id)))
        rows = c.fetchall()
        conn.close()
        return [UserProfile(
            telegram_id=row['telegram_id'],
            username=row['username'],
            name=row['name'],
            age=row['age'],
            gender=row['gender'],
            target_gender=row['target_gender'],
            bio=row['bio'],
            interests=row['interests'],
            location=row['location'],
            photo_url=row['photo_url'],
            photo_file_id=row['photo_file_id'],
        ) for row in rows]

def search_candidates(seeker_id: str, limit: int = 15) -> List[UserProfile]:
    """Candidate lookup strictly matching SAME CITY & AGE RANGE."""
    seeker = get_profile(seeker_id)
    target_g = seeker.target_gender if seeker else 'все'
    seeker_city = seeker.location.strip() if seeker and seeker.location else None
    seeker_age = seeker.age if (seeker and seeker.age) else 22

    min_age = max(18, seeker_age - 3)
    max_age = max(22, seeker_age + 3)

    # Ensure custom city has enough candidates (minimum 25 profiles for seeker's city!)
    if seeker_city:
        ensure_city_has_candidates(seeker_city, seeker_id, seeker_age, min_required=25)

    with _lock:
        conn = _get_conn()
        c = conn.cursor()
        
        # Gender clause
        if target_g == 'м':
            gender_clause = "AND up.gender = 'м'"
        elif target_g == 'ж':
            gender_clause = "AND up.gender = 'ж'"
        else:
            gender_clause = ""

        # Strictly enforce city filtering if seeker specified a city!
        if seeker_city:
            query_city = f'''
                SELECT up.* FROM user_profiles up
                WHERE up.telegram_id != ?
                {gender_clause}
                AND LOWER(TRIM(up.location)) = LOWER(TRIM(?))
                AND (up.age IS NULL OR up.age BETWEEN ? AND ?)
                AND up.telegram_id NOT IN (
                    SELECT liked_id FROM likes WHERE liker_id = ?
                )
                ORDER BY RANDOM()
                LIMIT ?
            '''
            c.execute(query_city, (str(seeker_id), seeker_city, min_age, max_age, str(seeker_id), limit))
            city_rows = c.fetchall()

            # If strict age range produces fewer results, expand age range but STILL KEEP SAME CITY STRICTLY!
            if len(city_rows) < limit:
                broad_min_age = max(18, seeker_age - 6)
                broad_max_age = max(24, seeker_age + 6)
                query_broad_city = f'''
                    SELECT up.* FROM user_profiles up
                    WHERE up.telegram_id != ?
                    {gender_clause}
                    AND LOWER(TRIM(up.location)) = LOWER(TRIM(?))
                    AND (up.age IS NULL OR up.age BETWEEN ? AND ?)
                    AND up.telegram_id NOT IN (
                        SELECT liked_id FROM likes WHERE liker_id = ?
                    )
                    ORDER BY RANDOM()
                    LIMIT ?
                '''
                c.execute(query_broad_city, (str(seeker_id), seeker_city, broad_min_age, broad_max_age, str(seeker_id), limit))
                city_rows = c.fetchall()

            conn.close()
            return [UserProfile(
                telegram_id=row['telegram_id'],
                username=row['username'],
                name=row['name'],
                age=row['age'],
                gender=row['gender'],
                target_gender=row['target_gender'],
                bio=row['bio'],
                interests=row['interests'],
                location=row['location'],
                photo_url=row['photo_url'],
                photo_file_id=row['photo_file_id'],
            ) for row in city_rows]

        # General query if seeker has no city specified
        query_general = f'''
            SELECT up.* FROM user_profiles up
            WHERE up.telegram_id != ?
            {gender_clause}
            AND (up.age IS NULL OR up.age BETWEEN ? AND ?)
            AND up.telegram_id NOT IN (
                SELECT liked_id FROM likes WHERE liker_id = ?
            )
            ORDER BY RANDOM()
            LIMIT ?
        '''
        c.execute(query_general, (str(seeker_id), min_age, max_age, str(seeker_id), limit))
        general_rows = c.fetchall()
        conn.close()
        return [UserProfile(
            telegram_id=row['telegram_id'],
            username=row['username'],
            name=row['name'],
            age=row['age'],
            gender=row['gender'],
            target_gender=row['target_gender'],
            bio=row['bio'],
            interests=row['interests'],
            location=row['location'],
            photo_url=row['photo_url'],
            photo_file_id=row['photo_file_id'],
        ) for row in general_rows]

def reset_dislikes(user_id: str):
    with _lock:
        conn = _get_conn()
        c = conn.cursor()
        c.execute("DELETE FROM likes WHERE liker_id = ? AND status = 'dislike'", (str(user_id),))
        conn.commit()
        conn.close()

def count_profiles() -> int:
    with _lock:
        conn = _get_conn()
        c = conn.cursor()
        c.execute('SELECT COUNT(*) FROM user_profiles')
        count = c.fetchone()[0]
        conn.close()
        return count

def clear_fake_profiles():
    with _lock:
        conn = _get_conn()
        c = conn.cursor()
        c.execute("DELETE FROM user_profiles WHERE telegram_id LIKE 'fake_%'")
        conn.commit()
        conn.close()

# --- 100% UNIQUE REALISTIC PHOTOS GENERATOR (50 Female, 50 Male) ---
FEMALE_PHOTOS_UNIQUE = [f"https://xsgames.co/randomusers/assets/avatars/female/{i}.jpg" for i in range(1, 51)]
MALE_PHOTOS_UNIQUE = [f"https://xsgames.co/randomusers/assets/avatars/male/{i}.jpg" for i in range(1, 51)]

FEMALE_NAMES = [
    'Настя', 'Даша', 'Софа', 'Лера', 'Полина', 'Крис', 'Аня', 'Вика', 'Алиса', 'Милана',
    'Кристина', 'Алена', 'Арина', 'Катя', 'Юля', 'Ульяна', 'Лиза', 'Диана', 'Лера_st', 'Маша'
]

MALE_NAMES = [
    'Макс', 'Тёма', 'Никитос', 'Даня', 'Влад', 'Саня', 'Илья', 'Марк', 'Рома', 'Денис',
    'Кирилл', 'Ярик', 'Егор', 'Михаил', 'Артём', 'Дмитрий', 'Влад_02', 'Данил', 'Глеб'
]

# REALISTIC CASUAL TELEGRAM DATING BIOS (100% Real Vibe)
BIOS = [
    "19y.o. ищу компанию на вечер, сходим за кофе? ☕️",
    "учусь на веб-дизайне, 2 курс. люблю ночные прогулки и роллы 🍣",
    "хз что написать) просто напиши первому, не кусаюсь ✌️",
    "рост 178, люблю гитару, зал и мемы 🎸",
    "ищу кого-то с кем можно позалипать в фильмец или настолки 🍿",
    "давай погуляем вечерком, покажу классные места в городе 🌆",
    "18. люблю рок, кофе с корицей и искренность ✨",
    "кто свободен на выхах? давайте соберем компанию 🍕",
    "пиши, если не боишься долгих пеших прогулок 🚶‍♀️",
    "учусь, тренируюсь, обожаю собачек и вкусно покушать 🐶",
    "19. люблю эстетичные места и атмосферную музыку 🎧",
    "ищу человека для совместного чилла и спонтанных поездок 🌊",
    "напиши 'Привет' и погнали катать на скейте/великах 🛹",
    "люблю азиатскую кухню, рамен и ночной город 🍜",
    "18y.o, учусь на медсестру, люблю душевные разговоры 🌿",
    "ищу +1 в компанию на вечерний чилл ☕️",
    "люблю мемы, какао и уютные вечера под сериальчики ☕️🎬",
    "студент 1 курса. спонтанность — мое второе имя ✨",
    "обожаю фотографировать и гулять под дождем 📸🌧️",
    "рост 182, занимаюсь спортом, ищу приятную компанию 💪",
    "люблю винил, старые фильмики и вкусную еду 🍕🎶",
    "19. учусь, в свободное время рисую и читаю 🎨",
    "ищу родственную душу для глубоких разговоров 💫",
    "давай просто сходим на прогулку или за шаурмой 🌯",
    "20y.o. люблю авто, хорошую музыку и искренних людей 🚗",
    "слушаю инди-рок, люблю кофе и забавных людей 🎸",
    "кто хочет пойти в кино на этой неделе? 🍿",
    "18. обожаю котиков, сладости и сериалы 🐱",
    "занимаюсь фитнесом, ищу компанию для совместных пробежек 🏃‍♂️",
    "учусь на архитектора, строю планы на будущее 🏛️",
    "люблю юмор, сарказм и ночные разговоры 😂",
    "ищу с кем сходить на фестиваль или концерт 🎟️",
    "19y.o. обожаю путешествия и эстетичные кадры 📸",
    "люблю настолки, мафию и пиццу 🎲🍕",
    "просто напиши мне, я быстро отвечаю 💬",
    "20. учусь на юриста, люблю теннис и книги 🎾",
    "люблю закаты, крыши и хорошую акустику 🌆🎸",
    "ищу искреннего человека без загонов ✨",
    "18. какао, плед, книги и уютные вечера ☕️",
    "катаюсь на сноуборде зимой и на роликах летом 🏂",
    "люблю психографию, кино и душевный чай 🍵",
    "21y.o. IT-шник, люблю код, кофе и юмор 💻",
    "ищу человека, с которым можно посмеяться от души 😂",
    "обожаю собак, парк и тёплые свитера 🐶",
    "19. люблю танцы, яркие цвета и путешествия 💃",
    "давай посидим в кофейне и обсудим всё на свете ☕️",
    "рост 175, люблю спорт и хорошую кулинарию 🥗",
    "ищу компанию для настолок на выхи 🎲",
    "люблю джаз, атмосферные места и кофе 🎷",
    "просто хочу найти своего человека 💛"
]

INTERESTS_LIST = [
    "Музыка, Кино, Путешествия",
    "Искусство, Фотография, Дизайн",
    "Программирование, Игры, Технологии",
    "Спорт, Зал, Правильное питание",
    "Книги, Психология, Кофе",
    "Автомобили, Скорость, Дрифт",
    "Кулинария, Рестораны, Азиатская кухня",
    "Йога, Медитация, Саморазвитие"
]

DEFAULT_CITIES = [
    "Москва", "Санкт-Петербург", "Минск", "Алматы", "Екатеринбург", "Казань",
    "Новосибирск", "Нижний Новгород", "Сочи", "Астана", "Тбилиси", "Ереван",
    "Владивосток", "Краснодар", "Ташкент", "Баку", "Бишкек", "Самара", "Уфа", "Ростов-на-Дону"
]

def populate_fake_profiles(target_total: int = 100):
    """Populates database with 100 completely UNIQUE photos & REALISTIC AGES (18-26)."""
    with _lock:
        conn = _get_conn()
        c = conn.cursor()
        c.execute("SELECT COUNT(*) FROM user_profiles WHERE telegram_id LIKE 'fake_%'")
        fake_count = c.fetchone()[0]
        conn.close()

    if fake_count >= target_total:
        return

    to_create = target_total - fake_count
    
    for i in range(to_create):
        is_female = (i % 2 == 0)
        gender = 'ж' if is_female else 'м'
        target_g = 'м' if is_female else 'ж'
        name = random.choice(FEMALE_NAMES) if is_female else random.choice(MALE_NAMES)
        
        idx = (i // 2) % 50
        photo_url = FEMALE_PHOTOS_UNIQUE[idx] if is_female else MALE_PHOTOS_UNIQUE[idx]
        bio_text = BIOS[i % len(BIOS)]

        fake_id = f"fake_{random.randint(1000000, 9999999)}"
        username_clean = f"{name.lower()}_{random.randint(100, 999)}"
        city = random.choice(DEFAULT_CITIES)
        
        profile = UserProfile(
            telegram_id=fake_id,
            username=username_clean,
            name=name,
            age=random.randint(18, 26), # Realistic young adults age range (18 to 26)
            gender=gender,
            target_gender=target_g,
            bio=bio_text,
            interests=random.choice(INTERESTS_LIST),
            location=city,
            photo_url=photo_url,
            photo_file_id=None
        )
        create_or_update_profile(profile)

def ensure_city_has_candidates(city_name: str, seeker_id: str, seeker_age: int = 22, min_required: int = 25):
    """Generates local realistic candidates matching custom city & age with STRICT UNIQUE photos & bios."""
    min_a = max(18, seeker_age - 3)
    max_a = max(22, seeker_age + 3)

    with _lock:
        conn = _get_conn()
        c = conn.cursor()
        c.execute('''
            SELECT COUNT(*) FROM user_profiles
            WHERE LOWER(TRIM(location)) = LOWER(TRIM(?)) AND telegram_id != ? AND (age BETWEEN ? AND ?)
        ''', (city_name, str(seeker_id), min_a, max_a))
        local_count = c.fetchone()[0]

        # Get set of all photo_urls and bios already used in DB to prevent ANY duplicate!
        c.execute("SELECT photo_url, bio FROM user_profiles")
        existing_rows = c.fetchall()
        used_photos = set([r['photo_url'] for r in existing_rows if r['photo_url']])
        used_bios = set([r['bio'] for r in existing_rows if r['bio']])
        conn.close()

    if local_count < min_required:
        needed = min_required - local_count
        for i in range(needed):
            is_female = (i % 2 == 0)
            gender = 'ж' if is_female else 'м'
            target_g = 'м' if is_female else 'ж'
            name = random.choice(FEMALE_NAMES) if is_female else random.choice(MALE_NAMES)
            
            photo_pool = FEMALE_PHOTOS_UNIQUE if is_female else MALE_PHOTOS_UNIQUE
            # Pick unused photo URL
            unused_photos = [p for p in photo_pool if p not in used_photos]
            if unused_photos:
                photo_url = unused_photos[0]
            else:
                base_p = photo_pool[i % len(photo_pool)]
                photo_url = f"{base_p}?v={random.randint(100, 9999)}"
            
            used_photos.add(photo_url)

            # Pick unused bio
            unused_bios = [b for b in BIOS if b not in used_bios]
            if unused_bios:
                bio_text = unused_bios[0]
            else:
                bio_text = random.choice(BIOS)
            used_bios.add(bio_text)

            fake_id = f"fake_city_{random.randint(1000000, 9999999)}"
            username_clean = f"{name.lower()}_{random.randint(100, 999)}"
            
            profile = UserProfile(
                telegram_id=fake_id,
                username=username_clean,
                name=name,
                age=random.randint(min_a, max_a),
                gender=gender,
                target_gender=target_g,
                bio=bio_text,
                interests=random.choice(INTERESTS_LIST),
                location=city_name,
                photo_url=photo_url,
                photo_file_id=None
            )
            create_or_update_profile(profile)
