
import os
import sqlite3
import logging
from contextlib import closing

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    ContextTypes
)

# ============================================================
# NUMBER PANEL | BY PRANTO
# Safe catalog + wallet + withdrawal request management.
# No third-party OTP collection, forwarding, or phone-number
# allocation is implemented.
# ============================================================

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
SUPPORT_USERNAME = "Pranto9793"

OTP_EVENT_RATE = 0.25  # Informational rate only; no automatic OTP credit.
MIN_WITHDRAWAL = 30.00
DB_PATH = "number_panel.db"

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("number-panel")


def db_connect():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    with closing(db_connect()) as db:
        db.executescript(
            """
            PRAGMA journal_mode=WAL;

            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                balance REAL NOT NULL DEFAULT 0,
                joined_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS services (
                service_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                active INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS countries (
                country_id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL UNIQUE,
                active INTEGER NOT NULL DEFAULT 1
            );

            CREATE TABLE IF NOT EXISTS transactions (
                transaction_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                amount REAL NOT NULL,
                kind TEXT NOT NULL,
                details TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Completed',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS withdrawals (
                withdrawal_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                amount REAL NOT NULL,
                method TEXT NOT NULL,
                account TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending',
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        db.commit()


def is_admin(user_id: int) -> bool:
    return ADMIN_ID != 0 and user_id == ADMIN_ID


def main_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🌍 Browse Services", callback_data="catalog_services")],
        [
            InlineKeyboardButton("💰 My Wallet", callback_data="wallet"),
            InlineKeyboardButton("📜 History", callback_data="history"),
        ],
        [InlineKeyboardButton("💸 Withdraw", callback_data="withdraw_help")],
        [InlineKeyboardButton("🛟 Support", url=f"https://t.me/{SUPPORT_USERNAME}")],
    ])


def back_keyboard(destination="home"):
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("⬅️ Back", callback_data=destination)]
    ])


def admin_keyboard():
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("👥 Users", callback_data="admin_users"),
            InlineKeyboardButton("📊 Statistics", callback_data="admin_stats"),
        ],
        [InlineKeyboardButton("📦 Services", callback_data="admin_services")],
        [InlineKeyboardButton("🌍 Countries", callback_data="admin_countries")],
        [InlineKeyboardButton("💸 Pending Withdrawals", callback_data="admin_withdrawals")],
        [InlineKeyboardButton("⬅️ Main Menu", callback_data="home")],
    ])


async def ensure_user(update: Update):
    user = update.effective_user
    if not user:
        return
    with closing(db_connect()) as db:
        db.execute(
            """
            INSERT INTO users(user_id, username)
            VALUES(?, ?)
            ON CONFLICT(user_id) DO UPDATE SET username=excluded.username
            """,
            (user.id, user.username or ""),
        )
        db.commit()


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await ensure_user(update)
    await update.message.reply_text(
        "✨ NUMBER PANEL\n"
        "━━━━━━━━━━━━━━━━━━\n"
        "Welcome to NUMBER PANEL | BY PRANTO\n\n"
        "A simple and secure service catalog and wallet platform.\n\n"
        "Choose an option below.",
        reply_markup=main_keyboard(),
    )


async def admin_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        await update.message.reply_text("⛔ Access denied.")
        return
    await update.message.reply_text("⚙️ ADMIN CONTROL PANEL", reply_markup=admin_keyboard())


async def add_service(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    name = " ".join(context.args).strip()
    if not name:
        await update.message.reply_text("Usage: /addservice Facebook")
        return
    try:
        with closing(db_connect()) as db:
            db.execute("INSERT INTO services(name) VALUES(?)", (name,))
            db.commit()
        await update.message.reply_text(f"✅ Service added: {name}")
    except sqlite3.IntegrityError:
        await update.message.reply_text("That service already exists.")


async def add_country(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    name = " ".join(context.args).strip()
    if not name:
        await update.message.reply_text("Usage: /addcountry Bangladesh")
        return
    try:
        with closing(db_connect()) as db:
            db.execute("INSERT INTO countries(name) VALUES(?)", (name,))
            db.commit()
        await update.message.reply_text(f"✅ Country added: {name}")
    except sqlite3.IntegrityError:
        await update.message.reply_text("That country already exists.")


async def credit_user(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Manual admin credit only. No automatic OTP-based credit."""
    if not is_admin(update.effective_user.id):
        return
    if len(context.args) < 2:
        await update.message.reply_text("Usage: /credit USER_ID AMOUNT")
        return
    try:
        user_id = int(context.args[0])
        amount = round(float(context.args[1]), 2)
        if amount <= 0:
            raise ValueError
    except ValueError:
        await update.message.reply_text("Enter a valid user ID and positive amount.")
        return

    with closing(db_connect()) as db:
        db.execute("INSERT OR IGNORE INTO users(user_id) VALUES(?)", (user_id,))
        db.execute("UPDATE users SET balance=balance+? WHERE user_id=?", (amount, user_id))
        db.execute(
            "INSERT INTO transactions(user_id, amount, kind, details) VALUES(?,?,?,?)",
            (user_id, amount, "Credit", "Manual admin credit"),
        )
        db.commit()

    await update.message.reply_text(f"✅ ৳{amount:.2f} credited to user {user_id}.")
    try:
        await context.bot.send_message(
            user_id, f"✅ Your wallet was credited by ৳{amount:.2f}."
        )
    except Exception:
        logger.info("Could not notify user %s", user_id)


async def withdraw_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if len(context.args) != 3:
        await update.message.reply_text(
            "💸 WITHDRAWAL REQUEST\n\n"
            "Usage:\n/withdraw AMOUNT METHOD ACCOUNT\n\n"
            "Example:\n/withdraw 30 bKash 01XXXXXXXXX\n\n"
            f"Minimum: ৳{MIN_WITHDRAWAL:.2f}\n"
            "Methods: bKash or Nagad"
        )
        return

    try:
        amount = round(float(context.args[0]), 2)
        method = context.args[1].strip().lower()
        account = context.args[2].strip()
        if amount < MIN_WITHDRAWAL or method not in ("bkash", "nagad") or not account:
            raise ValueError
    except ValueError:
        await update.message.reply_text(
            f"❌ Invalid request. Minimum withdrawal is ৳{MIN_WITHDRAWAL:.2f}; "
            "methods: bKash or Nagad."
        )
        return

    user_id = update.effective_user.id
    with closing(db_connect()) as db:
        db.execute("BEGIN IMMEDIATE")
        user = db.execute(
            "SELECT balance FROM users WHERE user_id=?", (user_id,)
        ).fetchone()
        if not user or user["balance"] < amount:
            db.rollback()
            await update.message.reply_text("❌ Insufficient wallet balance.")
            return

        db.execute("UPDATE users SET balance=balance-? WHERE user_id=?", (amount, user_id))
        db.execute(
            "INSERT INTO withdrawals(user_id, amount, method, account) VALUES(?,?,?,?)",
            (user_id, amount, method, account),
        )
        db.execute(
            """INSERT INTO transactions(user_id, amount, kind, details, status)
               VALUES(?,?,?,?,?)""",
            (user_id, amount, "Withdrawal", f"{method} request", "Pending"),
        )
        withdrawal_id = db.execute("SELECT last_insert_rowid()").fetchone()[0]
        db.commit()

    await update.message.reply_text(
        f"✅ Request submitted.\nRequest ID: #{withdrawal_id}\n"
        f"Amount: ৳{amount:.2f}\nStatus: Pending admin review."
    )

    if ADMIN_ID:
        try:
            await context.bot.send_message(
                ADMIN_ID,
                f"💸 WITHDRAWAL REQUEST #{withdrawal_id}\n"
                f"User: {user_id}\nAmount: ৳{amount:.2f}\n"
                f"Method: {method}\nAccount: {account}\n\n"
                f"Approve: /approve {withdrawal_id}\n"
                f"Reject: /reject {withdrawal_id}",
            )
        except Exception:
            logger.exception("Could not notify admin")


async def approve_withdrawal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    if len(context.args) != 1 or not context.args[0].isdigit():
        await update.message.reply_text("Usage: /approve REQUEST_ID")
        return

    wid = int(context.args[0])
    with closing(db_connect()) as db:
        row = db.execute(
            "SELECT user_id, amount, status FROM withdrawals WHERE withdrawal_id=?",
            (wid,),
        ).fetchone()
        if not row or row["status"] != "Pending":
            await update.message.reply_text("Request not found or already processed.")
            return
        db.execute(
            "UPDATE withdrawals SET status='Approved' WHERE withdrawal_id=?", (wid,)
        )
        db.execute(
            """UPDATE transactions SET status='Approved'
               WHERE user_id=? AND kind='Withdrawal' AND status='Pending'
               AND transaction_id=(
                 SELECT MAX(transaction_id) FROM transactions
                 WHERE user_id=? AND kind='Withdrawal' AND status='Pending'
               )""",
            (row["user_id"], row["user_id"]),
        )
        db.commit()

    await update.message.reply_text(f"✅ Withdrawal #{wid} approved.")
    try:
        await context.bot.send_message(
            row["user_id"], f"✅ Your withdrawal request #{wid} was approved."
        )
    except Exception:
        logger.info("Could not notify user %s", row["user_id"])


async def reject_withdrawal(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    if len(context.args) != 1 or not context.args[0].isdigit():
        await update.message.reply_text("Usage: /reject REQUEST_ID")
        return

    wid = int(context.args[0])
    with closing(db_connect()) as db:
        db.execute("BEGIN IMMEDIATE")
        row = db.execute(
            "SELECT user_id, amount, status FROM withdrawals WHERE withdrawal_id=?",
            (wid,),
        ).fetchone()
        if not row or row["status"] != "Pending":
            db.rollback()
            await update.message.reply_text("Request not found or already processed.")
            return

        db.execute(
            "UPDATE withdrawals SET status='Rejected' WHERE withdrawal_id=?", (wid,)
        )
        db.execute(
            "UPDATE users SET balance=balance+? WHERE user_id=?",
            (row["amount"], row["user_id"]),
        )
        db.execute(
            """UPDATE transactions SET status='Rejected'
               WHERE user_id=? AND kind='Withdrawal' AND status='Pending'
               AND transaction_id=(
                 SELECT MAX(transaction_id) FROM transactions
                 WHERE user_id=? AND kind='Withdrawal' AND status='Pending'
               )""",
            (row["user_id"], row["user_id"]),
        )
        db.execute(
            """INSERT INTO transactions(user_id, amount, kind, details, status)
               VALUES(?,?,?,?,?)""",
            (row["user_id"], row["amount"], "Refund",
             f"Refund for rejected withdrawal #{wid}", "Completed"),
        )
        db.commit()

    await update.message.reply_text(f"↩️ Withdrawal #{wid} rejected; balance refunded.")
    try:
        await context.bot.send_message(
            row["user_id"],
            f"↩️ Your withdrawal request #{wid} was rejected. "
            f"৳{row['amount']:.2f} has been returned to your wallet.",
        )
    except Exception:
        logger.info("Could not notify user %s", row["user_id"])


async def show_wallet(query, user_id):
    with closing(db_connect()) as db:
        row = db.execute("SELECT balance FROM users WHERE user_id=?", (user_id,)).fetchone()
    balance = row["balance"] if row else 0.0
    await query.edit_message_text(
        "💰 MY WALLET\n"
        "━━━━━━━━━━━━━━━━━━\n"
        f"Available Balance: ৳{balance:.2f}\n"
        f"Minimum Withdrawal: ৳{MIN_WITHDRAWAL:.2f}\n"
        f"Eligible event rate: ৳{OTP_EVENT_RATE:.2f}\n\n"
        "Credits are added only by an authorized administrator.",
        reply_markup=back_keyboard(),
    )


async def show_history(query, user_id):
    with closing(db_connect()) as db:
        rows = db.execute(
            """SELECT amount, kind, details, status, created_at
               FROM transactions WHERE user_id=?
               ORDER BY transaction_id DESC LIMIT 10""",
            (user_id,),
        ).fetchall()

    if not rows:
        body = "No transactions yet."
    else:
        body = "\n\n".join(
            f"#{i + 1} • {r['kind']} • ৳{r['amount']:.2f}\n"
            f"{r['details']} | {r['status']}\n{r['created_at']}"
            for i, r in enumerate(rows)
        )
    await query.edit_message_text(
        "📜 TRANSACTION HISTORY\n━━━━━━━━━━━━━━━━━━\n" + body,
        reply_markup=back_keyboard(),
    )


async def callback_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = query.data

    if data == "home":
        await query.edit_message_text(
            "✨ NUMBER PANEL | BY PRANTO\n\nSelect an option:",
            reply_markup=main_keyboard(),
        )

    elif data == "wallet":
        await show_wallet(query, user_id)

    elif data == "history":
        await show_history(query, user_id)

    elif data == "withdraw_help":
        await query.edit_message_text(
            "💸 WITHDRAWAL\n━━━━━━━━━━━━━━━━━━\n"
            f"Minimum: ৳{MIN_WITHDRAWAL:.2f}\n"
            "Methods: bKash / Nagad\n\n"
            "Send your request using:\n"
            "/withdraw AMOUNT METHOD ACCOUNT\n\n"
            "Example:\n/withdraw 30 bKash 01XXXXXXXXX",
            reply_markup=back_keyboard(),
        )

    elif data == "catalog_services":
        with closing(db_connect()) as db:
            rows = db.execute(
                "SELECT name FROM services WHERE active=1 ORDER BY name"
            ).fetchall()
        names = "\n".join(f"• {r['name']}" for r in rows) or "No services published yet."
        await query.edit_message_text(
            "📦 AVAILABLE SERVICES\n━━━━━━━━━━━━━━━━━━\n" + names +
            "\n\nThis catalog is informational; number allocation and third-party OTP handling are not provided.",
            reply_markup=back_keyboard(),
        )

    elif data == "admin_users" and is_admin(user_id):
        with closing(db_connect()) as db:
            total = db.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
        await query.edit_message_text(f"👥 Total registered users: {total}", reply_markup=back_keyboard("admin_home"))

    elif data == "admin_stats" and is_admin(user_id):
        with closing(db_connect()) as db:
            users = db.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
            pending = db.execute(
                "SELECT COUNT(*) AS n FROM withdrawals WHERE status='Pending'"
            ).fetchone()["n"]
            services = db.execute("SELECT COUNT(*) AS n FROM services").fetchone()["n"]
            countries = db.execute("SELECT COUNT(*) AS n FROM countries").fetchone()["n"]
        await query.edit_message_text(
            f"📊 PANEL STATISTICS\n\nUsers: {users}\nServices: {services}\n"
            f"Countries: {countries}\nPending withdrawals: {pending}",
            reply_markup=back_keyboard("admin_home"),
        )

    elif data == "admin_services" and is_admin(user_id):
        await query.edit_message_text(
            "📦 SERVICE MANAGEMENT\n\n"
            "Add: /addservice ServiceName\n"
            "Example: /addservice MyService\n\n"
            "View services: /services",
            reply_markup=back_keyboard("admin_home"),
        )

    elif data == "admin_countries" and is_admin(user_id):
        await query.edit_message_text(
            "🌍 COUNTRY MANAGEMENT\n\n"
            "Add: /addcountry CountryName\n"
            "Example: /addcountry Bangladesh\n\n"
            "View countries: /countries",
            reply_markup=back_keyboard("admin_home"),
        )

    elif data == "admin_withdrawals" and is_admin(user_id):
        with closing(db_connect()) as db:
            rows = db.execute(
                """SELECT withdrawal_id, user_id, amount, method, status
                   FROM withdrawals WHERE status='Pending'
                   ORDER BY withdrawal_id DESC LIMIT 10"""
            ).fetchall()
        if rows:
            body = "\n\n".join(
                f"#{r['withdrawal_id']} | User {r['user_id']} | "
                f"৳{r['amount']:.2f} | {r['method']}"
                for r in rows
            )
        else:
            body = "No pending withdrawal requests."
        await query.edit_message_text(
            "💸 PENDING WITHDRAWALS\n\n" + body +
            "\n\nUse /approve ID or /reject ID.",
            reply_markup=back_keyboard("admin_home"),
        )

    elif data == "admin_home" and is_admin(user_id):
        await query.edit_message_text("⚙️ ADMIN CONTROL PANEL", reply_markup=admin_keyboard())


async def list_services(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    with closing(db_connect()) as db:
        rows = db.execute("SELECT name FROM services ORDER BY name").fetchall()
    await update.message.reply_text(
        "SERVICES\n" + ("\n".join(r["name"] for r in rows) or "None")
    )


async def list_countries(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_admin(update.effective_user.id):
        return
    with closing(db_connect()) as db:
        rows = db.execute("SELECT name FROM countries ORDER BY name").fetchall()
    await update.message.reply_text(
        "COUNTRIES\n" + ("\n".join(r["name"] for r in rows) or "None")
    )


async def post_init(application: Application):
    await application.bot.set_my_commands([
        ("start", "Open the main menu"),
        ("admin", "Open administrator panel"),
        ("withdraw", "Request a withdrawal"),
    ])


def main():
    if not BOT_TOKEN:
        raise RuntimeError("Set TELEGRAM_BOT_TOKEN in your hosting environment.")
    if ADMIN_ID <= 0:
        raise RuntimeError("Set ADMIN_ID to your Telegram numeric user ID.")

    init_db()
    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .build()
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_command))
    app.add_handler(CommandHandler("addservice", add_service))
    app.add_handler(CommandHandler("addcountry", add_country))
    app.add_handler(CommandHandler("credit", credit_user))
    app.add_handler(CommandHandler("withdraw", withdraw_command))
    app.add_handler(CommandHandler("approve", approve_withdrawal))
    app.add_handler(CommandHandler("reject", reject_withdrawal))
    app.add_handler(CommandHandler("services", list_services))
    app.add_handler(CommandHandler("countries", list_countries))
    app.add_handler(CallbackQueryHandler(callback_handler))

    logger.info("NUMBER PANEL is starting...")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
