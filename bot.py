"""
Hunter J087 Telegram Bot
-------------------------
Контроль чергування "хантера" (підхід до покупців) у групі магазину.

Після /chatid бот сам створює й ЗАКРІПЛЮЄ повідомлення-меню в групі —
далі команди вводити не потрібно, все через кнопки в закріпленому повідомленні.
(Дай боту права адміністратора з правом «Закріплювати повідомлення».)

Команди:
  /menu                     — відкрити/оновити закріплене меню
  /chatid                 — показати ID групи (виконати один раз у групі, щоб зареєструвати її)
  /employees               — показати список працівників
  /addemployee Ім'я1, Ім'я2 — додати одного чи кількох працівників
  /removeemployee Ім'я1, Ім'я2 — видалити одного чи кількох працівників
  /setemployees Ім'я1, Ім'я2 — повністю замінити список працівників
  /sethunters текст         — задати розклад хантерів на сьогодні (довільний текст)
  /todayhunters             — показати сьогоднішній розклад
  /starthunter Ім'я         — почати зміну хантера
  /transferhunter Ім'я      — передати зміну іншому
  /endhunter                — завершити зміну
  /status                   — поточний статус (з таймером зміни)
  /setinterval Години       — інтервал перевірки "ти на місці?" (за замовч. 2)
  /setactivity Текст        — поточна активність/акція, буде в нагадуваннях
  /help                     — список команд
(Команди /starthunter, /transferhunter, /endhunter працюють з першим хантером;
 другим хантером керують кнопки в меню.)

Другий хантер (для вихідних і завантажених днів):
  Кнопка "➕ Другий хантер" в меню запускає другу зміну паралельно з першою.
  У кожного хантера свій таймер "ти на місці?", своя передача і завершення.
  Сповіщення "ще ніхто не розпочав" приходить, лише якщо немає жодного хантера.

Повітряна тривога:
  Кнопка "🚨 Повітряна тривога" / "🔕 Відбій" в меню — ручна пауза/продовження
  всіх автоматичних нагадувань (checkin, "ще ніхто не почав").
  Якщо відбій забули натиснути — бот сам знімає тривогу через
  AIR_RAID_AUTO_OFF_HOURS годин або з настанням нової доби.
  Якщо задано ALERTS_API_TOKEN — бот сам стежить за тривогою в м. Києві
  через alerts.in.ua і вмикає/вимикає паузу автоматично (тоді автозняття
  за таймером не потрібне і вимкнене).

Автозавершення і втома:
  Якщо зміна залишається активною після 22:00 — бот сам її завершує
  і сповіщає групу (щоб забуті відкриті зміни не висіли до ранку).
  Раз на 4 години від початку зміни хантера бот питає, чи не втомився
  хантер і чи не хоче передати зміну (для першого хантера передача зміни
  цей відлік не скидає) — з кнопками "продовжую" / "передати".

Теги і реєстрація:
  Кожен працівник один раз пише боту в ОСОБИСТІ, натискає Start і обирає себе
  зі списку (/register). Після цього бот тегає його в групі (старт, передача,
  «ти на місці?», «не втомився?») і може писати йому в особисті.
  Керівнику: /who — хто вже зареєстрований, /unreg Прізвище Ім'я — відв'язати.

Опитування після зміни:
  Коли відрізок зміни працівника завершився (передача, завершення, автозавершення
  о 22:00) і він тривав щонайменше 2 години — бот пише йому в особисті:
  скільком запропонував допомогу, скільки закінчилось покупкою, скількох
  проінформував про акцію, самооцінка зміни 1–5. Коротшим відрізкам опитування не йде.

Тижневий звіт:
  У змінній OWNER_ID задай свій Telegram ID (його покаже /myid) і натисни Start
  у чаті з ботом. Щопонеділка після 09:30 прийде звіт за минулий тиждень:
  години по людях, «ти на місці?» (підтверджено/надіслано), відповіді опитувань
  з позначкою ⚠️ там, де відповіді не сходяться. /report — звіт за 7 днів у будь-який момент.

Мотивація і цілі:
  /me — моя статистика, бали тижня й медалі. Медалі бот видає сам і вітає в групі.
  Щопонеділка о 10:00 — 🏆 «Хантер тижня» в групі (бали: години в залі,
  вчасні «так, на місці», опитування після зміни).
  /admin (керівнику, в особистих) — цілі по виторгу на дні наперед (бот пише
  ціль дня зранку й о 12:00), гіфки й картинки за категоріями, підказки до
  акції для «ти на місці?», активність, розклад, медалі, звіт.

Збереження даних:
  За замовчуванням стан лежить у state.json поряд з ботом. На Railway
  підключи Volume (наприклад, на /data) і задай змінну STATE_FILE=/data/state.json,
  щоб дані переживали перезапуск і новий деплой.
"""

import html
import json
import logging
import os
import random
import re
from datetime import date, datetime, time as dtime, timedelta
from zoneinfo import ZoneInfo

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, BotCommand, BotCommandScopeChat
from telegram.ext import (
    Application,
    CommandHandler,
    CallbackQueryHandler,
    MessageHandler,
    ContextTypes,
    filters,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
# httpx пише кожен запит разом з URL, у якому є токен бота — не пускаємо це в журнал
logging.getLogger("httpx").setLevel(logging.WARNING)
# і не засмічуємо журнал рядками про кожен запуск фонових перевірок
logging.getLogger("apscheduler").setLevel(logging.WARNING)
log = logging.getLogger("hunter-bot")

TZ = ZoneInfo("Europe/Kyiv")
STATE_FILE = os.environ.get("STATE_FILE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "state.json")
BOT_TOKEN = os.environ.get("BOT_TOKEN", "")
ALERTS_API_TOKEN = os.environ.get("ALERTS_API_TOKEN", "")
ALERTS_REGION_UID = os.environ.get("ALERTS_REGION_UID", "31")  # 31 = м. Київ
FATIGUE_INTERVAL_HOURS = 4       # раз на скільки годин питати "чи не втомився хантер"
AUTO_END_HOUR = 22               # година, після якої бот сам завершує активну зміну
DEMO = os.environ.get("DEMO") == "1"   # тестовий запуск (run_test.ps1): /demo і швидкі перевірки
CHECKIN_CONFIRM_MINUTES = 2 if DEMO else 15  # скільки хвилин чекати на «так, на місці», перш ніж повідомити групу
AIR_RAID_AUTO_OFF_HOURS = 3      # через скільки годин бот сам знімає тривогу, якщо забули натиснути "Відбій"
SURVEY_MIN_MINUTES = 120         # опитування отримують лише ті, чий відрізок зміни тривав не менше 2 годин
OWNER_ID = os.environ.get("OWNER_ID", "").strip()   # твій Telegram ID (дізнатись: /myid) — для тижневого звіту

# Питання опитування після зміни: (текст, варіанти відповіді)
SURVEY_QUESTIONS = [
    ("Скільком покупцям запропонував допомогу?", ["0", "1–5", "6–15", "16+"]),
    ("Скільки з цих розмов закінчилось покупкою, приблизно?", ["0", "1–2", "3–5", "6+"]),
    ("Скількох покупців проінформував про нашу поточну акцію?", ["0", "1–5", "6–15", "16+"]),
    ("Як оцінюєш свою зміну? (1 — слабко, 5 — відмінно)", ["1", "2", "3", "4", "5"]),
]
# для перевірки логіки відповідей: нижня/верхня межа кожного варіанту питань 1 і 2
Q1_LOW, Q1_HIGH = [0, 1, 6, 16], [0, 5, 15, 10**6]
Q2_LOW = [0, 1, 3, 6]
WEEKDAYS = ["пн", "вт", "ср", "чт", "пт", "сб", "нд"]

# Підказки до акції: по черзі додаються до «ти на місці?». Змінюються в /admin → 💡 Підказки.
DEFAULT_TIPS = [
    "Привітайся першим і посміхнись — це вже половина продажу 😊",
    "Почни з відкритого питання: «Що шукаєте для дому?»",
    "Покупець тримає ковдру? Запропонуй до неї подушку чи підковдру.",
    "Розкажи про акцію, поки покупець стоїть біля товару зі знижкою.",
    "Не знаєш відповіді — скажи «Зараз уточню» і поклич колегу.",
    "Запропонуй допомогу тим, хто довго роздивляється одну річ.",
]

# Категорії гіфок/картинок: бот додає випадкову з категорії до свого повідомлення.
MEDIA_CATEGORIES = {
    "morning": "🌅 Ранок і ціль дня",
    "start": "🟢 Початок зміни",
    "checkin": "⏰ «Ти на місці?»",
    "end": "🔴 Кінець зміни",
    "medal": "🎖 Нова медаль",
    "week": "🏆 Хантер тижня",
    "missed": "📦 Хантер не відповів (прес)",
    "nostart": "🚨 Ніхто не розпочав зміну (прес)",
    "pressmedal": "🟨 Медаль від преса",
}

# Жовтий прес для картону — «наглядач» за хантером.
PRESS_LINES = [
    "Прес каже: не на місці — йди міняти тюк!",
    "Прес уже приготував новий тюк. Чекає саме на тебе 😏",
    "Жовтий прес ображено гуде: хантер пропав, а картон сам себе не спресує.",
    "Поки хантера немає в залі — у преса з'явився помічник 📦",
]

# Прес нагадує, що хантерство так і не почалось.
NOSTART_LINES = [
    "Прес нудьгує: хантера немає, а покупці вже в залі 👀",
    "Прес уже розминає плиту. Хто перший натисне «Почати хантерство» — той не міняє тюк 😉",
    "Прес знає, що робити з такими хантерами… Тюки чекають!",
    "Зал без хантера — як прес без картону. Хто йде?",
]

# «Медалі від преса» — жартівливі антинагороди за слабкий тиждень хантерства.
# (id, емодзі, назва, за що)
PRESS_MEDALS = [
    ("fav", "🟨", "Улюбленець преса", "3 і більше разів за тиждень не підтвердив(ла) «ти на місці?»"),
    ("ghost", "👻", "Невидимка", "за тиждень підтвердив(ла) менше половини «ти на місці?» (від 3 питань)"),
    ("sleepy", "😴", "Сплюх тижня", "найменше годин у залі за тиждень — і менше 3 годин"),
    ("bales", "📦", "Тюкозбирач", "10 непідтверджених «ти на місці?» за весь час (один раз)"),
]

START_CHEERS = [
    "Гарної зміни! 💪", "Хай сьогодні буде багато чеків 🧾", "Покупці вже чекають 🛋",
    "Вперед до рекорду! 🚀", "Посмішка — найкращий інструмент продажу 😊",
]
CONFIRM_CHEERS = [
    "Так тримати! 💪", "Супер, ти в грі 🔥", "Покупці в надійних руках 🛋",
    "Красиво працюєш 👏", "Ще трохи — і рекорд 🚀",
]
END_CHEERS = ["Дякуємо за зміну! 🙌", "Гарна робота 👏", "Час видихнути ☕️"]

# Бали «Хантера тижня». Відповіді опитування рахуються за серединою діапазону,
# опитування з ⚠️ розбіжністю у відповідях балів не дає.
SCORE_HOUR = 2          # за годину в залі
SCORE_OK = 1            # за кожне «так, на місці»
SCORE_MISSED = -3       # за непідтверджене «ти на місці?»
SCORE_SURVEY = 1        # за заповнене опитування
SCORE_Q = {1: 0.15, 2: 0.5, 3: 0.15}   # розмови, покупки, «про акцію» (з опитування)
Q_MID = {1: [0, 3, 10, 18], 2: [0, 1.5, 4, 7], 3: [0, 3, 10, 18]}

# Медалі: (id, емодзі, назва, за що, показник, поріг)
MEDALS = [
    ("first", "🐣", "Перша зміна", "перша зміна хантером", "shifts", 1),
    ("shifts10", "🎯", "Десятка", "10 змін хантером", "shifts", 10),
    ("shifts50", "🎖", "Пів сотні", "50 змін хантером", "shifts", 50),
    ("hours10", "⏱", "Розігрів", "10 годин у залі", "hours", 10),
    ("hours50", "🔥", "Ветеран залу", "50 годин у залі", "hours", 50),
    ("hours100", "💎", "Легенда залу", "100 годин у залі", "hours", 100),
    ("streak10", "✅", "Завжди на місці", "10 «так, на місці» поспіль без пропусків", "best_streak", 10),
    ("streak30", "🛡", "Залізна дисципліна", "30 «так, на місці» поспіль без пропусків", "best_streak", 30),
    ("marathon", "🏃", "Марафонець", "одна зміна 6+ годин без передачі", "longest", 6),
    ("weekend", "🛍", "Герой вихідних", "10 змін у суботу чи неділю", "weekend", 10),
    ("surveys10", "📝", "Чесний звіт", "10 заповнених опитувань після зміни", "surveys", 10),
    ("promo", "📣", "Голос акції", "≈100 покупців почули про акцію (за опитуваннями)", "promo", 100),
    ("sales", "🛒", "Продавець", "≈30 розмов закінчились покупкою (за опитуваннями)", "sales", 30),
    ("hw1", "🏆", "Хантер тижня", "перемога в «Хантер тижня»", "hw_wins", 1),
    ("hw3", "👑", "Тричі найкращий", "тричі хантер тижня", "hw_wins", 3),
]

# Стандартний список працівників. Змінюєш список тут і піднімаєш EMPLOYEES_VERSION —
# при наступному запуску бот один раз перезапише збережений список цим.
EMPLOYEES_VERSION = 2
DEFAULT_EMPLOYEES = [
    "Адамець Іван",
    "Вовк Аліна",
    "Суржук Олександр",
    "Назарук Іван",
    "Магницький Іван",
    "Редько Діана",
    "Балема Владислав",
    "Клименко Сергій",
    "Яцина Поліна",
    "Мицик Олександр",
    "Сидоренко Руслан",
    "Гарасюта Микола",
    "Маркілова Дарина",
    "Салтовська Христина",
]

# слот зміни -> ключ у стані
SLOT_KEYS = {"main": "current_session", "second": "second_session"}

# callback-кнопки другого хантера -> відповідна базова дія
SECOND_HEADS = {
    "menu_start2": "menu_start",
    "menu_transfer2": "menu_transfer",
    "menu_end2": "menu_end",
    "start_emp2": "start_emp",
    "transfer_emp2": "transfer_emp",
    "fatigue_ok2": "fatigue_ok",
    "fatigue_transfer2": "fatigue_transfer",
    "fatigue_transfer_emp2": "fatigue_transfer_emp",
}

DEFAULT_STATE = {
    "chat_id": None,
    "thread_id": None,
    "employees": list(DEFAULT_EMPLOYEES),
    "employees_version": EMPLOYEES_VERSION,
    "hunters_schedule_text": None,   # довільний текст розкладу хантерів на день
    "schedule_sent_date": None,      # коли востаннє надсилали розклад о 12:00
    "menu_message_id": None,         # id закріпленого повідомлення-меню
    "today_date": None,
    "current_session": None,   # {"employee":..., "start_time":..., "last_check_in":..., "transfers":[...]}
    "second_session": None,    # те саме для другого хантера (+ "fatigue_slot")
    "log": [],
    "interval_hours": 2,
    "activity_text": "Активність не вказана",
    "last_missing_alert": None,
    "hunter_done_today": False,   # True, якщо хантерство сьогодні вже відбулось і завершилось
    "air_raid_active": False,     # True на час повітряної тривоги — паузить нагадування
    "air_raid_since": None,       # коли ввімкнули тривогу (для автозняття)
    "shift_started_at": None,   # час початку ПЕРШОЇ зміни хантера сьогодні (не скидається при передачі)
    "last_fatigue_slot": -1,    # який 4-годинний проміжок вже питали "чи не втомився"
    "pending_input": None,  # {"type": "sethunters"|"activity", "chat_id": ...}
    "users": {},             # {"Прізвище Ім'я": telegram_user_id} — для тегів і опитувань
    "segments": [],          # завершені відрізки: один працівник безперервно на хантерстві
    "surveys": {},           # {"id": опитування після відрізка зміни}
    "next_id": 1,
    "last_report_week": None,  # понеділок (YYYY-MM-DD) тижня, коли востаннє слали звіт
    "goals": {},             # {"YYYY-MM-DD": ціль по виторгу, грн}
    "media": {},             # {категорія: [{"id", "type", "file_id"}]}
    "media_seq": 1,
    "media_last": {},        # остання показана медіа в категорії (щоб не повторювати поспіль)
    "builtin_ids": {},       # {"morning_1.gif": file_id} — вбудовані анімації, вже завантажені в Telegram
    "builtin_off": [],       # категорії, де вбудовані анімації вимкнено
    "tips": list(DEFAULT_TIPS),
    "tip_idx": 0,
    "people": {},            # {"Прізвище Ім'я": {"streak", "best_streak"}} — серії «так, на місці»
    "awards": {},            # {"Прізвище Ім'я": {id медалі: дата}}
    "press_awards": {},      # {"Прізвище Ім'я": {id медалі від преса: скільки разів}}
    "press_medals_on": True, # видавати «медалі від преса» щопонеділка
    "medals_ready": False,   # False — при першому запуску вже зароблені медалі видаються тихо
    "hunter_week_history": [],   # [{"week", "name", "score"}]
    "last_hunter_week": None,    # понеділок тижня, коли востаннє оголошували хантера тижня
}


def fresh_state():
    return json.loads(json.dumps(DEFAULT_STATE))


def load_state():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            merged = {**fresh_state(), **data}
            # разова заміна списку працівників на стандартний
            if data.get("employees_version") != EMPLOYEES_VERSION:
                merged["employees"] = list(DEFAULT_EMPLOYEES)
                merged["employees_version"] = EMPLOYEES_VERSION
            return merged
        except Exception as e:
            log.error("Failed to load state: %s", e)
    return fresh_state()


def save_state(state):
    try:
        folder = os.path.dirname(STATE_FILE)
        if folder:
            os.makedirs(folder, exist_ok=True)
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)
    except Exception as e:
        log.error("Failed to save state: %s", e)


STATE = load_state()
save_state(STATE)


def now_iso():
    return datetime.now(TZ).isoformat()


def parse_iso(s):
    return datetime.fromisoformat(s)


def fmt_time(iso_str):
    return parse_iso(iso_str).strftime("%H:%M")


def fmt_duration(seconds):
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}год {m}хв"
    return f"{m}хв {s}с"


def today_str():
    return datetime.now(TZ).strftime("%Y-%m-%d")


def ensure_today_reset():
    """Скидає розклад/пул хантерів дня, якщо настав новий день."""
    if STATE.get("today_date") != today_str():
        STATE["today_date"] = today_str()
        STATE["hunters_schedule_text"] = None
        STATE["schedule_sent_date"] = None
        STATE["hunter_done_today"] = False
        STATE["shift_started_at"] = None
        STATE["last_fatigue_slot"] = -1
        save_state(STATE)


def apply_restore_seed():
    """Якщо бот стартував з порожнім станом (новий диск після деплою), а в змінній
    RESTORE_STATE лежить збережений знімок (JSON) — відновлює з нього групу,
    зареєстрованих працівників та історію змін. Поточна зміна і стан дня
    відновлюються, лише якщо знімок зроблено сьогодні."""
    raw = os.environ.get("RESTORE_STATE", "").strip()
    if not raw or STATE.get("chat_id") is not None:
        return
    try:
        if raw.startswith("{"):
            seed = json.loads(raw)
        else:  # знімок, стиснутий gzip і закодований base64
            import base64
            import gzip
            seed = json.loads(gzip.decompress(base64.b64decode(raw)).decode("utf-8"))
    except Exception as e:
        log.error("RESTORE_STATE не вдалось прочитати: %s", e)
        return
    for key in ("chat_id", "thread_id", "menu_message_id", "users", "activity_text",
                "segments", "log", "next_id"):
        if seed.get(key) is not None:
            STATE[key] = seed[key]
    if seed.get("seed_date") == today_str():
        for key in ("today_date", "current_session", "second_session", "shift_started_at",
                    "last_fatigue_slot", "last_report_week"):
            if key in seed:
                STATE[key] = seed[key]
    save_state(STATE)
    log.info("Стан відновлено з RESTORE_STATE: %d працівників, %d відрізків змін",
             len(STATE.get("users", {})), len(STATE.get("segments", [])))


apply_restore_seed()


async def require_chat(update: Update) -> bool:
    if STATE["chat_id"] is None:
        await update.message.reply_text(
            "Спочатку виконай /chatid у робочій групі, щоб я знав, куди писати."
        )
        return False
    return True


# ---------------- сесії (перший і другий хантер) ----------------

def get_session(slot):
    return STATE.get(SLOT_KEYS[slot])


def active_sessions():
    """[(slot, session), ...] для всіх активних змін."""
    return [(slot, STATE.get(key)) for slot, key in SLOT_KEYS.items() if STATE.get(key)]


def any_active():
    return bool(active_sessions())


def busy_names():
    """Хто зараз на хантерстві (в будь-якому слоті)."""
    return {s["employee"] for _, s in active_sessions()}


def slot_label(slot):
    return "" if slot == "main" else " (другий хантер)"


def close_segment(slot, session, end_ts):
    """Фіксує відрізок «один працівник безперервно на хантерстві». Якщо він тривав
    не менше SURVEY_MIN_MINUTES — ставить у чергу опитування для цього працівника."""
    start = session.get("seg_start") or session["start_time"]
    minutes = (parse_iso(end_ts) - parse_iso(start)).total_seconds() / 60
    sid = STATE["next_id"]
    STATE["next_id"] = sid + 1
    seg = {
        "id": sid, "employee": session["employee"], "start": start, "end": end_ts,
        "slot": slot, "minutes": round(minutes, 1),
    }
    STATE["segments"].append(seg)
    STATE["segments"] = STATE["segments"][-800:]
    if minutes >= SURVEY_MIN_MINUTES:
        STATE["surveys"][str(sid)] = {
            "id": sid, "employee": seg["employee"], "start": start, "end": end_ts,
            "minutes": seg["minutes"], "slot": slot, "status": "queued", "answers": {},
        }
        # старі опитування не накопичуємо безкінечно
        if len(STATE["surveys"]) > 400:
            for k in sorted(STATE["surveys"], key=int)[:-400]:
                del STATE["surveys"][k]
    return seg


def do_start(slot, name):
    ts = now_iso()
    STATE[SLOT_KEYS[slot]] = {
        "employee": name, "start_time": ts, "last_check_in": ts, "transfers": [],
        "seg_start": ts, "stats": {},
    }
    STATE["last_missing_alert"] = None
    if slot == "main":
        STATE["shift_started_at"] = ts
        STATE["last_fatigue_slot"] = -1
    save_state(STATE)
    return ts


def do_transfer(slot, name):
    session = get_session(slot)
    ts = now_iso()
    close_segment(slot, session, ts)
    session["transfers"].append({"from": session["employee"], "to": name, "time": ts})
    session["employee"] = name
    session["seg_start"] = ts
    session["last_check_in"] = ts
    session["pending_checkin"] = None  # нового хантера за питання попереднього не сваримо
    save_state(STATE)
    return ts


def do_end(slot, end_ts=None):
    """end_ts — час завершення (за замовч. зараз); автозавершення передає 22:00 дня зміни."""
    session = get_session(slot)
    end_ts = end_ts or now_iso()
    duration = (parse_iso(end_ts) - parse_iso(session["start_time"])).total_seconds()
    close_segment(slot, session, end_ts)
    STATE["log"].insert(0, {**session, "end_time": end_ts, "slot": slot})
    del STATE["log"][400:]
    STATE[SLOT_KEYS[slot]] = None
    if slot == "main":
        STATE["shift_started_at"] = None
        STATE["last_fatigue_slot"] = -1
    if not any_active():
        STATE["hunter_done_today"] = True
    save_state(STATE)
    return session, duration


def start_announcement(slot, name, ts):
    if slot == "main":
        return f"🟢 Хантерство розпочав {name} ({fmt_time(ts)})"
    return f"🟢 Другий хантер розпочав {name} ({fmt_time(ts)})"


def transfer_announcement(slot, name, ts):
    if slot == "main":
        return f"🔄 Хантерство передано: {name} ({fmt_time(ts)})"
    return f"🔄 Другий хантер: хантерство передано {name} ({fmt_time(ts)})"


def end_announcement(slot, session, duration):
    if slot == "main":
        return f"🔴 Хантерство завершено ({session['employee']}). Тривалість: {fmt_duration(duration)}"
    return f"🔴 Другий хантер завершив ({session['employee']}). Тривалість: {fmt_duration(duration)}"


# ---------------- закріплене меню ----------------

async def push_pinned(context: ContextTypes.DEFAULT_TYPE, text: str, markup) -> None:
    """Показує текст/кнопки в ОДНОМУ закріпленому повідомленні-меню.
    Якщо воно вже існує — редагує його, якщо ні — створює і закріплює."""
    chat_id = STATE.get("chat_id")
    if not chat_id:
        return
    mid = STATE.get("menu_message_id")
    if mid:
        try:
            await context.bot.edit_message_text(
                chat_id=chat_id, message_id=mid, text=text, reply_markup=markup
            )
            return
        except Exception as e:
            if "not modified" in str(e).lower():
                return  # текст не змінився — нове повідомлення створювати не треба
            # повідомлення видалили — створюємо нове нижче
    try:
        msg = await context.bot.send_message(
            chat_id=chat_id,
            message_thread_id=STATE.get("thread_id"),
            text=text,
            reply_markup=markup,
        )
    except Exception as e:
        log.error("push_pinned send failed: %s", e)
        return
    STATE["menu_message_id"] = msg.message_id
    save_state(STATE)
    try:
        await context.bot.pin_chat_message(
            chat_id=chat_id, message_id=msg.message_id, disable_notification=True
        )
    except Exception as e:
        log.warning("Не вдалось закріпити меню (потрібні права адміна): %s", e)


async def ensure_pinned_menu(context: ContextTypes.DEFAULT_TYPE) -> None:
    await push_pinned(context, main_menu_text(), build_main_menu())


def tag(name):
    """Ім'я як тег (клікабельна згадка), якщо працівник зареєстрований; інакше просто ім'я.
    Повертає HTML — використовувати з parse_mode=HTML."""
    uid = STATE.get("users", {}).get(name)
    esc = html.escape(name)
    if uid:
        return f'<a href="tg://user?id={uid}">{esc}</a>'
    return esc


MEDIA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "media")


def builtin_media(category):
    """Вбудовані анімації бота з папки media/ (category_N.mp4 / .gif), якщо їх не вимкнено в /admin."""
    if category in STATE.get("builtin_off", []):
        return []
    try:
        names = sorted(f for f in os.listdir(MEDIA_DIR) if f.startswith(category + "_") and f.endswith((".mp4", ".gif")))
    except OSError:
        return []
    return [{"id": "b:" + n, "type": "animation", "path": os.path.join(MEDIA_DIR, n), "name": n} for n in names]


def pick_media(category):
    """Випадкова гіфка/картинка з категорії (не та сама, що минулого разу) або None.
    Береться зі спільної бази: вбудовані анімації + завантажені через /admin."""
    items = builtin_media(category) + (STATE.get("media", {}).get(category) or [])
    if not items:
        return None
    last = STATE.setdefault("media_last", {}).get(category)
    pool = [m for m in items if m["id"] != last] or items
    item = random.choice(pool)
    STATE["media_last"][category] = item["id"]
    return item


async def send_rich(context: ContextTypes.DEFAULT_TYPE, text: str, category: str = None,
                    chat_id=None, reply_markup=None):
    """Надсилає HTML-текст (за замовч. у групу) разом із випадковою гіфкою/картинкою
    з категорії, якщо такі завантажені. Без медіа або при помилці — звичайний текст."""
    in_group = chat_id is None
    chat_id = STATE.get("chat_id") if in_group else chat_id
    if not chat_id:
        return None
    kw = {"chat_id": chat_id}
    if in_group:
        kw["message_thread_id"] = STATE.get("thread_id")
    item = pick_media(category) if category else None
    if item:
        fh = None
        try:
            method = getattr(context.bot, "send_" + item["type"])
            if "path" in item:  # вбудована: після першого завантаження шлемо за file_id
                cached = STATE.setdefault("builtin_ids", {}).get(item["name"])
                media = cached or (fh := open(item["path"], "rb"))
            else:
                media = item["file_id"]
            media_kw = {item["type"]: media}
            if item["type"] != "sticker" and len(text) <= 1000:  # ліміт підпису — 1024 символи
                sent = await method(caption=text, parse_mode="HTML", reply_markup=reply_markup,
                                    **media_kw, **kw)
                remember_builtin(item, sent)
                return sent
            remember_builtin(item, await method(**media_kw, **kw))
        except Exception as e:
            log.warning("Не вдалось надіслати медіа «%s»: %s", category, e)
        finally:
            if fh:
                fh.close()
    return await context.bot.send_message(text=text, parse_mode="HTML", reply_markup=reply_markup, **kw)


def remember_builtin(item, sent):
    """Запам'ятовує file_id вбудованої анімації, щоб не завантажувати файл щоразу."""
    if "path" not in item or item["name"] in STATE.get("builtin_ids", {}):
        return
    anim = getattr(sent, "animation", None) or getattr(sent, "document", None)
    if anim is not None and getattr(anim, "file_id", None):
        STATE.setdefault("builtin_ids", {})[item["name"]] = anim.file_id
        save_state(STATE)


async def edit_query(query, text, reply_markup=None):
    """Редагує повідомлення з кнопкою: текст — для звичайного, підпис — для гіфки/картинки."""
    msg = getattr(query, "message", None)
    if msg is not None and getattr(msg, "text", None) is None and getattr(msg, "caption", None) is not None:
        await query.edit_message_caption(caption=text, reply_markup=reply_markup)
    else:
        await query.edit_message_text(text, reply_markup=reply_markup)


async def announce(context: ContextTypes.DEFAULT_TYPE, text: str, mention: str = None,
                   category: str = None) -> None:
    """Надсилає ОКРЕМЕ повідомлення в групу (на відміну від редагування
    закріпленого меню) — щоб старт/передача/завершення хантерства були
    помітні у стрічці чату, а не губились у тихому редагуванні pinned-меню.
    mention — ім'я працівника, яке треба замінити на тег (якщо він зареєстрований).
    category — категорія гіфок, з якої додати випадкову (якщо завантажені)."""
    if not STATE.get("chat_id"):
        return
    body = html.escape(text)
    if mention:
        body = body.replace(html.escape(mention), tag(mention), 1)
    try:
        await send_rich(context, body, category)
    except Exception as e:
        log.error("announce failed: %s", e)


def fmt_money(n):
    return f"{int(round(n)):,}".replace(",", " ") + " грн"


def goal_line(day=None):
    """«🎯 Ціль по виторгу на сьогодні: …» або порожній рядок, якщо ціль не задана."""
    g = STATE.get("goals", {}).get(day or today_str())
    return f"🎯 Ціль по виторгу на сьогодні: {fmt_money(g)}" if g else ""


def next_tip():
    tips = STATE.get("tips") or []
    if not tips:
        return None
    i = STATE.get("tip_idx", 0) % len(tips)
    STATE["tip_idx"] = i + 1
    return tips[i]


def person(name):
    """Серія «так, на місці» поспіль для працівника."""
    return STATE.setdefault("people", {}).setdefault(name, {"streak": 0, "best_streak": 0})


# ---------------- команди ----------------

async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = __doc__.strip()
    while text:  # Telegram приймає до 4096 символів в одному повідомленні
        cut = len(text) if len(text) <= 3900 else text.rfind("\n", 0, 3900)
        cut = cut if cut > 0 else 3900
        await update.message.reply_text(text[:cut])
        text = text[cut:].lstrip("\n")


async def cmd_chatid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    STATE["chat_id"] = update.effective_chat.id
    thread_id = getattr(update.message, "message_thread_id", None)
    is_topic = getattr(update.message, "is_topic_message", False)
    STATE["thread_id"] = thread_id if is_topic else None
    save_state(STATE)
    where = f", гілка {thread_id}" if STATE["thread_id"] else ""
    await update.message.reply_text(
        f"✅ Групу зареєстровано (chat_id={update.effective_chat.id}{where}). "
        f"Автоматичні повідомлення надходитимуть саме сюди.\n\n"
        f"Нижче — закріплене меню, ним і користуйтесь, команди більше не потрібні "
        f"(якщо закріплення не спрацювало — дай боту права адміністратора з правом «Закріплювати повідомлення»)."
    )
    await ensure_pinned_menu(context)


async def cmd_employees(update: Update, context: ContextTypes.DEFAULT_TYPE):
    names = "\n".join(f"• {e}" for e in STATE["employees"]) or "Список порожній"
    await update.message.reply_text(f"Працівники:\n{names}")


async def cmd_setemployees(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Повністю замінює список працівників (весь колектив одним повідомленням)."""
    text = " ".join(context.args).strip()
    if not text:
        await update.message.reply_text(
            "Використання: /setemployees Ім'я1, Ім'я2, Ім'я3\n"
            "⚠️ Це ПОВНІСТЮ замінить поточний список працівників."
        )
        return
    names = [n.strip() for n in text.split(",") if n.strip()]
    STATE["employees"] = names
    save_state(STATE)
    await update.message.reply_text(
        f"✅ Список працівників оновлено ({len(names)}):\n" + "\n".join(f"• {n}" for n in names)
    )


async def cmd_addemployee(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = " ".join(context.args).strip()
    if not text:
        await update.message.reply_text(
            "Використання: /addemployee Ім'я\n"
            "Можна одразу кілька через кому: /addemployee Іван, Олена, Владислав"
        )
        return
    names = [n.strip() for n in text.split(",") if n.strip()]
    added = [n for n in names if n not in STATE["employees"]]
    already = [n for n in names if n in STATE["employees"]]
    for n in added:
        STATE["employees"].append(n)
    if added:
        save_state(STATE)
    parts = []
    if added:
        parts.append(f"✅ Додано: {', '.join(added)}")
    if already:
        parts.append(f"ℹ️ Вже були в списку: {', '.join(already)}")
    await update.message.reply_text("\n".join(parts))


async def cmd_removeemployee(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = " ".join(context.args).strip()
    if not text:
        await update.message.reply_text(
            "Використання: /removeemployee Ім'я\n"
            "Можна одразу кілька через кому: /removeemployee Іван, Олена"
        )
        return
    names = [n.strip() for n in text.split(",") if n.strip()]
    removed = [n for n in names if n in STATE["employees"]]
    unknown = [n for n in names if n not in STATE["employees"]]
    for n in removed:
        STATE["employees"].remove(n)
    if removed:
        save_state(STATE)
    parts = []
    if removed:
        parts.append(f"🗑 Видалено: {', '.join(removed)}")
    if unknown:
        parts.append(f"⚠️ Немає в списку: {', '.join(unknown)}")
    await update.message.reply_text("\n".join(parts) or "Нічого не змінено.")


async def cmd_sethunters(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ensure_today_reset()
    text = " ".join(context.args).strip()
    if not text:
        await update.message.reply_text(
            "Використання: /sethunters текст розкладу\n"
            "Наприклад: /sethunters 12:00-15:00 Іван, 15:00-18:00 Олена"
        )
        return
    STATE["hunters_schedule_text"] = text
    STATE["schedule_sent_date"] = None
    STATE["last_missing_alert"] = None
    STATE["hunter_done_today"] = False
    save_state(STATE)
    await update.message.reply_text(f"✅ Розклад хантерів на сьогодні збережено:\n{text}")
    await ensure_pinned_menu(context)


async def cmd_todayhunters(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ensure_today_reset()
    text = STATE.get("hunters_schedule_text") or "розклад ще не задано"
    await update.message.reply_text(f"Розклад хантерів на сьогодні:\n{text}")


async def cmd_setactivity(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = " ".join(context.args).strip()
    if not text:
        await update.message.reply_text("Використання: /setactivity Дні меблів, знижки до 60%")
        return
    STATE["activity_text"] = text
    save_state(STATE)
    await update.message.reply_text(f"✅ Активність оновлено: {text}")


async def cmd_setinterval(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        hours = float(context.args[0])
        if hours <= 0:
            raise ValueError
    except (IndexError, ValueError):
        await update.message.reply_text("Використання: /setinterval 2  (кількість годин)")
        return
    STATE["interval_hours"] = hours
    save_state(STATE)
    await update.message.reply_text(f"✅ Інтервал перевірки: кожні {hours} год")


async def cmd_starthunter(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ensure_today_reset()
    if not await require_chat(update):
        return
    name = " ".join(context.args).strip()
    if not name:
        await update.message.reply_text("Використання: /starthunter Ім'я")
        return
    if STATE["current_session"]:
        await update.message.reply_text(
            f"Hunter вже активний ({STATE['current_session']['employee']}). "
            f"Спочатку /endhunter або /transferhunter."
        )
        return
    if name in busy_names():
        await update.message.reply_text(f"{name} вже на хантерстві.")
        return
    ts = do_start("main", name)
    await update.message.reply_text(f"🟢 Hunter почав: {name} ({fmt_time(ts)})")
    await announce(context, start_announcement("main", name, ts) + "\n" + random.choice(START_CHEERS), mention=name, category="start")


async def cmd_transferhunter(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not STATE["current_session"]:
        await update.message.reply_text("Зараз немає активного Hunter.")
        return
    name = " ".join(context.args).strip()
    if not name:
        await update.message.reply_text("Використання: /transferhunter Ім'я")
        return
    if name in busy_names():
        await update.message.reply_text(f"{name} вже на хантерстві.")
        return
    ts = do_transfer("main", name)
    await update.message.reply_text(f"🔄 Hunter передано: {name} ({fmt_time(ts)})")
    await announce(context, transfer_announcement("main", name, ts) + "\n" + random.choice(START_CHEERS), mention=name, category="start")


async def cmd_endhunter(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not STATE["current_session"]:
        await update.message.reply_text("Зараз немає активного Hunter.")
        return
    session, duration = do_end("main")
    await update.message.reply_text(
        f"🔴 Hunter завершено. Тривалість: {fmt_duration(duration)}"
    )
    await announce(context, end_announcement("main", session, duration) + "\n" + random.choice(END_CHEERS), category="end")


async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ensure_today_reset()
    sessions = active_sessions()
    if not sessions:
        schedule = STATE.get("hunters_schedule_text") or "не задано"
        await update.message.reply_text(
            f"НЕАКТИВНО — Hunter зараз не працює.\nРозклад на сьогодні: {schedule}"
        )
        return
    now = datetime.now(TZ)
    lines = []
    for slot, s in sessions:
        since_start = (now - parse_iso(s["start_time"])).total_seconds()
        title = "АКТИВНО" if slot == "main" else "АКТИВНО (другий хантер)"
        lines.append(
            f"{title} — {s['employee']}\n"
            f"⏱ На зміні: {fmt_duration(since_start)} (з {fmt_time(s['start_time'])})"
        )
    await update.message.reply_text(
        "\n\n".join(lines) + f"\n\nАктивність: {STATE['activity_text']}"
    )


# ---------------- меню (inline-кнопки) ----------------

def build_main_menu():
    main = STATE["current_session"]
    second = STATE.get("second_session")
    tag1 = " (1-й хантер)" if (main and second) else ""
    rows = []
    if main:
        rows.append([InlineKeyboardButton(f"🔄 Передати хантерство{tag1}", callback_data="menu_transfer")])
        rows.append([InlineKeyboardButton(f"🔴 Завершити хантерство{tag1}", callback_data="menu_end")])
    else:
        rows.append([InlineKeyboardButton("🟢 Почати хантерство", callback_data="menu_start")])
    if second:
        rows.append([InlineKeyboardButton("🔄 Передати (2-й хантер)", callback_data="menu_transfer2")])
        rows.append([InlineKeyboardButton("🔴 Завершити (2-й хантер)", callback_data="menu_end2")])
    else:
        rows.append([InlineKeyboardButton("➕ Другий хантер", callback_data="menu_start2")])
    if STATE.get("air_raid_active"):
        rows.append([InlineKeyboardButton("🔕 Відбій", callback_data="alarm_off")])
    else:
        rows.append([InlineKeyboardButton("🚨 Повітряна тривога", callback_data="alarm_on")])
    rows.append([InlineKeyboardButton("⚙️ Налаштування", callback_data="menu_settings")])
    return InlineKeyboardMarkup(rows)


def build_employee_menu(prefix, exclude=None):
    exclude = exclude or set()
    candidates = STATE["employees"]
    rows, row = [], []
    for name in candidates:
        if name in exclude:
            continue
        row.append(InlineKeyboardButton(name, callback_data=f"{prefix}:{name}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([InlineKeyboardButton("⬅️ Назад", callback_data="back_main")])
    return InlineKeyboardMarkup(rows)


def build_settings_menu():
    rows = [
        [InlineKeyboardButton("📋 Розклад хантерів на день", callback_data="settings_sethunters")],
        [InlineKeyboardButton("📝 Змінити активність", callback_data="settings_activity")],
        [InlineKeyboardButton("⏱ Інтервал перевірки", callback_data="settings_interval")],
        [InlineKeyboardButton("⬅️ Назад", callback_data="back_main")],
    ]
    return InlineKeyboardMarkup(rows)


def build_interval_menu():
    hours_options = [1, 2, 3, 4, 6]
    row = [InlineKeyboardButton(f"{h} год", callback_data=f"interval_set:{h}") for h in hours_options]
    return InlineKeyboardMarkup([row, [InlineKeyboardButton("⬅️ Назад", callback_data="menu_settings")]])


def main_menu_text():
    schedule = STATE.get("hunters_schedule_text") or "не задано"
    alarm_banner = "🚨 ПОВІТРЯНА ТРИВОГА — хантерство на паузі\n\n" if STATE.get("air_raid_active") else ""
    sessions = active_sessions()
    if sessions:
        now = datetime.now(TZ)
        blocks = []
        for slot, s in sessions:
            since_start = (now - parse_iso(s["start_time"])).total_seconds()
            title = "АКТИВНО" if slot == "main" else "АКТИВНО (2-й хантер)"
            blocks.append(
                f"🟢 {title} — {s['employee']}\n"
                f"⏱ На зміні: {fmt_duration(since_start)} (почав {fmt_time(s['start_time'])})"
            )
        status_block = "\n\n".join(blocks)
    else:
        status_block = "🔴 НЕАКТИВНО — Hunter зараз не працює."
    return (
        f"📋 Меню\n\n"
        f"{alarm_banner}"
        f"{status_block}\n"
        f"Активність: {STATE['activity_text']}\n\n"
        f"Розклад на сьогодні: {schedule}"
        + (f"\n{goal_line()}" if goal_line() else "")
    )


async def cmd_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ensure_today_reset()
    if not await require_chat(update):
        return
    await ensure_pinned_menu(context)
    try:
        await update.message.delete()
    except Exception:
        pass


# ---------------- повітряна тривога ----------------

async def set_air_raid(context: ContextTypes.DEFAULT_TYPE, active: bool, source: str = "manual"):
    """Вмикає/вимикає паузу через повітряну тривогу і сповіщає групу.
    source: 'manual' (кнопка), 'auto' (alerts.in.ua) або 'timeout' (бот сам зняв,
    бо відбій не натиснули)."""
    if STATE.get("air_raid_active") == active:
        return  # вже в потрібному стані — нема чого дублювати
    STATE["air_raid_active"] = active
    STATE["air_raid_since"] = now_iso() if active else None
    save_state(STATE)
    tag = " (авто)" if source == "auto" else ""
    if active:
        await announce(context, f"🚨 Повітряна тривога{tag}! Хантерство призупинено.")
    else:
        # скидаємо таймер "чи на місці", щоб одразу після відбою не прилетіло нагадування
        for _, s in active_sessions():
            s["last_check_in"] = now_iso()
            s["pending_checkin"] = None  # питання до тривоги вже неактуальне
        STATE["last_missing_alert"] = None
        save_state(STATE)
        if source == "timeout":
            await announce(
                context,
                "🔕 Тривогу знято автоматично (відбій не натиснули). Хантерство продовжується.",
            )
        else:
            await announce(context, f"🔕 Відбій{tag}. Хантерство продовжується.")
    await ensure_pinned_menu(context)


async def maybe_expire_air_raid(context: ContextTypes.DEFAULT_TYPE):
    """Знімає тривогу, якщо про відбій забули: минуло AIR_RAID_AUTO_OFF_HOURS годин
    або настала нова доба. Якщо підключено alerts.in.ua — не чіпає, бо стан бере з API."""
    if not STATE.get("air_raid_active") or ALERTS_API_TOKEN:
        return
    since = STATE.get("air_raid_since")
    expired = True  # тривога без позначки часу (залишилась зі старої версії) — вважаємо забутою
    if since:
        now = datetime.now(TZ)
        started = parse_iso(since)
        expired = (
            (now - started).total_seconds() >= AIR_RAID_AUTO_OFF_HOURS * 3600
            or started.date() != now.date()
        )
    if expired:
        await set_air_raid(context, False, source="timeout")


# ---------------- обробка кнопок ----------------

async def toast(query, text):
    """Спливаюче повідомлення на кнопці; помилки Telegram ігноруємо."""
    try:
        await query.answer(text, show_alert=True)
    except Exception:
        pass


async def on_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    ensure_today_reset()

    head, _, arg = data.partition(":")
    slot = "main"
    if head in SECOND_HEADS:
        slot = "second"
        head = SECOND_HEADS[head]
    sfx = "2" if slot == "second" else ""

    # реєструємо чат/гілку, якщо ще не зареєстровані (щоб фонові перевірки й тут працювали)
    if STATE["chat_id"] is None:
        STATE["chat_id"] = query.message.chat_id
        thread_id = getattr(query.message, "message_thread_id", None)
        STATE["thread_id"] = thread_id
        save_state(STATE)

    # якщо id закріпленого меню втрачено — підхоплюємо повідомлення, з якого натиснули кнопку
    # (але не нагадування про втому — вони не є меню)
    if STATE.get("menu_message_id") is None and not head.startswith("fatigue"):
        STATE["menu_message_id"] = query.message.message_id
        save_state(STATE)

    async def show_main():
        try:
            await query.edit_message_text(main_menu_text(), reply_markup=build_main_menu())
        except Exception as e:
            if "not modified" not in str(e).lower():
                raise

    if head == "back_main":
        await show_main()
        return

    if head == "alarm_on":
        await set_air_raid(context, True, source="manual")
        return

    if head == "alarm_off":
        await set_air_raid(context, False, source="manual")
        return

    if head == "menu_start":
        if get_session(slot):
            await toast(query, "Цей хантер вже активний.")
            await show_main()
            return
        title = "Хто починає хантерство? Обери зі списку:" if slot == "main" else "Хто буде другим хантером? Обери зі списку:"
        await query.edit_message_text(
            title,
            reply_markup=build_employee_menu("start_emp" + sfx, exclude=busy_names()),
        )
        return

    if head == "menu_transfer":
        if not get_session(slot):
            await toast(query, "Зараз немає активного Hunter.")
            await show_main()
            return
        await query.edit_message_text(
            "Кому передати хантерство?",
            reply_markup=build_employee_menu("transfer_emp" + sfx, exclude=busy_names()),
        )
        return

    if head == "menu_end":
        if not get_session(slot):
            await toast(query, "Зараз немає активного Hunter.")
            await show_main()
            return
        session, duration = do_end(slot)
        text = end_announcement(slot, session, duration)
        await query.edit_message_text(
            f"{text}\n\n{main_menu_text()}",
            reply_markup=build_main_menu(),
        )
        await announce(context, text + "\n" + random.choice(END_CHEERS), category="end")
        return

    if head == "start_emp":
        name = arg
        if get_session(slot):
            await toast(query, "Цей хантер вже активний.")
            await show_main()
            return
        if name in busy_names():
            await toast(query, f"{name} вже на хантерстві.")
            await show_main()
            return
        ts = do_start(slot, name)
        await query.edit_message_text(
            f"{start_announcement(slot, name, ts)}\n\n{main_menu_text()}",
            reply_markup=build_main_menu(),
        )
        await announce(context, start_announcement(slot, name, ts) + "\n" + random.choice(START_CHEERS), mention=name, category="start")
        return

    if head == "transfer_emp":
        name = arg
        if not get_session(slot):
            await toast(query, "Зараз немає активного Hunter.")
            await show_main()
            return
        if name in busy_names():
            await toast(query, f"{name} вже на хантерстві.")
            await show_main()
            return
        ts = do_transfer(slot, name)
        await query.edit_message_text(
            f"{transfer_announcement(slot, name, ts)}\n\n{main_menu_text()}",
            reply_markup=build_main_menu(),
        )
        await announce(context, transfer_announcement(slot, name, ts) + "\n" + random.choice(START_CHEERS), mention=name, category="start")
        return

    if head == "fatigue_ok":
        await query.edit_message_text("✅ Ок, продовжуємо! Гарної зміни 💪")
        return

    if head == "fatigue_transfer":
        if not get_session(slot):
            await query.edit_message_text("Hunter вже не активний.")
            return
        await query.edit_message_text(
            "Кому передати хантерство?",
            reply_markup=build_employee_menu("fatigue_transfer_emp" + sfx, exclude=busy_names()),
        )
        return

    if head == "fatigue_transfer_emp":
        name = arg
        if not get_session(slot):
            await query.edit_message_text("Hunter вже не активний.")
            return
        if name in busy_names():
            await toast(query, f"{name} вже на хантерстві.")
            return
        ts = do_transfer(slot, name)
        await query.edit_message_text(transfer_announcement(slot, name, ts))
        await announce(context, transfer_announcement(slot, name, ts) + "\n" + random.choice(START_CHEERS), mention=name, category="start")
        await ensure_pinned_menu(context)
        return

    if head == "menu_settings":
        await query.edit_message_text("⚙️ Налаштування:", reply_markup=build_settings_menu())
        return

    if head == "settings_sethunters":
        STATE["pending_input"] = {"type": "sethunters", "chat_id": query.message.chat_id}
        save_state(STATE)
        await query.edit_message_text(
            "Напиши розклад хантерів на сьогодні (будь-який текст), наприклад:\n"
            "«12:00-15:00 Іван, 15:00-18:00 Олена»\n\n"
            "❗️ДАЙ ВІДПОВІДЬ (Reply) на це повідомлення з текстом розкладу — "
            "просто довге натискання на нього → «Відповісти», інакше Telegram "
            "може не передати повідомлення боту."
        )
        return

    if head == "settings_activity":
        STATE["pending_input"] = {"type": "activity", "chat_id": query.message.chat_id}
        save_state(STATE)
        await query.edit_message_text(
            "Напиши, яка зараз проходить активність/акція.\n\n"
            "❗️ДАЙ ВІДПОВІДЬ (Reply) на це повідомлення з текстом — "
            "довге натискання на нього → «Відповісти»."
        )
        return

    if head == "settings_interval":
        await query.edit_message_text(
            f"Поточний інтервал перевірки: кожні {STATE['interval_hours']} год.\nОбери новий:",
            reply_markup=build_interval_menu(),
        )
        return

    if head == "interval_set":
        hours = float(arg)
        STATE["interval_hours"] = hours
        save_state(STATE)
        await query.edit_message_text(
            f"✅ Інтервал перевірки: кожні {hours} год\n\n{main_menu_text()}",
            reply_markup=build_main_menu(),
        )
        return


async def on_text_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Ловить текст, коли бот щойно запитав дані через кнопку налаштувань."""
    pending = STATE.get("pending_input")
    if not pending:
        return
    if update.effective_chat.id != pending.get("chat_id"):
        return
    text = update.message.text.strip()

    if pending["type"] == "sethunters":
        ensure_today_reset()
        STATE["hunters_schedule_text"] = text
        STATE["schedule_sent_date"] = None
        STATE["last_missing_alert"] = None
        STATE["hunter_done_today"] = False
        STATE["pending_input"] = None
        save_state(STATE)
        await update.message.reply_text(f"✅ Розклад збережено:\n{text}")
        await ensure_pinned_menu(context)
        await maybe_admin_home(update)
        return

    if pending["type"] == "activity":
        STATE["activity_text"] = text
        STATE["pending_input"] = None
        save_state(STATE)
        await update.message.reply_text(f"✅ Активність оновлено: {text}")
        await ensure_pinned_menu(context)
        await maybe_admin_home(update)
        return

    if not is_owner(update):
        return  # цілі й підказки задає лише керівник

    if pending["type"] == "goals":
        goals, bad = parse_goals(text, datetime.now(TZ).date())
        if not goals:
            await update.message.reply_text(
                "Не знайшов жодного рядка з датою і сумою 🤔 Приклад:\n14.12 45000\n15.12 52 000"
            )
            return
        stored = STATE.setdefault("goals", {})
        stored.update(goals)
        oldest = (datetime.now(TZ).date() - timedelta(days=60)).isoformat()
        for d in [d for d in stored if d < oldest]:
            del stored[d]  # давні цілі не накопичуємо
        STATE["pending_input"] = None
        save_state(STATE)
        days = sorted(goals)
        msg = (f"✅ Збережено цілей: {len(goals)} "
               f"({date.fromisoformat(days[0]):%d.%m}–{date.fromisoformat(days[-1]):%d.%m}).")
        if bad:
            msg += "\n\n⚠️ Не зрозумів рядки:\n" + "\n".join(f"• {b}" for b in bad[:10])
        await update.message.reply_text(msg)
        await ensure_pinned_menu(context)
        await maybe_admin_home(update)
        return

    if pending["type"] == "tips":
        tips = [re.sub(r"^\s*(?:\d+[.)]|[-•*])\s*", "", line).strip()[:300] for line in text.splitlines()]
        tips = [t for t in tips if t]
        STATE["tips"] = tips
        STATE["tip_idx"] = 0
        STATE["pending_input"] = None
        save_state(STATE)
        await update.message.reply_text(f"✅ Збережено підказок: {len(tips)}.")
        await maybe_admin_home(update)
        return


# ---------------- callback (кнопка "я на місці") ----------------

async def on_checkin_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    slot = "second" if query.data == "checkin2" else "main"
    session = get_session(slot)
    if session:
        pending = session.get("pending_checkin") or {}
        if not pending or pending.get("employee") != session["employee"]:
            # питання вже підтверджене (повторне натискання) або старе — бали не нараховуємо
            await edit_query(query, f"✅ {session['employee']} вже на зміні, все підтверджено.")
            return
        session["last_check_in"] = now_iso()
        session["pending_checkin"] = None
        st = session.setdefault("stats", {}).setdefault(session["employee"], {"sent": 0, "ok": 0})
        st["ok"] += 1
        p = person(session["employee"])
        if not pending.get("alerted"):  # запізніле підтвердження серію не продовжує
            p["streak"] += 1
            p["best_streak"] = max(p["best_streak"], p["streak"])
        save_state(STATE)
        streak = f" 🔥 Серія: {p['streak']}" if p["streak"] >= 3 else ""
        await edit_query(
            query,
            f"✅ Підтверджено: {session['employee']} на місці й проінформував(ла) покупців.\n"
            f"{random.choice(CONFIRM_CHEERS)}{streak}",
        )
        if pending.get("alerted"):
            # група вже отримала попередження — повідомляємо, що все гаразд
            await announce(context, f"✅ {session['employee']} підтвердив(ла), що на місці.", mention=session["employee"])
    else:
        await edit_query(query, "Hunter вже не активний.")


# ---------------- реєстрація працівників (для тегів і опитувань) ----------------

def first_name(full):
    """«Балема Владислав» -> «Владислав» (у списку спочатку прізвище)."""
    parts = full.split()
    return parts[-1] if parts else full


def is_owner(update: Update) -> bool:
    return is_owner_id(update.effective_user.id)


def build_register_menu(user_id):
    users = STATE["users"]
    rows, row = [], []
    for name in STATE["employees"]:
        if users.get(name) == user_id:
            mark = "✅ "
        elif name in users:
            mark = "🔒 "
        else:
            mark = ""
        row.append(InlineKeyboardButton(mark + name, callback_data=f"reg:{name}"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    return InlineKeyboardMarkup(rows)


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """У особистих — реєстрація працівника, у групі — довідка."""
    if update.effective_chat.type == "private":
        await cmd_register(update, context)
    else:
        await cmd_help(update, context)


async def cmd_register(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_chat.type != "private":
        await update.message.reply_text(
            "Реєстрація — в особистих повідомленнях: відкрий чат зі мною, натисни Start і обери себе зі списку."
        )
        return
    await update.message.reply_text(
        "Привіт! 👋 Обери себе зі списку — після цього я зможу тегати тебе в групі "
        "та надсилати короткий опитувальник після твоєї зміни хантера.\n\n"
        "✅ — це ти, 🔒 — ім'я вже закріплене за іншою людиною.",
        reply_markup=build_register_menu(update.effective_user.id),
    )


async def on_register_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    name = query.data.partition(":")[2]
    uid = query.from_user.id
    if name not in STATE["employees"]:
        await query.answer("Такого працівника немає в списку.", show_alert=True)
        return
    holder = STATE["users"].get(name)
    if holder and holder != uid:
        await query.answer("Це ім'я вже закріплене за іншою людиною. Напиши керівнику.", show_alert=True)
        return
    await query.answer()
    for n, u in list(STATE["users"].items()):
        if u == uid and n != name:
            del STATE["users"][n]
    STATE["users"][name] = uid
    # опитування за останню добу, які не вдалось доставити, відправимо тепер
    now = datetime.now(TZ)
    for s in STATE["surveys"].values():
        if (s["employee"] == name and s["status"] == "undelivered"
                and (now - parse_iso(s["end"])).total_seconds() < 24 * 3600):
            s["status"] = "queued"
    save_state(STATE)
    await query.edit_message_text(
        f"✅ Готово, {name}! Тепер я тегатиму тебе в групі й надсилатиму опитування після зміни.\n\n"
        f"Обрав не те ім'я — просто натисни /register ще раз.",
    )


async def cmd_myid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"Твій Telegram ID: {update.effective_user.id}\n"
        f"Щоб отримувати тижневий звіт — задай його у Railway як змінну OWNER_ID "
        f"і натисни Start у чаті зі мною."
    )


async def cmd_who(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Для керівника: хто вже зареєстрований, а хто ні."""
    if not is_owner(update):
        return
    await update.message.reply_text(who_text())


async def cmd_unreg(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Для керівника: відв'язати працівника, щоб він міг зареєструватись заново."""
    if not is_owner(update):
        return
    name = " ".join(context.args).strip()
    if name in STATE["users"]:
        del STATE["users"][name]
        save_state(STATE)
        await update.message.reply_text(f"🗑 {name} відв'язано. Може зареєструватись знову через /register.")
    else:
        await update.message.reply_text("Використання: /unreg Прізвище Ім'я (як у списку працівників).")


# ---------------- опитування після зміни ----------------

def survey_text(s, q):
    """q — номер питання, з 1."""
    span = f"{fmt_time(s['start'])}–{fmt_time(s['end'])}"
    if q == 1:
        head = (
            f"Привіт, {first_name(s['employee'])}! 👋 Твоя зміна завершена ({span}). "
            f"Оціни її та дай відповіді на питання.\n\n"
        )
    else:
        head = f"Зміна {span}\n\n"
    question = SURVEY_QUESTIONS[q - 1][0]
    if q == 3:
        question += f"\n«{STATE['activity_text']}»"
    return f"{head}{q}/{len(SURVEY_QUESTIONS)}. {question}"


def survey_markup(s, q):
    options = SURVEY_QUESTIONS[q - 1][1]
    row = [
        InlineKeyboardButton(opt, callback_data=f"sv:{s['id']}:{q}:{i}")
        for i, opt in enumerate(options)
    ]
    return InlineKeyboardMarkup([row])


async def survey_dispatch(context: ContextTypes.DEFAULT_TYPE):
    """Раз на 30 сек розсилає опитування, які стоять у черзі, у приватні повідомлення."""
    changed = False
    for s in list(STATE["surveys"].values()):
        if s["status"] != "queued":
            continue
        changed = True
        name = s["employee"]
        uid = STATE["users"].get(name)
        if uid:
            try:
                await context.bot.send_message(
                    chat_id=uid, text=survey_text(s, 1), reply_markup=survey_markup(s, 1)
                )
                s["status"] = "sent"
                s["user_id"] = uid
                s["sent_at"] = now_iso()
                save_state(STATE)
                continue
            except Exception as e:
                log.warning("Не вдалось надіслати опитування %s: %s", name, e)
        s["status"] = "undelivered"
        save_state(STATE)
        await announce(
            context,
            f"📩 {name}, не можу надіслати тобі опитування по зміні. "
            f"Відкрий чат зі мною, натисни Start і обери себе зі списку (/register) — "
            f"опитування прийде одразу.",
            mention=name,
        )
    if changed:
        save_state(STATE)


async def on_survey_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    try:
        _, sid, q, idx = query.data.split(":")
        q, idx = int(q), int(idx)
    except ValueError:
        await query.answer()
        return
    s = STATE["surveys"].get(sid)
    if (not s or s["status"] != "sent" or query.from_user.id != s.get("user_id")
            or q != len(s["answers"]) + 1 or q > len(SURVEY_QUESTIONS)
            or not 0 <= idx < len(SURVEY_QUESTIONS[q - 1][1])):
        await query.answer()  # повторне натискання або чуже опитування
        return
    await query.answer()
    s["answers"][str(q)] = idx
    if q < len(SURVEY_QUESTIONS):
        save_state(STATE)
        await query.edit_message_text(survey_text(s, q + 1), reply_markup=survey_markup(s, q + 1))
        return
    s["status"] = "done"
    s["answered_at"] = now_iso()
    save_state(STATE)
    await query.edit_message_text("Дякую! ✅ Відповіді записано. Гарного дня 💪")


# ---------------- тижневий звіт ----------------

def survey_flags(s):
    """Підозрілі розбіжності у відповідях — щоб керівник міг уточнити в людини."""
    a = s["answers"]
    flags = []
    if len(a) >= 2 and Q2_LOW[a["2"]] > Q1_HIGH[a["1"]]:
        flags.append("покупок більше, ніж розмов")
    if a.get("1") == 0 and s["minutes"] >= 180:
        flags.append(f"0 розмов за {fmt_duration(s['minutes'] * 60)}")
    return flags


def survey_line(s):
    day = WEEKDAYS[parse_iso(s["start"]).weekday()]
    head = f"{day} {fmt_time(s['start'])}–{fmt_time(s['end'])} {s['employee']}"
    if s["status"] == "done":
        a = s["answers"]
        opts = [SURVEY_QUESTIONS[i][1][a[str(i + 1)]] for i in range(len(SURVEY_QUESTIONS))]
        line = f"• {head}: розмов {opts[0]} · покупок {opts[1]} · про акцію {opts[2]} · оцінка {opts[3]}/5"
        flags = survey_flags(s)
        if flags:
            line += " ⚠️ " + "; ".join(flags)
        return line
    if s["status"] == "undelivered":
        return f"• {head}: 📭 опитування не доставлено (не зареєстрований у боті)"
    return f"• {head}: ⏳ без відповіді"


def build_report(start, end):
    """Текст звіту за період [start, end)."""
    segs = [g for g in STATE["segments"] if start <= parse_iso(g["start"]) < end]
    surveys = sorted(
        (s for s in STATE["surveys"].values() if start <= parse_iso(s["start"]) < end),
        key=lambda s: s["start"],
    )
    title = f"📊 Звіт Hunter J087: {start:%d.%m}–{(end - timedelta(seconds=1)):%d.%m}"
    if not segs:
        return title + "\n\nЗа цей період хантерства не було."

    total_min = sum(g["minutes"] for g in segs)
    days = {parse_iso(g["start"]).date() for g in segs}
    span_days = max(1, round((end - start).total_seconds() / 86400))

    checks = checkin_stats(start, end)

    per = {}
    for g in segs:
        p = per.setdefault(g["employee"], {"min": 0, "n": 0})
        p["min"] += g["minutes"]
        p["n"] += 1
    sv_per = {}
    for s in surveys:
        p = sv_per.setdefault(s["employee"], {"all": 0, "done": 0})
        p["all"] += 1
        p["done"] += s["status"] == "done"

    lines = [
        title,
        "",
        f"Хантерство: {fmt_duration(total_min * 60)} · відрізків зміни: {len(segs)} · "
        f"днів із хантером: {len(days)} з {span_days}",
        "",
        "По людях:",
    ]
    for emp, p in sorted(per.items(), key=lambda kv: -kv[1]["min"]):
        extra = []
        c = checks.get(emp)
        if c and c["sent"]:
            extra.append(f"«ти на місці?» {c['ok']}/{c['sent']}")
            if c["missed"]:
                extra.append(f"⚠️ не підтвердив(ла) вчасно: {c['missed']}")
        sp = sv_per.get(emp)
        if sp:
            extra.append(f"опитування {sp['done']}/{sp['all']}")
        tail = (" · " + " · ".join(extra)) if extra else ""
        lines.append(f"• {emp} — {fmt_duration(p['min'] * 60)} ({p['n']} відр.){tail}")

    if surveys:
        done = sum(s["status"] == "done" for s in surveys)
        lines += ["", f"Опитування після зміни (від {SURVEY_MIN_MINUTES // 60} год): "
                      f"відповіли {done} з {len(surveys)}"]
        shown = surveys[:30]
        lines += [survey_line(s) for s in shown]
        if len(surveys) > len(shown):
            lines.append(f"… і ще {len(surveys) - len(shown)}")
    else:
        lines += ["", f"Опитувань не було (відрізків зміни від {SURVEY_MIN_MINUTES // 60} год не набралось)."]
    return "\n".join(lines)


async def send_report(context: ContextTypes.DEFAULT_TYPE, start, end, chat_id=None) -> bool:
    target = chat_id or (int(OWNER_ID) if OWNER_ID.isdigit() else None)
    if not target:
        return False
    text = build_report(start, end)
    try:
        # Telegram ліміт — 4096 символів на повідомлення
        while text:
            cut = len(text) if len(text) <= 3900 else text.rfind("\n", 0, 3900)
            cut = cut if cut > 0 else 3900
            await context.bot.send_message(chat_id=target, text=text[:cut])
            text = text[cut:].lstrip("\n")
        return True
    except Exception as e:
        log.warning("Не вдалось надіслати звіт (чи натиснув власник Start у боті?): %s", e)
        return False


async def cmd_report(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Для керівника: звіт за останні 7 днів, коли потрібно."""
    if not is_owner(update):
        return
    now = datetime.now(TZ)
    await send_report(context, now - timedelta(days=7), now, chat_id=update.effective_chat.id)


async def weekly_report_job(context: ContextTypes.DEFAULT_TYPE):
    """У понеділок після 09:30 надсилає власнику звіт за минулий тиждень (раз на тиждень).
    Перевірка щопівгодини, тому якщо бот був вимкнений у понеділок — звіт прийде, щойно ввімкнеться."""
    if not OWNER_ID:
        return
    now = datetime.now(TZ)
    monday = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    key = monday.strftime("%Y-%m-%d")
    if STATE.get("last_report_week") is None:
        # перший запуск після оновлення — не шлемо порожній звіт, чекаємо понеділок
        STATE["last_report_week"] = key
        save_state(STATE)
        return
    if STATE["last_report_week"] == key or now < monday.replace(hour=9, minute=30):
        return
    if await send_report(context, monday - timedelta(days=7), monday):
        STATE["last_report_week"] = key
        save_state(STATE)


# ---------------- статистика, медалі, хантер тижня ----------------

def checkin_stats(start=None, end=None):
    """{працівник: {"sent", "ok", "missed"}} — «ти на місці?» із завершених і активних змін
    (за період, у який зміна почалась; без періоду — за весь час)."""
    sessions = list(STATE["log"]) + [s for _, s in active_sessions()]
    out = {}
    for sess in sessions:
        if start is not None and not (start <= parse_iso(sess["start_time"]) < end):
            continue
        for emp, st in sess.get("stats", {}).items():
            c = out.setdefault(emp, {"sent": 0, "ok": 0, "missed": 0})
            c["sent"] += st.get("sent", 0)
            c["ok"] += st.get("ok", 0)
            c["missed"] += st.get("missed", 0)
    return out


def person_stats(name, start=None, end=None, checks=None):
    """Показники працівника за період (або за весь час) і бали «Хантера тижня»."""
    def inside(iso):
        return start is None or start <= parse_iso(iso) < end
    segs = [g for g in STATE["segments"] if g["employee"] == name and inside(g["start"])]
    if checks is None:
        checks = checkin_stats(start, end)
    c = checks.get(name, {"sent": 0, "ok": 0, "missed": 0})
    surveys = 0
    talks = sales = promo = 0.0
    for s in STATE["surveys"].values():
        if s["employee"] != name or s["status"] != "done" or not inside(s["start"]):
            continue
        surveys += 1
        if survey_flags(s):
            continue  # відповіді не сходяться — у бали не йдуть
        a = s["answers"]
        talks += Q_MID[1][a["1"]]
        sales += Q_MID[2][a["2"]]
        promo += Q_MID[3][a["3"]]
    minutes = sum(g["minutes"] for g in segs)
    pp = STATE.get("people", {}).get(name, {})
    st = {
        "shifts": len(segs),
        "hours": minutes / 60,
        "longest": max((g["minutes"] for g in segs), default=0) / 60,
        "weekend": sum(parse_iso(g["start"]).weekday() >= 5 for g in segs),
        "sent": c["sent"], "ok": c["ok"], "missed": c["missed"],
        "surveys": surveys, "talks": talks, "sales": sales, "promo": promo,
        "streak": pp.get("streak", 0), "best_streak": pp.get("best_streak", 0),
        "hw_wins": sum(h["name"] == name for h in STATE.get("hunter_week_history", [])),
    }
    st["score"] = round(
        st["hours"] * SCORE_HOUR + c["ok"] * SCORE_OK + c["missed"] * SCORE_MISSED
        + surveys * SCORE_SURVEY + talks * SCORE_Q[1] + sales * SCORE_Q[2] + promo * SCORE_Q[3]
    )
    return st


SCORE_RULES = (
    f"Бали тижня: {SCORE_HOUR} за годину в залі, +{SCORE_OK} за кожне «так, на місці», "
    f"{SCORE_MISSED} за непідтверджене, +{SCORE_SURVEY} за заповнене опитування "
    f"і ще трохи — за розмови, покупки й «про акцію» з опитування."
)


def fmt_metric(v):
    return str(int(v)) if v >= 10 or float(v).is_integer() else f"{v:.1f}"


def week_bounds(now=None):
    """Понеділок 00:00 поточного тижня."""
    now = now or datetime.now(TZ)
    return (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)


def week_ranking(start, end):
    """[(працівник, показники), ...] за тиждень, від найбільших балів."""
    names = {g["employee"] for g in STATE["segments"] if start <= parse_iso(g["start"]) < end}
    checks = checkin_stats(start, end)
    rows = [(n, person_stats(n, start, end, checks)) for n in names]
    rows.sort(key=lambda r: (-r[1]["score"], -r[1]["hours"], r[0]))
    return rows


def hunter_week_text(start, end, rows, with_tag=True):
    period = f"{start:%d.%m}–{(end - timedelta(seconds=1)):%d.%m}"
    win, st = rows[0]
    who = tag(win) if with_tag else html.escape(win)
    lines = [
        f"🏆 Хантер тижня ({period}): {who}!",
        f"{fmt_duration(st['hours'] * 3600)} у залі · ✅ «на місці» {st['ok']}/{st['sent']} · {st['score']} балів",
        "",
        "Топ тижня:",
    ]
    places = ["🥇", "🥈", "🥉"]
    for i, (n, s) in enumerate(rows[:5]):
        mark = places[i] if i < len(places) else "▫️"
        lines.append(f"{mark} {html.escape(n)} — {s['score']} б. ({fmt_duration(s['hours'] * 3600)})")
    lines += ["", "Дякуємо всім за зміни! 👏 Свої бали й медалі — команда /me"]
    return "\n".join(lines)


async def hunter_week_job(context: ContextTypes.DEFAULT_TYPE):
    """Щопонеділка після 10:00 оголошує в групі хантера тижня за минулий тиждень."""
    if STATE["chat_id"] is None:
        return
    now = datetime.now(TZ)
    monday = week_bounds(now)
    key = monday.strftime("%Y-%m-%d")
    if STATE.get("last_hunter_week") is None:
        STATE["last_hunter_week"] = key  # перший запуск — чекаємо наступний понеділок
        save_state(STATE)
        return
    if STATE["last_hunter_week"] == key or now < monday.replace(hour=10):
        return
    start = monday - timedelta(days=7)
    rows = week_ranking(start, monday)
    STATE["last_hunter_week"] = key
    if rows:
        STATE.setdefault("hunter_week_history", []).append(
            {"week": start.strftime("%Y-%m-%d"), "name": rows[0][0], "score": rows[0][1]["score"]}
        )
        STATE["hunter_week_history"] = STATE["hunter_week_history"][-200:]
    fresh = press_medals_for_week(start, monday, rows) if STATE.get("press_medals_on", True) else {}
    save_state(STATE)
    if rows:
        await send_rich(context, hunter_week_text(start, monday, rows), category="week")
    if fresh:
        await send_rich(context, press_medals_text(start, monday, fresh), category="pressmedal")


def press_medals_for_week(start, end, rows):
    """Видає «медалі від преса» за тиждень. Повертає {працівник: [(медаль, пояснення), ...]}."""
    by_id = {m[0]: m for m in PRESS_MEDALS}
    out = {}

    def give(name, mid, why):
        cnt = STATE.setdefault("press_awards", {}).setdefault(name, {})
        cnt[mid] = cnt.get(mid, 0) + 1
        out.setdefault(name, []).append((by_id[mid], why))

    for name, st in rows:
        if st["missed"] >= 3:
            give(name, "fav", f"не підтвердив(ла) «ти на місці?» {st['missed']} рази")
        if st["sent"] >= 3 and st["ok"] * 2 < st["sent"]:
            give(name, "ghost", f"підтвердив(ла) лише {st['ok']} з {st['sent']}")
    if len(rows) >= 2:
        name, st = min(rows, key=lambda r: (r[1]["hours"], r[0]))
        if st["hours"] < 3:
            give(name, "sleepy", f"лише {fmt_duration(st['hours'] * 3600)} у залі за тиждень")
    checks = checkin_stats()
    for name in sorted(all_people()):
        total = checks.get(name, {}).get("missed", 0)
        if total >= 10 and not STATE.get("press_awards", {}).get(name, {}).get("bales"):
            give(name, "bales", f"уже {total} непідтверджених за весь час")
    return out


def press_medals_text(start, end, fresh):
    period = f"{start:%d.%m}–{(end - timedelta(seconds=1)):%d.%m}"
    lines = [f"🟨 <b>Медалі від преса</b> за {period}", "Прес усе бачив 👀", ""]
    for name, items in fresh.items():
        for m, why in items:
            lines.append(f"{m[1]} {tag(name)} — «{m[2]}»: {html.escape(why)}")
    lines += ["", "Прес знає, що робити з такими хантерами 😈",
              "Не хочеш його медалей — тисни «на місці» і хантер на повну 💪"]
    return "\n".join(lines)


def all_people():
    return set(STATE["employees"]) | {g["employee"] for g in STATE["segments"]}


async def medals_job(context: ContextTypes.DEFAULT_TYPE):
    """Раз на хвилину видає нові медалі й вітає в групі. При першому запуску
    вже зароблені медалі видаються тихо (без потоку привітань)."""
    awards = STATE.setdefault("awards", {})
    checks = checkin_stats()
    fresh = {}
    for name in sorted(all_people()):
        st = person_stats(name, checks=checks)
        got = awards.get(name, {})
        for m in MEDALS:
            if m[0] not in got and st[m[4]] >= m[5]:
                awards.setdefault(name, {})[m[0]] = today_str()
                fresh.setdefault(name, []).append(m)
    if not STATE.get("medals_ready"):
        STATE["medals_ready"] = True
        save_state(STATE)
        return
    if not fresh:
        return
    save_state(STATE)
    if STATE["chat_id"] is None:
        return
    for name, ms in fresh.items():
        if len(ms) == 1:
            m = ms[0]
            text = f"🎖 {tag(name)} отримує медаль {m[1]} «{m[2]}» — {html.escape(m[3])}!\nВітаємо! 👏"
        else:
            items = "\n".join(f"{m[1]} «{m[2]}» — {html.escape(m[3])}" for m in ms)
            text = f"🎖 {tag(name)} отримує нові медалі:\n{items}\nВітаємо! 👏"
        await send_rich(context, text, category="medal")


def find_name(user_id):
    for n, u in STATE.get("users", {}).items():
        if u == user_id:
            return n
    return None


def me_text(name):
    now = datetime.now(TZ)
    wk = person_stats(name, week_bounds(now), now + timedelta(seconds=1))
    al = person_stats(name)
    got = STATE.get("awards", {}).get(name, {})
    have = [m for m in MEDALS if m[0] in got]
    lines = [
        f"👤 {name}",
        "",
        f"📅 Цей тиждень: {fmt_duration(wk['hours'] * 3600)} у залі · змін: {wk['shifts']} · балів: {wk['score']}",
        f"📈 Усього: {fmt_duration(al['hours'] * 3600)} · змін: {al['shifts']}",
        f"✅ «Ти на місці?»: {al['ok']}/{al['sent']} · 🔥 серія {al['streak']} (рекорд {al['best_streak']})",
        f"📝 Опитувань заповнено: {al['surveys']}",
        "",
        f"🏅 Медалі ({len(have)}/{len(MEDALS)}):",
    ]
    lines += [f"{m[1]} {m[2]}" for m in have] or ["поки немає — все попереду 💪"]
    todo = [m for m in MEDALS if m[0] not in got]
    todo.sort(key=lambda m: -min(1, al[m[4]] / m[5]))
    if todo:
        lines += ["", "🔜 Найближчі:"]
        lines += [f"{m[1]} {m[2]} — {m[3]} ({fmt_metric(al[m[4]])}/{m[5]})" for m in todo[:3]]
    pa = STATE.get("press_awards", {}).get(name, {})
    if pa:
        lines += ["", "🟨 Від преса:"]
        lines += [f"{m[1]} {m[2]} ×{pa[m[0]]}" for m in PRESS_MEDALS if pa.get(m[0])]
    lines += ["", SCORE_RULES]
    return "\n".join(lines)


async def cmd_me(update: Update, context: ContextTypes.DEFAULT_TYPE):
    name = find_name(update.effective_user.id)
    if not name:
        await update.message.reply_text(
            "Я тебе ще не знаю 🙂 Напиши мені в особисті /register і обери себе зі списку."
        )
        return
    await update.message.reply_text(me_text(name))


# ---------------- цілі по виторгу ----------------

DATE_RX = re.compile(r"(\d{4})-(\d{1,2})-(\d{1,2})|(\d{1,2})[./](\d{1,2})(?:[./](\d{2,4}))?")


def parse_amount(text):
    """«45 000», «45000,00», «52.5 тис» -> число."""
    low = text.lower()
    t = text.replace("\u00a0", "").replace("\u202f", "").replace(" ", "")
    m = re.search(r"\d[\d.,]*", t)
    if not m:
        return None
    num = m.group(0).rstrip(".,")
    if "," in num and "." in num:
        if num.rfind(",") > num.rfind("."):
            num = num.replace(".", "").replace(",", ".")
        else:
            num = num.replace(",", "")
    else:
        for sep in (",", "."):
            if sep in num:
                tail = num.rpartition(sep)[2]
                decimal = num.count(sep) == 1 and len(tail) in (1, 2)
                num = num.replace(sep, ".") if decimal else num.replace(sep, "")
    try:
        value = float(num)
    except ValueError:
        return None
    if "тис" in low or re.search(r"\d\s*[kк]\b", low):
        value *= 1000
    return value


def parse_goals(text, today):
    """Рядки «дата сума» -> ({"YYYY-MM-DD": сума}, [незрозумілі рядки])."""
    goals, bad = {}, []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or not re.search(r"\d", line):
            continue  # порожні рядки й заголовки таблиці пропускаємо
        m = DATE_RX.search(line)
        if not m:
            bad.append(line)
            continue
        try:
            if m.group(1):
                d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            else:
                day, month, y = int(m.group(4)), int(m.group(5)), m.group(6)
                if y:
                    year = int(y) + (2000 if len(y) == 2 else 0)
                else:
                    year = today.year
                    if date(year, month, day) < today - timedelta(days=60):
                        year += 1  # «05.01» у грудні — це вже наступний рік
                d = date(year, month, day)
        except ValueError:
            bad.append(line)
            continue
        amount = parse_amount(line[m.end():])
        if not amount or amount <= 0:
            bad.append(line)
            continue
        goals[d.isoformat()] = int(round(amount))
    return goals, bad


# ---------------- адмін-меню (особисті повідомлення керівника) ----------------

def is_owner_id(user_id):
    if OWNER_ID:
        return str(user_id) == OWNER_ID
    # тестовий запуск без OWNER_ID: керівник — той, хто першим написав боту /admin
    return DEMO and STATE.get("demo_owner") == user_id


def admin_home_text():
    today = today_str()
    future = sorted(d for d in STATE.get("goals", {}) if d >= today)
    till = f"цілі задані до {date.fromisoformat(future[-1]):%d.%m}" if future else "цілей наперед немає"
    media_n = sum(len(v) for v in STATE.get("media", {}).values()) + sum(len(builtin_media(c)) for c in MEDIA_CATEGORIES)
    return (
        "🛠 Адмін-меню Hunter J087\n\n"
        f"{goal_line() or '🎯 На сьогодні ціль не задана'}\n"
        f"📅 {till}\n"
        f"🎞 Гіфок і картинок: {media_n}\n"
        f"💡 Підказок до акції: {len(STATE.get('tips') or [])}\n"
        f"📝 Активність: {STATE['activity_text']}"
    )


def admin_home_markup():
    B = InlineKeyboardButton
    return InlineKeyboardMarkup([
        [B("🎯 Цілі по виторгу", callback_data="adm:goals")],
        [B("🎞 Гіфки та картинки", callback_data="adm:media")],
        [B("💡 Підказки до акції", callback_data="adm:tips")],
        [B("🏆 Хантер тижня", callback_data="adm:week"), B("🏅 Медалі", callback_data="adm:medals")],
        [B("📝 Активність", callback_data="adm:activity"), B("📋 Розклад на сьогодні", callback_data="adm:schedule")],
        [B("👥 Хто зареєстрований", callback_data="adm:who"), B("📊 Звіт за 7 днів", callback_data="adm:report")],
    ])


def who_text():
    users = STATE["users"]
    done = [n for n in STATE["employees"] if n in users]
    todo = [n for n in STATE["employees"] if n not in users]
    return (
        f"✅ Зареєстровані ({len(done)}):\n" + ("\n".join(f"• {n}" for n in done) or "—")
        + f"\n\n⏳ Ще ні ({len(todo)}):\n" + ("\n".join(f"• {n}" for n in todo) or "—")
    )


def goals_text():
    today = datetime.now(TZ).date()
    goals = STATE.get("goals", {})
    upcoming = sorted(d for d in goals if d >= today.isoformat())
    lines = ["🎯 Цілі по виторгу", ""]
    if not upcoming:
        lines.append("Цілей на сьогодні й наперед немає.")
    for d in upcoming[:14]:
        dd = date.fromisoformat(d)
        lines.append(f"{WEEKDAYS[dd.weekday()]} {dd:%d.%m} — {fmt_money(goals[d])}")
    if len(upcoming) > 14:
        lines.append(f"… і ще {len(upcoming) - 14} дн. (до {date.fromisoformat(upcoming[-1]):%d.%m})")
    lines += ["", "Ціль на сьогодні бот надсилає в групу зранку (9:00) і разом із розкладом хантерів (12:00), "
                  "а ще показує її в закріпленому меню."]
    return "\n".join(lines)


GOALS_HELP = (
    "Надішли цілі одним повідомленням — кожен день з нового рядка: дата і сума. Наприклад:\n\n"
    "14.12 45000\n15.12 52 000\n16.12.2026 48500\n\n"
    "Можна просто скопіювати два стовпці (дата і сума) з Excel чи Google Таблиці. "
    "Нові цифри додаються до збережених; якщо дата вже була — ціль замінюється."
)


def medals_overview():
    awards = STATE.get("awards", {})
    lines = ["🏅 Медалі", ""]
    for m in MEDALS:
        holders = [first_name(n) for n in sorted(awards) if m[0] in awards[n]]
        lines.append(f"{m[1]} {m[2]} — {m[3]}")
        lines.append(f"    {', '.join(holders) if holders else '—'}")
    pa = STATE.get("press_awards", {})
    on = STATE.get("press_medals_on", True)
    lines += ["", f"🟨 Медалі від преса (щопонеділка, {'увімкнено' if on else 'вимкнено'}):"]
    for m in PRESS_MEDALS:
        holders = [f"{first_name(n)} ×{pa[n][m[0]]}" for n in sorted(pa) if pa[n].get(m[0])]
        lines.append(f"{m[1]} {m[2]} — {m[3]}")
        lines.append(f"    {', '.join(holders) if holders else '—'}")
    return "\n".join(lines)


def medals_intro_html():
    awards = STATE.get("awards", {})
    lines = [
        "🏅 <b>У хантерства тепер є медалі!</b>",
        "Бот сам видає їх за зміни, години в залі, вчасні «так, на місці» та опитування. Ось вони:",
        "",
    ]
    lines += [f"{m[1]} <b>{m[2]}</b> — {html.escape(m[3])}" for m in MEDALS]
    leaders = sorted(((len(v), n) for n, v in awards.items() if v), reverse=True)[:5]
    if leaders:
        lines += ["", "Вже мають найбільше:"]
        lines += [f"• {html.escape(n)} — {k}" for k, n in leaders]
    if STATE.get("press_medals_on", True):
        lines += ["", "А тим, хто хантерить абияк, щопонеділка дістаються 🟨 <b>медалі від преса</b>:"]
        lines += [f"{m[1]} <b>{m[2]}</b> — {html.escape(m[3])}" for m in PRESS_MEDALS]
    lines += ["", "А щопонеділка — 🏆 «Хантер тижня». Свої медалі й бали — команда /me"]
    return "\n".join(lines)


def media_markup(cat):
    B = InlineKeyboardButton
    off = cat in STATE.get("builtin_off", [])
    return InlineKeyboardMarkup([
        [B("🧩 Вбудовані: вимкнено — увімкнути" if off else "🧩 Вбудовані: увімкнено — вимкнути",
           callback_data=f"adm:mbuilt:{cat}")],
        [B("👀 Переглянути", callback_data=f"adm:mshow:{cat}"),
         B("🗑 Очистити", callback_data=f"adm:mclear:{cat}")],
        [B("✅ Готово", callback_data="adm:media")],
    ])


def media_cat_text(cat):
    n = len(STATE.get("media", {}).get(cat) or [])
    b = len(builtin_media(cat))
    return (
        f"{MEDIA_CATEGORIES[cat]}: вбудованих анімацій {b}, твоїх {n}.\n\n"
        "Надсилай мені сюди гіфки, картинки, відео чи стікери (можна пересилати з інших чатів) — "
        "кожну збережу в цю категорію.\nКоли закінчиш — натисни «✅ Готово»."
    )


async def maybe_admin_home(update: Update):
    """Після введення даних в адмін-чаті — знову показує адмін-меню."""
    if update.effective_chat.type == "private" and is_owner(update):
        await update.message.reply_text(admin_home_text(), reply_markup=admin_home_markup())


async def cmd_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if DEMO and not OWNER_ID and not STATE.get("demo_owner") and update.effective_chat.type == "private":
        STATE["demo_owner"] = update.effective_user.id
        save_state(STATE)
    if not is_owner(update):
        if update.effective_chat.type == "private":
            await update.message.reply_text("Адмін-меню доступне лише керівнику.")
        return
    if update.effective_chat.type != "private":
        await update.message.reply_text("Адмін-меню відкривається в особистих: напиши мені /admin у приватному чаті.")
        return
    pending = STATE.get("pending_input") or {}
    if pending.get("chat_id") == update.effective_chat.id:
        STATE["pending_input"] = None
        save_state(STATE)
    await update.message.reply_text(admin_home_text(), reply_markup=admin_home_markup())


ADMIN_KEEP_INPUT = {"goals_in", "mcat", "mbuilt", "mshow", "mclear", "mclear2", "mdel", "tips_in", "activity", "schedule"}


async def on_admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if not is_owner_id(query.from_user.id):
        await query.answer("Лише для керівника.", show_alert=True)
        return
    await query.answer()
    parts = query.data.split(":")
    act = parts[1] if len(parts) > 1 else "home"
    arg = parts[2] if len(parts) > 2 else ""
    chat_id = query.message.chat_id
    B = InlineKeyboardButton
    back = [B("⬅️ Назад", callback_data="adm:home")]

    pending = STATE.get("pending_input") or {}
    if act not in ADMIN_KEEP_INPUT and pending.get("chat_id") == chat_id:
        STATE["pending_input"] = None
        save_state(STATE)

    def set_input(kind, **extra):
        STATE["pending_input"] = {"type": kind, "chat_id": chat_id, **extra}
        save_state(STATE)

    async def show(text, rows):
        markup = rows if isinstance(rows, InlineKeyboardMarkup) else InlineKeyboardMarkup(rows)
        try:
            await query.edit_message_text(text, reply_markup=markup)
        except Exception as e:
            if "not modified" not in str(e).lower():
                raise

    if act == "home":
        await show(admin_home_text(), admin_home_markup())
    elif act == "goals":
        await show(goals_text(), [
            [B("✏️ Завантажити цілі", callback_data="adm:goals_in")],
            [B("🗑 Видалити всі цілі", callback_data="adm:goals_clear")],
            back,
        ])
    elif act == "goals_in":
        set_input("goals")
        await show(GOALS_HELP, [[B("⬅️ Скасувати", callback_data="adm:goals")]])
    elif act == "goals_clear":
        n = len(STATE.get("goals", {}))
        await show(f"Точно видалити всі цілі ({n})?", [
            [B("🗑 Так, видалити", callback_data="adm:goals_clear2")],
            [B("⬅️ Ні", callback_data="adm:goals")],
        ])
    elif act == "goals_clear2":
        STATE["goals"] = {}
        save_state(STATE)
        await show(goals_text(), [[B("✏️ Завантажити цілі", callback_data="adm:goals_in")], back])
    elif act == "media":
        rows = [[B(f"{label} ({len(builtin_media(cat)) + len(STATE.get('media', {}).get(cat) or [])})",
                   callback_data=f"adm:mcat:{cat}")]
                for cat, label in MEDIA_CATEGORIES.items()]
        await show(
            "🎞 Гіфки та картинки\n\nБот додає випадкову гіфку чи картинку з категорії до свого повідомлення. "
            "Порожня категорія — повідомлення просто текстом.\n\nОбери категорію:",
            rows + [back],
        )
    elif act == "mcat" and arg in MEDIA_CATEGORIES:
        set_input("media", cat=arg)
        await show(media_cat_text(arg), media_markup(arg))
    elif act == "mbuilt" and arg in MEDIA_CATEGORIES:
        off = STATE.setdefault("builtin_off", [])
        if arg in off:
            off.remove(arg)
        else:
            off.append(arg)
        save_state(STATE)
        await show(media_cat_text(arg), media_markup(arg))
    elif act == "mshow" and arg in MEDIA_CATEGORIES:
        for item in builtin_media(arg):
            try:
                fid = STATE.get("builtin_ids", {}).get(item["name"])
                with open(item["path"], "rb") as fh:
                    sent = await context.bot.send_animation(chat_id=chat_id, animation=fid or fh,
                                                            caption=f"🧩 вбудована · {item['name']}")
                remember_builtin(item, sent)
            except Exception as e:
                log.warning("Не вдалось показати вбудовану анімацію: %s", e)
        items = STATE.get("media", {}).get(arg) or []
        for item in items[:20]:
            kb = InlineKeyboardMarkup([[B("🗑 Видалити", callback_data=f"adm:mdel:{item['id']}")]])
            try:
                method = getattr(context.bot, "send_" + item["type"])
                await method(chat_id=chat_id, reply_markup=kb, **{item["type"]: item["file_id"]})
            except Exception as e:
                log.warning("Не вдалось показати медіа: %s", e)
        extra = f"\n\nПоказано перші 20 з {len(items)}." if len(items) > 20 else ""
        await context.bot.send_message(chat_id=chat_id, text=media_cat_text(arg) + extra,
                                       reply_markup=media_markup(arg))
    elif act == "mdel":
        for items in STATE.get("media", {}).values():
            items[:] = [i for i in items if str(i["id"]) != arg]
        save_state(STATE)
        try:
            await query.message.delete()
        except Exception:
            pass
    elif act == "mclear" and arg in MEDIA_CATEGORIES:
        n = len(STATE.get("media", {}).get(arg) or [])
        await show(f"Видалити всі {n} з «{MEDIA_CATEGORIES[arg]}»?", [
            [B("🗑 Так, очистити", callback_data=f"adm:mclear2:{arg}")],
            [B("⬅️ Ні", callback_data=f"adm:mcat:{arg}")],
        ])
    elif act == "mclear2" and arg in MEDIA_CATEGORIES:
        STATE.setdefault("media", {})[arg] = []
        save_state(STATE)
        await show(media_cat_text(arg), media_markup(arg))
    elif act == "tips":
        tips = STATE.get("tips") or []
        body = "\n".join(f"{i}. {t}" for i, t in enumerate(tips, 1)) or "Підказок немає."
        await show(
            "💡 Підказки до акції\n\nПо черзі додаються до нагадування «ти на місці?».\n\n" + body,
            [[B("✏️ Замінити список", callback_data="adm:tips_in")],
             [B("🚫 Без підказок", callback_data="adm:tips_clear")],
             back],
        )
    elif act == "tips_in":
        set_input("tips")
        await show(
            "Надішли підказки одним повідомленням — кожна з нового рядка. Поточний список буде замінено.\n\n"
            "Наприклад:\nЗапропонуй подушку до ковдри\nРозкажи про знижку на текстиль",
            [[B("⬅️ Скасувати", callback_data="adm:tips")]],
        )
    elif act == "tips_clear":
        STATE["tips"] = []
        save_state(STATE)
        await show("🚫 Підказки вимкнено. Щоб повернути — «✏️ Замінити список».",
                   [[B("✏️ Замінити список", callback_data="adm:tips_in")], back])
    elif act == "week":
        now = datetime.now(TZ)
        monday = week_bounds(now)
        parts_txt = []
        for start, end, title in ((monday, now + timedelta(seconds=1), "Цей тиждень (поки що)"),
                                  (monday - timedelta(days=7), monday, "Минулий тиждень")):
            rows = week_ranking(start, end)
            if rows:
                body = html.unescape(hunter_week_text(start, end, rows, with_tag=False))
            else:
                body = "Змін не було."
            parts_txt.append(f"— {title} —\n{body}")
        await show(
            "🏆 Хантер тижня\nОголошується в групі щопонеділка о 10:00.\n\n" + "\n\n".join(parts_txt)
            + "\n\n" + SCORE_RULES,
            [back],
        )
    elif act == "medals":
        on = STATE.get("press_medals_on", True)
        await show(medals_overview(), [
            [B("📣 Розповісти команді", callback_data="adm:medals_post")],
            [B("🟨 Медалі від преса: вимкнути" if on else "🟨 Медалі від преса: увімкнути",
               callback_data="adm:pressmed")],
            back])
    elif act == "pressmed":
        STATE["press_medals_on"] = not STATE.get("press_medals_on", True)
        save_state(STATE)
        on = STATE["press_medals_on"]
        await show(medals_overview(), [
            [B("📣 Розповісти команді", callback_data="adm:medals_post")],
            [B("🟨 Медалі від преса: вимкнути" if on else "🟨 Медалі від преса: увімкнути",
               callback_data="adm:pressmed")],
            back])
    elif act == "medals_post":
        await show("Надіслати в групу повідомлення про медалі (список медалей і хто вже має найбільше)?", [
            [B("📣 Так, надіслати", callback_data="adm:medals_post2")],
            [B("⬅️ Ні", callback_data="adm:medals")],
        ])
    elif act == "medals_post2":
        if STATE["chat_id"] is None:
            await show("Групу ще не зареєстровано (/chatid у групі).", [back])
            return
        await send_rich(context, medals_intro_html(), category="medal")
        await show("✅ Надіслано в групу.\n\n" + admin_home_text(), admin_home_markup())
    elif act == "activity":
        set_input("activity")
        await show(f"Напиши нову активність/акцію одним повідомленням.\n\nЗараз: {STATE['activity_text']}",
                   [[B("⬅️ Скасувати", callback_data="adm:home")]])
    elif act == "schedule":
        set_input("sethunters")
        now_txt = STATE.get("hunters_schedule_text") or "не задано"
        await show("Напиши розклад хантерів на сьогодні одним повідомленням, наприклад:\n"
                   f"«12:00-15:00 Іван, 15:00-18:00 Олена»\n\nЗараз: {now_txt}",
                   [[B("⬅️ Скасувати", callback_data="adm:home")]])
    elif act == "who":
        await show(who_text(), [back])
    elif act == "report":
        now = datetime.now(TZ)
        await send_report(context, now - timedelta(days=7), now, chat_id=chat_id)
        await context.bot.send_message(chat_id=chat_id, text=admin_home_text(), reply_markup=admin_home_markup())


async def on_media_input(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Керівник у режимі «завантажити гіфки» надсилає медіа — зберігаємо file_id."""
    if not is_owner(update):
        return
    msg = update.message
    pending = STATE.get("pending_input") or {}
    if pending.get("type") != "media" or pending.get("chat_id") != update.effective_chat.id:
        await msg.reply_text("Щоб зберегти гіфку чи картинку: /admin → 🎞 Гіфки та картинки → обери категорію.")
        return
    if msg.animation:
        kind, fid = "animation", msg.animation.file_id
    elif msg.video:
        kind, fid = "video", msg.video.file_id
    elif msg.photo:
        kind, fid = "photo", msg.photo[-1].file_id
    elif msg.sticker:
        kind, fid = "sticker", msg.sticker.file_id
    else:
        return
    cat = pending["cat"]
    items = STATE.setdefault("media", {}).setdefault(cat, [])
    mid = STATE.get("media_seq", 1)
    STATE["media_seq"] = mid + 1
    items.append({"id": mid, "type": kind, "file_id": fid})
    save_state(STATE)
    await msg.reply_text(
        f"✅ Збережено в «{MEDIA_CATEGORIES[cat]}» (усього: {len(items)}). Надсилай ще або натисни «✅ Готово».",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("✅ Готово", callback_data="adm:media")]]),
    )


async def cmd_demo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Лише в тестовому запуску: одразу показує в групі всі типи повідомлень з анімаціями."""
    if not DEMO or not is_owner(update):
        return
    if STATE["chat_id"] is None:
        await update.message.reply_text("Спочатку напиши /chatid у тестовій групі.")
        return
    me = find_name(update.effective_user.id) or "Тестовий Хантер"
    now = datetime.now(TZ)
    goal = goal_line() or "🎯 Ціль по виторгу на сьогодні: 45 000 грн"
    await update.message.reply_text("▶️ Надсилаю в групу всі типи повідомлень…")
    await send_rich(context, f"🌅 Доброго ранку!\n\n<b>{goal}</b>\nРазом зробимо! 💪", category="morning")
    await announce(context, start_announcement("main", me, now_iso()) + "\n" + random.choice(START_CHEERS),
                   mention=me, category="start")
    tip = next_tip()
    await send_rich(
        context,
        f"⏰ {tag(me)}, ти на місці? (демо, без кнопки)\nАктивність: {html.escape(STATE['activity_text'])}\n\n"
        f"Проінформував(ла) покупців про нашу активність?" + (f"\n\n💡 {html.escape(tip)}" if tip else ""),
        category="checkin",
    )
    await send_rich(
        context,
        f"⚠️ {tag(me)} не підтвердив(ла) «ти на місці?» вже {CHECKIN_CONFIRM_MINUTES} хв (демо).\n"
        f"Перевірте, чи є хантер у залі.\n\n📦 {random.choice(PRESS_LINES)}",
        category="missed",
    )
    await send_rich(context, f"🚨 Ще ніхто не розпочав хантерство сьогодні! (демо)\n\n📦 {random.choice(NOSTART_LINES)}",
                    category="nostart")
    pm = random.choice(PRESS_MEDALS)
    await send_rich(
        context,
        f"🟨 <b>Медалі від преса</b> (демо)\nПрес усе бачив 👀\n\n{pm[1]} {tag(me)} — «{pm[2]}»: {html.escape(pm[3])}\n\n"
        f"Прес знає, що робити з такими хантерами 😈",
        category="pressmedal",
    )
    m = random.choice(MEDALS)
    await send_rich(context, f"🎖 {tag(me)} отримує медаль {m[1]} «{m[2]}» — {html.escape(m[3])}!\nВітаємо! 👏 (демо)",
                    category="medal")
    rows = week_ranking(now - timedelta(days=7), now + timedelta(seconds=1))
    if rows:
        await send_rich(context, hunter_week_text(now - timedelta(days=7), now, rows), category="week")
    else:
        await send_rich(context, f"🏆 Хантер тижня (демо): {tag(me)}!\n12год у залі · ✅ «на місці» 6/6 · 30 балів",
                        category="week")
    await announce(context, f"🔴 Хантерство завершено ({me}). Тривалість: 4год 0хв (демо)\n"
                   + random.choice(END_CHEERS), category="end")


# ---------------- фонові перевірки ----------------

async def check_session(context: ContextTypes.DEFAULT_TYPE, slot: str, session: dict, now: datetime):
    """Автозавершення, нагадування 'ти на місці?' і питання про втому для однієї зміни."""
    chat_id = STATE["chat_id"]
    label = slot_label(slot)
    sfx = "2" if slot == "second" else ""

    # хантер не підтвердив «ти на місці?» — повідомляємо групу (один раз на кожне питання)
    pending = session.get("pending_checkin")
    if pending and not pending.get("alerted"):
        waited = (now - parse_iso(pending["sent_at"])).total_seconds()
        if waited >= CHECKIN_CONFIRM_MINUTES * 60:
            who = pending["employee"]
            await send_rich(
                context,
                f"⚠️ {tag(who)} не підтвердив(ла) «ти на місці?»{label} "
                f"вже {CHECKIN_CONFIRM_MINUTES} хв (питання о {fmt_time(pending['sent_at'])}).\n"
                f"Перевірте, чи є хантер у залі.\n\n"
                f"📦 {random.choice(PRESS_LINES)}",
                category="missed",
            )
            pending["alerted"] = True
            st = session.setdefault("stats", {}).setdefault(who, {"sent": 0, "ok": 0})
            st["missed"] = st.get("missed", 0) + 1
            person(who)["streak"] = 0
            save_state(STATE)

    elapsed = (now - parse_iso(session["last_check_in"])).total_seconds()
    threshold = STATE["interval_hours"] * 3600
    if elapsed >= threshold:
        keyboard = InlineKeyboardMarkup(
            [[InlineKeyboardButton("✅ Так, на місці й проінформував", callback_data="checkin" + sfx)]]
        )
        tip = next_tip()
        tip_text = f"\n\n💡 {html.escape(tip)}" if tip else ""
        await send_rich(
            context,
            f"⏰ {tag(session['employee'])}, ти на місці?{label}\n"
            f"Активність: {html.escape(STATE['activity_text'])}\n\n"
            f"Проінформував(ла) покупців про нашу активність?\n"
            f"📦 Не підтвердиш за {CHECKIN_CONFIRM_MINUTES} хв — прес чекає на тебе з новим тюком 😉{tip_text}",
            category="checkin",
            reply_markup=keyboard,
        )
        # позначаємо момент відправки нагадування, щоб не дублювати його
        # щохвилини, поки хантер не підтвердить кнопкою
        session["last_check_in"] = now_iso()
        session["pending_checkin"] = {"employee": session["employee"], "sent_at": session["last_check_in"]}
        st = session.setdefault("stats", {}).setdefault(session["employee"], {"sent": 0, "ok": 0})
        st["sent"] += 1
        save_state(STATE)

    # питання про втому — кожні FATIGUE_INTERVAL_HOURS годин від початку зміни
    # (для першого хантера передача зміни цей відлік не скидає)
    if slot == "main":
        shift_start = STATE.get("shift_started_at")
        last_fslot = STATE.get("last_fatigue_slot", -1)
    else:
        shift_start = session.get("start_time")
        last_fslot = session.get("fatigue_slot", -1)
    if shift_start:
        elapsed_since_start = (now - parse_iso(shift_start)).total_seconds()
        fslot = int(elapsed_since_start // (FATIGUE_INTERVAL_HOURS * 3600))
        if fslot > 0 and fslot > last_fslot:
            fatigue_keyboard = InlineKeyboardMarkup(
                [
                    [InlineKeyboardButton("✅ Все ок, продовжую", callback_data="fatigue_ok" + sfx)],
                    [InlineKeyboardButton("🔄 Так, хочу передати зміну", callback_data="fatigue_transfer" + sfx)],
                ]
            )
            await context.bot.send_message(
                chat_id=chat_id,
                message_thread_id=STATE.get("thread_id"),
                text=(
                    f"⏰ {tag(session['employee'])}, ти вже {FATIGUE_INTERVAL_HOURS} год на хантерстві.{label}\n"
                    f"Не втомився? Можливо, час передати зміну наступному хантеру?"
                ),
                reply_markup=fatigue_keyboard,
                parse_mode="HTML",
            )
            if slot == "main":
                STATE["last_fatigue_slot"] = fslot
            else:
                session["fatigue_slot"] = fslot
            save_state(STATE)


async def auto_end_sessions(context: ContextTypes.DEFAULT_TYPE, now: datetime):
    """Завершує зміни після 22:00, а також ті, що лишились відкритими з минулих днів
    (бот був вимкнений, або вночі тривала тривога). Час завершення — 22:00 дня, коли
    зміна почалась, щоб у звіт не потрапили зайві години. Працює і під час тривоги."""
    ended = False
    for slot, session in active_sessions():
        started = parse_iso(session["start_time"])
        if now.hour < AUTO_END_HOUR and started.date() >= now.date():
            continue
        cutoff = started.replace(hour=AUTO_END_HOUR, minute=0, second=0, microsecond=0)
        end_dt = max(min(now, cutoff), parse_iso(session.get("seg_start") or session["start_time"]))
        who = session["employee"]
        _, duration = do_end(slot, end_ts=end_dt.isoformat())
        day = "" if started.date() == now.date() else f" {started:%d.%m}"
        await announce(
            context,
            f"🔴 Зміну автоматично завершено о {AUTO_END_HOUR}:00{day} ({who}){slot_label(slot)}. "
            f"Тривалість: {fmt_duration(duration)}\n"
            f"⚠️ Не забувай завершувати хантерство вручну наступного разу.",
        )
        ended = True
    if ended:
        await ensure_pinned_menu(context)


async def periodic_check(context: ContextTypes.DEFAULT_TYPE):
    ensure_today_reset()
    if STATE["chat_id"] is None:
        return
    # автозавершення — до перевірки тривоги, бо тривога не повинна тримати зміну відкритою
    await auto_end_sessions(context, datetime.now(TZ))
    # якщо про відбій забули — знімаємо тривогу самі, інакше всі нагадування стоять на паузі
    await maybe_expire_air_raid(context)
    if STATE.get("air_raid_active"):
        return  # на час тривоги всі автоматичні нагадування призупинені
    chat_id = STATE["chat_id"]

    sessions = active_sessions()
    if sessions:
        now = datetime.now(TZ)
        for slot, session in sessions:
            await check_session(context, slot, session, now)
        return

    # немає жодного активного хантера — з 13:00 нагадуємо щоразу через 15 хв,
    # поки хтось не розпочне зміну. Тільки якщо на сьогодні заданий
    # текстовий розклад хантерів — якщо розклад не задано (наприклад,
    # магазин вихідний), бот мовчить і не турбує команду.
    if not STATE.get("hunters_schedule_text"):
        return
    # якщо хантерство сьогодні вже відбулось і завершилось — більше не нагадуємо
    if STATE.get("hunter_done_today"):
        return
    now = datetime.now(TZ)
    if now.hour < 13:
        return
    last_alert = STATE.get("last_missing_alert")
    need_alert = True
    if last_alert:
        since = (now - parse_iso(last_alert)).total_seconds()
        need_alert = since >= 15 * 60  # кожні 15 хв
    if need_alert:
        await send_rich(
            context,
            f"🚨 Ще ніхто не розпочав хантерство сьогодні!\n\n📦 {random.choice(NOSTART_LINES)}",
            category="nostart",
        )
        STATE["last_missing_alert"] = now_iso()
        save_state(STATE)


# ---------------- авто-виявлення повітряної тривоги (alerts.in.ua) ----------------

async def check_air_raid_api(context: ContextTypes.DEFAULT_TYPE):
    """Раз на ~90 сек опитує alerts.in.ua і сам вмикає/вимикає паузу
    хантерства, коли реально лунає/закінчується повітряна тривога.
    Працює тільки якщо задано ALERTS_API_TOKEN в змінних середовища."""
    if not ALERTS_API_TOKEN or STATE["chat_id"] is None:
        return
    import urllib.request
    import urllib.error

    url = (
        f"https://api.alerts.in.ua/v1/iot/active_air_raid_alerts/{ALERTS_REGION_UID}.json"
        f"?token={ALERTS_API_TOKEN}"
    )
    try:
        with urllib.request.urlopen(url, timeout=10) as resp:
            raw = resp.read().decode("utf-8")
        status = json.loads(raw)  # повертає рядок: "A" (тривога), "P" (часткова), "N" (немає)
        active = status in ("A", "P")
    except (urllib.error.URLError, ValueError, KeyError) as e:
        log.warning("alerts.in.ua polling failed: %s", e)
        return

    if active != STATE.get("air_raid_active"):
        await set_air_raid(context, active, source="auto")


async def noon_broadcast(context: ContextTypes.DEFAULT_TYPE):
    """О 12:00 надсилає розклад хантерів (якщо заданий) і відкриває меню початку зміни."""
    ensure_today_reset()
    if STATE["chat_id"] is None:
        return
    schedule = STATE.get("hunters_schedule_text")
    if not schedule:
        return  # розклад на сьогодні ще не задали — нічого слати
    if STATE.get("schedule_sent_date") == today_str():
        return  # вже надсилали сьогодні
    goal = goal_line()
    await send_rich(
        context,
        f"👋 Всім привіт!\n\n"
        f"Нагадую зараз проходить активність: {html.escape(STATE['activity_text'])}\n\n"
        + (f"<b>{goal}</b>\n\n" if goal else "")
        + f"Давайте поторгуємо! 💪\n\n"
        f"🗒 Хантери на сьогодні:\n{html.escape(schedule)}",
        category="morning",
    )
    STATE["schedule_sent_date"] = today_str()
    save_state(STATE)
    if not any_active():
        # відразу відкриваємо вибір "хто починає" в закріпленому меню
        await push_pinned(
            context,
            "Хто починає хантерство? Обери зі списку:",
            build_employee_menu("start_emp", exclude=busy_names()),
        )
    else:
        await ensure_pinned_menu(context)


async def morning_prompt(context: ContextTypes.DEFAULT_TYPE):
    ensure_today_reset()
    if STATE["chat_id"] is None:
        return
    goal = goal_line()
    schedule = STATE.get("hunters_schedule_text")
    if schedule and not goal:
        return
    parts = ["🌅 Доброго ранку!"]
    if goal:
        parts.append(f"<b>{goal}</b>\nРазом зробимо! 💪")
    if schedule:
        parts.append(f"🗒 Хантери на сьогодні:\n{html.escape(schedule)}")
    else:
        parts.append(
            "Який розклад хантерів на сьогодні?\n"
            "Задай через меню (⚙️ Налаштування → 📋 Розклад хантерів на день) "
            "або командою /sethunters текст розкладу."
        )
    await send_rich(context, "\n\n".join(parts), category="morning" if goal else None)


async def post_init(app: Application) -> None:
    await app.bot.set_my_commands([
        BotCommand("menu", "Відкрити меню"),
        BotCommand("chatid", "Зареєструвати групу"),
        BotCommand("status", "Поточний статус"),
        BotCommand("employees", "Список працівників"),
        BotCommand("sethunters", "Задати розклад хантерів"),
        BotCommand("register", "Зареєструватись (теги й опитування)"),
        BotCommand("me", "Моя статистика й медалі"),
        BotCommand("help", "Список команд"),
    ])
    if OWNER_ID.isdigit():
        try:  # керівнику в особистих — ще й /admin
            await app.bot.set_my_commands([
                BotCommand("admin", "Адмін-меню"),
                BotCommand("me", "Моя статистика й медалі"),
                BotCommand("report", "Звіт за 7 днів"),
                BotCommand("who", "Хто зареєстрований"),
                BotCommand("help", "Список команд"),
            ], scope=BotCommandScopeChat(chat_id=int(OWNER_ID)))
        except Exception as e:
            log.warning("Не вдалось задати команди керівника: %s", e)


def main():
    if not BOT_TOKEN:
        raise SystemExit("Задай змінну середовища BOT_TOKEN з токеном від BotFather")

    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()

    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("register", cmd_register))
    app.add_handler(CommandHandler("myid", cmd_myid))
    app.add_handler(CommandHandler("who", cmd_who))
    app.add_handler(CommandHandler("unreg", cmd_unreg))
    app.add_handler(CommandHandler("report", cmd_report))
    app.add_handler(CommandHandler("chatid", cmd_chatid))
    app.add_handler(CommandHandler("employees", cmd_employees))
    app.add_handler(CommandHandler("addemployee", cmd_addemployee))
    app.add_handler(CommandHandler("removeemployee", cmd_removeemployee))
    app.add_handler(CommandHandler("setemployees", cmd_setemployees))
    app.add_handler(CommandHandler("sethunters", cmd_sethunters))
    app.add_handler(CommandHandler("todayhunters", cmd_todayhunters))
    app.add_handler(CommandHandler("starthunter", cmd_starthunter))
    app.add_handler(CommandHandler("transferhunter", cmd_transferhunter))
    app.add_handler(CommandHandler("endhunter", cmd_endhunter))
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(CommandHandler("setinterval", cmd_setinterval))
    app.add_handler(CommandHandler("setactivity", cmd_setactivity))
    app.add_handler(CommandHandler("menu", cmd_menu))
    app.add_handler(CommandHandler("me", cmd_me))
    app.add_handler(CommandHandler("admin", cmd_admin))
    app.add_handler(CommandHandler("demo", cmd_demo))
    app.add_handler(CallbackQueryHandler(on_admin_callback, pattern="^adm:"))
    app.add_handler(CallbackQueryHandler(on_checkin_button, pattern="^checkin2?$"))
    app.add_handler(CallbackQueryHandler(on_register_callback, pattern="^reg:"))
    app.add_handler(CallbackQueryHandler(on_survey_callback, pattern="^sv:"))
    app.add_handler(CallbackQueryHandler(on_menu_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text_input))
    app.add_handler(MessageHandler(
        filters.ChatType.PRIVATE & (filters.ANIMATION | filters.PHOTO | filters.VIDEO | filters.Sticker.ALL),
        on_media_input,
    ))

    jq = app.job_queue
    jq.run_repeating(periodic_check, interval=30 if DEMO else 300, first=10)  # кожні 5 хв (у демо — 30 с)
    jq.run_repeating(check_air_raid_api, interval=90, first=15)  # авто-тривога, кожні 90 сек
    jq.run_repeating(survey_dispatch, interval=30, first=20)  # опитування після зміни
    jq.run_repeating(weekly_report_job, interval=1800, first=60)  # тижневий звіт власнику
    jq.run_repeating(hunter_week_job, interval=1800, first=90)    # хантер тижня в групу
    jq.run_repeating(medals_job, interval=60, first=30)           # нові медалі
    jq.run_daily(morning_prompt, time=dtime(hour=9, minute=0, tzinfo=TZ))
    jq.run_daily(noon_broadcast, time=dtime(hour=12, minute=0, tzinfo=TZ))

    log.info("Bot starting...")
    app.run_polling()


if __name__ == "__main__":
    main()
