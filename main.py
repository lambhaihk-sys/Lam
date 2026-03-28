import os
import zipfile
import subprocess
import sys
import shutil
import asyncio
import logging
import time
import signal
import platform
from threading import Thread
from flask import Flask, jsonify
from telegram import ReplyKeyboardMarkup, KeyboardButton, Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes

# --- [ᴄᴏɴꜰɪɢᴜʀᴀᴛɪᴏɴ] ---
TOKEN = os.environ.get('BOT_TOKEN', '8700040150:AAG9mPVVF5KS-5rUWpdMtjBZC0QvNjO-f70')

# মাল্টি-এডমিন সিস্টেম: ৫টা এডমিন + ১টা ওনার = মোট ৬টা
ADMIN_IDS = [
    int(os.environ.get('ADMIN_ID_1', '7274601861')),  # প্রাইমারি এডমিন/ওনার
    int(os.environ.get('ADMIN_ID_2', '0')),
    int(os.environ.get('ADMIN_ID_3', '0')),
    int(os.environ.get('ADMIN_ID_4', '0')),
    int(os.environ.get('ADMIN_ID_5', '0')),
    int(os.environ.get('OWNER_ID', '7274601861')),  # ওনার আইডি
]
ADMIN_IDS = [aid for aid in ADMIN_IDS if aid != 0]  # শূন্য আইডি বাদ দাও

# প্রাইমারি এডমিনের তথ্য (Contact Owner এর জন্য)
PRIMARY_ADMIN_ID = ADMIN_IDS[0] if ADMIN_IDS else 8423357174
ADMIN_USERNAME = "@LamBhai79"
ADMIN_DISPLAY_NAME = "💞 ʙᴅ ᴀᴅᴍɪɴ 💞"  # এখানে এডমিনের নাম পরিবর্তন করতে পারেন

BASE_DIR = os.path.join(os.getcwd(), "hosted_projects")
PORT = int(os.environ.get('PORT', 8080))

# ʟᴏɢɢɪɴɢ ꜱᴇᴛᴜᴘ
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ᴄʀᴇᴀᴛᴇ ᴅɪʀᴇᴄᴛᴏʀɪᴇꜱ
if not os.path.exists(BASE_DIR):
    os.makedirs(BASE_DIR)

# --- [ɢʟᴏʙᴀʟ ᴅᴀᴛᴀ] ---
running_processes = {}
bot_locked = False
auto_restart_mode = False
user_upload_state = {}
project_owners = {}
recovery_enabled = True  # ᴀᴜᴛᴏ ʀᴇᴄᴏᴠᴇʀʏ ꜱᴡɪᴛᴄʜ

# --- [PSUTIL CHECK] ---
try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False
    logger.warning("psutil not available, system health will use basic info")

# --- [ʜᴇʟᴘᴇʀ ꜰᴜɴᴄᴛɪᴏɴ] ---
def is_admin(user_id):
    """চেক করে ইউজার এডমিন কিনা"""
    return user_id in ADMIN_IDS

# --- [ʟᴏᴀᴅɪɴɢ ᴀɴɪᴍᴀᴛɪᴏɴꜱ] ---
class Loading:
    @staticmethod
    def executing():
        return [
            "🌺 ᴇxᴇᴄᴜᴛɪɴɢ: [▱▱▱▱▱▱▱▱▱▱] 0%",
            "🌼 ᴇxᴇᴄᴜᴛɪɴɢ: [▰▱▱▱▱▱▱▱▱▱] 10%",
            "🌻 ᴇxᴇᴄᴜᴛɪɴɢ: [▰▰▱▱▱▱▱▱▱▱] 20%",
            "🌸 ᴇxᴇᴄᴜᴛɪɴɢ: [▰▰▰▱▱▱▱▱▱▱] 30%",
            "🌹 ᴇxᴇᴄᴜᴛɪɴɢ: [▰▰▰▰▱▱▱▱▱▱] 40%",
            "🍁 ᴇxᴇᴄᴜᴛɪɴɢ: [▰▰▰▰▰▱▱▱▱▱] 50%",
            "🌿 ᴇxᴇᴄᴜᴛɪɴɢ: [▰▰▰▰▰▰▱▱▱▱] 60%",
            "🌳 ᴇxᴇᴄᴜᴛɪɴɢ: [▰▰▰▰▰▰▰▱▱▱] 70%",
            "🌲 ᴇxᴇᴄᴜᴛɪɴɢ: [▰▰▰▰▰▰▰▰▱▱] 80%",
            "🪷 ᴇxᴇᴄᴜᴛɪɴɢ: [▰▰▰▰▰▰▰▰▰▱] 90%",
            "✅ ᴄᴏᴍᴘʟᴇᴛᴇ: [▰▰▰▰▰▰▰▰▰▰] 100%"
        ]
    
    @staticmethod
    def uploading():
        return [
            "🗳️ ᴜᴘʟᴏᴀᴅɪɴɢ: [▱▱▱▱▱▱▱▱▱▱] 0%",
            "🗳️ ᴜᴘʟᴏᴀᴅɪɴɢ: [▰▱▱▱▱▱▱▱▱▱] 25%",
            "🗳️ ᴜᴘʟᴏᴀᴅɪɴɢ: [▰▰▰▱▱▱▱▱▱▱] 50%",
            "🗳️ ᴜᴘʟᴏᴀᴅɪɴɢ: [▰▰▰▰▰▰▱▱▱▱] 75%",
            "✅ ᴜᴘʟᴏᴀᴅ ᴄᴏᴍᴘʟᴇᴛᴇ: [▰▰▰▰▰▰▰▰▰▰] 100%"
        ]
    
    @staticmethod
    def installing():
        return [
            "📦 ɪɴꜱᴛᴀʟʟɪɴɢ: [▱▱▱▱▱▱▱▱▱▱] 0%",
            "📦 ɪɴꜱᴛᴀʟʟɪɴɢ: [▰▰▱▱▱▱▱▱▱▱] 20%",
            "📦 ɪɴꜱᴛᴀʟʟɪɴɢ: [▰▰▰▰▱▱▱▱▱▱] 40%",
            "📦 ɪɴꜱᴛᴀʟʟɪɴɢ: [▰▰▰▰▰▰▱▱▱▱] 60%",
            "📦 ɪɴꜱᴛᴀʟʟɪɴɢ: [▰▰▰▰▰▰▰▰▱▱] 80%",
            "✅ ɪɴꜱᴛᴀʟʟᴇᴅ: [▰▰▰▰▰▰▰▰▰▰] 100%"
        ]
    
    @staticmethod
    def deleting():
        return [
            "🗑️ ᴅᴇʟᴇᴛɪɴɢ: [▱▱▱▱▱▱▱▱▱▱] 0%",
            "🗑️ ᴅᴇʟᴇᴛɪɴɢ: [▰▰▰▱▱▱▱▱▱▱] 30%",
            "🗑️ ᴅᴇʟᴇᴛɪɴɢ: [▰▰▰▰▰▰▱▱▱▱] 60%",
            "✅ ᴅᴇʟᴇᴛᴇᴅ: [▰▰▰▰▰▰▰▰▰▰] 100%"
        ]
    
    @staticmethod
    def restarting():
        return [
            "🇧🇩 ʀᴇꜱᴛᴀʀᴛɪɴɢ: [▱▱▱▱▱▱▱▱▱▱] 0%",
            "🇧🇷 ʀᴇꜱᴛᴀʀᴛɪɴɢ: [▰▰▱▱▱▱▱▱▱▱] 20%",
            "🇦🇷 ʀᴇꜱᴛᴀʀᴛɪɴɢ: [▰▰▰▰▱▱▱▱▱▱] 40%",
            "🇦🇨 ʀᴇꜱᴛᴀʀᴛɪɴɢ: [▰▰▰▰▰▰▱▱▱▱] 60%",
            "🇬🇵 ʀᴇꜱᴛᴀʀᴛɪɴɢ: [▰▰▰▰▰▰▰▰▱▱] 80%",
            "✅ ʀᴇꜱᴛᴀʀᴛᴇᴅ: [▰▰▰▰▰▰▰▰▰▰] 100%"
        ]
    
    @staticmethod
    def recovering():
        return [
            "🔄 ʀᴇᴄᴏᴠᴇʀɪɴɢ: [▱▱▱▱▱▱▱▱▱▱] 0%",
            "🔄 ʀᴇᴄᴏᴠᴇʀɪɴɢ: [▰▰▰▱▱▱▱▱▱▱] 30%",
            "🔄 ʀᴇᴄᴏᴠᴇʀɪɴɢ: [▰▰▰▰▰▰▱▱▱▱] 60%",
            "✅ ʀᴇᴄᴏᴠᴇʀᴇᴅ: [▰▰▰▰▰▰▰▰▰▰] 100%"
        ]

# ʜᴇʟᴘᴇʀ ꜰᴜɴᴄᴛɪᴏɴ ꜰᴏʀ ʟᴏᴀᴅɪɴɢ ᴀɴɪᴍᴀᴛɪᴏɴ
async def animate(update, context, frames, delay=0.5, final_text=None):
    msg = await update.message.reply_text(frames[0]) if hasattr(update, 'message') else await update.edit_message_text(frames[0])
    for frame in frames[1:]:
        await asyncio.sleep(delay)
        try:
            msg = await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=msg.message_id, text=frame)
        except:
            pass
    if final_text:
        await asyncio.sleep(0.3)
        try:
            await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=msg.message_id, text=final_text, parse_mode='Markdown')
        except:
            pass
    return msg

# --- [ꜰʟᴀꜱᴋ ᴡᴇʙ ꜱᴇʀᴠᴇʀ] ---
app = Flask(__name__)

@app.route('/')
def home():
    return jsonify({
        "status": "online",
        "service": "ʟᴀᴍ ᴘʀᴇᴍɪᴜᴍ ʜᴏꜱᴛɪɴɢ ᴠ1",
        "projects": len(project_owners),
        "running": len([p for p in running_processes.values() if p.poll() is None]),
        "recovery": recovery_enabled
    })

@app.route('/health')
def health():
    return jsonify({"status": "healthy"}), 200

def run_web():
    app.run(host='0.0.0.0', port=PORT, debug=False)

# --- [ᴋᴇʏʙᴏᴀʀᴅ ꜱᴇᴛᴜᴘ] ---
def get_main_keyboard(user_id):
    lock_status = "🔓 ᴜɴʟᴏᴄᴋ ꜱʏꜱᴛᴇᴍ" if bot_locked else "🔒 ʟᴏᴄᴋ ꜱʏꜱᴛᴇᴍ"
    restart_status = "🔄 ᴀᴜᴛᴏ ʀᴇꜱᴛᴀʀᴛ: ᴏꜰꜰ" if auto_restart_mode else "🔄 ᴀᴜᴛᴏ ʀᴇꜱᴛᴀʀᴛ: ᴏɴ"
    recovery_status = "🛡️ ʀᴇᴄᴏᴠᴇʀʏ: ᴏꜰꜰ" if recovery_enabled else "🛡️ ʀᴇᴄᴏᴠᴇʀʏ: ᴏɴ"
    
    if is_admin(user_id):
        # এডমিন কিবোর্ড - শেষের ৪টা বাটন সিরিয়ালে (ডান-বাম)
        layout = [
            [KeyboardButton("🗳️ ᴜᴘʟᴏᴀᴅ ᴍᴀɴᴀɢᴇʀ"), KeyboardButton("📮 ꜰɪʟᴇ ᴍᴀɴᴀɢᴇʀ")],
            [KeyboardButton("🗑️ ᴅᴇʟᴇᴛᴇ ᴍᴀɴᴀɢᴇʀ"), KeyboardButton("🏩 ꜱʏꜱᴛᴇᴍ ʜᴇᴀʟᴛʜ")],
            [KeyboardButton("🌎 ꜱᴇʀᴠᴇʀ ɪɴꜰᴏ"), KeyboardButton("📠 ᴄᴏɴᴛᴀᴄᴛ ᴀᴅᴍɪɴ")],
            [KeyboardButton(lock_status), KeyboardButton(restart_status)],  # সিরিয়াল ১
            [KeyboardButton(recovery_status), KeyboardButton("🎬 ᴘʀᴏᴊᴇᴄᴛ ꜰɪʟᴇ")]  # সিরিয়াল ২
        ]
    else:
        # নর্মাল ইউজার কিবোর্ড
        layout = [
            [KeyboardButton("🗳️ ᴜᴘʟᴏᴀᴅ ᴍᴀɴᴀɢᴇʀ"), KeyboardButton("📮 ꜰɪʟᴇ ᴍᴀɴᴀɢᴇʀ")],
            [KeyboardButton("🗑️ ᴅᴇʟᴇᴛᴇ ᴍᴀɴᴀɢᴇʀ"), KeyboardButton("🏩 ꜱʏꜱᴛᴇᴍ ʜᴇᴀʟᴛʜ")],
            [KeyboardButton("🌎 ꜱᴇʀᴠᴇʀ ɪɴꜰᴏ"), KeyboardButton("📠 ᴄᴏɴᴛᴀᴄᴛ ᴀᴅᴍɪɴ")]
        ]
    return ReplyKeyboardMarkup(layout, resize_keyboard=True)

# --- [ꜱʏꜱᴛᴇᴍ ʜᴇᴀʟᴛʜ ꜰᴜɴᴄᴛɪᴏɴ] ---
async def get_system_health():
    """সিস্টেম হেলথ ডেটা সংগ্রহ করে"""
    try:
        if PSUTIL_AVAILABLE:
            # CPU ইনফো
            cpu_percent = psutil.cpu_percent(interval=1)
            cpu_count = psutil.cpu_count()
            
            # RAM ইনফো
            ram = psutil.virtual_memory()
            ram_used_gb = ram.used / (1024**3)
            ram_total_gb = ram.total / (1024**3)
            ram_percent = ram.percent
            
            # ডিস্ক ইনফো
            disk = psutil.disk_usage('/')
            disk_used_gb = disk.used / (1024**3)
            disk_total_gb = disk.total / (1024**3)
            disk_percent = disk.percent
            
            # বুট টাইম
            boot_time = psutil.boot_time()
            uptime = time.time() - boot_time
            
            return {
                "status": "ok",
                "cpu": f"{cpu_percent}%",
                "cpu_cores": cpu_count,
                "ram": f"{ram_percent}%",
                "ram_used": f"{ram_used_gb:.1f}GB",
                "ram_total": f"{ram_total_gb:.1f}GB",
                "disk": f"{disk_percent}%",
                "disk_used": f"{disk_used_gb:.1f}GB",
                "disk_total": f"{disk_total_gb:.1f}GB",
                "uptime": f"{int(uptime//3600)}h {int((uptime%3600)//60)}m"
            }
        else:
            # psutil না থাকলে বেসিক ইনফো
            return {
                "status": "basic",
                "platform": platform.system(),
                "machine": platform.machine(),
                "processor": platform.processor() or "Unknown",
                "python_version": platform.python_version()
            }
    except Exception as e:
        logger.error(f"System health error: {e}")
        return {"status": "error", "error": str(e)}

# --- [ᴄᴏʀᴇ ꜰᴜɴᴄᴛɪᴏɴꜱ] ---
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if bot_locked and not is_admin(user_id):
        await update.message.reply_text("🔒 **ꜱʏꜱᴛᴇᴍ ɪꜱ ᴄᴜʀʀᴇɴᴛʟʏ ʟᴏᴄᴋᴇᴅ ʙʏ ᴀᴅᴍɪɴ**", parse_mode='Markdown')
        return
    
    msg = (
        "🌍 **ʟᴀᴍ ᴘʀᴇᴍɪᴜᴍ ʜᴏꜱᴛɪɴɢ ᴠ1** 🌸\n"
        "━━━━━━━━━━━━━━━━━━━━━\n"
        "💙 **ᴡᴇʟᴄᴏᴍᴇ ᴛᴏ ᴛʜᴇ ᴇʟɪᴛᴇ ᴘᴀɴᴇʟ**\n"
        "🔮 **আপনাকে স্বাগতম! এটি বাংলাদেশের সবচেয়ে শক্তিশালী প্রিমিয়াম সার্ভার।**\n\n"
        f"🇧🇩 **ᴏᴡɴᴇʀ:** `{ADMIN_USERNAME}`\n"
        "━━━━━━━━━━━━━━━━━━━━━"
    )
    await update.message.reply_text(msg, reply_markup=get_main_keyboard(user_id), parse_mode='Markdown')

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text
    global bot_locked, auto_restart_mode, recovery_enabled

    if bot_locked and not is_admin(user_id):
        await update.message.reply_text("🔒 **সিস্টেম লক করা আছে।**", parse_mode='Markdown')
        return

    # ᴘʀᴏᴊᴇᴄᴛ ɴᴀᴍɪɴɢ
    if user_id in user_upload_state and "path" in user_upload_state[user_id]:
        p_name = text.replace(" ", "_").replace("/", "_")
        state = user_upload_state[user_id]
        extract_path = os.path.join(BASE_DIR, p_name)
        
        try:
            # ʟᴏᴀᴅɪɴɢ ᴀɴɪᴍᴀᴛɪᴏɴ ꜰᴏʀ ᴇxᴛʀᴀᴄᴛɪɴɢ
            msg = await animate(update, context, Loading.executing(), delay=0.4)
            
            os.makedirs(extract_path, exist_ok=True)
            with zipfile.ZipFile(state["path"], 'r') as zip_ref:
                zip_ref.extractall(extract_path)
            
            # ᴄʜᴇᴄᴋ ꜰᴏʀ ᴍᴀɪɴ.ᴘʏ ᴀɴᴅ ʀᴇǫᴜɪʀᴇᴍᴇɴᴛꜱ.ᴛxᴛ
            main_py = os.path.join(extract_path, "main.py")
            req_txt = os.path.join(extract_path, "requirements.txt")
            
            if not os.path.exists(main_py):
                await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=msg.message_id, text="❌ **ᴇʀʀᴏʀ: ᴍᴀɪɴ.ᴘʏ ɴᴏᴛ ꜰᴏᴜɴᴅ ɪɴ ᴢɪᴘ!**", parse_mode='Markdown')
                shutil.rmtree(extract_path)
                return
            
            # ɪɴꜱᴛᴀʟʟ ʀᴇǫᴜɪʀᴇᴍᴇɴᴛꜱ ɪꜰ ᴇxɪꜱᴛꜱ
            if os.path.exists(req_txt):
                for frame in Loading.installing():
                    await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=msg.message_id, text=frame)
                    await asyncio.sleep(1.0)
                
                try:
                    subprocess.run([sys.executable, "-m", "pip", "install", "-r", req_txt], check=True, capture_output=True, text=True, cwd=extract_path)
                except subprocess.CalledProcessError as e:
                    logger.error(f"ʀᴇǫᴜɪʀᴇᴍᴇɴᴛꜱ ɪɴꜱᴛᴀʟʟ ꜰᴀɪʟᴇᴅ: {e}")
                    await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=msg.message_id, text="⚠️ **ᴡᴀʀɴɪɴɢ: ꜱᴏᴍᴇ ʀᴇǫᴜɪʀᴇᴍᴇɴᴛꜱ ꜰᴀɪʟᴇᴅ ᴛᴏ ɪɴꜱᴛᴀʟʟ**", parse_mode='Markdown')
                    await asyncio.sleep(1)
            
            # ꜱᴀᴠᴇ ᴘʀᴏᴊᴇᴄᴛ ᴅᴀᴛᴀ
            project_owners[p_name] = {
                "u_id": user_id,
                "u_name": state["u_name"],
                "u_username": update.effective_user.username or "ɴᴏ_ᴜꜱᴇʀɴᴀᴍᴇ",
                "zip": state["path"],
                "original_name": state["original_name"],
                "path": extract_path
            }
            del user_upload_state[user_id]
            
            final_text = (
                f"✅ **ᴘʀᴏᴊᴇᴄᴛ `{p_name}` ꜱᴀᴠᴇᴅ!**\n"
                f"━━━━━━━━━━━━━━━━━━━━━\n"
                f"🚀 **এখন '📮 ꜰɪʟᴇ ᴍᴀɴᴀɢᴇʀ' এ গিয়ে রান করুন।**\n"
                f"━━━━━━━━━━━━━━━━━━━━━"
            )
            await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=msg.message_id, text=final_text, parse_mode='Markdown')
            
        except Exception as e:
            logger.error(f"ᴜᴘʟᴏᴀᴅ ᴇʀʀᴏʀ: {e}")
            await update.message.reply_text(f"❌ **ᴇʀʀᴏʀ:** `{str(e)}`", parse_mode='Markdown')
        return

    # ʙᴜᴛᴛᴏɴ ʜᴀɴᴅʟᴇʀꜱ
    if text == "🗳️ ᴜᴘʟᴏᴀᴅ ᴍᴀɴᴀɢᴇʀ":
        await update.message.reply_text(
            "🗳️ **ᴜᴘʟᴏᴀᴅ ᴍᴀɴᴀɢᴇʀ**\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            "📪 **ꜱᴇɴᴅ ʏᴏᴜʀ .ᴢɪᴘ ꜰɪʟᴇ ᴄᴏɴᴛᴀɪɴɪɴɢ:**\n"
            "• `ᴍᴀɪɴ.ᴘʏ` (ʏᴏᴜʀ ʙᴏᴛ ᴄᴏᴅᴇ)\n"
            "• `ʀᴇǫᴜɪʀᴇᴍᴇɴᴛꜱ.ᴛxᴛ` (ᴅᴇᴘᴇɴᴅᴇɴᴄɪᴇꜱ)\n"
            "━━━━━━━━━━━━━━━━━━━━━", parse_mode='Markdown')

    elif text == "📮 ꜰɪʟᴇ ᴍᴀɴᴀɢᴇʀ":
        user_projects = [p for p, d in project_owners.items() if d["u_id"] == user_id]
        if not user_projects:
            await update.message.reply_text("📮 **ɴᴏ ᴘʀᴏᴊᴇᴄᴛꜱ ꜰᴏᴜɴᴅ**", parse_mode='Markdown')
            return
        keyboard = []
        for p in user_projects:
            status = "💚 ᴏɴʟɪɴᴇ" if (p in running_processes and running_processes[p].poll() is None) else "💔 ᴏꜰꜰʟɪɴᴇ"
            keyboard.append([InlineKeyboardButton(f"{status} | {p}", callback_data=f"manage_{p}")])
        
        await update.message.reply_text(
            "📮 **ᴍʏ ꜰɪʟᴇ ᴍᴀɴᴀɢᴇʀ**\n"
            "━━━━━━━━━━━━━━━━━━━━━", 
            reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')

    elif text == "🗑️ ᴅᴇʟᴇᴛᴇ ᴍᴀɴᴀɢᴇʀ":
        user_projects = [p for p, d in project_owners.items() if d["u_id"] == user_id]
        if not user_projects:
            await update.message.reply_text("🗑️ **ɴᴏ ᴘʀᴏᴊᴇᴄᴛꜱ**", parse_mode='Markdown')
            return
        keyboard = [[InlineKeyboardButton(f"🗑️ {p}", callback_data=f"del_{p}")] for p in user_projects]
        await update.message.reply_text("🗑️ **ꜱᴇʟᴇᴄᴛ ᴘʀᴏᴊᴇᴄᴛ ᴛᴏ ᴅᴇʟᴇᴛᴇ:**", reply_markup=InlineKeyboardMarkup(keyboard), parse_mode='Markdown')

    # ᴀᴅᴍɪɴ ᴄᴏɴᴛʀᴏʟꜱ ᴡɪᴛʜ ᴛᴏɢɢʟᴇ ʙᴜᴛᴛᴏɴꜱ
    elif "🔄 ᴀᴜᴛᴏ ʀᴇꜱᴛᴀʀᴛ:" in text and is_admin(user_id):
        if "ᴏɴ" in text:
            auto_restart_mode = True
            await animate(update, context, Loading.restarting(), delay=0.5, final_text="🔄 **ᴀᴜᴛᴏ ʀᴇꜱᴛᴀʀᴛ: ᴀᴄᴛɪᴠᴀᴛᴇᴅ**")
        else:
            auto_restart_mode = False
            await animate(update, context, Loading.restarting(), delay=0.5, final_text="🔄 **ᴀᴜᴛᴏ ʀᴇꜱᴛᴀʀᴛ: ᴅᴇᴀᴄᴛɪᴠᴀᴛᴇᴅ**")
        await update.message.reply_text("ᴍᴇɴᴜ ᴜᴘᴅᴀᴛᴇᴅ!", reply_markup=get_main_keyboard(user_id), parse_mode='Markdown')

    elif text in ["🔒 ʟᴏᴄᴋ ꜱʏꜱᴛᴇᴍ", "🔓 ᴜɴʟᴏᴄᴋ ꜱʏꜱᴛᴇᴍ"] and is_admin(user_id):
        if "ʟᴏᴄᴋ" in text and "ᴜɴʟᴏᴄᴋ" not in text:
            bot_locked = True
            await animate(update, context, Loading.executing(), delay=0.3, final_text="🔒 **ꜱʏꜱᴛᴇᴍ ʟᴏᴄᴋᴇᴅ**")
        else:
            bot_locked = False
            await animate(update, context, Loading.executing(), delay=0.3, final_text="🔓 **ꜱʏꜱᴛᴇᴍ ᴜɴʟᴏᴄᴋᴇᴅ**")
        await update.message.reply_text("ᴍᴇɴᴜ ᴜᴘᴅᴀᴛᴇᴅ!", reply_markup=get_main_keyboard(user_id), parse_mode='Markdown')
    
    elif "🛡️ ʀᴇᴄᴏᴠᴇʀʏ:" in text and is_admin(user_id):
        if "ᴏɴ" in text:
            recovery_enabled = True
            await animate(update, context, Loading.recovering(), delay=0.5, final_text="🛡️ **ᴀᴜᴛᴏ ʀᴇᴄᴏᴠᴇʀʏ: ᴇɴᴀʙʟᴇᴅ**")
        else:
            recovery_enabled = False
            await animate(update, context, Loading.recovering(), delay=0.5, final_text="🛡️ **ᴀᴜᴛᴏ ʀᴇᴄᴏᴠᴇʀʏ: ᴅɪꜱᴀʙʟᴇᴅ**")
        await update.message.reply_text("ᴍᴇɴᴜ ᴜᴘᴅᴀᴛᴇᴅ!", reply_markup=get_main_keyboard(user_id), parse_mode='Markdown')

    elif text == "🎬 ᴘʀᴏᴊᴇᴄᴛ ꜰɪʟᴇ" and is_admin(user_id):
        # নতুন কোড - শুধু স্ট্যাটিস্টিক্স দেখাবে
        total_projects = len(project_owners)
        running_count = len([p for p in running_processes.values() if p.poll() is None])
        offline_count = total_projects - running_count
        
        status_text = (
            "🎬 **ᴘʀᴏᴊᴇᴄᴛ ꜱᴛᴀᴛᴜꜱ**\n"
            "━━━━━━━━━━━━━━━━━━━━━\n"
            f"📊 **ᴛᴏᴛᴀʟ ᴘʀᴏᴊᴇᴄᴛꜱ:** `{total_projects}`\n"
            f"💚 **ᴏɴʟɪɴᴇ:** `{running_count}`\n"
            f"💔 **ᴏꜰꜰʟɪɴᴇ:** `{offline_count}`\n"
            "━━━━━━━━━━━━━━━━━━━━━"
        )
        await update.message.reply_text(status_text, parse_mode='Markdown')

    elif text == "🏩 ꜱʏꜱᴛᴇᴍ ʜᴇᴀʟᴛʜ":
        # লোডিং অ্যানিমেশন দেখাও
        msg = await update.message.reply_text("🏩 **ᴄʜᴇᴄᴋɪɴɢ ꜱʏꜱᴛᴇᴍ ʜᴇᴀʟᴛʜ...**")
        
        try:
            health_data = await get_system_health()
            
            if health_data["status"] == "ok":
                # পূর্ণ সিস্টেম ইনফো
                msg_text = (
                    "🏩 **ꜱʏꜱᴛᴇᴍ ʜᴇᴀʟᴛʜ**\n"
                    "━━━━━━━━━━━━━━━━━━━━━\n"
                    f"🖥️ **ᴄᴘᴜ:** {health_data['cpu']} ({health_data['cpu_cores']} ᴄᴏʀᴇꜱ)\n"
                    f"🧠 **ʀᴀᴍ:** {health_data['ram']} ({health_data['ram_used']}/{health_data['ram_total']})\n"
                    f"💾 **ᴅɪꜱᴋ:** {health_data['disk']} ({health_data['disk_used']}/{health_data['disk_total']})\n"
                    f"⏱️ **ᴜᴘᴛɪᴍᴇ:** {health_data['uptime']}\n"
                    f"📮 **ᴘʀᴏᴊᴇᴄᴛꜱ:** {len(project_owners)}\n"
                    f"💚 **ʀᴜɴɴɪɴɢ:** {len([p for p in running_processes.values() if p.poll() is None])}\n"
                    f"🛡️ **ʀᴇᴄᴏᴠᴇʀʏ:** {'ᴏɴ' if recovery_enabled else 'ᴏꜰꜰ'}\n"
                    "━━━━━━━━━━━━━━━━━━━━━\n"
                    "✅ **ꜱʏꜱᴛᴇᴍ ɪꜱ ʜᴇᴀʟᴛʜʏ**"
                )
            elif health_data["status"] == "basic":
                # বেসিক ইনফো (psutil না থাকলে)
                msg_text = (
                    "🏩 **ꜱʏꜱᴛᴇᴍ ʜᴇᴀʟᴛʜ** (ʙᴀꜱɪᴄ)\n"
                    "━━━━━━━━━━━━━━━━━━━━━\n"
                    f"🖥️ **ᴘʟᴀᴛꜰᴏʀᴍ:** {health_data['platform']}\n"
                    f"⚙️ **ᴍᴀᴄʜɪɴᴇ:** {health_data['machine']}\n"
                    f"🔧 **ᴘʀᴏᴄᴇꜱꜱᴏʀ:** {health_data['processor']}\n"
                    f"🐍 **ᴘʏᴛʜᴏɴ:** {health_data['python_version']}\n"
                    f"📮 **ᴘʀᴏᴊᴇᴄᴛꜱ:** {len(project_owners)}\n"
                    f"💚 **ʀᴜɴɴɪɴɢ:** {len([p for p in running_processes.values() if p.poll() is None])}\n"
                    f"🛡️ **ʀᴇᴄᴏᴠᴇʀʏ:** {'ᴏɴ' if recovery_enabled else 'ᴏꜰꜰ'}\n"
                    "━━━━━━━━━━━━━━━━━━━━━\n"
                    "⚠️ **ɪɴꜱᴛᴀʟʟ `psutil` ꜰᴏʀ ᴅᴇᴛᴀɪʟᴇᴅ ꜱᴛᴀᴛꜱ**"
                )
            else:
                # এরর
                msg_text = (
                    "🏩 **ꜱʏꜱᴛᴇᴍ ʜᴇᴀʟᴛʜ**\n"
                    "━━━━━━━━━━━━━━━━━━━━━\n"
                    "💞 ʜɪ ᴇᴠᴇʀʏᴏɴᴇ ᴡᴇʟᴄᴏᴍᴇ ᴛᴏ🔸ʟᴀᴍ ʙᴏᴛ ᴀʟʟ ꜱᴇʀᴠᴇʀ 💞"
                    
         "ꜰʀᴇᴇ ꜰɪʀᴇ"
         
                    f"📮 **ᴘʀᴏᴊᴇᴄᴛꜱ:** {len(project_owners)}\n"
                    f"💚 **ʀᴜɴɴɪɴɢ:** {len([p for p in running_processes.values() if p.poll() is None])}\n"
                    f"🛡️ **ʀᴇᴄᴏᴠᴇʀʏ:** {'ᴏɴ' if recovery_enabled else 'ᴏꜰꜰ'}"
                )
            
            await msg.edit_text(msg_text, parse_mode='Markdown')
            
        except Exception as e:
            logger.error(f"ꜱʏꜱᴛᴇᴍ ʜᴇᴀʟᴛʜ ᴇʀʀᴏʀ: {e}")
            await msg.edit_text(
                "🏩 **ꜱʏꜱᴛᴇᴍ ʜᴇᴀʟᴛʜ**\n"
                "━━━━━━━━━━━━━━━━━━━━━\n"
                "💞 **ᴜɴᴀʙʟᴇ ᴛᴏ ꜰᴇᴛᴄʜ ꜱʏꜱᴛᴇᴍ ɪɴꜰᴏ**\n"
                f"📮 **ᴘʀᴏᴊᴇᴄᴛꜱ:** {len(project_owners)}\n"
                f"💚 **ʀᴜɴɴɪɴɢ:** {len([p for p in running_processes.values() if p.poll() is None])}\n"
                f"🛡️ **ʀᴇᴄᴏᴠᴇʀʏ:** {'ᴏɴ' if recovery_enabled else 'ᴏꜰꜰ'}",
                parse_mode='Markdown'
            )

    elif text == "🌎 ꜱᴇʀᴠᴇʀ ɪɴꜰᴏ":
        await update.message.reply_text(
            "🌎 **ꜱᴇʀᴠᴇʀ ɪɴꜰᴏ**\n"
            f"🚀 **ᴘᴏʀᴛ:** {PORT}\n"
            f"🛡️ **ᴘʟᴀᴛꜰᴏʀᴍ:** {os.environ.get('PLATFORM', 'ᴜɴᴋɴᴏᴡɴ')}\n"
            f"🔄 **ᴀᴜᴛᴏ-ʀᴇꜱᴛᴀʀᴛ:** {'ᴏɴ' if auto_restart_mode else 'ᴏꜰꜰ'}\n"
            f"🛡️ **ᴀᴜᴛᴏ-ʀᴇᴄᴏᴠᴇʀʏ:** {'ᴏɴ' if recovery_enabled else 'ᴏꜰꜰ'}",
            parse_mode='Markdown'
        )

    elif text == "📠 ᴄᴏɴᴛᴀᴄᴛ ᴀᴅᴍɪɴ":
        # ইনলাইন কীবোর্ড বাটন - স্ক্রিনশটের মতো
        contact_keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("📠  ᴄᴏɴᴛᴀᴄᴛ ᴏᴡɴᴇʀ", url=f"tg://user?id={PRIMARY_ADMIN_ID}")]
        ])
        
        await update.message.reply_text(
            f"{ADMIN_DISPLAY_NAME}\n"
            f"📠 ᴄᴏɴᴛᴀᴄᴛ ᴏᴡɴᴇʀ",
            reply_markup=contact_keyboard,
            parse_mode='Markdown'
        )

# --- [ᴅᴏᴄᴜᴍᴇɴᴛ ʜᴀɴᴅʟɪɴɢ] ---
async def handle_docs(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if bot_locked and not is_admin(user_id):
        return
    
    doc = update.message.document
    if not doc.file_name.endswith('.zip'):
        await update.message.reply_text("❌ **ᴘʟᴇᴀꜱᴇ ꜱᴇɴᴅ ᴀ .ᴢɪᴘ ꜰɪʟᴇ ᴏɴʟʏ!**", parse_mode='Markdown')
        return
    
    # ᴜᴘʟᴏᴀᴅ ʟᴏᴀᴅɪɴɢ ᴀɴɪᴍᴀᴛɪᴏɴ
    msg = await update.message.reply_text(Loading.uploading()[0])
    for frame in Loading.uploading()[1:]:
        await asyncio.sleep(0.8)
        try:
            msg = await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=msg.message_id, text=frame)
        except:
            pass
    
    temp_dir = os.path.join(BASE_DIR, f"tmp_{user_id}")
    os.makedirs(temp_dir, exist_ok=True)
    zip_path = os.path.join(temp_dir, doc.file_name)
    
    try:
        file = await doc.get_file()
        await file.download_to_drive(zip_path)
        
        user_upload_state[user_id] = {
            "path": zip_path,
            "u_name": update.effective_user.full_name,
            "original_name": doc.file_name
        }
        
        await context.bot.edit_message_text(
            chat_id=update.effective_chat.id,
            message_id=msg.message_id,
            text="🖋️ **ɴᴀᴍᴇ ʏᴏᴜʀ ᴘʀᴏᴊᴇᴄᴛ**\n━━━━━━━━━━━━━━━━━━━━━\n💬 **একটি নাম লিখে পাঠান (ꜱᴘᴀᴄᴇ ᴀʟʟᴏᴡᴇᴅ):**",
            parse_mode='Markdown'
        )
    except Exception as e:
        logger.error(f"ᴅᴏᴡɴʟᴏᴀᴅ ᴇʀʀᴏʀ: {e}")
        await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=msg.message_id, text="❌ **ᴅᴏᴡɴʟᴏᴀᴅ ꜰᴀɪʟᴇᴅ!**", parse_mode='Markdown')

# --- [ᴄᴀʟʟʙᴀᴄᴋꜱ] ---
async def button_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data.split('_')
    action, p_name = data[0], "_".join(data[1:])

    if action == "run":
        if p_name in running_processes and running_processes[p_name].poll() is None:
            await query.edit_message_text(f"⚠️ **`{p_name}` ɪꜱ ᴀʟʀᴇᴀᴅʏ ʀᴜɴɴɪɴɢ!**", parse_mode='Markdown')
            return
            
        folder = os.path.join(BASE_DIR, p_name)
        main_file = os.path.join(folder, "main.py")
        
        if os.path.exists(main_file):
            try:
                # ʀᴜɴ ʟᴏᴀᴅɪɴɢ ᴀɴɪᴍᴀᴛɪᴏɴ
                msg = await query.edit_message_text(Loading.executing()[0])
                for frame in Loading.executing()[1:]:
                    await asyncio.sleep(0.4)
                    try:
                        msg = await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=msg.message_id, text=frame)
                    except:
                        pass
                
                # ʀᴜɴ ᴘʀᴏᴄᴇꜱꜱ
                proc = subprocess.Popen(
                    [sys.executable, "-u", main_file],
                    cwd=folder,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True
                )
                running_processes[p_name] = proc
                
                # ᴀᴜᴛᴏ-ʀᴇꜱᴛᴀʀᴛ ᴍᴏɴɪᴛᴏʀ
                if auto_restart_mode:
                    asyncio.create_task(monitor_process(p_name, folder))
                
                await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=msg.message_id, text=f"🚀 **`{p_name}` ɪꜱ ɴᴏᴡ ᴏɴʟɪɴᴇ! 💚**", parse_mode='Markdown')
            except Exception as e:
                await query.edit_message_text(f"❌ **ꜰᴀɪʟᴇᴅ ᴛᴏ ꜱᴛᴀʀᴛ:** `{str(e)}`", parse_mode='Markdown')
        else:
            await query.edit_message_text(f"❌ **ᴍᴀɪɴ.ᴘʏ ɴᴏᴛ ꜰᴏᴜɴᴅ!**", parse_mode='Markdown')
    
    elif action == "stop":
        if p_name in running_processes:
            # ʀᴇᴠᴇʀꜱᴇ ᴀɴɪᴍᴀᴛɪᴏɴ ꜰᴏʀ ꜱᴛᴏᴘ
            msg = await query.edit_message_text("🛑 ꜱᴛᴏᴘᴘɪɴɢ: [▰▰▰▰▰▰▰▰▰▰] 100%")
            await asyncio.sleep(0.3)
            await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=msg.message_id, text="🛑 ꜱᴛᴏᴘᴘɪɴɢ: [▰▰▰▰▰▰▰▰▱▱] 80%")
            await asyncio.sleep(0.3)
            await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=msg.message_id, text="🛑 ꜱᴛᴏᴘᴘɪɴɢ: [▰▰▰▰▰▰▱▱▱▱] 60%")
            await asyncio.sleep(0.3)
            await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=msg.message_id, text="🛑 ꜱᴛᴏᴘᴘɪɴɢ: [▰▰▰▰▱▱▱▱▱▱] 40%")
            await asyncio.sleep(0.3)
            
            try:
                running_processes[p_name].terminate()
                running_processes[p_name].wait(timeout=5)
            except:
                running_processes[p_name].kill()
            del running_processes[p_name]
            
            await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=msg.message_id, text=f"🛑 **`{p_name}` ɪꜱ ɴᴏᴡ ᴏꜰꜰʟɪɴᴇ! 💔**", parse_mode='Markdown')
        else:
            await query.edit_message_text(f"⚠️ **`{p_name}` ᴡᴀꜱ ɴᴏᴛ ʀᴜɴɴɪɴɢ**", parse_mode='Markdown')
            
    elif action == "del":
        # ᴅᴇʟᴇᴛᴇ ʟᴏᴀᴅɪɴɢ ᴀɴɪᴍᴀᴛɪᴏɴ
        msg = await query.edit_message_text(Loading.deleting()[0])
        for frame in Loading.deleting()[1:]:
            await asyncio.sleep(0.5)
            try:
                msg = await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=msg.message_id, text=frame)
            except:
                pass
        
        # ꜱᴛᴏᴘ ɪꜰ ʀᴜɴɴɪɴɢ
        if p_name in running_processes:
            try:
                running_processes[p_name].terminate()
                running_processes[p_name].wait(timeout=5)
            except:
                pass
            del running_processes[p_name]
        
        path = os.path.join(BASE_DIR, p_name)
        if os.path.exists(path):
            shutil.rmtree(path)
        if p_name in project_owners:
            del project_owners[p_name]
        
        await context.bot.edit_message_text(chat_id=update.effective_chat.id, message_id=msg.message_id, text=f"🗑️ **`{p_name}` ᴅᴇʟᴇᴛᴇᴅ!**", parse_mode='Markdown')

    elif action == "manage":
        status = "💚 ᴏɴʟɪɴᴇ" if (p_name in running_processes and running_processes[p_name].poll() is None) else "💔 ᴏꜰꜰʟɪɴᴇ"
        keyboard = [
            [
                InlineKeyboardButton("▶️ ʀᴜɴ", callback_data=f"run_{p_name}"),
                InlineKeyboardButton("🛑 ꜱᴛᴏᴘ", callback_data=f"stop_{p_name}")
            ],
            [
                InlineKeyboardButton("🗑️ ᴅᴇʟᴇᴛᴇ", callback_data=f"del_{p_name}")
            ]
        ]
        await query.edit_message_text(
            f"📦 **ᴘʀᴏᴊᴇᴄᴛ:** `{p_name}`\n"
            f"📡 **ꜱᴛᴀᴛᴜꜱ:** {status}", 
            reply_markup=InlineKeyboardMarkup(keyboard),
            parse_mode='Markdown'
        )

async def monitor_process(p_name, folder):
    """ᴀᴜᴛᴏ-ʀᴇꜱᴛᴀʀᴛ ᴍᴏɴɪᴛᴏʀ"""
    while auto_restart_mode and p_name in running_processes:
        proc = running_processes.get(p_name)
        if proc and proc.poll() is not None:
            await asyncio.sleep(2)
            main_file = os.path.join(folder, "main.py")
            if os.path.exists(main_file):
                new_proc = subprocess.Popen(
                    [sys.executable, "-u", main_file],
                    cwd=folder,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    text=True
                )
                running_processes[p_name] = new_proc
                logger.info(f"ᴀᴜᴛᴏ-ʀᴇꜱᴛᴀʀᴛᴇᴅ {p_name}")
        await asyncio.sleep(5)

# --- [ᴀᴜᴛᴏ ʀᴇᴄᴏᴠᴇʀʏ ꜱʏꜱᴛᴇᴍ] ---
class BotRecovery:
    def __init__(self):
        self.running = True
        self.restart_count = 0
        self.max_restarts = 100  # ɪɴꜰɪɴɪᴛᴇ ʟᴏᴏᴘ ᴇꜱꜱᴇɴᴛɪᴀʟʟʏ
        self.crash_log = []
    
    async def start_recovery_monitor(self, application):
        """ᴍᴀɪɴ ʀᴇᴄᴏᴠᴇʀʏ ʟᴏᴏᴘ"""
        while self.running and recovery_enabled:
            try:
                # ᴄʜᴇᴄᴋ ɪꜰ ʙᴏᴛ ɪꜱ ʀᴇꜱᴘᴏɴᴅɪɴɢ
                await self.check_bot_health(application)
                
                # ʀᴇᴄᴏᴠᴇʀ ᴀɴʏ ᴄʀᴀꜱʜᴇᴅ ᴘʀᴏᴊᴇᴄᴛꜱ
                await self.recover_projects()
                
                await asyncio.sleep(10)  # ᴄʜᴇᴄᴋ ᴇᴠᴇʀʏ 10 ꜱᴇᴄᴏɴᴅꜱ
                
            except Exception as e:
                logger.error(f"ʀᴇᴄᴏᴠᴇʀʏ ᴇʀʀᴏʀ: {e}")
                self.crash_log.append({"time": time.time(), "error": str(e)})
                await asyncio.sleep(5)
    
    async def check_bot_health(self, application):
        """ᴄʜᴇᴄᴋ ɪꜰ ʙᴏᴛ ɪꜱ ʀᴜɴɴɪɴɢ ᴄᴏʀʀᴇᴄᴛʟʏ"""
        try:
            # ᴛʀʏ ᴛᴏ ɢᴇᴛ ʙᴏᴛ ɪɴꜰᴏ - ɪꜰ ᴛʜɪꜱ ꜰᴀɪʟꜱ, ʙᴏᴛ ɪꜱ ᴅᴏᴡɴ
            await application.bot.get_me()
        except Exception as e:
            logger.critical(f"ʙᴏᴛ ʜᴇᴀʟᴛʜ ᴄʜᴇᴄᴋ ꜰᴀɪʟᴇᴅ: {e}")
            await self.emergency_restart(application)
    
    async def recover_projects(self):
        """ᴀᴜᴛᴏ-ʀᴇꜱᴛᴀʀᴛ ᴄʀᴀꜱʜᴇᴅ ᴘʀᴏᴊᴇᴄᴛꜱ"""
        for p_name, proc in list(running_processes.items()):
            if proc.poll() is not None:  # ᴘʀᴏᴄᴇꜱꜱ ᴄʀᴀꜱʜᴇᴅ
                if recovery_enabled and p_name in project_owners:
                    logger.info(f"ʀᴇᴄᴏᴠᴇʀɪɴɢ ᴄʀᴀꜱʜᴇᴅ ᴘʀᴏᴊᴇᴄᴛ: {p_name}")
                    folder = project_owners[p_name]["path"]
                    main_file = os.path.join(folder, "main.py")
                    
                    if os.path.exists(main_file):
                        try:
                            new_proc = subprocess.Popen(
                                [sys.executable, "-u", main_file],
                                cwd=folder,
                                stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE,
                                text=True
                            )
                            running_processes[p_name] = new_proc
                            logger.info(f"ᴘʀᴏᴊᴇᴄᴛ {p_name} ʀᴇᴄᴏᴠᴇʀᴇᴅ")
                        except Exception as e:
                            logger.error(f"ꜰᴀɪʟᴇᴅ ᴛᴏ ʀᴇᴄᴏᴠᴇʀ {p_name}: {e}")
    
    async def emergency_restart(self, application):
        """ᴇᴍᴇʀɢᴇɴᴄʏ ʀᴇꜱᴛᴀʀᴛ ᴡʜᴇɴ ʙᴏᴛ ᴄʀᴀꜱʜᴇꜱ"""
        if self.restart_count < self.max_restarts:
            self.restart_count += 1
            logger.critical(f"ᴇᴍᴇʀɢᴇɴᴄʏ ʀᴇꜱᴛᴀʀᴛ #{self.restart_count}")
            
            # ᴡᴀɪᴛ ᴀ ʙɪᴛ ʙᴇꜰᴏʀᴇ ʀᴇꜱᴛᴀʀᴛɪɴɢ
            await asyncio.sleep(5)
            
            try:
                # ꜱᴛᴏᴘ ᴄᴜʀʀᴇɴᴛ ᴀᴘᴘʟɪᴄᴀᴛɪᴏɴ
                await application.stop()
                await asyncio.sleep(2)
                
                # ʀᴇꜱᴛᴀʀᴛ
                await application.start()
                await application.updater.start_polling(drop_pending_updates=True)
                
                logger.info("ᴇᴍᴇʀɢᴇɴᴄʏ ʀᴇꜱᴛᴀʀᴛ ꜱᴜᴄᴄᴇꜱꜱꜰᴜʟ")
                
            except Exception as e:
                logger.critical(f"ᴇᴍᴇʀɢᴇɴᴄʏ ʀᴇꜱᴛᴀʀᴛ ꜰᴀɪʟᴇᴅ: {e}")
    
    def stop(self):
        self.running = False

recovery_system = BotRecovery()

# ꜱɪɢɴᴀʟ ʜᴀɴᴅʟᴇʀ ꜰᴏʀ ɢʀᴀᴄᴇꜰᴜʟ ꜱʜᴜᴛᴅᴏᴡɴ
def signal_handler(signum, frame):
    logger.info("ꜱʜᴜᴛᴅᴏᴡɴ ꜱɪɢɴᴀʟ ʀᴇᴄᴇɪᴠᴇᴅ, ꜱᴛᴏᴘᴘɪɴɢ ʀᴇᴄᴏᴠᴇʀʏ...")
    recovery_system.stop()

signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

# --- [ᴍᴀɪɴ] ---
def main():
    # ꜱᴛᴀʀᴛ ᴡᴇʙ ꜱᴇʀᴠᴇʀ ɪɴ ᴛʜʀᴇᴀᴅ
    web_thread = Thread(target=run_web, daemon=True)
    web_thread.start()
    
    # ꜱᴛᴀʀᴛ ʙᴏᴛ
    application = Application.builder().token(TOKEN).build()
    
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.Document.ZIP, handle_docs))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    application.add_handler(CallbackQueryHandler(button_callback))
    
    logger.info("ʙᴏᴛ ꜱᴛᴀʀᴛᴇᴅ!")
    
    # ꜱᴛᴀʀᴛ ʀᴇᴄᴏᴠᴇʀʏ ꜱʏꜱᴛᴇᴍ
    asyncio.get_event_loop().create_task(recovery_system.start_recovery_monitor(application))
    
    # ᴜꜱᴇ ᴡᴇʙʜᴏᴏᴋ ɪꜰ ᴡᴇʙʜᴏᴏᴋ_ᴜʀʟ ɪꜱ ꜱᴇᴛ, ᴇʟꜱᴇ ᴘᴏʟʟɪɴɢ
    webhook_url = os.environ.get('WEBHOOK_URL')
    if webhook_url:
        application.run_webhook(
            listen="0.0.0.0",
            port=PORT,
            webhook_url=webhook_url
        )
    else:
        application.run_polling(drop_pending_updates=True)

if __name__ == '__main__':
    main()
