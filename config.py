import os, json, pathlib

DATA_DIR = pathlib.Path("data")
DATA_DIR.mkdir(exist_ok=True)

DB_PATH = str(DATA_DIR / "bot.db")
SESSION_FILE = str(DATA_DIR / "session.json")
SETTINGS_FILE = str(DATA_DIR / "settings.json")

IST = "Asia/Kolkata"
WELCOME_COOLDOWN = 24 * 60 * 60

DEFAULT_ADMINS = [
    "eren_hi_hu_mein",
    "your_cameraman_without_ca",
    "being_.mikki",
    "froxify.ahh",
    "whoxkilled.me",
]

FIXED_MESSAGES = {
    "11:11": ["11:11🕐"],
    "23:11": ["11:11🕐"],
    "23:59": ["GOOD NIGHT @everyone SUSU KARKE SO JANA BYE🌙"],
    "07:00": ["GOOD MORNING NGAS UTH JAO @everyone☀️"],
    "08:00": ["KOI HAI 👀", "ANYONE ALIVE 👀", "KAHA HO SAB 👀"],
    "10:00": ["KOI HAI 👀", "ANYONE ALIVE 👀", "KAHA HO SAB 👀"],
    "12:00": ["KOI HAI 👀", "ANYONE ALIVE 👀", "KAHA HO SAB 👀"],
    "14:00": ["KOI HAI 👀", "ANYONE ALIVE 👀", "KAHA HO SAB 👀"],
    "16:00": ["KOI HAI 👀", "ANYONE ALIVE 👀", "KAHA HO SAB 👀"],
    "18:00": ["KOI HAI 👀", "ANYONE ALIVE 👀", "KAHA HO SAB 👀"],
    "20:00": ["KOI HAI 👀", "ANYONE ALIVE 👀", "KAHA HO SAB 👀"],
    "22:00": ["KOI HAI 👀", "ANYONE ALIVE 👀", "KAHA HO SAB 👀"],
}

WELCOME_MSGS = [
    "WELCOME BACK YRRR @{u} KESE HO AAP ?😎",
    "WELCOME BACK @{u} YRR KAHA THE TUM 🥺",
    "WELCOME BACK @{u} CUTIE PIE 😘",
]

HELLO_MSGS = ["INTRO 🧊", "KESA HAI 🫂", "KKRH 👀"]

IGNORE_MSGS = [
    "AWW BACCHA ISSOKIEE MEIN HU NA 🫂",
    "ARY KOI BAAT NI NEXT TIME SAB REPLY DENGE 🥲",
    "ISSOKIE BBG KOI BAAT NHI 🫶",
]

GC_RULES_HEADER = (
    "I'M NEW HERE STARBOY SOCIETY GC RULE\n\n"
    "1. DON'T SEND GC LINK\n"
    "2. RESPECT BOY'S & GIRLS\n"
    "3. FOLLOW THE QUALITY\n"
    "4. DON'T SEND NSFW / 18+ CONTENT\n"
    "5. ROASTING ALLOWED BUT IN LIMIT OK\n"
    "6. DON'T USE ABUSING WORDS TOO\n"
    "7. DON'T BULLY ANYONE FOR THEIR GENDER, COUNTRY, RELIGION, RACES\n"
    "8. FOLLOW ADMIN RULES OTHERWISE YOU'LL REMOVED FROM GC\n\n"
)

LINK_MSGS = [
    "OYE RNDUYCE CHTIYE 🤡",
    "TERE BAAP KI BIWI CXD DUNGA 🤬",
    "UNSEND KR 10 B44P KI AUL4D 😤",
]


def parse_list(val):
    if not val:
        return []
    if isinstance(val, list):
        return [str(x).strip().lstrip("@") for x in val if str(x).strip()]
    return [x.strip().lstrip("@") for x in str(val).replace("\n", ",").split(",") if x.strip()]


def load_settings():
    p = pathlib.Path(SETTINGS_FILE)
    if p.exists():
        try:
            return json.loads(p.read_text())
        except Exception:
            return {}
    return {}


def save_settings(d):
    pathlib.Path(SETTINGS_FILE).write_text(json.dumps(d, indent=2))


def get_admins():
    s = load_settings()
    admins = parse_list(s.get("admins", ""))
    if not admins:
        admins = [a.lstrip("@") for a in DEFAULT_ADMINS]
    return admins


def get_gc_ids():
    s = load_settings()
    return parse_list(s.get("gc_thread_ids", ""))


def gc_rules_message():
    admins = get_admins()
    return GC_RULES_HEADER + "ADMINS-\n" + "\n".join("@" + a for a in admins)