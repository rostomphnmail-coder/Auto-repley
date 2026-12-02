
import os
import asyncio
import logging

from telegram import Update
from telegram.ext import (
    Application,
    TypeHandler,
    ContextTypes,
)
from google import genai

# ==============================
# ROSTOM AI BUSINESS ASSISTANT
# ==============================

BOT_TOKEN = os.getenv("7508550934:AAHNXEHGKHDlnxq8fIaEBkfj7yFxlZYeOvE")
GEMINI_API_KEY = os.getenv("AQ.Ab8RN6I4M4pguMbtjKXFXFgQYTIuRacKJubCjteb2gml0tLK3A")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

if not BOT_TOKEN or not GEMINI_API_KEY:
    raise RuntimeError("BOT_TOKEN or GEMINI_API_KEY missing!")

client = genai.Client(api_key=GEMINI_API_KEY)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)

SYSTEM_PROMPT = """
তুমি একজন বন্ধুসুলভ AI Assistant।
তোমার মালিকের নাম Rostom।

নিয়ম:
1. ব্যবহারকারী বাংলায় লিখলে বাংলায় উত্তর দেবে।
2. ইংরেজিতে লিখলে ইংরেজিতে উত্তর দেবে।
3. স্বাভাবিক মানুষের মতো বন্ধুত্বপূর্ণভাবে কথা বলবে।
4. অপ্রয়োজনীয় বড় উত্তর দেবে না।
5. নিজের পরিচয় AI হিসেবে গোপন করবে না।
6. পাসওয়ার্ড, OTP বা ব্যক্তিগত গোপন তথ্য চাইবে না।
7. কোনো পেমেন্ট বা গুরুত্বপূর্ণ কাজ মালিকের অনুমতি ছাড়া
   সম্পন্ন হয়েছে বলে দাবি করবে না।
"""

async def generate_ai_reply(user_message: str) -> str:
    prompt = f"""
{SYSTEM_PROMPT}

Customer message:
{user_message}

এখন উপযুক্ত উত্তর তৈরি করো।
"""
    response = await asyncio.to_thread(
        client.models.generate_content,
        model=GEMINI_MODEL,
        contents=prompt
    )

    answer = (response.text or "").strip()
    return answer[:4000] if answer else "দুঃখিত, একটু পরে আবার মেসেজ করুন।"


async def handle_update(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):
    message = update.business_message

    if not message:
        return

    if not message.business_connection_id:
        return

    if not message.text:
        return

    try:
        # Check business connection and owner
        connection = await context.bot.get_business_connection(
            message.business_connection_id
        )

        if not connection.is_enabled:
            return

        # Do not reply to the owner's own messages
        if message.from_user:
            if message.from_user.id == connection.user.id:
                return

            if message.from_user.is_bot:
                return

        logging.info(
            "New business message from chat %s",
            message.chat_id
        )

        answer = await generate_ai_reply(message.text)

        await context.bot.send_message(
            chat_id=message.chat_id,
            text=answer,
            business_connection_id=message.business_connection_id,
            reply_to_message_id=message.message_id
        )

        logging.info("AI reply sent successfully")

    except Exception:
        logging.exception("Message processing failed")


async def post_init(application):
    logging.info("Rostom AI Assistant started!")
    logging.info("Telegram Business polling active")


def main():
    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .build()
    )

    app.add_handler(TypeHandler(Update, handle_update))

    app.run_polling(
        allowed_updates=[
            "business_message",
            "business_connection"
        ],
        drop_pending_updates=False
    )


if __name__ == "__main__":
    main()
