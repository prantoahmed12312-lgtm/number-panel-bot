# ==================== MIAHSMS VERSION 5 (V5) — NORMAL BOT (no premium emoji code) ====================
import asyncio
import io
import re
import json
import html
import os
import sqlite3
import httpx
import pyotp
import random
import string
from datetime import datetime, timedelta
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardButton, InlineKeyboardMarkup
try:
    from telegram import CopyTextButton   # one-tap copy button (needs a recent python-telegram-bot)
except Exception:
    def CopyTextButton(text):   # old library: send the same data to Telegram as plain JSON
        return {"text": text}
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters, CallbackQueryHandler

# ==================== BUTTON COMPATIBILITY (any hosting / library version) ====================
# Older python-telegram-bot versions do not know style= / copy_text= and raise TypeError,
# so the keyboard is never sent. In that case pass them to Telegram through api_kwargs.
def _compat_button(cls):
    def make(*args, **kwargs):
        try:
            return cls(*args, **kwargs)
        except TypeError:
            pass
        extra = dict(kwargs.pop("api_kwargs", None) or {})
        copy_val = None
        for key in ("style", "copy_text", "icon_custom_emoji_id"):
            if key in kwargs:
                val = kwargs.pop(key)
                if key == "copy_text":
                    # api_kwargs must hold plain JSON data, not a library object
                    val = val.to_dict() if hasattr(val, "to_dict") else val
                    copy_val = val.get("text") if isinstance(val, dict) else None
                extra[key] = val
        try:
            return cls(*args, api_kwargs=extra, **kwargs)
        except TypeError:
            # very old library without api_kwargs: build a plain button instead of
            # crashing (a crash here is what made the menu keyboard never appear)
            if copy_val and "callback_data" not in kwargs and "url" not in kwargs:
                kwargs["callback_data"] = f"copy_text_{copy_val}"
            return cls(*args, **kwargs)
    return make

KeyboardButton = _compat_button(KeyboardButton)
InlineKeyboardButton = _compat_button(InlineKeyboardButton)

# ==================== CONFIG SECTION ====================

BOT_TOKEN = "9075886894:AAEvcz7k5Xh9isA5EIvnDHKo5VZPauXK3J8"
API_KEY = os.environ.get("API_KEY", "MIAHSMS_93DD67448A88DFE96304F382")
BASE_URL = "https://miahsms.com/bot"           # Your panel domain (without trailing slash)

# ==================== EDIT HERE: ADMINS / GROUP ID / ALL TELEGRAM LINKS ====================
ADMINS = [8839041227]                         # Admin Telegram user IDs
OTP_GROUP_ID = -1002999077816                   # OTP group chat ID
SUPPORT_LINK = "https://t.me/Pranto9793"      # Support link

# ===========================================================================================
# All data is now saved in a single SQLite database file — only the activity log stays in a separate JSON file
DATABASE_FILE = "Pranto online official_database.db"      # Real SQLite database file
USER_DATA_FILE = "users"
PAID_SMS_FILE = "paid_sms"
STATS_FILE = "user_stats"
REFERRAL_DATA_FILE = "referral_data"
BANNED_USERS_FILE = "banned_users"
WITHDRAW_DATA_FILE = "withdraw_requests"
DATA_RANGE_FILE = "datarange"
ACTIVITY_LOGS_FILE = "activity_logs.json"
SITE_SETTINGS_FILE = "site_settings"   # admin-editable settings (e.g. otp_rate), stored in the same DB

# ==================== WELCOME MESSAGE CONFIGURATION ====================
WELCOME_MESSAGE = """✨👑 *WELCOME TO Pranto online official * 👑✨
━━━━━━━━━━━━━━━━━━━━━━
🌐 *Bangladesh's #1 Premium SMS & OTP Provider*
⚡ *Powered by Pranto online official said *
━━━━━━━━━━━━━━━━━━━━━━
🚀 Instant Virtual Numbers
🔐 100% Secure & Reliable Service
💎 Premium Quality Guaranteed
🌍 Worldwide Coverage
━━━━━━━━━━━━━━━━━━━━━━
🎉 *Welcome!* Get started from the menu below 👇"""

MENU_PROMPT_MESSAGE = """━━━━━━━━━━━━━━━━━━━━━━
🔹 *Select the option you need from the buttons below* 🔹
━━━━━━━━━━━━━━━━━━━━━━"""

WELCOME_MESSAGE_BN = """✨👑 *প্রান্তএসএমএস-এ স্বাগতম* 👑✨
━━━━━━━━━━━━━━━━━━━━━━
🌐 *বাংলাদেশের #১ প্রিমিয়াম এসএমএস ও ওটিপি প্রোভাইডার*
⚡ *পাওয়ার্ড বাই মিয়াহোস্ট*
━━━━━━━━━━━━━━━━━━━━━━
🚀 তাৎক্ষণিক ভার্চুয়াল নাম্বার
🔐 ১০০% নিরাপদ ও নির্ভরযোগ্য সার্ভিস
💎 প্রিমিয়াম কোয়ালিটির নিশ্চয়তা
🌍 বিশ্বব্যাপী কভারেজ
━━━━━━━━━━━━━━━━━━━━━━
🎉 *স্বাগতম!* নিচের মেনু থেকে শুরু করুন 👇"""

MENU_PROMPT_MESSAGE_BN = """━━━━━━━━━━━━━━━━━━━━━━
🔹 *নিচের বাটন থেকে আপনার প্রয়োজনীয় অপশন সিলেক্ট করুন* 🔹
━━━━━━━━━━━━━━━━━━━━━━"""

# ==================== MULTI-LANGUAGE CONFIGURATION ====================
# Default language for every user is English ("en"). A user can switch to
# Bangla ("bn") only from inside the PROFILE screen — no other menu shows
# the language switch. The choice is stored per-user (users[uid]["lang"])
# and persists across sessions.
DEFAULT_LANG = "en"

TEXTS = {
    "en": {
        "welcome": WELCOME_MESSAGE,
        "menu_prompt": MENU_PROMPT_MESSAGE,
        "btn_get_number": "📞 GET NUMBER",
        "btn_search_otp": "🔍 SEARCH OTP",
        "btn_2fa": "⚡ GET 2FA",
        "btn_balance": "💰 BALANCE",
        "btn_refer": "REFER AND EARN",
        "btn_profile": "👤 PROFILE",
        "btn_leaderboard": "🏆 LEADERBOARD",
        "btn_support": "💬 SUPPORT",
        "btn_traffic": "🚦 TRAFFIC",
        "btn_admin_panel": "☠️ ADMIN PANEL ☠️",
        "banned": "🚫 YOU ARE BANNED 🚫",
        "support_text": "💬 SUPPORT 🎧\n\nCLICK THE BUTTON BELOW TO CONTACT SUPPORT 📩",
        "btn_support_inline": "💬 SUPPORT",
        "search_otp_prompt": "🔍 **ENTER THE NUMBER TO SEARCH OTP:**",
        "balance_title": "💰 <b>YOUR CURRENT BALANCE</b>",
        "balance_total": "TOTAL",
        "btn_withdraw": "💸 WITHDRAW",
        "profile_title": "👤 <b>YOUR PROFILE</b>",
        "profile_name": "NAME",
        "profile_username": "USERNAME",
        "profile_id": "TELEGRAM ID",
        "profile_balance": "BALANCE",
        "profile_today": "TODAY",
        "profile_7d": "LAST 7 DAYS",
        "profile_all": "ALL TIME",
        "profile_numbers": "NUMBERS",
        "profile_otps": "OTPS",
        "no_username": "No username",
        "btn_language": "🌐 LANGUAGE",
        "lang_select_prompt": "🌐 <b>SELECT LANGUAGE</b>\n\nChoose your preferred language below:",
        "btn_lang_en": "🇬🇧 English",
        "btn_lang_bn": "🇧🇩 বাংলা",
        "lang_changed": "✅ Language changed to <b>English</b>.",
    },
    "bn": {
        "welcome": WELCOME_MESSAGE_BN,
        "menu_prompt": MENU_PROMPT_MESSAGE_BN,
        "btn_get_number": "📞 নাম্বার নিন",
        "btn_search_otp": "🔍 ওটিপি সার্চ করুন",
        "btn_2fa": "⚡ 2FA কোড নিন",
        "btn_balance": "💰 ব্যালেন্স",
        "btn_refer": "রেফার করে আয় করুন",
        "btn_profile": "👤 প্রোফাইল",
        "btn_leaderboard": "🏆 লিডারবোর্ড",
        "btn_support": "💬 সাপোর্ট",
        "btn_traffic": "🚦 ট্রাফিক",
        "btn_admin_panel": "☠️ অ্যাডমিন প্যানেল ☠️",
        "banned": "🚫 আপনাকে ব্যান করা হয়েছে 🚫",
        "support_text": "💬 সাপোর্ট 🎧\n\nসাপোর্টের সাথে যোগাযোগ করতে নিচের বাটনে ক্লিক করুন 📩",
        "btn_support_inline": "💬 সাপোর্ট",
        "btn_developer": "👨‍💻 ডেভেলপার",
        "btn_active_range": "📡 লাইভ রেঞ্জ",
        "search_otp_prompt": "🔍 **যে নাম্বারের ওটিপি সার্চ করবেন সেটি লিখুন:**",
        "balance_title": "💰 <b>আপনার বর্তমান ব্যালেন্স</b>",
        "balance_total": "মোট",
        "btn_withdraw": "💸 উইথড্র",
        "profile_title": "👤 <b>আপনার প্রোফাইল</b>",
        "profile_name": "নাম",
        "profile_username": "ইউজারনেম",
        "profile_id": "টেলিগ্রাম আইডি",
        "profile_balance": "ব্যালেন্স",
        "profile_today": "আজকের",
        "profile_7d": "গত ৭ দিন",
        "profile_all": "সর্বমোট",
        "profile_numbers": "নাম্বার",
        "profile_otps": "ওটিপি",
        "no_username": "ইউজারনেম নেই",
        "btn_language": "🌐 ভাষা",
        "lang_select_prompt": "🌐 <b>ভাষা নির্বাচন করুন</b>\n\nআপনার পছন্দের ভাষা বেছে নিন:",
        "btn_lang_en": "🇬🇧 English",
        "btn_lang_bn": "🇧🇩 বাংলা",
        "lang_changed": "✅ ভাষা <b>বাংলা</b> করা হয়েছে।",
    },
}

def get_user_lang(uid):
    """Returns 'en' or 'bn' for this user. Defaults to English if never set."""
    user_data = get_user(uid)
    lang = user_data.get("lang", DEFAULT_LANG)
    return lang if lang in TEXTS else DEFAULT_LANG

async def set_user_lang(uid, lang):
    """Persists the user's chosen language ('en' or 'bn')."""
    if lang not in TEXTS:
        lang = DEFAULT_LANG
    uid = str(uid)
    async with balance_lock:
        data = load_data()
        if uid not in data:
            data[uid] = {"user_id": uid, "balance": 0.0, "total_numbers": 0, "referral_count": 0}
        data[uid]["lang"] = lang
        save_data(data)

def tr(uid, key):
    """Translated text lookup for this user's current language, with an
    English fallback if a key is ever missing from a language pack."""
    lang = get_user_lang(uid)
    return TEXTS.get(lang, TEXTS["en"]).get(key, TEXTS["en"].get(key, ""))

def is_menu_btn(text, key):
    """True if `text` matches the given button key in EITHER language —
    used so main-menu button taps are recognized no matter which language
    keyboard the user is currently looking at."""
    return text in (TEXTS["en"].get(key), TEXTS["bn"].get(key))

# ==================== OTP RATE CONFIGURATION ====================
DEFAULT_OTP_RATE = 0.50   # fallback used only if site_settings has never been saved

def get_otp_rate():
    """Admin-configurable OTP payout rate (BDT per OTP). Persisted in the
    same SQLite database (SITE_SETTINGS_FILE section); falls back to
    DEFAULT_OTP_RATE (0.50) until an admin changes it from SYSTEM CONFIGURATION."""
    settings = load_data(SITE_SETTINGS_FILE)
    try:
        rate = float(settings.get("otp_rate", DEFAULT_OTP_RATE))
        return rate if rate > 0 else DEFAULT_OTP_RATE
    except (TypeError, ValueError):
        return DEFAULT_OTP_RATE

def set_otp_rate(rate):
    settings = load_data(SITE_SETTINGS_FILE)
    settings["otp_rate"] = float(rate)
    save_data(settings, SITE_SETTINGS_FILE)

# ==================== SERVICE PRICING (admin: SYSTEM CONFIGURATION -> MANAGE SERVICES -> SERVICE PRICING SETUP) ====================
# Each service (Instagram, Facebook ...) can have its own OTP payout (BDT per OTP).
# A service without its own price keeps using the global OTP RATE.
# The price is shown next to every country when a user opens that service in GET NUMBER,
# and it is the amount really credited when the OTP arrives.

def _svc_key(name):
    return re.sub(r'[^a-z0-9]', '', str(name or "").lower())

def get_service_prices():
    raw = load_data(SITE_SETTINGS_FILE).get("service_prices")
    return raw if isinstance(raw, dict) else {}

def get_service_price(sid):
    """Own price of this service, or None if the global OTP RATE applies."""
    if not sid:
        return None
    prices = get_service_prices()
    val = prices.get(sid)
    if val is None:
        key = _svc_key(sid)
        for k, v in prices.items():
            if _svc_key(k) == key:
                val = v
                break
    try:
        val = float(val)
        return val if val > 0 else None
    except (TypeError, ValueError):
        return None

def _now_ts():
    return datetime.now().timestamp()

def set_service_price(sid, price):
    """price None / 0 = remove the own price (back to the global OTP RATE)."""
    settings = load_data(SITE_SETTINGS_FILE)
    prices = dict(settings.get("service_prices") or {})
    stamps = dict(settings.get("service_price_ts") or {})
    if price is None or float(price) <= 0:
        prices.pop(sid, None)
        stamps.pop(sid, None)
    else:
        prices[sid] = float(price)
        stamps[sid] = _now_ts()
    settings["service_prices"] = prices
    settings["service_price_ts"] = stamps
    save_data(settings, SITE_SETTINGS_FILE)

# ---- COUNTRY PRICING: one price per country that applies to EVERY service ----
def get_country_price(cname):
    raw = load_data(SITE_SETTINGS_FILE).get("country_prices")
    try:
        val = float((raw or {}).get(cname))
        return val if val > 0 else None
    except (TypeError, ValueError):
        return None

def set_country_price(cname, price):
    """price None / 0 = remove the country price."""
    settings = load_data(SITE_SETTINGS_FILE)
    prices = dict(settings.get("country_prices") or {})
    stamps = dict(settings.get("country_price_ts") or {})
    if price is None or float(price) <= 0:
        prices.pop(cname, None)
        stamps.pop(cname, None)
    else:
        prices[cname] = float(price)
        stamps[cname] = _now_ts()
    settings["country_prices"] = prices
    settings["country_price_ts"] = stamps
    save_data(settings, SITE_SETTINGS_FILE)

def get_effective_price(sid, cname):
    """Price of this country inside this service. When both a service price and a country price
    exist, the one the admin set LAST wins. None = no own price (global OTP RATE applies)."""
    settings = load_data(SITE_SETTINGS_FILE)
    sp = get_service_price(sid)
    cp = get_country_price(cname) if cname else None
    if sp is None:
        return cp
    if cp is None:
        return sp
    s_ts = (settings.get("service_price_ts") or {}).get(sid)
    if s_ts is None:
        key = _svc_key(sid)
        for k, v in (settings.get("service_price_ts") or {}).items():
            if _svc_key(k) == key:
                s_ts = v
                break
    c_ts = (settings.get("country_price_ts") or {}).get(cname, 0)
    return cp if float(c_ts or 0) >= float(s_ts or 0) else sp

def get_rate_for_otp(sid=None, full_sms=None, number=None):
    """BDT to pay for one OTP: the price of the service + country the number was taken for;
    if the service is unknown (custom range / link) the service detected from the SMS text;
    else the global rate."""
    cname = get_country_info(number)[1] if number else None
    price = get_effective_price(sid, cname)
    if price is None and full_sms:
        price = get_effective_price(detect_service(full_sms), cname)
    return price if price is not None else get_otp_rate()

# ==================== REFER CONTROL (admin: SYSTEM CONFIGURATION -> REFER CONTROL) ====================
DEFAULT_REFERRAL_BONUS = 0.50   # BDT added to the referrer for every new person who joins
DEFAULT_REF_COMMISSION = 0.01   # BDT per successful OTP of a referred user (switch is OFF by default)

def _ref_setting(key, default):
    try:
        v = float(load_data(SITE_SETTINGS_FILE).get(key, default))
        return v if v >= 0 else default
    except (TypeError, ValueError):
        return default

def set_ref_setting(key, value):
    settings = load_data(SITE_SETTINGS_FILE)
    settings[key] = float(value)
    save_data(settings, SITE_SETTINGS_FILE)

def get_referral_bonus():
    return _ref_setting("referral_bonus", DEFAULT_REFERRAL_BONUS)

def get_ref_commission():
    return _ref_setting("ref_commission", DEFAULT_REF_COMMISSION)

def is_ref_commission_on():
    return get_switch("ref_commission", False)

def calc_ref_commission():
    """Commission per successful OTP of a referred user (fixed amount set by the admin)."""
    return round(get_ref_commission(), 4)

# ==================== SERVICE ENABLE / DISABLE (GET NUMBER SERVICES) ====================
# All liveaccess services (Facebook, Instagram, etc.) are enabled by default.
# Admin can disable individual services from SYSTEM CONFIGURATION → MANAGE SERVICES;
# disabled services are simply hidden from the user's GET NUMBER service list.

def get_disabled_services():
    _get_db_connection()
    return [n[4:] for n, s in _SWITCH_CACHE.items() if n.startswith("svc_") and s == "OFF"]

def is_service_enabled(sid):
    return get_switch("svc_" + str(sid), True)

def set_service_enabled(sid, enabled):
    set_switch("svc_" + str(sid), enabled)

# ==================== MAIN MENU BUTTON ENABLE / DISABLE ====================
# SEARCH OTP, GET 2FA, LEADERBOARD, PROFILE and SUPPORT can each be hidden from the
# main menu by the admin. GET 2FA and LEADERBOARD are OFF by default; the rest are ON.
DEFAULT_BUTTON_FLAGS = {
    "btn_search_otp": True,
    "btn_2fa": False,
    "btn_refer": True,
    "btn_leaderboard": False,
    "btn_profile": True,
    "btn_support": True,
    "btn_traffic": True,
}

BUTTON_FLAG_LABELS = {
    "btn_search_otp": "🔍 SEARCH OTP",
    "btn_2fa": "⚡ GET 2FA",
    "btn_refer": "🎁 REFER AND EARN",
    "btn_leaderboard": "🏆 LEADERBOARD",
    "btn_profile": "👤 PROFILE",
    "btn_support": "💬 SUPPORT",
    "btn_traffic": "🚦 TRAFFIC",
}

def get_button_flags():
    return {k: get_switch(k, d) for k, d in DEFAULT_BUTTON_FLAGS.items()}

def is_button_enabled(key):
    return get_switch(key, DEFAULT_BUTTON_FLAGS.get(key, True))

def set_button_enabled(key, enabled):
    set_switch(key, enabled)

# ==================== NUMBER MANAGE (OLD NUMBER DELETE) ====================
# Admin → SYSTEM CONFIGURATION → NUMBER MANAGE.
# OFF (default): pressing NEW NUMBER keeps the old number message above the new one.
# ON : pressing NEW NUMBER automatically deletes the old number message.

def is_old_number_delete_on():
    return get_switch("old_number_delete", False)

def set_old_number_delete(enabled):
    set_switch("old_number_delete", enabled)

# ==================== NUMBER TEMPLATE VERSION 2 ====================
# OFF (default): the normal "YOUR NUMBER" message (country / range / number / status).
# ON : very plain message - only country flag + number, with a one-tap copy button.

def is_number_template_v2_on():
    return get_switch("number_template_v2", True)

def set_number_template_v2(enabled):
    set_switch("number_template_v2", enabled)

# ==================== SHORT SMS (works only while NUMBER TEMPLATE V2 is ON) ====================
# Admin -> SYSTEM CONFIGURATION -> NUMBER MANAGE.
# ON (default, while V2 is ON): OTP messages show only the number + OTP (no full SMS text),
#                               and the OTP group message is short too.
# OFF : the full SMS text is shown again (V2 style, with message).
# When NUMBER TEMPLATE V2 is OFF this switch has no effect.

def is_short_sms_on():
    return is_number_template_v2_on() and get_switch("short_sms", True)

def set_short_sms(enabled):
    set_switch("short_sms", enabled)

# ==================== MULTI NUMBER (2 / 3 NUMBERS PER CLICK) ====================
# Admin -> SYSTEM CONFIGURATION -> NUMBER MANAGE.
# Both OFF (default): every click gives 1 number.
# 2 NUMBERS ON : every click (country / custom range / NEW NUMBER) gives 2 numbers.
# 3 NUMBERS ON : every click gives 3 numbers. (Only one of the two can be ON at a time.)

def get_numbers_per_click():
    if get_switch("multi_num_3", False):
        return 3
    if get_switch("multi_num_2", False):
        return 2
    return 1

def build_number_text_v2(flag, num=None, otp=None, sms=None):
    """V2 number message: just the flag + NEW NUMBER (the number itself is a copy button)."""
    text = f"{flag} <b>NEW NUMBER</b>"
    if otp:
        text += f"\n🔑 <code>{html.escape(str(otp))}</code>"
    if sms and not is_short_sms_on():
        text += f"\n📩 <code>{html.escape(str(sms))}</code>"
    return text

def build_otp_text_v2(flag, num, otp, sms=None):
    """V2 OTP message: short and neat."""
    return (
        f"✅ <b>OTP RECEIVED</b> ✅\n\n"
        f"<blockquote>{flag} <code>+{num}</code></blockquote>\n"
        f"<blockquote>🔑 <code>{html.escape(str(otp))}</code></blockquote>"
        + (f"\n<blockquote>📩 FULL SMS:\n<code>{html.escape(str(sms))}</code></blockquote>" if (sms and not is_short_sms_on()) else "")
    )

def build_group_text_short(flag, masked_number, otp):
    """Short OTP group message (V2 + SHORT SMS): flag + masked number + OTP only."""
    return (
        f"✅ <b>OTP RECEIVED</b> ✅\n\n"
        f"<blockquote>{flag} <code>{masked_number}</code></blockquote>\n"
        f"<blockquote>🔑 <code>{html.escape(str(otp))}</code></blockquote>"
    )

def build_otp_keyboard_v2(otp):
    """One-tap copy button for the OTP (V2 only)."""
    otp = str(otp or "").strip()
    if CopyTextButton is None or not otp or otp == "N/A":
        return None
    return InlineKeyboardMarkup([[
        InlineKeyboardButton(f"🔑 {otp}", copy_text=CopyTextButton(text=otp), style="success")
    ]])

_CC_TWO_DIGIT = {
    "20", "27", "30", "31", "32", "33", "34", "36", "39", "40", "41", "43", "44", "45", "46", "47", "48", "49",
    "51", "52", "53", "54", "55", "56", "57", "58", "60", "61", "62", "63", "64", "65", "66",
    "81", "82", "84", "86", "90", "91", "92", "93", "94", "95", "98",
}

def split_country_code(num):
    """(country code, rest). Calling codes are 1 digit (1, 7), a known 2 digit one, or 3 digits."""
    d = re.sub(r"\D", "", str(num))
    size = 1 if d[:1] in ("1", "7") else 2 if d[:2] in _CC_TWO_DIGIT else 3
    return d[:size], d[size:]

def _copy_button(label, value, style):
    if CopyTextButton is not None:
        return InlineKeyboardButton(label, copy_text=CopyTextButton(text=value), style=style)
    return InlineKeyboardButton(label, callback_data=f"copy_text_{value}", style=style)

# Per-user "prefix off" choice (saved in the database, survives restarts)
PREFIX_PREF_SECTION = "prefix_off"

def is_prefix_off(uid):
    return bool(load_data(PREFIX_PREF_SECTION).get(str(uid)))

def set_prefix_off(uid, off):
    prefs = load_data(PREFIX_PREF_SECTION)
    if off:
        prefs[str(uid)] = True
    else:
        prefs.pop(str(uid), None)
    save_data(prefs, PREFIX_PREF_SECTION)

def apply_prefix_pref(text, off, nums=()):
    """Remove (or put back) the country code on numbers written inside the message text."""
    if off:
        return re.sub(r"<code>\+(\d{8,15})</code>",
                      lambda m: f"<code>{split_country_code(m.group(1))[1]}</code>", text)
    for n in nums:
        text = text.replace(f"<code>{split_country_code(n)[1]}</code>", f"<code>+{n}</code>")
    return text

def build_number_keyboard(num=None, v2=False, flag="", sid="", nums=None, uid=None):
    new_btn = InlineKeyboardButton("🔄 NEW NUMBER", callback_data="same_range", style="success")
    grp_btn = InlineKeyboardButton("📢 CHECK OTP GROUP", url=OTP_GROUP_LINK, style="primary")
    all_nums = [str(n) for n in (nums or ([num] if num else []))]
    off = is_prefix_off(uid)
    toggle_btn = InlineKeyboardButton(
        "➕ PREFIX ON" if off else "✂️ PREFIX OFF",
        callback_data=f"pfx:{0 if off else 1}:{','.join(all_nums)}",
        style="primary")
    if not v2:
        return InlineKeyboardMarkup([[toggle_btn], [new_btn], [grp_btn]])

    rows = []
    # 1) platform / service
    if sid:
        rows.append([InlineKeyboardButton(f"📱 {sid}", callback_data="noop_svc", style="primary")])
    # 2) flag + number — tap = copy (one button per number)
    for _n in all_nums:
        shown = split_country_code(_n)[1] if off else f"+{_n}"
        rows.append([_copy_button(f"{flag} {shown}".strip(), shown, "success")])
    # 3) change country + prefix on/off, then NEW NUMBER + OTP GROUP side by side
    rows.append([InlineKeyboardButton("🌍 CHANGE COUNTRY", callback_data="change_country", style="danger"),
                 toggle_btn])
    rows.append([new_btn, grp_btn])
    return InlineKeyboardMarkup(rows)

def _plain_number_keyboard():
    """Last-resort keyboard (no colours, no copy button) used only if the normal one fails."""
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔄 NEW NUMBER", callback_data="same_range")],
        [InlineKeyboardButton("📢 CHECK OTP GROUP", url=OTP_GROUP_LINK)],
    ])

def _downgrade_keyboard(kb):
    """Same buttons without colours; a copy button becomes a normal button that shows the
    value when tapped. Used only if Telegram refuses the normal keyboard."""
    try:
        rows = []
        for row in kb.inline_keyboard:
            new = []
            for b in row:
                ct = getattr(b, "copy_text", None)
                if ct is None:
                    ct = (getattr(b, "api_kwargs", None) or {}).get("copy_text")
                val = ct.get("text") if isinstance(ct, dict) else getattr(ct, "text", None)
                if val:
                    new.append(InlineKeyboardButton(b.text, callback_data=f"copy_text_{val}"))
                elif getattr(b, "url", None):
                    new.append(InlineKeyboardButton(b.text, url=b.url))
                elif getattr(b, "callback_data", None):
                    new.append(InlineKeyboardButton(b.text, callback_data=b.callback_data))
            if new:
                rows.append(new)
        return InlineKeyboardMarkup(rows) if rows else _plain_number_keyboard()
    except Exception:
        return _plain_number_keyboard()

def _safe_number_keyboard(*args, **kwargs):
    try:
        return build_number_keyboard(*args, **kwargs)
    except Exception as e:
        print(f"⚠️ Number keyboard build error (using a plain keyboard instead): {e}")
        return _plain_number_keyboard()

# ==================== REFERRAL / WITHDRAW CONFIGURATION ====================
# (referral reward is now set from Admin -> SYSTEM CONFIGURATION -> REFER CONTROL)
DEFAULT_MIN_WITHDRAW = 30   # fallback used only if site_settings has never been saved
BDT_TO_USD_RATE = 120       # used only to show the admin a USD estimate for BINANCE withdraws
MAX_WITHDRAW = 10000

# ==================== PAYMENT METHOD ENABLE / DISABLE ====================
# BKASH, NAGAD, ROCKET and BINANCE are all ON by default. Admin can turn any
# of them off from ADMIN PANEL → PAYMENT SETUP; disabled methods are
# simply hidden from the user's withdraw method list.
DEFAULT_PAYMENT_FLAGS = {
    "pm_bkash": True,
    "pm_nagad": True,
}

PAYMENT_METHOD_LABELS = {
    "pm_bkash": "📱 BKASH",
    "pm_nagad": "💵 NAGAD",
}

PAYMENT_METHOD_NAMES = {
    "pm_bkash": "BKASH",
    "pm_nagad": "NAGAD",
}

def get_payment_flags():
    return {k: get_switch(k, d) for k, d in DEFAULT_PAYMENT_FLAGS.items()}

def is_payment_method_enabled(key):
    return get_switch(key, DEFAULT_PAYMENT_FLAGS.get(key, True))

def set_payment_method_enabled(key, enabled):
    set_switch(key, enabled)

# ==================== PER-METHOD MINIMUM WITHDRAW ====================
# Each payment method (BKASH/NAGAD/ROCKET/BINANCE) has its own minimum
# withdraw amount, set from ADMIN PANEL → PAYMENT SETUP → MINIMUM WITHDRAW LIMITS.

def get_min_withdraw_map():
    settings = load_data(SITE_SETTINGS_FILE)
    raw = settings.get("min_withdraw")
    raw = raw if isinstance(raw, dict) else {}
    result = {}
    for key in PAYMENT_METHOD_LABELS:
        try:
            amount = float(raw.get(key, DEFAULT_MIN_WITHDRAW))
            result[key] = amount if amount > 0 else DEFAULT_MIN_WITHDRAW
        except (TypeError, ValueError):
            result[key] = DEFAULT_MIN_WITHDRAW
    return result

def get_min_withdraw(key=None):
    """With a specific pm_xxx key, returns that method's own minimum withdraw.
    With no key (used before the user has picked a method), returns the lowest
    minimum among currently-enabled methods, so the initial balance gate is as
    permissive as possible."""
    amounts = get_min_withdraw_map()
    if key is None:
        enabled = [amounts[k] for k in amounts if is_payment_method_enabled(k)]
        return min(enabled) if enabled else DEFAULT_MIN_WITHDRAW
    return amounts.get(key, DEFAULT_MIN_WITHDRAW)

def set_min_withdraw(key, amount):
    settings = load_data(SITE_SETTINGS_FILE)
    raw = settings.get("min_withdraw")
    raw = dict(raw) if isinstance(raw, dict) else {}
    raw[key] = float(amount)
    settings["min_withdraw"] = raw
    save_data(settings, SITE_SETTINGS_FILE)

request_queue = asyncio.Queue()
MAX_WORKERS = 5000

client_async = httpx.AsyncClient(
    timeout=httpx.Timeout(connect=3.0, read=8.0, write=5.0, pool=3.0),
    headers={"X-API-Key": API_KEY},
    limits=httpx.Limits(max_connections=60, max_keepalive_connections=20)
)

active_numbers = {}
last_range = {}
last_service = {}   # uid -> {"range": ..., "sid": ...}  (platform shown on the V2 number message)
CHECK_INTERVAL = 2.0       # poll speed while someone is waiting for an OTP
IDLE_CHECK_INTERVAL = 8.0  # sleep time when no number is waiting (no API call made)
monitor_wake = asyncio.Event()   # set the moment a number is taken, so the OTP monitor wakes up instantly

# ==================== LIVEACCESS CACHE ====================
_liveaccess_cache = {"services": []}
LIVEACCESS_REFRESH_INTERVAL = 60

async def _do_liveaccess_fetch():
    global _liveaccess_cache
    try:
        r = await client_async.get(f"{BASE_URL}/api/liveaccess")
        data = r.json()
        if data.get("status") == "ok":
            svcs = data.get("services", [])
            if svcs:
                _liveaccess_cache["services"] = svcs
                print(f"[liveaccess] cache updated — {len(svcs)} service(s)")
    except Exception as e:
        print(f"[liveaccess] fetch error: {e}")

async def liveaccess_refresh_loop():
    while True:
        await _do_liveaccess_fetch()
        await asyncio.sleep(LIVEACCESS_REFRESH_INTERVAL)

def get_cached_services():
    return _liveaccess_cache["services"]

# ==================== CHECK IF USER IS ADMIN ====================

def is_admin(user_id):
    return user_id in ADMINS

# ==================== UNIFIED DATABASE (real SQLite database file) ====================
# users, paid_sms, user_stats, referral_data, banned_users, withdraw_requests, datarange —
# All these sections live in a single SQLite database file (DATABASE_FILE). activity_logs stays in a separate json file.

_DB_SECTION_DEFAULTS = {
    BANNED_USERS_FILE: [],
}

_DB_CONN = None
_DB_CACHE = {}   # section -> JSON text (write-through cache, avoids disk reads)
_SWITCH_CACHE = {}   # switch name -> "ON" / "OFF" (mirror of the `switches` table)

def get_switch(name, default=False):
    """Every admin ON/OFF switch lives as ONE row (name -> 'ON'/'OFF') in the
    `switches` table of the main database. Rows are updated in place, so
    nothing piles up over time."""
    _get_db_connection()
    state = _SWITCH_CACHE.get(name)
    if state is None:
        return bool(default)
    return state == "ON"

def set_switch(name, on):
    conn = _get_db_connection()
    state = "ON" if on else "OFF"
    if _SWITCH_CACHE.get(name) == state:
        return
    conn.execute(
        "INSERT INTO switches (name, state) VALUES (?, ?) "
        "ON CONFLICT(name) DO UPDATE SET state = excluded.state",
        (name, state)
    )
    conn.commit()
    _SWITCH_CACHE[name] = state

def _migrate_switches(conn):
    """One-time, safe to repeat: pull old switch values out of site_settings
    into the switches table, then remove the old copies."""
    for name, state in conn.execute("SELECT name, state FROM switches"):
        _SWITCH_CACHE[name] = state

    def put(name, on):
        if name not in _SWITCH_CACHE:
            set_switch(name, on)

    settings = load_data(SITE_SETTINGS_FILE)
    changed = False
    for key in ("button_flags", "payment_flags"):
        old = settings.pop(key, None)
        changed = True if old is not None else changed
        if isinstance(old, dict):
            for k, v in old.items():
                put(k, bool(v))
    old = settings.pop("disabled_services", None)
    changed = True if old is not None else changed
    if isinstance(old, list):
        for sid in old:
            put("svc_" + str(sid), False)
    for key in ("old_number_delete", "number_template_v2"):
        if key in settings:
            put(key, bool(settings.pop(key)))
            changed = True
    if changed:
        save_data(settings, SITE_SETTINGS_FILE)

    for k, d in DEFAULT_BUTTON_FLAGS.items():
        put(k, d)
    for k, d in DEFAULT_PAYMENT_FLAGS.items():
        put(k, d)
    put("old_number_delete", False)
    put("number_template_v2", True)
    put("short_sms", True)
    put("multi_num_2", False)
    put("multi_num_3", False)

def _get_db_connection():
    global _DB_CONN
    if _DB_CONN is None:
        conn = sqlite3.connect(DATABASE_FILE, check_same_thread=False)
        try:
            # DELETE mode = no permanent -wal / -shm files. If an older run left the
            # database in WAL mode, this switches it back and merges + removes them.
            conn.execute("PRAGMA journal_mode=DELETE")
            conn.execute("PRAGMA synchronous=FULL")
        except Exception:
            pass
        conn.execute(
            "CREATE TABLE IF NOT EXISTS sections ("
            "  section TEXT PRIMARY KEY,"
            "  data TEXT NOT NULL"
            ")"
        )
        conn.execute(
            "CREATE TABLE IF NOT EXISTS switches ("
            "  name TEXT PRIMARY KEY,"
            "  state TEXT NOT NULL CHECK (state IN ('ON','OFF'))"
            ")"
        )
        conn.commit()
        _DB_CONN = conn
        _migrate_switches(conn)
        try:
            if os.path.exists(ACTIVITY_LOGS_FILE):
                os.remove(ACTIVITY_LOGS_FILE)
        except OSError:
            pass
    return _DB_CONN
# ==================== MULTI API PANEL DATABASE ====================

def init_api_panels_db():
    conn = _get_db_connection()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS api_panels (
            provider_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            provider_type TEXT NOT NULL,
            base_url TEXT NOT NULL,
            api_key TEXT NOT NULL,
            enabled INTEGER DEFAULT 1,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()


def get_api_panels():
    init_api_panels_db()
    conn = _get_db_connection()

    rows = conn.execute("""
        SELECT provider_id, name, provider_type,
               base_url, api_key, enabled
        FROM api_panels
        ORDER BY created_at ASC
    """).fetchall()

    return [
        {
            "provider_id": row[0],
            "name": row[1],
            "provider_type": row[2],
            "base_url": row[3],
            "api_key": row[4],
            "enabled": bool(row[5])
        }
        for row in rows
    ]


def add_api_panel(provider_id, name, provider_type, base_url, api_key):
    init_api_panels_db()
    conn = _get_db_connection()

    conn.execute("""
        INSERT INTO api_panels
        (provider_id, name, provider_type, base_url, api_key, enabled)
        VALUES (?, ?, ?, ?, ?, 1)
    """, (
        str(provider_id),
        str(name),
        str(provider_type),
        str(base_url).rstrip("/"),
        str(api_key)
    ))
    conn.commit()


def set_api_panel_status(provider_id, enabled):
    init_api_panels_db()
    conn = _get_db_connection()

    conn.execute("""
        UPDATE api_panels
        SET enabled = ?
        WHERE provider_id = ?
    """, (1 if enabled else 0, str(provider_id)))

    conn.commit()


def delete_api_panel(provider_id):
    init_api_panels_db()
    conn = _get_db_connection()

    conn.execute(
        "DELETE FROM api_panels WHERE provider_id = ?",
        (str(provider_id),)
    )
    conn.commit()


def get_api_panel(provider_id):
    for panel in get_api_panels():
        if panel["provider_id"] == str(provider_id):
            return panel

    return None

# ==================== END MULTI API PANEL DATABASE ====================

def load_data(section=USER_DATA_FILE):
    # activity log is no longer stored anywhere
    if section == ACTIVITY_LOGS_FILE:
        return []

    default = _DB_SECTION_DEFAULTS.get(section, {})
    text = _DB_CACHE.get(section)
    if text is None:
        conn = _get_db_connection()
        row = conn.execute("SELECT data FROM sections WHERE section = ?", (section,)).fetchone()
        if row is None:
            return default
        text = row[0]
        _DB_CACHE[section] = text
    try:
        value = json.loads(text)
    except:
        return default
    return value if isinstance(value, type(default)) else default

def save_data(data, section=USER_DATA_FILE):
    text = json.dumps(data)
    if _DB_CACHE.get(section) == text:
        return  # nothing changed — skip the disk write
    conn = _get_db_connection()
    conn.execute(
        "INSERT INTO sections (section, data) VALUES (?, ?) "
        "ON CONFLICT(section) DO UPDATE SET data = excluded.data",
        (section, text)
    )
    conn.commit()
    _DB_CACHE[section] = text

# ==================== WITHDRAW DATA FUNCTIONS ====================

def load_withdraw_requests():
    return load_data(WITHDRAW_DATA_FILE)

def save_withdraw_requests(data):
    save_data(data, WITHDRAW_DATA_FILE)

def generate_payment_id():
    return ''.join(random.choices(string.ascii_lowercase + string.digits, k=20))

# ==================== BANNED USERS FUNCTIONS ====================

def load_banned_users():
    return load_data(BANNED_USERS_FILE)

def save_banned_users(banned_list):
    save_data(banned_list, BANNED_USERS_FILE)

def is_user_banned(uid):
    banned_list = load_banned_users()
    return str(uid) in banned_list

def ban_user(uid):
    banned_list = load_banned_users()
    uid_str = str(uid)
    if uid_str not in banned_list:
        banned_list.append(uid_str)
        save_banned_users(banned_list)
        return True
    return False

def unban_user(uid):
    banned_list = load_banned_users()
    uid_str = str(uid)
    if uid_str in banned_list:
        banned_list.remove(uid_str)
        save_banned_users(banned_list)
        return True
    return False

# ==================== REFERRAL DATA FUNCTIONS ====================

def load_referral_data():
    return load_data(REFERRAL_DATA_FILE)

def save_referral_data(data):
    save_data(data, REFERRAL_DATA_FILE)

def update_referral_count(uid, count):
    referral_data = load_referral_data()
    uid_str = str(uid)
    if uid_str not in referral_data:
        referral_data[uid_str] = {"referral_count": 0}
    referral_data[uid_str]["referral_count"] = count
    save_referral_data(referral_data)

def add_referral_earning(uid, amount):
    rd = load_referral_data()
    e = rd.setdefault(str(uid), {"referral_count": 0})
    e["earned"] = round(float(e.get("earned", 0.0)) + float(amount), 4)
    save_referral_data(rd)

def get_referral_count(uid):
    referral_data = load_referral_data()
    uid_str = str(uid)
    return referral_data.get(uid_str, {}).get("referral_count", 0)

# ==================== DATA RANGE FILE ====================

def load_range_db():
    return load_data(DATA_RANGE_FILE)

def save_range_db(data):
    save_data(data, DATA_RANGE_FILE)

_range_pending = {}   # numbers taken but not yet written to the database (flushed every ~2s)

def save_number_range_info(uid, number, range_text, sid=""):
    # Fast path: only remember it in memory here. A background task writes it to the DB in one
    # batch, so taking a number never waits for a big JSON load/dump + disk write.
    flag, name = get_country_info(number)
    n = normalize_number(number)
    _range_pending[n] = {
        "user_id": str(uid),
        "number": f"+{n}",
        "range": range_text,
        "country": f"{flag} {name}",
        "sid": sid or ""
    }

def get_range_record(number):
    n = normalize_number(number)
    rec = _range_pending.get(n)
    if rec is not None:
        return rec
    return load_range_db().get(n)

def flush_range_pending():
    if not _range_pending:
        return
    batch = dict(_range_pending)
    try:
        db = load_range_db()
        db.update(batch)
        save_range_db(db)
    except Exception as e:
        print(f"Range flush error: {e}")
        return
    for k, v in batch.items():
        if _range_pending.get(k) is v:
            _range_pending.pop(k, None)

async def range_flush_loop():
    while True:
        await asyncio.sleep(2)
        try:
            flush_range_pending()
        except Exception as e:
            print(f"Range flush loop error: {e}")

# ==================== COUNTRY MAPPING SECTION ====================

def get_country_info(number):
    number = str(number).strip()

    country_map = {
        "2376": ("🇨🇲", "Cameroon"),
        "2250": ("🇨🇮", "Ivory Coast"),
        "2613": ("🇲🇬", "Madagascar"),
        "4077": ("🇷🇴", "Romania"),
        "237": ("🇨🇲", "Cameroon"),
        "225": ("🇨🇮", "Ivory Coast"),
        "261": ("🇲🇬", "Madagascar"),
        "20": ("🇪🇬", "Egypt"),
        "27": ("🇿🇦", "South Africa"),
        "234": ("🇳🇬", "Nigeria"),
        "254": ("🇰🇪", "Kenya"),
        "233": ("🇬🇭", "Ghana"),
        "212": ("🇲🇦", "Morocco"),
        "213": ("🇩🇿", "Algeria"),
        "216": ("🇹🇳", "Tunisia"),
        "218": ("🇱🇾", "Libya"),
        "249": ("🇸🇩", "Sudan"),
        "251": ("🇪🇹", "Ethiopia"),
        "252": ("🇸🇴", "Somalia"),
        "253": ("🇩🇯", "Djibouti"),
        "255": ("🇹🇿", "Tanzania"),
        "256": ("🇺🇬", "Uganda"),
        "257": ("🇧🇮", "Burundi"),
        "258": ("🇲🇿", "Mozambique"),
        "260": ("🇿🇲", "Zambia"),
        "263": ("🇿🇼", "Zimbabwe"),
        "264": ("🇳🇦", "Namibia"),
        "265": ("🇲🇼", "Malawi"),
        "266": ("🇱🇸", "Lesotho"),
        "267": ("🇧🇼", "Botswana"),
        "268": ("🇸🇿", "Swaziland"),
        "269": ("🇰🇲", "Comoros"),
        "220": ("🇬🇲", "Gambia"),
        "221": ("🇸🇳", "Senegal"),
        "222": ("🇲🇷", "Mauritania"),
        "223": ("🇲🇱", "Mali"),
        "224": ("🇬🇳", "Guinea"),
        "226": ("🇧🇫", "Burkina Faso"),
        "227": ("🇳🇪", "Niger"),
        "228": ("🇹🇬", "Togo"),
        "229": ("🇧🇯", "Benin"),
        "230": ("🇲🇺", "Mauritius"),
        "231": ("🇱🇷", "Liberia"),
        "232": ("🇸🇱", "Sierra Leone"),
        "235": ("🇹🇩", "Chad"),
        "236": ("🇨🇫", "Central African Republic"),
        "238": ("🇨🇻", "Cape Verde"),
        "239": ("🇸🇹", "Sao Tome and Principe"),
        "240": ("🇬🇶", "Equatorial Guinea"),
        "241": ("🇬🇦", "Gabon"),
        "242": ("🇨🇬", "Congo"),
        "243": ("🇨🇩", "DR Congo"),
        "244": ("🇦🇴", "Angola"),
        "245": ("🇬🇼", "Guinea-Bissau"),
        "247": ("🇸🇭", "Saint Helena"),
        "248": ("🇸🇨", "Seychelles"),
        "250": ("🇷🇼", "Rwanda"),
        "290": ("🇸🇭", "Saint Helena"),
        "291": ("🇪🇷", "Eritrea"),
        "40": ("🇷🇴", "Romania"),
        "44": ("🇬🇧", "United Kingdom"),
        "33": ("🇫🇷", "France"),
        "49": ("🇩🇪", "Germany"),
        "39": ("🇮🇹", "Italy"),
        "34": ("🇪🇸", "Spain"),
        "31": ("🇳🇱", "Netherlands"),
        "32": ("🇧🇪", "Belgium"),
        "41": ("🇨🇭", "Switzerland"),
        "43": ("🇦🇹", "Austria"),
        "46": ("🇸🇪", "Sweden"),
        "47": ("🇳🇴", "Norway"),
        "45": ("🇩🇰", "Denmark"),
        "358": ("🇫🇮", "Finland"),
        "351": ("🇵🇹", "Portugal"),
        "353": ("🇮🇪", "Ireland"),
        "36": ("🇭🇺", "Hungary"),
        "48": ("🇵🇱", "Poland"),
        "380": ("🇺🇦", "Ukraine"),
        "370": ("🇱🇹", "Lithuania"),
        "371": ("🇱🇻", "Latvia"),
        "372": ("🇪🇪", "Estonia"),
        "373": ("🇲🇩", "Moldova"),
        "374": ("🇦🇲", "Armenia"),
        "375": ("🇧🇾", "Belarus"),
        "376": ("🇦🇩", "Andorra"),
        "377": ("🇲🇨", "Monaco"),
        "381": ("🇷🇸", "Serbia"),
        "382": ("🇲🇪", "Montenegro"),
        "385": ("🇭🇷", "Croatia"),
        "386": ("🇸🇮", "Slovenia"),
        "387": ("🇧🇦", "Bosnia and Herzegovina"),
        "389": ("🇲🇰", "North Macedonia"),
        "350": ("🇬🇮", "Gibraltar"),
        "352": ("🇱🇺", "Luxembourg"),
        "354": ("🇮🇸", "Iceland"),
        "355": ("🇦🇱", "Albania"),
        "356": ("🇲🇹", "Malta"),
        "357": ("🇨🇾", "Cyprus"),
        "359": ("🇧🇬", "Bulgaria"),
        "421": ("🇸🇰", "Slovakia"),
        "420": ("🇨🇿", "Czech Republic"),
        "298": ("🇫🇴", "Faroe Islands"),
        "299": ("🇬🇱", "Greenland"),
        "1": ("🇺🇸", "United States"),
        "7": ("🇷🇺", "Russia"),
        "91": ("🇮🇳", "India"),
        "92": ("🇵🇰", "Pakistan"),
        "880": ("🇧🇩", "Bangladesh"),
        "86": ("🇨🇳", "China"),
        "81": ("🇯🇵", "Japan"),
        "82": ("🇰🇷", "South Korea"),
        "84": ("🇻🇳", "Vietnam"),
        "66": ("🇹🇭", "Thailand"),
        "62": ("🇮🇩", "Indonesia"),
        "60": ("🇲🇾", "Malaysia"),
        "65": ("🇸🇬", "Singapore"),
        "63": ("🇵🇭", "Philippines"),
        "95": ("🇲🇲", "Myanmar"),
        "94": ("🇱🇰", "Sri Lanka"),
        "977": ("🇳🇵", "Nepal"),
        "93": ("🇦🇫", "Afghanistan"),
        "98": ("🇮🇷", "Iran"),
        "90": ("🇹🇷", "Turkey"),
        "964": ("🇮🇶", "Iraq"),
        "963": ("🇸🇾", "Syria"),
        "961": ("🇱🇧", "Lebanon"),
        "962": ("🇯🇴", "Jordan"),
        "965": ("🇰🇼", "Kuwait"),
        "966": ("🇸🇦", "Saudi Arabia"),
        "967": ("🇾🇪", "Yemen"),
        "968": ("🇴🇲", "Oman"),
        "971": ("🇦🇪", "United Arab Emirates"),
        "972": ("🇮🇱", "Israel"),
        "973": ("🇧🇭", "Bahrain"),
        "974": ("🇶🇦", "Qatar"),
        "994": ("🇦🇿", "Azerbaijan"),
        "995": ("🇬🇪", "Georgia"),
        "996": ("🇰🇬", "Kyrgyzstan"),
        "992": ("🇹🇯", "Tajikistan"),
        "993": ("🇹🇲", "Turkmenistan"),
        "998": ("🇺🇿", "Uzbekistan"),
        "855": ("🇰🇭", "Cambodia"),
        "856": ("🇱🇦", "Laos"),
        "976": ("🇲🇳", "Mongolia"),
        "850": ("🇰🇵", "North Korea"),
        "55": ("🇧🇷", "Brazil"),
        "52": ("🇲🇽", "Mexico"),
        "54": ("🇦🇷", "Argentina"),
        "57": ("🇨🇴", "Colombia"),
        "51": ("🇵🇪", "Peru"),
        "58": ("🇻🇪", "Venezuela"),
        "56": ("🇨🇱", "Chile"),
        "593": ("🇪🇨", "Ecuador"),
        "591": ("🇧🇴", "Bolivia"),
        "595": ("🇵🇾", "Paraguay"),
        "598": ("🇺🇾", "Uruguay"),
        "502": ("🇬🇹", "Guatemala"),
        "503": ("🇸🇻", "El Salvador"),
        "504": ("🇭🇳", "Honduras"),
        "506": ("🇨🇷", "Costa Rica"),
        "507": ("🇵🇦", "Panama"),
        "509": ("🇭🇹", "Haiti"),
        "501": ("🇧🇿", "Belize"),
        "61": ("🇦🇺", "Australia"),
        "64": ("🇳🇿", "New Zealand"),
        "675": ("🇵🇬", "Papua New Guinea"),
        "679": ("🇫🇯", "Fiji"),
        "1246": ("🇧🇧", "Barbados"),
        "1876": ("🇯🇲", "Jamaica"),
        "53": ("🇨🇺", "Cuba"),
        "592": ("🇬🇾", "Guyana"),
    }

    clean_num = str(number).replace('+', '').replace(' ', '').replace('-', '').strip()
    sorted_prefixes = sorted(country_map.keys(), key=len, reverse=True)

    for prefix in sorted_prefixes:
        if clean_num.startswith(prefix):
            return country_map[prefix]

    return ("🌍", "Unknown")

# ==================== SERVICE DETECTION SECTION ====================

def detect_service(full_sms):
    if not full_sms:
        return "SMS SERVICE"

    sms_lower = full_sms.lower()

    service_keywords = {
        "facebook": "FACEBOOK", "fb": "FACEBOOK",
        "instagram": "INSTAGRAM", "insta": "INSTAGRAM",
        "tiktok": "TIKTOK",
        "twitter": "TWITTER", "x.com": "TWITTER",
        "snapchat": "SNAPCHAT", "snap": "SNAPCHAT",
        "whatsapp": "WHATSAPP",
        "telegram": "TELEGRAM",
        "discord": "DISCORD",
        "messenger": "MESSENGER",
        "linkedin": "LINKEDIN",
        "google": "GOOGLE", "gmail": "GOOGLE",
        "amazon": "AMAZON",
        "microsoft": "MICROSOFT", "outlook": "MICROSOFT",
        "yahoo": "YAHOO",
        "paypal": "PAYPAL",
        "binance": "BINANCE",
        "coinbase": "COINBASE",
        "spotify": "SPOTIFY",
        "netflix": "NETFLIX",
        "uber": "UBER",
        "apple": "APPLE", "icloud": "APPLE",
        "bkash": "BKASH",
        "nagad": "NAGAD",
        "stripe": "STRIPE",
        "line": "LINE",
        "wechat": "WECHAT",
        "viber": "VIBER",
        "signal": "SIGNAL",
        "pubg": "PUBG",
        "free fire": "FREE FIRE",
    }

    for keyword, service_name in sorted(service_keywords.items(), key=lambda x: len(x[0]), reverse=True):
        if keyword in sms_lower:
            return service_name

    return "SMS SERVICE"

# ==================== KEYBOARDS SECTION ====================
# GET 2FA and SEARCH OTP button positions were swapped

def main_keyboard(user_id):
    keyboard = [
        [
            KeyboardButton(
                text=tr(user_id, "btn_get_number"),
                style="success"
            )
        ]
    ]

    # All the optional/toggleable buttons are collected into one flat list
    # (in display order) and then packed two-per-row. This way, if one
    # button in what used to be a "pair" is disabled from MANAGE BUTTONS,
    # the other one doesn't end up alone in a full-width row — it just
    # shifts up and pairs with the next enabled button in the list.
    optional_buttons = []

    if is_button_enabled("btn_search_otp"):
        optional_buttons.append(KeyboardButton(text=tr(user_id, "btn_search_otp"), style="primary"))
    if is_button_enabled("btn_2fa"):
        optional_buttons.append(KeyboardButton(text=tr(user_id, "btn_2fa"), style="danger"))

    optional_buttons.append(KeyboardButton(text=tr(user_id, "btn_balance"), style="success"))
    if is_button_enabled("btn_refer"):
        optional_buttons.append(KeyboardButton(text=tr(user_id, "btn_refer"), style="primary"))

    if is_button_enabled("btn_profile"):
        optional_buttons.append(KeyboardButton(text=tr(user_id, "btn_profile"), style="primary"))
    if is_button_enabled("btn_leaderboard"):
        optional_buttons.append(KeyboardButton(text=tr(user_id, "btn_leaderboard"), style="danger"))
    if is_button_enabled("btn_support"):
        optional_buttons.append(KeyboardButton(text=tr(user_id, "btn_support"), style="primary"))
    if is_button_enabled("btn_traffic"):
        optional_buttons.append(KeyboardButton(text=tr(user_id, "btn_traffic"), style="success"))

    for i in range(0, len(optional_buttons), 2):
        keyboard.append(optional_buttons[i:i + 2])

    if is_admin(user_id):
        keyboard.append([
            KeyboardButton(
                text=tr(user_id, "btn_admin_panel"),
                style="danger"
            )
        ])

    return ReplyKeyboardMarkup(
        keyboard,
        resize_keyboard=True
    )

def cancel_keyboard():
    keyboard = [[KeyboardButton("❌ CANCEL", style="danger")]]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def admin_main_keyboard():
    keyboard = [
        [KeyboardButton("👥 USER MANAGEMENT", style="success"), KeyboardButton("💳 PAYMENT SETUP", style="success")],
        [KeyboardButton("⚙️ SYSTEM CONFIGURATION", style="success")],
        [KeyboardButton("📡 MANAGE API PANELS", style="primary")],
        [KeyboardButton("🔙 BACK TO MAIN", style="danger")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
def api_panel_keyboard():
    keyboard = [
        [KeyboardButton("➕ ADD API PANEL", style="success")],
        [KeyboardButton("📋 ALL API PANELS", style="primary")],
        [KeyboardButton("✏️ EDIT API PANEL", style="primary")],
        [KeyboardButton("🔄 ENABLE / DISABLE PANEL", style="primary")],
        [KeyboardButton("🗑 DELETE API PANEL", style="danger")],
        [KeyboardButton("🔙 BACK TO ADMIN", style="danger")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def user_management_keyboard():
    keyboard = [
        [KeyboardButton("📢 BROADCAST", style="success"), KeyboardButton("🆔 ALL USER ID", style="primary")],
        [KeyboardButton("📜 BAN USER LIST", style="primary"), KeyboardButton("💰 ALL USER BALANCE", style="primary")],
        [KeyboardButton("🔙 BACK TO ADMIN", style="danger")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def system_config_keyboard():
    keyboard = [
        [KeyboardButton("📈 TODAY ALL STATUS", style="success"), KeyboardButton("👤 USER STATUS CHECK", style="success")],
        [KeyboardButton("⛔ BAN USER", style="danger"), KeyboardButton("🔓 UNBAN USER", style="primary")],
        [KeyboardButton("📜 BAN USER LIST", style="primary"), KeyboardButton("💱 OTP RATE", style="primary")],
        [KeyboardButton("➖ REMOVE BALANCE", style="danger"), KeyboardButton("➕ ADD BALANCE", style="success")],
        [KeyboardButton("📡 MANAGE SERVICES", style="primary"), KeyboardButton("🔘 MANAGE BUTTONS", style="primary")],
        [KeyboardButton("🔢 NUMBER MANAGE", style="primary"), KeyboardButton("🎁 REFER CONTROL", style="primary")],
        [KeyboardButton("🔐 FORCE JOIN", style="primary")],
        [KeyboardButton("🔙 BACK TO ADMIN", style="danger")]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)

def withdraw_method_keyboard():
    flags = get_payment_flags()
    styles = {"pm_bkash": "success", "pm_nagad": "success", "pm_rocket": "primary", "pm_binance": "primary"}
    buttons = [
        KeyboardButton(PAYMENT_METHOD_LABELS[key], style=styles[key])
        for key in ("pm_bkash", "pm_nagad", "pm_rocket", "pm_binance")
        if flags.get(key, True)
    ]
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    rows.append([KeyboardButton("❌ CANCEL", style="danger")])
    return ReplyKeyboardMarkup(rows, resize_keyboard=True)

# ==================== HELPER FUNCTIONS SECTION ====================

def format_balance(balance):
    return f"{balance:.2f}"

def extract_otp(text):
    if not text or text == "No Content":
        return "N/A"
    text = str(text)
    # 123-456 / 123 456 (WhatsApp etc.)
    split_otp = re.search(r'(?<!\d)(?<!\d[ -])(\d{3})[\s\-–](\d{3})(?![ -]?\d)', text)
    if split_otp:
        return split_otp.group(1) + split_otp.group(2)
    # a code standing on its own, then a code stuck to letters (code123456, 验证码123456)
    match = (re.search(r'\b(\d{4,8})\b', text)
             or re.search(r'(?<!\d)(\d{4,8})(?!\d)', text))
    return match.group(1) if match else "N/A"

def normalize_number(num):
    return re.sub(r'\D', '', str(num))

def mask_number(num):
    if len(num) > 6:
        return f"{num[:4]}****{num[-6:]}"
    return num

def get_date_reset_time():
    now = datetime.now()
    today_midnight = datetime(now.year, now.month, now.day, 0, 0, 0)
    return today_midnight

def is_valid_bangladesh_number(number):
    number = re.sub(r'\D', '', str(number))
    return len(number) == 11 and number.startswith('01')

def is_valid_binance_id(binance_id):
    """Binance Pay ID / UID is a plain numeric identifier (not a phone number) —
    typically 8-12 digits, but we accept 6-15 to be safe across account types."""
    binance_id = re.sub(r'\D', '', str(binance_id))
    return 6 <= len(binance_id) <= 15

def is_range_request(param):
    return 'X' in param.upper()

def is_referral_request(param):
    return param.isdigit()

# ==================== DATABASE FUNCTIONS SECTION ====================
# load_data/save_data are now defined above (work with the unified database)

# Serializes all read-modify-write balance operations so concurrent OTP credits,
# withdraws, and admin add/remove-balance actions can't overwrite each other.
balance_lock = asyncio.Lock()

def get_user(uid):
    uid = str(uid)
    data = load_data()
    if uid not in data:
        data[uid] = {"user_id": uid, "balance": 0.0, "total_numbers": 0, "referral_count": 0}
        save_data(data)
    return data[uid]

async def update_db_balance(uid, amount):
    uid = str(uid)
    async with balance_lock:
        data = load_data()
        if uid not in data:
            data[uid] = {"user_id": uid, "balance": 0.0, "total_numbers": 0, "referral_count": 0}
        data[uid]["balance"] = round(data[uid].get("balance", 0.0) + amount, 2)
        save_data(data)
        return data[uid]["balance"]

async def try_deduct_balance(uid, amount):
    """Atomically deduct `amount` from uid's balance only if funds are sufficient.
    Returns the new balance on success, or None if the balance was too low
    (prevents two concurrent withdraws from both passing an earlier balance check)."""
    uid = str(uid)
    async with balance_lock:
        data = load_data()
        if uid not in data:
            data[uid] = {"user_id": uid, "balance": 0.0, "total_numbers": 0, "referral_count": 0}
        current = data[uid].get("balance", 0.0)
        if current < amount:
            return None
        data[uid]["balance"] = round(current - amount, 2)
        save_data(data)
        return data[uid]["balance"]

# ==================== REFERRAL FLOW (anti-fake) ====================
# 1) /start with a referral link  -> the link is only REMEMBERED (ref_state = pending_join).
# 2) The referral is COUNTED only when the new user has completed force-join (immediately when
#    force-join is OFF)                                        -> ref_state = pending_otp.
# 3) The referrer's BALANCE BONUS is paid only after the referred user receives at least ONE
#    real OTP (paid once)                                       -> ref_state = done.
# Old users (no ref_state) are left untouched.
ref_lock = asyncio.Lock()
REF_BOT = None                 # set in main(); used to notify the referrer from the OTP path
_REF_PENDING_JOIN = None       # uids waiting for force-join (kept in memory, built once from the DB)

def _ref_pending_join_set():
    global _REF_PENDING_JOIN
    if _REF_PENDING_JOIN is None:
        _REF_PENDING_JOIN = {u for u, r in load_data(USER_DATA_FILE).items()
                             if isinstance(r, dict) and r.get("ref_state") == "pending_join"}
    return _REF_PENDING_JOIN

async def _ref_notify(bot, chat_id, text):
    try:
        await bot.send_message(chat_id, text, parse_mode="HTML")
    except Exception:
        pass

async def ref_register(uid, referrer_id):
    """Remember who referred this NEW user. Nothing is counted or paid yet."""
    uid_s, ref_s = str(uid), str(referrer_id)
    if uid_s == ref_s:
        return False
    async with balance_lock:
        ud = load_data(USER_DATA_FILE)
        if ref_s not in ud or uid_s not in ud:
            return False
        if ud[uid_s].get("referred_by") or ud[uid_s].get("ref_state"):
            return False
        ud[uid_s]["referred_by"] = ref_s
        ud[uid_s]["ref_state"] = "pending_join"
        save_data(ud)
    _ref_pending_join_set().add(uid_s)
    return True

async def ref_try_count(bot, uid, joined=None):
    """Count the referral once force-join is complete (or force-join is OFF)."""
    uid_s = str(uid)
    if uid_s not in _ref_pending_join_set():
        return False
    if joined is None:
        joined = True
        if fj_active() and not is_admin(uid):
            try:
                statuses = await fj_statuses(bot, uid)
                joined = all(ok for _, ok in statuses)
            except Exception:
                joined = False
    if not joined:
        return False
    async with ref_lock:
        async with balance_lock:
            ud = load_data(USER_DATA_FILE)
            rec = ud.get(uid_s)
            if not rec or rec.get("ref_state") != "pending_join":
                _ref_pending_join_set().discard(uid_s)
                return False
            ref_s = rec.get("referred_by")
            rec["ref_state"] = "pending_otp"
            save_data(ud)
        _ref_pending_join_set().discard(uid_s)
        if not ref_s:
            return False
        new_count = get_referral_count(ref_s) + 1
        update_referral_count(ref_s, new_count)
        rd = load_referral_data()
        rd.setdefault(str(ref_s), {"referral_count": new_count}).setdefault("referred", []).append(
            {"id": uid_s, "time": datetime.now().isoformat()})
        save_referral_data(rd)
    try:
        log_global_activity(ref_s, "REFERRAL_JOINED", {"referred_user": uid_s})
    except Exception:
        pass
    await _ref_notify(
        bot, ref_s,
        f"🎉 <b>NEW REFERRAL!</b>\n\n<blockquote>🗝️ ID: <code>{uid_s}</code>\n"
        f"👥 TOTAL REFERS: {new_count}\n"
        f"💰 BONUS {format_balance(get_referral_bonus())} BDT — added after this user receives their first OTP</blockquote>")
    return True

async def ref_try_bonus(uid):
    """Called after an OTP of `uid` was credited: pay the referrer's bonus once."""
    uid_s = str(uid)
    rec = load_data(USER_DATA_FILE).get(uid_s) or {}
    state = rec.get("ref_state")
    if state not in ("pending_join", "pending_otp"):
        return
    if state == "pending_join":
        if REF_BOT is None:
            return
        await ref_try_count(REF_BOT, uid)
    bonus = get_referral_bonus()
    ref_s = None
    async with ref_lock:
        async with balance_lock:
            ud = load_data(USER_DATA_FILE)
            rec = ud.get(uid_s)
            if not rec or rec.get("ref_state") != "pending_otp":
                return
            ref_s = rec.get("referred_by")
            rec["ref_state"] = "done"
            save_data(ud)
        if ref_s and bonus > 0:
            await update_db_balance(ref_s, bonus)
            add_referral_earning(ref_s, bonus)
    if ref_s and bonus > 0 and REF_BOT is not None:
        await _ref_notify(
            REF_BOT, ref_s,
            f"💰 <b>REFERRAL BONUS ADDED!</b>\n\n<blockquote>🗝️ ID: <code>{uid_s}</code> received their first OTP\n"
            f"💵 +{format_balance(bonus)} BDT</blockquote>")

# Serializes "is this OTP already paid?" checks so the auto-monitor and a manual
# SEARCH OTP request can never both see "not yet paid" for the same OTP and both
# credit it — balance is only ever added once per real OTP, no matter which path
# notices it first.
otp_credit_lock = asyncio.Lock()

async def credit_otp_if_new(sms_key, uid, otp_code=None, rate=None):
    """Atomically marks sms_key as paid and credits OTP_RATE to uid, but only the
    first time this sms_key is seen. Returns True if this call actually credited
    it, False if it was already paid out (by any code path) — so callers never
    double-pay or double-notify for the same OTP."""
    uid = str(uid)
    async with otp_credit_lock:
        paid_data = load_data(PAID_SMS_FILE)
        if sms_key in paid_data:
            return False
        paid_data[sms_key] = {"uid": uid, "otp": otp_code}
        save_data(paid_data, PAID_SMS_FILE)
    await update_db_balance(uid, rate if rate is not None else get_otp_rate())
    add_otp_received(uid)
    try:
        if is_ref_commission_on():
            ref = load_data(USER_DATA_FILE).get(uid, {}).get("referred_by")
            comm = calc_ref_commission()
            if ref and comm > 0 and not is_user_banned(ref):
                await update_db_balance(ref, comm)
                add_referral_earning(ref, comm)
    except Exception as e:
        print(f"Referral commission error: {e}")
    try:
        await ref_try_bonus(uid)
    except Exception as e:
        print(f"Referral bonus error: {e}")
    return True

def get_all_users():
    data = load_data(USER_DATA_FILE)
    return list(data.keys()) if data else []

def user_exists(uid):
    data = load_data(USER_DATA_FILE)
    return str(uid) in data

# ==================== STATS FUNCTIONS SECTION ====================

def load_stats():
    return load_data(STATS_FILE)

def save_stats(stats):
    save_data(stats, STATS_FILE)

def add_number_taken(uid, count=1):
    uid = str(uid)
    stats = load_stats()
    if uid not in stats:
        stats[uid] = {"numbers_taken": [], "otps_received": []}
    now = datetime.now().isoformat()
    for _ in range(count):
        stats[uid]["numbers_taken"].append(now)
    log_global_activity(uid, "NUMBER_TAKEN", {"count": count})
    save_stats(stats)

def add_otp_received(uid):
    uid = str(uid)
    stats = load_stats()
    if uid not in stats:
        stats[uid] = {"numbers_taken": [], "otps_received": []}
    stats[uid]["otps_received"].append(datetime.now().isoformat())
    save_stats(stats)

def get_user_stats(uid):
    uid = str(uid)
    stats = load_stats()
    user_stats = stats.get(uid, {"numbers_taken": [], "otps_received": []})

    now = datetime.now()
    today_midnight = get_date_reset_time()
    last_24h = now - timedelta(hours=24)
    last_7d = now - timedelta(days=7)

    numbers_taken = user_stats.get("numbers_taken", [])
    otps_received = user_stats.get("otps_received", [])

    today_numbers = sum(1 for t in numbers_taken if datetime.fromisoformat(t) >= today_midnight)
    today_otps = sum(1 for t in otps_received if datetime.fromisoformat(t) >= today_midnight)
    last24h_numbers = sum(1 for t in numbers_taken if datetime.fromisoformat(t) > last_24h)
    last24h_otps = sum(1 for t in otps_received if datetime.fromisoformat(t) > last_24h)
    last7d_numbers = sum(1 for t in numbers_taken if datetime.fromisoformat(t) > last_7d)
    last7d_otps = sum(1 for t in otps_received if datetime.fromisoformat(t) > last_7d)
    total_numbers = len(numbers_taken)
    total_otps = len(otps_received)

    return {
        "total_numbers": total_numbers, "total_otps": total_otps,
        "today_numbers": today_numbers, "today_otps": today_otps,
        "last24h_numbers": last24h_numbers, "last24h_otps": last24h_otps,
        "last7d_numbers": last7d_numbers, "last7d_otps": last7d_otps
    }

def log_global_activity(uid, action, details):
    """Activity log is disabled: nothing is written to any file or database."""
    return

def get_global_system_stats():
    stats = load_stats()
    now = datetime.now()
    today_midnight = datetime(now.year, now.month, now.day)
    last_7d = now - timedelta(days=7)
    total_n = total_o = today_n = today_o = seven_n = seven_o = 0
    for uid in stats:
        u = stats[uid]
        n_list = u.get("numbers_taken", [])
        o_list = u.get("otps_received", [])
        total_n += len(n_list)
        total_o += len(o_list)
        for t in n_list:
            dt = datetime.fromisoformat(t)
            if dt >= today_midnight: today_n += 1
            if dt >= last_7d: seven_n += 1
        for t in o_list:
            dt = datetime.fromisoformat(t)
            if dt >= today_midnight: today_o += 1
            if dt >= last_7d: seven_o += 1
    return today_n, today_o, seven_n, seven_o, total_n, total_o

# ==================== LEADERBOARD SECTION ====================

async def remember_user_name(user):
    """Keep the user's Telegram name/username in their record (used by the leaderboard)."""
    try:
        uid_str = str(user.id)
        full = (user.full_name or "").strip()
        uname = user.username or ""
        async with balance_lock:
            data = load_data(USER_DATA_FILE)
            rec = data.get(uid_str)
            if rec is not None and (rec.get("full_name") != full or rec.get("username") != uname):
                rec["full_name"] = full
                rec["username"] = uname
                save_data(data)
    except Exception as e:
        print(f"remember_user_name error: {e}")

async def leaderboard_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if is_user_banned(uid):
        await update.message.reply_text(tr(uid, "banned"), reply_markup=main_keyboard(uid))
        return

    stats_data = load_stats()
    today_midnight = get_date_reset_time()
    user_data_all = load_data(USER_DATA_FILE)

    user_today_counts = []

    for uid_str, user_stats in stats_data.items():
        otps_received = user_stats.get("otps_received", [])
        today_count = 0
        for ts in otps_received:
            try:
                dt = datetime.fromisoformat(ts)
                if dt >= today_midnight:
                    today_count += 1
            except:
                continue
        if today_count > 0:
            name = (user_data_all.get(uid_str, {}).get("full_name") or "").strip()
            if not name:
                name = (user_data_all.get(uid_str, {}).get("username") or "").strip()
            if not name:
                name = "Unknown User"
            user_today_counts.append((uid_str, today_count, html.escape(name[:25])))

    user_today_counts.sort(key=lambda x: x[1], reverse=True)
    top10 = user_today_counts[:10]

    if not top10:
        msg = (
            "<b>🏆 TOP 10 OTP LEADERBOARD 🏆</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            "❌ No one has received an OTP today yet.\n"
        )
    else:
        msg = (
            "<b>🏆 TOP 10 OTP RECEIVERS (TODAY) 🏆</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
        )
        for idx, (uid_str, count, name) in enumerate(top10, 1):
            if idx == 1:
                medal = "🥇"
            elif idx == 2:
                medal = "🥈"
            elif idx == 3:
                medal = "🥉"
            else:
                medal = f"{idx}️⃣"
            msg += f"{medal} <b>{name}</b>\n   🔑 <code>{count}</code> OTPs\n\n"
        msg += (
            "━━━━━━━━━━━━━━━━━━━━\n"
            "📊 <i>Resets daily at 12 AM</i>"
        )

    await update.message.reply_text(msg, parse_mode="HTML", reply_markup=main_keyboard(uid))

# ==================== TRAFFIC SECTION ====================
# Shows the 10 ranges receiving the most OTPs on the panel (the panel itself decides
# how far back its list goes and when it resets), with the service seen most on each range.

_TRAFFIC_EXTRA = {
    "imo": "IMO", "chatgpt": "CHATGPT", "openai": "OPENAI", "tinder": "TINDER", "bumble": "BUMBLE",
    "grab": "GRAB", "foodpanda": "FOODPANDA", "shopee": "SHOPEE", "lazada": "LAZADA", "temu": "TEMU",
    "aliexpress": "ALIEXPRESS", "alibaba": "ALIBABA", "airbnb": "AIRBNB", "booking": "BOOKING",
    "steam": "STEAM", "roblox": "ROBLOX", "garena": "GARENA", "truecaller": "TRUECALLER",
    "skype": "SKYPE", "zoom": "ZOOM", "dropbox": "DROPBOX", "paytm": "PAYTM", "phonepe": "PHONEPE",
    "gcash": "GCASH", "payoneer": "PAYONEER", "okx": "OKX", "bybit": "BYBIT", "kucoin": "KUCOIN",
    "bitget": "BITGET", "mexc": "MEXC", "huawei": "HUAWEI", "samsung": "SAMSUNG", "vk": "VK",
    "yandex": "YANDEX", "kakao": "KAKAO", "naver": "NAVER", "zalo": "ZALO", "likee": "LIKEE",
    "bigo": "BIGO", "botim": "BOTIM", "ebay": "EBAY", "shein": "SHEIN", "hotmail": "MICROSOFT",
    "twitter": "TWITTER", "tiktok": "TIKTOK", "facebook": "FACEBOOK", "instagram": "INSTAGRAM",
    "whatsapp": "WHATSAPP", "telegram": "TELEGRAM", "google": "GOOGLE", "snapchat": "SNAPCHAT",
}

def _traffic_service(o, sms):
    """Best-effort service name for one OTP: panel field -> known keywords -> brand found in the SMS."""
    for k in ("service", "app", "app_name", "sid", "platform", "cli", "sender"):
        v = o.get(k)
        if isinstance(v, str) and v.strip():
            return v.strip().upper()
    name = detect_service(sms)
    if name and name != "SMS SERVICE":
        return name
    low = (sms or "").lower()
    for kw, nm in sorted(_TRAFFIC_EXTRA.items(), key=lambda x: len(x[0]), reverse=True):
        if re.search(r"(?<![a-z0-9])" + re.escape(kw) + r"(?![a-z0-9])", low):
            return nm
    for pat in (r"\[([^\]]{2,20})\]",
                r"(?:your|use|enter)\s+([A-Za-z][A-Za-z0-9]{1,15})\s+(?:verification|confirmation|security|login|log-in|code|otp|pin)",
                r"^\W*([A-Za-z][A-Za-z0-9]{1,15})\s+(?:verification|confirmation|security|login|code|otp)",
                r"([A-Za-z][A-Za-z0-9]{1,15})\s+is your"):
        m = re.search(pat, sms or "", re.I)
        if m and not m.group(1).strip().isdigit() and m.group(1).strip().lower() not in ("your", "the", "this", "verification", "security", "login", "code", "otp", "one", "sms"):
            return m.group(1).strip().upper()
    return "OTHER"

async def traffic_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if is_user_banned(uid):
        await update.message.reply_text(tr(uid, "banned"), reply_markup=main_keyboard(uid))
        return

    try:
        r = await client_async.get(f"{BASE_URL}/api/success-otp-info")
        otps = (r.json().get("data") or {}).get("otps") or []
    except Exception:
        otps = []

    known = {}
    for svc in get_cached_services():
        for rng in svc.get("ranges", []):
            pre = re.sub(r"\D", "", re.sub(r"[xX]+$", "", str(rng)))
            if pre:
                known[pre] = str(rng)
    prefixes = sorted(known, key=len, reverse=True)

    # platform -> {range -> OTP count}
    platforms = {}
    for o in otps:
        num = normalize_number(o.get("number", ""))
        if not num:
            continue
        rng = next((known[pre] for pre in prefixes if num.startswith(pre)), None)
        if not rng:
            rng = (num[:-3] if len(num) > 3 else num) + "XXX"
        sms = o.get("message") or o.get("otp") or o.get("sms") or ""
        name = _traffic_service(o, sms)
        pr = platforms.setdefault(name, {})
        pr[rng] = pr.get(rng, 0) + 1

    # biggest platform first ("OTHER" always last); each shows its top 3 ranges
    ordered = sorted(platforms.items(), key=lambda x: (x[0] == "OTHER", -sum(x[1].values())))[:10]

    if not ordered:
        msg = (
            "<b>🚦 TRAFFIC 🚦</b>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
            "❌ No traffic data available right now.\n"
        )
    else:
        nums = ["1️⃣", "2️⃣", "3️⃣", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
        head = (
            "<b>🚦 LIVE RANGE TRAFFIC 🚦</b>\n"
            "<i>Top 3 ranges of each platform</i>\n"
            "━━━━━━━━━━━━━━━━━━━━\n\n"
        )
        foot = (
            "━━━━━━━━━━━━━━━━━━━━\n"
            "🕒 <i>Last 30 Hour</i>"
        )
        blocks = []
        for idx, (name, rngs) in enumerate(ordered):
            top3 = sorted(rngs.items(), key=lambda x: x[1], reverse=True)[:3]
            best = top3[0][1]
            lines = []
            for rng, count in top3:
                flag, _cname = get_country_info(re.sub(r"\D", "", re.sub(r"[xX]+$", "", rng)))
                filled = max(1, round(5 * count / best))
                bar = "▰" * filled + "▱" * (5 - filled)
                lines.append(f"{flag} <code>{html.escape(rng)}</code> · <b>{count}</b> {bar}")
            blocks.append(
                f"{nums[idx]} <b>{html.escape(str(name))}</b> · 🔑 {sum(rngs.values())} OTP\n"
                f"<blockquote>" + "\n".join(lines) + "</blockquote>\n"
            )
        while len(blocks) > 1 and len(head) + sum(len(b_) for b_ in blocks) + len(foot) > 3900:
            blocks.pop()
        msg = head + "".join(blocks) + foot

    await update.message.reply_text(msg, parse_mode="HTML", reply_markup=main_keyboard(uid))

# ==================== 2FA CODE GENERATOR SECTION ====================

def generate_2fa_code(secret_key):
    try:
        clean_secret = secret_key.replace(" ", "").strip()
        totp = pyotp.TOTP(clean_secret)
        otp = totp.now()
        return otp, clean_secret
    except:
        return None, None

async def get_2fa_code(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if is_user_banned(uid):
        await update.message.reply_text(tr(uid, "banned"), reply_markup=main_keyboard(uid))
        return
    context.user_data["mode"] = "get_2fa"
    await update.message.reply_text(
        "⚡ <b>GET 2FA CODE</b> ⚡\n\n"
        "<blockquote>🔑 ENTER YOUR 2FA SECRET KEY:</blockquote>",
        parse_mode="HTML"
    )

async def process_2fa_key(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    secret_key = update.message.text.strip()
    context.user_data["mode"] = None

    otp_code, clean_key = generate_2fa_code(secret_key)

    if otp_code is None:
        await update.message.reply_text(
            "❌ <b>INVALID 2FA SECRET KEY</b>\n\n⚠️ Please send a valid base32 key.",
            parse_mode="HTML",
            reply_markup=main_keyboard(uid)
        )
        return

    now = datetime.now()
    final_msg = (
        "✅ <b>2FA CODE GENERATED!</b>\n\n"
        f"<blockquote>🔑 KEY: <code>{clean_key}</code></blockquote>\n"
        f"<blockquote>🔢 CODE: <code>{otp_code}</code></blockquote>\n"
        f"<blockquote>⏳ EXPIRES IN: 30 SECONDS</blockquote>\n"
        f"📅 {now.strftime('%d %B, %Y')} | {now.strftime('%I:%M %p')}"
    )
    await update.message.reply_text(final_msg, parse_mode="HTML")

# ==================== GET NUMBER — LIVEACCESS SERVICE SELECTION (FIXED: REMOVED HTML TAGS) ====================

# ── Service list layout ──
# 2 columns. Each service gets its own icon, the count sits after a dot, and the
# button colour shows the stock level:  green = many, blue = medium, red = few.
_SVC_NAME_MAX = 11
_SVC_HIGH = 10      # this many ranges or more  -> green
_SVC_MID = 3        # this many ranges or more  -> blue, below that -> red

_SVC_ICONS = {
    "FACEBOOK": "📘", "INSTAGRAM": "📸", "WHATSAPP": "💬", "TELEGRAM": "✈️",
    "TIKTOK": "🎵", "IMO": "💙", "TWILIO": "🔔", "BOLT": "⚡", "UBER": "🚕",
    "DISCORD": "🎮", "TINDER": "🔥", "ALIPAY": "💳", "VERIFY": "✅",
    "LETZ": "🎯", "GOOGLE": "🔍", "TWITTER": "🐦", "SNAPCHAT": "👻",
    "PAYPAL": "💰", "AMAZON": "📦", "MICROSOFT": "🪟", "APPLE": "🍎",
}

def _svc_display_name(sid):
    name = str(sid).strip().upper()
    if name.isdigit():                      # a phone number used as a service name
        name = "+" + name
        return name[:8] + "…" if len(name) > 8 else name
    if len(name) > _SVC_NAME_MAX:
        name = name[:_SVC_NAME_MAX - 1] + "…"
    return name

def _svc_icon(sid):
    key = str(sid).strip().upper()
    if key.isdigit():
        return "📞"
    for word, icon in _SVC_ICONS.items():
        if word in key:
            return icon
    return "📱"

def _svc_style(count):
    if count >= _SVC_HIGH:
        return "success"
    if count >= _SVC_MID:
        return "primary"
    return "danger"

# ── Which design is live (admin: MANAGE SERVICES → V1 / V2 / V3) ──
SERVICE_DESIGN_NAMES = {1: "V1 · Classic", 2: "V2 · Icons", 3: "V3 · Bars"}
DEFAULT_SERVICE_DESIGN = 1

def get_service_design():
    try:
        v = int(load_data(SITE_SETTINGS_FILE).get("service_design", DEFAULT_SERVICE_DESIGN))
    except (TypeError, ValueError):
        v = DEFAULT_SERVICE_DESIGN
    return v if v in SERVICE_DESIGN_NAMES else DEFAULT_SERVICE_DESIGN

def set_service_design(v):
    settings = load_data(SITE_SETTINGS_FILE)
    settings["service_design"] = int(v)
    save_data(settings, SITE_SETTINGS_FILE)

def _legend_html():
    """Small colour/bar guide shown under the GET NUMBER text (V2 and V3 only)."""
    v = get_service_design()
    if v == 2:
        return "\n<i>🟢 Many  🔵 Medium  🔴 Few</i>"
    if v == 3:
        return "\n<i>▰▰▰ stock level  ·  🟢 Many  🔵 Medium  🔴 Few</i>"
    return ""

# ── V1: the original classic layout (rocket icon, count in brackets, colour cycle) ──
_SVC_STYLES = ["danger", "primary", "success", "danger", "primary", "success",
               "danger", "primary", "success", "danger", "primary", "success"]

def _build_services_keyboard_v1(services):
    buttons = []
    for i, svc in enumerate(services):
        sid = svc.get("sid", f"Service {i+1}")
        label = f"🚀 {sid} ({len(svc.get('ranges', []))})"
        buttons.append(InlineKeyboardButton(label, callback_data=f"svc_{i}", style=_SVC_STYLES[i % len(_SVC_STYLES)]))
    max_len = max((len(btn.text) for btn in buttons), default=0)
    cols = 2 if max_len > 14 else 3
    rows = [buttons[j:j + cols] for j in range(0, len(buttons), cols)]
    rows.append([InlineKeyboardButton("⚙️ CUSTOM RANGE", callback_data="custom_range", style="danger")])
    return InlineKeyboardMarkup(rows)

# ── V3: 2 columns, no icons — name + small 3-step stock bar + count ──
_SVC_V3_NAME_MAX = 9

def _svc_v3_name(sid):
    name = _svc_display_name(sid)
    return name if len(name) <= _SVC_V3_NAME_MAX else name[:_SVC_V3_NAME_MAX - 1] + "…"

def _build_services_keyboard_v3(services):
    items = [(i, svc.get("sid", f"Service {i+1}"), len(svc.get("ranges", [])))
             for i, svc in enumerate(services)]
    items.sort(key=lambda t: -t[2])
    buttons = []
    for i, sid, count in items:
        filled = 0 if count <= 0 else (3 if count >= _SVC_HIGH else 2 if count >= _SVC_MID else 1)
        bar = "▰" * filled + "▱" * (3 - filled)
        buttons.append(InlineKeyboardButton(f"{_svc_v3_name(sid)} {bar} {count}",
                                            callback_data=f"svc_{i}", style=_svc_style(count)))
    rows = [buttons[j:j + 2] for j in range(0, len(buttons), 2)]
    rows.append([InlineKeyboardButton("⚙️ CUSTOM RANGE", callback_data="custom_range", style="danger")])
    return InlineKeyboardMarkup(rows)

def _build_services_keyboard(services):
    v = get_service_design()
    if v == 3:
        return _build_services_keyboard_v3(services)
    if v == 2:
        return _build_services_keyboard_v2(services)
    return _build_services_keyboard_v1(services)

def _build_services_keyboard_v2(services):
    items = []
    for i, svc in enumerate(services):
        sid = svc.get("sid", f"Service {i+1}")
        items.append((i, sid, len(svc.get("ranges", []))))

    # biggest first; callback_data keeps the ORIGINAL index i, so the click handler is unaffected.
    items.sort(key=lambda t: -t[2])

    buttons = [
        InlineKeyboardButton(f"{_svc_icon(sid)} {_svc_display_name(sid)} · {count}",
                             callback_data=f"svc_{i}", style=_svc_style(count))
        for i, sid, count in items
    ]
    rows = [buttons[j:j + 2] for j in range(0, len(buttons), 2)]
    rows.append([InlineKeyboardButton("⚙️ CUSTOM RANGE", callback_data="custom_range", style="danger")])
    return InlineKeyboardMarkup(rows)

def _build_countries_keyboard(ranges, service_idx, sid=""):
    """Shows the country flag + name from the ranges (+ the service price when one is set)."""
    btns = []
    seen = {}
    # country button colors rotate
    clrs = ["primary", "success", "danger", "primary", "success", "danger"]
    ci   = 0
    for i, r in enumerate(ranges[:24]):
        prefix = re.sub(r'[xX]+$', '', str(r)).strip()
        prefix_clean = re.sub(r'\D', '', prefix)
        flag, cname = get_country_info(prefix_clean)
        label = f"{flag} {cname}"
        if label not in seen:
            seen[label] = i
            color = clrs[ci % len(clrs)]
            ci += 1
            _p = get_effective_price(sid, cname)
            _tag = f" · {_p:g}৳" if _p is not None else ""
            btns.append(InlineKeyboardButton(label + _tag, callback_data=f"rng_{i}", style=color))
    rows = [btns[j:j+2] for j in range(0, len(btns), 2)]
    rows.append([InlineKeyboardButton("◀️ BACK", callback_data="back_services", style="danger")])
    return InlineKeyboardMarkup(rows)

async def show_app_selection(update, context):
    uid = update.effective_user.id
    if is_user_banned(uid):
        await update.message.reply_text(tr(uid, "banned"), reply_markup=main_keyboard(uid))
        return

    services = get_cached_services()
    if not services:
        await _do_liveaccess_fetch()
        services = get_cached_services()

    disabled = get_disabled_services()
    services = [s for s in services if s.get("sid") not in disabled]

    if not services:
        await update.message.reply_text(
            "⚠️ <b>No service available</b>\n⏳ Please try again in a moment.",
            parse_mode="HTML",
            reply_markup=main_keyboard(uid)
        )
        return

    context.user_data["la_services"] = services
    keyboard = _build_services_keyboard(services)
    await update.message.reply_text(
        "📞 <b>GET NUMBER</b>\n\n"
        "<blockquote>✨ Select your preferred <b>Service</b> from below:</blockquote>" + _legend_html(),
        parse_mode="HTML",
        reply_markup=keyboard
    )


# ==================== AUTO OTP MONITOR SECTION ====================

async def _send_otp_messages(app, uid, user_msg, user_markup, group_msg, group_buttons):
    async def _to_user():
        # Try 1: as designed (with its button). Try 2: same text, no button.
        # Try 3: plain text with no formatting. The OTP must always reach the user.
        plain_text = re.sub(r"<[^>]+>", "", html.unescape(user_msg))
        for attempt in range(4):
            try:
                if attempt == 0:
                    await app.bot.send_message(uid, user_msg, parse_mode="HTML", reply_markup=user_markup)
                elif attempt in (1, 2):
                    await app.bot.send_message(uid, user_msg, parse_mode="HTML")
                else:
                    await app.bot.send_message(uid, plain_text)
                return
            except Exception as e:
                print(f"❌ User Message Send Fail (try {attempt + 1}, user {uid}): {e}")
                if "blocked" in str(e).lower() or "chat not found" in str(e).lower() or "deactivated" in str(e).lower():
                    return
                await asyncio.sleep(0.5 * (attempt + 1))
    async def _to_group():
        for attempt in range(3):
            try:
                await app.bot.send_message(OTP_GROUP_ID, group_msg, parse_mode="HTML", reply_markup=group_buttons)
                return
            except Exception as e:
                print(f"❌ Group Send Fail: {e}")
                await asyncio.sleep(0.5 * (attempt + 1))
    await asyncio.gather(_to_user(), _to_group(), return_exceptions=True)

async def monitor_loop(app):
    # Local per-session cache of sms_keys already seen, just to skip redundant
    # lock/DB round-trips within this loop's lifetime. NOT the source of truth —
    # credit_otp_if_new() re-checks the real DB atomically before paying out.
    processed_in_session = set()

    while True:
        if not active_numbers:
            # Nobody is waiting for an OTP — don't hit the panel API at all.
            # Wakes up instantly as soon as someone takes a number.
            try:
                await asyncio.wait_for(monitor_wake.wait(), timeout=IDLE_CHECK_INTERVAL)
            except asyncio.TimeoutError:
                pass
            monitor_wake.clear()
            continue
        if len(processed_in_session) > 5000:
            processed_in_session.clear()
        try:
            r = await client_async.get(f"{BASE_URL}/api/success-otp-info")
            res = r.json()
            if "data" in res and "otps" in res["data"]:
                otps = res["data"]["otps"]

                for otp in otps:
                    num = normalize_number(otp.get("number", ""))
                    full_sms = otp.get('message') or otp.get('otp') or otp.get('sms') or "No SMS Content"
                    otp_code = extract_otp(full_sms)
                    otp_id = str(otp.get("otp_id", ""))
                    sms_key = otp_id if otp_id else f"{num}_{full_sms}"

                    if num in active_numbers and sms_key not in processed_in_session:
                        details = active_numbers[num]

                        _sid = details.get("sid") or (get_range_record(num) or {}).get("sid", "")
                        otp_rate = get_rate_for_otp(_sid, full_sms, num)
                        credited = await credit_otp_if_new(sms_key, details["uid"], otp_code, otp_rate)
                        processed_in_session.add(sms_key)
                        if not credited:
                            # Already paid via another path (e.g. a manual SEARCH OTP
                            # that raced ahead of us) — don't pay or notify again.
                            print(f"[otp] skipped, key already paid before: {sms_key} (number {num})")
                            continue

                        log_global_activity(details["uid"], "OTP_RECEIVED", {"number": num, "otp": otp_code, "sms": full_sms})

                        num_range_info = details.get("range", "") or (get_range_record(num) or {}).get("range", "")
                        if not num_range_info and num:
                            _d = re.sub(r'\D', '', str(num))
                            num_range_info = (_d[:-3] + 'XXX') if len(_d) > 3 else (_d + 'XXX')

                        country_flag, country_name = get_country_info(num)
                        service_name = detect_service(full_sms)
                        clean_num = num.replace('+', '').strip()
                        full_number = f"+{clean_num}"
                        masked_number = f"+{mask_number(clean_num)}"

                        safe_full_sms = html.escape(str(full_sms))
                        safe_otp_code = html.escape(str(otp_code))

                        user_msg = (
                            f"✅ <b>OTP RECEIVE SUCCESSFUL</b> ✅\n\n"
                            f"<blockquote>📶 RANGE: <code>{num_range_info}</code></blockquote>\n"
                            f"<blockquote>🌍 COUNTRY: <code>{country_flag} {country_name}</code></blockquote>\n"
                            f"<blockquote>📱 SERVICE: <code>{service_name}</code></blockquote>\n"
                            f"<blockquote>📞 NUMBER: <code>{full_number}</code></blockquote>\n"
                            f"<blockquote>🔑 OTP: <code>{safe_otp_code}</code></blockquote>\n\n"
                            f"<blockquote>📩 FULL SMS:\n<code>{safe_full_sms}</code></blockquote>\n\n"
                            f"<b>💵 ADD BALANCE FOR {otp_rate:.2f} BDT</b>"
                        )
                        # NUMBER TEMPLATE V2 ON → plain OTP message (flag + number + OTP only)
                        user_markup = None
                        if is_number_template_v2_on():
                            try:
                                user_msg = build_otp_text_v2(country_flag, clean_num, otp_code, full_sms)
                                user_markup = build_otp_keyboard_v2(otp_code)
                            except Exception as e:
                                print(f"⚠️ V2 OTP message build error (sending normal message instead): {e}")
                                user_markup = None

                        group_msg = (
                            f"✅ <b>OTP RECEIVE SUCCESSFUL</b> ✅\n\n"
                            f"<blockquote>📶 RANGE: <code>{num_range_info}</code></blockquote>\n"
                            f"<blockquote>🌍 COUNTRY: <code>{country_flag} {country_name}</code></blockquote>\n"
                            f"<blockquote>📱 SERVICE: <code>{service_name}</code></blockquote>\n"
                            f"<blockquote>📞 NUMBER: <code>{masked_number}</code></blockquote>\n"
                            f"<blockquote>🔑 OTP: <code>{safe_otp_code}</code></blockquote>\n\n"
                            f"<blockquote>📩 FULL SMS:\n<code>{safe_full_sms}</code></blockquote>"
                        )

                        # V2 + SHORT SMS ON → short group message (flag + number + OTP only)
                        if is_short_sms_on():
                            try:
                                group_msg = build_group_text_short(country_flag, masked_number, otp_code)
                            except Exception as e:
                                print(f"⚠️ Short group message build error (sending normal message instead): {e}")

                        # ★★★ GROUP BUTTONS COLOR UPDATED ★★★
                        group_buttons = InlineKeyboardMarkup([
                            [
                                InlineKeyboardButton("‼️ PANEL", url=PANEL_BOT_LINK, style="danger"),
                                InlineKeyboardButton("📢 CHANNEL", url=CHANNEL_LINK, style="success")
                            ]
                        ])

                        # Send to the user and the group at the same time, without making the
                        # monitor wait — the next OTP is handled immediately.
                        asyncio.create_task(_send_otp_messages(app, details["uid"], user_msg, user_markup, group_msg, group_buttons))

                current_time = datetime.now()
                for num_key in list(active_numbers.keys()):
                    entry = active_numbers[num_key]
                    if 'timestamp' not in entry:
                        entry['timestamp'] = current_time
                    elif (current_time - entry['timestamp']).total_seconds() > 3600:
                        del active_numbers[num_key]

        except Exception as e:
            print(f"Monitor Error: {e}")
        await asyncio.sleep(CHECK_INTERVAL)

# ==================== WORKER & API SECTION ====================

_GETNUM_TIMEOUT = httpx.Timeout(connect=4.0, read=20.0, write=5.0, pool=5.0)

async def _fetch_number_once(range_str):
    """Returns (result, retry_ok).
    retry_ok is True ONLY when the panel certainly did not allocate a number (could not
    connect, or it answered "no number"). After a read timeout / unknown error the panel may
    already have allocated a number, so we must NOT ask for another one (that wastes numbers)."""
    try:
        r = await client_async.post(
            f"{BASE_URL}/api/getnum",
            json={"range": range_str, "is_national": False},
            timeout=_GETNUM_TIMEOUT
        )
    except (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout) as e:
        print(f"Fetch number connect error (safe to retry): {e}")
        return None, True
    except Exception as e:
        print(f"⚠️ Fetch number error (number may have been allocated on the panel, NOT retrying): {repr(e)}")
        return None, False
    try:
        data = r.json()
        d = data.get("data") or {}
        if isinstance(d, dict) and "full_number" in d:
            return {
                "number":  d["full_number"],
                "otp_now": bool(d.get("otp_now", False)),
                "otp":     d.get("otp"),
                "sms":     d.get("sms"),
            }, False
        print(f"Fetch number: no number in reply (HTTP {r.status_code}): {str(r.text)[:200]}")
        return None, True
    except Exception as e:
        print(f"⚠️ Fetch number bad reply (HTTP {r.status_code}), NOT retrying: {repr(e)} | {str(r.text)[:200]}")
        return None, False

async def fetch_number_async(range_str, attempts=2):
    # Retry only when it is certain that no number was allocated (see _fetch_number_once).
    for i in range(attempts):
        res, retry_ok = await _fetch_number_once(range_str)
        if res:
            return res
        if not retry_ok:
            return None
        if i + 1 < attempts:
            await asyncio.sleep(0.2)
    return None

async def _show_numbers(msg, text, keyboard):
    """Show the number message. A number was already taken from the panel, so it MUST reach
    the user: retry the edit, and if editing keeps failing, send it as a new message."""
    if is_prefix_off(msg.chat_id):  # number messages live in the user's private chat
        text = apply_prefix_pref(text, True)
    for attempt in range(3):
        try:
            await msg.edit_text(text, parse_mode="HTML", reply_markup=keyboard)
            return True
        except Exception as e:
            if "not modified" in str(e).lower():
                return True
            print(f"Show number edit error (try {attempt + 1}): {e}")
            ra = getattr(e, "retry_after", None)
            if hasattr(ra, "total_seconds"):
                ra = ra.total_seconds()
            try:
                wait = min(float(ra), 5.0) if ra else 0.4 * (attempt + 1)
            except Exception:
                wait = 0.5
            await asyncio.sleep(wait)
    for attempt in range(2):
        try:
            await msg.reply_text(text, parse_mode="HTML", reply_markup=keyboard)
            return True
        except Exception as e:
            print(f"Show number send error (try {attempt + 1}): {e}")
            await asyncio.sleep(0.7)
    # The number is already taken from the panel, so make sure it still reaches the user:
    # same text with a plain keyboard, then plain text with no formatting at all.
    plain_text = re.sub(r"<[^>]+>", "", html.unescape(text))
    for how in range(3):
        try:
            if how == 0:
                await msg.edit_text(text, parse_mode="HTML", reply_markup=_downgrade_keyboard(keyboard))
            elif how == 1:
                await msg.reply_text(text, parse_mode="HTML", reply_markup=_downgrade_keyboard(keyboard))
            else:
                await msg.reply_text(plain_text)
            return True
        except Exception as e:
            if "not modified" in str(e).lower():
                return True
            print(f"Show number last-resort error (try {how + 1}): {e}")
            await asyncio.sleep(0.5)
    return False

async def fetch_numbers_async(range_str, count=1):
    """Fetch `count` DIFFERENT numbers from the range in parallel. Returns a list of
    {"num", "otp_now", "otp", "sms"}. If some replies fail or repeat a number, one extra
    parallel round tops the list up."""
    count = max(1, int(count))
    entries, seen = [], set()

    def _collect(results):
        for r in results:
            if r and r.get("number"):
                n = normalize_number(r["number"])
                if n and n not in seen:
                    seen.add(n)
                    entries.append({"num": n, "otp_now": r.get("otp_now", False), "otp": r.get("otp"), "sms": r.get("sms")})

    _collect(await asyncio.gather(*[fetch_number_async(range_str) for _ in range(count)]))
    if entries and len(entries) < count:
        _collect(await asyncio.gather(*[fetch_number_async(range_str, attempts=1) for _ in range(count - len(entries))]))
    return entries[:count]

def _register_numbers(uid, range_text, entries, sid=""):
    """Save everything about freshly taken numbers (stats, owner, OTP watch list)."""
    now = datetime.now()
    for e in entries:
        active_numbers[e["num"]] = {"uid": uid, "range": range_text, "timestamp": now, "sid": sid or ""}
        save_number_range_info(uid, e["num"], range_text, sid)
        if e.get("otp_now") and e.get("otp"):
            add_otp_received(uid)
    last_range[uid] = range_text
    add_number_taken(uid, len(entries))
    monitor_wake.set()

def _numbers_text(flag, name, range_text, entries, v2, title):
    """Message for 1, 2 or 3 numbers."""
    if v2:
        e0 = entries[0]
        if len(entries) == 1:
            return build_number_text_v2(flag, e0["num"], e0["otp"] if e0["otp_now"] else None,
                                        e0.get("sms") if e0["otp_now"] else None)
        text = f"{flag} <b>NEW NUMBERS</b>"
        for e in entries:
            if e["otp_now"] and e["otp"]:
                text += f"\n📞 <code>+{e['num']}</code> 🔑 <code>{html.escape(str(e['otp']))}</code>"
                if e.get("sms") and not is_short_sms_on():
                    text += f"\n📩 <code>{html.escape(str(e['sms']))}</code>"
        return text
    lines = []
    for e in entries:
        if e["otp_now"] and e["otp"]:
            otp_safe = html.escape(str(e["otp"]))
            sms_safe = html.escape(str(e.get("sms") or ""))
            lines.append(
                f"<blockquote>📞 NUMBER: <code>+{e['num']}</code>\n"
                f"🔑 OTP: <code>{otp_safe}</code>"
                + (f"\n📩 SMS: <code>{sms_safe}</code>" if sms_safe else "")
                + "</blockquote>"
            )
        else:
            lines.append(f"<blockquote>📞 NUMBER: <code>+{e['num']}</code></blockquote>")
    any_instant = any(e["otp_now"] and e["otp"] for e in entries)
    sms_status = "✅ OTP RECEIVED INSTANTLY!" if any_instant else "📩 SMS STATUS: ⏳ WAITING..."
    return (
        f"✅ <b>{title}</b> ✅\n\n"
        f"<blockquote>🌍 COUNTRY: <code>{flag} {html.escape(str(name))}</code></blockquote>\n"
        f"<blockquote>📶 RANGE: <code>{range_text}</code></blockquote>\n\n"
        + "\n".join(lines) + "\n\n"
        f"<b>{sms_status}</b>"
    )

# ==================== "GETTING NUMBER..." LOADING TEXT (country click) ====================
# When a country is tapped, the message instantly turns into a short loading text (buttons
# removed, so no double taps). The number message then replaces it, so the loading text
# disappears by itself. The loading edit runs at the same time as the number request, and we
# wait for it to finish before showing the result, so it can never overwrite the number.

LOADING_NUMBER_TEXT = "⏳ <b>GETTING NUMBER...</b>"

async def _show_number_loading(query):
    try:
        await query.message.edit_text(LOADING_NUMBER_TEXT, parse_mode="HTML")
    except Exception as e:
        if "not modified" not in str(e).lower():
            print(f"⚠️ [number] loading text error (ignored): {e}")

async def _loading_done(loading):
    if loading is not None:
        try:
            await loading
        except Exception:
            pass

async def _fast_allocate_multi(query, uid, range_text, sid, count, loading=None):
    """Country click when 2 / 3 numbers per click is ON."""
    try:
        entries = await fetch_numbers_async(range_text, count)
    except Exception as e:
        await _loading_done(loading)
        await query.message.edit_text(f"❌ Server error: {str(e)[:100]}")
        return
    await _loading_done(loading)
    if not entries:
        await query.message.edit_text(
            "❌ <b>No number found.</b>\n\n"
            "<blockquote>⚠️ No number is available in this range right now, or the server is busy.\n"
            "Please try another range.</blockquote>",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 BACK", callback_data="back_services", style="danger")
            ]])
        )
        return
    _register_numbers(uid, range_text, entries, sid)
    last_service[uid] = {"range": range_text, "sid": sid}
    flag, name = get_country_info(entries[0]["num"])
    _v2 = is_number_template_v2_on()
    text = _numbers_text(flag, name, range_text, entries, _v2, "YOUR NUMBER")
    keyboard = _safe_number_keyboard(entries[0]["num"], _v2, flag, sid, nums=[e["num"] for e in entries], uid=uid)
    await _show_numbers(query.message, text, keyboard)

async def fast_allocate_number(query, context, range_text, sid):
    """Runs as a background task, so any error inside would vanish silently and the user
    would see nothing. Log it and tell the user instead."""
    try:
        await _fast_allocate_number_impl(query, context, range_text, sid)
    except Exception:
        import traceback
        print("❌ [number] error while giving the number:\n" + traceback.format_exc())
        try:
            await query.message.edit_text(
                "❌ <b>Something went wrong.</b>\n\n<blockquote>Please try again.</blockquote>",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("🔙 BACK", callback_data="back_services", style="danger")
                ]])
            )
        except Exception:
            pass

async def _fast_allocate_number_impl(query, context, range_text, sid):
    uid = query.from_user.id

    if is_user_banned(uid):
        await query.message.edit_text(tr(uid, "banned"))
        return

    loading = asyncio.create_task(_show_number_loading(query))

    _count = get_numbers_per_click()
    if _count > 1:
        await _fast_allocate_multi(query, uid, range_text, sid, _count, loading)
        return

    try:
        res = await fetch_number_async(range_text)
    except Exception as e:
        await _loading_done(loading)
        await query.message.edit_text(f"❌ Server error: {str(e)[:100]}")
        return
    await _loading_done(loading)

    if not res or not res.get("number"):
        await query.message.edit_text(
            "❌ <b>No number found.</b>\n\n"
            "<blockquote>⚠️ No number is available in this range right now, or the server is busy.\n"
            "Please try another range.</blockquote>",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔙 BACK", callback_data="back_services", style="danger")
            ]])
        )
        return

    clean_num = normalize_number(res["number"])
    last_range[uid] = range_text
    last_service[uid] = {"range": range_text, "sid": sid}
    active_numbers[clean_num] = {"uid": uid, "range": range_text, "timestamp": datetime.now(), "sid": sid or ""}
    monitor_wake.set()
    try:
        add_number_taken(uid, 1)
        save_number_range_info(uid, clean_num, range_text, sid)
    except Exception as e:
        print(f"⚠️ [number] could not save stats (number is still shown): {e}")

    try:
        country_flag, country_name = get_country_info(clean_num)
    except Exception as e:
        print(f"⚠️ [number] country lookup error: {e}")
        country_flag, country_name = "🌍", "Unknown"

    _v2 = is_number_template_v2_on()
    if res.get("otp_now") and res.get("otp"):
        otp_safe = html.escape(str(res["otp"]))
        sms_safe  = html.escape(str(res.get("sms") or ""))
        add_otp_received(uid)
        text = build_number_text_v2(country_flag, clean_num, res["otp"], res.get("sms")) if _v2 else (
            f"✅ <b>YOUR NUMBER</b> ✅\n\n"
            f"<blockquote>🌍 COUNTRY: <code>{country_flag} {html.escape(country_name)}</code></blockquote>\n"
            f"<blockquote>📶 RANGE: <code>{range_text}</code></blockquote>\n"
            f"<blockquote>📞 NUMBER: <code>+{clean_num}</code></blockquote>\n"
            f"<blockquote>🔑 OTP: <code>{otp_safe}</code></blockquote>"
            + (f"\n<blockquote>📩 SMS: <code>{sms_safe}</code></blockquote>" if sms_safe else "")
            + "\n\n<b>✅ OTP RECEIVED INSTANTLY!</b>"
        )
    else:
        text = build_number_text_v2(country_flag, clean_num) if _v2 else (
            f"✅ <b>YOUR NUMBER</b> ✅\n\n"
            f"<blockquote>🌍 COUNTRY: <code>{country_flag} {html.escape(country_name)}</code></blockquote>\n"
            f"<blockquote>📶 RANGE: <code>{range_text}</code></blockquote>\n"
            f"<blockquote>📞 NUMBER: <code>+{clean_num}</code></blockquote>\n\n"
            f"<b>📩 SMS STATUS: ⏳ WAITING...</b>"
        )

    # ★★★ USER BUTTONS COLOR UPDATED ★★★
    keyboard = _safe_number_keyboard(clean_num, _v2, country_flag, sid, uid=uid)
    await _show_numbers(query.message, text, keyboard)

async def worker():
    while True:
        task = await request_queue.get()
        try:
            if task['type'] == 'process_numbers':
                await process_numbers(task['update'], task['context'], task['range_text'], task['count'])
            elif task['type'] == 'search_otp':
                await perform_otp_search(task['update'], task['context'], task['target_num'])
            elif task['type'] == 'auto_number':
                await process_auto_number(task['update'], task['context'], task['range_text'])
        except Exception as e:
            print(f"Worker Error: {e}")
        finally:
            request_queue.task_done()

# ==================== AUTO NUMBER FROM LINK / DEEP LINK ====================

async def process_auto_number(update, context, range_text):
    uid = update.effective_user.id
    chat_id = update.effective_chat.id

    if is_user_banned(uid):
        await context.bot.send_message(chat_id=chat_id, text=tr(uid, "banned"), reply_markup=main_keyboard(uid))
        return

    status_msg = await context.bot.send_message(chat_id=chat_id, text="🔍 SEARCHING...")

    try:
        _count = get_numbers_per_click()
        if _count > 1:
            entries = await fetch_numbers_async(range_text, _count)
            if not entries:
                await status_msg.edit_text("❌ NO NUMBERS FOUND. TRY A VALID RANGE.")
                return
            _register_numbers(uid, range_text, entries)
            last_service.pop(uid, None)
            flag, name = get_country_info(entries[0]["num"])
            _v2 = is_number_template_v2_on()
            await _show_numbers(
                status_msg,
                _numbers_text(flag, name, range_text, entries, _v2, "YOUR NUMBER DETAILS"),
                _safe_number_keyboard(entries[0]["num"], _v2, flag, "", nums=[e["num"] for e in entries], uid=uid)
            )
            return

        res = await fetch_number_async(range_text)
        if not res:
            await status_msg.edit_text("❌ NO NUMBERS FOUND. TRY A VALID RANGE.")
            return

        generated_num = normalize_number(res["number"]) if res else None
        if not generated_num:
            await status_msg.edit_text("❌ NO NUMBERS FOUND. TRY A VALID RANGE.")
            return

        add_number_taken(uid, 1)
        last_range[uid] = range_text
        last_service.pop(uid, None)
        active_numbers[generated_num] = {"uid": uid, "range": range_text, "timestamp": datetime.now()}
        save_number_range_info(uid, generated_num, range_text)
        monitor_wake.set()

        country_flag, country_name = get_country_info(generated_num)

        _v2 = is_number_template_v2_on()
        if res.get("otp_now") and res.get("otp"):
            instant_otp = html.escape(str(res["otp"]))
            instant_sms = html.escape(str(res.get("sms") or ""))
            add_otp_received(uid)
            final_text = build_number_text_v2(country_flag, generated_num, res["otp"], res.get("sms")) if _v2 else (
                f"✅ <b>YOUR NUMBER DETAILS</b> ✅\n\n"
                f"<blockquote>🌍 COUNTRY: <code>{country_flag} {country_name}</code></blockquote>\n"
                f"<blockquote>📶 RANGE: <code>{range_text}</code></blockquote>\n\n"
                f"<blockquote>📞 NUMBER: <code>+{generated_num}</code></blockquote>\n\n"
                f"<blockquote>🔑 OTP: <code>{instant_otp}</code></blockquote>\n"
                + (f"<blockquote>📩 SMS: <code>{instant_sms}</code></blockquote>\n" if instant_sms else "")
                + f"\n<b>✅ OTP RECEIVED INSTANTLY!</b>"
            )
        else:
            final_text = build_number_text_v2(country_flag, generated_num) if _v2 else (
                f"✅ <b>YOUR NUMBER DETAILS</b> ✅\n\n"
                f"<blockquote>🌍 COUNTRY: <code>{country_flag} {country_name}</code></blockquote>\n"
                f"<blockquote>📶 RANGE: <code>{range_text}</code></blockquote>\n\n"
                f"<blockquote>📞 NUMBER: <code>+{generated_num}</code></blockquote>\n\n"
                f"<b>📩 SMS STATUS: ⏳ WAITING...</b>"
            )

        # ★★★ SAME RANGE BUTTON COLOR IN AUTO NUMBER (FOR CONSISTENCY) ★★★
        keyboard = _safe_number_keyboard(generated_num, _v2, country_flag, "", uid=uid)
        await _show_numbers(status_msg, final_text, keyboard)

    except Exception as e:
        print(f"Auto Number Error: {e}")
        await status_msg.edit_text(f"❌ Error: {str(e)}")

# ==================== USER PANEL — PROCESS NUMBERS ====================

async def process_numbers(update_or_query, context, range_text, count):
    if isinstance(update_or_query, Update) and update_or_query.callback_query:
        uid = update_or_query.callback_query.from_user.id
        chat_id = update_or_query.callback_query.message.chat_id
    else:
        uid = update_or_query.effective_user.id
        chat_id = update_or_query.effective_chat.id

    if is_user_banned(uid):
        await context.bot.send_message(chat_id=chat_id, text=tr(uid, "banned"), reply_markup=main_keyboard(uid))
        return

    status_msg = await context.bot.send_message(chat_id=chat_id, text="🔍 SEARCHING . . .")

    try:
        # 2 / 3 numbers per click (NUMBER MANAGE) — never fewer than what the caller asked for
        count = max(int(count), get_numbers_per_click())

        num_entries = await fetch_numbers_async(range_text, count)
        if not num_entries:
            await status_msg.edit_text("❌ NO NUMBERS FOUND. TRY A VALID RANGE.")
            return False

        _svc = last_service.get(uid) or {}
        _sid = _svc.get("sid", "") if _svc.get("range") == range_text else ""
        _register_numbers(uid, range_text, num_entries, _sid)

        country_flag, country_name = get_country_info(num_entries[0]["num"])
        _v2 = is_number_template_v2_on()
        final_text = _numbers_text(country_flag, country_name, range_text, num_entries, _v2, "YOUR NUMBER DETAILS")
        keyboard = _safe_number_keyboard(num_entries[0]["num"], _v2, country_flag, _sid, nums=[e["num"] for e in num_entries], uid=uid)

        return await _show_numbers(status_msg, final_text, keyboard)

    except Exception as e:
        print(f"Process Number Error: {e}")
        await status_msg.edit_text(f"❌ System Error: {str(e)}")
        return False

async def perform_otp_search(update, context, target_num):
    uid = str(update.effective_user.id)

    if is_user_banned(int(uid)):
        await update.message.reply_text(tr(int(uid), "banned"), reply_markup=main_keyboard(int(uid)))
        return

    # Ownership check — only let a user search OTPs for a number they actually took
    # themselves. Uses the persistent range_db (not the in-memory active_numbers,
    # which expires after 1hr / resets on restart) so this still works for recovery,
    # but blocks users from fishing for OTPs/credit on numbers that aren't theirs.
    if not is_admin(int(uid)):
        owner_record = get_range_record(target_num)
        if not owner_record or str(owner_record.get("user_id")) != uid:
            await update.message.reply_text(
                "🚫 <b>এই নাম্বারটি আপনার নেওয়া নয়।</b>\n\n"
                "<blockquote>শুধু নিজের নেওয়া নাম্বারের OTP সার্চ করা যাবে।</blockquote>",
                parse_mode="HTML",
                reply_markup=main_keyboard(int(uid))
            )
            return

    status_msg = await update.message.reply_text("🔍 SEARCHING IN SERVER...")

    try:
        r = await client_async.get(f"{BASE_URL}/api/success-otp-info")
        res = r.json()

        if "data" in res and "otps" in res["data"]:
            all_otps = res["data"]["otps"]
            found_otps = [o for o in all_otps if normalize_number(o.get("number", "")) == target_num]

            if not found_otps:
                error_msg = (
                    "━━━━━━━━━━━━━━━━━━\n❌ NO OTP FOUND\n━━━━━━━━━━━━━━━━━━\n\n"
                    f"📞 NUMBER:\n`+{target_num}`\n\n⏳ PLEASE TRY AGAIN LATER\n━━━━━━━━━━━━━━━━━━"
                )
                await status_msg.edit_text(error_msg, parse_mode="Markdown")
                await update.message.reply_text("🔙 RETURNING TO MAIN MENU...", reply_markup=main_keyboard(int(uid)))
            else:
                await status_msg.delete()

                for o in found_otps:
                    full_sms = o.get('message') or o.get('otp') or o.get('sms') or "No Content Found"
                    otp_code = extract_otp(full_sms)
                    otp_id = str(o.get("otp_id", ""))
                    sms_key = otp_id if otp_id else f"{target_num}_{full_sms}"

                    _sid = (get_range_record(target_num) or {}).get("sid", "")
                    otp_rate = get_rate_for_otp(_sid, full_sms, target_num)
                    credited = await credit_otp_if_new(sms_key, uid, otp_code, otp_rate)
                    if credited:
                        payment_status = f"💵 ADD BALANCE FOR {otp_rate:.2f} BDT"
                    else:
                        payment_status = "❌ ALREADY PAID"

                    country_flag, country_name = get_country_info(target_num)
                    service_name = detect_service(full_sms)

                    msg = (
                        f"✅ <b>OTP FOUND!</b>\n\n"
                        f"<blockquote>🌍 COUNTRY: <code>{country_flag} {country_name}</code></blockquote>\n"
                        f"<blockquote>📱 SERVICE: <code>{service_name}</code></blockquote>\n"
                        f"<blockquote>📞 NUMBER: <code>+{target_num}</code></blockquote>\n"
                        f"<blockquote>🔑 OTP: <code>{html.escape(otp_code)}</code></blockquote>\n\n"
                        f"<blockquote>📩 FULL SMS:\n<code>{html.escape(str(full_sms))}</code></blockquote>\n\n"
                        f"<b>{payment_status}</b>"
                    )
                    await update.message.reply_text(msg, parse_mode="HTML", reply_markup=main_keyboard(int(uid)))
        else:
            await status_msg.edit_text("❌ SERVER RETURNED AN ERROR.")
            await update.message.reply_text("🔙 Returning to Main Menu...", reply_markup=main_keyboard(int(uid)))

    except Exception as e:
        try:
            await status_msg.edit_text(f"❌ Error: {str(e)}")
        except:
            await update.message.reply_text(f"❌ Error: {str(e)}")
        await update.message.reply_text("🔙 Returning to Main Menu...", reply_markup=main_keyboard(int(uid)))

# ==================== REFER AND EARN SECTION ====================

async def refer_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id

    if is_user_banned(uid):
        await update.message.reply_text(tr(uid, "banned"), reply_markup=main_keyboard(uid))
        return

    user_data = get_user(uid)
    bot_info = await context.bot.get_me()

    referral_link = f"https://t.me/{bot_info.username}?start={uid}"
    successful_refers = get_referral_count(uid)
    bonus = get_referral_bonus()
    total_reward = float(load_referral_data().get(str(uid), {}).get("earned", 0.0))
    comm_line = ""
    if is_ref_commission_on() and calc_ref_commission() > 0:
        comm_line = f"<blockquote>💸 PLUS {calc_ref_commission():g} BDT FOR EVERY OTP YOUR REFERRALS RECEIVE</blockquote>\n\n"

    refer_msg = (
        f"🎁 <b>REFER AND EARN SYSTEM</b> 🎁\n\n"
        f"<blockquote>🚀 INVITE FRIENDS &amp; EARN {format_balance(bonus)} BDT EACH! 💸</blockquote>\n\n"
        f"{comm_line}"
        f"<i>ℹ️ Your referral must receive at least 1 OTP — then the bonus is added to your balance.</i>\n\n"
        f"<b>🔗 YOUR REFERRAL LINK:</b>\n"
        f"<blockquote><code>{referral_link}</code></blockquote>\n\n"
        f"<b>📊 YOUR STATS:</b>\n"
        f"<blockquote>👥 TOTAL REFERS: {successful_refers}\n"
        f"💰 TOTAL EARNED: {format_balance(total_reward)} BDT</blockquote>\n\n"
        f"✨ <b>SHARE LINK &amp; EARN MONEY!</b> ✨"
    )

    await update.message.reply_text(
        refer_msg,
        parse_mode="HTML",
        disable_web_page_preview=True,
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("👥 YOUR REFERRAL", callback_data=f"my_ref_{uid}", style="primary")
        ]])
    )

# ==================== WITHDRAW FUNCTIONS ====================

async def withdraw_method_selected(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    uid = update.effective_user.id

    if text == "❌ CANCEL":
        context.user_data["withdraw_mode"] = None
        await update.message.reply_text("❌ WITHDRAW CANCELLED", reply_markup=main_keyboard(uid))
        return

    label_to_key = {v: k for k, v in PAYMENT_METHOD_LABELS.items() if is_payment_method_enabled(k)}
    method_map = {v: PAYMENT_METHOD_NAMES[k] for k, v in PAYMENT_METHOD_LABELS.items() if is_payment_method_enabled(k)}
    if text in method_map:
        balance = get_user(uid)['balance']
        method_key = label_to_key[text]
        context.user_data["withdraw_method"] = method_map[text]
        context.user_data["withdraw_method_key"] = method_key
        context.user_data["withdraw_mode"] = "amount"
        msg = (
            f"<blockquote>💸 SEND YOUR AMOUNT!\n"
            f"💵 TOTAL BALANCE: {format_balance(balance)} BDT</blockquote>\n\n"
            f"<blockquote>📉 MINIMUM WITHDRAW {get_min_withdraw(method_key):.0f} BDT</blockquote>"
        )
        await update.message.reply_text(msg, parse_mode="HTML", reply_markup=cancel_keyboard())
    else:
        await update.message.reply_text("⚠️ PLEASE SELECT A VALID PAYMENT METHOD!", reply_markup=withdraw_method_keyboard())

async def withdraw_amount_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    uid = update.effective_user.id

    if text == "❌ CANCEL":
        context.user_data["withdraw_mode"] = None
        await update.message.reply_text("❌ WITHDRAW CANCELLED", reply_markup=main_keyboard(uid))
        return

    try:
        amount = float(text)
    except:
        await update.message.reply_text("⚠️ PLEASE SEND A VALID AMOUNT!", reply_markup=cancel_keyboard())
        return

    balance = get_user(uid)['balance']
    min_withdraw = get_min_withdraw(context.user_data.get("withdraw_method_key"))
    if amount < min_withdraw or amount > MAX_WITHDRAW:
        await update.message.reply_text(f"📉 MIN: {min_withdraw:.0f} BDT | MAX: {MAX_WITHDRAW} BDT", reply_markup=cancel_keyboard())
        return
    if amount > balance:
        await update.message.reply_text("🚫 INSUFFICIENT BALANCE!", reply_markup=cancel_keyboard())
        return

    context.user_data["withdraw_amount"] = amount
    context.user_data["withdraw_mode"] = "number"

    method_key = context.user_data.get("withdraw_method_key")
    if method_key == "pm_binance":
        await update.message.reply_text(
            "🆔 PLEASE SEND YOUR BINANCE ID!\n\n<blockquote>🔢 EXAMPLE: 432767980</blockquote>",
            parse_mode="HTML", reply_markup=cancel_keyboard()
        )
    else:
        await update.message.reply_text(
            "📞 PLEASE SEND YOUR PAYMENT NUMBER!\n\n<blockquote>🔢 EXAMPLE: 017XXXXXXXX</blockquote>",
            parse_mode="HTML", reply_markup=cancel_keyboard()
        )

async def withdraw_number_received(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip()
    uid = update.effective_user.id

    if text == "❌ CANCEL":
        context.user_data["withdraw_mode"] = None
        await update.message.reply_text("❌ WITHDRAW CANCELLED", reply_markup=main_keyboard(uid))
        return

    method_key = context.user_data.get("withdraw_method_key")
    is_binance = method_key == "pm_binance"

    if is_binance:
        if not is_valid_binance_id(text):
            await update.message.reply_text("⚠️ PLEASE SEND A VALID BINANCE ID!", reply_markup=cancel_keyboard())
            return
    else:
        if not is_valid_bangladesh_number(text):
            await update.message.reply_text("⚠️ PLEASE SEND VALID NUMBER! 017XXXXXXXX", reply_markup=cancel_keyboard())
            return

    method = context.user_data.get("withdraw_method")
    amount = context.user_data.get("withdraw_amount")
    payment_number = text
    payment_id = generate_payment_id()

    context.user_data["temp_withdraw"] = {
        "method": method, "amount": amount,
        "number": payment_number, "payment_id": payment_id
    }

    number_label = "BINANCE ID" if is_binance else "NUMBER"
    msg = (
        "✨ <b>YOUR PAYMENT DETAILS!</b> ✨\n\n"
        f"<blockquote>📝 METHOD: {method}\n"
        f"📞 {number_label}: {payment_number}\n\n"
        f"✅ CORRECT → CONFIRM\n❌ WRONG → CANCEL</blockquote>"
    )
    await update.message.reply_text(
        msg, parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("❌ CANCEL", callback_data="withdraw_cancel", style="danger"),
            InlineKeyboardButton("✅ CONFIRM", callback_data="withdraw_confirm", style="success")
        ]])
    )

async def process_withdraw_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    uid = query.from_user.id
    await query.answer()

    temp_data = context.user_data.get("temp_withdraw")
    if not temp_data:
        await query.message.reply_text("⚠️ SESSION EXPIRED.", reply_markup=main_keyboard(uid))
        return

    # Clear immediately so a rapid double-tap on CONFIRM can't submit two withdraw requests
    context.user_data["temp_withdraw"] = None
    context.user_data["withdraw_mode"] = None

    method = temp_data["method"]
    amount = temp_data["amount"]
    payment_number = temp_data["number"]
    payment_id = temp_data["payment_id"]

    new_balance = await try_deduct_balance(uid, amount)
    if new_balance is None:
        await query.message.edit_text("🚫 INSUFFICIENT BALANCE! Your balance may have changed since you started this request.")
        return

    wr = load_withdraw_requests()
    wr[str(payment_id)] = {
        "user_id": uid, "method": method, "amount": amount,
        "number": payment_number, "payment_id": payment_id,
        "status": "pending", "timestamp": datetime.now().isoformat()
    }
    save_withdraw_requests(wr)

    number_label = "BINANCE ID" if method == "BINANCE" else "NUMBER"

    await query.message.edit_text(
        f"✅ <b>WITHDRAWAL REQUEST SUBMITTED</b> ✅\n\n"
        f"<blockquote>📝 METHOD: <code>{method}</code>\n"
        f"📞 {number_label}: <code>{payment_number}</code>\n"
        f"💰 AMOUNT: <code>{format_balance(amount)} BDT</code>\n"
        f"🆔 ID: <code>{payment_id}</code></blockquote>",
        parse_mode="HTML"
    )
    await context.bot.send_message(uid, "🎉 <b>WITHDRAW REQUEST SUBMITTED!</b>", parse_mode="HTML", reply_markup=main_keyboard(uid))

    usd_line = f"\n💵 USD (≈{BDT_TO_USD_RATE} BDT/$): <code>{amount / BDT_TO_USD_RATE:.2f} USD</code>" if method == "BINANCE" else ""
    admin_msg = (
        f"✅ <b>NEW WITHDRAWAL REQUEST</b>\n\n"
        f"<blockquote>🆔 USER: <code>{uid}</code>\n"
        f"📝 METHOD: <code>{method}</code>\n"
        f"📞 {number_label}: <code>{payment_number}</code>\n"
        f"💰 AMOUNT: <code>{format_balance(amount)} BDT</code>{usd_line}\n"
        f"🆔 ID: <code>{payment_id}</code></blockquote>"
    )
    admin_kb = InlineKeyboardMarkup([[
        InlineKeyboardButton("❌ REJECT", callback_data=f"admin_reject_{payment_id}", style="danger"),
        InlineKeyboardButton("✅ APPROVE", callback_data=f"admin_approve_{payment_id}", style="success")
    ]])
    for admin_id in ADMINS:
        try:
            await context.bot.send_message(admin_id, admin_msg, parse_mode="HTML", reply_markup=admin_kb)
        except Exception as e:
            print(f"Admin notify fail {admin_id}: {e}")

async def process_withdraw_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    uid = query.from_user.id
    await query.answer()
    context.user_data["temp_withdraw"] = None
    context.user_data["withdraw_mode"] = None
    await query.message.edit_text("❌ WITHDRAW CANCELLED")
    await context.bot.send_message(uid, tr(uid, "menu_prompt"), parse_mode="Markdown", reply_markup=main_keyboard(uid))

# ==================== ADMIN PANEL - WITHDRAW APPROVAL ====================

async def admin_approve_withdraw(update, context, payment_id):
    query = update.callback_query
    await query.answer()
    wr = load_withdraw_requests()
    if payment_id not in wr:
        await query.message.reply_text("⚠️ REQUEST NOT FOUND!")
        return
    rd = wr[payment_id]
    uid = rd["user_id"]
    method = rd["method"]
    amount = rd["amount"]
    payment_number = rd["number"]

    current_status = rd.get("status")
    if current_status in ("approved", "rejected"):
        await query.answer(f"⚠️ Already {current_status}, no action taken.", show_alert=True)
        return

    wr[payment_id]["status"] = "approved"
    save_withdraw_requests(wr)

    try:
        await context.bot.send_message(
            uid,
            f"🎉 <b>WITHDRAWAL APPROVED!</b>\n\n"
            f"<blockquote>📝 METHOD: <code>{method}</code>\n"
            f"📞 NUMBER: <code>{payment_number}</code>\n"
            f"💰 AMOUNT: <code>{format_balance(amount)} BDT</code></blockquote>",
            parse_mode="HTML"
        )
    except:
        pass
    await query.message.edit_text(
        f"✅ APPROVED | User: {uid} | Amount: {format_balance(amount)} BDT",
        reply_markup=None
    )

async def admin_reject_withdraw(update, context, payment_id):
    query = update.callback_query
    await query.answer()
    wr = load_withdraw_requests()
    if payment_id not in wr:
        await query.message.reply_text("⚠️ REQUEST NOT FOUND!")
        return
    rd = wr[payment_id]
    uid = rd["user_id"]
    amount = rd["amount"]

    current_status = rd.get("status")
    if current_status in ("approved", "rejected"):
        await query.answer(f"⚠️ Already {current_status}, no action taken.", show_alert=True)
        return

    wr[payment_id]["status"] = "rejected"
    save_withdraw_requests(wr)

    # Refund the deducted amount back to the user's balance
    new_balance = await update_db_balance(uid, amount)

    try:
        await context.bot.send_message(
            uid,
            f"❌ <b>WITHDRAWAL REQUEST REJECTED</b>\n\n"
            f"<blockquote>💰 AMOUNT REFUNDED: <code>{format_balance(amount)} BDT</code>\n"
            f"💵 NEW BALANCE: <code>{format_balance(new_balance)} BDT</code></blockquote>\n\n"
            f"Contact admin for more info.",
            parse_mode="HTML"
        )
    except:
        pass
    await query.message.edit_text(
        f"❌ REJECTED & REFUNDED | User: {uid} | Amount: {format_balance(amount)} BDT",
        reply_markup=None
    )

# ==================== ADMIN PANEL - BALANCE MANAGEMENT ====================

async def admin_add_balance_start(update, context):
    context.user_data["add_balance_mode"] = True
    context.user_data["remove_balance_mode"] = False
    await update.message.reply_text("💰 SEND USER ID TO ADD BALANCE:")

async def admin_remove_balance_start(update, context):
    context.user_data["remove_balance_mode"] = True
    context.user_data["add_balance_mode"] = False
    await update.message.reply_text("💸 SEND USER ID TO REMOVE BALANCE:")

async def process_add_balance_user(update, context):
    uid_to_add = update.message.text.strip()
    if not uid_to_add.isdigit():
        await update.message.reply_text("❌ INVALID USER ID!")
        return
    uid_to_add_int = int(uid_to_add)
    if not user_exists(uid_to_add_int):
        await update.message.reply_text("❌ USER NOT FOUND!")
        context.user_data["add_balance_mode"] = False
        return
    context.user_data["pending_add_user"] = uid_to_add_int
    await update.message.reply_text("💵 SEND AMOUNT TO ADD:")

async def process_remove_balance_user(update, context):
    uid_to_remove = update.message.text.strip()
    if not uid_to_remove.isdigit():
        await update.message.reply_text("❌ INVALID USER ID!")
        return
    uid_to_remove_int = int(uid_to_remove)
    if not user_exists(uid_to_remove_int):
        await update.message.reply_text("❌ USER NOT FOUND!")
        context.user_data["remove_balance_mode"] = False
        return
    context.user_data["pending_remove_user"] = uid_to_remove_int
    await update.message.reply_text("💸 SEND AMOUNT TO REMOVE:")

async def process_add_balance_amount(update, context):
    try:
        amount = float(update.message.text.strip())
        if amount <= 0: raise ValueError
    except:
        await update.message.reply_text("❌ INVALID AMOUNT!")
        return
    uid = context.user_data.get("pending_add_user")
    if not uid:
        context.user_data["add_balance_mode"] = False
        await update.message.reply_text("⚠️ SESSION EXPIRED.")
        return
    old_balance = get_user(uid).get("balance", 0)
    new_balance = await update_db_balance(uid, amount)
    await update.message.reply_text(
        f"✅ **ADD BALANCE SUCCESSFUL**\n🆔 USER: `{uid}`\n"
        f"💰 ADDED: `{format_balance(amount)} BDT`\n"
        f"📈 NEW BALANCE: `{format_balance(new_balance)} BDT`",
        parse_mode="Markdown"
    )
    try:
        await context.bot.send_message(uid, f"🎉 ADMIN ADDED `{format_balance(amount)} BDT` TO YOUR ACCOUNT!\n💵 NEW BALANCE: `{format_balance(new_balance)} BDT`", parse_mode="Markdown")
    except:
        pass
    context.user_data["add_balance_mode"] = False
    context.user_data["pending_add_user"] = None

async def process_remove_balance_amount(update, context):
    try:
        amount = float(update.message.text.strip())
        if amount <= 0: raise ValueError
    except:
        await update.message.reply_text("❌ INVALID AMOUNT!")
        return
    uid = context.user_data.get("pending_remove_user")
    if not uid:
        context.user_data["remove_balance_mode"] = False
        await update.message.reply_text("⚠️ SESSION EXPIRED.")
        return
    old_balance = get_user(uid).get("balance", 0)
    if amount > old_balance:
        await update.message.reply_text(f"❌ INSUFFICIENT BALANCE! Current: {format_balance(old_balance)} BDT")
        context.user_data["remove_balance_mode"] = False
        context.user_data["pending_remove_user"] = None
        return
    new_balance = await update_db_balance(uid, -amount)
    await update.message.reply_text(
        f"✅ **REMOVE BALANCE SUCCESSFUL**\n🆔 USER: `{uid}`\n"
        f"💸 REMOVED: `{format_balance(amount)} BDT`\n"
        f"📉 NEW BALANCE: `{format_balance(new_balance)} BDT`",
        parse_mode="Markdown"
    )
    try:
        await context.bot.send_message(uid, f"⚠️ ADMIN REMOVED `{format_balance(amount)} BDT` FROM YOUR ACCOUNT!\n💵 NEW BALANCE: `{format_balance(new_balance)} BDT`", parse_mode="Markdown")
    except:
        pass
    context.user_data["remove_balance_mode"] = False
    context.user_data["pending_remove_user"] = None

# ==================== ADMIN PANEL - OTP RATE ====================

async def admin_otp_rate_start(update, context):
    context.user_data["otp_rate_mode"] = True
    current = get_otp_rate()
    await update.message.reply_text(
        f"💱 CURRENT OTP RATE: `{current:.2f} BDT`\n\n💵 SEND THE NEW RATE (e.g. 0.60):",
        parse_mode="Markdown",
        reply_markup=cancel_keyboard()
    )

async def process_otp_rate_amount(update, context):
    context.user_data["otp_rate_mode"] = False
    try:
        new_rate = float(update.message.text.strip())
        if new_rate <= 0:
            raise ValueError
    except (TypeError, ValueError):
        await update.message.reply_text("❌ INVALID RATE! SEND A POSITIVE NUMBER, e.g. 0.60", reply_markup=system_config_keyboard())
        return
    set_otp_rate(new_rate)
    await update.message.reply_text(
        f"✅ **OTP RATE UPDATED**\n💱 NEW RATE: `{new_rate:.2f} BDT` PER OTP",
        parse_mode="Markdown",
        reply_markup=system_config_keyboard()
    )

# ==================== ADMIN PANEL - BAN/UNBAN ====================

async def admin_ban_user_start(update, context):
    context.user_data["admin_ban_mode"] = True
    context.user_data["admin_unban_mode"] = False
    await update.message.reply_text("🚫 SEND TELEGRAM ID TO BAN USER:")

async def admin_unban_user_start(update, context):
    context.user_data["admin_unban_mode"] = True
    context.user_data["admin_ban_mode"] = False
    await update.message.reply_text("🔓 SEND TELEGRAM ID TO UNBAN USER:")

async def process_ban_user(update, context):
    uid_to_ban = update.message.text.strip()
    if not uid_to_ban.isdigit():
        await update.message.reply_text("❌ INVALID USER ID!")
        return
    uid_to_ban_int = int(uid_to_ban)
    if not user_exists(uid_to_ban_int):
        await update.message.reply_text("❌ USER NOT FOUND!")
        context.user_data["admin_ban_mode"] = False
        return
    if is_user_banned(uid_to_ban_int):
        await update.message.reply_text("⚠️ USER IS ALREADY BANNED!")
        context.user_data["admin_ban_mode"] = False
        return
    ban_user(uid_to_ban_int)
    try:
        await context.bot.send_message(uid_to_ban_int, "🚫 **YOU HAVE BEEN BANNED**\n📞 Contact support.", parse_mode="Markdown")
    except:
        pass
    await update.message.reply_text(f"✅ USER `{uid_to_ban}` BANNED!", parse_mode="Markdown", reply_markup=system_config_keyboard())
    context.user_data["admin_ban_mode"] = False

async def process_unban_user(update, context):
    uid_to_unban = update.message.text.strip()
    if not uid_to_unban.isdigit():
        await update.message.reply_text("❌ INVALID USER ID!")
        return
    uid_to_unban_int = int(uid_to_unban)
    if not is_user_banned(uid_to_unban_int):
        await update.message.reply_text("⚠️ THIS USER IS NOT BANNED!")
        context.user_data["admin_unban_mode"] = False
        return
    unban_user(uid_to_unban_int)
    try:
        await context.bot.send_message(uid_to_unban_int, "✅ **YOU HAVE BEEN UNBANNED!** Use /start", parse_mode="Markdown")
    except:
        pass
    await update.message.reply_text(f"✅ USER `{uid_to_unban}` UNBANNED!", parse_mode="Markdown", reply_markup=system_config_keyboard())
    context.user_data["admin_unban_mode"] = False

async def show_banned_users_list(update, context):
    banned_list = load_banned_users()
    if not banned_list:
        await update.message.reply_text("📜 NO BANNED USERS.", reply_markup=system_config_keyboard())
        return
    text = "📜 **BANNED USER LIST**\n━━━━━━━━━━━━━━━━━━━━\n\n"
    for i, uid in enumerate(banned_list, 1):
        text += f"{i}. `{uid}`\n"
    text += f"\n📊 Total: {len(banned_list)}"
    await update.message.reply_text(text, parse_mode="Markdown", reply_markup=system_config_keyboard())

# ==================== ADMIN PANEL - SERVICE ON/OFF MANAGEMENT ====================

def _build_manage_services_rows(services):
    disabled = get_disabled_services()
    buttons = []
    for i, svc in enumerate(services):
        sid = svc.get("sid", f"Service {i+1}")
        is_off = sid in disabled
        status = "❌" if is_off else "✅"
        buttons.append(InlineKeyboardButton(
            f"{status} {sid}",
            callback_data=f"togsvc_{i}",
            style=("danger" if is_off else "success")
        ))
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    cur = get_service_design()
    design_row = [
        InlineKeyboardButton(("✅ " if n == cur else "") + f"DESIGN V{n}",
                             callback_data=f"svcdesign_{n}",
                             style=("success" if n == cur else "primary"))
        for n in SERVICE_DESIGN_NAMES
    ]
    rows.insert(0, design_row)
    rows.append([InlineKeyboardButton("💰 SERVICE PRICING SETUP", callback_data="svcprice_menu", style="primary")])
    rows.append([InlineKeyboardButton("🌍 COUNTRY PRICING SETUP", callback_data="cprice_menu", style="primary")])
    rows.append([InlineKeyboardButton("🔙 CLOSE", callback_data="close_admin_menu", style="danger")])
    return rows

def _manage_services_text():
    return (
        "📡 <b>MANAGE SERVICES</b>\n\n"
        "<blockquote>✅ = shown to users | ❌ = hidden from users\n"
        "Tap a service to enable/disable it in GET NUMBER.\n\n"
        "🎨 DESIGN V1 = Classic | V2 = Icons | V3 = Bars\n"
        "Tap a design to change how GET NUMBER looks.\n\n"
        "💰 SERVICE PRICING SETUP = set the OTP price of each service.\n"
        "🌍 COUNTRY PRICING SETUP = set one price for a country in ALL services.</blockquote>"
    )

def _build_service_price_rows(services):
    buttons = []
    for i, svc in enumerate(services):
        sid = svc.get("sid", f"Service {i+1}")
        price = get_service_price(sid)
        label = f"{sid} · {price:g}৳" if price is not None else f"{sid} · DEFAULT"
        buttons.append(InlineKeyboardButton(label, callback_data=f"svcprice_{i}",
                                            style=("success" if price is not None else "primary")))
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    rows.append([InlineKeyboardButton("◀️ BACK", callback_data="svcprice_back", style="danger")])
    return rows

def _service_price_text():
    return (
        "💰 <b>SERVICE PRICING SETUP</b>\n\n"
        f"<blockquote>Tap a service and send its OTP price in BDT (e.g. <code>0.2</code> = 20 paisa).\n"
        f"The price shows next to every country in GET NUMBER and is paid for each OTP of that service.\n\n"
        f"DEFAULT = the global OTP RATE ({get_otp_rate():.2f} BDT).</blockquote>"
    )

async def show_manage_services_menu(update, context):
    services = get_cached_services()
    if not services:
        await _do_liveaccess_fetch()
        services = get_cached_services()
    if not services:
        await update.message.reply_text(
            "⚠️ No services are loaded yet. Please try again in a moment.",
            reply_markup=system_config_keyboard()
        )
        return
    context.user_data["admin_svc_list"] = services
    rows = _build_manage_services_rows(services)
    await update.message.reply_text(
        _manage_services_text(),
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(rows)
    )

COUNTRY_PRICE_PAGE = 20

def _all_countries(services):
    """Every country found in the ranges of every service -> sorted [(flag, name)]."""
    seen = {}
    for svc in services or []:
        for r in svc.get("ranges", []) or []:
            prefix = re.sub(r'\D', '', re.sub(r'[xX]+$', '', str(r)).strip())
            flag, cname = get_country_info(prefix)
            if cname not in seen:
                seen[cname] = flag
    return sorted(((f, n) for n, f in seen.items()), key=lambda t: t[1].lower())

def _build_country_price_rows(countries, page):
    pages = max(1, (len(countries) + COUNTRY_PRICE_PAGE - 1) // COUNTRY_PRICE_PAGE)
    page = max(0, min(page, pages - 1))
    start = page * COUNTRY_PRICE_PAGE
    buttons = []
    for i in range(start, min(start + COUNTRY_PRICE_PAGE, len(countries))):
        flag, cname = countries[i]
        price = get_country_price(cname)
        label = f"{flag} {cname} · {price:g}৳" if price is not None else f"{flag} {cname}"
        buttons.append(InlineKeyboardButton(label, callback_data=f"cprice_{i}",
                                            style=("success" if price is not None else "primary")))
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    if pages > 1:
        nav = []
        if page > 0:
            nav.append(InlineKeyboardButton("⬅️ PREV", callback_data=f"cprice_pg_{page - 1}", style="primary"))
        nav.append(InlineKeyboardButton(f"{page + 1}/{pages}", callback_data="noop_svc", style="primary"))
        if page < pages - 1:
            nav.append(InlineKeyboardButton("NEXT ➡️", callback_data=f"cprice_pg_{page + 1}", style="primary"))
        rows.append(nav)
    rows.append([InlineKeyboardButton("◀️ BACK", callback_data="svcprice_back", style="danger")])
    return rows

def _country_price_text():
    return (
        "🌍 <b>COUNTRY PRICING SETUP</b>\n\n"
        "<blockquote>Tap a country and send its OTP price in BDT (e.g. <code>0.5</code>).\n"
        "That price is set for this country in ALL services (Facebook, Emo, ...).\n"
        "Other countries keep their service price. If a service price is set later, "
        "the newest one wins.</blockquote>"
    )

async def process_country_price_input(update, context):
    cname = context.user_data.get("country_price_name")
    context.user_data["country_price_name"] = None
    txt = (update.message.text or "").strip()
    if txt == "❌ CANCEL" or not cname:
        await update.message.reply_text("❌ CANCELLED", reply_markup=system_config_keyboard())
        return
    try:
        value = float(txt.replace(",", "."))
        if value < 0 or value > 1000:
            raise ValueError
    except (TypeError, ValueError):
        await update.message.reply_text("❌ INVALID PRICE! SEND A NUMBER, e.g. 0.5 (or 0 to remove)", reply_markup=system_config_keyboard())
        return
    set_country_price(cname, value if value > 0 else None)
    if value > 0:
        msg = f"✅ <b>{html.escape(cname)}</b> PRICE SET: <b>{value:g} BDT</b> PER OTP (all services)"
    else:
        msg = f"✅ <b>{html.escape(cname)}</b> COUNTRY PRICE REMOVED: service prices apply again"
    await update.message.reply_text(msg, parse_mode="HTML", reply_markup=system_config_keyboard())
    countries = context.user_data.get("admin_country_list") or []
    if countries:
        await update.message.reply_text(
            _country_price_text(), parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup(_build_country_price_rows(countries, context.user_data.get("cprice_page", 0))))

async def process_svc_price_input(update, context):
    sid = context.user_data.get("svc_price_sid")
    context.user_data["svc_price_sid"] = None
    txt = (update.message.text or "").strip()
    if txt == "❌ CANCEL" or not sid:
        await update.message.reply_text("❌ CANCELLED", reply_markup=system_config_keyboard())
        return
    try:
        value = float(txt.replace(",", "."))
        if value < 0 or value > 1000:
            raise ValueError
    except (TypeError, ValueError):
        await update.message.reply_text("❌ INVALID PRICE! SEND A NUMBER, e.g. 0.2 (or 0 for DEFAULT)", reply_markup=system_config_keyboard())
        return
    set_service_price(sid, value if value > 0 else None)
    if value > 0:
        msg = f"✅ <b>{html.escape(sid)}</b> PRICE SET: <b>{value:g} BDT</b> PER OTP"
    else:
        msg = f"✅ <b>{html.escape(sid)}</b> PRICE RESET: now uses the DEFAULT OTP RATE ({get_otp_rate():.2f} BDT)"
    await update.message.reply_text(msg, parse_mode="HTML", reply_markup=system_config_keyboard())
    services = context.user_data.get("admin_svc_list") or get_cached_services() or []
    if services:
        await update.message.reply_text(_service_price_text(), parse_mode="HTML",
                                        reply_markup=InlineKeyboardMarkup(_build_service_price_rows(services)))

# ==================== ADMIN PANEL - PAYMENT SETUP ====================

def _build_payment_management_rows():
    flags = get_payment_flags()
    buttons = []
    for key, label in PAYMENT_METHOD_LABELS.items():
        enabled = flags.get(key, True)
        status = "✅" if enabled else "❌"
        buttons.append(InlineKeyboardButton(
            f"{status} {label}",
            callback_data=f"togpay_{key}",
            style=("success" if enabled else "danger")
        ))
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    rows.append([InlineKeyboardButton("📉 MINIMUM WITHDRAW LIMITS", callback_data="minwd_menu", style="primary")])
    rows.append([InlineKeyboardButton("🔙 CLOSE", callback_data="close_admin_menu", style="danger")])
    return rows

def _build_min_withdraw_menu_rows():
    amounts = get_min_withdraw_map()
    buttons = [
        InlineKeyboardButton(f"{PAYMENT_METHOD_LABELS[key]}: {amounts[key]:.0f} BDT", callback_data=f"selminwd_{key}", style="primary")
        for key in PAYMENT_METHOD_LABELS
    ]
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    rows.append([InlineKeyboardButton("🔙 BACK", callback_data="minwd_back", style="danger")])
    return rows

async def show_payment_management_menu(update, context):
    rows = _build_payment_management_rows()
    await update.message.reply_text(
        "💳 <b>PAYMENT SETUP</b>\n\n"
        "<blockquote>✅ = shown to users | ❌ = hidden from withdraw list\n"
        "Tap a payment method to turn it on/off, or tap MINIMUM WITHDRAW LIMITS to set each method's own minimum.</blockquote>",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(rows)
    )

async def admin_min_withdraw_start(update, context, key):
    context.user_data["min_withdraw_mode"] = True
    context.user_data["min_withdraw_target"] = key
    current = get_min_withdraw(key)
    await update.effective_message.reply_text(
        f"📉 {PAYMENT_METHOD_LABELS[key]} — CURRENT MINIMUM WITHDRAW: `{current:.0f} BDT`\n\n💵 SEND THE NEW MINIMUM (e.g. 50):",
        parse_mode="Markdown",
        reply_markup=cancel_keyboard()
    )

async def process_min_withdraw_amount(update, context):
    context.user_data["min_withdraw_mode"] = False
    key = context.user_data.get("min_withdraw_target")
    context.user_data["min_withdraw_target"] = None
    if key not in PAYMENT_METHOD_LABELS:
        await update.message.reply_text("⚠️ Session expired — please reopen MINIMUM WITHDRAW LIMITS.", reply_markup=admin_main_keyboard())
        return
    try:
        new_amount = float(update.message.text.strip())
        if new_amount <= 0:
            raise ValueError
    except (TypeError, ValueError):
        await update.message.reply_text("❌ INVALID AMOUNT! SEND A POSITIVE NUMBER, e.g. 50", reply_markup=admin_main_keyboard())
        return
    set_min_withdraw(key, new_amount)
    await update.message.reply_text(
        f"✅ **MINIMUM WITHDRAW UPDATED**\n{PAYMENT_METHOD_LABELS[key]} — NEW MINIMUM: `{new_amount:.0f} BDT`",
        parse_mode="Markdown",
        reply_markup=admin_main_keyboard()
    )

# ==================== ADMIN PANEL - MAIN MENU BUTTON MANAGEMENT ====================

def _build_manage_buttons_rows():
    flags = get_button_flags()
    buttons = []
    for key, label in BUTTON_FLAG_LABELS.items():
        enabled = flags.get(key, True)
        status = "✅" if enabled else "❌"
        buttons.append(InlineKeyboardButton(
            f"{status} {label}",
            callback_data=f"togbtn_{key}",
            style=("success" if enabled else "danger")
        ))
    rows = [buttons[i:i + 2] for i in range(0, len(buttons), 2)]
    rows.append([InlineKeyboardButton("🔙 CLOSE", callback_data="close_admin_menu", style="danger")])
    return rows

async def show_manage_buttons_menu(update, context):
    rows = _build_manage_buttons_rows()
    await update.message.reply_text(
        "🔘 <b>MANAGE BUTTONS</b>\n\n"
        "<blockquote>✅ = visible in main menu | ❌ = hidden from main menu\n"
        "Tap a button to show/hide it for users.</blockquote>",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(rows)
    )

# ==================== ADMIN PANEL - NUMBER MANAGE ====================

def _build_number_manage_rows():
    on = is_old_number_delete_on()
    v2 = is_number_template_v2_on()
    ssms = get_switch("short_sms", True)
    m2 = get_switch("multi_num_2", False)
    m3 = get_switch("multi_num_3", False)
    return [
        [InlineKeyboardButton(
            f"{'✅' if on else '❌'} OLD NUMBER DELETE: {'ON' if on else 'OFF'}",
            callback_data="togoldnum",
            style=("success" if on else "danger")
        )],
        [InlineKeyboardButton(
            f"{'✅' if v2 else '❌'} NUMBER TEMPLATE V2: {'ON' if v2 else 'OFF'}",
            callback_data="togtplv2",
            style=("success" if v2 else "danger")
        )],
        [InlineKeyboardButton(
            f"{'✅' if ssms else '❌'} SHORT SMS: {'ON' if ssms else 'OFF'}",
            callback_data="togshortsms",
            style=("success" if ssms else "danger")
        )],
        [InlineKeyboardButton(
            f"{'✅' if m2 else '❌'} 2 NUMBERS PER CLICK: {'ON' if m2 else 'OFF'}",
            callback_data="togmulti2",
            style=("success" if m2 else "danger")
        )],
        [InlineKeyboardButton(
            f"{'✅' if m3 else '❌'} 3 NUMBERS PER CLICK: {'ON' if m3 else 'OFF'}",
            callback_data="togmulti3",
            style=("success" if m3 else "danger")
        )],
        [InlineKeyboardButton("🔙 CLOSE", callback_data="close_admin_menu", style="danger")]
    ]

async def show_number_manage_menu(update, context):
    await update.message.reply_text(
        "🔢 <b>NUMBER MANAGE</b>\n\n"
        "<blockquote>❌ OFF (default) = old number stays above when a user gets a NEW NUMBER\n"
        "✅ ON = old number message is deleted automatically when a user gets a NEW NUMBER</blockquote>\n\n"
        "<blockquote>🧾 <b>NUMBER TEMPLATE V2</b>\n"
        "❌ OFF (default) = normal message (country, range, number, status)\n"
        "✅ ON = flag + NEW NUMBER header, platform button, number as a one-tap copy button, CHANGE COUNTRY, NEW NUMBER / OTP GROUP buttons, and a neat OTP RECEIVED message</blockquote>\n\n"
        "<blockquote>✂️ <b>SHORT SMS</b> (only works while V2 is ON)\n"
        "✅ ON (default) = OTP message shows only number + OTP, and the OTP group message is short too\n"
        "❌ OFF = full SMS message is shown again</blockquote>\n\n"
        "<blockquote>🔢 <b>2 / 3 NUMBERS PER CLICK</b>\n"
        "❌ OFF (default) = every click gives 1 number\n"
        "✅ ON = every click (country, custom range, NEW NUMBER) gives 2 (or 3) numbers. Only one of them can be ON at a time.</blockquote>",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(_build_number_manage_rows())
    )

# ==================== ADMIN PANEL - REFER CONTROL ====================

def _build_refer_control_rows():
    on = is_ref_commission_on()
    return [
        [InlineKeyboardButton(f"🎁 REFER BONUS: {get_referral_bonus():.2f} BDT ✏️", callback_data="refctl_bonus", style="primary")],
        [InlineKeyboardButton(f"{'✅' if on else '❌'} OTP COMMISSION: {'ON' if on else 'OFF'}", callback_data="refctl_tog", style=("success" if on else "danger"))],
        [InlineKeyboardButton(f"💰 COMMISSION PER OTP: {get_ref_commission():.2f} BDT ✏️", callback_data="refctl_comm", style="primary")],
        [InlineKeyboardButton("📥 REFERRAL USER LIST (TXT)", callback_data="refctl_list", style="primary")],
        [InlineKeyboardButton("🔙 CLOSE", callback_data="close_admin_menu", style="danger")]
    ]

def _refer_control_text():
    return (
        "🎁 <b>REFER CONTROL</b>\n\n"
        f"<blockquote>🎁 <b>REFER BONUS</b>\nA new user joins with someone's link and completes force-join → the referral is counted. After that user receives at least 1 OTP → the referrer gets {get_referral_bonus():.2f} BDT.</blockquote>\n\n"
        f"<blockquote>💸 <b>OTP COMMISSION</b> (OFF by default)\nEvery successful OTP of a referred user pays the referrer {get_ref_commission():.2f} BDT extra (paid by the bot, not taken from the user).</blockquote>"
    )

async def show_refer_control_menu(update, context):
    await update.message.reply_text(
        _refer_control_text(), parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(_build_refer_control_rows())
    )

_REF_INPUT = {
    "bonus": ("referral_bonus", "REFER BONUS"),
    "comm": ("ref_commission", "COMMISSION PER OTP"),
}

async def process_ref_input(update, context):
    key = context.user_data.get("ref_input")
    context.user_data["ref_input"] = None
    setting, label = _REF_INPUT[key]
    try:
        value = float(update.message.text.strip())
        if value < 0:
            raise ValueError
    except (TypeError, ValueError):
        await update.message.reply_text("❌ INVALID AMOUNT! SEND A NUMBER, e.g. 0.50", reply_markup=system_config_keyboard())
        return
    set_ref_setting(setting, value)
    await update.message.reply_text(f"✅ {label} UPDATED: {value:.2f} BDT", reply_markup=system_config_keyboard())
    await show_refer_control_menu(update, context)

# ==================== FORCE JOIN SYSTEM (V5) ====================
# Admin: SYSTEM CONFIGURATION -> 🔐 FORCE JOIN
#   ADD CHANNEL / GROUP -> pick CHANNEL or GROUP -> pick PUBLIC or PRIVATE -> send the link.
#   PUBLIC  : link / @username is enough (bot must be ADMIN there).
#   PRIVATE : invite link first, then the bot asks for the chat ID automatically
#             (or just forward any message from that chat). Bot must be ADMIN there.
# /start always shows the normal welcome + menu. Join buttons (side by side) are attached to the
# welcome message, and any feature a non-joined user tries to use shows the "ACCESS LOCKED" card.
import time as _fj_time
from telegram.ext import ApplicationHandlerStop, TypeHandler as _FJTypeHandler

FJ_KEY = "force_join"
FJ_MAX_ITEMS = 8
FJ_CACHE_TTL = 90          # seconds a positive "joined" answer is remembered (saves Telegram API calls)
_FJ_CFG = {"v": None}
_FJ_JOINED = {}            # (user_id, chat_id) -> expiry timestamp
_FJ_WARNED = {}            # chat_id -> last time a "cannot check" warning was printed

def fj_cfg():
    if _FJ_CFG["v"] is None:
        raw = load_data(SITE_SETTINGS_FILE).get(FJ_KEY) or {}
        items = [i for i in (raw.get("items") or []) if isinstance(i, dict) and i.get("chat_id") is not None]
        _FJ_CFG["v"] = {"enabled": bool(raw.get("enabled", False)), "items": items}
    return _FJ_CFG["v"]

def fj_save(cfg):
    settings = load_data(SITE_SETTINGS_FILE)
    settings[FJ_KEY] = cfg
    save_data(settings, SITE_SETTINGS_FILE)
    _FJ_CFG["v"] = cfg
    _FJ_JOINED.clear()

def fj_active():
    cfg = fj_cfg()
    return bool(cfg["enabled"] and cfg["items"])

def _fj_icon(item):
    return "📢" if item.get("kind") == "channel" else "👥"

def _fj_short(title, n=12):
    title = (title or "").strip() or "CHAT"
    return title if len(title) <= n else title[: n - 1] + "…"

async def _fj_check_one(bot, item, uid, force=False):
    key = (uid, item["chat_id"])
    now = _fj_time.time()
    if not force and _FJ_JOINED.get(key, 0) > now:
        return True
    try:
        cm = await bot.get_chat_member(item["chat_id"], uid)
    except Exception as e:
        # Bot cannot check (not admin any more / chat deleted): never lock users out for an admin-side problem.
        if now - _FJ_WARNED.get(item["chat_id"], 0) > 600:
            _FJ_WARNED[item["chat_id"]] = now
            print(f"[force-join] cannot check chat {item['chat_id']} (is the bot admin there?): {e}")
        return True
    st = cm.status
    if st == "restricted":
        ok = bool(getattr(cm, "is_member", True))
    else:
        ok = st in ("member", "administrator", "creator", "owner")
    if ok:
        if len(_FJ_JOINED) > 20000:
            for k in [k for k, v in _FJ_JOINED.items() if v <= now]:
                _FJ_JOINED.pop(k, None)
        _FJ_JOINED[key] = now + FJ_CACHE_TTL
    return ok

async def fj_statuses(bot, uid, force=False):
    """[(item, joined_bool), ...] for every required chat."""
    items = fj_cfg()["items"]
    if not items:
        return []
    res = await asyncio.gather(*[_fj_check_one(bot, it, uid, force) for it in items], return_exceptions=True)
    return [(it, True if isinstance(r, Exception) else bool(r)) for it, r in zip(items, res)]

def fj_card_text(statuses):
    total = len(statuses)
    done = sum(1 for _, ok in statuses if ok)
    bar = "▰" * done + "▱" * (total - done)
    lines = []
    for it, ok in statuses:
        lines.append(
            f"{_fj_icon(it)} <b>{html.escape(it.get('title') or 'CHAT')}</b>\n"
            f"      ╰ {'✅ JOINED' if ok else '⏳ NOT JOINED'}"
        )
    return (
        "<b>◤━━━━━━━━━━━━━━━━◥</b>\n"
        "<b>   🔐 ACCESS LOCKED</b>\n"
        "<b>◣━━━━━━━━━━━━━━━━◢</b>\n\n"
        "<blockquote>Join everything below to unlock the bot. 🚀</blockquote>\n\n"
        f"<b>{bar}  {done}/{total}</b>\n\n"
        + "\n".join(lines) + "\n\n"
        "<i>Tap the buttons, then press ✅ VERIFY 👇</i>"
    )

FJ_UNLOCKED_TEXT = (
    "<b>◤━━━━━━━━━━━━━━━━◥</b>\n"
    "<b>   🔓 ACCESS UNLOCKED</b>\n"
    "<b>◣━━━━━━━━━━━━━━━━◢</b>\n\n"
    "<blockquote>🎉 All set! Use the menu below to continue.</blockquote>"
)

def fj_markup(missing, verify_data="fj_vc"):
    """Join buttons side by side (2 per row) + one VERIFY button."""
    rows, row = [], []
    for it in missing:
        url = it.get("link")
        if not url:
            continue
        row.append(InlineKeyboardButton(f"{_fj_icon(it)} JOIN {_fj_short(it.get('title'))}", url=url, style="primary"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([InlineKeyboardButton("✅ VERIFY", callback_data=verify_data, style="success")])
    return InlineKeyboardMarkup(rows)

async def fj_send_card(bot, chat_id, statuses):
    missing = [it for it, ok in statuses if not ok]
    await bot.send_message(chat_id, fj_card_text(statuses), parse_mode="HTML", reply_markup=fj_markup(missing, "fj_vc"))

# ---------- global gate: runs before every other handler ----------
async def fj_gate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not fj_active():
        return
    user, chat = update.effective_user, update.effective_chat
    if not user or not chat or chat.type != "private" or is_admin(user.id):
        return
    q = update.callback_query
    if q is not None:
        if (q.data or "").startswith("fj"):
            return
    elif update.message is not None:
        if (update.message.text or "").startswith("/start"):
            return          # /start shows the normal welcome + menu itself
    else:
        return
    statuses = await fj_statuses(context.bot, user.id)
    if all(ok for _, ok in statuses):
        try:
            await ref_try_count(context.bot, user.id, joined=True)
        except Exception as e:
            print(f"Referral count error: {e}")
        return
    if q is not None:
        try:
            await q.answer("🔐 JOIN REQUIRED CHATS FIRST", show_alert=False)
        except Exception:
            pass
    await fj_send_card(context.bot, chat.id, statuses)
    raise ApplicationHandlerStop

# ---------- private-chat-only gate ----------
# The bot is made ADMIN of force-join channels/groups. Telegram then also delivers the messages of
# those chats (channel Direct Messages, group chat, ...) to the bot, and the menu auto-reply fired
# there. The bot is for private chats only, so everything from any other chat type is dropped silently.
async def private_only_gate(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat = update.effective_chat
    if chat is not None and chat.type != "private":
        raise ApplicationHandlerStop

async def _fj_block_start(update, context, uid):
    """Used by /start deep-links (auto number). True = user is locked out and the card was sent."""
    if not fj_active() or is_admin(uid):
        return False
    statuses = await fj_statuses(context.bot, uid)
    if all(ok for _, ok in statuses):
        return False
    await fj_send_card(context.bot, update.effective_chat.id, statuses)
    return True

async def fj_welcome_markup(bot, uid):
    """Inline join buttons for the /start welcome message (None when nothing to join)."""
    if not fj_active() or is_admin(uid):
        return None
    try:
        statuses = await fj_statuses(bot, uid)
    except Exception:
        return None
    missing = [it for it, ok in statuses if not ok]
    return fj_markup(missing, "fj_vw") if missing else None

# ---------- admin side ----------
_FJ_PUBLIC_PAT = r'^(?:https?://)?(?:www\.)?(?:t|telegram)\.me/(?:s/)?([A-Za-z][A-Za-z0-9_]{3,31})/?(?:\?.*)?$'
_FJ_PRIVATE_PAT = r'^(?:https?://)?(?:www\.)?(?:t|telegram)\.me/(?:\+|joinchat/)([A-Za-z0-9_\-]{8,})/?$'

def _fj_parse_link(text):
    t = (text or "").strip()
    m = re.match(_FJ_PRIVATE_PAT, t, re.I)
    if m:
        return ("private", "https://t.me/+" + m.group(1))
    m = re.match(_FJ_PUBLIC_PAT, t, re.I)
    if m and m.group(1).lower() not in ("joinchat", "addlist", "share"):
        return ("public", m.group(1))
    m = re.match(r'^@([A-Za-z][A-Za-z0-9_]{3,31})$', t)
    if m:
        return ("public", m.group(1))
    return None

def _fj_parse_chat_id(text):
    t = (text or "").strip()
    if re.fullmatch(r'-100\d{6,}', t):
        return int(t)
    if re.fullmatch(r'\d{7,}', t):
        return int("-100" + t)
    if re.fullmatch(r'-\d{5,}', t):
        return int(t)
    return None

def _fj_forwarded_chat(msg):
    try:
        fo = getattr(msg, "forward_origin", None)
        c = None
        if fo is not None:
            c = getattr(fo, "chat", None) or getattr(fo, "sender_chat", None)
        if c is None:
            c = getattr(msg, "forward_from_chat", None)
        return c
    except Exception:
        return None

async def _fj_bot_is_admin(bot, item):
    try:
        me = await bot.get_chat_member(item["chat_id"], bot.id)
        return me.status in ("administrator", "creator")
    except Exception:
        return False

async def fj_admin_view(bot):
    cfg = fj_cfg()
    items, on = cfg["items"], cfg["enabled"]
    oks = await asyncio.gather(*[_fj_bot_is_admin(bot, it) for it in items]) if items else []
    lines = []
    for n, (it, ok) in enumerate(zip(items, oks), 1):
        lines.append(
            f"{n}. {_fj_icon(it)} <b>{html.escape(it.get('title') or '?')}</b>\n"
            f"      ╰ {'🌐 PUBLIC' if it.get('access') == 'public' else '🔐 PRIVATE'} · "
            f"{'✅ BOT ADMIN' if ok else '⚠️ BOT NOT ADMIN'}"
        )
    body = "\n".join(lines) if lines else "NOTHING ADDED YET — TAP ➕ ADD BELOW"
    text = (
        "🔐 <b>FORCE JOIN</b>\n\n"
        f"<blockquote>STATUS: {'✅ ON' if on else '❌ OFF'}\n"
        "Users must join every chat below before they can use the bot. Admins are never blocked.</blockquote>\n\n"
        f"<b>REQUIRED CHATS ({len(items)}/{FJ_MAX_ITEMS})</b>\n<blockquote>{body}</blockquote>"
    )
    rows = [
        [InlineKeyboardButton(f"{'✅' if on else '❌'} FORCE JOIN: {'ON' if on else 'OFF'}", callback_data="fjadm_tog", style=("success" if on else "danger"))],
        [InlineKeyboardButton("➕ ADD CHANNEL / GROUP", callback_data="fjadm_add", style="primary")],
    ]
    row = []
    for it in items:
        row.append(InlineKeyboardButton(f"🗑 {_fj_short(it.get('title'))}", callback_data=f"fjadm_del_{it['chat_id']}", style="danger"))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([
        InlineKeyboardButton("🔄 REFRESH", callback_data="fjadm_menu", style="primary"),
        InlineKeyboardButton("🔙 CLOSE", callback_data="close_admin_menu", style="danger"),
    ])
    return text, InlineKeyboardMarkup(rows)

async def show_fj_menu(update, context):
    text, markup = await fj_admin_view(context.bot)
    await update.message.reply_text(text, parse_mode="HTML", reply_markup=markup)

async def _fj_edit(q, text, markup=None):
    try:
        await q.message.edit_text(text, parse_mode="HTML", reply_markup=markup)
    except Exception:
        pass

async def fj_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    uid = q.from_user.id
    data = q.data or ""

    # ---- user: VERIFY ----
    if data in ("fj_vc", "fj_vw"):
        statuses = await fj_statuses(context.bot, uid, force=True)
        missing = [it for it, ok in statuses if not ok]
        if not missing:
            try:
                await ref_try_count(context.bot, uid, joined=True)
            except Exception as e:
                print(f"Referral count error: {e}")
            await q.answer("✅ VERIFIED — ALL FEATURES UNLOCKED", show_alert=True)
            if data == "fj_vc":
                await _fj_edit(q, FJ_UNLOCKED_TEXT)
            else:
                try:
                    await q.message.edit_reply_markup(reply_markup=None)
                except Exception:
                    pass
        else:
            await q.answer(f"❌ STILL {len(missing)} TO JOIN — JOIN THEN TAP VERIFY", show_alert=True)
            if data == "fj_vc":
                await _fj_edit(q, fj_card_text(statuses), fj_markup(missing, "fj_vc"))
        return

    # ---- admin only below ----
    if not is_admin(uid):
        await q.answer()
        return
    await q.answer()
    cfg = fj_cfg()

    if data == "fjadm_menu":
        text, markup = await fj_admin_view(context.bot)
        await _fj_edit(q, text, markup)
        return

    if data == "fjadm_tog":
        if not cfg["enabled"] and not cfg["items"]:
            await q.answer("⚠️ ADD AT LEAST ONE CHANNEL / GROUP FIRST", show_alert=True)
            return
        fj_save({"enabled": not cfg["enabled"], "items": list(cfg["items"])})
        text, markup = await fj_admin_view(context.bot)
        await _fj_edit(q, text, markup)
        return

    if data.startswith("fjadm_del_"):
        cid = data[len("fjadm_del_"):]
        items = [i for i in cfg["items"] if str(i["chat_id"]) != cid]
        fj_save({"enabled": cfg["enabled"] and bool(items), "items": items})
        text, markup = await fj_admin_view(context.bot)
        await _fj_edit(q, text, markup)
        return

    if data == "fjadm_add":
        if len(cfg["items"]) >= FJ_MAX_ITEMS:
            await q.answer(f"⚠️ MAX {FJ_MAX_ITEMS} CHATS", show_alert=True)
            return
        await _fj_edit(q, "➕ <b>ADD TO FORCE JOIN</b>\n\n<blockquote>What do you want to add?</blockquote>", InlineKeyboardMarkup([
            [InlineKeyboardButton("📢 CHANNEL", callback_data="fjadd_t_channel", style="primary"),
             InlineKeyboardButton("👥 GROUP", callback_data="fjadd_t_group", style="primary")],
            [InlineKeyboardButton("🔙 BACK", callback_data="fjadm_menu", style="danger")],
        ]))
        return

    if data.startswith("fjadd_t_"):
        kind = data[len("fjadd_t_"):]
        if kind not in ("channel", "group"):
            return
        await _fj_edit(q, f"{'📢 CHANNEL' if kind == 'channel' else '👥 GROUP'}\n\n<blockquote>Is it public or private?</blockquote>", InlineKeyboardMarkup([
            [InlineKeyboardButton("🌐 PUBLIC", callback_data=f"fjadd_a_{kind}_public", style="success"),
             InlineKeyboardButton("🔐 PRIVATE", callback_data=f"fjadd_a_{kind}_private", style="primary")],
            [InlineKeyboardButton("🔙 BACK", callback_data="fjadm_add", style="danger")],
        ]))
        return

    if data.startswith("fjadd_a_"):
        parts = data.split("_")
        if len(parts) != 4 or parts[2] not in ("channel", "group") or parts[3] not in ("public", "private"):
            return
        kind, access = parts[2], parts[3]
        context.user_data["fj_add"] = {"kind": kind, "access": access, "step": "link"}
        label = f"{'PUBLIC' if access == 'public' else 'PRIVATE'} {kind.upper()}"
        await _fj_edit(q, f"✍️ <b>{label}</b>\n\n<blockquote>Waiting for the link below…</blockquote>")
        if access == "public":
            prompt = (f"{'🌐'} <b>{label}</b>\n\n"
                      "<blockquote>Send the link or @username, e.g.\n<code>https://t.me/MiahSMS</code>\n<code>@MiahSMS</code></blockquote>\n\n"
                      f"⚠️ Make the bot an <b>ADMIN</b> of this {kind} first.")
        else:
            prompt = (f"🔐 <b>{label}</b>\n\n"
                      "<blockquote>Send the <b>INVITE LINK</b>, e.g.\n<code>https://t.me/+AbCdEf123456</code>\n"
                      "Next I will ask for the chat ID.</blockquote>\n\n"
                      f"⚠️ Make the bot an <b>ADMIN</b> of this {kind} first.")
        await context.bot.send_message(uid, prompt, parse_mode="HTML", reply_markup=cancel_keyboard())
        return

async def _fj_finish_add(update, context, chat, link, access, wanted_kind):
    """Validate the chat + bot admin rights, then save. Returns True when the flow is finished."""
    bot = context.bot
    if chat.type == "private":
        await update.message.reply_text("❌ THAT IS A USER / BOT, NOT A CHANNEL OR GROUP. SEND AGAIN:", reply_markup=cancel_keyboard())
        return False
    kind = "channel" if chat.type == "channel" else "group"
    title = chat.title or chat.username or str(chat.id)
    try:
        me = await bot.get_chat_member(chat.id, bot.id)
        is_adm = me.status in ("administrator", "creator")
    except Exception:
        is_adm = False
    if not is_adm:
        await update.message.reply_text(
            f"⚠️ <b>BOT IS NOT ADMIN</b> in <b>{html.escape(title)}</b>.\n\n"
            "<blockquote>Add the bot as ADMIN there, then send the link / ID again.</blockquote>",
            parse_mode="HTML", reply_markup=cancel_keyboard())
        return False
    cfg = fj_cfg()
    items = list(cfg["items"])
    if any(str(i["chat_id"]) == str(chat.id) for i in items):
        context.user_data["fj_add"] = None
        await update.message.reply_text("ℹ️ ALREADY ADDED.", reply_markup=system_config_keyboard())
        await show_fj_menu(update, context)
        return True
    first = not items
    items.append({"chat_id": chat.id, "kind": kind, "access": access, "title": title, "link": link})
    fj_save({"enabled": True if first else cfg["enabled"], "items": items})
    context.user_data["fj_add"] = None
    note = f"\n(detected as {kind.upper()})" if kind != wanted_kind else ""
    extra = "\n🔐 FORCE JOIN turned ON." if first else ""
    await update.message.reply_text(
        f"✅ <b>ADDED:</b> {_fj_icon({'kind': kind})} {html.escape(title)}{note}{extra}",
        parse_mode="HTML", reply_markup=system_config_keyboard())
    await show_fj_menu(update, context)
    return True

async def process_fj_add(update, context):
    st = context.user_data.get("fj_add") or {}
    text = (update.message.text or "").strip()
    if text == "❌ CANCEL":
        context.user_data["fj_add"] = None
        await update.message.reply_text("❌ CANCELLED", reply_markup=system_config_keyboard())
        return
    bot = context.bot
    wanted_kind = st.get("kind", "channel")

    if st.get("step") == "link":
        parsed = _fj_parse_link(text)
        if not parsed:
            await update.message.reply_text(
                "❌ INVALID LINK. SEND LIKE:\n<code>https://t.me/MiahSMS</code>  or  <code>https://t.me/+AbCdEf123456</code>",
                parse_mode="HTML", reply_markup=cancel_keyboard())
            return
        ltype, val = parsed
        if ltype == "public":
            try:
                chat = await bot.get_chat("@" + val)
            except Exception:
                await update.message.reply_text(f"❌ CANNOT FIND @{val}. CHECK THE LINK AND SEND AGAIN:", reply_markup=cancel_keyboard())
                return
            await _fj_finish_add(update, context, chat, "https://t.me/" + val, "public", wanted_kind)
            return
        # invite link => private: the chat ID is needed (asked automatically)
        context.user_data["fj_add"] = {"kind": wanted_kind, "access": "private", "step": "id", "link": val}
        await update.message.reply_text(
            "🔐 <b>PRIVATE — CHAT ID NEEDED</b>\n\n"
            "<blockquote>Send the chat ID (looks like <code>-1001234567890</code>)\n"
            "💡 Easy way: <b>forward any message</b> from that chat here.</blockquote>\n\n"
            "⚠️ The bot must already be <b>ADMIN</b> there.",
            parse_mode="HTML", reply_markup=cancel_keyboard())
        return

    if st.get("step") == "id":
        chat_id = None
        fchat = _fj_forwarded_chat(update.message)
        if fchat is not None:
            chat_id = fchat.id
        else:
            chat_id = _fj_parse_chat_id(text)
        if chat_id is None:
            await update.message.reply_text("❌ INVALID ID. SEND LIKE <code>-1001234567890</code> OR FORWARD A MESSAGE FROM THE CHAT:", parse_mode="HTML", reply_markup=cancel_keyboard())
            return
        try:
            chat = await bot.get_chat(chat_id)
        except Exception:
            await update.message.reply_text(
                "❌ THE BOT CANNOT SEE THAT CHAT.\n\n<blockquote>Add the bot as ADMIN there, then send the ID again.</blockquote>",
                parse_mode="HTML", reply_markup=cancel_keyboard())
            return
        await _fj_finish_add(update, context, chat, st.get("link"), "private", wanted_kind)
        return

    context.user_data["fj_add"] = None

# ==================== END FORCE JOIN SYSTEM ====================

# ==================== MESSAGE HANDLER SECTION ====================

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message:
        return
    uid = update.effective_user.id
    await remember_user_name(update.effective_user)
    # Photos / videos / voice / files are only meaningful here when an admin is sending a broadcast
    if not update.message.text and not (is_admin(uid) and context.user_data.get("broadcast_mode")):
        return
    text = (update.message.text or "").strip()

    # FIX: escape hatch for "BACK TO ADMIN" / "BACK TO MAIN" — must be checked
    # BEFORE any admin mode flags below, otherwise the button text itself gets
    # swallowed as invalid input (e.g. "invalid user id") and the mode flag
    # never gets cleared, permanently locking the admin out of that section.
    if text in ("🔙 BACK TO ADMIN", "🔙 BACK TO MAIN") and is_admin(uid):
        context.user_data["admin_ban_mode"] = False
        context.user_data["admin_unban_mode"] = False
        context.user_data["add_balance_mode"] = False
        context.user_data["remove_balance_mode"] = False
        context.user_data["pending_add_user"] = None
        context.user_data["pending_remove_user"] = None
        context.user_data["otp_rate_mode"] = False
        context.user_data["ref_input"] = None
        context.user_data["fj_add"] = None
        context.user_data["svc_price_sid"] = None
        context.user_data["country_price_name"] = None
        context.user_data["min_withdraw_mode"] = False
        context.user_data["min_withdraw_target"] = None
        context.user_data["mode"] = None
        context.user_data["broadcast_mode"] = False

        if text == "🔙 BACK TO ADMIN":
            context.user_data["user_management_mode"] = None
            context.user_data["system_config_mode"] = None
            context.user_data["admin_mode"] = "main"
            await update.message.reply_text("🔙 Back to admin panel.", reply_markup=admin_main_keyboard())
        else:
            context.user_data["admin_mode"] = None
            await update.message.reply_text("🔙 Back to main menu.", reply_markup=main_keyboard(uid))
        return

    # Withdraw flow
    if context.user_data.get("withdraw_mode") == "select_method":
        await withdraw_method_selected(update, context)
        return
    if context.user_data.get("withdraw_mode") == "amount":
        await withdraw_amount_received(update, context)
        return
    if context.user_data.get("withdraw_mode") == "number":
        await withdraw_number_received(update, context)
        return

    # Admin balance
    if context.user_data.get("add_balance_mode") and is_admin(uid):
        if context.user_data.get("pending_add_user"):
            await process_add_balance_amount(update, context)
        else:
            await process_add_balance_user(update, context)
        return
    if context.user_data.get("remove_balance_mode") and is_admin(uid):
        if context.user_data.get("pending_remove_user"):
            await process_remove_balance_amount(update, context)
        else:
            await process_remove_balance_user(update, context)
        return
    if context.user_data.get("country_price_name") and is_admin(uid):
        await process_country_price_input(update, context)
        return
    if context.user_data.get("svc_price_sid") and is_admin(uid):
        await process_svc_price_input(update, context)
        return
    if context.user_data.get("ref_input") and is_admin(uid):
        await process_ref_input(update, context)
        return
    if context.user_data.get("fj_add") and is_admin(uid):
        await process_fj_add(update, context)
        return
    if context.user_data.get("otp_rate_mode") and is_admin(uid):
        await process_otp_rate_amount(update, context)
        return
    if context.user_data.get("min_withdraw_mode") and is_admin(uid):
        await process_min_withdraw_amount(update, context)
        return

    # Admin ban/unban
    if context.user_data.get("admin_ban_mode") and is_admin(uid):
        await process_ban_user(update, context)
        return
    if context.user_data.get("admin_unban_mode") and is_admin(uid):
        await process_unban_user(update, context)
        return

    # CUSTOM RANGE — user sent a range text
    if context.user_data.get("mode") == "custom_range":
        context.user_data["mode"] = None
        range_text = text.strip().upper()
        if not re.search(r'\d', range_text):
            await update.message.reply_text(
                "❌ <b>INVALID RANGE!</b>\n\n"
                "<blockquote>Correct example: <code>234XXX</code></blockquote>",
                parse_mode="HTML",
                reply_markup=main_keyboard(uid)
            )
            return
        await request_queue.put({
            'type': 'process_numbers',
            'update': update,
            'context': context,
            'range_text': range_text,
            'count': 1
        })
        return

    # Ban check
    if not is_admin(uid) and is_user_banned(uid):
        await update.message.reply_text(tr(uid, "banned"), reply_markup=main_keyboard(uid))
        return

    # Cancel
    if text == "❌ CANCEL":
        context.user_data.clear()
        await update.message.reply_text("❌ CANCELLED", reply_markup=main_keyboard(uid))
        return

    # Main menu buttons
    if is_menu_btn(text, "btn_profile") and is_button_enabled("btn_profile"):
        user_data = get_user(uid)
        stats = get_user_stats(uid)
        user = update.effective_user
        full_name = html.escape(user.full_name)
        username = html.escape(user.username or tr(uid, "no_username"))
        profile_text = (
            f"{tr(uid, 'profile_title')}\n\n"
            f"<blockquote>🏷️ {tr(uid, 'profile_name')}: <b>{full_name}</b></blockquote>\n"
            f"<blockquote>🆔 {tr(uid, 'profile_username')}: @{username}</blockquote>\n"
            f"<blockquote>🗝️ {tr(uid, 'profile_id')}: <code>{uid}</code></blockquote>\n\n"
            f"<blockquote>💵 {tr(uid, 'profile_balance')}: <b>{format_balance(user_data.get('balance', 0))} BDT</b></blockquote>\n\n"
            f"✨ <b>{tr(uid, 'profile_today')}</b>\n"
            f"<blockquote>📱 {tr(uid, 'profile_numbers')}: {stats['today_numbers']}\n🔑 {tr(uid, 'profile_otps')}: {stats['today_otps']}</blockquote>\n\n"
            f"🔥 <b>{tr(uid, 'profile_7d')}</b>\n"
            f"<blockquote>📱 {tr(uid, 'profile_numbers')}: {stats['last7d_numbers']}\n🔑 {tr(uid, 'profile_otps')}: {stats['last7d_otps']}</blockquote>\n\n"
            f"🌐 <b>{tr(uid, 'profile_all')}</b>\n"
            f"<blockquote>📱 {tr(uid, 'profile_numbers')}: {stats['total_numbers']}\n🔑 {tr(uid, 'profile_otps')}: {stats['total_otps']}</blockquote>"
        )
        await update.message.reply_text(
            profile_text, parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton(tr(uid, "btn_language"), callback_data="lang_menu", style="primary")
            ]])
        )
        return

    if is_menu_btn(text, "btn_balance"):
        balance = get_user(uid)['balance']
        await update.message.reply_text(
            f"{tr(uid, 'balance_title')}\n\n"
            f"<blockquote>💵 {tr(uid, 'balance_total')}: <b>{format_balance(balance)} BDT</b></blockquote>",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton(tr(uid, "btn_withdraw"), callback_data="withdraw_start", style="primary")
            ]])
        )
        return

    if is_menu_btn(text, "btn_refer") and is_button_enabled("btn_refer"):
        await refer_command(update, context)
        return

    # SEARCH OTP
    if is_menu_btn(text, "btn_search_otp") and is_button_enabled("btn_search_otp"):
        context.user_data["mode"] = "search_otp"
        await update.message.reply_text(tr(uid, "search_otp_prompt"), parse_mode="Markdown")
        return

    if context.user_data.get("mode") == "search_otp":
        context.user_data["mode"] = None
        await request_queue.put({'type': 'search_otp', 'update': update, 'context': context, 'target_num': normalize_number(text)})
        return

    # GET 2FA
    if is_menu_btn(text, "btn_2fa") and is_button_enabled("btn_2fa"):
        await get_2fa_code(update, context)
        return

    # GET NUMBER
    if is_menu_btn(text, "btn_get_number"):
        await show_app_selection(update, context)
        return

    if context.user_data.get("mode") == "get_2fa":
        await process_2fa_key(update, context)
        return

    # LEADERBOARD
    if is_menu_btn(text, "btn_leaderboard") and is_button_enabled("btn_leaderboard"):
        await leaderboard_command(update, context)
        return

    # TRAFFIC
    if is_menu_btn(text, "btn_traffic") and is_button_enabled("btn_traffic"):
        await traffic_command(update, context)
        return

    # SUPPORT BUTTON HANDLER
    if is_menu_btn(text, "btn_support") and is_button_enabled("btn_support"):
        support_text = tr(uid, "support_text")
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton(tr(uid, "btn_support_inline"), url=SUPPORT_LINK, style="primary")],
            [InlineKeyboardButton(tr(uid, "btn_developer"), url=DEVELOPER_LINK, style="danger")],
            [InlineKeyboardButton(tr(uid, "btn_active_range"), url=RANGE_GROUP_LINK, style="success")]
        ])
        await update.message.reply_text(support_text, reply_markup=keyboard, parse_mode="Markdown")
        return

    # ================= API PANEL ADD MODE =================

    if is_admin(uid) and context.user_data.get("api_panel_mode") == "add":
        step = context.user_data.get("api_panel_add_step")

        if step == "name":
            context.user_data["api_panel_add_name"] = text
            context.user_data["api_panel_add_step"] = "type"
            await update.message.reply_text(
                "🔹 Enter Provider Type:\n\nExample: voltx"
            )
            return

        elif step == "type":
            context.user_data["api_panel_add_type"] = text.lower()
            context.user_data["api_panel_add_step"] = "url"
            await update.message.reply_text("🔗 Enter API Base URL:")
            return

        elif step == "url":
            context.user_data["api_panel_add_url"] = text.rstrip("/")
            context.user_data["api_panel_add_step"] = "key"
            await update.message.reply_text("🔑 Enter API Key:")
            return

        elif step == "key":
            name = context.user_data.get("api_panel_add_name")
            provider_type = context.user_data.get("api_panel_add_type")
            base_url = context.user_data.get("api_panel_add_url")

            try:
                provider_id = str(int(datetime.now().timestamp() * 1000))

                add_api_panel(
                    provider_id,
                    name,
                    provider_type,
                    base_url,
                    text
                )

                await update.message.reply_text(
                    "✅ API Panel Saved Successfully!",
                    reply_markup=api_panel_keyboard()
                )

            except Exception:
                await update.message.reply_text(
                    "❌ Failed to save API Panel.",
                    reply_markup=api_panel_keyboard()
                )

            context.user_data["api_panel_mode"] = "main"
            context.user_data["api_panel_add_step"] = None
            context.user_data["api_panel_add_name"] = None
            context.user_data["api_panel_add_type"] = None
            context.user_data["api_panel_add_url"] = None
            return
    # ================= API PANEL ADD MODE =================

    if is_admin(uid) and context.user_data.get("api_panel_mode") == "add":
        step = context.user_data.get("api_panel_add_step")

        if step == "name":
            context.user_data["api_panel_add_name"] = text
            context.user_data["api_panel_add_step"] = "type"
            await update.message.reply_text(
                "🔹 Enter Provider Type:\n\nExample: voltx"
            )
            return

        elif step == "type":
            context.user_data["api_panel_add_type"] = text.lower()
            context.user_data["api_panel_add_step"] = "url"
            await update.message.reply_text("🔗 Enter API Base URL:")
            return

        elif step == "url":
            context.user_data["api_panel_add_url"] = text.rstrip("/")
            context.user_data["api_panel_add_step"] = "key"
            await update.message.reply_text("🔑 Enter API Key:")
            return

        elif step == "key":
            name = context.user_data.get("api_panel_add_name")
            provider_type = context.user_data.get("api_panel_add_type")
            base_url = context.user_data.get("api_panel_add_url")

            try:
                provider_id = str(int(datetime.now().timestamp() * 1000))
                add_api_panel(
                    provider_id,
                    name,
                    provider_type,
                    base_url,
                    text
                )
                await update.message.reply_text(
                    "✅ API Panel Saved Successfully!",
                    reply_markup=api_panel_keyboard()
                )
            except Exception:
                await update.message.reply_text(
                    "❌ Failed to save API Panel.",
                    reply_markup=api_panel_keyboard()
                )

            context.user_data["api_panel_mode"] = "main"
            context.user_data["api_panel_add_step"] = None
            context.user_data["api_panel_add_name"] = None
            context.user_data["api_panel_add_type"] = None
            context.user_data["api_panel_add_url"] = None
            return
    # Admin panel
    if is_menu_btn(text, "btn_admin_panel") and is_admin(uid):
        context.user_data["admin_mode"] = "main"
        await update.message.reply_text(
            "⌬━━━━━━━━━━━━━━━━━━━━⌬\n   WELCOME ADMIN PANEL\n⌬━━━━━━━━━━━━━━━━━━━━⌬",
            reply_markup=admin_main_keyboard()
        )
        return

    if text == "🔙 BACK TO MAIN" and context.user_data.get("admin_mode"):
        context.user_data["admin_mode"] = None
        await update.message.reply_text("🔙 Back to main menu.", reply_markup=main_keyboard(uid))
        return

    if text == "🔙 BACK TO ADMIN":
        context.user_data["api_panel_mode"] = None
        context.user_data["api_panel_add_step"] = None
        context.user_data["user_management_mode"] = None
        context.user_data["system_config_mode"] = None
        context.user_data["admin_mode"] = "main"
        await update.message.reply_text("🔙 Back to admin panel.", reply_markup=admin_main_keyboard())
        return

    if text == "👥 USER MANAGEMENT" and context.user_data.get("admin_mode") == "main" and is_admin(uid):
        context.user_data["user_management_mode"] = "main"
        await update.message.reply_text("👥 User Management:", reply_markup=user_management_keyboard())
        return

    if text == "⚙️ SYSTEM CONFIGURATION" and context.user_data.get("admin_mode") == "main" and is_admin(uid):
        context.user_data["system_config_mode"] = "main"
        await update.message.reply_text("⚙️ System Configuration:", reply_markup=system_config_keyboard())
        return 
    # MANAGE API PANELS
    if text == "📡 MANAGE API PANELS" and context.user_data.get("admin_mode") == "main" and is_admin(uid):
        context.user_data["api_panel_mode"] = "main"
        await update.message.reply_text(
            "📡 API PANEL MANAGER\n\nSelect an option:",
            reply_markup=api_panel_keyboard()
        )
        return
    # API PANEL MENU ACTIONS
    if context.user_data.get("api_panel_mode") == "main" and is_admin(uid):

        if text == "➕ ADD API PANEL":
            context.user_data["api_panel_mode"] = "add"
            context.user_data["api_panel_add_step"] = "name"
            await update.message.reply_text("➕ Enter API Panel Name:")
            return

        if text == "📋 ALL API PANELS":
            panels = get_api_panels()

            if not panels:
                await update.message.reply_text(
                    "📋 No API Panels Added Yet.",
                    reply_markup=api_panel_keyboard()
                )
                return

            msg = "📋 ALL API PANELS\n\n"

            for p in panels:
                status = "🟢 ON" if p["enabled"] else "🔴 OFF"
                msg += (
                    f"Name: {p['name']}\n"
                    f"ID: {p['provider_id']}\n"
                    f"Status: {status}\n\n"
                )

            await update.message.reply_text(
                msg,
                reply_markup=api_panel_keyboard()
            )
            return

        if text == "✏️ EDIT API PANEL":
            await update.message.reply_text(
                "✏️ EDIT API PANEL\n\nComing Next.",
                reply_markup=api_panel_keyboard()
            )
            return

        if text == "🔄 ENABLE / DISABLE PANEL":
            await update.message.reply_text(
                "🔄 ENABLE / DISABLE PANEL\n\nComing Next.",
                reply_markup=api_panel_keyboard()
            )
            return

        if text == "🗑 DELETE API PANEL":
            await update.message.reply_text(
                "🗑 DELETE API PANEL\n\nComing Next.",
                reply_markup=api_panel_keyboard()
            )
            return

        if text == "🔙 BACK TO ADMIN":
            context.user_data["api_panel_mode"] = None
            await update.message.reply_text(
                "👑 Admin Menu:",
                reply_markup=admin_main_keyboard()
            )
            return

    if text == "💳 PAYMENT SETUP" and context.user_data.get("admin_mode") == "main" and is_admin(uid):
        await show_payment_management_menu(update, context)
        return

    if text == "📈 TODAY ALL STATUS" and context.user_data.get("system_config_mode") == "main" and is_admin(uid):
        t_n, t_o, s_n, s_o, tot_n, tot_o = get_global_system_stats()
        msg = (
            f"📊 <b>SYSTEM STATUS</b>\n━━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"✨ <b>TODAY</b>\n📱 NUMBERS: {t_n}\n🔑 OTPS: {t_o}\n\n"
            f"🔥 <b>LAST 7 DAYS</b>\n📱 NUMBERS: {s_n}\n🔑 OTPS: {s_o}\n\n"
            f"🌐 <b>ALL TIME</b>\n📱 NUMBERS: {tot_n}\n🔑 OTPS: {tot_o}"
        )
        await update.message.reply_text(msg, parse_mode="HTML")
        return

    if text == "👤 USER STATUS CHECK" and is_admin(uid):
        context.user_data["mode"] = "input_user_id"
        await update.message.reply_text("🔍 ENTER TELEGRAM ID:", reply_markup=cancel_keyboard())
        return

    if context.user_data.get("mode") == "input_user_id" and is_admin(uid):
        target_uid = text.strip()
        if not target_uid.isdigit():
            await update.message.reply_text("❌ INVALID ID!")
            return
        context.user_data["mode"] = None
        stats = get_user_stats(target_uid)
        msg = (
            f"👤 <b>USER STATUS</b> — <code>{target_uid}</code>\n━━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"✨ TODAY: 📱 {stats['today_numbers']} | 🔑 {stats['today_otps']}\n"
            f"🔥 7 DAYS: 📱 {stats['last7d_numbers']} | 🔑 {stats['last7d_otps']}\n"
            f"🌐 ALL TIME: 📱 {stats['total_numbers']} | 🔑 {stats['total_otps']}"
        )
        await update.message.reply_text(
            msg, parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("📂 CHECK ALL DATA", callback_data=f"full_logs_{target_uid}", style="primary")
            ]])
        )
        return

    if text == "🆔 ALL USER ID" and context.user_data.get("user_management_mode") == "main" and is_admin(uid):
        users = get_all_users()
        if users:
            content = "\n".join(f"{i}. {u}" for i, u in enumerate(users, 1))
            f = io.BytesIO(content.encode()); f.name = f"ALL_USERS_{len(users)}.txt"
            await update.message.reply_document(document=f, caption=f"👥 Total Users: {len(users)}", reply_markup=user_management_keyboard())
        else:
            await update.message.reply_text("No users found.", reply_markup=user_management_keyboard())
        return

    if text == "💰 ALL USER BALANCE" and context.user_data.get("user_management_mode") == "main" and is_admin(uid):
        user_db = load_data(USER_DATA_FILE)
        if user_db:
            total_bal = sum(v.get("balance", 0) for v in user_db.values())
            lines = [f"{i}. {uid_}: {v.get('balance', 0):.2f} BDT" for i, (uid_, v) in enumerate(user_db.items(), 1)]
            content = f"💰 TOTAL BALANCE: {total_bal:.2f} BDT\n\n" + "\n".join(lines)
            f = io.BytesIO(content.encode()); f.name = f"BALANCES_{total_bal:.0f}.txt"
            await update.message.reply_document(document=f, caption=f"💵 Total Balance: {total_bal:.2f} BDT", reply_markup=user_management_keyboard())
        else:
            await update.message.reply_text("No data.", reply_markup=user_management_keyboard())
        return

    if text == "📜 BAN USER LIST" and is_admin(uid):
        await show_banned_users_list(update, context)
        return

    if text == "⛔ BAN USER" and context.user_data.get("system_config_mode") == "main" and is_admin(uid):
        await admin_ban_user_start(update, context)
        return

    if text == "🔓 UNBAN USER" and context.user_data.get("system_config_mode") == "main" and is_admin(uid):
        await admin_unban_user_start(update, context)
        return

    if text == "➕ ADD BALANCE" and context.user_data.get("system_config_mode") == "main" and is_admin(uid):
        await admin_add_balance_start(update, context)
        return

    if text == "➖ REMOVE BALANCE" and context.user_data.get("system_config_mode") == "main" and is_admin(uid):
        await admin_remove_balance_start(update, context)
        return

    if text == "💱 OTP RATE" and context.user_data.get("system_config_mode") == "main" and is_admin(uid):
        await admin_otp_rate_start(update, context)
        return

    if text == "📡 MANAGE SERVICES" and context.user_data.get("system_config_mode") == "main" and is_admin(uid):
        await show_manage_services_menu(update, context)
        return

    if text == "🔘 MANAGE BUTTONS" and context.user_data.get("system_config_mode") == "main" and is_admin(uid):
        await show_manage_buttons_menu(update, context)
        return

    if text == "🎁 REFER CONTROL" and context.user_data.get("system_config_mode") == "main" and is_admin(uid):
        await show_refer_control_menu(update, context)
        return

    if text == "🔐 FORCE JOIN" and context.user_data.get("system_config_mode") == "main" and is_admin(uid):
        await show_fj_menu(update, context)
        return

    if text == "🔢 NUMBER MANAGE" and context.user_data.get("system_config_mode") == "main" and is_admin(uid):
        await show_number_manage_menu(update, context)
        return

    # ==================== FIXED BROADCAST (TEXT, PHOTO, VIDEO, FILE, ETC.) ====================
    if text == "📢 BROADCAST" and is_admin(uid):
        context.user_data["broadcast_mode"] = True
        await update.message.reply_text(
            "📢 <b>ADMIN BROADCAST SYSTEM (PRO)</b>\n\n"
            "💬 Whatever you send now (Text, Photo, Video, Document, Voice, Audio, Animation, Sticker) will go out to all users with a professional header.\n\n"
            "✨ If it contains a range (e.g. 237XXX), it will automatically become click-to-copy.", 
            parse_mode="HTML", 
            reply_markup=cancel_keyboard()
        )
        return

    if context.user_data.get("broadcast_mode") and is_admin(uid):
        context.user_data["broadcast_mode"] = False
        
        user_db = load_data(USER_DATA_FILE)
        all_uids = list(user_db.keys())
        
        if not all_uids:
            await update.message.reply_text("❌ No users found to send to!")
            return

        success_ids, fail_ids = [], []
        status_msg = await update.message.reply_text(f"🚀 <b>Broadcast started...</b>\n🎯 Target: {len(all_uids)} users.", parse_mode="HTML")

        def format_broadcast_caption(caption_text):
            if not caption_text:
                return "<blockquote>📢 <b>ADMIN NOTICE :</b></blockquote>"
            formatted = re.sub(r'(\d{3,}[xX]{3,})', r'<code>\1</code>', str(caption_text))
            return f"<blockquote>📢 <b>ADMIN NOTICE :</b></blockquote>\n\n{formatted}"

        for user_id_str in all_uids:
            try:
                target_id = int(user_id_str)
                
                # Text message
                if update.message.text:
                    await context.bot.send_message(
                        chat_id=target_id, 
                        text=format_broadcast_caption(update.message.text), 
                        parse_mode="HTML"
                    )
                # Photo
                elif update.message.photo:
                    caption = format_broadcast_caption(update.message.caption) if update.message.caption else None
                    await context.bot.send_photo(
                        chat_id=target_id,
                        photo=update.message.photo[-1].file_id,
                        caption=caption,
                        parse_mode="HTML" if caption else None
                    )
                # Video
                elif update.message.video:
                    caption = format_broadcast_caption(update.message.caption) if update.message.caption else None
                    await context.bot.send_video(
                        chat_id=target_id,
                        video=update.message.video.file_id,
                        caption=caption,
                        parse_mode="HTML" if caption else None
                    )
                # Document (any file)
                elif update.message.document and not update.message.animation:
                    caption = format_broadcast_caption(update.message.caption) if update.message.caption else None
                    await context.bot.send_document(
                        chat_id=target_id,
                        document=update.message.document.file_id,
                        caption=caption,
                        parse_mode="HTML" if caption else None
                    )
                # Audio
                elif update.message.audio:
                    caption = format_broadcast_caption(update.message.caption) if update.message.caption else None
                    await context.bot.send_audio(
                        chat_id=target_id,
                        audio=update.message.audio.file_id,
                        caption=caption,
                        parse_mode="HTML" if caption else None
                    )
                # Voice
                elif update.message.voice:
                    caption = format_broadcast_caption(update.message.caption) if update.message.caption else None
                    await context.bot.send_voice(
                        chat_id=target_id,
                        voice=update.message.voice.file_id,
                        caption=caption,
                        parse_mode="HTML" if caption else None
                    )
                # Animation (GIF)
                elif update.message.animation:
                    caption = format_broadcast_caption(update.message.caption) if update.message.caption else None
                    await context.bot.send_animation(
                        chat_id=target_id,
                        animation=update.message.animation.file_id,
                        caption=caption,
                        parse_mode="HTML" if caption else None
                    )
                # Sticker
                elif update.message.sticker:
                    await context.bot.send_sticker(
                        chat_id=target_id,
                        sticker=update.message.sticker.file_id
                    )
                # Everything else (forward/copy)
                else:
                    try:
                        await context.bot.copy_message(
                            chat_id=target_id,
                            from_chat_id=update.message.chat_id,
                            message_id=update.message.message_id
                        )
                    except:
                        await context.bot.send_message(
                            chat_id=target_id,
                            text="📢 <b>ADMIN NOTICE :</b>\n\nYou have a new message, but it could not be displayed.",
                            parse_mode="HTML"
                        )
                success_ids.append(user_id_str)
            except Exception as e:
                print(f"Broadcast fail to {user_id_str}: {e}")
                fail_ids.append(user_id_str)
            
            await asyncio.sleep(0.05)

        report_text = (
            f"✅ <b>ADMIN NOTICE COMPLETE !</b>\n\n"
            f"📊 <b>BROADCAST REPORT:</b>\n\n"
            f"<blockquote>✅ SUCCESSFULLY SENT: {len(success_ids)} USERS !</blockquote>\n"
            f"<blockquote>❌ FAILED TO SEND: {len(fail_ids)} USERS !</blockquote>"
        )
        
        await status_msg.delete()
        await context.bot.send_message(chat_id=uid, text=report_text, parse_mode="HTML", reply_markup=main_keyboard(uid))

        random_suffix = ''.join(random.choices(string.ascii_uppercase + string.digits, k=5))
        if success_ids:
            s_file = io.BytesIO(("\n".join(success_ids)).encode()); s_file.name = f"SUCCESS_{random_suffix}.txt"
            await context.bot.send_document(chat_id=uid, document=s_file, caption="✅ Success User List")
        if fail_ids:
            f_file = io.BytesIO(("\n".join(fail_ids)).encode()); f_file.name = f"FAILED_{random_suffix}.txt"
            await context.bot.send_document(chat_id=uid, document=f_file, caption="❌ Failed User List")
        
        return

    await update.message.reply_text(tr(uid, "menu_prompt"), parse_mode="Markdown", reply_markup=main_keyboard(uid))

# ==================== COMMAND HANDLERS SECTION ====================

async def get1number_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if is_user_banned(uid):
        await update.message.reply_text(tr(uid, "banned"), reply_markup=main_keyboard(uid))
        return
    await show_app_selection(update, context)

async def searchotp_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if is_user_banned(uid):
        await update.message.reply_text(tr(uid, "banned"), reply_markup=main_keyboard(uid))
        return
    context.user_data["mode"] = "search_otp"
    await update.message.reply_text("🔍 **ENTER THE NUMBER TO SEARCH OTP:**", parse_mode="Markdown")

async def balance_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if is_user_banned(uid):
        await update.message.reply_text(tr(uid, "banned"), reply_markup=main_keyboard(uid))
        return
    balance = get_user(uid)['balance']
    await update.message.reply_text(f"💰 BALANCE: `{format_balance(balance)} BDT`", parse_mode="Markdown", reply_markup=main_keyboard(uid))

async def profile_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if is_user_banned(uid):
        await update.message.reply_text(tr(uid, "banned"), reply_markup=main_keyboard(uid))
        return
    user_data = get_user(uid)
    stats = get_user_stats(uid)
    user = update.effective_user
    username = user.username or tr(uid, "no_username")
    profile_text = (
        f"{tr(uid, 'profile_title')}\n━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🏷️ {tr(uid, 'profile_name')}: `{user.full_name}`\n"
        f"🆔 {tr(uid, 'profile_username')}: @{username}\n"
        f"🗝️ {tr(uid, 'profile_id')}: `{uid}`\n\n"
        f"💵 {tr(uid, 'profile_balance')}: {format_balance(user_data.get('balance', 0))} BDT\n\n"
        f"✨ {tr(uid, 'profile_today')}: 📱 {stats['today_numbers']} | 🔑 {stats['today_otps']}\n"
        f"🔥 {tr(uid, 'profile_7d')}: 📱 {stats['last7d_numbers']} | 🔑 {stats['last7d_otps']}\n"
        f"🌐 {tr(uid, 'profile_all')}: 📱 {stats['total_numbers']} | 🔑 {stats['total_otps']}"
    )
    await update.message.reply_text(
        profile_text, parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton(tr(uid, "btn_language"), callback_data="lang_menu", style="primary")
        ]])
    )

async def refer_command_slash(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if is_user_banned(uid):
        await update.message.reply_text(tr(uid, "banned"), reply_markup=main_keyboard(uid))
        return
    if not is_button_enabled("btn_refer"):
        await update.message.reply_text(tr(uid, "menu_prompt"), parse_mode="Markdown", reply_markup=main_keyboard(uid))
        return
    await refer_command(update, context)

async def leaderboard_command_slash(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if is_user_banned(uid):
        await update.message.reply_text(tr(uid, "banned"), reply_markup=main_keyboard(uid))
        return
    await leaderboard_command(update, context)

# ==================== START & CALLBACK SECTION ====================

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    uid_str = str(uid)

    async with balance_lock:
        existing_data = load_data(USER_DATA_FILE)
        is_new_user = uid_str not in existing_data
        if is_new_user:
            existing_data[uid_str] = {"user_id": uid_str, "balance": 0.0, "total_numbers": 0, "referral_count": 0}
            save_data(existing_data)
    await remember_user_name(update.effective_user)

    args = context.args
    if args:
        param = args[0]
        if is_referral_request(param):
            print(f"[referral] user={uid} param={param} new_user={is_new_user} referrer_found={param in existing_data}")
        if is_range_request(param):
            if await _fj_block_start(update, context, uid):
                return
            await request_queue.put({'type': 'auto_number', 'update': update, 'context': context, 'range_text': param})
            return
        elif is_referral_request(param) and is_new_user:
            try:
                # only remember the referrer now; count after force-join, bonus after the first OTP
                await ref_register(uid, int(param))
                await ref_try_count(context.bot, uid)
            except Exception as e:
                print(f"Referral error: {e}")

    context.user_data.clear()
    await update.message.reply_text(tr(uid, "welcome"), parse_mode="Markdown", reply_markup=await fj_welcome_markup(context.bot, uid))
    await update.message.reply_text(tr(uid, "menu_prompt"), parse_mode="Markdown", reply_markup=main_keyboard(uid))

async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    uid = query.from_user.id
    data = query.data
    await query.answer()

    if not is_admin(uid) and is_user_banned(uid):
        await query.edit_message_text(tr(uid, "banned"))
        return

    # PREFIX OFF / ON — only for the user who tapped it
    if data.startswith("pfx:"):
        _, flag_off, joined = data.split(":", 2)
        nums = [n for n in joined.split(",") if n]
        if not nums:
            return
        off = flag_off == "1"
        set_prefix_off(uid, off)
        kb = _safe_number_keyboard(
            nums=nums, v2=is_number_template_v2_on(), flag=get_country_info(nums[0])[0],
            sid=(get_range_record(nums[0]) or {}).get("sid", ""), uid=uid)
        old = query.message.text_html
        new = apply_prefix_pref(old, off, nums)
        try:
            if new != old:
                await query.message.edit_text(new, parse_mode="HTML", reply_markup=kb)
            else:
                await query.message.edit_reply_markup(reply_markup=kb)
        except Exception as e:
            print(f"Prefix toggle error: {e}")
        return

    # platform button on the V2 number message (display only)
    if data == "noop_svc":
        return

    # ==================== ADMIN — CLOSE AN INLINE MANAGEMENT MENU ====================
    if data == "close_admin_menu":
        try:
            await query.message.delete()
        except Exception:
            try:
                await query.message.edit_reply_markup(reply_markup=None)
            except Exception:
                pass
        return

    # ==================== ADMIN — COUNTRY PRICING SETUP ====================
    if data == "cprice_menu" and is_admin(uid):
        services = context.user_data.get("admin_svc_list") or get_cached_services() or []
        countries = _all_countries(services)
        context.user_data["admin_country_list"] = countries
        context.user_data["cprice_page"] = 0
        try:
            await query.message.edit_text(_country_price_text(), parse_mode="HTML",
                                          reply_markup=InlineKeyboardMarkup(_build_country_price_rows(countries, 0)))
        except Exception:
            pass
        return
    if data.startswith("cprice_pg_") and is_admin(uid):
        try:
            pg = int(data.replace("cprice_pg_", ""))
        except ValueError:
            return
        countries = context.user_data.get("admin_country_list") or []
        context.user_data["cprice_page"] = pg
        try:
            await query.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(_build_country_price_rows(countries, pg)))
        except Exception:
            pass
        return
    if data.startswith("cprice_") and is_admin(uid):
        try:
            idx = int(data.replace("cprice_", ""))
        except ValueError:
            return
        countries = context.user_data.get("admin_country_list") or []
        if idx >= len(countries):
            await query.answer("⚠️ Country list changed — please reopen COUNTRY PRICING SETUP.", show_alert=True)
            return
        flag, cname = countries[idx]
        context.user_data["country_price_name"] = cname
        cur = get_country_price(cname)
        cur_txt = f"{cur:g} BDT" if cur is not None else "NOT SET (service prices apply)"
        await context.bot.send_message(
            uid,
            f"🌍 <b>{flag} {html.escape(cname)}</b>\nCURRENT COUNTRY PRICE: <b>{cur_txt}</b>\n\n"
            f"✏️ SEND THE NEW PRICE IN BDT (e.g. <code>0.5</code>) — it is set for this country in ALL services.\n"
            f"Send <code>0</code> to remove the country price.",
            parse_mode="HTML",
            reply_markup=cancel_keyboard()
        )
        await query.answer()
        return

    # ==================== ADMIN — SERVICE PRICING SETUP ====================
    if data == "svcprice_menu" and is_admin(uid):
        services = context.user_data.get("admin_svc_list") or get_cached_services() or []
        context.user_data["admin_svc_list"] = services
        try:
            await query.message.edit_text(_service_price_text(), parse_mode="HTML",
                                          reply_markup=InlineKeyboardMarkup(_build_service_price_rows(services)))
        except Exception:
            pass
        return
    if data == "svcprice_back" and is_admin(uid):
        services = context.user_data.get("admin_svc_list") or get_cached_services() or []
        try:
            await query.message.edit_text(_manage_services_text(), parse_mode="HTML",
                                          reply_markup=InlineKeyboardMarkup(_build_manage_services_rows(services)))
        except Exception:
            pass
        return
    if data.startswith("svcprice_") and is_admin(uid):
        try:
            idx = int(data.replace("svcprice_", ""))
        except ValueError:
            return
        services = context.user_data.get("admin_svc_list") or get_cached_services() or []
        if idx >= len(services):
            await query.answer("⚠️ Service list changed — please reopen MANAGE SERVICES.", show_alert=True)
            return
        sid = services[idx].get("sid", f"Service {idx+1}")
        context.user_data["svc_price_sid"] = sid
        cur = get_service_price(sid)
        cur_txt = f"{cur:g} BDT" if cur is not None else f"DEFAULT ({get_otp_rate():.2f} BDT)"
        await context.bot.send_message(
            uid,
            f"💰 <b>{html.escape(sid)}</b>\nCURRENT PRICE: <b>{cur_txt}</b>\n\n"
            f"✏️ SEND THE NEW PRICE IN BDT (e.g. <code>0.2</code> = 20 paisa)\n"
            f"Send <code>0</code> to go back to the DEFAULT rate.",
            parse_mode="HTML",
            reply_markup=cancel_keyboard()
        )
        await query.answer()
        return

    # ==================== ADMIN — CHOOSE GET NUMBER DESIGN (MANAGE SERVICES) ====================
    if data.startswith("svcdesign_") and is_admin(uid):
        try:
            n = int(data.replace("svcdesign_", ""))
        except ValueError:
            n = 0
        if n not in SERVICE_DESIGN_NAMES:
            await query.answer("⚠️ Unknown design.", show_alert=True)
            return
        set_service_design(n)
        services = context.user_data.get("admin_svc_list") or get_cached_services() or []
        try:
            await query.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(_build_manage_services_rows(services)))
        except Exception:
            pass
        await query.answer(f"🎨 GET NUMBER design: {SERVICE_DESIGN_NAMES[n]}")
        return

    # ==================== ADMIN — TOGGLE A SERVICE ON/OFF (MANAGE SERVICES) ====================
    if data.startswith("togsvc_") and is_admin(uid):
        idx = int(data.replace("togsvc_", ""))
        services = context.user_data.get("admin_svc_list") or get_cached_services()
        if idx >= len(services):
            await query.answer("⚠️ Service list changed — please reopen MANAGE SERVICES.", show_alert=True)
            return
        sid = services[idx].get("sid", f"Service {idx+1}")
        currently_enabled = is_service_enabled(sid)
        set_service_enabled(sid, not currently_enabled)
        rows = _build_manage_services_rows(services)
        try:
            await query.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(rows))
        except Exception:
            pass
        await query.answer(f"{'✅ Enabled' if not currently_enabled else '❌ Disabled'}: {sid}")
        return

    # ==================== ADMIN — TOGGLE A MAIN-MENU BUTTON ON/OFF (MANAGE BUTTONS) ====================
    if data.startswith("togbtn_") and is_admin(uid):
        key = data.replace("togbtn_", "")
        if key not in BUTTON_FLAG_LABELS:
            await query.answer("⚠️ Unknown button.", show_alert=True)
            return
        current = is_button_enabled(key)
        set_button_enabled(key, not current)
        rows = _build_manage_buttons_rows()
        try:
            await query.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(rows))
        except Exception:
            pass
        await query.answer(f"{'✅ Enabled' if not current else '❌ Disabled'}: {BUTTON_FLAG_LABELS[key]}")
        return

    # ==================== ADMIN — OLD NUMBER DELETE ON/OFF (NUMBER MANAGE) ====================
    if data == "togoldnum" and is_admin(uid):
        now_on = not is_old_number_delete_on()
        set_old_number_delete(now_on)
        try:
            await query.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(_build_number_manage_rows()))
        except Exception:
            pass
        await query.answer(f"{'✅ ON' if now_on else '❌ OFF'}: OLD NUMBER DELETE")
        return

    # ==================== ADMIN — REFER CONTROL ====================
    if data == "refctl_list" and is_admin(uid):
        rd = load_referral_data()
        users_db = load_data(USER_DATA_FILE)
        rows = []
        for ref_uid, info in rd.items():
            if not isinstance(info, dict):
                continue
            count = int(info.get("referral_count", 0) or 0)
            if count <= 0:
                continue
            referred = info.get("referred", []) or []
            # ACTIVE = the referred user has received at least 1 OTP (old referrals without a state count as active)
            active = sum(1 for r_ in referred
                         if (users_db.get(str(r_.get("id")), {}).get("ref_state") in (None, "done")))
            uname = users_db.get(str(ref_uid), {}).get("username") or ""
            rows.append((count, active, str(ref_uid), uname, float(info.get("earned", 0.0) or 0.0)))
        rows.sort(key=lambda r_: (-r_[0], -r_[1]))
        total_refs = sum(r_[0] for r_ in rows)
        content = (
            "👥 REFERRAL USER LIST\n"
            f"Generated: {datetime.now().strftime('%d/%m/%Y %I:%M %p')}\n"
            f"Total referrers: {len(rows)} | Total refers: {total_refs}\n"
            "━━━━━━━━━━━━━━━━━━━━━━\n\n"
        )
        for i, (count, active, ref_uid, uname, earned) in enumerate(rows, 1):
            who = f"{ref_uid}" + (f" (@{uname})" if uname else "")
            content += f"{i}. {who} → {count} REFERS | ACTIVE (got OTP): {active} | EARNED: {earned:.2f} BDT\n"
        if not rows:
            content += "No referrals yet.\n"
        f = io.BytesIO(content.encode("utf-8"))
        f.name = f"REFERRAL_USER_LIST_{datetime.now().strftime('%Y%m%d_%H%M')}.txt"
        await context.bot.send_document(chat_id=uid, document=f, caption=f"✅ REFERRAL USER LIST — {len(rows)} referrers, {total_refs} refers")
        return

    if data == "refctl_tog" and is_admin(uid):
        now_on = not is_ref_commission_on()
        set_switch("ref_commission", now_on)
        try:
            await query.message.edit_text(_refer_control_text(), parse_mode="HTML", reply_markup=InlineKeyboardMarkup(_build_refer_control_rows()))
        except Exception:
            pass
        await query.answer(f"{'✅ ON' if now_on else '❌ OFF'}: OTP COMMISSION")
        return
    if data in ("refctl_bonus", "refctl_comm") and is_admin(uid):
        key = data.replace("refctl_", "")
        context.user_data["ref_input"] = key
        setting, label = _REF_INPUT[key]
        cur = {"bonus": get_referral_bonus(), "comm": get_ref_commission()}[key]
        await context.bot.send_message(
            uid, f"✏️ CURRENT {label}: {cur:.2f} BDT\n\n💵 SEND THE NEW AMOUNT (e.g. 0.50):",
            reply_markup=cancel_keyboard()
        )
        return

    # ==================== ADMIN — 2 / 3 NUMBERS PER CLICK (NUMBER MANAGE) ====================
    if data in ("togmulti2", "togmulti3") and is_admin(uid):
        key = "multi_num_2" if data == "togmulti2" else "multi_num_3"
        other = "multi_num_3" if data == "togmulti2" else "multi_num_2"
        now_on = not get_switch(key, False)
        set_switch(key, now_on)
        if now_on:
            set_switch(other, False)   # only one mode at a time
        try:
            await query.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(_build_number_manage_rows()))
        except Exception:
            pass
        await query.answer(f"{'✅ ON' if now_on else '❌ OFF'}: {'2' if data == 'togmulti2' else '3'} NUMBERS PER CLICK")
        return

    # ==================== ADMIN — NUMBER TEMPLATE V2 ON/OFF (NUMBER MANAGE) ====================
    if data == "togtplv2" and is_admin(uid):
        now_on = not is_number_template_v2_on()
        set_number_template_v2(now_on)
        try:
            await query.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(_build_number_manage_rows()))
        except Exception:
            pass
        await query.answer(f"{'✅ ON' if now_on else '❌ OFF'}: NUMBER TEMPLATE V2")
        return

    # ==================== ADMIN — SHORT SMS ON/OFF (NUMBER MANAGE) ====================
    if data == "togshortsms" and is_admin(uid):
        now_on = not get_switch("short_sms", True)
        set_short_sms(now_on)
        try:
            await query.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(_build_number_manage_rows()))
        except Exception:
            pass
        await query.answer(f"{'✅ ON' if now_on else '❌ OFF'}: SHORT SMS")
        return

    # ==================== ADMIN — TOGGLE A PAYMENT METHOD ON/OFF (PAYMENT SETUP) ====================
    if data.startswith("togpay_") and is_admin(uid):
        key = data.replace("togpay_", "")
        if key not in PAYMENT_METHOD_LABELS:
            await query.answer("⚠️ Unknown payment method.", show_alert=True)
            return
        current = is_payment_method_enabled(key)
        set_payment_method_enabled(key, not current)
        rows = _build_payment_management_rows()
        try:
            await query.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(rows))
        except Exception:
            pass
        await query.answer(f"{'✅ Enabled' if not current else '❌ Disabled'}: {PAYMENT_METHOD_LABELS[key]}")
        return

    # ==================== ADMIN — MINIMUM WITHDRAW LIMITS (PAYMENT SETUP) ====================
    if data == "minwd_menu" and is_admin(uid):
        rows = _build_min_withdraw_menu_rows()
        try:
            await query.message.edit_text(
                "📉 <b>MINIMUM WITHDRAW LIMITS</b>\n\n"
                "<blockquote>Tap a payment method, then send the new minimum amount for that method only.</blockquote>",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(rows)
            )
        except Exception:
            pass
        return

    if data == "minwd_back" and is_admin(uid):
        rows = _build_payment_management_rows()
        try:
            await query.message.edit_text(
                "💳 <b>PAYMENT SETUP</b>\n\n"
                "<blockquote>✅ = shown to users | ❌ = hidden from withdraw list\n"
                "Tap a payment method to turn it on/off, or tap MINIMUM WITHDRAW LIMITS to set each method's own minimum.</blockquote>",
                parse_mode="HTML",
                reply_markup=InlineKeyboardMarkup(rows)
            )
        except Exception:
            pass
        return

    if data.startswith("selminwd_") and is_admin(uid):
        key = data.replace("selminwd_", "")
        if key not in PAYMENT_METHOD_LABELS:
            await query.answer("⚠️ Unknown payment method.", show_alert=True)
            return
        await admin_min_withdraw_start(update, context, key)
        return

    # ==================== LANGUAGE SELECTION (from PROFILE only) ====================
    if data == "lang_menu":
        await query.message.reply_text(
            tr(uid, "lang_select_prompt"),
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton(tr(uid, "btn_lang_en"), callback_data="set_lang_en", style="primary"),
                InlineKeyboardButton(tr(uid, "btn_lang_bn"), callback_data="set_lang_bn", style="success"),
            ]])
        )
        return

    if data in ("set_lang_en", "set_lang_bn"):
        new_lang = "en" if data == "set_lang_en" else "bn"
        await set_user_lang(uid, new_lang)
        await query.message.reply_text(tr(uid, "lang_changed"), parse_mode="HTML")
        # Refresh the bottom keyboard so its button labels switch language too
        await context.bot.send_message(uid, tr(uid, "menu_prompt"), parse_mode="Markdown", reply_markup=main_keyboard(uid))
        return

    # CHANGE COUNTRY (NUMBER TEMPLATE V2) — back to the country list of the selected service
    if data == "change_country":
        _ranges = context.user_data.get("la_ranges")
        _idx = context.user_data.get("la_svc_idx")
        _sid = context.user_data.get("la_sid", "")
        if _ranges and _idx is not None and _sid:
            await query.message.edit_text(
                f"📞 <b>GET NUMBER</b>\n\n"
                f"<blockquote>📱 Service: <b>{html.escape(_sid)}</b></blockquote>\n"
                f"<blockquote>🌍 Select your preferred <b>Country</b>:</blockquote>",
                parse_mode="HTML",
                reply_markup=_build_countries_keyboard(_ranges, _idx, _sid)
            )
            return
        data = "back_services"   # no service context (custom range / link) → service list

    # LIVEACCESS — SERVICE SELECTION
    if data.startswith("svc_"):
        idx = int(data.replace("svc_", ""))
        services = context.user_data.get("la_services", [])
        if not services:
            services = get_cached_services()
            context.user_data["la_services"] = services
        if idx >= len(services):
            await query.answer("Service not found. Please try again.", show_alert=True)
            return

        svc = services[idx]
        sid = svc.get("sid", "Service")
        ranges = svc.get("ranges", [])

        if not is_service_enabled(sid):
            await query.answer("This service is currently disabled.", show_alert=True)
            return

        if not ranges:
            await query.answer("No ranges available for this service right now.", show_alert=True)
            return

        context.user_data["la_svc_idx"] = idx
        context.user_data["la_sid"] = sid
        context.user_data["la_ranges"] = ranges

        keyboard = _build_countries_keyboard(ranges, idx, sid)
        await query.message.edit_text(
            f"📞 <b>GET NUMBER</b>\n\n"
            f"<blockquote>📱 Service: <b>{html.escape(sid)}</b></blockquote>\n"
            f"<blockquote>🌍 Select your preferred <b>Country</b>:</blockquote>",
            parse_mode="HTML",
            reply_markup=keyboard
        )
        return

    # LIVEACCESS — RANGE SELECTION
    if data.startswith("rng_"):
        idx = int(data.replace("rng_", ""))
        ranges = context.user_data.get("la_ranges", [])
        if idx >= len(ranges):
            await query.answer("Range not found. Please try again.", show_alert=True)
            return

        range_text = ranges[idx]
        sid = context.user_data.get("la_sid", "")

        asyncio.create_task(fast_allocate_number(query, context, range_text, sid))
        return

    # CUSTOM RANGE — user types range manually
    if data == "custom_range":
        context.user_data["mode"] = "custom_range"
        await query.message.edit_text(
            "⚙️ <b>CUSTOM RANGE</b>\n\n"
            "<blockquote>📶 Type your custom range.\n"
            "Example: <code>234XXX</code> or <code>225XXX</code></blockquote>\n\n"
            "<blockquote>⌨️ Type the range below and Send it:</blockquote>",
            parse_mode="HTML",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("◀️ BACK", callback_data="back_services", style="danger")
            ]])
        )
        return

    # LIVEACCESS — BACK TO SERVICES
    if data == "back_services":
        services = get_cached_services() or context.user_data.get("la_services", [])
        disabled = get_disabled_services()
        services = [s for s in services if s.get("sid") not in disabled]
        if not services:
            await query.message.edit_text("❌ Could not load services. Please try again later.")
            return
        context.user_data["la_services"] = services
        keyboard = _build_services_keyboard(services)
        await query.message.edit_text(
            "📞 <b>GET NUMBER</b>\n\n"
            "<blockquote>📱 Select a <b>Service</b> from below:</blockquote>" + _legend_html(),
            parse_mode="HTML",
            reply_markup=keyboard
        )
        return

    # SAME RANGE
    if data == "same_range":
        r_text = last_range.get(uid)
        if r_text:
            # old message: drop NEW NUMBER / CHANGE COUNTRY, keep copy + group buttons
            try:
                kept = []
                _old_rm = query.message.reply_markup
                for row in (_old_rm.inline_keyboard if _old_rm else []):
                    nrow = [b for b in row if b.callback_data not in ("same_range", "change_country")]
                    if nrow:
                        kept.append(nrow)
                if not kept:
                    raise ValueError("no buttons left")
                await query.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(kept))
            except Exception:
                try:
                    await query.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup([[
                        InlineKeyboardButton("📢 CHECK OTP GROUP", url=OTP_GROUP_LINK, style="primary")
                    ]]))
                except Exception:
                    pass
            ok = await process_numbers(update, context, r_text, 1)
            # OLD NUMBER DELETE (NUMBER MANAGE): remove the previous number message
            # only after the new number was delivered successfully.
            if ok and is_old_number_delete_on():
                try:
                    await query.message.delete()
                except Exception as e:
                    print(f"Old number delete error: {e}")
        return

    # WITHDRAW
    if data == "withdraw_start":
        balance = get_user(uid)['balance']
        min_withdraw = get_min_withdraw()
        if balance < min_withdraw:
            await query.message.reply_text(
                f"<blockquote>💵 BALANCE: {format_balance(balance)} BDT\n📉 MIN WITHDRAW: {min_withdraw:.0f} BDT</blockquote>",
                parse_mode="HTML"
            )
            return
        context.user_data["withdraw_mode"] = "select_method"
        await query.message.reply_text("💳 SELECT YOUR PAYMENT METHOD!", reply_markup=withdraw_method_keyboard())
        return

    if data == "withdraw_confirm":
        await process_withdraw_confirm(update, context)
        return

    if data == "withdraw_cancel":
        await process_withdraw_cancel(update, context)
        return

    if data.startswith("admin_approve_"):
        await admin_approve_withdraw(update, context, data.replace("admin_approve_", ""))
        return

    if data.startswith("admin_reject_"):
        await admin_reject_withdraw(update, context, data.replace("admin_reject_", ""))
        return

    # COPY / MISC CALLBACKS
    if data.startswith("copy_id_"):
        await query.answer(f"✅ Copied ID: {data.replace('copy_id_', '')}", show_alert=True)
        return

    if data.startswith("copy_text_"):
        await query.answer(f"✅ Copied: {data.replace('copy_text_', '')}", show_alert=True)
        return

    if data.startswith("my_ref_"):
        target_uid = data.replace("my_ref_", "")
        my_referrals = load_referral_data().get(str(target_uid), {}).get("referred", [])
        content = f"👥 REFERRAL REPORT — {target_uid}\n━━━━━━━━━━━━\nTOTAL: {get_referral_count(target_uid)}\n\n"
        for i, r_ in enumerate(my_referrals, 1):
            try:
                dt_obj = datetime.fromisoformat(r_['time'])
                content += f"{i}. ID: {r_['id']} | {dt_obj.strftime('%d/%m/%Y %I:%M %p')}\n"
            except Exception:
                continue
        f = io.BytesIO(content.encode())
        f.name = f"REF_{target_uid}.txt"
        await context.bot.send_document(chat_id=uid, document=f, caption="✅ **REFERRAL DATA**", parse_mode="Markdown")
        return

    if data.startswith("full_logs_"):
        target_uid = data.replace("full_logs_", "")
        stats = get_user_stats(target_uid)
        all_logs = load_data(ACTIVITY_LOGS_FILE)
        user_db = load_data(USER_DATA_FILE)
        user_info = user_db.get(str(target_uid), {})
        user_otps = [log for log in all_logs if str(log.get('uid')) == str(target_uid) and log.get('action') == "OTP_RECEIVED"]
        content = (
            f"📊 USER DATA REPORT — {target_uid}\n"
            f"💰 BALANCE: {user_info.get('balance', 0):.2f} BDT\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"TODAY NUMBERS: {stats['today_numbers']}\n"
            f"TODAY OTPS: {stats['today_otps']}\n"
            f"7D NUMBERS: {stats['last7d_numbers']}\n"
            f"7D OTPS: {stats['last7d_otps']}\n"
            f"TOTAL NUMBERS: {stats['total_numbers']}\n"
            f"TOTAL OTPS: {stats['total_otps']}\n"
            f"━━━━━━━━━━━━━━━━━━\n\nOTP LOGS:\n"
        )
        for i, log in enumerate(user_otps, 1):
            try:
                dt_obj = datetime.fromisoformat(log['timestamp'])
                d = log.get('details', {})
                content += f"{i}. {dt_obj.strftime('%d/%m/%Y %I:%M %p')}\n   📞 {d.get('number', 'N/A')}\n   🔑 {d.get('otp', 'N/A')}\n\n"
            except:
                continue
        f = io.BytesIO(content.encode())
        f.name = f"USER_{target_uid}.txt"
        await context.bot.send_document(
            chat_id=uid, document=f,
            caption=f"✅ <b>DATA FOR USER: <code>{target_uid}</code></b>",
            parse_mode="HTML"
        )
        return

# ==================== MAIN & POST INIT SECTION ====================

async def post_init(application):
    for _ in range(20):
        asyncio.create_task(worker())
    asyncio.create_task(monitor_loop(application))
    asyncio.create_task(range_flush_loop())
    asyncio.create_task(liveaccess_refresh_loop())

# ==================== BUTTON STYLE SAFETY NET ====================
from telegram.error import BadRequest as _BtnBadRequest
from telegram.ext import ExtBot as _BtnExtBot

def _strip_button_style(data):
    """Safety net: copy of `data` whose reply_markup has the colour `style` keys removed
    (None if there is nothing to strip). Only used if Telegram rejects the original."""
    try:
        rm = data.get("reply_markup")
        if rm is None:
            return None
        d = rm.to_dict() if hasattr(rm, "to_dict") else rm
        if not isinstance(d, dict):
            return None
        found = False
        for key in ("keyboard", "inline_keyboard"):
            for row in d.get(key, []) or []:
                for b in row:
                    if isinstance(b, dict) and "style" in b:
                        b.pop("style", None)
                        found = True
        if not found:
            return None
        new = dict(data)
        new["reply_markup"] = d
        return new
    except Exception:
        return None

class NormalBot(_BtnExtBot):
    __slots__ = ()

    async def _post(self, endpoint, data=None, *args, **kwargs):
        try:
            return await super()._post(endpoint, data, *args, **kwargs)
        except _BtnBadRequest as e:
            plain = _strip_button_style(data) if isinstance(data, dict) else None
            if plain is None:
                raise
            print(f"[buttons] Telegram rejected the button style, resending without it: {e}")
            return await super()._post(endpoint, plain, *args, **kwargs)


async def post_shutdown(application):
    try:
        flush_range_pending()
    except Exception as e:
        print(f"Shutdown flush error: {e}")

def main():
    app = ApplicationBuilder().bot(NormalBot(token=BOT_TOKEN)).concurrent_updates(16).post_init(post_init).post_shutdown(post_shutdown).build()

    async def _log_errors(update, context):   # only prints errors to the console, nothing user-visible
        import traceback
        print("[ERROR]", "".join(traceback.format_exception(None, context.error, context.error.__traceback__)))
    app.add_error_handler(_log_errors)
    globals()["REF_BOT"] = app.bot   # lets the OTP path notify referrers

    app.add_handler(_FJTypeHandler(Update, private_only_gate), group=-3)   # ignore channel DMs / groups
    app.add_handler(_FJTypeHandler(Update, fj_gate), group=-2)   # force-join gate (runs before everything)
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("get1number", get1number_command))
    app.add_handler(CommandHandler("searchotp", searchotp_command))
    app.add_handler(CommandHandler("balance", balance_command))
    app.add_handler(CommandHandler("profile", profile_command))
    app.add_handler(CommandHandler("refer", refer_command_slash))
    app.add_handler(CommandHandler("leaderboard", leaderboard_command_slash))

    app.add_handler(CallbackQueryHandler(fj_callback, pattern=r"^fj"))
    app.add_handler(CallbackQueryHandler(button_callback))
    app.add_handler(MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message))
    app.add_handler(MessageHandler(
        (filters.PHOTO | filters.VIDEO | filters.Document.ALL | filters.AUDIO | filters.VOICE
         | filters.ANIMATION | filters.Sticker.ALL | filters.VIDEO_NOTE) & (~filters.COMMAND),
        handle_message))

    print("🚀 BOT RUNNING...")
    app.run_polling(allowed_updates=Update.ALL_TYPES, drop_pending_updates=True)

if __name__ == "__main__":
    main()
