import os
import sqlite3
import logging
from contextlib import closing
from telegram import (
    Update, ReplyKeyboardMarkup, InlineKeyboardButton, InlineKeyboardMarkup
)
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ContextTypes, filters
)

# NUMBER PANEL | BY PRANTO
# Safe service catalog, user profile, admin controls, wallet and withdrawal requests.
# This bot does NOT collect, store, or forward third-party OTP messages.

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
ADMIN_ID = int(os.getenv("ADMIN_ID", "0") or 0)
SUPPORT_USERNAME = os.getenv("SUPPORT_USERNAME", "Pranto9793").lstrip("@")
DB_PATH = os.getenv("DB_PATH", "number_panel.db")
logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

MAIN_KEYS = [
    ["📲 𝐆𝐞𝐭 𝐍𝐮𝐦𝐛𝐞𝐫", "🌐 𝗧𝗿𝗮𝗳𝗳𝗶𝗰"],
    ["🎁 𝑹𝒆𝒇𝒆𝒓", "👤 𝓜𝔂 𝓟𝓻𝓸𝓯𝓲𝓵𝓮"],
    ["🔐 𝙏𝙬𝙤 𝙁𝘼 𝙊𝙣𝙡𝙞𝙣𝙚", "💸 𝘞𝘪𝘵𝘩𝘥𝘳𝘢𝘸"],
    ["🎧 𝚂𝚞𝚙𝚙𝚘𝚛𝚝"],
]
ADMIN_KEYS = [
    ["📢 Broadcast", "🔗 Force Join"],
    ["👥 OTP Group", "👤 User Control"],
    ["⚙️ SR Control", "🔥 Upload Firebase"],
    ["🗄️ SQLite Active", "👨‍💻 Developer"],
    ["⬅️ Back to Main"],
]

def db():
    return sqlite3.connect(DB_PATH)

def init_db():
    with closing(db()) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS users(
            user_id INTEGER PRIMARY KEY, username TEXT, first_name TEXT,
            balance REAL DEFAULT 0, referred_by INTEGER, joined_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS settings(
            key TEXT PRIMARY KEY, value TEXT NOT NULL
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS admins(user_id INTEGER PRIMARY KEY)""")
        con.execute("""CREATE TABLE IF NOT EXISTS withdrawals(
            id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, amount REAL,
            method TEXT, account TEXT, status TEXT DEFAULT 'Pending',
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        )""")
        con.execute("""CREATE TABLE IF NOT EXISTS services(
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, details TEXT
        )""")
        con.execute("INSERT OR IGNORE INTO admins(user_id) VALUES(?)", (ADMIN_ID,))
        defaults = {
            "withdraw_enabled": "ON", "min_withdraw": "30",
            "otp_control": "OFF", "refer_reward": "0",
            "cooldown": "5", "number_quantity": "2",
            "withdraw_methods": "Bkash, Nagad",
            "group_note": "No group note set.",
            "support_link": f"https://t.me/{SUPPORT_USERNAME}",
            "force_join": "", "otp_group": "", "firebase_public_config": ""
        }
        for k, v in defaults.items():
            con.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (k, v))
        con.commit()

def get_setting(key):
    with closing(db()) as con:
        row = con.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row[0] if row else ""

def set_setting(key, value):
    with closing(db()) as con:
        con.execute("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)", (key, str(value)))
        con.commit()

def is_admin(user_id):
    with closing(db()) as con:
        return con.execute("SELECT 1 FROM admins WHERE user_id=?", (user_id,)).fetchone() is not None

def main_keyboard():
    return ReplyKeyboardMarkup(MAIN_KEYS, resize_keyboard=True)

def admin_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📢 Broadcast", callback_data="adm_broadcast"),
         InlineKeyboardButton("🔗 Force Join", callback_data="adm_force")],
        [InlineKeyboardButton("👥 OTP Group", callback_data="adm_otpgroup"),
         InlineKeyboardButton("👤 User Control", callback_data="adm_user")],
        [InlineKeyboardButton("⚙️ SR Control", callback_data="adm_sr"),
         InlineKeyboardButton("🔥 Upload Firebase", callback_data="adm_firebase")],
        [InlineKeyboardButton("🗄️ SQLite Active", callback_data="adm_sqlite"),
         InlineKeyboardButton("👨‍💻 Developer", callback_data="adm_dev")],
    ])

def sr_keyboard():
    labels = [
        ("Withdraw ON/OFF", "sr_withdraw"), ("Minimum Withdraw", "sr_min"),
        ("OTP Control", "sr_otp"), ("Refer Reward", "sr_refer"),
        ("Cooldown Seconds", "sr_cooldown"), ("Number Quantity 2/3", "sr_qty"),
        ("Withdrawal Methods", "sr_methods"), ("Group Note Set", "sr_note"),
        ("Support Link Set", "sr_support"), ("Admin Management", "sr_admins"),
        ("⬅️ Admin Menu", "adm_home")
    ]
    rows = []
    for i in range(0, len(labels), 2):
        rows.append([InlineKeyboardButton(labels[i][0], callback_data=labels[i][1])])
        if i + 1 < len(labels):
            rows[-1].append(InlineKeyboardButton(labels[i+1][0], callback_data=labels[i+1][1]))
    return InlineKeyboardMarkup(rows)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u = update.effective_user
    with closing(db()) as con:
        con.execute(
            "INSERT OR IGNORE INTO users(user_id,username,first_name) VALUES(?,?,?)",
            (u.id, u.username or "", u.first_name or "")
        )
        con.execute("UPDATE users SET username=?, first_name=? WHERE user_id=?",
                    (u.username or "", u.first_name or "", u.id))
        con.commit()
    await update.message.reply_text(
        f"Welcome, {u.first_name or 'Member'}!\nNUMBER PANEL | BY PRANTO",
        reply_markup=main_keyboard()
    )

async def admin_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    await update.message.reply_text("⚙️ ADMIN CONTROL PANEL", reply_markup=admin_keyboard())

async def show_profile(update, user_id):
    with closing(db()) as con:
        row = con.execute("SELECT user_id,username,first_name,balance,joined_at FROM users WHERE user_id=?",
                          (user_id,)).fetchone()
        referrals = con.execute("SELECT COUNT(*) FROM users WHERE referred_by=?", (user_id,)).fetchone()[0]
    if not row:
        return "User not found in database."
    return (f"👤 USER PROFILE\nID: {row[0]}\nUsername: @{row[1] or 'None'}\n"
            f"Name: {row[2]}\nBalance: ৳{row[3]:.2f}\nReferrals: {referrals}\nJoined: {row[4]}")

async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    text = (update.message.text or "").strip()
    state = context.user_data.get("state")

    if state:
        context.user_data.pop("state", None)
        if state == "broadcast" and is_admin(user.id):
            with closing(db()) as con:
                ids = [r[0] for r in con.execute("SELECT user_id FROM users").fetchall()]
            sent = 0
            for uid in ids:
                try:
                    await context.bot.send_message(uid, text)
                    sent += 1
                except Exception:
                    pass
            await update.message.reply_text(f"Broadcast complete: {sent}/{len(ids)} delivered.")
            return
        if state == "force_join" and is_admin(user.id):
            old = [x for x in get_setting("force_join").splitlines() if x]
            old.append(text)
            set_setting("force_join", "\n".join(old))
            await update.message.reply_text("Channel added to Force Join list.")
            return
        if state == "otp_group" and is_admin(user.id):
            set_setting("otp_group", text)
            await update.message.reply_text("Group ID saved. This setting does not forward or collect OTPs.")
            return
        if state == "user_lookup" and is_admin(user.id):
            try:
                uid = int(text)
                await update.message.reply_text(await show_profile(update, uid))
            except ValueError:
                await update.message.reply_text("Send a numeric Telegram User ID.")
            return
        if state == "firebase" and is_admin(user.id):
            set_setting("firebase_public_config", text)
            await update.message.reply_text("Firebase public configuration saved. Never send private keys or service-account JSON here.")
            return
        if state.startswith("setting:") and is_admin(user.id):
            key = state.split(":", 1)[1]
            set_setting(key, text)
            await update.message.reply_text("Setting updated.", reply_markup=sr_keyboard())
            return
        if state == "withdraw":
            try:
                amount_s, method, account = text.split("|", 2)
                amount = float(amount_s.strip())
                if amount <= 0:
                    raise ValueError()
                if get_setting("withdraw_enabled") != "ON":
                    await update.message.reply_text("Withdrawals are currently OFF.")
                    return
                if amount < float(get_setting("min_withdraw")):
                    await update.message.reply_text(f"Minimum withdrawal is ৳{float(get_setting('min_withdraw')):.2f}.")
                    return
                with closing(db()) as con:
                    bal = con.execute("SELECT balance FROM users WHERE user_id=?", (user.id,)).fetchone()
                    if not bal or bal[0] < amount:
                        await update.message.reply_text("Insufficient balance.")
                        return
                    con.execute("UPDATE users SET balance=balance-? WHERE user_id=?", (amount, user.id))
                    con.execute("INSERT INTO withdrawals(user_id,amount,method,account) VALUES(?,?,?,?)",
                                (user.id, amount, method.strip(), account.strip()))
                    con.commit()
                await update.message.reply_text("Withdrawal request submitted. Admin will review it.")
            except Exception:
                await update.message.reply_text("Format: AMOUNT | METHOD | ACCOUNT\nExample: 100 | Bkash | 01XXXXXXXXX")
            return

    if text == "📲 𝐆𝐞𝐭 𝐍𝐮𝐦𝐛𝐞𝐫":
        await update.message.reply_text("Service catalog:\nNumber allocation and OTP handling are not enabled in this safe panel.")
    elif text == "🌐 𝗧𝗿𝗮𝗳𝗳𝗶𝗰":
        await update.message.reply_text("Traffic updates will be posted here by the administrator.")
    elif text == "🎁 𝑹𝒆𝒇𝒆𝒓":
        await update.message.reply_text(f"Your referral ID: {user.id}\nReferral reward: ৳{get_setting('refer_reward')}")
    elif text == "👤 𝓜𝔂 𝓟𝓻𝓸𝓯𝓲𝓵𝓮":
        await update.message.reply_text(await show_profile(update, user.id))
    elif text == "🔐 𝙏𝙬𝙤 𝙁𝘼 𝙊𝙣𝙡𝙞𝙣𝙚":
        await update.message.reply_text("2FA status tools are not connected.")
    elif text == "💸 𝘞𝘪𝘵𝘩𝘥𝘳𝘢𝘸":
        await update.message.reply_text(
            f"Withdraw: {get_setting('withdraw_enabled')}\nMinimum: ৳{get_setting('min_withdraw')}\n"
            "Send: AMOUNT | METHOD | ACCOUNT"
        )
        context.user_data["state"] = "withdraw"
    elif text == "🎧 𝚂𝚞𝚙𝚙𝚘𝚛𝚝":
        await update.message.reply_text(get_setting("support_link"))
    elif text == "⬅️ Back to Main":
        await update.message.reply_text("Main menu", reply_markup=main_keyboard())
    elif text == "⚙️ Admin Panel" and is_admin(user.id):
        await update.message.reply_text("⚙️ ADMIN CONTROL PANEL", reply_markup=admin_keyboard())
    elif text in ("📢 Broadcast", "🔗 Force Join", "👥 OTP Group", "👤 User Control",
                  "⚙️ SR Control", "🔥 Upload Firebase", "🗄️ SQLite Active", "👨‍💻 Developer") and is_admin(user.id):
        mapping = {
            "📢 Broadcast": ("broadcast", "Send the message to broadcast to all users."),
            "🔗 Force Join": ("force_join", "Send channel username or invite link to add. Current list:\n" + (get_setting("force_join") or "Empty")),
            "👥 OTP Group": ("otp_group", "Send the group ID to save. OTP forwarding/collection is not supported."),
            "👤 User Control": ("user_lookup", "Send the numeric Telegram User ID."),
            "🔥 Upload Firebase": ("firebase", "Send Firebase public web config only. Do not send private keys."),
        }
        if text == "⚙️ SR Control":
            await update.message.reply_text("⚙️ SR CONTROL\n" + settings_summary(), reply_markup=sr_keyboard())
        elif text == "🗄️ SQLite Active":
            with closing(db()) as con:
                count = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
                wcount = con.execute("SELECT COUNT(*) FROM withdrawals").fetchone()[0]
            await update.message.reply_text(f"SQLite: ACTIVE\nUsers: {count}\nWithdrawal requests: {wcount}")
        elif text == "👨‍💻 Developer":
            await update.message.reply_text("NUMBER PANEL | BY PRANTO\nDeveloper: Pranto Online Official")
        else:
            state_name, prompt = mapping[text]
            context.user_data["state"] = state_name
            await update.message.reply_text(prompt)
    else:
        await update.message.reply_text("Please choose an option from the menu.", reply_markup=main_keyboard())

def settings_summary():
    keys = ["withdraw_enabled", "min_withdraw", "otp_control", "refer_reward",
            "cooldown", "number_quantity", "withdraw_methods", "group_note", "support_link"]
    return "\n".join(f"{k}: {get_setting(k)}" for k in keys)

async def admin_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q = update.callback_query
    await q.answer()
    uid = q.from_user.id
    if not is_admin(uid):
        await q.edit_message_text("Access denied.")
        return
    data = q.data
    prompts = {
        "adm_broadcast": ("broadcast", "Send the broadcast message."),
        "adm_force": ("force_join", "Send channel username or invite link to add.\nCurrent:\n" + (get_setting("force_join") or "Empty")),
        "adm_otpgroup": ("otp_group", "Send the Telegram group ID to save. No OTP forwarding is performed."),
        "adm_user": ("user_lookup", "Send the numeric Telegram User ID to view the profile."),
        "adm_firebase": ("firebase", "Send Firebase public web config only. Never send private keys/service account JSON."),
    }
    if data == "adm_home":
        await q.edit_message_text("⚙️ ADMIN CONTROL PANEL", reply_markup=admin_keyboard())
    elif data == "adm_sr":
        await q.edit_message_text("⚙️ SR CONTROL\n" + settings_summary(), reply_markup=sr_keyboard())
    elif data == "adm_sqlite":
        with closing(db()) as con:
            users = con.execute("SELECT COUNT(*) FROM users").fetchone()[0]
            withdrawals = con.execute("SELECT COUNT(*) FROM withdrawals").fetchone()[0]
        await q.edit_message_text(f"SQLite: ACTIVE\nUsers: {users}\nWithdrawals: {withdrawals}",
                                  reply_markup=admin_keyboard())
    elif data == "adm_dev":
        await q.edit_message_text("NUMBER PANEL | BY PRANTO\nDeveloper: Pranto Online Official",
                                  reply_markup=admin_keyboard())
    elif data in prompts:
        state, prompt = prompts[data]
        context.user_data["state"] = state
        await q.message.reply_text(prompt)
    elif data.startswith("sr_"):
        choices = {
            "sr_withdraw": ("withdraw_enabled", "Send ON or OFF."),
            "sr_min": ("min_withdraw", "Send minimum withdrawal amount (number only)."),
            "sr_otp": ("otp_control", "Send ON or OFF. This is a status flag only; it does not process OTPs."),
            "sr_refer": ("refer_reward", "Send referral reward amount."),
            "sr_cooldown": ("cooldown", "Send cooldown seconds."),
            "sr_qty": ("number_quantity", "Send 2 or 3."),
            "sr_methods": ("withdraw_methods", "Send withdrawal methods, separated by commas."),
            "sr_note": ("group_note", "Send the group note."),
            "sr_support": ("support_link", "Send support URL or Telegram username."),
        }
        if data == "sr_admins":
            await q.edit_message_text("Admin management:\nUse /addadmin USER_ID or /deladmin USER_ID.",
                                      reply_markup=sr_keyboard())
            return
        if data in choices:
            key, prompt = choices[data]
            context.user_data["state"] = "setting:" + key
            await q.message.reply_text(prompt)
    else:
        await q.message.reply_text("Unknown admin action.")

async def addadmin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    try:
        uid = int(context.args[0])
        with closing(db()) as con:
            con.execute("INSERT OR IGNORE INTO admins(user_id) VALUES(?)", (uid,))
            con.commit()
        await update.message.reply_text(f"Admin added: {uid}")
    except Exception:
        await update.message.reply_text("Usage: /addadmin USER_ID")

async def deladmin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.effective_user.id != ADMIN_ID:
        return
    try:
        uid = int(context.args[0])
        if uid == ADMIN_ID:
            await update.message.reply_text("Primary admin cannot be removed.")
            return
        with closing(db()) as con:
            con.execute("DELETE FROM admins WHERE user_id=?", (uid,))
            con.commit()
        await update.message.reply_text(f"Admin removed: {uid}")
    except Exception:
        await update.message.reply_text("Usage: /deladmin USER_ID")

async def approve(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    try:
        wid = int(context.args[0])
        with closing(db()) as con:
            con.execute("UPDATE withdrawals SET status='Approved' WHERE id=? AND status='Pending'", (wid,))
            con.commit()
        await update.message.reply_text("Withdrawal marked approved.")
    except Exception:
        await update.message.reply_text("Usage: /approve WITHDRAWAL_ID")

async def reject(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    try:
        wid = int(context.args[0])
        with closing(db()) as con:
            row = con.execute("SELECT user_id,amount FROM withdrawals WHERE id=? AND status='Pending'", (wid,)).fetchone()
            if row:
                con.execute("UPDATE withdrawals SET status='Rejected' WHERE id=?", (wid,))
                con.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (row[1], row[0]))
            con.commit()
        await update.message.reply_text("Withdrawal rejected; amount refunded if request was pending.")
    except Exception:
        await update.message.reply_text("Usage: /reject WITHDRAWAL_ID")

async def post_init(app: Application):
    await app.bot.set_my_commands([
        ("start", "Open main menu"), ("admin", "Admin panel"),
        ("addadmin", "Add admin"), ("deladmin", "Remove admin"),
        ("approve", "Approve withdrawal"), ("reject", "Reject withdrawal")
    ])

def main():
    if not BOT_TOKEN:
        raise RuntimeError("Set TELEGRAM_BOT_TOKEN in hosting environment.")
    if ADMIN_ID <= 0:
        raise RuntimeError("Set ADMIN_ID in hosting environment.")
    init_db()
    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_cmd))
    app.add_handler(CommandHandler("addadmin", addadmin))
    app.add_handler(CommandHandler("deladmin", deladmin))
    app.add_handler(CommandHandler("approve", approve))
    app.add_handler(CommandHandler("reject", reject))
    app.add_handler(CallbackQueryHandler(admin_callback))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, on_text))
    log.info("NUMBER PANEL started.")
    app.run_polling()

if __name__ == "__main__":
    main()
