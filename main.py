#!/usr/bin/env python3
# LB Escrow Bot - Choreo compatible version
# Commands: /add, /close, /ongoing, /stats, /status, /gstats, /addadmin, /removeadmin

import logging
import sqlite3
import time
import random
from functools import wraps
from telegram import Update, ParseMode
from telegram.ext import Updater, CommandHandler, CallbackContext

# --- CONFIG ---
BOT_TOKEN = "7894521614:AAGrD7yGyyV3CyGcMBBjhVVuh04kRMXfBYQ"
OWNER_ID = 6847499628
PW_BY = "@LuffyBots"
DB_FILE = "escrow.db"

# --- LOGGING ---
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger(__name__)

# --- DB SETUP ---
def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""
    CREATE TABLE IF NOT EXISTS deals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        trade_id TEXT UNIQUE,
        amount REAL,
        buyer TEXT,
        seller TEXT,
        escrower TEXT,
        status TEXT,
        created_at INTEGER,
        closed_at INTEGER
    )
    """)
    c.execute("""
    CREATE TABLE IF NOT EXISTS admins (
        user_id INTEGER PRIMARY KEY
    )
    """)
    c.execute("INSERT OR IGNORE INTO admins (user_id) VALUES (?)", (OWNER_ID,))
    conn.commit()
    conn.close()

init_db()

# --- HELPERS ---
def db_exec(q, p=(), fetch=False):
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute(q, p)
    rows = c.fetchall() if fetch else None
    conn.commit()
    conn.close()
    return rows

def gen_tid():
    return "TID" + str(random.randint(100000, 999999))

def is_admin(uid):
    if uid == OWNER_ID:
        return True
    row = db_exec("SELECT 1 FROM admins WHERE user_id=?", (uid,), fetch=True)
    return bool(row)

def admin_only(func):
    @wraps(func)
    def wrapped(update: Update, context: CallbackContext, *a, **kw):
        uid = update.effective_user.id
        if not is_admin(uid):
            update.message.reply_text("⚠️ You are not authorized.")
            return
        return func(update, context, *a, **kw)
    return wrapped

# --- COMMANDS ---
def start(update: Update, context: CallbackContext):
    update.message.reply_text(
        "🤖 <b>LB Escrow Bot</b> Ready!\n\n"
        "Available Commands:\n"
        "/add <amount> <@buyer> <@seller>\n"
        "/close <TID>\n"
        "/ongoing - Show open deals\n"
        "/status <TID>\n"
        "/stats - Your total deals\n"
        "/gstats - Global stats\n"
        "/addadmin <user_id> (Owner only)\n"
        "/removeadmin <user_id> (Owner only)\n",
        parse_mode=ParseMode.HTML
    )

@admin_only
def add_deal(update: Update, context: CallbackContext):
    if len(context.args) < 3:
        update.message.reply_text("Usage: /add <amount> <@buyer> <@seller>")
        return
    try:
        amount = float(context.args[0])
    except:
        update.message.reply_text("Invalid amount.")
        return

    buyer = context.args[1]
    seller = context.args[2]
    escrower = "@" + update.effective_user.username if update.effective_user.username else update.effective_user.first_name
    tid = gen_tid()

    msg = (
        f"<b>Deal Details 👇</b>\n\n"
        f"✅ Payment received\nContinue your deal ✅\n\n"
        f"<b>Total Deal Amount :</b> ₹{amount}\n"
        f"<b>Buyer :</b> {buyer}\n"
        f"<b>Seller :</b> {seller}\n"
        f"<b>Trade ID :</b> #{tid}\n\n"
        f"PW BY : {PW_BY}\n"
        f"<b>Escrowed By :</b> {escrower}"
    )

    db_exec("INSERT INTO deals (trade_id, amount, buyer, seller, escrower, status, created_at) VALUES (?,?,?,?,?,?,?)",
            (tid, amount, buyer, seller, escrower, "OPEN", int(time.time())))

    update.message.reply_text(msg, parse_mode=ParseMode.HTML)

@admin_only
def close_deal(update: Update, context: CallbackContext):
    if len(context.args) < 1:
        update.message.reply_text("Usage: /close <TID>")
        return
    tid = context.args[0].upper().lstrip("#")
    row = db_exec("SELECT trade_id, amount, buyer, seller, escrower, status FROM deals WHERE trade_id=?", (tid,), fetch=True)
    if not row:
        update.message.reply_text("❌ Deal not found.")
        return
    deal = row[0]
    if deal[5] == "CLOSED":
        update.message.reply_text("⚠️ Deal already closed.")
        return

    db_exec("UPDATE deals SET status=?, closed_at=? WHERE trade_id=?", ("CLOSED", int(time.time()), tid))

    msg = (
        f"<b>Deal Details 👇</b>\n\n"
        f"✅ Deal Closed\n\n"
        f"<b>Total Deal Amount :</b> ₹{deal[1]}\n"
        f"<b>Buyer :</b> {deal[2]}\n"
        f"<b>Seller :</b> {deal[3]}\n"
        f"<b>Trade ID :</b> #{tid}\n\n"
        f"PW BY : {PW_BY}\n"
        f"<b>Escrowed By :</b> {deal[4]}"
    )

    update.message.reply_text(msg, parse_mode=ParseMode.HTML)

def ongoing(update: Update, context: CallbackContext):
    rows = db_exec("SELECT trade_id, amount, buyer, seller FROM deals WHERE status='OPEN'", fetch=True)
    if not rows:
        update.message.reply_text("No ongoing deals.")
        return
    text = "\n".join([f"#{r[0]} | ₹{r[1]} | {r[2]} → {r[3]}" for r in rows])
    update.message.reply_text(f"<b>Ongoing Deals:</b>\n{text}", parse_mode=ParseMode.HTML)

def status(update: Update, context: CallbackContext):
    if len(context.args) < 1:
        update.message.reply_text("Usage: /status <TID>")
        return
    tid = context.args[0].upper().lstrip("#")
    row = db_exec("SELECT trade_id, amount, buyer, seller, status FROM deals WHERE trade_id=?", (tid,), fetch=True)
    if not row:
        update.message.reply_text("Deal not found.")
        return
    d = row[0]
    update.message.reply_text(f"#{d[0]} | ₹{d[1]} | {d[2]} → {d[3]} | {d[4]}")

def stats(update: Update, context: CallbackContext):
    user = "@" + update.effective_user.username if update.effective_user.username else update.effective_user.first_name
    rows = db_exec("SELECT COUNT(*), COALESCE(SUM(amount),0) FROM deals WHERE escrower=?", (user,), fetch=True)
    count, total = rows[0]
    update.message.reply_text(f"📊 You handled {count} deals\nTotal ₹{total}")

def gstats(update: Update, context: CallbackContext):
    rows = db_exec("SELECT COUNT(*), COALESCE(SUM(amount),0) FROM deals", fetch=True)
    c, t = rows[0]
    update.message.reply_text(f"🌍 Total Deals: {c}\nTotal Volume: ₹{t}")

@admin_only
def addadmin(update: Update, context: CallbackContext):
    if len(context.args) < 1:
        update.message.reply_text("Usage: /addadmin <user_id>")
        return
    try:
        uid = int(context.args[0])
        db_exec("INSERT OR IGNORE INTO admins (user_id) VALUES (?)", (uid,))
        update.message.reply_text(f"✅ Added admin {uid}")
    except:
        update.message.reply_text("Invalid ID")

@admin_only
def removeadmin(update: Update, context: CallbackContext):
    if len(context.args) < 1:
        update.message.reply_text("Usage: /removeadmin <user_id>")
        return
    try:
        uid = int(context.args[0])
        db_exec("DELETE FROM admins WHERE user_id=?", (uid,))
        update.message.reply_text(f"❌ Removed admin {uid}")
    except:
        update.message.reply_text("Invalid ID")

# --- MAIN ---
def main():
    updater = Updater(BOT_TOKEN, use_context=True)
    dp = updater.dispatcher
    dp.add_handler(CommandHandler("start", start))
    dp.add_handler(CommandHandler("add", add_deal))
    dp.add_handler(CommandHandler("close", close_deal))
    dp.add_handler(CommandHandler("ongoing", ongoing))
    dp.add_handler(CommandHandler("status", status))
    dp.add_handler(CommandHandler("stats", stats))
    dp.add_handler(CommandHandler("gstats", gstats))
    dp.add_handler(CommandHandler("addadmin", addadmin))
    dp.add_handler(CommandHandler("removeadmin", removeadmin))
    updater.start_polling()
    logger.info("LB Escrow Bot started successfully!")
    updater.idle()

if __name__ == "__main__":
    main()
