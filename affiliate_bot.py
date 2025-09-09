import logging
import os
import time
import hashlib
import requests
from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

# ============ CONFIG (use environment variables on Railway) ============
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
ALIEXPRESS_APP_KEY = os.getenv("ALIEXPRESS_APP_KEY")
ALIEXPRESS_APP_SECRET = os.getenv("ALIEXPRESS_APP_SECRET")
ALIEXPRESS_API_URL = "https://api.aliexpress.com/openapi/param2/2/portals.open/"
# ======================================================================

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def generate_signature(params, secret):
    sorted_params = sorted((k, v) for k, v in params.items())
    query = "".join([f"{k}{v}" for k, v in sorted_params])
    sign = hashlib.md5((secret + query + secret).encode("utf-8")).hexdigest().upper()
    return sign

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "👋 مرحبا! أنا بوت اختصار روابط AliExpress.\n\n"
        "استعمل الأوامر:\n"
        "/link <رابط> — حول رابط إلى Affiliate link\n"
        "/bestdeals — أفضل العروض (صورة+رابط)\n"
        "/coins — عروض Coins (صورة+رابط)\n"
        "/express — عروض Express (صورة+رابط)\n"
    )

async def get_affiliate_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await update.message.reply_text("❌ استعمل: /link <رابط_المنتج>")
        return

    product_url = context.args[0].strip()
    timestamp = str(int(time.time() * 1000))

    params = {
        "app_key": ALIEXPRESS_APP_KEY,
        "timestamp": timestamp,
        "format": "json",
        "sign_method": "md5",
        "tracking_id": "telegram_bot",
        "fields": "promotion_url",
        "urls": product_url
    }

    params["sign"] = generate_signature(params, ALIEXPRESS_APP_SECRET)

    try:
        resp = requests.get(ALIEXPRESS_API_URL + "api.getPromotionLinks", params=params, timeout=10)
        data = resp.json()
        promo_url = None
        if isinstance(data, dict):
            if "promotion_urls" in data and data["promotion_urls"]:
                promo_url = data["promotion_urls"][0].get("promotion_url")
            elif "result" in data and "promotion_urls" in data["result"]:
                promo_url = data["result"]["promotion_urls"][0].get("promotion_url")
        if promo_url:
            await update.message.reply_text(f"✅ رابط أفلييت:\n{promo_url}")
        else:
            await update.message.reply_text("⚠️ لم أستطع توليد الرابط تلقائياً.")
    except Exception as e:
        logger.exception("Error in get_affiliate_link")
        await update.message.reply_text(f"❌ حدث خطأ: {e}")

async def get_deals(update: Update, context: ContextTypes.DEFAULT_TYPE, endpoint="api.getFeaturedPromoProducts"):
    timestamp = str(int(time.time() * 1000))
    params = {
        "app_key": ALIEXPRESS_APP_KEY,
        "timestamp": timestamp,
        "format": "json",
        "sign_method": "md5",
        "fields": "product_id,product_title,product_url,image_url,sale_price",
        "page_size": 3
    }
    params["sign"] = generate_signature(params, ALIEXPRESS_APP_SECRET)

    try:
        resp = requests.get(ALIEXPRESS_API_URL + endpoint, params=params, timeout=10)
        data = resp.json()
        products = None
        if isinstance(data, dict):
            if "result" in data and isinstance(data["result"], dict) and "products" in data["result"]:
                products = data["result"]["products"]
            elif "products" in data:
                products = data["products"]

        if not products:
            await update.message.reply_text("⚠️ لم أجد منتجات أو أن الـ API أعطى استجابة غير متوقعة.")
            return

        for p in products:
            title = p.get("product_title", "بدون عنوان")
            price = p.get("sale_price", p.get("price", "غير متوفر"))
            url = p.get("product_url", p.get("product_detail_url", ""))
            img = p.get("image_url")
            caption = f"📌 {title}\n💰 {price}\n🔗 {url}"
            if img:
                await update.message.reply_photo(photo=img, caption=caption)
            else:
                await update.message.reply_text(caption)
    except Exception as e:
        logger.exception("Error in get_deals")
        await update.message.reply_text(f"❌ حدث خطأ أثناء جلب العروض: {e}")

async def bestdeals_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await get_deals(update, context, endpoint="api.getFeaturedPromoProducts")

async def coins_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await get_deals(update, context, endpoint="api.getHotProducts")

async def express_cmd(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await get_deals(update, context, endpoint="api.getSuperDeals")

def main():
    if not TELEGRAM_TOKEN or not ALIEXPRESS_APP_KEY or not ALIEXPRESS_APP_SECRET:
        print("ERROR: Missing environment variables.")
        return

    app = Application.builder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("link", get_affiliate_link))
    app.add_handler(CommandHandler("bestdeals", bestdeals_cmd))
    app.add_handler(CommandHandler("coins", coins_cmd))
    app.add_handler(CommandHandler("express", express_cmd))

    print("🚀 Bot is running...")
    app.run_polling()

if __name__ == "__main__":
    main()
