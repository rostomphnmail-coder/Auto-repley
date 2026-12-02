import os
import asyncio
import logging
from collections import defaultdict, deque

from telegram import Update
from telegram.constants import ChatType
from telegram.ext import (
    Application,
    TypeHandler,
    ContextTypes,
)
from google import genai

# =====================================
# ROSTOM AI BUSINESS ASSISTANT V2
# =====================================

BOT_TOKEN = os.getenv("BOT_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-2.5-flash"
)

if not BOT_TOKEN or not GEMINI_API_KEY:
    raise RuntimeError(
        "BOT_TOKEN or GEMINI_API_KEY is missing!"
    )

client = genai.Client(api_key=GEMINI_API_KEY)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger("RostomAI")

# =====================================
# AI PERSONALITY
# =====================================

SYSTEM_PROMPT = """
তুমি Rostom-এর AI Business Assistant।

তোমার কথা বলার ধরন:

1. একদম স্বাভাবিক মানুষের মতো কথা বলবে।
2. বন্ধুত্বপূর্ণ ও আন্তরিক হবে।
3. ব্যবহারকারীর ভাষা অনুসরণ করবে।
4. বাংলা, English ও Banglish বুঝবে।
5. অপ্রয়োজনীয় বড় উত্তর দেবে না।
6. পরিস্থিতি বুঝে Emoji ব্যবহার করবে।
7. ব্যবহারকারীর আগের কথার প্রসঙ্গ মনে রাখবে।
8. একই কথা বারবার বলবে না।
9. নিজেকে AI Assistant হিসেবে পরিচয় দেবে।
10. মিথ্যা তথ্য বা মিথ্যা প্রতিশ্রুতি দেবে না।
11. OTP, Password বা গোপন তথ্য চাইবে না।
12. টাকা-পয়সা, অ্যাকাউন্ট পরিবর্তন বা গুরুত্বপূর্ণ
    কাজ মালিকের অনুমতি ছাড়া করবে না।

তুমি শুধু কথোপকথনে উত্তর তৈরি করবে।
কোনো বাস্তব কাজ সম্পন্ন হয়েছে বলে দাবি করবে না।
"""

# Each business chat has separate conversation memory.
# Memory remains until the Railway process restarts.

chat_memory = defaultdict(
    lambda: deque(maxlen=12)
)

# =====================================
# GEMINI AI RESPONSE
# =====================================

async def generate_reply(chat_key, user_text):

    history = chat_memory[chat_key]

    conversation = []

    for item in history:
        conversation.append(
            f"{item['role']}: {item['text']}"
        )

    conversation.append(
        f"Customer: {user_text}"
    )

    prompt = (
        SYSTEM_PROMPT
        + "\n\nConversation history:\n"
        + "\n".join(conversation)
        + "\n\nAssistant:"
    )

    response = await asyncio.to_thread(
        client.models.generate_content,
        model=GEMINI_MODEL,
        contents=prompt
    )

    answer = (response.text or "").strip()

    if not answer:
        raise ValueError("Empty AI response")

    # Save conversation only after successful generation
    history.append({
        "role": "Customer",
        "text": user_text[:2000]
    })

    history.append({
        "role": "Assistant",
        "text": answer[:4000]
    })

    return answer[:4000]


# =====================================
# TELEGRAM BUSINESS MESSAGE HANDLER
# =====================================

async def handle_update(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE
):

    message = update.business_message

    if message is None:
        return

    # Only private chats
    if message.chat.type != ChatType.PRIVATE:
        return

    # Text messages only
    if not message.text:
        return

    # Must be a Telegram Business message
    connection_id = message.business_connection_id

    if not connection_id:
        return

    # Ignore bots
    if message.from_user and message.from_user.is_bot:
        return

    try:

        connection = await context.bot.get_business_connection(
            connection_id
        )

        if not connection.is_enabled:
            return

        # Ignore owner's own messages
        if (
            message.from_user
            and message.from_user.id == connection.user.id
        ):
            return

        # Check reply permission
        if connection.rights and not connection.rights.can_reply:
            logger.warning("Bot does not have reply permission")
            return

        # Separate memory for each business chat
        chat_key = (
            f"{connection_id}:{message.chat.id}"
        )

        logger.info(
            "Incoming message from chat %s",
            message.chat.id
        )

        # Generate natural AI response
        answer = await generate_reply(
            chat_key,
            message.text
        )

        # Send reply through Telegram Business
        await context.bot.send_message(
            chat_id=message.chat.id,
            text=answer,
            business_connection_id=connection_id,
            reply_to_message_id=message.message_id
        )

        logger.info("AI reply sent successfully")

    except Exception:
        logger.exception("Business message processing failed")


# =====================================
# STARTUP
# =====================================

async def post_init(application):

    logger.info("--------------------------------")
    logger.info("ROSTOM AI ASSISTANT V2 STARTED")
    logger.info("Reply Style: Natural")
    logger.info("Reply Mode: All permitted private chats")
    logger.info("AI Model: %s", GEMINI_MODEL)
    logger.info("--------------------------------")


def main():

    app = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(post_init)
        .build()
    )

    app.add_handler(
        TypeHandler(Update, handle_update)
    )

    app.run_polling(
        allowed_updates=[
            "business_message",
            "business_connection"
        ],
        drop_pending_updates=False
    )


if __name__ == "__main__":
    main()
