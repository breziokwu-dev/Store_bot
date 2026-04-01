# async_store_bot_autodelivery_safe.py
import asyncio
import json
import requests
import urllib.parse
from telegram import Update, ReplyKeyboardMarkup, Bot
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, filters, ContextTypes
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

# =========================
# CONFIG
# =========================
BOT_TOKEN = "8749842217:AAHXqPFv1RoPe-RzvDUc1--TsBpzX-zkFgA"
OWNER_ID = 7767479874

PRODUCTS = {
    "E-book": {
        "price": 5,
        "desc": "Learn Python fast!",
        "file": "ebook.pdf"
    },
    "Photoshop Template": {
        "price": 10,
        "desc": "Graphics template",
        "file": "template.zip"
    }
}

menu = [["💳 Buy Product"], ["📞 Contact"]]
reply_markup = ReplyKeyboardMarkup(menu, resize_keyboard=True)

# =========================
# TELEGRAM HANDLERS
# =========================
async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "🛒 Welcome to Bryan Store!\nChoose an option:",
        reply_markup=reply_markup
    )

async def show_products(update: Update):
    text = "🛒 Available Products:\n"
    for name, info in PRODUCTS.items():
        text += f"\n{name} - ${info['price']}\n{info['desc']}\n"
    text += "\nType the product name to buy."
    await update.message.reply_text(text)

async def handle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    user = update.message.from_user.first_name
    chat_id = update.message.chat_id

    if text == "💳 Buy Product":
        await show_products(update)

    elif text == "📞 Contact":
        await update.message.reply_text("📞 Contact: @Lone4d7")

    elif text in PRODUCTS:
        product = PRODUCTS[text]

        # 🔥 Safe metadata
        metadata = {
            "product_name": text,
            "buyer_name": user,
            "chat_id": chat_id
        }
        metadata_str = urllib.parse.quote(json.dumps(metadata))

        payment_link = f"https://paystack.shop/pay/3iu2szfm3h?amount={product['price']*100}&metadata={metadata_str}"

        await update.message.reply_text(
            f"✅ {text}\nPrice: ${product['price']}\n\n"
            f"💳 Pay here:\n{payment_link}\n\n"
            "⚡ You will receive your product automatically after payment."
        )

    else:
        await update.message.reply_text("❌ Invalid option.")

# =========================
# FASTAPI WEBHOOK
# =========================
app = FastAPI()
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)

@app.post("/paystack-webhook")
async def paystack_webhook(req: Request):
    try:
        data = await req.json()
    except:
        return {"status": "invalid JSON"}

    event = data.get("event")
    info = data.get("data", {})
    metadata = info.get("metadata", {})

    product_name = metadata.get("product_name")
    buyer_name = metadata.get("buyer_name")
    chat_id = metadata.get("chat_id")

    if event == "charge.success" and all([product_name, buyer_name, chat_id]):
        # Notify owner
        owner_msg = f"✅ Payment received!\nProduct: {product_name}\nBuyer: {buyer_name}"
        requests.get(
            f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
            params={"chat_id": OWNER_ID, "text": owner_msg}
        )

        # Send product
        product = PRODUCTS.get(product_name)
        if product and product.get("file"):
            try:
                requests.post(
                    f"https://api.telegram.org/bot{BOT_TOKEN}/sendDocument",
                    data={"chat_id": chat_id},
                    files={"document": open(product["file"], "rb")}
                )
            except Exception as e:
                # fallback message if sending file fails
                fallback_msg = f"✅ Payment confirmed!\nYour {product_name} will be sent shortly."
                requests.get(
                    f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage",
                    params={"chat_id": chat_id, "text": fallback_msg}
                )
    else:
        # Metadata missing or event invalid
        return {"status": "ignored"}

    return {"status": "ok"}

# =========================
# CLEAR UPDATES
# =========================
async def clear_updates():
    bot = Bot(BOT_TOKEN)
    await bot.get_updates(offset=999999)
    print("Updates cleared")

# =========================
# MAIN
# =========================
async def main():
    await clear_updates()

    # Start FastAPI
    config = uvicorn.Config(app, host="0.0.0.0", port=8000)
    server = uvicorn.Server(config)
    asyncio.create_task(server.serve())

    # Start Telegram bot
    bot_app = ApplicationBuilder().token(BOT_TOKEN).build()
    bot_app.add_handler(CommandHandler("start", start))
    bot_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle))

    await bot_app.initialize()
    await bot_app.start()
    await bot_app.updater.start_polling()

    print("🚀 Bot is running...")

    await asyncio.Event().wait()

if __name__ == "__main__":
    loop = asyncio.get_event_loop()
    loop.run_until_complete(main())
