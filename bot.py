
import os
import sqlite3
import logging
from datetime import datetime, timezone

from telegram import Update, ReplyKeyboardMarkup
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
DB = "number_panel.db"

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("number-panel")

MENU = ReplyKeyboardMarkup(
    [["Services", "Wallet"], ["Transactions", "Withdraw"], ["Support"]],
    resize_keyboard=True
)

def db():
    con = sqlite3.connect(DB)
    con.execute("""CREATE TABLE IF NOT EXISTS users(
        user_id INTEGER PRIMARY KEY, balance REAL NOT NULL DEFAULT 0)""")
    con.execute("""CREATE TABLE IF NOT EXISTS transactions(
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER,
        kind TEXT, amount REAL, note TEXT, created_at TEXT)""")
    con.execute("""CREATE TABLE IF NOT EXISTS services(
        id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT UNIQUE, details TEXT)""")
    con.commit()
    return con

def is_admin(update: Update) -> bool:
    return bool(ADMIN_ID and update.effective_user and update.effective_user.id == ADMIN_ID)

def ensure_user(user_id: int):
    con = db()
    con.execute("INSERT OR IGNORE INTO users(user_id) VALUES(?)", (user_id,))
    con.commit()
    con.close()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    ensure_user(update.effective_user.id)
    await update.message.reply_text(
        "Welcome to NUMBER PANEL\\n\\nSelect an option below.",
        reply_markup=MENU
    )

async def services(update: Update, context: ContextTypes.DEFAULT_TYPE):
    con = db()
    rows = con.execute("SELECT title, details FROM services ORDER BY title").fetchall()
    con.close()
    if not rows:
        await update.message.reply_text("No services are available right now.")
        return
    msg = "AVAILABLE SERVICES\\n\\n" + "\\n\\n".join(
        f"• {title}\\n{details or 'Details coming soon.'}" for title, details in rows
    )
    await update.message.reply_text(msg)

async def wallet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    ensure_user(uid)
    con = db()
    balance = con.execute("SELECT balance FROM users WHERE user_id=?", (uid,)).fetchone()[0]
    con.close()
    await update.message.reply_text(f"YOUR WALLET\\nBalance: ৳{balance:.2f}")

async def transactions(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    con = db()
    rows = con.execute(
        "SELECT kind, amount, note, created_at FROM transactions WHERE user_id=? ORDER BY id DESC LIMIT 10",
        (uid,)
    ).fetchall()
    con.close()
    if not rows:
        await update.message.reply_text("No transactions yet.")
        return
    lines = [f"{k} | ৳{a:.2f} | {n} | {t}" for k, a, n, t in rows]
    await update.message.reply_text("RECENT TRANSACTIONS\\n\\n" + "\\n".join(lines))

async def withdraw(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "To request a withdrawal, send:\\n"
        "/withdraw_request AMOUNT METHOD ACCOUNT\\n\\n"
        "Example: /withdraw_request 50 bKash 01XXXXXXXXX\\n"
        "Minimum withdrawal: ৳30. Requests are reviewed manually."
    )

async def withdraw_request(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    if len(context.args) != 3:
        await update.message.reply_text("Usage: /withdraw_request AMOUNT METHOD ACCOUNT")
        return
    try:
        amount = float(context.args[0])
        method = context.args[1][:20]
        account = context.args[2][:40]
    except ValueError:
        await update.message.reply_text("Invalid amount.")
        return
    if amount < 30:
        await update.message.reply_text("Minimum withdrawal is ৳30.")
        return
    ensure_user(uid)
    con = db()
    balance = con.execute("SELECT balance FROM users WHERE user_id=?", (uid,)).fetchone()[0]
    if amount > balance:
        con.close()
        await update.message.reply_text("Insufficient wallet balance.")
        return
    con.execute("UPDATE users SET balance=balance-? WHERE user_id=?", (amount, uid))
    con.execute(
        "INSERT INTO transactions(user_id,kind,amount,note,created_at) VALUES(?,?,?,?,?)",
        (uid, "WITHDRAWAL REQUEST", amount, f"{method} {account}", datetime.now(timezone.utc).isoformat())
    )
    con.commit()
    con.close()
    await update.message.reply_text("Your withdrawal request has been recorded for manual review.")
    if ADMIN_ID:
        await context.bot.send_message(
            ADMIN_ID, f"WITHDRAWAL REQUEST\\nUser: {uid}\\nAmount: ৳{amount:.2f}\\nMethod: {method}\\nAccount: {account}"
        )

async def support(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("For support, contact @Pranto9793.")

async def admin_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return
    await update.message.reply_text(
        "ADMIN COMMANDS\\n"
        "/addservice NAME | DETAILS\\n"
        "/delservice NAME\\n"
        "/credit USER_ID AMOUNT NOTE\\n"
        "/balance USER_ID\\n"
        "/services"
    )

async def addservice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return
    raw = update.message.text.partition(" ")[2]
    if "|" not in raw:
        await update.message.reply_text("Usage: /addservice NAME | DETAILS")
        return
    name, details = [x.strip() for x in raw.split("|", 1)]
    if not name:
        await update.message.reply_text("Service name is required.")
        return
    con = db()
    try:
        con.execute("INSERT INTO services(title,details) VALUES(?,?)", (name, details))
        con.commit()
        await update.message.reply_text("Service added.")
    except sqlite3.IntegrityError:
        await update.message.reply_text("That service already exists.")
    finally:
        con.close()

async def delservice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return
    name = update.message.text.partition(" ")[2].strip()
    if not name:
        await update.message.reply_text("Usage: /delservice NAME")
        return
    con = db()
    cur = con.execute("DELETE FROM services WHERE title=?", (name,))
    con.commit()
    con.close()
    await update.message.reply_text("Service deleted." if cur.rowcount else "Service not found.")

async def credit(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return
    if len(context.args) < 3:
        await update.message.reply_text("Usage: /credit USER_ID AMOUNT NOTE")
        return
    try:
        uid, amount = int(context.args[0]), float(context.args[1])
    except ValueError:
        await update.message.reply_text("Invalid user ID or amount.")
        return
    if amount <= 0:
        await update.message.reply_text("Amount must be greater than zero.")
        return
    note = " ".join(context.args[2:])[:100]
    ensure_user(uid)
    con = db()
    con.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (amount, uid))
    con.execute(
        "INSERT INTO transactions(user_id,kind,amount,note,created_at) VALUES(?,?,?,?,?)",
        (uid, "ADMIN CREDIT", amount, note, datetime.now(timezone.utc).isoformat())
    )
    con.commit()
    con.close()
    await update.message.reply_text("Wallet credited successfully.")
    try:
        await context.bot.send_message(uid, f"Your wallet was credited by ৳{amount:.2f}.")
    except Exception:
        pass

async def balance_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update):
        return
    if len(context.args) != 1:
        await update.message.reply_text("Usage: /balance USER_ID")
        return
    try:
        uid = int(context.args[0])
    except ValueError:
        await update.message.reply_text("Invalid user ID.")
        return
    ensure_user(uid)
    con = db()
    bal = con.execute("SELECT balance FROM users WHERE user_id=?", (uid,)).fetchone()[0]
    con.close()
    await update.message.reply_text(f"User {uid} balance: ৳{bal:.2f}")

async def text_router(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text.strip().lower()
    if text == "services":
        await services(update, context)
    elif text == "wallet":
        await wallet(update, context)
    elif text == "transactions":
        await transactions(update, context)
    elif text == "withdraw":
        await withdraw(update, context)
    elif text == "support":
        await support(update, context)
    else:
        await update.message.reply_text("Please choose an option from the menu.")

def main():
    if not TOKEN:
        raise RuntimeError("Set TELEGRAM_BOT_TOKEN in your hosting environment.")
    if not ADMIN_ID:
        raise RuntimeError("Set ADMIN_ID in your hosting environment.")
    db().close()
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_help))
    app.add_handler(CommandHandler("addservice", addservice))
    app.add_handler(CommandHandler("delservice", delservice))
    app.add_handler(CommandHandler("credit", credit))
    app.add_handler(CommandHandler("balance", balance_admin))
    app.add_handler(CommandHandler("withdraw_request", withdraw_request))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_router))
    app.run_polling()

if __name__ == "__main__":
    main()
