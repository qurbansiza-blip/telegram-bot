#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🤖 Universal Download Bot - Railway Version
YouTube(MP3) + TikTok + Pinterest + Facebook
"""

import os
import re
import json
import logging
import asyncio
import requests
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

# =================== KONFIQURASIYA ===================
# Railway-da Environment Variables istifade et (Tehlukesizlik uchun)
# Eger env yoxdursa, asagidaki istifade olunur
TOKEN = os.environ.get("BOT_TOKEN", "8674222702:AAGzgY_wo8NT9DcDTycceoEtCaIKgViDLno")
ADMIN_ID = int(os.environ.get("ADMIN_ID", "8885071066"))
DOWNLOAD_DIR = "downloads"

COBALT_INSTANCES = [
    "https://co.wuk.sh/api/json",
    "https://api.cobalt.tools/api/json",
    "https://cobalt-api.ayo.tf/api/json",
    "https://api.seventyhost.net/api/json",
    "https://cblt.fariz.dev/api/json",
]
# =====================================================

logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

os.makedirs(DOWNLOAD_DIR, exist_ok=True)

URL_REGEX = re.compile(r'https?://[^\s<>"{}|\\^`\[\]]+')

PATTERNS = {
    'youtube': re.compile(r'(youtube|youtu\.be)'),
    'tiktok': re.compile(r'tiktok'),
    'pinterest': re.compile(r'pinterest'),
    'facebook': re.compile(r'(facebook|fb\.watch|fb\.me)'),
}


def extract_url(text):
    match = URL_REGEX.search(text)
    return match.group(0) if match else None


def detect_platform(url):
    url_lower = url.lower()
    for platform, pattern in PATTERNS.items():
        if pattern.search(url_lower):
            return platform
    return None


async def notify_admin(app, text):
    try:
        await app.bot.send_message(chat_id=ADMIN_ID, text=text[:4096], parse_mode='HTML')
    except Exception as e:
        logger.error(f"Admin notify error: {e}")


def cobalt_get_download(url, is_audio=False):
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    payload = {"url": url, "downloadMode": "auto"}

    if is_audio:
        payload["isAudioOnly"] = True
        payload["audioFormat"] = "mp3"
    else:
        payload["videoQuality"] = "1080"

    last_error = "Butun instance-lar ishlemedi"

    for instance in COBALT_INSTANCES:
        try:
            response = requests.post(instance, headers=headers, json=payload, timeout=30)
            if response.status_code != 200:
                continue

            data = response.json()
            status = data.get("status")

            if status == "error":
                last_error = data.get("text", "Bilinmeyen xeta")
                continue

            if status in ("tunnel", "redirect", "stream"):
                return data.get("url"), data.get("filename", "file"), status

            elif status == "picker":
                picker = data.get("picker", [])
                if picker:
                    return picker[0].get("url"), picker[0].get("filename", "file"), "redirect"
        except Exception as e:
            continue

    return None, None, last_error


def download_file(url, filepath):
    try:
        with requests.get(url, stream=True, timeout=120) as r:
            r.raise_for_status()
            with open(filepath, 'wb') as f:
                for chunk in r.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
        return True
    except Exception as e:
        logger.error(f"Download failed: {e}")
        return False


def get_file_ext(filename, content_type=""):
    if '.' in filename:
        ext = filename.split('.')[-1].lower()
        if ext in ('mp3', 'mp4', 'm4a', 'webm', 'mov', 'mkv', 'jpg', 'jpeg', 'png', 'gif', 'webp'):
            return ext

    ct = content_type.lower()
    if 'audio' in ct or 'mpeg' in ct:
        return 'mp3'
    elif 'video' in ct:
        return 'mp4'
    elif 'image/png' in ct:
        return 'png'
    elif 'image/jpeg' in ct or 'image/jpg' in ct:
        return 'jpg'
    elif 'image/gif' in ct:
        return 'gif'
    elif 'image/webp' in ct:
        return 'webp'

    return 'mp4'


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    welcome = (
        f"👋 Salam <b>{user.first_name}</b>!\n\n"
        f"🎵 <b>YouTube</b> link → MP3 musiqi\n"
        f"🎬 <b>TikTok</b> link → Video (logosuz)\n"
        f"📌 <b>Pinterest</b> link → Sekil/Video\n"
        f"📘 <b>Facebook</b> link → Video\n\n"
        f"✅ Sadece linki gonder!"
    )
    await update.message.reply_text(welcome, parse_mode='HTML')

    await notify_admin(context.application,
        f"🆕 <b>Yeni istifadeci</b>\n"
        f"Ad: {user.first_name}\n"
        f"Username: @{user.username or 'yoxdur'}\n"
        f"ID: <code>{user.id}</code>")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not update.message or not update.message.text:
        return

    url = extract_url(update.message.text)
    if not url:
        return

    platform = detect_platform(url)
    if not platform:
        await update.message.reply_text(
            "❌ <b>Desteklenmeyen link!</b>\n\n"
            "Desteklenenler:\n"
            "• YouTube\n"
            "• TikTok\n"
            "• Pinterest\n"
            "• Facebook",
            parse_mode='HTML'
        )
        return

    user = update.effective_user
    chat_id = update.effective_chat.id
    app = context.application
    is_audio = (platform == "youtube")

    platform_names = {
        'youtube': '🎵 YouTube MP3',
        'tiktok': '🎬 TikTok',
        'pinterest': '📌 Pinterest',
        'facebook': '📘 Facebook'
    }

    status = await update.message.reply_text(
        f"⏳ {platform_names[platform]} yuklenir, gozleyin..."
    )

    try:
        await status.edit_text(f"⏳ Link hazirlanir...")

        download_url, filename, mode = await asyncio.to_thread(
            cobalt_get_download, url, is_audio
        )

        if not download_url:
            await status.edit_text(
                f"❌ Yukleme linki alinmadi.\n"
                f"<code>{filename or 'Bilinmeyen xeta'}</code>",
                parse_mode='HTML'
            )
            return

        ext = get_file_ext(filename)
        safe_name = re.sub(r'[^\w\-\.]', '_', filename)[:50]
        if not safe_name.endswith(f'.{ext}'):
            safe_name = f"{safe_name}.{ext}"

        filepath = os.path.join(DOWNLOAD_DIR, f"{chat_id}_{safe_name}")

        await status.edit_text(f"⏳ Fayl yuklenir...")
        success = await asyncio.to_thread(download_file, download_url, filepath)

        if not success or not os.path.exists(filepath):
            await status.edit_text("❌ Fayl yuklenemedi.")
            return

        size = os.path.getsize(filepath)
        if size > 50 * 1024 * 1024:
            await status.edit_text("❌ Fayl cox boyukdur (50MB+).")
            os.remove(filepath)
            return

        await status.edit_text(f"📤 Telegram-a gonderilir...")
        caption = f"✅ <b>{platform_names[platform]}</b>"

        with open(filepath, 'rb') as f:
            if ext in ('mp3', 'm4a', 'ogg', 'wav'):
                await update.message.reply_audio(
                    audio=f, caption=caption, parse_mode='HTML', title=filename
                )
            elif ext in ('jpg', 'jpeg', 'png', 'gif', 'webp', 'bmp'):
                await update.message.reply_photo(
                    photo=f, caption=caption, parse_mode='HTML'
                )
            elif ext in ('mp4', 'webm', 'mov', 'mkv'):
                await update.message.reply_video(
                    video=f, caption=caption, parse_mode='HTML', supports_streaming=True
                )
            else:
                await update.message.reply_document(
                    document=f, caption=caption, parse_mode='HTML'
                )

        await status.delete()

        await notify_admin(app,
            f"✅ <b>Uğurlu</b>\n"
            f"Platform: {platform}\n"
            f"User: {user.first_name} (@{user.username or 'yoxdur'})\n"
            f"ID: <code>{user.id}</code>\n"
            f"Fayl: {filename}\n"
            f"Olçu: {size / 1024 / 1024:.1f} MB")

    except Exception as e:
        logger.error(f"Xeta: {e}", exc_info=True)
        err_msg = str(e)

        if "timeout" in err_msg.lower():
            msg = "❌ Vaxt bitdi, tekrar yoxlayin."
        elif "connection" in err_msg.lower():
            msg = "❌ Baglanti xetasi."
        else:
            msg = f"❌ Xeta: <code>{err_msg[:200]}</code>"

        await status.edit_text(msg, parse_mode='HTML')

        await notify_admin(app,
            f"❌ <b>Xeta</b>\n"
            f"Platform: {platform}\n"
            f"User: {user.first_name}\n"
            f"Link: {url}\n"
            f"Xeta: <code>{err_msg[:400]}</code>")

    finally:
        try:
            for f in os.listdir(DOWNLOAD_DIR):
                if f.startswith(f"{chat_id}_"):
                    os.remove(os.path.join(DOWNLOAD_DIR, f))
        except Exception:
            pass


async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    logger.error(f"Update {update} caused error: {context.error}")
    if isinstance(update, Update) and update.effective_user:
        await notify_admin(context.application,
            f"⚠️ <b>Bot xetasi</b>\n"
            f"User: {update.effective_user.first_name}\n"
            f"Xeta: <code>{context.error}</code>")


def main():
    application = Application.builder().token(TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.add_error_handler(error_handler)

    print("🤖 Bot ishe dushdu!")
    print("Ctrl+C ile dayandir.")

    application.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
