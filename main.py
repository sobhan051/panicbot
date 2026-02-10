import logging
import asyncio
import os
from threading import Thread
from telegram import Update
from telegram.ext import ApplicationBuilder, ContextTypes, CommandHandler, MessageHandler, filters
from telegram.error import BadRequest
from flask import Flask

# --- CONFIGURATION ---
# We get the token from the Environment Variable (for security)
TOKEN = os.environ.get("TOKEN")

# --- 1. WEB SERVER TO KEEP BOT ALIVE ---
app = Flask('')

@app.route('/')
def home():
    return "I am alive!"

def run_http():
    # Render assigns a port automatically in the PORT environment variable
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

def keep_alive():
    t = Thread(target=run_http)
    t.start()

# --- 2. BOT LOGIC ---
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)

# In-memory storage (RAM) - Clears on restart = Privacy
message_log = set()

async def track_messages(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if update.message:
        message_log.add(update.message.message_id)

async def panic(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.effective_chat.id
    user_id = update.effective_user.id
    
    # Check Admin permissions
    try:
        member = await context.bot.get_chat_member(chat_id, user_id)
        if member.status not in ['creator', 'administrator']:
            await update.message.reply_text("⛔ Only admins can panic.")
            return
    except:
        await update.message.reply_text("⛔ Error checking permissions.")
        return

    status_msg = await update.message.reply_text("🚨 PANIC MODE! DELETING HISTORY...")
    message_log.add(status_msg.message_id)
    message_log.add(update.message.message_id)

    ids_to_remove = list(message_log)
    
    # Batch delete loop
    for msg_id in ids_to_remove:
        try:
            await context.bot.delete_message(chat_id=chat_id, message_id=msg_id)
            message_log.discard(msg_id)
            await asyncio.sleep(0.05) # Prevent FloodWait
        except BadRequest:
            message_log.discard(msg_id)
            continue
        except Exception as e:
            logging.error(f"Error: {e}")

    await context.bot.send_message(chat_id=chat_id, text="✅ Chat scrubbed.")

if __name__ == '__main__':
    if not TOKEN:
        print("Error: TOKEN environment variable not set.")
    else:
        # Start the web server in a background thread
        keep_alive()
        
        # Start the bot
        application = ApplicationBuilder().token(TOKEN).build()
        application.add_handler(MessageHandler(filters.ALL & (~filters.COMMAND), track_messages))
        application.add_handler(CommandHandler('panic', panic))
        
        print("Bot is polling...")
        application.run_polling()